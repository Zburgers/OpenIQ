import json
import re
from collections import Counter
from importlib.resources import files

import pytest

from openiq_app import personality


def _data(name):
    return json.loads(files(personality).joinpath(name).read_text(encoding="utf-8"))


def _answers(value=3):
    return dict.fromkeys(range(1, 121), value)


def _facets(result):
    return {facet["key"]: facet for domain in result["domains"] for facet in domain["facets"]}


@pytest.fixture
def norms():
    return {
        "n": 1,
        "source": {
            "text": "Test comparison group",
            "citation": "",
            "doi": "",
            "filters": "",
        },
        "facets": {
            f"{domain}{facet}": {"min": 4, "percentiles": list(range(10, 95, 5))}
            for domain in "NEOAC"
            for facet in range(1, 7)
        },
        "domains": {
            domain: {"min": 24, "percentiles": list(range(97))}
            for domain in "NEOAC"
        },
    }


def test_item_and_text_completeness():
    bank = _data("items.json")
    text = _data("text.json")
    expected_facets = [f"{domain}{facet}" for facet in range(1, 7) for domain in "NEOAC"]
    assert [item["facet"] for item in bank] == expected_facets * 4
    assert Counter(item["facet"] for item in bank) == dict.fromkeys(expected_facets, 4)
    assert [item["id"] for item in bank] == list(range(1, 121))
    assert len({item["text"] for item in bank}) == 120
    assert {item["key"] for item in bank} == {-1, 1}
    assert text.keys() == set(expected_facets) | set("NEOAC")
    for entry in text.values():
        assert entry.keys() == {"name", "low", "middle", "high"}
        assert all(value.strip() for value in entry.values())

    public = personality.items()
    assert public["version"] == personality.VERSION
    assert [value["value"] for value in public["scale"]] == [1, 2, 3, 4, 5]
    assert public["items"] == [{"id": item["id"], "text": item["text"]} for item in bank]


def test_keying_and_sums(norms):
    answers = _answers()
    answers[1] = 4  # Worry about things, positive N1
    answers[96] = 5  # Am not easily annoyed, negative N2
    result = personality.score(answers, 240_000, norms=norms)
    assert _facets(result)["N1"]["percentile"] == 55  # facet sum 13
    assert _facets(result)["N2"]["percentile"] == 40  # facet sum 10
    assert result["domains"][0]["raw"] == 71


def test_all_middle_answers(norms):
    result = personality.score(_answers(), 239_999, norms=norms)
    assert all(domain["raw"] == 72 for domain in result["domains"])
    assert all(facet["percentile"] == 50 for facet in _facets(result).values())
    assert result["highlights"] == ["No facet stands out clearly in this comparison."]
    assert result["quality"]["longest_same_answer_run"] == 120
    assert len(result["quality"]["notes"]) == 2


@pytest.mark.parametrize(("high", "domain_sum", "facet_percentile"), [(False, 24, 10), (True, 120, 90)])
def test_keyed_extremes(norms, high, domain_sum, facet_percentile):
    answers = {item["id"]: 5 if (item["key"] == 1) == high else 1 for item in _data("items.json")}
    result = personality.score(answers, 240_000, norms=norms)
    assert all(domain["raw"] == domain_sum for domain in result["domains"])
    assert all(facet["percentile"] == facet_percentile for facet in _facets(result).values())
    assert len(result["highlights"]) == 5
    assert all(" of 100). You " in text for text in result["highlights"])


@pytest.mark.parametrize(
    "answers",
    [
        {},
        {key: 3 for key in range(1, 120)},
        _answers() | {121: 3},
        _answers() | {"1": 3},
        _answers() | {1: 0},
        _answers() | {1: 6},
        _answers() | {1: "3"},
        _answers() | {1: True},
        _answers() | {1: 3.0},
        _answers() | {1: None},
        {True: 3, **{key: 3 for key in range(2, 121)}},
    ],
)
def test_invalid_answers(answers, norms):
    with pytest.raises(ValueError):
        personality.score(answers, 300_000, norms=norms)


@pytest.mark.parametrize(
    ("table_value", "percentile", "level"),
    [(0.2, 1, "low"), (29, 29, "low"), (30, 30, "middle"),
     (70, 70, "middle"), (70.6, 71, "high"), (99.7, 99, "high")],
)
def test_percentile_table_lookup(norms, table_value, percentile, level):
    norms["facets"]["N1"]["percentiles"][12 - 4] = table_value
    facet = _facets(personality.score(_answers(), 240_000, norms=norms))["N1"]
    assert facet["percentile"] == percentile
    assert facet["level"] == level


@pytest.mark.parametrize(("run", "notes"), [(14, 0), (15, 1)])
def test_run_note_threshold_and_item_order(norms, run, notes):
    answers = {
        key: 3 if key <= run else key % 2 + 1
        for key in range(120, 0, -1)
    }
    quality = personality.score(answers, 240_000, norms=norms)["quality"]
    assert quality["longest_same_answer_run"] == run
    assert len(quality["notes"]) == notes


def test_production_norms_and_wording():
    norms = _data("norms.json")
    result = personality.score(_answers(), 240_000)
    assert result["reference"]["n"] == norms["n"]
    assert result["reference"]["filters"] == norms["source"]["filters"]
    assert result["domains"][0]["name"] == "Emotional sensitivity (Neuroticism)"
    assert _facets(result)["N3"]["name"] == "Low mood"
    assert any("not a clinical measure" in line for line in result["limitations"])
    language = json.dumps([_data("text.json"), personality.items(), result]).lower()
    language = language.replace("not a diagnosis", "")
    assert not re.search(r"\b(disorder|diagnosis|gifted)\b", language)
