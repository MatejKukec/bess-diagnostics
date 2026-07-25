from bess_simulator.assistant import pattern_match_answer
from bess_simulator.engine import SimulatorEngine


def test_keyword_match_grounds_in_the_named_method_even_if_calm():
    engine = SimulatorEngine(scenario_id="baseline", tick_seconds=4.0)
    answer, citations = pattern_match_answer(
        "how's the internal resistance?", engine.get_methods(), engine.get_health_score()
    )
    assert citations == ["Internal Resistance"]
    assert "resistance" in answer.lower()


def test_no_keyword_falls_back_to_the_flagged_method():
    """cell-imbalance flags only m8 (Cell Balance) -- an unrelated question should
    still ground in it, per dev-plan §Day 3 AM ("keyed to whichever method is
    currently flagged")."""
    engine = SimulatorEngine(scenario_id="cell-imbalance", tick_seconds=4.0)
    answer, citations = pattern_match_answer("is everything okay?", engine.get_methods(), engine.get_health_score())
    assert citations == ["Cell Balance"]
    assert "balance" in answer.lower() or "drifting" in answer.lower()


def test_baseline_with_no_flags_and_no_keyword_cites_health_score():
    engine = SimulatorEngine(scenario_id="baseline", tick_seconds=4.0)
    answer, citations = pattern_match_answer("how are things?", engine.get_methods(), engine.get_health_score())
    assert citations == ["Health Score"]
    assert "no methods are currently flagged" in answer


def test_multi_fault_keyword_beats_a_different_flagged_method():
    """multi-fault flags several methods -- an explicit keyword should still win
    over the generic first-flagged fallback."""
    engine = SimulatorEngine(scenario_id="multi-fault", tick_seconds=4.0)
    answer, citations = pattern_match_answer(
        "what's my remaining life looking like?", engine.get_methods(), engine.get_health_score()
    )
    assert citations == ["Remaining Life"]
