from lab.drift import drift_level, psi


def test_psi_is_zero_for_identical_distributions():
    distribution = {"giao_tre": 0.5, "hang_hong": 0.5}
    assert psi(distribution, distribution) == 0.0


def test_psi_handles_missing_categories_and_classifies_drift():
    value = psi({"giao_tre": 1.0}, {"hang_hong": 1.0})
    assert value > 0.2
    assert drift_level(value) == "drift"
