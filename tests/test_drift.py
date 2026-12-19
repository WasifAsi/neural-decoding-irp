"""Tests for irp.drift on synthetic data (no files needed)."""
import numpy as np

from irp import drift, model
from test_adapters import H, make_day


def fitted():
    X, V, d = make_day()
    return model.Decoder("center", 10, 1.0).fit(X + 9.0, V, H), X + 9.0


def test_potent_part_reproduces_prediction_change_and_null_part_changes_nothing():
    dec, X = fitted()
    S = np.sqrt(X[..., dec.keep_])
    B = drift.potent_basis(dec)
    assert B.shape[1] == 2 * model.N_LAGS
    rng = np.random.default_rng(0)
    D = 0.3 * rng.standard_normal(S.shape)                       # any change, every bin and trial

    def pred(Sx):
        Xx = X.copy()
        Xx[..., dec.keep_] = Sx ** 2
        return dec.predict(Xx, H)

    assert (S + D).min() > 0
    base, full = pred(S), pred(S + D)
    pot, null = drift.project(D, B), D - drift.project(D, B)
    assert np.allclose(pred(S + pot), full, atol=1e-9)
    assert np.allclose(pred(S + null), base, atol=1e-9)
    assert np.abs(full - base).max() > 1e-2


def test_share_parts_and_chance():
    rng = np.random.default_rng(1)
    B = np.linalg.qr(rng.standard_normal((20, 3)))[0]
    D = rng.standard_normal((8, 5, 20))
    assert np.isclose(drift.share(drift.project(D, B), B), 1.0)
    assert drift.share(D - drift.project(D, B), B) < 1e-12
    parts = drift.split_parts(D)
    assert np.allclose(parts["shared"] + parts["direction"], D) and np.allclose(parts["direction"].mean(0), 0)
    uni = drift.chance(D, drift.random_bases(20, 3, 400, 0))
    assert abs(uni.mean() - 3 / 20) < 0.02                     # uniform subspaces: expected share p / n
    cov = np.diag([100.0] * 3 + [0.01] * 17)
    Dc = np.zeros((1, 1, 20))
    Dc[..., :3] = 1
    assert drift.chance(Dc, drift.random_bases(20, 3, 200, 0, cov)).mean() > 0.9   # covariance-matched


def test_angles_verdict_reversion():
    rng = np.random.default_rng(2)
    A = np.linalg.qr(rng.standard_normal((10, 3)))[0]
    assert np.allclose(drift.principal_angles_deg(A, A @ np.linalg.qr(rng.standard_normal((3, 3)))[0]), 0, atol=1e-6)
    assert drift.verdict([1, 1, 1, 1, 0], [0] * 5) == "drift avoids the read-out"
    assert drift.verdict([0] * 5, [1, 1, 1, 1, 1]) == "drift is concentrated in the read-out"
    assert drift.verdict([1, 1, 0, 0, 0], [0, 0, 1, 1, 0]) == "no preference"
    e = rng.standard_normal(10)
    assert np.isclose(drift.reversion(-0.5 * e, e, np.eye(10)), 0.5)


def synthetic_days(signal, n=40, noise=1.0, seed=0):
    """Source and new day (n trials per direction, 4 bins, 12 channels); new day = source means + signal."""
    rng = np.random.default_rng(seed)
    mean = rng.standard_normal((8, 4, 12))
    d = np.repeat(np.arange(8), n)
    T_src = mean[d] + noise * rng.standard_normal((len(d), 4, 12))
    T_dev = mean[d] + signal[d] + noise * rng.standard_normal((len(d), 4, 12))
    return T_src, d, T_dev, d


def mean_K(days, n_splits=40):
    return np.mean([drift.cross_moment(*drift.half_drifts(*days, seed=s)) for s in range(n_splits)], axis=0)


def test_corrected_energy_of_pure_noise_is_near_zero():
    days = synthetic_days(np.zeros((8, 4, 12)))
    K = mean_K(days)
    naive = np.mean([(drift.half_drifts(*days, seed=s)[0] ** 2).sum() for s in range(40)])
    assert abs(drift.corrected_energy(K)) < 0.05 * naive


def test_corrected_share_recovers_a_known_signal_subspace():
    rng = np.random.default_rng(3)
    B = np.linalg.qr(rng.standard_normal((12, 3)))[0]
    sig = rng.standard_normal((8, 4, 12))
    sig = 0.6 * drift.project(sig, B) + 0.8 * (sig - drift.project(sig, B))     # known split of the signal
    true = drift.share(sig, B)
    K = mean_K(synthetic_days(sig, n=60, noise=1.0, seed=1))
    assert abs(drift.corrected_share(K, B) - true) < 0.05
    naive = drift.share(drift.half_drifts(*synthetic_days(sig, n=60, seed=1), seed=0)[0], B)
    assert abs(naive - 3 / 12) < abs(true - 3 / 12)        # uncorrected share is pulled towards p / n by noise


def test_bootstrap_weights_and_weighted_halves():
    d = np.repeat(np.arange(8), 10)
    w = drift.bootstrap_weights(d, np.random.default_rng(0))
    assert all(w[d == k].sum() == 10 for k in range(8)) and (w == 0).any()
    days = synthetic_days(np.zeros((8, 4, 12)), n=10)
    a = drift.half_drifts(*days, seed=0)
    b = drift.half_drifts(*days, seed=0, weights=(np.ones(80), np.ones(80)))
    assert np.allclose(a[0], b[0]) and np.allclose(a[1], b[1])          # unit weights = plain means
