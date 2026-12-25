"""Sixteen summary types and match rates, both built on the five measured traits.

The trait percentiles are the measurement. A type is a name for which side of the middle four of them fall on.
A match rate says how a pair compares with random pairs from the norm data. The evidence it uses is weak:

- Love: weights are the partner correlations with relationship satisfaction in Malouff et al. (2010), 19 samples,
  3,848 people. Being alike adds little (Dyrenforth et al., 2010), so it gets a token weight.
- Friends: people pick friends with similar openness, extraversion and agreeableness (Selfhout et al., 2010).
- Work: the least agreeable member, and average conscientiousness and openness (Bell, 2007).

The love weights are published. How the friends and work parts are weighted is our own judgement.
"""

from bisect import bisect_right
from functools import cache
from itertools import product
import json
import re
from importlib.resources import files

TYPE_KEYS = tuple("".join(letters) for letters in product("HL", repeat=4))  # extraversion, openness, agreeableness, conscientiousness
TYPE_TRAITS = "EOAC"
SIDES = {
    "E": ("Outgoing", "Reserved"), "O": ("Curious", "Practical"),
    "A": ("Warm", "Direct"), "C": ("Organised", "Flexible"), "N": ("Sensitive", "Steady"),
}
MODES = {"love": "Love", "friends": "Friendship", "work": "Working together"}
LOVE = {"N": -0.22, "A": 0.15, "C": 0.12, "E": 0.06, "O": 0.03}
NEAR = 8  # percentile points from the middle where a type could easily flip

# Four IPIP statements for each trait, reworded for rating somebody else, as (item id, text).
# Item ids lead to the trait and direction in items.json. Chosen for things other people can see.
RATING_ITEMS = (
    (2, "Makes friends easily"), (14, "Loves to help others"), (10, "Likes to tidy up"),
    (1, "Worries about things"), (3, "Has a vivid imagination"),
    (67, "Prefers to be alone"), (79, "Insults people"), (25, "Is always prepared"),
    (91, "Gets stressed out easily"), (48, "Prefers to stick with familiar things"),
    (37, "Talks to a lot of different people at parties"), (44, "Is concerned about others"), (85, "Wastes time"),
    (116, "Remains calm under pressure"), (23, "Loves to read challenging material"),
    (12, "Takes charge"), (19, "Loves a good fight"), (50, "Does more than what is expected"),
    (6, "Gets angry easily"), (53, "Avoids philosophical discussions"),
)


@cache
def _load(name):
    return json.loads(files(__package__).joinpath(name).read_text(encoding="utf-8"))


def _bank():
    return {item["id"]: item for item in _load("items.json")}


def short_form():
    """The rating statements by trait: {trait: [item id]}."""
    bank = _bank()
    return {d: [n for n, _ in RATING_ITEMS if bank[n]["facet"][0] == d] for d in "NEOAC"}


# ---------- types

def _percentile(trait, raw):
    reference = _load("norms.json")["domains"][trait]
    return max(1, min(99, round(reference["percentiles"][raw - reference["min"]])))


def type_key(percentiles):
    return "".join("H" if percentiles[d] >= 50 else "L" for d in TYPE_TRAITS)


def _side(trait, letter):
    return SIDES[trait][letter == "L"]


def type_card(key):
    text = _load("types.json")["types"][key]
    return {
        "key": key, "name": text["name"], "tagline": text["tagline"],
        "traits": [_side(d, letter) for d, letter in zip(TYPE_TRAITS, key)],
        "share": _load("match.json")["types"][key]["share"],
    }


def _ranked(scores):
    """Type keys for one mode, best first."""
    return sorted(scores, key=lambda key: -scores[key])


def _matches(z):
    """The types whose average member fits this person best, and least well, as friends and in love."""
    averages = _load("match.json")["types"]
    scores = {key: raw_scores(z, row["z"]) for key, row in averages.items()}
    friends = _ranked({key: score["friends"] for key, score in scores.items()})
    love = _ranked({key: score["love"] for key, score in scores.items()})
    return {
        "friends": [type_card(key) for key in friends[:3]],
        "love": [type_card(key) for key in love[:3]],
        "effort": [type_card(key) for key in friends[:-4:-1]],
    }


def type_page(key):
    """Everything about one type, using its average member for the matches."""
    text = _load("types.json")
    return {**type_card(key), **text["types"][key], "matches": _matches(_load("match.json")["types"][key]["z"])}


def all_types():
    return [type_card(key) for key in TYPE_KEYS]


def describe(raw):
    """The type for one person's raw trait scores."""
    percentiles = {d: _percentile(d, raw[d]) for d in "NEOAC"}
    key = type_key(percentiles)
    near = []
    for index, trait in enumerate(TYPE_TRAITS):
        if abs(percentiles[trait] - 50) <= NEAR:
            other = key[:index] + ("L" if key[index] == "H" else "H") + key[index + 1:]
            near.append({"sides": list(SIDES[trait]), "percentile": percentiles[trait], "type": type_card(other)})
    text = _load("types.json")
    stress = "H" if percentiles["N"] >= 50 else "L"
    return {
        **type_page(key), "matches": _matches(z_scores(raw)), "near": near,
        "stress": {"side": _side("N", stress), "text": text["stress"][stress]},
    }


# ---------- pairs

def z_scores(raw):
    domains = _load("norms.json")["domains"]
    return {d: (raw[d] - domains[d]["mean"]) / domains[d]["sd"] for d in "NEOAC"}


def raw_scores(a, b):
    """Unscaled fit for each mode. Takes z scores, as numbers or as arrays."""
    apart = {d: abs(a[d] - b[d]) for d in "NEOAC"}
    mean = {d: (a[d] + b[d]) / 2 for d in "NEOAC"}
    lowest = {d: mean[d] - apart[d] / 2 for d in "NEOAC"}
    return {
        "love": sum(weight * mean[d] for d, weight in LOVE.items()) - 0.02 * sum(apart.values()) / 5,
        "friends": 0.15 * mean["A"] - 0.4 * apart["O"] - 0.3 * apart["E"] - 0.3 * apart["A"],
        "work": 0.4 * lowest["A"] + 0.4 * mean["C"] + 0.2 * mean["O"],
    }


def rates(raw_a, raw_b):
    """Percent of random pairs that fit less well than this one, for each mode."""
    tables = _load("match.json")["quantiles"]
    scores = raw_scores(z_scores(raw_a), z_scores(raw_b))
    return {mode: max(1, min(99, bisect_right(tables[mode], score))) for mode, score in scores.items()}


def compare(first, second):
    """Notes on each trait for two people given as (name, raw trait scores)."""
    texts = _load("types.json")["pairs"]
    (name_a, raw_a), (name_b, raw_b) = first, second
    notes = []
    for trait in "AEONC":
        a, b = _percentile(trait, raw_a[trait]), _percentile(trait, raw_b[trait])
        text = texts[trait]
        if abs(a - b) >= 30:
            high, low = (name_a, name_b) if a > b else (name_b, name_a)
            # One pass over the template, so braces inside a name are left alone.
            kind, note = "differ", re.sub(r"\{(high|low)\}", lambda m: high if m[1] == "high" else low, text["differ"])
        elif a >= 50 and b >= 50:
            kind, note = "alike", text["high"]
        elif a < 50 and b < 50:
            kind, note = "alike", text["low"]
        else:
            kind, note = "close", "You are both near the middle here, so it should rarely matter."
        notes.append({"key": trait, "name": text["name"], "percentiles": [a, b], "kind": kind, "text": note})
    return {"rates": rates(raw_a, raw_b), "notes": notes}


# ---------- ratings by other people

def rate_other(answers):
    """Trait percentiles from 20 answers (1 to 5, in RATING_ITEMS order), against self-ratings in the norm data."""
    if len(answers) != len(RATING_ITEMS) or any(type(a) is not int or not 1 <= a <= 5 for a in answers):
        raise ValueError("Provide one answer from 1 to 5 for every statement")
    bank, tables = _bank(), _load("match.json")["short"]
    sums = dict.fromkeys("NEOAC", 0)
    for (item_id, _), answer in zip(RATING_ITEMS, answers):
        item = bank[item_id]
        sums[item["facet"][0]] += answer if item["key"] == 1 else 6 - answer
    return {d: max(1, min(99, round(tables[d][total - 4]))) for d, total in sums.items()}
