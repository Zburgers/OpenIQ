import json

import pytest

from openiq_app.personality import items, match, score

HIGH = {"N": 60, "E": 100, "O": 105, "A": 105, "C": 105}
LOW = {"N": 100, "E": 60, "O": 70, "A": 70, "C": 60}


def test_every_type_is_complete_and_shares_add_up():
    pages = [match.type_page(key) for key in match.TYPE_KEYS]
    assert len({page["name"] for page in pages}) == 16
    assert sum(page["share"] for page in pages) == pytest.approx(100, abs=0.5)
    for page in pages:
        assert len(page["strengths"]) == 4 and len(page["watch"]) == 3
        assert all(page[key].strip() for key in ("tagline", "overview", "friends", "love", "work", "grow"))
        assert [len(page["matches"][mode]) for mode in ("friends", "love", "effort")] == [3, 3, 3]
        friends, effort = ({t["key"] for t in page["matches"][mode]} for mode in ("friends", "effort"))
        assert not friends & effort


def test_type_follows_the_reported_percentiles():
    answers = {item["id"]: 3 for item in items()["items"]}
    result = score(answers, 300_000)
    raw = {d["key"]: d["raw"] for d in result["domains"]}
    kind = match.describe(raw)
    shown = {d["key"]: d["percentile"] for d in result["domains"]}
    assert kind["key"] == "".join("H" if shown[d] >= 50 else "L" for d in "EOAC")
    assert {tuple(n["sides"]) for n in kind["near"]} == {match.SIDES[d] for d in "EOAC" if abs(shown[d] - 50) <= match.NEAR}


def test_rates_are_symmetric_and_ordered():
    assert match.rates(HIGH, LOW) == match.rates(LOW, HIGH)
    good, mixed, poor = match.rates(HIGH, HIGH), match.rates(HIGH, LOW), match.rates(LOW, LOW)
    assert good["love"] > mixed["love"] > poor["love"]
    assert good["work"] > mixed["work"] and good["friends"] > mixed["friends"]
    # Two alike people still click as friends, whatever their traits.
    assert poor["friends"] > mixed["friends"]
    assert all(1 <= value <= 99 for rates in (good, mixed, poor) for value in rates.values())


def test_match_tables_are_sorted_percentiles():
    for table in match._load("match.json")["quantiles"].values():
        assert len(table) == 99 and table == sorted(table)


def test_names_with_braces_are_plain_text():
    notes = match.compare(("{low}", HIGH), ("{high} \\1", LOW))["notes"]
    energy = next(n for n in notes if n["key"] == "E")
    assert energy["kind"] == "differ" and energy["text"].startswith("{low} wants more company than {high} \\1.")


def test_rating_somebody_uses_direction():
    bank = {item["id"]: item for item in match._load("items.json")}
    assert {d: len(ids) for d, ids in match.short_form().items()} == dict.fromkeys("NEOAC", 4)
    top = [5 if bank[n]["key"] == 1 else 1 for n, _ in match.RATING_ITEMS]
    assert min(match.rate_other(top).values()) > 90
    assert max(match.rate_other([6 - a for a in top]).values()) < 10
    for bad in ([], [3] * 19, [3] * 19 + [6], [3] * 19 + [True]):
        with pytest.raises(ValueError):
            match.rate_other(bad)
    assert json.dumps(match.rate_other([3] * 20))
