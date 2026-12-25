"""Build type shares, type averages, match-rate tables and short-form norms from Johnson's IPIP-NEO-120 data.

Usage: python scripts/build_match_tables.py IPIP120.dat
Writes app/openiq_app/personality/match.json. Raw data: https://osf.io/download/q9jrh/. Only aggregates are written.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from openiq_app.personality import match  # noqa: E402

SHA256 = "526daf7ebe7d480ba71258cd20f0fc3b37ab3a43a2e4191c19a49e185a1df53b"
PAIRS = 1_000_000

raw = open(sys.argv[1], "rb").read()
if hashlib.sha256(raw).hexdigest() != SHA256:
    sys.exit("IPIP120.dat does not match the pinned SHA-256")
table = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 153)
age = np.array([int(bytes(r).strip() or 0) for r in table[:, 7:9]])
items = table[:, 31:151].astype(np.int16) - 48  # reverse-keyed items are already recoded upstream
items = items[(age >= 18) & ((items >= 1) & (items <= 5)).all(axis=1)]

norms = json.loads((ROOT / "app/openiq_app/personality/norms.json").read_text())
sums = {d: items[:, i::5].sum(axis=1) for i, d in enumerate("NEOAC")}
z = {d: (sums[d] - norms["domains"][d]["mean"]) / norms["domains"][d]["sd"] for d in "NEOAC"}
percentile = {d: np.array(norms["domains"][d]["percentiles"])[sums[d] - 24] for d in "NEOAC"}
high = {d: np.clip(np.round(percentile[d]), 1, 99) >= 50 for d in "NEOAC"}

types = {}
for key in match.TYPE_KEYS:
    members = np.logical_and.reduce([high[d] == (letter == "H") for d, letter in zip("EOAC", key)])
    types[key] = {"share": round(100 * float(members.mean()), 1), "z": {d: round(float(z[d][members].mean()), 3) for d in "NEOAC"}}

rng = np.random.default_rng(20261226)
a, b = rng.integers(0, len(items), (2, PAIRS))
keep = a != b
first, second = ({d: z[d][index[keep]] for d in "NEOAC"} for index in (a, b))
quantiles = {
    mode: [round(float(q), 4) for q in np.quantile(score, np.arange(1, 100) / 100)]
    for mode, score in match.raw_scores(first, second).items()
}

short = {}
for d, ids in match.short_form().items():
    counts = np.bincount(items[:, [i - 1 for i in ids]].sum(axis=1), minlength=21)[4:21]
    short[d] = [round(float(v), 1) for v in (np.cumsum(counts) - counts / 2) / counts.sum() * 100]
    full = np.corrcoef(items[:, [i - 1 for i in ids]].sum(axis=1), sums[d])[0, 1]
    print("short form", d, ids, "r with full trait", round(float(full), 2))

out = {"n": len(items), "pairs": int(keep.sum()), "data_sha256": SHA256, "types": types, "quantiles": quantiles, "short": short}
(ROOT / "app/openiq_app/personality/match.json").write_text(json.dumps(out, indent=1) + "\n")
print("n", len(items), "pairs", int(keep.sum()), "shares", {k: v["share"] for k, v in types.items()}, sum(v["share"] for v in types.values()))
