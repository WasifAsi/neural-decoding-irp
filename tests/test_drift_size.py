"""Tests for irp.drift_size on synthetic data (no files needed)."""
import numpy as np
import pytest

from irp import drift_size as ds


def day(n_per_dir=24, C=20, shift=0.0, seed=0, noise=0.5):
    """Synthetic day: cosine electrodes; `shift` adds a fixed change to every direction mean."""
    rng = np.random.default_rng(seed)
    pds = np.random.default_rng(99).uniform(0, 2 * np.pi, C)
    direction = np.tile(np.arange(8), n_per_dir)
    theta = np.radians(direction * 45.0)[:, None]
    means = 5 + np.cos(theta - pds[None, :]) + shift * np.sin(3 * theta + pds[None, :])
    return means + noise * rng.standard_normal(means.shape), direction


def ratios(df):
    return ds.summarize(df).set_index("measure")


def test_no_drift_gives_ratio_near_1():
    (r0, d0), (r1, d1) = day(seed=1), day(seed=2)
    s = ratios(ds.noise_compare(r0, d0, r1, d1, np.ones(20, bool), n_rep=200))
    for m in ("pop", "elec", "abs_dpd"):
        assert 0.85 < s.loc[m, "ratio"] < 1.15 and s.loc[m, "ratio_lo"] < 1 < s.loc[m, "ratio_hi"]


def test_real_drift_gives_ratio_above_1():
    (r0, d0), (r1, d1) = day(seed=1), day(shift=1.0, seed=2)
    s = ratios(ds.noise_compare(r0, d0, r1, d1, np.ones(20, bool), n_rep=200))
    assert s.loc["pop", "ratio_lo"] > 1 and s.loc["elec", "ratio_lo"] > 1


def test_split_halves_disjoint_and_balanced():
    _, d = day(n_per_dir=7)
    a, b = ds.split_halves(d, 3, np.random.default_rng(0))
    assert not set(a) & set(b)
    assert np.all(np.bincount(d[a], minlength=8) == 3) and np.all(np.bincount(d[b], minlength=8) == 3)
    assert ds.matched_k(d, d[:50]) == min(np.bincount(d[:50], minlength=8)) // 2
    with pytest.raises(ValueError):
        ds.split_halves(d, 4, np.random.default_rng(0))


def test_matching_keeps_counts_equal_no_reuse_and_caliper():
    rng = np.random.default_rng(0)
    d_src, d_dev = np.repeat(np.arange(8), 10), np.repeat(np.arange(8), 12)
    f_src, f_dev = rng.normal(0, 1, (80, 2)), rng.normal(0.3, 1, (96, 2))
    s, v = ds.match_trials(f_src, d_src, f_dev, d_dev, scale=np.ones(2))
    assert len(s) == len(v) and len(set(s)) == len(s) and len(set(v)) == len(v)
    assert np.all(d_src[s] == d_dev[v])
    assert np.all(np.linalg.norm(f_src[s] - f_dev[v], axis=1) <= ds.CALIPER)
    s2, v2 = ds.match_trials(f_src, d_src, f_src, d_src, scale=np.ones(2))
    assert np.array_equal(np.sort(s2), np.arange(80)) and np.array_equal(s2, v2)    # identical -> all, self


def test_path_deviation():
    straight = np.array([[0, 1, 2, 3], [0, 0, 0, 0]], float)
    bent = np.array([[0, 1, 2], [0, 1, 0]], float)
    assert ds.path_deviation(straight) == 0 and ds.path_deviation(bent) == pytest.approx(0.5)


def test_windows_and_peak_alignment():
    win = np.arange(-300, 700, 50)
    R = np.broadcast_to(win[None, :, None].astype(float), (3, 20, 1)).copy()
    assert ds.window_mean(R, win, 0, 300)[0, 0] == pytest.approx(125)          # bins 0..250
    rates, ok = ds.peak_aligned(R, win, [200, 640, -200])
    assert ok.tolist() == [True, False, False]
    assert rates[0, 0] == pytest.approx(175)                                    # bins -50..400


def test_verdict_helpers():
    assert ds.exceeds_noise([1.2, 1.1, 1.3, 1.05, 0.9]) == (True, 4)
    assert ds.behaviour_explains([1, 1, 1, 1, 1], [0.4, 0.4, 0.9, 0.9, 0.9], [1.2, 1.2, 1.2, 0.95, 1.2]) == (False, 3)
    assert ds.timing_sensitive(7, {"a": 6, "b": 8}, (2, 12))[0] is False
    assert ds.timing_sensitive(7, {"a": 3}, (2, 12))[0] is True
    assert ds.timing_sensitive(7, {"a": 6}, (-1, 12))[0] is True
