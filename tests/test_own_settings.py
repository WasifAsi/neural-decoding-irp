"""Own-settings decoder (EXPLORATORY ROBUSTNESS): same CV and rule as irp.model, plus the lags."""
from types import SimpleNamespace

import numpy as np
import pytest

from irp import adapters as ad, model, own_settings as own


@pytest.fixture(scope="module")
def ses():
    """Small synthetic session: velocity depends on lags 0 and 1 of the sqrt counts."""
    rng = np.random.default_rng(0)
    n, H, W, C = 60, 3, 8, 20
    X = rng.poisson(3.0, (n, H + W, C)).astype(float)
    B = rng.normal(size=(2, C, 2))
    S = np.sqrt(X)
    V = S[:, H:] @ B[0] + S[:, H - 1:-1] @ B[1] + rng.normal(0, 0.5, (n, W, 2))
    return SimpleNamespace(X=X, V=V, n_hist=H, channels=[f"elec{i}" for i in range(C)], direction=np.arange(n) % 8)


def test_cv_equals_model_cv_with_four_lags(ses):
    a = own.cv_grid(ses.X, ses.V, ses.n_hist, lags=(4,))
    b = model.cv_grid(ses.X, ses.V, ses.n_hist)
    m = a.merge(b, on=["standardise", "n_pca", "alpha", "fold"], suffixes=("", "_model"))
    assert len(m) == len(a) == len(b)
    assert np.abs(m.r2 - m.r2_model).max() < 1e-9 and (m.k_used == m.k_used_model).all()
    x, y = own.select(own.summarize(a)), model.select(model.summarize_cv(b))
    assert all(x[k] == pytest.approx(y[k]) if isinstance(y[k], float) else x[k] == y[k] for k in y)


@pytest.mark.parametrize("n_lags", own.LAGS)
def test_cv_score_equals_the_fitted_decoder(ses, n_lags):
    """One fold by hand: fit_decoder on the training trials gives the CV score of that setting."""
    test = model.chrono_folds(60)[1]
    tr = np.setdiff1d(np.arange(60), test)
    part = SimpleNamespace(X=ses.X[tr], V=ses.V[tr], n_hist=ses.n_hist, channels=ses.channels)
    dec = own.fit_decoder(part, "zscore", 10, 1.0, n_lags)
    cv = own.cv_grid(ses.X, ses.V, ses.n_hist, lags=(n_lags,))
    row = cv[(cv.standardise == "zscore") & (cv.n_pca == 10) & (cv.alpha == 1.0) & (cv.fold == 1)]
    assert model.r2(ses.V[test], dec.predict(ses.X[test])) == pytest.approx(row.r2.item(), abs=1e-9)


def test_unused_lags_have_no_effect(ses):
    dec = own.fit_decoder(ses, "center", 10, 1.0, n_lags=2)
    X2 = ses.X.copy()
    X2[:, 0] += 50                                     # bin 0 is only reached by lag 3
    assert np.array_equal(dec.predict(ses.X), dec.predict(X2))
    assert (dec.readout[2:] == 0).all() and (dec.readout[:2] != 0).any()


def test_four_lags_is_the_plain_decoder(ses):
    a, b = own.fit_decoder(ses, "center", 10, 1.0), model.Decoder("center", 10, 1.0).fit_session(ses)
    assert np.array_equal(a.coef_, b.coef_) and np.array_equal(a.intercept_, b.intercept_)


def test_means_adapter_with_fewer_than_16_pcs(ses):
    dec = own.fit_decoder(ses, "center", 5, 1.0, n_lags=1)
    src = dict(X=ses.X, direction=ses.direction, n_hist=ses.n_hist)
    a = ad.make("means", dec, d_adapt=own.d_adapt(dec)).fit_trials(ses.X, ses.direction, ses.n_hist, src, np.arange(8))
    assert own.d_adapt(dec) == 5 and a.A_.shape == (5, 5)
    assert own.d_adapt(own.fit_decoder(ses, "center", None, 1.0)) == 16


def test_select_prefers_small_k_then_highest_mean():
    import pandas as pd
    s = pd.DataFrame([("center", 40, 1.0, 4, 0.80, 0.02, 40), ("center", 20, 1.0, 4, 0.785, 0.02, 20),
                      ("center", 20, 1.0, 2, 0.79, 0.02, 20), ("center", 10, 1.0, 4, 0.70, 0.02, 10)],
                     columns=own.SETTING + ["mean", "se", "k_used"])
    c = own.select(s)
    assert (c["n_pca"], c["n_lags"]) == (20, 2)
    assert own.at_edge(dict(n_pca=None, alpha=0.01, n_lags=2)) == ["k", "alpha"]
    assert own.at_edge(dict(n_pca=40, alpha=100.0, n_lags=4), lags=(4,)) == []
