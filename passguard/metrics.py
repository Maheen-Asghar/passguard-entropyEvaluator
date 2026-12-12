"""Bonneau (2012) strength metrics and the guess-success curves."""
from __future__ import annotations

import numpy as np


def probabilities(counts, denominator: float | None = None) -> np.ndarray:
    """Counts sorted descending and divided by the denominator.

    Sorting gives the optimal attacker order, which is what lambda_beta assumes.
    """
    c = np.sort(np.asarray(counts, dtype=float))[::-1]
    total = float(denominator) if denominator is not None else c.sum()
    if total <= 0:
        raise ValueError("denominator must be positive")
    return c / total


def min_entropy(p: np.ndarray) -> float:
    """H_inf = -log2(p_1), the single most common password."""
    return float(-np.log2(p[0]))


def beta_success(p: np.ndarray, beta: int) -> float:
    """lambda_beta = sum of the beta largest probabilities."""
    return float(p[: int(beta)].sum())


def log_betas(max_beta: int, per_decade: int = 24) -> np.ndarray:
    """Integer guess budgets, log-spaced from 1 to max_beta (inclusive)."""
    n = int(np.ceil(np.log10(max_beta) * per_decade)) + 1
    b = np.unique(np.round(np.logspace(0, np.log10(max_beta), n)).astype(np.int64))
    return b[b <= max_beta]


def guess_curve(p: np.ndarray, betas: np.ndarray) -> np.ndarray:
    """Cumulative lambda_beta evaluated at each beta in `betas`."""
    cum = np.cumsum(p)
    idx = np.clip(np.asarray(betas, dtype=np.int64), 1, len(cum)) - 1
    return cum[idx]


def uniform_curve(betas, H_bits: float) -> np.ndarray:
    """P(success in beta guesses) if passwords were uniform over 2^H values."""
    return np.minimum(np.asarray(betas, dtype=float) / 2.0 ** H_bits, 1.0)


def guesses_for_success(p: np.ndarray, target: float) -> int | None:
    """Smallest beta with lambda_beta >= target, or None if never reached."""
    cum = np.cumsum(p)
    i = int(np.searchsorted(cum, target))
    return i + 1 if i < len(cum) else None
