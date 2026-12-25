import csv
from pathlib import Path

from openiq_scoring import ItemParams

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
FAMILIES = ("1PL", "2PL", "3PL")
PROBES = (-3, -1, 0, 1, 3)


def read_sandbox():
    params = {family: {} for family in FAMILIES}
    with (FIXTURES / "scoring_sbX.csv").open(newline="") as file:
        for row in csv.DictReader(file):
            params[row["model"]][row["item_id"]] = ItemParams(
                float(row["a"]), float(row["b"]), float(row["c"])
            )

    form = {
        "form_id": "SBX-FORM",
        "form_version": "1",
        "manifest_hash": "synthetic-form",
        "item_ids": list(params["1PL"]),
    }
    patterns = {}
    with (FIXTURES / "responses_sbX.csv").open(newline="") as file:
        for row in csv.DictReader(file):
            patterns[row["subject_id"]] = (
                float(row["theta_true"]),
                {item: int(row[item]) for item in form["item_ids"] if row[item] != ""},
            )
    return form, params, patterns


def model_for(family):
    return {
        "model_id": f"SBX-{family}",
        "model_version": "1",
        "family": family,
        "param_source": "sandbox-fixture",
        "param_hash": f"synthetic-{family}",
    }
