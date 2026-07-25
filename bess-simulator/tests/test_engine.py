import pytest

from bess_simulator.engine import SimulatorEngine

# (scenario_id, score_range, expected_capped, expected_band)
# Scores are no longer pinned exactly (v2: real estimation, not authored
# values) -- see docs/day1b-diagnostics-engine-design.md section 6. Ranges
# were set empirically against the actual engine, then re-verified.
SCENARIO_BANDS = [
    ("baseline", (90, 100), False, "Excellent"),
    ("cell-imbalance", (70, 89), True, "Good"),
    ("thermal-stress", (50, 69), True, "Watch"),
    ("capacity-fade", (50, 69), True, "Watch"),
    ("multi-fault", (10, 49), True, "Fault"),
]


def _band(score: int) -> str:
    if score >= 90:
        return "Excellent"
    if score >= 70:
        return "Good"
    if score >= 50:
        return "Watch"
    return "Fault"


@pytest.mark.parametrize("scenario_id,score_range,expected_capped,expected_band", SCENARIO_BANDS)
def test_health_score_lands_in_expected_band(scenario_id, score_range, expected_capped, expected_band):
    engine = SimulatorEngine(scenario_id=scenario_id, tick_seconds=4.0)
    health = engine.get_health_score()
    lo, hi = score_range
    assert lo <= health.score <= hi, f"{scenario_id}: score {health.score} outside expected range {score_range}"
    assert health.capped is expected_capped
    assert _band(health.score) == expected_band


def test_baseline_scenario_has_zero_flagged_methods():
    """The whole point of 'everything nominal' -- no method should cross a watch threshold."""
    engine = SimulatorEngine(scenario_id="baseline", tick_seconds=4.0)
    flagged = [m.id for m in engine.get_methods() if m.watch]
    assert flagged == []


def test_cell_imbalance_flags_only_m8():
    engine = SimulatorEngine(scenario_id="cell-imbalance", tick_seconds=4.0)
    flagged = {m.id for m in engine.get_methods() if m.watch}
    assert flagged == {"m8"}


def test_multi_fault_flags_several_methods():
    engine = SimulatorEngine(scenario_id="multi-fault", tick_seconds=4.0)
    flagged = [m.id for m in engine.get_methods() if m.watch]
    assert len(flagged) >= 4, f"expected 'several' flagged methods, got {flagged}"


def test_m5_stays_stable_across_many_live_ticks():
    """Regression test: M5's rolling window used to get fully replaced by
    live-tick-cadence samples spanning too little simulated time for the
    cycling current to show meaningful variance, corrupting the resistance
    regression and causing baseline to falsely flag watch. Should never
    happen now that M5 only samples coarse-cadence ticks (engine.py's
    RESISTANCE_MIN_DT_S)."""
    engine = SimulatorEngine(scenario_id="baseline", tick_seconds=4.0, seed=42)
    for _ in range(500):
        engine.tick()
        assert engine.get_method("m5").watch is False


def test_health_score_stable_across_many_live_ticks():
    """Companion to the M5 test above -- the score/band shouldn't wander
    just from live ticking within the same scenario."""
    engine = SimulatorEngine(scenario_id="cell-imbalance", tick_seconds=4.0, seed=42)
    initial_band = _band(engine.get_health_score().score)
    for _ in range(300):
        engine.tick()
        assert _band(engine.get_health_score().score) == initial_band


def test_activate_scenario_unknown_id_raises_keyerror(engine):
    with pytest.raises(KeyError):
        engine.activate_scenario("does-not-exist")


def test_scenario_result_independent_of_switch_history():
    """Regression test: activating a scenario must give the same result
    whether it's the first scenario this session or the fifth -- a scenario's
    warmup replay must depend only on (seed, scenario_id), not on what was
    active before it. See ISSUES.md #9 -- this used to be false."""
    fresh = SimulatorEngine(scenario_id="thermal-stress", tick_seconds=4.0, seed=123)
    fresh_score = fresh.get_health_score().score

    switched = SimulatorEngine(scenario_id="multi-fault", tick_seconds=4.0, seed=123)
    switched.activate_scenario("cell-imbalance")
    switched.activate_scenario("baseline")
    switched.activate_scenario("thermal-stress")
    switched_score = switched.get_health_score().score

    assert fresh_score == switched_score


def test_activate_scenario_switches_watch_state():
    """Switching scenarios must not leave stale flags from the previous one."""
    engine = SimulatorEngine(scenario_id="baseline", tick_seconds=4.0)
    engine.tick()
    engine.tick()
    assert engine.get_method("m8").watch is False
    engine.activate_scenario("cell-imbalance")
    assert engine.get_method("m8").watch is True


def test_get_methods_returns_nine_methods(engine):
    assert len(engine.get_methods()) == 9


def test_get_method_unknown_id_returns_none(engine):
    assert engine.get_method("m99") is None


def test_tick_moves_registers_and_records_history():
    engine = SimulatorEngine(scenario_id="baseline", tick_seconds=4.0, seed=7)
    history_len_before = len(engine.get_history("m1", "1yr").points)
    register_history_before = len(engine.get_register_history("1yr").v)
    engine.tick()
    assert len(engine.get_history("m1", "1yr").points) == history_len_before + 1
    assert len(engine.get_register_history("1yr").v) == register_history_before + 1


def test_get_history_unknown_method_returns_none(engine):
    assert engine.get_history("m99", "7d") is None


def test_get_history_range_filters_to_requested_window(engine):
    week = engine.get_history("m1", "7d").points
    year = engine.get_history("m1", "1yr").points
    assert len(week) < len(year)


def test_home_stats_pack_temp_matches_latest_register_sample(engine):
    stats = engine.get_home_stats()
    assert stats.pack_temp_c == round(engine._latest.t, 1)


def test_get_registers_shape(engine):
    registers = engine.get_registers()
    assert len(registers.cell_v) == 4
    assert registers.nameplate_ah > 0


def test_get_register_history_range_filters(engine):
    week = engine.get_register_history("7d")
    year = engine.get_register_history("1yr")
    assert len(week.soc) < len(year.soc)
