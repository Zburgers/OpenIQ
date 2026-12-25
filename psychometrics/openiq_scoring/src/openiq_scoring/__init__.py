"""Fixed-form logistic IRT with a standard-normal prior."""

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from math import isfinite, log, log1p, sqrt
from numbers import Integral

import numpy as np

__all__ = ["ItemParams", "NoEstimate", "ScoreResult", "ScoringError", "posterior", "score", "test_information"]

_GRID_STEP = 0.01
_INITIAL_BOUND = 6
_EXPANSION_STEP = 2
_MAX_EXPANSIONS = 5
_EDGE_TOLERANCE = 1e-6


@dataclass(frozen=True)
class ItemParams:
    a: float
    b: float
    c: float = 0.0


@dataclass(frozen=True)
class NoEstimate:
    reason: str = "no observed items"


class ScoringError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class ScoreResult:
    theta_eap: float
    se_eap: float
    ci95: tuple[float, float]
    theta_map: float
    se_map: float
    n_observed: int
    n_total: int
    grid_bounds: tuple[float, float]
    grid_step: float
    num_err: float
    flags: tuple[str, ...]
    model_id: str
    model_version: str
    form_id: str
    form_version: str
    manifest_hash: str
    param_hash: str

    def to_dict(self) -> dict:
        result = asdict(self)
        result["ci95"] = list(self.ci95)
        result["grid_bounds"] = list(self.grid_bounds)
        result["flags"] = list(self.flags)
        return result


def _log_probabilities(thetas: np.ndarray, item: ItemParams):
    z = item.a * (thetas - item.b)
    log_core = -np.logaddexp(0.0, -z)
    log_core_complement = -np.logaddexp(0.0, z)
    log_incorrect = log1p(-item.c) + log_core_complement
    log_correct = log_core
    if item.c:
        log_correct = np.logaddexp(log(item.c), log1p(-item.c) + log_core)
    return log_core, log_correct, log_incorrect


def test_information(
    params: Mapping[str, ItemParams] | Iterable[ItemParams], thetas
) -> np.ndarray:
    """Sum the item information at each theta on the logistic metric."""
    items = params.values() if isinstance(params, Mapping) else params
    thetas = np.asarray(thetas, dtype=float)
    information = np.zeros_like(thetas)
    for item in items:
        log_core, log_correct, log_incorrect = _log_probabilities(thetas, item)
        # p' = a * logistic_core * (1 - p), which cancels one factor of 1 - p.
        log_core_over_correct = log_core - log_correct if item.c else 0.0
        log_information = 2 * log(item.a) + log_core + log_incorrect + log_core_over_correct
        information += np.exp(log_information)
    return information


def _posterior(bound, step, observed):
    half_steps = round(bound / step)
    thetas = np.arange(-half_steps, half_steps + 1) * step
    log_posterior = -0.5 * thetas**2
    for item, response in observed:
        _, log_correct, log_incorrect = _log_probabilities(thetas, item)
        log_posterior += log_correct if response else log_incorrect

    # Shift before exponentiating, then normalize (log-sum-exp softmax).
    weights = np.exp(log_posterior - np.max(log_posterior))
    weights /= np.sum(weights)
    return thetas, log_posterior, weights


def posterior(params: Mapping[str, ItemParams], responses: Mapping[str, int], bounds):
    """Return the scoring grid and its posterior weights, for a result's own grid_bounds."""
    thetas, _, weights = _posterior(bounds[1], _GRID_STEP, [(params[key], responses[key]) for key in responses])
    return thetas, weights


def _validate_params(item, family):
    if (
        not isinstance(item, ItemParams)
        or not all(isfinite(value) for value in (item.a, item.b, item.c))
        or item.a <= 0
        or not 0 <= item.c < 1
        or (family == "1PL" and item.a != 1)
        or (family in ("1PL", "2PL") and item.c != 0)
    ):
        raise ScoringError("param_family_mismatch")


def score(
    form: dict, model: dict, params: dict[str, ItemParams], responses: dict[str, int]
) -> ScoreResult | NoEstimate:
    """Estimate ability from observed responses in manifest order."""
    item_ids = form["item_ids"]
    if responses.keys() - set(item_ids):
        raise ScoringError("unknown_item")
    if any(
        isinstance(value, bool) or not isinstance(value, Integral) or value not in (0, 1)
        for value in responses.values()
    ):
        raise ScoringError("invalid_response")
    if not responses:
        return NoEstimate()

    family = model["family"]
    if family not in ("1PL", "2PL", "3PL"):
        raise ScoringError("param_family_mismatch")
    observed = []
    for item_id in item_ids:
        if item_id in params or item_id in responses:
            _validate_params(params.get(item_id), family)
        if item_id in responses:
            observed.append((params[item_id], responses[item_id]))

    for expansion in range(_MAX_EXPANSIONS + 1):
        bound = _INITIAL_BOUND + expansion * _EXPANSION_STEP
        thetas, log_posterior, weights = _posterior(bound, _GRID_STEP, observed)
        if weights[0] + weights[-1] < _EDGE_TOLERANCE:
            flags = ()
            break
    else:
        flags = ("grid_overflow",)

    theta_eap = float(np.sum(thetas * weights))
    se_eap = sqrt(np.sum(weights * (thetas - theta_eap) ** 2))
    ci_indices = np.searchsorted(np.cumsum(weights), [0.025, 0.975])
    ci95 = (float(thetas[ci_indices[0]]), float(thetas[ci_indices[1]]))
    theta_map = float(thetas[np.argmax(log_posterior)])
    map_information = test_information((item for item, _ in observed), [theta_map])[0]
    fine_thetas, _, fine_weights = _posterior(bound, _GRID_STEP / 2, observed)
    return ScoreResult(
        theta_eap=theta_eap,
        se_eap=se_eap,
        ci95=ci95,
        theta_map=theta_map,
        se_map=1 / sqrt(1 + map_information),
        n_observed=len(observed),
        n_total=len(item_ids),
        grid_bounds=(-float(bound), float(bound)),
        grid_step=_GRID_STEP,
        num_err=abs(float(np.sum(fine_thetas * fine_weights)) - theta_eap),
        flags=flags,
        model_id=model["model_id"],
        model_version=model["model_version"],
        form_id=form["form_id"],
        form_version=form["form_version"],
        manifest_hash=form["manifest_hash"],
        param_hash=model["param_hash"],
    )
