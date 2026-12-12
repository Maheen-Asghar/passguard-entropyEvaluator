import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passguard import features as F, metrics as M, zipf as Z  # noqa: E402


# ---- features --------------------------------------------------------------
def test_naive_entropy_matches_web_tool_example():
    # P@ssw0rd1: L=9, N=26+26+10+33=95 -> 59.1 bits (the explainer's number)
    assert F.charset_size("P@ssw0rd1") == 95
    assert F.naive_entropy("P@ssw0rd1") == pytest.approx(9 * math.log2(95))
    assert round(F.naive_entropy("P@ssw0rd1"), 1) == 59.1


def test_empty_and_digits():
    assert F.naive_entropy("") == 0
    assert F.naive_entropy("123456") == pytest.approx(6 * math.log2(10))
    assert F.class_label("123456") == "digits only"
    assert F.class_label("monkey123") == "lowercase + digits"
    assert F.class_label("Pass word") == "includes symbols"


def test_cleaning():
    assert F.clean_password("  abc\x00d\t ") == "abcd"


def test_word_plus_digits():
    assert F.is_word_plus_digits("monkey123")
    assert not F.is_word_plus_digits("xqzvj123")
    assert not F.is_word_plus_digits("123monkey")


# ---- metrics ---------------------------------------------------------------
def test_bonneau_metrics():
    p = M.probabilities([50, 30, 20])
    assert M.min_entropy(p) == pytest.approx(1.0)
    assert M.beta_success(p, 2) == pytest.approx(0.8)
    assert M.guess_curve(p, np.array([1, 2, 3, 10])).tolist() == pytest.approx([0.5, 0.8, 1, 1])
    assert M.guesses_for_success(p, 0.75) == 2


def test_probabilities_sorted_and_denominator():
    p = M.probabilities([1, 3, 2], denominator=12)
    assert p.tolist() == pytest.approx([0.25, 1 / 6, 1 / 12])


def test_uniform_curve_caps_at_one():
    u = M.uniform_curve([1, 2 ** 10, 2 ** 20], H_bits=10)
    assert u.tolist() == pytest.approx([2 ** -10, 1, 1])


def test_log_betas_bounds():
    b = M.log_betas(10_000)
    assert b[0] == 1 and b[-1] == 10_000 and np.all(np.diff(b) > 0)


# ---- zipf ------------------------------------------------------------------
def test_rank_zipf_recovers_exponent():
    rng = np.random.default_rng(1)
    r = np.arange(1, 5001)
    p = r ** -0.8 / (r ** -0.8).sum()
    counts = rng.multinomial(2_000_000, p)
    assert Z.fit_rank_zipf(counts) == pytest.approx(0.8, abs=0.02)
