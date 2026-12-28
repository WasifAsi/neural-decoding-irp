"""Tests for irp.same_day (research log 2026-12-24, within-day control)."""
import numpy as np
import pandas as pd
import pytest

from irp import layout_test as lt, same_day as sd

SETTINGS = dict(standardise="center", n_pca=20, alpha=1.0)


def test_three_way_is_ordered_disjoint_and_complete():
    d = np.random.default_rng(0).permutation(np.repeat(np.arange(8), 21))
    tr, ca, te = sd.three_way(d)
    assert np.array_equal(np.sort(np.concatenate([tr, ca, te])), np.arange(len(d)))
    for k in range(8):
        a, b, c = (p[d[p] == k] for p in (tr, ca, te))
        assert (len(a), len(b), len(c)) == (10, 5, 6) and a.max() < b.min() and b.max() < c.min()
    sh = sd.three_way(d, np.random.default_rng(1))
    assert np.array_equal(sd.counts(d, sh[0]), sd.counts(d, tr)) and not np.array_equal(sh[0], tr)


def test_enough_and_first_trials():
    assert sd.enough(np.repeat(np.arange(8), 16)) and not sd.enough(np.repeat(np.arange(8), 15))
    d = np.tile(np.arange(8), 3)
    assert np.array_equal(sd.first_trials(d, [2] + [1] * 7), np.arange(9))
    with pytest.raises(ValueError):
        sd.first_trials(d, [4] + [1] * 7)


def test_draws_use_only_calibration_trials_and_are_paired():
    d = np.tile(np.arange(8), 20)
    cal = sd.three_way(d)[1]
    dr = sd.draws("Chewie_x", d, cal)
    assert len(dr) == 3 * 3 * (8 + 2)
    by_dir = {}
    for c in dr:
        assert set(c["pos"]) <= set(cal) and sorted(set(d[c["pos"]])) == c["calibrated"]
        assert (np.bincount(d[c["pos"]], minlength=8)[c["calibrated"]] == c["r"]).all()
        for k in c["calibrated"]:                          # the same trials in every layout
            got = tuple(c["pos"][d[c["pos"]] == k])
            assert by_dir.setdefault((c["seed"], c["r"], k), got) == got


def _day(rng, shift, tuning, n_rep=24, H=3, W=20):
    """Synthetic day: rates = base + cosine tuning (two patterns) + a direction-dependent shift."""
    d = np.tile(np.arange(8), n_rep)
    th = d * np.pi / 4
    prof = np.sin(np.linspace(0, np.pi, H + W))[None, :, None]
    drive = np.stack([np.cos(th), np.sin(th), np.cos(2 * th), np.sin(2 * th)], 1)
    rate = 5 + prof * ((drive @ tuning)[:, None] + (drive @ shift)[:, None])
    X = rng.poisson(np.clip(rate, 0.05, None))
    V = prof[:, H:] * np.stack([np.cos(th), np.sin(th)], 1)[:, None]
    return X, V, d


def test_planted_direction_dependent_drift_shows_up_only_across_days():
    rng = np.random.default_rng(3)
    tuning, shift = rng.normal(0, 1.2, (4, 30)), rng.normal(0, 1.2, (4, 30))
    X0, V0, d0 = _day(rng, 0 * shift, tuning)
    X, V, d = _day(rng, shift, tuning)
    tr, ca, te = sd.three_way(d)
    dr, D = sd.draws("s", d, ca), {}
    for arm, (a, b, c) in dict(within=(X[tr], V[tr], d[tr]), across=(X0[tr], V0[tr], d0[tr])).items():
        rows, _ = sd.fit_rows(dict(session="s"), a, b, c, X, V, d, te, dr, 3, SETTINGS, 1.0)
        D[arm] = lt.d_s(rows, "offset", "spread4", "adjacent4")["s"]
    assert D["across"] < 0 and abs(D["within"]) < 0.25 * abs(D["across"])


def _table(d_w, d_a, across=2.0):
    rng = np.random.default_rng(0)
    return pd.DataFrame(dict(D_W=d_w + rng.normal(0, 0.005, 10), D_A=d_a + rng.normal(0, 0.005, 10),
                             change_within=1.0, change_across=across))


@pytest.mark.parametrize("d_w, d_a, across, label, adds", [
    (-0.05, -0.4, 2.0, sd.MOSTLY_CHANGE, True), (-0.35, -0.4, 2.0, sd.MOSTLY_SAME_DAY, True),
    (-0.40, -0.4, 2.0, sd.MOSTLY_SAME_DAY, False), (-0.2, -0.4, 2.0, sd.MIXED, True),
    (-0.05, 0.1, 2.0, sd.NOT_INTERPRETABLE, False), (-0.05, -0.4, 0.5, sd.NOT_INTERPRETABLE, True)])
def test_labels(d_w, d_a, across, label, adds):
    j = sd.judge(_table(d_w, d_a, across))
    assert j["label"] == label
    if d_w != d_a:
        assert j["Delta_holds"] == adds
