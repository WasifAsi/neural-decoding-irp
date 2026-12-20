"""Tests for irp.model on synthetic data (no files needed)."""
import copy

import numpy as np
import pandas as pd
import pytest

from irp import model, sessions

H, W = 3, 20


def synthetic(n=60, C=12, seed=0, silent=()):
    """Poisson counts and a velocity that is an exact linear map of lagged sqrt counts."""
    rng = np.random.default_rng(seed)
    X = rng.poisson(3.0, (n, H + W, C)).astype(float)
    for c in silent:
        X[..., c] = 0
    S = np.sqrt(X)
    Wmap = np.random.default_rng(99).normal(0, 1, (model.N_LAGS, C, 2))
    V = sum(S[:, H - lag:H - lag + W] @ Wmap[lag] for lag in range(model.N_LAGS)) + np.array([0.5, -1.0])
    return X, V


def test_recovers_known_linear_map():
    X, V = synthetic()
    dec = model.Decoder("center", None, 1e-8).fit(X[:40], V[:40], H)
    assert model.r2(V[40:], dec.predict(X[40:])) > 0.9999


def test_shapes_and_exposed_parameters():
    X, V = synthetic(silent=[3])
    dec = model.Decoder("zscore", 5, 1.0).fit(X, V, H, channels=[f"e{i}" for i in range(12)])
    assert dec.predict(X).shape == (60, W, 2)
    assert dec.features(X).shape == (60, W, model.N_LAGS * 5)
    assert dec.pca_basis.shape == (5, 11) and np.allclose(dec.pca_basis @ dec.pca_basis.T, np.eye(5))
    assert dec.readout.shape == (model.N_LAGS, 5, 2)
    assert "e3" not in dec.kept_channels and len(dec.kept_channels) == 11     # silent channel dropped


def test_frozen_after_fit_and_never_refitted_by_predict():
    X, V = synthetic()
    dec = model.Decoder("zscore", 5, 1.0).fit(X, V, H)
    before = copy.deepcopy(dec.__dict__)
    X2, _ = synthetic(seed=5)
    dec.predict(X2 * 3)                                           # another "session", different rates
    for key, val in before.items():
        assert np.array_equal(np.asarray(dec.__dict__[key], dtype=object), np.asarray(val, dtype=object)), key
    with pytest.raises(RuntimeError):
        dec.fit(X2, V, H)


def test_features_are_past_only():
    X, V = synthetic()
    dec = model.Decoder("center", 5, 1.0).fit(X, V, H)
    X2 = X.copy()
    X2[:, H + 10:] += 7                                           # change window bins 10..19 only
    F1, F2 = dec.features(X), dec.features(X2)
    assert np.allclose(F1[:, :10], F2[:, :10]) and not np.allclose(F1[:, 10:], F2[:, 10:])


def test_channels_matched_by_name():
    X, V = synthetic()
    names = [f"e{i}" for i in range(12)]
    dec = model.Decoder("zscore", 5, 1.0).fit(X, V, H, channels=names)

    class S:                                                        # minimal session with shuffled columns
        n_hist = H
    perm = np.random.default_rng(1).permutation(12)
    s = S()
    s.X, s.channels = X[..., perm], [names[i] for i in perm]
    assert np.allclose(dec.predict_session(s), dec.predict(X))
    assert np.allclose(dec.features_session(s, [0, 1]), dec.features(X[:2]))


def test_chrono_folds_and_selection_rule():
    folds = model.chrono_folds(23, 5)
    assert np.array_equal(np.concatenate(folds), np.arange(23)) and all(np.all(np.diff(f) == 1) for f in folds)
    summ = pd.DataFrame(dict(standardise=["zscore"] * 3, n_pca=[5, 10, 20], alpha=[1.0] * 3,
                             mean=[0.50, 0.58, 0.60], se=[0.03, 0.03, 0.03], k_used=[5, 10, 20]))
    assert model.select(summ)["n_pca"] == 10                       # 0.58 within 1 SE of 0.60; 0.50 is not


def test_metrics():
    V = np.array([[1.0, 0.0], [3.0, 2.0]])
    assert model.r2(V, V) == 1 and model.nrmse(V, V + 1, 2.0) == pytest.approx(0.5)


def test_final_session_cannot_be_loaded_before_freezing(monkeypatch):
    monkeypatch.setattr(sessions, "frozen", lambda path=None: False)
    with pytest.raises(ValueError, match="final-test"):
        model.load("Chewie_20161011_001")
    with pytest.raises(ValueError, match="final-test"):
        model.load("Mihili_20140211_001")
