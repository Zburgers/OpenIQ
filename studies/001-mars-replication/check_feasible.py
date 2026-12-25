"""Check the rebuilt inputs and recompute published form information."""
import ast
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy.special import expit


def check_inputs(source, rebuilt):
    reference = source / "03_Calibration"
    matched = True
    for name in ("data/data.csv", "data/metadata.tsv",
                 "designs/X1.csv", "designs/X2.csv", "designs/X3.csv"):
        sep = "\t" if name.endswith(".tsv") else ","
        actual = pd.read_csv(rebuilt / name, sep=sep)
        expected = pd.read_csv(reference / name, sep=sep)
        if name.endswith("X3.csv"):
            actual = actual.astype(int)
            expected = expected.astype(int)
        try:
            pd.testing.assert_frame_equal(actual, expected, check_dtype=False,
                                          rtol=1e-12, atol=1e-12)
            equal = True
        except AssertionError:
            equal = False
        matched &= equal
        same_bytes = (rebuilt / name).read_bytes() == (reference / name).read_bytes()
        print(f"{name} shape={actual.shape} tracked_shape={expected.shape} "
              f"matched={equal} byte_equal={same_bytes}")
        if name.startswith("designs/X") and actual.shape == expected.shape:
            print(f"  max_abs_delta={np.max(np.abs(actual.to_numpy() - expected.to_numpy())):.3g}")

    cols = ["subject", "item_id", "item", "accuracy"]
    data = pd.read_csv(rebuilt / "data/data.csv", usecols=cols)
    reject = pd.read_csv(rebuilt / "data/reject.csv")
    kept = data[data.subject.isin(reject.loc[reject.reject == 0, "subject"])]
    raw_count = len(list((rebuilt / "raw").glob("*.json")))
    for label, frame in (("collated", data), ("retained", kept)):
        counts = frame.groupby("item_id").size()
        print(f"{label} rows={len(frame)} participants={frame.subject.nunique()} "
              f"templates={frame.item.nunique()} items={frame.item_id.nunique()} "
              f"missing_accuracy={frame.accuracy.isna().sum()} "
              f"trials_per_item_mean={counts.mean():.6f} sd={counts.std():.6f}")
    complete = pd.read_csv(rebuilt / "data/data.csv").loc[kept.index].dropna()
    print(f"raw_files={raw_count} excluded_participants={data.subject.nunique() - kept.subject.nunique()} "
          f"design_complete_rows={len(complete)}")
    return matched and (
        raw_count == data.subject.nunique() == 1584
        and len(data) == 1584 * 16
        and len(kept) == 1501 * 16
        and kept.subject.nunique() == 1501
        and kept.item.nunique() == 64
        and kept.item_id.nunique() == 384
    )


def published_forms(validation):
    # Read the static Figure 3 form indices without executing notebook code.
    notebook = json.loads((validation / "01_Assembly.ipynb").read_text())
    for cell in notebook["cells"]:
        code = "".join(cell["source"])
        if "item_set_1 = np.array" not in code or "item_set_2 = np.array" not in code:
            continue
        forms = {}
        for node in ast.parse(code).body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in ("item_set_1", "item_set_2"):
                    forms[name] = ast.literal_eval(node.value.args[0])
        return forms["item_set_1"], forms["item_set_2"]
    raise ValueError("published form indices missing from assembly notebook")


def check_information(validation, params):
    theta = np.linspace(-4, 4, 5001)
    reliability_theta = np.linspace(-3, 3, 1001)
    weights = np.exp(-0.5 * reliability_theta**2)
    weights /= weights.sum()
    zero = len(theta) // 2
    passed = True
    for name, size, col, forms in zip(
        ("shortform", "longform"), (12, 24), ("short_form", "long_form"),
        published_forms(validation),
    ):
        validation_ids = pd.read_csv(validation / "data" / name / "mars.csv",
                                     usecols=[col, "item_id"])
        for number, indices in enumerate(forms, start=1):
            selected = params.iloc[indices]
            ids = set(validation_ids.loc[validation_ids[col] == number, "item_id"])
            same_items = len(indices) == size and set(selected.item_id) == ids
            a, beta, g = (selected[key].to_numpy() for key in ("alpha", "beta", "gamma"))
            logits = np.outer(theta, a) - beta
            s = expit(logits)
            p = g + (1 - g) * s
            derivative = (1 - g) * a * s * expit(-logits)
            information = (derivative**2 / (p * (1 - p))).sum(axis=1)

            # Independently evaluate the notebook's Figure 3 expression.
            notebook_p = 0.25 + 0.75 / (1 + np.exp(-logits))
            reference = (a**2 * (1 - notebook_p) / notebook_p
                         * ((notebook_p - 0.25) / 0.75)**2).sum(axis=1)
            max_delta = max(abs(information - reference)) / max(reference)
            zero_delta = abs(information[zero] - reference[zero]) / reference[zero]
            p_rel = g + (1 - g) * expit(np.outer(reliability_theta, a) - beta)
            true_score = p_rel.sum(axis=1)
            true_var = weights @ (true_score - weights @ true_score)**2
            error_var = weights @ (p_rel * (1 - p_rel)).sum(axis=1)
            reliability = true_var / (true_var + error_var)
            print(f"C10 {name} {number} n={size} membership_match={same_items} "
                  f"max_I={max(information):.9f} peak_theta={theta[information.argmax()]:.4f} "
                  f"I(0)={information[zero]:.9f} sup_delta={max_delta:.3g} "
                  f"zero_delta={zero_delta:.3g} reliability={reliability:.9f}")
            passed &= same_items and max_delta <= 0.10 and zero_delta <= 0.05
    print("C10=" + ("INFO (published parameters)" if passed else "FAIL"))
    return passed


def main(source, rebuilt):
    print(f"Python {platform.python_version()} pandas {pd.__version__} "
          f"NumPy {np.__version__} SciPy {scipy.__version__}; deterministic (no seed)")
    inputs_ok = check_inputs(source, rebuilt)
    print("COLLATE_DESIGN=" + ("PASS" if inputs_ok else "FAIL"))
    validation = source / "04_Validation"
    path = validation / "data/params.csv"
    params = pd.read_csv(path, usecols=["item_id", "alpha", "beta", "gamma"])
    exact = int(params.gamma.eq(0.25).sum())
    gamma_ok = exact == len(params) == params.item_id.nunique() == 384
    print(f"C8={'PASS' if gamma_ok else 'FAIL'} exact={exact}/{len(params)} "
          f"params_sha256={hashlib.sha256(path.read_bytes()).hexdigest()}")
    information_ok = check_information(validation, params)
    return 0 if inputs_ok and gamma_ok and information_ok else 1


if __name__ == "__main__":
    sys.exit(main(*(Path(arg) for arg in sys.argv[1:])))
