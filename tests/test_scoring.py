from pycrap.scoring import (
    classify_risk,
    compute_crap,
    coverage_needed_for_threshold,
    recommend_action,
)


def test_compute_crap_known_values():
    # comp=5, cov=0 -> 25*1 + 5 = 30
    assert compute_crap(5, 0.0) == 30.0
    # comp=5, cov=1 -> 25*0 + 5 = 5
    assert compute_crap(5, 1.0) == 5.0
    # comp=10, cov=0.5 -> 100*0.125 + 10 = 22.5
    assert compute_crap(10, 0.5) == 22.5
    # comp=1, cov=0 -> 1*1 + 1 = 2
    assert compute_crap(1, 0.0) == 2.0


def test_compute_crap_clamps_inputs():
    assert compute_crap(0, -0.5) == 2.0
    assert compute_crap(5, 1.5) == 5.0


def test_classify_risk_bands():
    assert classify_risk(2.0) == "low"
    assert classify_risk(9.99) == "low"
    assert classify_risk(10.0) == "moderate"
    assert classify_risk(29.99) == "moderate"
    assert classify_risk(30.0) == "high"
    assert classify_risk(59.99) == "high"
    assert classify_risk(60.0) == "critical"


def test_coverage_needed_for_threshold():
    assert coverage_needed_for_threshold(5, 30.0) == 0.0
    assert coverage_needed_for_threshold(31, 30.0) is None
    needed = coverage_needed_for_threshold(10, 30.0)
    assert needed is not None
    assert compute_crap(10, needed) <= 30.05
    assert compute_crap(10, max(0.0, needed - 0.02)) > 30.0


def test_recommend_action():
    assert recommend_action(5, 1.0, 5.0, 30.0) == "ok"
    assert recommend_action(35, 1.0, 35.0, 30.0) == "refactor_required"
    assert recommend_action(10, None, 110.0, 30.0) == "measure_coverage_or_refactor"
    assert recommend_action(10, 0.0, 110.0, 30.0) == "add_tests"
    assert recommend_action(28, 0.0, 812.0, 30.0) == "refactor_and_test"
