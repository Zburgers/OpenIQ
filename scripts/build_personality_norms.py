"""Build personality norms from Johnson's public IPIP-NEO-120 raw data.

Usage: python scripts/build_personality_norms.py IPIP120.dat OUTPUT.json
Raw data: https://osf.io/download/q9jrh/ (94,729,950 bytes). Only aggregates are written.
"""
import hashlib
import json
import sys

import numpy as np

SHA256 = "526daf7ebe7d480ba71258cd20f0fc3b37ab3a43a2e4191c19a49e185a1df53b"
DOMAINS = "NEOAC"  # Johnson's order: N1 E1 O1 A1 C1 N2 ... C6, repeated four times
raw = open(sys.argv[1], "rb").read()
if hashlib.sha256(raw).hexdigest() != SHA256:
    sys.exit("IPIP120.dat does not match the pinned SHA-256")
table = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 153)
age = np.array([int(bytes(r).strip() or 0) for r in table[:, 7:9]])
items = table[:, 31:151].astype(np.int16) - 48  # reverse-keyed items are already recoded upstream
keep = (age >= 18) & ((items >= 1) & (items <= 5)).all(axis=1)
items = items[keep]
facet = items.reshape(-1, 4, 30).sum(axis=1)


def norms(x, low, high):
    counts = np.bincount(x, minlength=high + 1)[low:high + 1]
    middle = (np.cumsum(counts) - counts / 2) / counts.sum() * 100
    return {"mean": round(float(x.mean()), 4), "sd": round(float(x.std(ddof=1)), 4),
            "min": low, "percentiles": [round(float(v), 2) for v in middle]}


def alpha(block):
    k = block.shape[1]
    return k / (k - 1) * (1 - block.var(axis=0, ddof=1).sum() / block.sum(axis=1).var(ddof=1))


out = {
    "n": int(keep.sum()),
    "source": {
        "text": "Adults aged 18 and over who chose to take this questionnaire online and answered all 120 statements. "
                "They are volunteers from many countries, mostly the USA, and not a random population sample.",
        "citation": "Johnson (2014), Journal of Research in Personality, 51, 78-89",
        "doi": "10.1016/j.jrp.2014.05.003",
        "filters": f"{len(table)} records; age 18 or over; no missing item",
        "data_url": "https://osf.io/download/q9jrh/", "data_sha256": SHA256,
    },
    "facets": {f"{d}{n + 1}": norms(facet[:, n * 5 + i], 4, 20) for i, d in enumerate(DOMAINS) for n in range(6)},
    "domains": {d: norms(facet[:, i::5].sum(axis=1), 24, 120) for i, d in enumerate(DOMAINS)},
}
json.dump(out, open(sys.argv[2], "w"), indent=1)
print("records", len(table), "kept", out["n"])
print("domain mean/sd", {d: (v["mean"], v["sd"]) for d, v in out["domains"].items()})
print("domain alpha", {d: round(float(alpha(items[:, i::5])), 3) for i, d in enumerate(DOMAINS)})
a = [float(alpha(items[:, f::30])) for f in range(30)]
print("facet alpha min/median/max", [round(v, 2) for v in (min(a), float(np.median(a)), max(a))])
