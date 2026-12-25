"""The group: cards that describe a person, codes that carry them between computers, and the leaderboards' data."""

import base64
import binascii
from itertools import combinations
import json
import re
from zlib import crc32

from .personality import match

# Which way is better, for each cognitive test.
TASKS = {
    "digit-span": "high", "block-span": "high", "n-back": "high", "symbol-match": "high", "colour-words": "high",
    "reaction": "low", "trails": "low", "rotation": "high", "number-series": "high",
}
PREFIX = "OIQ1-"
MAX_CODE = 4000
ID = re.compile(r"[A-Za-z0-9_-]{8,64}")
BROKEN = "That code is incomplete or damaged. Copy the whole code and try again"


# ---------- cards

def can_match(result):
    return all("raw" in domain for domain in result["domains"]) and {d["key"] for d in result["domains"]} == set("NEOAC")


def raw_traits(result):
    return {domain["key"]: domain["raw"] for domain in result["domains"]}


def best_scores(results):
    best = {}
    for row in results:
        task, score = row["task"], row["score"]
        if task in TASKS:
            pick = max if TASKS[task] == "high" else min
            best[task] = pick(best.get(task, score), score)
    return best


def make_card(person_id, name, traits, iq, tasks):
    return {"id": person_id, "name": name, "traits": traits, "iq": iq, "tasks": tasks}


def public(card, ratings, viewer):
    """A card with percentiles and what others said, for the page."""
    received = [r for r in ratings if r["target"] == card["id"]]
    views = [match.rate_other(r["answers"]) for r in received]
    described = match.describe(card["traits"])
    return {
        "id": card["id"], "name": card["name"], "source": card["source"], "iq": card["iq"], "tasks": card["tasks"],
        "type": match.type_card(described["key"]),
        "traits": {d: match._percentile(d, card["traits"][d]) for d in "EOACN"},
        "seen_as": {d: round(sum(v[d] for v in views) / len(views)) for d in "EOACN"} if views else None,
        "raters": [r["rater_name"] for r in received],
        "rated_by_me": any(r["rater"] == viewer for r in received),
    }


def pairs(cards):
    return [
        {"ids": [a["id"], b["id"]], "rates": match.rates(a["traits"], b["traits"])}
        for a, b in combinations(cards, 2)
    ]


# ---------- codes

def encode(data):
    body = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    return PREFIX + base64.urlsafe_b64encode(crc32(body).to_bytes(4, "big") + body).decode().rstrip("=")


def _name(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 40 or re.search(r"[\x00-\x1f\x7f]", value):
        raise ValueError(BROKEN)
    return value.strip()


def _id(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError(BROKEN)
    return value


def _whole(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(BROKEN)
    return value


def decode(code):
    """Read a code from somebody else. Everything in it is untrusted, so each field is checked and rebuilt."""
    text = "".join(code.split())
    if not text.startswith(PREFIX):
        raise ValueError("That is not an OpenIQ code. It should start with " + PREFIX)
    text = text[len(PREFIX):]
    try:
        packed = base64.b64decode(text + "=" * (-len(text) % 4), altchars=b"-_", validate=True)
        checksum, body = packed[:4], packed[4:]
        if crc32(body).to_bytes(4, "big") != checksum:
            raise ValueError(BROKEN)
        data = json.loads(body)
    except (binascii.Error, UnicodeDecodeError, RecursionError, json.JSONDecodeError):
        raise ValueError(BROKEN) from None
    if not isinstance(data, dict):
        raise ValueError(BROKEN)

    if data.get("kind") == "rating":
        answers = data.get("answers")
        if not isinstance(answers, list) or len(answers) != len(match.RATING_ITEMS):
            raise ValueError(BROKEN)
        return {
            "kind": "rating", "to": _id(data.get("to")), "rater": _id(data.get("rater")),
            "rater_name": _name(data.get("rater_name")), "answers": [_whole(a, 1, 5) for a in answers],
        }
    if data.get("kind") != "card":
        raise ValueError("This code was made by a newer version of OpenIQ")
    traits, iq, tasks = data.get("traits"), data.get("iq"), data.get("tasks")
    if not isinstance(traits, dict) or set(traits) != set("NEOAC") or not isinstance(tasks, dict):
        raise ValueError(BROKEN)
    if iq is not None:
        if not isinstance(iq, list) or len(iq) != 3:
            raise ValueError(BROKEN)
        iq = [_whole(value, 0, 250) for value in iq]
    scores = {}
    for task, score in tasks.items():
        if task not in TASKS:
            continue  # a test this version does not have
        if type(score) not in (int, float) or not abs(score) <= 1e6:
            raise ValueError(BROKEN)
        scores[task] = score
    return {"kind": "card", "card": make_card(
        _id(data.get("id")), _name(data.get("name")), {d: _whole(traits[d], 24, 120) for d in "NEOAC"}, iq, scores,
    )}
