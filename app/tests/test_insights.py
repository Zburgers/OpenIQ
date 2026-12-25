import pytest

from openiq_app.config import DEV
from openiq_app.forms import load_features, load_form
from openiq_app.insights import limit_driver, make_insights, pace_drivers
from openiq_app.reports import form_params, score_session
from openiq_app.trace import make_trace


def dev_insights(pattern):
    form = {**load_form(DEV), "features": load_features()}
    params = form_params(form)
    observations = [
        {"correct": right, "skipped": False, "rt_ms": 1000, "response": item["solution"] if right else "0" * 20}
        for item, right in zip(form["scored"], pattern)
    ]
    final = score_session(form, observations, params)
    trace = make_trace(form, params, observations, final)
    return make_insights(form, params, trace), trace


def grouped(n, chance, result):
    """One rule group, without the drivers that need a real form to rescore."""
    from unittest.mock import patch

    form = {
        "scored": [{"item_id": str(i)} for i in range(n)],
        "features": {str(i): ["Rotation"] for i in range(n)},
    }
    rows = [
        {"n": i + 1, "rules": 2, "result": result, "chance": chance, "elements_off": 3, "rt_ms": 15}
        for i in range(n)
    ]
    with patch("openiq_app.insights.swing_drivers", return_value=[]):
        return make_insights(form, {}, rows)


@pytest.mark.parametrize(("n", "chance", "result", "kind"), [
    (3, 0.3, "correct", None),       # too few items
    (4, 0.76, "correct", None),      # less than one item from the model
    (4, 0.60, "correct", None),      # over one item, but within two standard errors
    (4, 0.49, "correct", "strength"),
    (4, 0.51, "wrong", "cost"),
    (4, 0.40, "wrong", None),
])
def test_group_needs_items_size_and_two_standard_errors(n, chance, result, kind):
    insights = grouped(n, chance, result)
    assert insights["by_rule"] == [{
        "rule": "Turning shapes", "plain": "Turn a shape by an angle.", "n": n,
        "correct": n if result == "correct" else 0, "expected": round(n * chance, 1),
    }]
    found = {driver["kind"] for driver in insights["drivers"] if driver["title"] == "Turning shapes"}
    assert found == ({kind} if kind else set())
    assert ("clearly stronger or weaker" in insights["headline"]) is (kind is None)


def test_costly_miss_and_best_solve_quote_a_real_rescore():
    insights, trace = dev_insights((0, 0, 1, 1, 1, 1))
    miss = next(driver for driver in insights["drivers"] if driver["title"].startswith("Most costly miss"))
    n = int(miss["title"].split()[-1])
    assert trace[n - 1]["result"] == "wrong"
    fixed = [0, 0, 1, 1, 1, 1]
    fixed[n - 1] = 1
    _, better = dev_insights(tuple(fixed))
    assert f"from {trace[-1]['iq_after']} to {better[-1]['iq_after']}" in miss["detail"]
    assert better[-1]["iq_after"] > trace[-1]["iq_after"]


def test_limit_and_pace_text_follow_the_counts():
    def row(rules, result, ms):
        return {"rules": rules, "result": result, "rt_ms": ms}

    rows = [row(1, "correct", 10_000)] * 5 + [row(5, "wrong", 40_000)] * 4 + [row(4, "skipped", 5)]
    assert limit_driver(rows)["evidence"] == "5 of 5 and 0 of 5 correct"
    skip, pace = pace_drivers(rows)
    assert skip["evidence"] == "1 puzzle skipped"
    assert "longer on the ones you missed" in pace["detail"] and "10 s when right, 40 s when wrong" in pace["evidence"]
    assert limit_driver(rows[:5]) is None
    level = [row(1, "correct", 1), row(1, "wrong", 1), row(4, "correct", 1), row(4, "wrong", 1)]
    assert limit_driver(level) is None
