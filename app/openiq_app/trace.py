"""Describe scored items and replay the existing scorer as responses accumulate."""

from math import exp

from openiq_scoring import NoEstimate, score

from .iq import anchored_iq


def answer_result(observation):
    if observation is None:
        return "not_reached"
    if observation["skipped"]:
        return "skipped"
    return "correct" if observation["correct"] else "wrong"


def make_trace(form, params, observations, final):
    rows, prefix = [], {}
    posterior = NoEstimate()
    for n, item in enumerate(form["scored"], 1):
        item_id = item["item_id"]
        observation = observations[n - 1] if n <= len(observations) else None
        result = answer_result(observation)
        response = observation.get("response") if observation else None
        elements_off = None
        if result == "correct":
            elements_off = 0
        elif response is not None:
            elements_off = sum(given != key for given, key in zip(response, item["solution"]))
        chance = None
        surprise = "expected"
        if not isinstance(final, NoEstimate):
            chance = 1 / (1 + exp(-item["a"] * (final.theta_eap - item["b"])))
            if (result == "correct" and chance < 0.25) or (result == "wrong" and chance > 0.75):
                surprise = "unexpected"
        if observation is not None:
            prefix[item_id] = observation["correct"]
            posterior = (
                final if n == len(observations)
                else score(form["form"], form["model"], params, prefix)
            )
        theta, se, iq = None, None, None
        if not isinstance(posterior, NoEstimate):
            theta, se = posterior.theta_eap, posterior.se_eap
            iq = round(anchored_iq(theta))
        rows.append({
            "n": n,
            "rules": item["rules"],
            "difficulty": item["b"],
            "result": result,
            "elements_off": elements_off,
            "rt_ms": observation["rt_ms"] if observation else 0,
            "chance": chance,
            "surprise": surprise,
            "theta_after": theta,
            "se_after": se,
            "iq_after": iq,
        })
    return rows
