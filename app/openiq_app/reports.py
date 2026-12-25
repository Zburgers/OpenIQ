"""Score observed responses and render a content-free session report."""

from datetime import datetime, timedelta, timezone
from importlib.metadata import version
import json
from statistics import median

from openiq_scoring import ItemParams, NoEstimate, ScoringError, posterior, score, test_information

from .insights import make_insights
from .iq import METHOD, NAME, estimate_iq
from .sessions import ApiError
from .trace import make_trace

HEADLINE = f"{NAME}. Not Full Scale IQ."
REFERENCE = {
    "text": (
        "The OMIB calibration sample was a selected, high-achieving group of German medical-school applicants "
        "in an unproctored online study. The paper reports N = 2,572 in the abstract and N = 2,561 in the "
        "methods section. It provides no population norms."
    ),
    "citation": "Koch, Spinath, Greiff & Becker (2022)",
    "doi": "10.3390/jintelligence10030041",
}
LIMITATIONS = (
    "This local fixed form measures matrix reasoning on the OMIB calibration scale.",
    "The study does not say which group this scale is centred on, so zero should not be read as an average.",
    "Items were chosen partly for high published precision, so the true uncertainty may be somewhat larger than shown.",
    "The estimate uses a standard normal prior, which can pull estimates toward zero. "
    "The credible interval reflects model-based uncertainty.",
    "Familiarity with the items, testing conditions and the selected reference sample limit interpretation.",
    "Time, device and focus are descriptive. Optional task results are uncalibrated raw results.",
)
IST = timezone(timedelta(hours=5, minutes=30))


def form_params(form):
    return {item["item_id"]: ItemParams(item["a"], item["b"]) for item in form["scored"]}


def at_ist(value):
    return datetime.fromisoformat(value).astimezone(IST).isoformat(timespec="milliseconds")


def score_session(form, observations, params):
    responses = {
        item_id: observation["correct"]
        for item_id, observation in zip(form["form"]["item_ids"], observations)
    }
    try:
        return score(form["form"], form["model"], params, responses)
    except ScoringError:
        raise ApiError(500, "scoring_failed", "Could not score the session") from None


def session_iq(form, observations, params, result):
    ids = form["form"]["item_ids"]
    responses = {item_id: row["correct"] for item_id, row in zip(ids, observations)}
    return estimate_iq(
        result.theta_eap, posterior(params, responses, result.grid_bounds),
        n_correct=sum(responses.values()), n_skipped=sum(row["skipped"] for row in observations),
        n_observed=len(observations), n_total=len(ids),
    )


def make_report(form, session):
    observations = session["observations"]
    manifest, model = form["form"], form["model"]
    ids = manifest["item_ids"]
    params = form_params(form)
    result = score_session(form, observations, params)
    n_correct = sum(observation["correct"] for observation in observations)
    n_observed = len(observations)
    score_values, iq, reason = None, None, None
    limitations = list(LIMITATIONS)
    if isinstance(result, NoEstimate):
        reason = result.reason
    else:
        values = result.to_dict()
        score_values = {key: values[key] for key in ("theta_eap", "se_eap", "ci95", "theta_map", "se_map")}
        iq = session_iq(form, observations, params, result)
        limitations.extend([
            METHOD,
            "The IQ anchor is assumed. Percentiles use a theoretical mean-100, SD-15 IQ scale.",
        ])
        if values["flags"]:
            limitations.append("The scoring integration reported a numerical limit. Interpret the result cautiously.")

    trace = make_trace(form, params, observations, result)
    started = datetime.fromisoformat(session["started_at"])
    completed = datetime.fromisoformat(session["completed_at"])
    thetas = [step / 4 for step in range(-12, 13)]
    return {
        "headline": HEADLINE,
        "score": score_values,
        "no_estimate_reason": reason,
        "iq": iq,
        "insights": make_insights(form, params, trace),
        "trace": trace,
        "descriptive": {
            "n_correct": n_correct,
            "n_observed": n_observed,
            "n_total": len(ids),
            "n_skipped": sum(observation["skipped"] for observation in observations),
            "n_not_reached": len(ids) - n_observed,
        },
        "reference": REFERENCE,
        "versions": {
            **{key: manifest[key] for key in ("form_id", "form_version", "manifest_hash")},
            **{key: model[key] for key in ("model_id", "model_version", "param_hash")},
            "scoring_version": version("openiq-scoring"),
        },
        "quality": {
            "focus_loss_count": session["events"]["focus_loss"],
            "visibility_hidden_count": session["events"]["visibility_hidden"],
            "median_rt_ms": median(observation["rt_ms"] for observation in observations) if observations else 0,
            "total_time_ms": max(0, round((completed - started).total_seconds() * 1000)),
            "device": session["device"],
            "prior_completed_sessions": session["prior_completed_sessions"],
            "retake_after_review": session.get("retake_after_review", False),
        },
        "information": [
            {"theta": theta, "info": float(info)} for theta, info in zip(thetas, test_information(params, thetas))
        ],
        "experimental_tasks": session["tasks"],
        "limitations": limitations,
        "completed_at_ist": at_ist(session["completed_at"]),
    }


def markdown(report):
    lines = [f"# {report['headline']}", "", f"Completed {report['completed_at_ist']}", "", "## Estimate", ""]
    if report["score"] is None:
        lines.append(f"No estimate ({report['no_estimate_reason']}).")
    else:
        estimate = report["score"]
        lo, hi = estimate["ci95"]
        lines.extend([
            f"- EAP θ {estimate['theta_eap']:.6f}",
            f"- EAP SE {estimate['se_eap']:.6f}",
            f"- 95% credible interval [{lo:.6f}, {hi:.6f}]",
            f"- MAP θ {estimate['theta_map']:.6f}",
            f"- MAP SE {estimate['se_map']:.6f}",
        ])
    iq = report["iq"]
    if iq is not None:
        lo, hi = iq["range95"]
        p_low, p_high = iq["percentile_range"]
        m_low, m_high = iq["measurement_only_range95"]
        lines.extend([
            "", f"## {NAME}", "",
            f"- {iq['estimate']} (95% range {lo} to {hi})",
            f"- Percentile {iq['percentile']} (range {p_low} to {p_high})",
            f"- Measurement-only 95% range {m_low} to {m_high}",
            f"- Method {iq['method_version']}",
        ])
        if iq["at_ceiling"]:
            lines.append("- All observed items were correct.")
        if iq["at_floor"]:
            lines.append("- All observed items received zero credit.")
        lines.extend(
            f"- {assumption['name']} = {assumption['value']}. {assumption['basis']}"
            + (f" [DOI](https://doi.org/{assumption['doi']})" if assumption["doi"] else "")
            for assumption in iq["assumptions"]
        )
        lines.extend(f"- {row['label']}, the estimate is {row['estimate']}." for row in iq["sensitivity"])
    insights = report["insights"]
    lines.extend(["", "## Insights", "", insights["headline"], ""])
    lines.extend(f"- {driver['title']}. {driver['detail']} ({driver['evidence']})" for driver in insights["drivers"])
    lines.extend(["", insights["reliability_note"]])
    if insights["by_rule"]:
        lines.extend(["", "### By rule", "", "| Rule | Meaning | Items | Right | Expected |", "|---|---|---:|---:|---:|"])
        lines.extend(
            f"| {row['rule']} | {row['plain']} | {row['n']} | {row['correct']} | {row['expected']:.1f} |"
            for row in insights["by_rule"]
        )
    if insights["by_complexity"]:
        lines.extend(["", "### By complexity", "", "| Rules | Items | Right | Expected |", "|---:|---:|---:|---:|"])
        lines.extend(
            f"| {row['rules']} | {row['n']} | {row['correct']} | {row['expected']:.1f} |"
            for row in insights["by_complexity"]
        )
    near = insights["near_misses"]
    lines.extend(["", f"Near misses ({near['definition']}) {near['count']}"])
    if near["iq_if_right"] is not None:
        lines.append(f"Estimated IQ if those answers were right {near['iq_if_right']}")
    pace = insights["pace"]
    lines.extend(["", "### Pace", ""])
    for key, label in (
        ("median_ms_correct", "Right answers"), ("median_ms_wrong", "Wrong answers"),
        ("first_half_ms", "First half"), ("second_half_ms", "Second half"),
    ):
        lines.append(f"- {label}, median {pace[key]:g} ms")
    lines.extend([
        "", "## Scored item trace", "",
        "| Item | Rules | Difficulty | Result | Elements off | Time (ms) | Chance | Surprise | θ after | SE after | IQ after |",
        "|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|",
    ])
    for row in report["trace"]:
        fields = ("n", "rules", "difficulty", "result", "elements_off", "rt_ms", "chance",
                  "surprise", "theta_after", "se_after", "iq_after")
        cells = [str(row[field]) if row[field] is not None else "—" for field in fields]
        lines.append("| " + " | ".join(cells) + " |")
    reference = report["reference"]
    lines.extend([
        "", "## Reference sample", "", reference["text"], "",
        f"{reference['citation']}. [DOI](https://doi.org/{reference['doi']}) · [OMIB project](https://osf.io/4km79/)",
    ])
    for key, heading in (("descriptive", "Answers"), ("versions", "Versions"), ("quality", "Quality notes")):
        lines.extend(["", f"## {heading}", ""])
        for name, value in report[key].items():
            if name != "device":
                lines.append(f"- {name.replace('_', ' ').capitalize()} {value}")
        if key == "quality":
            lines.extend(["", "Device metadata", ""])
            lines.extend(f"    {line}" for line in json.dumps(report[key]["device"], indent=2).splitlines())
    lines.extend(["", "## Test information", "", "| θ | Information |", "|---:|---:|"])
    lines.extend(f"| {point['theta']:.2f} | {point['info']:.6f} |" for point in report["information"])
    if report["experimental_tasks"]:  # only in sittings from before v0.4
        lines.extend(["", "## Optional tasks", ""])
        lines.extend(f"    {line}" for line in json.dumps(report["experimental_tasks"], indent=2).splitlines())
    lines.extend(["", "## Limitations", ""])
    lines.extend(f"- {limitation}" for limitation in report["limitations"])
    return "\n".join(lines) + "\n"
