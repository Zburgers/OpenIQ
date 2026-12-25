import json
from math import isfinite

import numpy as np
import pytest

from openiq_scoring import ItemParams, NoEstimate, ScoringError, score
from openiq_scoring import test_information as information
from sandbox import FAMILIES, PROBES, model_for, read_sandbox

FORM, PARAMS, PATTERNS = read_sandbox()


def run(family, responses):
    return score(FORM, model_for(family), PARAMS[family], responses)


@pytest.mark.parametrize("family", FAMILIES)
def test_t1_all_correct(family):
    result = run(family, PATTERNS["SBX-S02"][1])
    assert isfinite(result.theta_eap) and result.theta_eap > 0
    assert isfinite(result.theta_map) and result.theta_map > 0
    assert 0 < result.se_eap < 1
    assert result.ci95[0] < result.theta_eap < result.ci95[1]


@pytest.mark.parametrize("family", FAMILIES)
def test_t2_all_wrong(family):
    result = run(family, PATTERNS["SBX-S01"][1])
    correct = run(family, PATTERNS["SBX-S02"][1])
    assert isfinite(result.theta_eap) and result.theta_eap < 0
    assert isfinite(result.theta_map) and result.theta_map < 0
    assert 0.5 < result.se_eap / correct.se_eap < 2


@pytest.mark.parametrize("family", FAMILIES)
def test_t3_mixed_patterns_order_on_average(family):
    mixed = [
        (theta, run(family, answers).theta_eap)
        for theta, answers in PATTERNS.values()
        if len(answers) == 5 and 0 < sum(answers.values()) < 5
    ]
    low = [eap for theta, eap in mixed if theta < 0]
    high = [eap for theta, eap in mixed if theta > 0]
    assert len(low) > 1 and len(high) > 1
    assert np.mean(low) < np.mean(high)


@pytest.mark.parametrize("family", FAMILIES)
def test_t4_missing_matches_subset_and_no_estimate(family):
    answers = PATTERNS["SBX-S19"][1]
    result = run(family, answers)
    subset = score(
        dict(FORM, item_ids=list(answers)),
        model_for(family),
        {item: PARAMS[family][item] for item in answers},
        answers,
    )
    assert (result.n_observed, result.n_total) == (3, 5)
    assert subset.n_total == 3
    assert result.to_dict() == dict(subset.to_dict(), n_total=5)
    assert run(family, PATTERNS["SBX-S20"][1]) == NoEstimate("no observed items")


@pytest.mark.parametrize("value", [2, -1, True, False, 0.0, 1.0, "1", None, np.bool_(True)])
def test_t5_invalid_response(value):
    with pytest.raises(ScoringError, match="^invalid_response$") as error:
        run("2PL", {FORM["item_ids"][0]: value})
    assert error.value.code == "invalid_response"


def test_t5_unknown_item():
    with pytest.raises(ScoringError, match="^unknown_item$"):
        run("2PL", {"SBX-UNKNOWN": 0})


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("subject", ["SBX-S01", "SBX-S02"])
def test_t6_edge_shrinkage_and_uncertainty(family, subject):
    theta, answers = PATTERNS[subject]
    result = run(family, answers)
    lo, hi = result.ci95
    assert 0 < result.theta_eap / theta < 1
    assert hi - lo > 2
    report = result.to_dict()
    assert report["se_eap"] > 0 and report["ci95"] == [lo, hi]


def result_bytes(result):
    return json.dumps(result.to_dict(), allow_nan=False).encode()


@pytest.mark.parametrize("family", FAMILIES)
def test_t7_determinism(family):
    answers = PATTERNS["SBX-S19"][1]
    first = result_bytes(run(family, answers))
    assert first == result_bytes(run(family, answers))
    assert first == result_bytes(run(family, dict(reversed(list(answers.items())))))


def test_t8_families_and_versions():
    answers = PATTERNS["SBX-S19"][1]
    results = [run(family, answers) for family in FAMILIES]
    assert all(isfinite(result.theta_eap) for result in results)
    assert len({result.theta_eap for result in results}) == len(FAMILIES)
    for result, family in zip(results, FAMILIES):
        assert result.model_id == f"SBX-{family}"
        assert result.model_version == "1"
        assert result.form_id == FORM["form_id"]
        assert result.form_version == FORM["form_version"]
        assert result.param_hash == model_for(family)["param_hash"]
        assert result.manifest_hash == FORM["manifest_hash"]


@pytest.mark.parametrize("family,export", [("1PL", "2PL"), ("1PL", "3PL"), ("2PL", "3PL"), ("SBX-UNKNOWN", "1PL")])
def test_t8_rejects_mismatch(family, export):
    with pytest.raises(ScoringError, match="^param_family_mismatch$"):
        score(FORM, model_for(family), PARAMS[export], PATTERNS["SBX-S19"][1])


@pytest.mark.parametrize("difficulty,expected_bound,flags", [(7, 10, ()), (20, 16, ("grid_overflow",))])
def test_t9_grid_expansion_and_cap(difficulty, expected_bound, flags):
    item = FORM["item_ids"][0]
    result = score(
        dict(FORM, item_ids=[item]),
        model_for("2PL"),
        {item: ItemParams(a=30, b=difficulty)},
        {item: 1},
    )
    assert result.grid_bounds == (-expected_bound, expected_bound)
    assert result.flags == flags
    assert 6 < result.theta_eap < expected_bound

    # Independently evaluate the tail rule and the reported integration error.
    means = []
    for step in (0.01, 0.005):
        grid = np.linspace(-expected_bound, expected_bound, round(2 * expected_bound / step) + 1)
        density = np.exp(-grid**2 / 2) / (1 + np.exp(np.minimum(-30 * (grid - difficulty), 700)))
        weights = density / density.sum()
        means.append(float(np.dot(weights, grid)))
        if step == 0.01:
            assert bool(weights[0] + weights[-1] >= 1e-6) == bool(flags)
    assert result.num_err == pytest.approx(abs(means[1] - means[0]), abs=1e-12)


def test_t10_metadata_isolation():
    answers = PATTERNS["SBX-S19"][1]

    def score_session(session):
        return result_bytes(run("2PL", session["responses"]))

    desktop = {"responses": answers, "rt_ms": 100, "device": "desktop", "focus_loss_count": 0}
    touch = {"responses": answers, "rt_ms": 9000, "device": "touch", "focus_loss_count": 4}
    assert score_session(desktop) == score_session(touch)
    with pytest.raises(TypeError):
        score(FORM, model_for("2PL"), PARAMS["2PL"], answers, rt_ms=100)


@pytest.mark.parametrize("family", FAMILIES)
def test_information_matches_analytic_formula(family):
    expected = np.zeros(len(PROBES))
    for item in PARAMS[family].values():
        core = 1 / (1 + np.exp(-item.a * (np.asarray(PROBES) - item.b)))
        p = item.c + (1 - item.c) * core
        derivative = (1 - item.c) * item.a * core * (1 - core)
        expected += derivative**2 / (p * (1 - p))
    np.testing.assert_allclose(information(PARAMS[family], PROBES), expected, rtol=0, atol=1e-12)
