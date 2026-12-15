"""Tests for irp.trajectories on a small synthetic Session (no files needed).

Fake session: 3 history bins (filled with 999 so leaks are obvious) + 20 window bins, 3 channels,
direction d has d + 3 trials (3, 4, ..., 10), trials shuffled in time.
"""
import numpy as np
import pytest

from irp import trajectories as tr
from irp.data import Session

H, W, C = 3, 20, 3
COUNTS = np.arange(8) + 3                     # trials per direction: 3..10


def fake_session(seed=0) -> Session:
    rng = np.random.default_rng(seed)
    direction = rng.permutation(np.repeat(np.arange(8), COUNTS))
    n = len(direction)
    X = np.empty((n, H + W, C), np.float32)
    X[:, :H] = 999                                            # history bins: must be dropped
    X[:, H:] = rng.poisson(4, (n, W, C))
    return Session(name="Fake_20000101_001", monkey="Fake", date="2000-01-01", X=X,
                   V=np.zeros((n, W, 2), np.float32), direction=direction, trial_id=np.arange(n),
                   go_time=np.arange(n, dtype=float), onset_time=np.arange(n) + 0.3,
                   is_movement=np.zeros(W, bool), bin_start_ms=np.arange(-450, 700, 50),
                   n_hist=H, channels=[f"elec{i}" for i in range(C)])


# ---------------------------------------------------------------- chronological_halves
@pytest.mark.parametrize("n, n_calib", [(10, 5), (11, 5), (1, 0), (0, 0)])
def test_chronological_halves_sizes(n, n_calib):
    calib, test = tr.chronological_halves(n)
    assert len(calib) == n_calib and len(test) == n - n_calib
    assert np.array_equal(np.concatenate([calib, test]), np.arange(n))     # earlier half first, no overlap


# ---------------------------------------------------------------- window_rates
def test_window_rates_drops_history_and_takes_sqrt():
    s = fake_session()
    R = tr.window_rates(s)
    assert R.shape == (len(s.direction), W, C)
    assert R.max() < np.sqrt(999)                                           # no history bin left
    assert np.allclose(R ** 2, s.X[:, H:])
    assert np.allclose(tr.window_rates(s, transform="none"), s.X[:, H:])


def test_window_rates_rejects_unknown_transform():
    with pytest.raises(ValueError, match="transform"):
        tr.window_rates(fake_session(), transform="log")


# ---------------------------------------------------------------- direction_means
def test_direction_means_shape_counts_and_manual_average():
    s = fake_session()
    M, counts = tr.direction_means(s)
    assert M.shape == (8, W, C)
    assert np.array_equal(counts, COUNTS)
    for d in range(8):
        manual = np.sqrt(s.X[s.direction == d, H:].astype(float)).mean(0)
        assert np.allclose(M[d], manual)


def test_direction_means_uses_only_given_trials():
    s = fake_session()
    calib, _ = tr.chronological_halves(len(s.direction))
    M, counts = tr.direction_means(s, trials=calib)
    assert np.array_equal(counts, np.bincount(s.direction[calib], minlength=8))
    d = 0
    manual = np.sqrt(s.X[calib][s.direction[calib] == d, H:].astype(float)).mean(0)
    assert np.allclose(M[d], manual)


def test_balanced_draw_equal_counts_and_reproducible():
    s = fake_session()
    M1, c1 = tr.direction_means(s, n_per_dir=3, seed=7)
    M2, c2 = tr.direction_means(s, n_per_dir=3, seed=7)
    M3, _ = tr.direction_means(s, n_per_dir=3, seed=8)
    assert np.array_equal(c1, np.full(8, 3)) and np.array_equal(c1, c2)
    assert np.array_equal(M1, M2)                       # same seed -> same trials
    assert not np.array_equal(M1, M3)                   # other seed -> other trials
    groups = tr.balanced_indices(s.direction, np.arange(len(s.direction)), 3, seed=7)
    for d, g in enumerate(groups):
        assert len(set(g)) == 3 and np.all(s.direction[g] == d)


def test_balanced_draw_too_few_trials_raises():
    with pytest.raises(ValueError, match=r"direction 0 \(0°\) has 3 trial\(s\), need 4"):
        tr.direction_means(fake_session(), n_per_dir=4)


def test_direction_without_trials_raises():
    s = fake_session()
    no_dir0 = np.where(s.direction != 0)[0]
    with pytest.raises(ValueError, match="direction 0"):
        tr.direction_means(s, trials=no_dir0)


# ---------------------------------------------------------------- split halves
def test_split_halves_disjoint_equal_size_reproducible():
    s = fake_session()
    trials = np.arange(len(s.direction))
    h1, h2 = tr.split_half_indices(s.direction, trials, seed=3)
    for d in range(8):
        assert len(h1[d]) == len(h2[d]) == COUNTS[d] // 2               # one dropped if odd
        assert not set(h1[d]) & set(h2[d])
        assert np.all(s.direction[h1[d]] == d) and np.all(s.direction[h2[d]] == d)
    again = tr.split_half_indices(s.direction, trials, seed=3)
    assert all(np.array_equal(a, b) for a, b in zip(h1, again[0]))


def test_split_half_means_match_indices():
    s = fake_session()
    M1, M2, counts = tr.split_half_means(s, seed=3)
    h1, h2 = tr.split_half_indices(s.direction, np.arange(len(s.direction)), seed=3)
    assert M1.shape == M2.shape == (8, W, C)
    assert np.array_equal(counts, COUNTS // 2)
    R = np.sqrt(s.X[:, H:].astype(float))
    assert np.allclose(M1[5], R[h1[5]].mean(0)) and np.allclose(M2[5], R[h2[5]].mean(0))


def test_split_half_too_few_trials_raises():
    s = fake_session()
    one_of_dir0 = np.concatenate([np.where(s.direction == 0)[0][:1], np.where(s.direction != 0)[0]])
    with pytest.raises(ValueError, match="need 2"):
        tr.split_half_means(s, trials=one_of_dir0)


def test_split_halves_balanced_n_per_dir():
    s = fake_session()
    h1, h2 = tr.split_half_indices(s.direction, np.arange(len(s.direction)), seed=4, n_per_dir=1)
    assert all(len(a) == len(b) == 1 and not set(a) & set(b) for a, b in zip(h1, h2))
    M1, M2, counts = tr.split_half_means(s, seed=4, n_per_dir=1)
    assert np.array_equal(counts, np.ones(8)) and M1.shape == (8, W, C)
    with pytest.raises(ValueError, match="need 8"):           # direction 0 has 3 trials < 2 * 4
        tr.split_half_means(s, n_per_dir=4)


def test_window_rates_smoothing_uses_history_then_drops_it():
    s = fake_session()
    s.X[:] = 0
    s.X[:, :H] = 4.0                                          # activity only in the history bins
    raw = tr.window_rates(s)
    sm = tr.window_rates(s, smooth_sd_bins=2)
    assert raw.shape == sm.shape == (len(s.direction), W, C)
    assert np.all(raw == 0)
    assert np.all(sm[:, 0] > 0) and np.all(sm[:, 0] > sm[:, 5])  # history leaks into the first window bins
    const = fake_session()
    const.X[:] = 9.0
    assert np.allclose(tr.window_rates(const, smooth_sd_bins=2), 3.0)   # smoothing keeps a constant
