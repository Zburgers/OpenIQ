"""Export scores and information for the shared R parity checks."""

import argparse
import csv
from pathlib import Path

from openiq_scoring import NoEstimate, score, test_information
from sandbox import FAMILIES, PROBES, model_for, read_sandbox


def export(path):
    form, params, patterns = read_sandbox()
    with path.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("family", "case_id", "metric", "value"))
        for family in FAMILIES:
            for subject, (_, responses) in patterns.items():
                result = score(form, model_for(family), params[family], responses)
                if isinstance(result, NoEstimate):
                    writer.writerow((family, subject, "no_estimate", 1))
                    continue
                metrics = {
                    "theta_eap": result.theta_eap,
                    "se_eap": result.se_eap,
                    "ci_lo": result.ci95[0],
                    "ci_hi": result.ci95[1],
                    "theta_map": result.theta_map,
                    "se_map": result.se_map,
                    "n_observed": result.n_observed,
                    "n_total": result.n_total,
                    "num_err": result.num_err,
                }
                writer.writerows((family, subject, name, value) for name, value in metrics.items())
            information = test_information(params[family], PROBES)
            writer.writerows(
                (family, f"theta={theta}", "information", value)
                for theta, value in zip(PROBES, information)
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    export(parser.parse_args().output)
