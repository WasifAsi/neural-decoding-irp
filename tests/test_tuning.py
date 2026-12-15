"""Tests for irp.tuning on synthetic neurons (no files needed)."""
import numpy as np
import pytest

from irp import tuning
from irp.data import Session

W = 20


def cosine_rates(pd_deg, depth=2.0, base=5.0, noise=0.0, n_per_dir=30, seed=0):
    """(n, C) trial rates of cosine neurons with the given PDs, plus their direction labels."""
    rng = np.random.default_rng(seed)
    direction = np.repeat(np.arange(8), n_per_dir)
    theta = np.radians(direction * 45.0)[:, None]
    pd = np.radians(np.asarray(pd_deg, float))[None, :]
    rates = base + depth * np.cos(theta - pd) + noise * rng.standard_normal((len(direction), pd.shape[1]))
    return rates, direction


def test_recovers_pd_depth_and_baseline_without_noise():
    pds = [0, 30, 100, 225, 359]
    rates, direction = cosine_rates(pds, depth=2.0, base=5.0)
    fit = tuning.fit_cosine(rates, direction)
    assert np.allclose(tuning.pd_difference(pds, fit["pd_deg"]), 0, atol=1e-8)
    assert np.allclose(fit["depth"], 2.0) and np.allclose(fit["b0"], 5.0)
    assert np.allclose(fit["r2"], 1.0)
    assert np.all((fit["pd_deg"] >= 0) & (fit["pd_deg"] < 360))


def test_recovers_pd_with_noise():
    rates, direction = cosine_rates([70, 200], depth=2.0, noise=1.0, n_per_dir=40, seed=1)
    fit = tuning.fit_cosine(rates, direction)
    assert np.all(np.abs(tuning.pd_difference([70, 200], fit["pd_deg"])) < 10)
    assert np.all(fit["r2"] > 0.5)


def test_pure_noise_gives_low_r2_like_shuffles():
    rng = np.random.default_rng(2)
    direction = np.repeat(np.arange(8), 25)
    rates = 5 + rng.standard_normal((len(direction), 50))
    fit = tuning.fit_cosine(rates, direction)
    assert np.median(fit["r2"]) < 0.03
    null = tuning.shuffle_r2(rates, direction, n_shuffles=50, seed=0)
    assert null.shape == (50, 50)
    assert abs(np.median(fit["r2"]) - np.median(null)) < 0.02


def test_silent_channel_gives_nan_r2():
    rates, direction = cosine_rates([0], noise=0.0)
    rates = np.column_stack([rates, np.zeros(len(direction))])
    assert np.isnan(tuning.fit_cosine(rates, direction)["r2"][1])


def test_wrap360_never_returns_360():
    assert tuning.wrap360(-1e-15) == 0.0 and tuning.wrap360(-90) == 270 and tuning.wrap360(360) == 0


@pytest.mark.parametrize("a, b, expected", [(350, 10, 20), (10, 350, -20), (0, 180, -180),
                                            (90, 45, -45), (720, 0, 0), (100, 100, 0)])
def test_pd_difference_wraps(a, b, expected):
    assert tuning.pd_difference(a, b) == pytest.approx(expected)


def test_movement_rates_averages_movement_bins_only():
    n, H, C = 16, 3, 2
    X = np.zeros((n, H + W, C), np.float32)
    is_movement = np.zeros(W, bool)
    is_movement[6:16] = True
    X[:, H:][:, is_movement] = 4.0                 # sqrt -> 2
    X[:, :H] = 100.0                               # history: must be ignored
    s = Session(name="F", monkey="F", date="2000-01-01", X=X, V=np.zeros((n, W, 2)),
                direction=np.arange(n) % 8, trial_id=np.arange(n), go_time=np.zeros(n),
                onset_time=np.zeros(n), is_movement=is_movement, bin_start_ms=np.arange(-450, 700, 50),
                n_hist=H, channels=["a", "b"])
    assert np.allclose(tuning.movement_rates(s), 2.0)
