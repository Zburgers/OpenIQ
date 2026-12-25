from statistics import NormalDist

from openiq_app.iq import estimate_iq


def test_iq_anchor_and_measurement_range_against_independent_calculation():
    theta, se = 1.37, 0.47
    iq = estimate_iq(theta, se, 4, 6)
    expectation = 110 + 13 * (1.37 - 0.3) / 0.9
    sd = 13 * 0.47 / 0.9
    reference = NormalDist(expectation, sd)
    assert iq["estimate"] == round(expectation)
    assert iq["percentile"] == round(100 * NormalDist(100, 15).cdf(expectation))
    assert iq["measurement_only_range95"] == [
        round(reference.inv_cdf(0.025)), round(reference.inv_cdf(0.975)),
    ]
    assert iq["range95"][0] < iq["measurement_only_range95"][0]
    assert iq["range95"][1] > iq["measurement_only_range95"][1]
    assert [row["estimate"] for row in iq["sensitivity"]] == [round(expectation - 8), round(expectation + 6)]


def test_iq_is_deterministic_and_monotone_at_fixed_se():
    results = [estimate_iq(theta, 0.4, 4, 6) for theta in (-2, -1, 0, 1, 2)]
    assert results == [estimate_iq(theta, 0.4, 4, 6) for theta in (-2, -1, 0, 1, 2)]
    assert all(before["estimate"] < after["estimate"] for before, after in zip(results, results[1:]))
    for bound in (0, 1):
        assert all(before["range95"][bound] < after["range95"][bound] for before, after in zip(results, results[1:]))
    zero_se = estimate_iq(0.3, 0, 4, 6)
    assert zero_se["measurement_only_range95"] == [110, 110]
    assert zero_se["range95"][0] < 110 < zero_se["range95"][1]
