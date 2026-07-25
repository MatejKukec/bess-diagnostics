"""Diagnostics engine v2 -- registers -> real algorithms -> Method/HealthScore.

Per `docs/day1b-diagnostics-engine-design.md`: M1, M2, M3, M5, M6, M7, M8 are
now genuinely computed from simulated registers by the estimators in
`algorithms/`. M4 and M9 keep the original (Day 1) authored-target-plus-noise
approach -- their real inputs are hardware-gated even on the real system.

Watch flags for the 7 algorithm-derived methods come from a fixed threshold
on each method's own computed value (see the `*_WATCH_*` constants below),
not from authored per-scenario sets -- that's what "the results are real" is
supposed to mean. M4/M9 keep the original authored-per-scenario watch set.

Scenario activation replays ~1 simulated year at hourly resolution (`_warmup`)
so the recursive estimators (Kalman filter, EWMA trackers, the rainflow and
Wiener regressions) start converged and with real trend history, instead of a
cold, trend-free start. `simulator start` still returns immediately.
"""

import math
from datetime import datetime, timedelta, timezone
from zlib import crc32

import numpy as np

from .algorithms import (
    ArrheniusAging,
    CellBalanceMonitor,
    CoulombCounter,
    RainflowDamageTracker,
    ResistanceEstimator,
    SocKalmanFilter,
    WienerRul,
)
from .algorithms.arrhenius import EA_OVER_R_K, T_REF_K
from .models import (
    HealthScore,
    HistoryPoint,
    HomeStats,
    Method,
    MethodHistory,
    MethodTick,
    RegisterHistory,
    RegisterSnapshot,
    RegisterTick,
    Scenario,
    TickMessage,
)
from .registers import SECONDS_PER_DAY, GroundTruthEngine, RegisterSample
from .scenarios import METHOD_META, SCENARIOS, MethodMeta, ScenarioSpec

RANGE_DAYS = {"7d": 7, "30d": 30, "90d": 90, "1yr": 365}
WARMUP_STEP_S = 3600.0  # 1 simulated hour per warm-up step
WARMUP_STEPS = int(365 * 24)
# M5's load-step pulses (registers.py) are invisible at hourly resolution -- a
# single hourly sample can't catch a 10s pulse. Run a short fine-grained tail
# afterward, matching live-tick cadence, so the resistance estimator's window
# is full of real transient data (not warmup artifacts) by the time
# `simulator start` returns.
WARMUP_FINE_STEP_S = 4.0
WARMUP_FINE_STEPS = 4000  # ~4.4h simulated -- several load-step pulse cycles
MAX_SERIES_LEN = 40_000  # bound on live-growing lists (soc/soh series, register history)

# Health-score formula constants (spec section 3.1) -- unchanged from Day 1.
SOH_EOL, SOH_NOMINAL = 80.0, 100.0
RESISTANCE_NOMINAL, RESISTANCE_EOL = 1.0, 2.0
THERMAL_DERATE_C, THERMAL_HEADROOM_C = 45.0, 20.0
RUL_DESIGN_YEARS = 10.0
WEIGHTS = {"m1": 0.25, "m5": 0.20, "m4": 0.15, "m6": 0.15, "m7": 0.25}

LEGACY_REVERSION_RATE = 0.1  # M4/M9 random-walk mean-reversion -- unchanged Day-1 mechanic
RESISTANCE_MIN_DT_S = 300.0  # M5 only samples ticks at least this coarse -- see _run_cheap_algorithms

# Watch thresholds for the 7 algorithm-derived methods (design doc section 3) --
# a method is flagged when its own real computed value crosses these, not
# from an authored per-scenario set.
M1_SOH_WATCH_PCT = 90.0
M2_FADE_WATCH_PCT = 10.0  # matches M2's own rangeLabel: "Healthy: less than 10% capacity fade"
M3_K_WATCH = 1.5
M5_RESISTANCE_WATCH_MOHM = 1.5
M6_DAMAGE_WATCH = 0.5
M7_RUL_WATCH_YEARS = 3.0


def _clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _margin(method_id: str, value: float) -> float:
    """margin_i = clip((current - EOL) / (nominal - EOL), 0, 1), per-method orientation."""
    if method_id == "m1":
        return _clip01((value - SOH_EOL) / (SOH_NOMINAL - SOH_EOL))
    if method_id == "m5":
        growth = (value - RESISTANCE_NOMINAL) / (RESISTANCE_EOL - RESISTANCE_NOMINAL)
        return _clip01(1.0 - growth)
    if method_id == "m4":
        return _clip01((THERMAL_DERATE_C - value) / THERMAL_HEADROOM_C)
    if method_id == "m6":
        return _clip01(1.0 - value)
    if method_id == "m7":
        return _clip01(value / RUL_DESIGN_YEARS)
    raise ValueError(f"'{method_id}' has no health-score margin -- not a scored method")


def _legacy_walk(rng: np.random.Generator, current: float, target: float, meta: MethodMeta) -> float:
    """M4/M9's original Day-1 mechanic: small mean-reverting random walk."""
    step = rng.normal(0.0, meta.noise_std)
    pulled = current + step + (target - current) * LEGACY_REVERSION_RATE
    pulled = max(meta.floor, pulled)
    if meta.ceiling is not None:
        pulled = min(meta.ceiling, pulled)
    return pulled


class _AlgorithmBundle:
    """Per-scenario algorithm state, grouped for a clean reset on scenario switch."""

    def __init__(self, spec: ScenarioSpec, nameplate_ah: float, true_soc_pct: float) -> None:
        gt = spec.ground_truth
        self.resistance = ResistanceEstimator(r_hat_mohm=gt.resistance_mohm)
        self.coulomb = CoulombCounter(nameplate_ah=nameplate_ah, initial_capacity_ah=nameplate_ah * gt.soh_pct / 100.0)
        self.kalman = SocKalmanFilter(soc_est=true_soc_pct)
        self.arrhenius = ArrheniusAging(t_smoothed_c=gt.pack_temp_c)
        self.rainflow = RainflowDamageTracker(initial_damage_fraction=spec.initial_damage_fraction)
        self.rul = WienerRul()
        self.cell_balance = CellBalanceMonitor()


class SimulatorEngine:
    def __init__(self, scenario_id: str, tick_seconds: float, seed: int = 42) -> None:
        self.tick_seconds = tick_seconds
        self._base_seed = seed
        self._rng = np.random.default_rng(seed)
        self.scenario_id = ""
        self.activate_scenario(scenario_id)

    # ---- scenario lifecycle -------------------------------------------------

    def list_scenarios(self) -> list[Scenario]:
        return [Scenario(id=s.id, name=s.name, description=s.description) for s in SCENARIOS.values()]

    def activate_scenario(self, scenario_id: str) -> Scenario:
        if scenario_id not in SCENARIOS:
            raise KeyError(scenario_id)
        spec = SCENARIOS[scenario_id]
        self.scenario_id = scenario_id

        # Reseed per scenario-id (not a shared, continuously-advancing stream) so
        # activating "thermal-stress" gives the same result whether it's the first
        # scenario this session or the fifth -- switch order must not matter.
        # crc32 (not Python's str hash) because str hashing is randomized per
        # process by default and wouldn't reproduce across runs.
        scenario_seed = (self._base_seed + crc32(scenario_id.encode())) % (2**32)
        self._rng = np.random.default_rng(scenario_seed)

        self._ground_truth = GroundTruthEngine(targets=spec.ground_truth)
        self._algo = _AlgorithmBundle(spec, self._ground_truth.nameplate_ah, self._ground_truth.true_soc_pct)

        self._legacy_values: dict[str, float] = dict(spec.legacy_targets)
        self._method_history: dict[str, list[HistoryPoint]] = {mid: [] for mid in METHOD_META}
        self._register_history: dict[str, list[HistoryPoint]] = {"v": [], "i": [], "t": [], "soc": []}
        self._soc_series: list[float] = []
        self._soh_series: list[float] = []
        self._elapsed_days_series: list[float] = []
        self._latest: RegisterSample | None = None
        self._prev_method_value: dict[str, float] = {}

        self._warmup(spec)
        return Scenario(id=spec.id, name=spec.name, description=spec.description)

    def _warmup(self, spec: ScenarioSpec) -> None:
        now = datetime.now(timezone.utc)
        for step in range(WARMUP_STEPS):
            sample = self._ground_truth.tick(WARMUP_STEP_S, self._rng)
            self._run_cheap_algorithms(sample, WARMUP_STEP_S)
            self._soc_series.append(sample.soc)
            self._soh_series.append(self._current_soh_pct())
            self._elapsed_days_series.append(self._ground_truth.elapsed_s / SECONDS_PER_DAY)
            self._legacy_values = {
                mid: _legacy_walk(self._rng, self._legacy_values[mid], target, METHOD_META[mid])
                for mid, target in spec.legacy_targets.items()
            }
            t = now - timedelta(seconds=(WARMUP_STEPS - step) * WARMUP_STEP_S)
            self._record_register_history(t, sample)
            if step % 24 == 0:  # method-level history at daily resolution -- plenty for a Trends chart
                self._record_method_history(t)
            self._latest = sample

        for _ in range(WARMUP_FINE_STEPS):
            sample = self._ground_truth.tick(WARMUP_FINE_STEP_S, self._rng)
            self._run_cheap_algorithms(sample, WARMUP_FINE_STEP_S)
            self._soc_series.append(sample.soc)
            self._soh_series.append(self._current_soh_pct())
            self._elapsed_days_series.append(self._ground_truth.elapsed_s / SECONDS_PER_DAY)
            self._latest = sample

        self._algo.rainflow.update(self._soc_series)
        self._algo.rul.update(self._soh_series, self._elapsed_days_series)
        self._trim_series()
        self._record_method_history(now)
        self._prev_method_value = self._current_method_values()

    # ---- ticking --------------------------------------------------------------

    def tick(self) -> None:
        spec = SCENARIOS[self.scenario_id]
        self._prev_method_value = self._current_method_values()

        sample = self._ground_truth.tick(self.tick_seconds, self._rng)
        self._run_cheap_algorithms(sample, self.tick_seconds)
        self._soc_series.append(sample.soc)
        self._soh_series.append(self._current_soh_pct())
        self._elapsed_days_series.append(self._ground_truth.elapsed_s / SECONDS_PER_DAY)
        self._algo.rainflow.update(self._soc_series)
        self._algo.rul.update(self._soh_series, self._elapsed_days_series)
        self._trim_series()

        self._legacy_values = {
            mid: _legacy_walk(self._rng, self._legacy_values[mid], target, METHOD_META[mid])
            for mid, target in spec.legacy_targets.items()
        }

        now = datetime.now(timezone.utc)
        self._record_register_history(now, sample)
        self._record_method_history(now)
        self._latest = sample

    def _run_cheap_algorithms(self, sample: RegisterSample, dt_s: float) -> None:
        # M5 only sees coarse-grained samples (warm-up's hourly steps). At live-tick
        # spacing the true current barely moves within one tick (a 24h cycling
        # profile), so feeding it in would just be sensor noise -- see resistance.py.
        if dt_s >= RESISTANCE_MIN_DT_S:
            self._algo.resistance.update(sample.v, sample.i, sample.soc)
        r_hat = self._algo.resistance.r_hat_mohm
        self._algo.coulomb.update(sample.i, sample.soc, dt_s)
        self._algo.kalman.update(sample.v, sample.i, r_hat)
        self._algo.arrhenius.update(sample.t)
        self._algo.cell_balance.update(sample.cell_v)

    def _current_soh_pct(self) -> float:
        return min(100.0, 100.0 * self._algo.coulomb.capacity_est_ah / self._algo.coulomb.nameplate_ah)

    def _trim_series(self) -> None:
        for series in (self._soc_series, self._soh_series, self._elapsed_days_series):
            if len(series) > MAX_SERIES_LEN:
                del series[: len(series) - MAX_SERIES_LEN]
        for hist in self._register_history.values():
            if len(hist) > MAX_SERIES_LEN:
                del hist[: len(hist) - MAX_SERIES_LEN]

    # ---- computed method values -----------------------------------------------

    def _arrhenius_k(self) -> float:
        t_k = self._algo.arrhenius.t_smoothed_c + 273.15
        return math.exp(EA_OVER_R_K * (1.0 / T_REF_K - 1.0 / t_k))

    def _current_method_values(self) -> dict[str, float]:
        """Every method's current *raw* numeric value (pre-formatting)."""
        return {
            "m1": self._current_soh_pct(),
            "m2": self._algo.coulomb.fade_pct,
            "m3": self._arrhenius_k(),
            "m4": self._legacy_values["m4"],
            "m5": self._algo.resistance.r_hat_mohm,
            "m6": self._algo.rainflow.damage_fraction,
            "m7": self._algo.rul.median_years,
            "m8": self._algo.cell_balance.z_mv,
            "m9": self._legacy_values["m9"],
        }

    def _method_watch(self, method_id: str, value: float) -> bool:
        if method_id == "m1":
            return value < M1_SOH_WATCH_PCT
        if method_id == "m2":
            return value > M2_FADE_WATCH_PCT
        if method_id == "m3":
            return value > M3_K_WATCH
        if method_id == "m5":
            return value > M5_RESISTANCE_WATCH_MOHM
        if method_id == "m6":
            return value > M6_DAMAGE_WATCH
        if method_id == "m7":
            return value < M7_RUL_WATCH_YEARS
        if method_id == "m8":
            return self._algo.cell_balance.z_mv > 15.0
        spec = SCENARIOS[self.scenario_id]
        return method_id in spec.authored_watch  # m4, m9

    # ---- public reads -----------------------------------------------------------

    def get_methods(self) -> list[Method]:
        return [self._build_method(mid) for mid in METHOD_META]

    def get_method(self, method_id: str) -> Method | None:
        if method_id not in METHOD_META:
            return None
        return self._build_method(method_id)

    def _build_method(self, method_id: str) -> Method:
        meta = METHOD_META[method_id]
        values = self._current_method_values()
        value = values[method_id]
        watch = self._method_watch(method_id, value)
        prev = self._prev_method_value.get(method_id, value)
        trend = "flat"
        if value - prev > meta.noise_std:
            trend = "up"
        elif prev - value > meta.noise_std:
            trend = "down"
        return Method(
            id=method_id,
            watch=watch,
            short=meta.short,
            label=meta.label,
            value=meta.format(value),
            range_label=meta.range_label,
            message=meta.watch_message if watch else meta.ok_message,
            trend=trend,
            action=meta.watch_action if watch else meta.ok_action,
        )

    def get_health_score(self) -> HealthScore:
        spec = SCENARIOS[self.scenario_id]
        values = self._current_method_values()
        margins = {mid: _margin(mid, values[mid]) for mid in WEIGHTS}
        base = 100 * sum(WEIGHTS[mid] * margins[mid] for mid in WEIGHTS)

        any_watch = any(self._method_watch(mid, values[mid]) for mid in METHOD_META)
        display = base
        capped = any_watch or spec.fault_level
        if any_watch:
            display = min(display, 85.0)
        if spec.fault_level:
            display = min(display, 60.0)

        return HealthScore(
            score=round(display), methods_live=len(WEIGHTS), capped=capped, updated_at=datetime.now(timezone.utc)
        )

    def get_home_stats(self) -> HomeStats:
        sample = self._latest
        assert sample is not None  # set by activate_scenario's warmup before any read
        power_flow_w = sample.v * sample.i
        usable_wh = sample.v * self._algo.coulomb.capacity_est_ah
        runtime = max(15.0, min(600.0, usable_wh / max(abs(power_flow_w), 100.0) * 60))
        return HomeStats(
            soc=round(sample.soc, 1),
            power_flow_w=round(power_flow_w, 0),
            pack_temp_c=round(sample.t, 1),
            runtime_min=round(runtime, 0),
        )

    def get_registers(self) -> RegisterSnapshot:
        sample = self._latest
        assert sample is not None
        return RegisterSnapshot(
            v=sample.v,
            i=sample.i,
            t=sample.t,
            soc=sample.soc,
            cell_v=sample.cell_v,
            charge_cycles=sample.charge_cycles,
            charged_energy_wh=sample.charged_wh,
            discharged_energy_wh=sample.discharged_wh,
            nameplate_ah=sample.nameplate_ah,
            updated_at=datetime.now(timezone.utc),
        )

    def get_history(self, method_id: str, range_key: str) -> MethodHistory | None:
        if method_id not in METHOD_META:
            return None
        cutoff = datetime.now(timezone.utc) - timedelta(days=RANGE_DAYS[range_key])
        points = [p for p in self._method_history[method_id] if p.t >= cutoff]
        return MethodHistory(id=method_id, points=points)

    def get_register_history(self, range_key: str) -> RegisterHistory:
        cutoff = datetime.now(timezone.utc) - timedelta(days=RANGE_DAYS[range_key])
        return RegisterHistory(
            **{field: [p for p in points if p.t >= cutoff] for field, points in self._register_history.items()}
        )

    def get_tick_message(self) -> TickMessage:
        health = self.get_health_score()
        values = self._current_method_values()
        methods = [
            MethodTick(id=mid, value=METHOD_META[mid].format(values[mid]), watch=self._method_watch(mid, values[mid]))
            for mid in METHOD_META
        ]
        sample = self._latest
        assert sample is not None
        return TickMessage(
            health_score=health.score,
            home_stats=self.get_home_stats(),
            methods=methods,
            registers=RegisterTick(v=sample.v, i=sample.i, t=sample.t, soc=sample.soc, cell_v=sample.cell_v),
            ts=datetime.now(timezone.utc),
        )

    # ---- history recording -----------------------------------------------------

    def _record_register_history(self, t: datetime, sample: RegisterSample) -> None:
        self._register_history["v"].append(HistoryPoint(t=t, v=sample.v))
        self._register_history["i"].append(HistoryPoint(t=t, v=sample.i))
        self._register_history["t"].append(HistoryPoint(t=t, v=sample.t))
        self._register_history["soc"].append(HistoryPoint(t=t, v=sample.soc))

    def _record_method_history(self, t: datetime) -> None:
        for mid, value in self._current_method_values().items():
            self._method_history[mid].append(HistoryPoint(t=t, v=round(value, 4)))
