"""Ground-truth battery physics + noisy register sampling.

This is the layer beneath the diagnostic algorithms: a small physical model
that `algorithms/` never sees directly — it only sees noisy register readings
sampled from it, same as a real BMS only sees register reads, never the
battery's true internal state.

Slow physical quantities (SOH, resistance, cell imbalance, pack temp) move on
a single curve: they interpolate from a "fresh, just-commissioned" reference
toward the scenario's target over `WARMUP_DAYS` of simulated time, then hold
at the target (plus small ongoing noise) for as long as the process runs.
This is what gives the recursive estimators (Kalman filter, EWMA trackers,
the rainflow/Wiener regressions) an actual trend to converge on and extrapolate
from, rather than a flat, trend-free constant from tick one.

Sign convention: current `i` is positive while charging, negative while
discharging. Terminal voltage rises above OCV under charge current and sags
below it under discharge current: `v = ocv + i * r / 1000`.
"""

import math
from dataclasses import dataclass

import numpy as np

N_CELLS = 4
SECONDS_PER_DAY = 86400.0
WARMUP_DAYS = 365.0
CYCLE_PERIOD_S = SECONDS_PER_DAY  # one charge/discharge cycle per simulated day
# Deliberately NOT a divisor/multiple of the 3600s warmup step or the 4s live-tick
# step — if it were, every sample would land at the same pulse phase (a sustained
# bias instead of a rare transient). This was a real bug: 900s aliased perfectly
# against the hourly warmup, biasing current the same direction for a simulated
# year and pinning SOC against its ceiling.
PULSE_INTERVAL_S = 917.0  # a brief load-step roughly every 15 simulated minutes
PULSE_DURATION_S = 10.0  # switching on/off, not part of the smooth solar-charge curve
PULSE_AMPLITUDE_A = 8.0  # alternates sign each pulse -- real Δi event for M5 to key off

# Per-cell OCV-SOC curve — a plausible LFP-like shape (flat middle plateau),
# standing in for "ECM params from pulse-test/datasheet" per the spec. Not a
# real cell's measured curve.
_OCV_SOC_POINTS = np.array([0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100], dtype=float)
_OCV_VOLTAGE_POINTS = np.array([3.00, 3.20, 3.27, 3.30, 3.32, 3.33, 3.35, 3.38, 3.42, 3.48, 3.65])

# "Fresh, just-commissioned" reference — same for every scenario; each
# scenario's target is where the pack has drifted to by "now."
FRESH_SOH_PCT = 99.5
FRESH_RESISTANCE_MOHM = 1.0
FRESH_CELL4_OFFSET_MV = 2.0
FRESH_PACK_TEMP_C = 25.0


def ocv_from_soc(soc_pct: float) -> float:
    """Per-cell open-circuit voltage at a given SOC, via the OCV-SOC curve."""
    return float(np.interp(soc_pct, _OCV_SOC_POINTS, _OCV_VOLTAGE_POINTS))


def soc_from_ocv(ocv_v: float) -> float:
    """Inverse of `ocv_from_soc` — how M1 turns a measured/estimated OCV back into SOC."""
    return float(np.interp(ocv_v, _OCV_VOLTAGE_POINTS, _OCV_SOC_POINTS))


def _lerp(a: float, b: float, frac: float) -> float:
    return a + (b - a) * frac


def _load_step_pulse_avg(elapsed_s: float, dt_s: float) -> float:
    """Time-averaged ±PULSE_AMPLITUDE_A load pulse over [elapsed_s - dt_s, elapsed_s].

    Stands in for a real household load transient (an appliance switching on
    or off) — the smooth daily sine alone has no fast current changes at any
    sampling rate, which is unrealistic and gives M5's resistance estimator
    (a real transient-response technique) nothing genuine to key off.

    Must be time-averaged, not point-sampled: at live-tick granularity
    (dt_s << PULSE_DURATION_S) that reduces to ~the instantaneous value, which
    is what gives M5 a sharp, genuine transient to key off. But at warm-up
    granularity (dt_s >> PULSE_INTERVAL_S), point-sampling is a real bug — if
    the sampled instant happens to land inside a 10-second pulse window, a
    naive implementation applies the full pulse current as if it had run for
    the *entire* dt_s step (e.g. treating an 8A/10s blip as an 8A/hour load),
    corrupting that step's current and SOC integration by orders of
    magnitude. Time-averaging makes both regimes correct from one formula.
    """
    if dt_s <= 0:
        return 0.0
    start = elapsed_s - dt_s
    total = 0.0
    t = start
    while t < elapsed_s:
        cycle_index = int(t // PULSE_INTERVAL_S)
        cycle_start = cycle_index * PULSE_INTERVAL_S
        segment_end = min(elapsed_s, cycle_start + PULSE_INTERVAL_S)
        pulse_end = cycle_start + PULSE_DURATION_S
        if t < pulse_end:
            active_end = min(segment_end, pulse_end)
            sign = 1.0 if cycle_index % 2 == 0 else -1.0
            total += sign * PULSE_AMPLITUDE_A * (active_end - t)
        t = segment_end
    return total / dt_s


@dataclass
class GroundTruthTargets:
    """What a scenario authors — the physical state it's steering the battery toward."""

    soh_pct: float
    resistance_mohm: float
    cell4_offset_mv: float
    pack_temp_c: float
    noise_level: float = 1.0  # scales sensor noise; 1.0 = normal


@dataclass
class RegisterSample:
    """One tick's worth of simulated register reads — plain dataclass, not a wire model."""

    v: float  # pack terminal voltage, V
    i: float  # pack current, A (+ = charging)
    t: float  # pack temperature, °C
    soc: float  # %
    cell_v: list[float]  # per-cell voltages, V
    charge_cycles: float
    charged_wh: float
    discharged_wh: float
    nameplate_ah: float


@dataclass
class GroundTruthEngine:
    """Owns the hidden physical state and produces noisy register samples from it."""

    targets: GroundTruthTargets
    nameplate_ah: float = 200.0
    current_amplitude_c_rate: float = 0.033  # ~25% daily DoD swing (sine half-cycle integral = c*(24/pi))

    true_soc_pct: float = 55.0
    elapsed_s: float = 0.0
    charge_cycles: float = 0.0
    charged_wh: float = 0.0
    discharged_wh: float = 0.0

    def tick(self, dt_s: float, rng: np.random.Generator) -> RegisterSample:
        """Advance simulated time by `dt_s` seconds and sample noisy registers."""
        nl = self.targets.noise_level
        self.elapsed_s += dt_s
        frac = min(1.0, self.elapsed_s / (WARMUP_DAYS * SECONDS_PER_DAY))

        soh_pct = _lerp(FRESH_SOH_PCT, self.targets.soh_pct, frac) + rng.normal(0.0, 0.05 * nl)
        resistance_mohm = max(
            0.5, _lerp(FRESH_RESISTANCE_MOHM, self.targets.resistance_mohm, frac) + rng.normal(0.0, 0.005 * nl)
        )
        cell4_offset_mv = max(
            0.0, _lerp(FRESH_CELL4_OFFSET_MV, self.targets.cell4_offset_mv, frac) + rng.normal(0.0, 0.5 * nl)
        )
        pack_temp_c = _lerp(FRESH_PACK_TEMP_C, self.targets.pack_temp_c, frac) + rng.normal(0.0, 0.15 * nl)

        amplitude_a = self.current_amplitude_c_rate * self.nameplate_ah
        i_true = amplitude_a * math.sin(2 * math.pi * self.elapsed_s / CYCLE_PERIOD_S) + _load_step_pulse_avg(
            self.elapsed_s, dt_s
        )
        i_measured = i_true + rng.normal(0.0, 0.08 * nl)

        effective_capacity_ah = self.nameplate_ah * soh_pct / 100.0
        d_soc = i_true * (dt_s / 3600.0) / effective_capacity_ah * 100.0
        self.true_soc_pct = float(np.clip(self.true_soc_pct + d_soc, 5.0, 95.0))
        soc_measured = float(np.clip(self.true_soc_pct + rng.normal(0.0, 0.3 * nl), 0.0, 100.0))

        pack_ocv = N_CELLS * ocv_from_soc(self.true_soc_pct)
        v_true = pack_ocv + i_true * resistance_mohm / 1000.0
        v_measured = v_true + rng.normal(0.0, 0.005 * nl)

        t_measured = pack_temp_c + rng.normal(0.0, 0.1 * nl)

        per_cell_v = v_measured / N_CELLS
        cell_v = [per_cell_v + rng.normal(0.0, 0.003 * nl) for _ in range(N_CELLS)]
        cell_v[N_CELLS - 1] += cell4_offset_mv / 1000.0

        self.charge_cycles += abs(i_true) * (dt_s / 3600.0) / (2 * self.nameplate_ah)
        if i_true > 0:
            self.charged_wh += v_true * i_true * (dt_s / 3600.0)
        else:
            self.discharged_wh += v_true * abs(i_true) * (dt_s / 3600.0)

        return RegisterSample(
            v=round(v_measured, 3),
            i=round(i_measured, 3),
            t=round(t_measured, 2),
            soc=round(soc_measured, 2),
            cell_v=[round(c, 4) for c in cell_v],
            charge_cycles=round(self.charge_cycles, 3),
            charged_wh=round(self.charged_wh, 1),
            discharged_wh=round(self.discharged_wh, 1),
            nameplate_ah=self.nameplate_ah,
        )
