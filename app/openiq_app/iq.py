"""Map the OMIB theta estimate to an explicitly assumed IQ scale."""

from statistics import NormalDist

import numpy as np

VERSION = "iq-anchor-0.1"
NAME = "Estimated IQ (matrix reasoning)"
METHOD = (
    "The 95% range uses a fixed-seed simulation with a normal approximation to theta "
    "at the reported EAP and SE and independent draws for the four anchor assumptions."
)
MEAN_IQ, SD_IQ = 110, 13
MEAN_THETA, SD_THETA = 0.3, 0.9
ASSUMPTIONS = (
    {
        "name": "Average IQ of the study's applicants", "value": "Normal(110, 5)",
        "basis": (
            "The applicant mean was not measured. Uttl et al. (2024) reported about 102 for "
            "undergraduates, and a small German engineering sample averaged 116 "
            "(doi 10.1017/s0021932013000266)."
        ),
        "doi": "10.14293/pr2199.000694.v2",
    },
    {
        "name": "Spread of IQ among them (SD)", "value": "Normal(13, 1.5)",
        "basis": "Koch et al. (2022) expected a narrower spread among applicants.",
        "doi": "10.3390/jintelligence10030041",
    },
    {
        "name": "Their average on the puzzle scale", "value": "Normal(0.3, 0.2)",
        "basis": "Not published. Estimated from the study's item statistics (studies/002-omib-replication/SCALE_CHECK.md).",
        "doi": None,
    },
    {
        "name": "Their spread on the puzzle scale (SD)", "value": "Normal(0.9, 0.1)",
        "basis": "Not published. Estimated from the study's item statistics (studies/002-omib-replication/SCALE_CHECK.md).",
        "doi": None,
    },
)
_IQ_NORM = NormalDist(100, 15)
_Z95 = NormalDist().inv_cdf(0.975)


def anchored_iq(theta, mean=MEAN_IQ):
    return mean + SD_IQ * (theta - MEAN_THETA) / SD_THETA


def estimate_iq(theta, se, n_correct, n_observed):
    rng = np.random.Generator(np.random.PCG64(20221225))
    z = rng.standard_normal((5, 32768))
    m, s = MEAN_IQ + 5 * z[0], SD_IQ + 1.5 * z[1]
    mu, sigma = MEAN_THETA + 0.2 * z[2], SD_THETA + 0.1 * z[3]
    # Scale parameters represent standard deviations and must be positive.
    positive = (s > 0) & (sigma > 0)
    simulated = (m + s * (theta + se * z[4] - mu) / np.where(positive, sigma, 1))[positive]
    interval = np.quantile(simulated, [0.025, 0.975])
    estimate = anchored_iq(theta)
    return {
        "estimate": round(estimate),
        "range95": [round(float(bound)) for bound in interval],
        "percentile": round(100 * _IQ_NORM.cdf(estimate)),
        "percentile_range": [round(100 * _IQ_NORM.cdf(bound)) for bound in interval],
        "measurement_only_range95": [
            round(anchored_iq(theta - _Z95 * se)),
            round(anchored_iq(theta + _Z95 * se)),
        ],
        "at_ceiling": n_observed > 0 and n_correct == n_observed,
        "at_floor": n_observed > 0 and n_correct == 0,
        "assumptions": [dict(assumption) for assumption in ASSUMPTIONS],
        "sensitivity": [
            {"label": "If the applicants average 102 instead of 110", "estimate": round(anchored_iq(theta, 102))},
            {"label": "If they average 116 instead", "estimate": round(anchored_iq(theta, 116))},
        ],
        "method_version": VERSION,
    }
