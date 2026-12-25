"""Score observed responses and render a content-free session report."""

from datetime import datetime, timedelta, timezone
from importlib.metadata import version
import json
from statistics import median

from openiq_scoring import ItemParams, NoEstimate, ScoringError, score, test_information

from .sessions import ApiError

HEADLINE = "Experimental fluid-reasoning (matrix) estimate. Not Full Scale IQ."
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


def make_report(form, session):
    observations = session["observations"]
    manifest, model = form["form"], form["model"]
    ids = manifest["item_ids"]
    params = {item["item_id"]: ItemParams(item["a"], item["b"]) for item in form["scored"]}
    responses = {item_id: observation["correct"] for item_id, observation in zip(ids, observations)}
    try:
        result = score(manifest, model, params, responses)
    except ScoringError:
        raise ApiError(500, "scoring_failed", "Could not score the session") from None

    score_values, reason = None, None
    limitations = list(LIMITATIONS)
    if isinstance(result, NoEstimate):
        reason = result.reason
    else:
        values = result.to_dict()
        score_values = {key: values[key] for key in ("theta_eap", "se_eap", "ci95", "theta_map", "se_map")}
        if values["flags"]:
            limitations.append("The scoring integration reported a numerical limit. Interpret the result cautiously.")

    started = datetime.fromisoformat(session["started_at"])
    completed = datetime.fromisoformat(session["completed_at"])
    thetas = [step / 4 for step in range(-12, 13)]
    return {
        "headline": HEADLINE,
        "score": score_values,
        "no_estimate_reason": reason,
        "descriptive": {
            "n_correct": sum(responses.values()),
            "n_observed": len(responses),
            "n_total": len(ids),
            "n_skipped": sum(observation["skipped"] for observation in observations),
            "n_not_reached": len(ids) - len(responses),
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
        },
        "information": [
            {"theta": theta, "info": float(info)} for theta, info in zip(thetas, test_information(params, thetas))
        ],
        "experimental_tasks": session["tasks"],
        "limitations": limitations,
        "completed_at_ist": completed.astimezone(IST).isoformat(timespec="seconds"),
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
    lines.extend(["", "## Optional tasks", ""])
    lines.extend(f"    {line}" for line in json.dumps(report["experimental_tasks"], indent=2).splitlines())
    lines.extend(["", "## Limitations", ""])
    lines.extend(f"- {limitation}" for limitation in report["limitations"])
    return "\n".join(lines) + "\n"
