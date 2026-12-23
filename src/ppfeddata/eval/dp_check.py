"""Phase 12 red flag: epsilon of a DP run recomputed WITHOUT Opacus.

The Sampled Gaussian mechanism (Poisson subsampling with rate q, noise multiplier sigma) has Renyi-DP at integer order a (Mironov, Talwar and
Zhang, 2019)

    A_a = sum_{k=0..a} C(a, k) (1 - q)^(a - k) q^k exp((k^2 - k) / (2 sigma^2)),      RDP(a) = log(A_a) / (a - 1)   per step,

and T steps compose additively. The conversion to (eps, delta) is the improved bound of Balle et al. (2020), the same one Opacus applies:

    eps = T * RDP(a) + log((a - 1) / a) - (log(delta) + log(a)) / (a - 1),         minimised over the order a.

Only integer orders are used here (Opacus also tries fractional orders below 11), so the value is the same or slightly larger than the one
Opacus reports; a large gap in either direction means the step counters, the noise multipliers or the accountant are wrong.

FedDP-Marginal has no steps: its epsilon is recomputed from the exact distribution of its noise (second part of this file).
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Iterable, Mapping, Sequence

import numpy as np
from scipy.optimize import brentq
from scipy.special import gammaln, ive, log_ndtr, logsumexp, xlog1py, xlogy

ORDERS = tuple(range(2, 257))


def log_a_int(q: float, sigma: float, alpha: int) -> float:
    """log A_alpha of the Sampled Gaussian mechanism, summed in log space."""
    k = np.arange(alpha + 1, dtype=float)
    logs = (gammaln(alpha + 1) - gammaln(k + 1) - gammaln(alpha - k + 1) + xlog1py(alpha - k, -q) + xlogy(k, q) + (k * k - k) / (2.0 * sigma ** 2))
    return float(logsumexp(logs))


def rdp_int(q: float, sigma: float, alpha: int) -> float:
    return log_a_int(q, sigma, alpha) / (alpha - 1)


def epsilon_independent(sigma: float, q: float, steps: int, delta: float, orders: Iterable[int] = ORDERS, sigma_stat: float | None = None) -> float:
    """eps of `steps` Sampled-Gaussian steps; 0 steps -> 0, sigma = 0 -> infinity. `sigma_stat` adds one Gaussian release without
    subsampling (RDP a / (2 sigma_stat^2), the residual statistics of optimisation O1)."""
    if steps <= 0 and not sigma_stat:
        return 0.0
    if (steps > 0 and sigma <= 0) or (sigma_stat is not None and sigma_stat <= 0):
        return float("inf")
    best = float("inf")
    for a in orders:
        rdp = (steps * rdp_int(q, sigma, int(a)) if steps > 0 else 0.0) + (a / (2.0 * sigma_stat ** 2) if sigma_stat else 0.0)
        eps = rdp + math.log((a - 1) / a) - (math.log(delta) + math.log(a)) / (a - 1)
        best = min(best, eps)
    return max(best, 0.0)


def loader_steps_per_epoch(n: int, batch_size: int) -> int:
    """len(DPDataLoader) of Opacus: int(1 / sample_rate) with sample_rate = 1 / ceil(n / batch_size). The float division can land just below
    the integer (1 / (1 / 99) = 98.99999999999999), so a few client sizes run one step per epoch fewer than ceil(n / batch_size)."""
    return int(1.0 / (1.0 / math.ceil(n / batch_size)))


def recompute_run(spec: Mapping[str, Any], counted_steps: Mapping[Any, int] | None, reported_eps_max: float) -> dict[str, Any]:
    """Recompute the epsilon of one DP run from its spec (client sizes, noise multipliers, batch size, rounds, local epochs, delta).

    `eps_counted` uses the step counters the run logged (what the report uses); the counters are checked against the plan
    (rounds x local epochs x ceil(n_i / B)) and against the length Opacus' Poisson loader really has (`loader_steps_per_epoch`).
    The configuration's epsilon is the maximum over clients. The sampling rate is the loader's: 1 / ceil(n_i / B).
    """
    dp = spec["dp"]
    sizes, sigmas, bs = spec["partition_sizes"], dp["sigmas"], int(spec["hp"]["batch_size"])
    delta, rounds, epochs = float(dp["delta"]), int(spec["rounds"]), int(spec["local_epochs"])
    counted_steps = counted_steps or {}
    ss = dp.get("sigma_stat")
    rows = []
    for i, (n, s) in enumerate(zip(sizes, sigmas)):
        per_epoch = math.ceil(int(n) / bs)
        q = 1.0 / per_epoch
        planned = rounds * epochs * per_epoch
        loader = rounds * epochs * loader_steps_per_epoch(int(n), bs)
        counted = int(counted_steps.get(str(i), counted_steps.get(i, 0)))
        rows.append({"client": i, "n": int(n), "sigma": float(s), "q": q, "planned_steps": planned, "loader_steps": loader, "counted_steps": counted,
                     "eps_planned": epsilon_independent(float(s), q, planned, delta, sigma_stat=ss), "eps_counted": epsilon_independent(float(s), q, counted, delta, sigma_stat=ss)})
    eps = max(r["eps_counted"] for r in rows)
    rel = (eps - float(reported_eps_max)) / float(reported_eps_max) if reported_eps_max else float("nan")
    return {"rows": rows, "eps_independent": float(eps), "eps_reported": float(reported_eps_max), "rel_diff": float(rel),
            "steps_match_plan": all(r["planned_steps"] == r["counted_steps"] for r in rows),
            "steps_match_loader": all(r["loader_steps"] == r["counted_steps"] for r in rows), "target_eps": dp.get("target_eps"), "delta": delta}


# --------------------------------------------------------------------------------------------------
# FedDP-Marginal (SPEC_DEVIATIONS C.29): epsilon from the noise distribution itself, not from the bound the project calibrates with
# --------------------------------------------------------------------------------------------------
EXACT_ORDERS = np.array(sorted(set(range(2, 65)) | set(range(66, 257, 6))), dtype=float)
ABOVE_TOL = 1e-3                          # the reported epsilon is an upper bound: an exact value above it by more than this fraction is an error


def marginal_tables(n_attrs: int) -> dict[str, int]:
    """Count tables per release: one per attribute, one per pair, then the root table and one per tree edge. A record adds 1 to one cell of each."""
    return {"fine": n_attrs, "pairs": n_attrs * (n_attrs - 1) // 2, "edges": n_attrs}


@lru_cache(maxsize=16)
def _skellam_log_pmf(mu: float, shift: int) -> np.ndarray:
    """log(e^-mu I_|k|(mu)) of Skellam noise of variance mu, over a range wide enough for the largest order; values that underflow are cut."""
    n = int(EXACT_ORDERS[-1] * shift + 14 * math.sqrt(mu) + 60)
    with np.errstate(divide="ignore"):
        lp = np.log(ive(np.abs(np.arange(-n, n + 1)), mu))
    return lp[np.isfinite(lp)]


@lru_cache(maxsize=65536)
def _skellam_rdp_cell(mu: float, shift: int, order: float) -> float:
    """Renyi divergence of integer `order` between Skellam noise of variance mu moved by `shift` and the same noise unmoved, summed over its
    probabilities. Infinity when the sum would be cut by the range, so the epsilon built from it stays an upper bound."""
    lp = _skellam_log_pmf(mu, shift)
    t = order * lp[:-shift] + (1 - order) * lp[shift:]
    return float(logsumexp(t) / (order - 1)) if max(t[0], t[-1]) - t.max() < -30 else float("inf")


def epsilon_skellam_exact(releases: Iterable[tuple[int, float]], delta: float, shift: int = 1) -> float:
    """eps of Skellam releases [(number of tables, variance per cell), ...]; the protected unit moves one cell of every table by `shift`.
    Every order gives a valid epsilon; the search starts at the best order of the Gaussian with the same variances and walks to the minimum."""
    rel = [(int(m), float(mu)) for m, mu in releases]
    conv = lambda a: math.log((a - 1) / a) - (math.log(delta) + math.log(a)) / (a - 1)                    # noqa: E731
    eps = lambda i: sum(m * _skellam_rdp_cell(mu, int(shift), float(EXACT_ORDERS[i])) for m, mu in rel) + conv(float(EXACT_ORDERS[i]))      # noqa: E731
    half = sum(m * shift ** 2 / (2 * mu) for m, mu in rel)
    i = min(range(len(EXACT_ORDERS)), key=lambda j: EXACT_ORDERS[j] * half + conv(float(EXACT_ORDERS[j])))
    best = eps(i)
    for step in (-1, 1):
        j = i + step
        while 0 <= j < len(EXACT_ORDERS) and (e := eps(j)) <= best:
            best, j = e, j + step
    return float(best)


def epsilon_gaussian_exact(releases: Iterable[tuple[int, float]], delta: float, shift: int = 1) -> float:
    """eps of Gaussian releases [(number of tables, std per cell), ...] from the exact trade-off of the Gaussian mechanism (Balle and Wang, 2018):
    delta(eps) = Phi(m/2 - eps/m) - e^eps Phi(-m/2 - eps/m) with m = the L2 norm of the change over the std."""
    m = shift * math.sqrt(sum(t / s ** 2 for t, s in releases))
    gap = lambda e: math.exp(log_ndtr(m / 2 - e / m)) - math.exp(e + log_ndtr(-m / 2 - e / m)) - delta      # noqa: E731
    return float(brentq(gap, 0.0, 2000.0, xtol=1e-10)) if gap(0.0) > 0 else 0.0


def recompute_marginal(mechanism: str, scales: Mapping[str, float], n_attrs: int, delta: float, reported: float, unit_rows: int = 1,
                       noise_share: float = 1.0, by_honest: Mapping[Any, float] | None = None) -> dict[str, Any]:
    """Exact epsilon of one FedDP-Marginal run next to the reported one, also when only h clients add their noise (`by_honest`: h -> reported
    epsilon). `scales` = variance (Skellam) or std (Gaussian) of the summed noise per cell; a client adds `noise_share` of the variance."""
    tables = marginal_tables(int(n_attrs))

    def exact(part: float) -> float:
        if mechanism == "skellam":
            return epsilon_skellam_exact([(tables[s], float(scales[s]) * part) for s in tables], delta, int(unit_rows))
        return epsilon_gaussian_exact([(tables[s], float(scales[s]) * math.sqrt(part)) for s in tables], delta, int(unit_rows))

    e = exact(1.0)
    honest = {int(h): (float(r), exact(int(h) * float(noise_share))) for h, r in (by_honest or {}).items()}
    excess = max([e / float(reported) - 1.0] + [x / r - 1.0 for r, x in honest.values()])
    return {"eps_exact": e, "eps_reported": float(reported), "rel_diff": e / float(reported) - 1.0, "max_excess": float(excess),
            "honest_checked": len(honest), "above": bool(excess > ABOVE_TOL)}
