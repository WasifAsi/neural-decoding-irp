"""Tests for irp.time_trend (research log 2026-12-24)."""
import numpy as np
from scipy.stats import spearmanr

from irp import time_trend as tt

DAYS = {"A": [1, 2, 3, 9, 10, 14, 15, 36], "B": [8, 14, 15, 22, 24, 25, 28], "C": [4, 5, 6, 7, 8, 19, 23, 24],
        "D": [1, 2, 54, 56, 57, 62, 64]}


def _groups(f):
    return {m: (np.array(d), np.array([f(m, i, x) for i, x in enumerate(d)])) for m, d in DAYS.items()}


def test_rho_equals_scipy_also_with_ties():
    rng = np.random.default_rng(0)
    g = {m: (np.array(d), np.round(rng.normal(size=len(d)), 0)) for m, d in DAYS.items()}
    out = tt.trend(g, n_perm=10)
    for m, (d, v) in g.items():
        assert np.isclose(out["rho"][m], spearmanr(d, v).statistic)


def test_falling_rising_and_level_differences():
    # a different level per monkey must not matter: only the order inside each monkey counts
    level = dict(A=0, B=-5, C=3, D=9)
    down = tt.trend(_groups(lambda m, i, x: level[m] - x))
    up = tt.trend(_groups(lambda m, i, x: level[m] + x))
    assert down["verdict"] == "YES" and np.isclose(down["combined"], -1) and down["p_negative"] < 0.001
    assert up["verdict"] == "OPPOSITE" and up["n_negative"] == 0


def test_one_strong_monkey_is_not_enough():
    out = tt.trend(_groups(lambda m, i, x: -x if m == "A" else (-1) ** i * (1 + i % 3) + 0.1 * x))
    assert out["n_negative"] < 3 and out["verdict"] == "NO CLEAR TREND"


def test_false_alarm_rate_is_about_alpha():
    rng = np.random.default_rng(1)
    p = [tt.trend(_groups(lambda m, i, x: rng.normal()), n_perm=300, seed=k)["p_negative"] for k in range(400)]
    assert 0.02 < np.mean(np.array(p) < 0.05) < 0.09


def test_slope():
    assert np.isclose(tt.slope_per_10_days([0, 10, 30], [1.0, 0.8, 0.4]), -0.2)
