"""Public-domain Johnson IPIP-NEO-120 questionnaire and scoring."""

import json
from functools import cache
from importlib.resources import files
from itertools import groupby

VERSION = "ipip-neo-120-johnson-2014-v1"
_DOMAINS = "NEOAC"
_SCALE = (
    "Very inaccurate",
    "Moderately inaccurate",
    "Neither accurate nor inaccurate",
    "Moderately accurate",
    "Very accurate",
)
_LIMITATIONS = (
    "This profile is based on your self-report. It is not a clinical measure.",
    "The comparison group consists of internet volunteers.",
    "Your mood on the day may influence how you answer.",
)


@cache
def _data(name: str):
    return json.loads(files(__package__).joinpath(name).read_text(encoding="utf-8"))


def items() -> dict:
    """Return the questionnaire without scoring keys or facet assignments."""
    return {
        "version": VERSION,
        "instructions": "Rate how accurately each statement describes you as you generally are.",
        "scale": [
            {"value": value, "label": label}
            for value, label in enumerate(_SCALE, start=1)
        ],
        "items": [
            {"id": item["id"], "text": item["text"]} for item in _data("items.json")
        ],
    }


def _describe(key: str, raw: int, reference: dict, descriptions: dict) -> dict:
    percentile = reference["percentiles"][raw - reference["min"]]
    percentile = max(1, min(99, round(percentile)))
    level = "low" if percentile < 30 else "high" if percentile > 70 else "middle"
    return {
        "key": key,
        "name": descriptions[key]["name"],
        "percentile": percentile,
        "level": level,
        "summary": descriptions[key][level],
    }


def score(answers: dict[int, int], duration_ms: int, *, norms: dict | None = None) -> dict:
    """Score a complete set of integer answers in the range 1–5."""
    bank = _data("items.json")
    item_ids = {item["id"] for item in bank}
    if (
        not isinstance(answers, dict)
        or any(type(key) is not int for key in answers)
        or answers.keys() != item_ids
        or any(type(value) is not int or not 1 <= value <= 5 for value in answers.values())
    ):
        raise ValueError("Provide exactly one integer answer from 1 to 5 for every item.")
    if type(duration_ms) is not int or duration_ms < 0:
        raise ValueError("Duration must be a nonnegative integer number of milliseconds.")

    if norms is None:
        norms = _data("norms.json")
    descriptions = _data("text.json")
    facet_sums = dict.fromkeys(norms["facets"], 0)
    raw_answers = []
    for item in bank:
        answer = answers[item["id"]]
        raw_answers.append(answer)
        facet_sums[item["facet"]] += answer if item["key"] == 1 else 6 - answer

    domains = []
    for key in _DOMAINS:
        facet_keys = [f"{key}{number}" for number in range(1, 7)]
        raw = sum(facet_sums[facet] for facet in facet_keys)
        domain = _describe(key, raw, norms["domains"][key], descriptions)
        domain["raw"] = raw
        domain["facets"] = [
            _describe(facet, facet_sums[facet], norms["facets"][facet], descriptions)
            for facet in facet_keys
        ]
        domains.append(domain)

    facets = [facet for domain in domains for facet in domain["facets"]]
    distinctive = sorted(
        (facet for facet in facets if facet["level"] != "middle"),
        key=lambda facet: abs(facet["percentile"] - 50), reverse=True,
    )
    highlights = [
        f"{facet['name']}, {'high' if facet['level'] == 'high' else 'low'} ({facet['percentile']} of 100). {facet['summary']}"
        for facet in distinctive[:5]
    ]
    if not highlights:
        highlights = ["No facet stands out clearly in this comparison."]

    longest_run = max(sum(1 for _ in run) for _, run in groupby(raw_answers))
    notes = []
    if longest_run >= 15:
        notes.append(f"You gave the same response to {longest_run} statements in a row.")
    if duration_ms < 240_000:
        notes.append("You completed the questionnaire in under four minutes.")

    source = norms["source"]
    return {
        "domains": domains,
        "highlights": highlights,
        "quality": {
            "longest_same_answer_run": longest_run,
            "duration_ms": duration_ms,
            "notes": notes,
        },
        "reference": {
            "text": source["text"],
            "n": norms["n"],
            "citation": source["citation"],
            "doi": source["doi"],
            "filters": source["filters"],
        },
        "limitations": list(_LIMITATIONS),
    }
