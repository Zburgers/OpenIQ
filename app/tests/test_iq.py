from statistics import NormalDist

import numpy as np
import pytest

from openiq_app.iq import estimate_iq
from openiq_scoring import ItemParams, posterior, score

COUNTS = {"n_correct": 4, "n_skipped": 0, "n_observed": 6, "n_total": 6}


def normal_grid(theta, se):
    thetas = np.arange(-800, 801) / 100
    weights = np.exp(-((thetas - theta) ** 2) / (2 * se**2))
    return thetas, weights / weights.sum()


def estimate(theta, se=0.4, **counts):
    return estimate_iq(theta, normal_grid(theta, se), **{**COUNTS, **counts})


def test_iq_anchor_and_measurement_range_against_independent_calculation():
    iq = estimate(1.37, 0.47)
    expectation = 110 + 13 * (1.37 - 0.3) / 0.9
    reference = NormalDist(expectation, 13 * 0.47 / 0.9)
    assert iq["estimate"] == round(expectation)
    assert iq["percentile"] == round(100 * NormalDist(100, 15).cdf(expectation))
    assert iq["measurement_only_range95"] == [round(reference.inv_cdf(0.025)), round(reference.inv_cdf(0.975))]
    assert iq["range95"][0] < iq["measurement_only_range95"][0]
    assert iq["range95"][1] > iq["measurement_only_range95"][1]
    assert [row["estimate"] for row in iq["sensitivity"]] == [round(expectation - 8), round(expectation + 6)]


def test_iq_is_deterministic_and_monotone():
    results = [estimate(theta) for theta in (-2, -1, 0, 1, 2)]
    assert results == [estimate(theta) for theta in (-2, -1, 0, 1, 2)]
    for low, high in zip(results, results[1:]):
        assert low["estimate"] < high["estimate"]
        assert all(low["range95"][bound] < high["range95"][bound] for bound in (0, 1))


def test_range_follows_a_skewed_posterior_not_a_normal_one():
    """All right on easy items: the true posterior leans high, so compare with direct sampling from it."""
    params = {str(n): ItemParams(1.5, -1 + n / 4) for n in range(6)}
    form = {"form_id": "f", "form_version": "1", "manifest_hash": "h", "item_ids": list(params)}
    model = {"model_id": "m", "model_version": "1", "family": "2PL", "param_hash": "p"}
    result = score(form, model, params, dict.fromkeys(params, 1))
    grid = posterior(params, dict.fromkeys(params, 1), result.grid_bounds)
    assert float((grid[0] * grid[1]).sum()) == pytest.approx(result.theta_eap)
    iq = estimate_iq(result.theta_eap, grid, n_correct=6, n_skipped=0, n_observed=6, n_total=6)
    rng = np.random.default_rng(9)
    n = 400_000
    theta = rng.choice(grid[0], size=n, p=grid[1])
    direct = rng.normal(110, 5, n) + rng.normal(13, 1.5, n) * (theta - rng.normal(0.3, 0.2, n)) / rng.normal(0.9, 0.1, n)
    assert iq["range95"] == pytest.approx(np.quantile(direct, [0.025, 0.975]), abs=1.2)


@pytest.mark.parametrize(("counts", "ceiling", "floor"), [
    ({"n_correct": 6}, True, False),
    ({"n_correct": 1, "n_observed": 1}, False, False),
    ({"n_correct": 0}, False, True),
    ({"n_correct": 0, "n_observed": 1}, False, False),
    ({"n_correct": 0, "n_skipped": 6}, False, False),
])
def test_limits_need_every_item_answered(counts, ceiling, floor):
    iq = estimate(0.5, **counts)
    assert (iq["at_ceiling"], iq["at_floor"]) == (ceiling, floor)
