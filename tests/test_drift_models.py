"""Tests for irp.drift_models on synthetic drift (no files needed)."""
import numpy as np
import pytest

from irp import drift_models as dm

TH = dm.THETA[:, None]


def noisy_halves(true, sd=0.1, seed=0):
    """Two independent noisy copies (8, C) of a true drift."""
    rng = np.random.default_rng(seed)
    return true + sd * rng.standard_normal(true.shape), true + sd * rng.standard_normal(true.shape)


def mean_errors(true, sd=0.1, reps=20):
    tot = {m: 0.0 for m in dm.MODELS}
    for s in range(reps):
        e = dm.lodo_errors(*noisy_halves(true, sd, seed=s))
        for m in tot:
            tot[m] += e[m].mean() / reps
    return tot


def test_basis_is_orthonormal():
    B = dm.fourier_basis()
    assert np.allclose(B.T @ B, np.eye(8))


def test_shared_drift_m1_wins():
    rng = np.random.default_rng(1)
    true = np.broadcast_to(rng.normal(0, 1, 50), (8, 50)).copy()
    e = mean_errors(true)
    assert e["M1"] < e["M0"] and e["M1"] < e["M2"] < e["M3"]


def test_cosine_drift_m2_wins():
    rng = np.random.default_rng(2)
    b, u, v = rng.normal(0, 0.3, (3, 50))
    true = b + u * np.cos(TH) + v * np.sin(TH)
    e = mean_errors(true)
    assert e["M2"] < e["M1"] and e["M2"] < e["M0"] and e["M2"] < e["M3"]


def test_noise_floor_and_variance_shares_cosine():
    rng = np.random.default_rng(3)
    u, v = rng.normal(0, 1, (2, 200))
    true = u * np.cos(TH) + v * np.sin(TH)
    dA, dB = noisy_halves(true, sd=0.05)
    assert dm.noise_floor(dA, dB).mean() == pytest.approx(0.05 ** 2, rel=0.2)
    sh = dm.shares(dm.component_energy(dA, dB))
    assert sh["h1"] > 0.99 and abs(sh["shared"]) < 0.01


def tuned(pd_deg, depth, base, gain=1.0):
    """(8, C) direction means of cosine electrodes."""
    return gain * (base + depth * np.cos(TH - np.radians(pd_deg)))


def test_pure_gain_is_all_inphase_and_slope_1():
    rng = np.random.default_rng(4)
    pd_, depth, base = rng.uniform(0, 360, 80), rng.uniform(0.5, 1.5, 80), rng.uniform(2, 4, 80)
    gain = rng.uniform(0.7, 1.3, 80)
    true = tuned(pd_, depth, base, gain) - tuned(pd_, depth, base)
    dA, dB = noisy_halves(true, sd=0.02)
    Eg, Eq = dm.gain_rotation_energy(dA, dB, pd_)
    assert Eg > 0 and abs(Eq) < 0.01 * Eg
    xA, yA = dm.gain_xy(dA, pd_, base, depth)
    xB, yB = dm.gain_xy(dB, pd_, base, depth)
    assert dm.iv_slope(xA, xB, yA, yB) == pytest.approx(1.0, abs=0.05)


def test_pure_rotation_is_all_quadrature_and_sign():
    rng = np.random.default_rng(5)
    pd_, depth, base = rng.uniform(0, 360, 80), rng.uniform(0.5, 1.5, 80), 3.0
    true = tuned(pd_ + 10, depth, base) - tuned(pd_, depth, base)
    dA, dB = noisy_halves(true, sd=0.02)
    Eg, Eq = dm.gain_rotation_energy(dA, dB, pd_)
    assert Eq > 20 * abs(Eg)
    _, q = dm.inphase_quadrature(true, pd_)
    assert np.all(q > 0)                                            # CCW rotation -> positive quadrature


def test_gain_or_rotation_labels():
    assert dm.gain_or_rotation([1, 1, 1, 1, 5], [2, 2, 2, 2, 1]) == "mostly rotation"
    assert dm.gain_or_rotation([3, 3, 3, 3, 1], [1, 1, 1, 1, 2]) == "mostly gain"
    assert dm.gain_or_rotation([3, 3, 3, 1, 1], [1, 1, 1, 2, 2]) == "mixed"
