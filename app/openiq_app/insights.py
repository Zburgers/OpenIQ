"""Summarize observed differences with conservative, descriptive thresholds."""

from math import sqrt
from statistics import median

from openiq_scoring import score

from .iq import anchored_iq

RULES = {
    "Addition": "Combine elements from the starting shapes.",
    "Subtraction": "Remove elements of one shape from another.",
    "Disjunctive Union": "Keep elements that appear in exactly one starting shape.",
    "Intersection": "Keep elements shared by the starting shapes.",
    "Rotation": "Turn a shape by an angle.",
    "Completeness": "Use the elements that have yet to appear in the row or column.",
}


# Names a layperson can read. The keys stay the published OMIB rule names.
LABELS = {
    "Addition": "Adding shapes together", "Subtraction": "Taking shapes away",
    "Disjunctive Union": "Keeping only what differs", "Intersection": "Keeping only what is shared",
    "Rotation": "Turning shapes", "Completeness": "Completing the set",
}

# A group counts as a pattern only when it is at least one item and two standard
# errors away from the model. In simulation, people with no pattern at all were
# told they had one 60% of the time without the second condition and 7% with it.
MIN_ITEMS, MIN_DELTA, MIN_Z = 4, 1, 2


def seconds(ms):
    value = round(ms / 1000)
    return f"{value} s" if value < 60 else f"{value // 60} min {value % 60} s"


def count_items(n):
    return f"{n} puzzle" if n == 1 else f"{n} puzzles"


def limit_driver(observed):
    """Where right answers gave way to wrong ones, by number of combined rules."""
    easy = [row for row in observed if row["rules"] <= 3]
    hard = [row for row in observed if row["rules"] > 3]
    if not easy or not hard:
        return None
    right = [sum(row["result"] == "correct" for row in rows) for rows in (easy, hard)]
    # Point at a limit only with enough items each side and a clear drop between them.
    if min(len(easy), len(hard)) < MIN_ITEMS or right[0] / len(easy) - right[1] / len(hard) < 0.25:
        return None
    return {
        "kind": "pattern",
        "title": "Where it got harder for you",
        "detail": (
            f"With one to three rules to combine you got {right[0]} of {len(easy)}. "
            f"With four or five you got {right[1]} of {len(hard)}. "
            "Puzzles with more rules are usually harder."
        ),
        "evidence": f"{right[0]} of {len(easy)} and {right[1]} of {len(hard)} correct",
    }


def swing_drivers(form, params, observed):
    """The single miss and the single hit that moved the estimate most, by rescoring each one."""
    ids = [item["item_id"] for item in form["scored"]]
    responses = {ids[row["n"] - 1]: int(row["result"] == "correct") for row in observed}

    def iq(changed=None):
        answers = dict(responses)
        if changed is not None:
            answers[changed] = 1 - answers[changed]
        return anchored_iq(score(form["form"], form["model"], params, answers).theta_eap)

    now = iq()
    moves = [(abs(iq(ids[row["n"] - 1]) - now), row) for row in observed]
    missed = [move for move in moves if move[1]["result"] == "wrong"]
    solved = [move for move in moves if move[1]["result"] == "correct"]
    drivers = []
    if missed:
        size, row = max(missed, key=lambda move: move[0])
        drivers.append({
            "kind": "cost", "title": f"Most costly miss: puzzle {row['n']}",
            "detail": (
                f"Getting it right would have moved your estimate from {round(now)} to {round(now + size)}, "
                "at least as far as any other single miss."
            ),
            "evidence": f"The model gave you a {row['chance']:.0%} chance on it",
        })
    if solved:
        size, row = max(solved, key=lambda move: move[0])
        drivers.append({
            "kind": "strength", "title": f"Most valuable solve: puzzle {row['n']}",
            "detail": (
                f"Without it your estimate would be {round(now - size)} instead of {round(now)}, "
                "at least as big a drop as for any other single solve."
            ),
            "evidence": f"The model gave you a {row['chance']:.0%} chance on it",
        })
    return drivers


def pace_drivers(observed):
    drivers = []
    skipped = sum(row["result"] == "skipped" for row in observed)
    if skipped:
        drivers.append({
            "kind": "caution", "title": "Skips count as wrong",
            "detail": (
                "A skip lowers the estimate exactly as much as a wrong answer."
                + (" You skipped at least half, so the number says little about your reasoning."
                   if 2 * skipped >= len(observed) else "")
            ),
            "evidence": f"{count_items(skipped)} skipped",
        })
    right = [row["rt_ms"] for row in observed if row["result"] == "correct"]
    wrong = [row["rt_ms"] for row in observed if row["result"] == "wrong"]
    if len(right) >= 4 and len(wrong) >= 4:
        fast, slow = median(right), median(wrong)
        if slow >= 1.5 * fast:
            detail = "You spent longer on the ones you missed."
        elif fast >= 1.5 * slow:
            detail = "You spent less time on the ones you missed."
        else:
            detail = "You spent about as long on right answers as on wrong ones."
        drivers.append({
            "kind": "pace", "title": "Your pace", "detail": detail + " Time never changes the estimate.",
            "evidence": f"typically {seconds(fast)} when right, {seconds(slow)} when wrong",
        })
    return drivers


def breakdown(rows):
    return {
        "n": len(rows),
        "correct": sum(row["result"] == "correct" for row in rows),
        "expected": sum(row["chance"] for row in rows),
        "spread": sqrt(sum(row["chance"] * (1 - row["chance"]) for row in rows)),
    }


def make_insights(form, params, trace):
    observed = [row for row in trace if row["result"] != "not_reached"]
    items = form["scored"]
    features = form.get("features", {})
    by_rule, by_complexity, drivers = [], [], []

    def add_group(group, label, rows, target):
        if not rows:
            return
        counts = breakdown(rows)
        spread = counts.pop("spread")
        n, correct, expected = counts["n"], counts["correct"], counts["expected"]
        target.append({**group, **counts, "expected": round(expected, 1)})
        delta = correct - expected
        if n >= MIN_ITEMS and abs(delta) >= MIN_DELTA and abs(delta) >= MIN_Z * spread:
            direction = "more" if delta > 0 else "fewer"
            drivers.append({
                "kind": "strength" if delta > 0 else "cost",
                "title": label,
                "detail": f"You got {direction} of these right than your overall level predicts. It could still be chance.",
                "evidence": f"{correct} of {n} correct, {expected:.1f} expected",
            })

    for rule, plain in RULES.items():
        rows = [row for row in observed if rule in features.get(items[row["n"] - 1]["item_id"], ())]
        add_group({"rule": LABELS[rule], "plain": plain}, LABELS[rule], rows, by_rule)

    for complexity in sorted({row["rules"] for row in observed}):
        rows = [row for row in observed if row["rules"] == complexity]
        label = "Puzzles with 1 rule" if complexity == 1 else f"Puzzles with {complexity} rules"
        add_group({"rules": complexity}, label, rows, by_complexity)

    misses = {
        row["n"] for row in observed
        if row["result"] == "wrong" and row["elements_off"] in (1, 2)
    }
    iq_if_right = None
    if misses:
        responses = {
            items[row["n"] - 1]["item_id"]: int(row["n"] in misses or row["result"] == "correct")
            for row in observed
        }
        revised = score(form["form"], form["model"], params, responses)
        iq_if_right = round(anchored_iq(revised.theta_eap))

    midpoint = (len(observed) + 1) // 2

    def median_time(rows):
        return median([row["rt_ms"] for row in rows]) if rows else 0

    patterns = len(drivers)
    if observed:
        limit = limit_driver(observed)
        drivers = [
            *([limit] if limit else []), *drivers, *swing_drivers(form, params, observed), *pace_drivers(observed)
        ]
    correct = sum(row["result"] == "correct" for row in observed)
    headline = f"You solved {correct} of {count_items(len(observed))}. " + (
        "At least one kind of puzzle went differently from your overall level."
        if patterns else "No single kind of puzzle was clearly stronger or weaker than the rest."
    )
    note = "Treat these groups as hints. They contain few items, and the same item can use several rules."
    if any(row["result"] == "wrong" and row["elements_off"] is None for row in observed):
        note += " Older sittings may be missing the submitted answers needed to detect near misses."
    return {
        "headline": headline,
        "drivers": drivers,
        "by_rule": by_rule,
        "by_complexity": by_complexity,
        "near_misses": {"count": len(misses), "definition": "wrong by one or two elements", "iq_if_right": iq_if_right},
        "pace": {
            "median_ms_correct": median_time([row for row in observed if row["result"] == "correct"]),
            "median_ms_wrong": median_time([row for row in observed if row["result"] == "wrong"]),
            "first_half_ms": median_time(observed[:midpoint]),
            "second_half_ms": median_time(observed[midpoint:]),
        },
        "reliability_note": note,
    }
