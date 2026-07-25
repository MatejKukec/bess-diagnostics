"""Algorithm-level correctness tests, independent of scenario stories.

Each test feeds a synthetic, hand-computable signal to one algorithm and
checks the recovered estimate against the known ground truth -- these catch
estimator bugs (bias, wrong formula, unit slips) that scenario-level score
assertions can't isolate.
"""

import math

import numpy as np
import pytest

from bess_simulator.algorithms.arrhenius import ArrheniusAging
from bess_simulator.algorithms.coulomb import CoulombCounter
from bess_simulator.algorithms.kalman import SocKalmanFilter
from bess_simulator.algorithms.rainflow import RainflowDamageTracker, cycles_to_failure
from bess_simulator.algorithms.resistance import ResistanceEstimator
from bess_simulator.algorithms.rul import WienerRul
from bess_simulator.algorithms.spc import CellBalanceMonitor
from bess_simulator.registers import N_CELLS, ocv_from_soc


def test_resistance_estimator_recovers_known_resistance_under_ocv_drift():
    """The realistic case: SOC (and hence OCV) drifts from the same current
    causing the ohmic drop -- a naive single-variable fit would conflate them.

    Uses the real GroundTruthEngine (not a reimplementation) so this exercises
    the actual register-generation path, at the actual warm-up sampling cadence
    (hourly) -- see engine.py's RESISTANCE_MIN_DT_S for why cadence matters here.
    """
    from bess_simulator.registers import GroundTruthEngine, GroundTruthTargets

    rng = np.random.default_rng(5)
    true_r = 1.03
    targets = GroundTruthTargets(soh_pct=99.0, resistance_mohm=true_r, cell4_offset_mv=4.0, pack_temp_c=25.0)
    gt = GroundTruthEngine(targets=targets)
    est = ResistanceEstimator()
    for _ in range(3000):
        sample = gt.tick(3600.0, rng)
        r = est.update(sample.v, sample.i, sample.soc)
    assert abs(r - true_r) < 0.15, f"resistance estimate {r} too far from true {true_r}"


def test_coulomb_counter_recovers_known_capacity():
    cc = CoulombCounter(nameplate_ah=200.0, initial_capacity_ah=200.0)
    true_capacity = 180.0
    soc = 55.0
    for step in range(24 * 60):
        i = 15.0 * math.sin(2 * math.pi * step / 24.0)
        soc = max(5.0, min(95.0, soc + i / true_capacity * 100.0))
        est = cc.update(i, soc, dt_s=3600.0)
    assert abs(est - true_capacity) < 5.0


def test_kalman_filter_converges_despite_bad_initial_guess():
    rng = np.random.default_rng(1)
    kf = SocKalmanFilter(soc_est=30.0, variance=25.0)
    true_soc, true_r = 62.0, 1.1
    for _ in range(300):
        i = rng.normal(0, 8)
        ocv_true = N_CELLS * ocv_from_soc(true_soc)
        v = ocv_true + i * true_r / 1000.0 + rng.normal(0, 0.02)
        est, _var = kf.update(v, i, true_r)
    assert abs(est - true_soc) < 2.0


def test_arrhenius_k_is_unity_at_reference_temperature():
    a = ArrheniusAging(t_smoothed_c=25.0)
    k, _rate = a.update(25.0)
    assert abs(k - 1.0) < 0.01


def test_arrhenius_k_increases_with_temperature():
    a = ArrheniusAging(t_smoothed_c=45.0)
    k, _rate = a.update(45.0)
    assert k > 2.0


def test_rainflow_damage_matches_hand_computed_cycle_count():
    soc = []
    for _ in range(100):
        soc.extend([50.0, 20.0])  # 30% DoD, 100 full cycles
    soc.append(50.0)
    tracker = RainflowDamageTracker()
    d = tracker.update(soc)
    expected_d = min(1.0, 100 / cycles_to_failure(30.0))
    assert abs(d - expected_d) < 0.001


def test_wiener_rul_matches_hand_computed_linear_trend():
    rng = np.random.default_rng(3)
    true_mu = 0.05  # %/day
    days = list(range(200))
    soh = [99.0 - true_mu * d + rng.normal(0, 0.05) for d in days]
    rul = WienerRul()
    median, lo, hi = rul.update(soh, [float(d) for d in days])
    x_last = 100 - soh[-1]
    expected_years = ((20.0 - x_last) / true_mu) / 365.0
    assert lo <= expected_years <= hi or abs(median - expected_years) < 0.3


def test_cell_balance_monitor_flags_only_when_spread_exceeds_control_limit():
    healthy = CellBalanceMonitor()
    for _ in range(30):
        _, watch = healthy.update([3.34, 3.341, 3.339, 3.342])
    assert not watch

    imbalanced = CellBalanceMonitor()
    for _ in range(30):
        _, watch = imbalanced.update([3.34, 3.341, 3.339, 3.372])  # cell 4 +31mV
    assert watch


@pytest.mark.parametrize("dod,expected_min_cycles", [(10.0, 100_000), (100.0, 5_000)])
def test_cycles_to_failure_decreases_with_depth_of_discharge(dod, expected_min_cycles):
    assert cycles_to_failure(dod) >= expected_min_cycles
