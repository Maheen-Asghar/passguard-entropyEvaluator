"""Zipf fitting: f(r) proportional to r^(-s).

Two complementary estimators are provided:

1. ``fit_powerlaw`` uses the ``powerlaw`` package (Clauset et al. MLE) on the
   distribution of *counts*. If rank-frequency follows r^(-s), the counts follow
   a power law with exponent alpha = 1 + 1/s, so s = 1 / (alpha - 1). It also
   gives the KS distance and a likelihood-ratio test against a lognormal.

2. ``fit_rank_zipf`` is a direct MLE of s on ranks 1..N under a truncated Zipf
   (counts treated as a multinomial sample). It is used as a cross-check and is
   cheap enough to bootstrap thousands of times.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp


@dataclass
class PowerlawResult:
    alpha: float
    s: float
    xmin: float
    n_tail: int
    ks_D: float
    lognormal_R: float      # >0 favours power law, <0 favours lognormal
    lognormal_p: float
    fit: object             # the powerlaw.Fit object, for plotting


def fit_powerlaw(counts, xmin: float | None = None) -> PowerlawResult:
    import powerlaw

    data = np.asarray(counts, dtype=float)
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore")
        fit = powerlaw.Fit(data, xmin=xmin, discrete=False, verbose=False)
        R, p = fit.distribution_compare("power_law", "lognormal",
                                        normalized_ratio=True)
    a = float(fit.power_law.alpha)
    return PowerlawResult(
        alpha=a, s=1.0 / (a - 1.0), xmin=float(fit.power_law.xmin),
        n_tail=int((data >= fit.power_law.xmin).sum()),
        ks_D=float(fit.power_law.D), lognormal_R=float(R),
        lognormal_p=float(p), fit=fit,
    )


def bootstrap_powerlaw_s(counts, xmin: float, n_boot: int = 300,
                         seed: int = 0) -> np.ndarray:
    """Nonparametric bootstrap of s with xmin held at the full-sample value.

    Holding xmin fixed is standard practice and keeps the bootstrap fast; it
    slightly understates uncertainty, which we note in the report.
    """
    import powerlaw

    rng = np.random.default_rng(seed)
    data = np.asarray(counts, dtype=float)
    tail = data[data >= xmin]
    out = np.empty(n_boot)
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore")
        for i in range(n_boot):
            sample = rng.choice(tail, size=len(tail), replace=True)
            a = powerlaw.Fit(sample, xmin=xmin, discrete=False,
                             verbose=False).power_law.alpha
            out[i] = 1.0 / (a - 1.0)
    return out


def _neg_loglik(s: float, counts: np.ndarray, log_r: np.ndarray) -> float:
    log_norm = logsumexp(-s * log_r)
    return float(s * (counts * log_r).sum() + counts.sum() * log_norm)


def fit_rank_zipf(counts) -> float:
    """MLE of s for counts at ranks 1..N (counts sorted descending)."""
    c = np.sort(np.asarray(counts, dtype=float))[::-1]
    log_r = np.log(np.arange(1, len(c) + 1))
    res = minimize_scalar(_neg_loglik, bounds=(0.05, 5.0), method="bounded",
                          args=(c, log_r))
    return float(res.x)


def bootstrap_rank_zipf(counts, n_boot: int = 1000, seed: int = 0) -> np.ndarray:
    """Bootstrap s by resampling *passwords* (their counts) with replacement.

    Resampling accounts instead (multinomial) gives an absurdly narrow CI with
    billions of observations, because it only captures sampling noise and not
    uncertainty about the shape of the curve.
    """
    rng = np.random.default_rng(seed)
    c = np.asarray(counts, dtype=float)
    return np.array([fit_rank_zipf(rng.choice(c, size=len(c), replace=True))
                     for _ in range(n_boot)])


def ols_loglog_s(counts) -> float:
    """Straight-line log-log regression slope (shown only for comparison)."""
    c = np.sort(np.asarray(counts, dtype=float))[::-1]
    c = c[c > 0]
    r = np.arange(1, len(c) + 1)
    slope, _ = np.polyfit(np.log10(r), np.log10(c), 1)
    return float(-slope)


def ci(samples: np.ndarray, level: float = 0.95) -> tuple[float, float]:
    lo = (1 - level) / 2
    return (float(np.quantile(samples, lo)), float(np.quantile(samples, 1 - lo)))
