"""Tests for irp.restrict (closed-form selective penalty) on synthetic data."""
import numpy as np
import pytest

from irp import adapters as ad, model, restrict as rs, score, simulate as sim
from test_adapters import H, make_day

D = 16


def problem(seed=0):
    rng = np.random.default_rng(seed)
    system = sim.tuned_system(rng)
    C = sim.arrangement("adjacent2", 1)
    m_hat = sim.draw_trials(system, C, 4, rng).mean(axis=1)
    m_src = sim.to_source(system.means[C], system.A_star)
    U, h = score.support_weights(m_hat, 8, 0.004)
    Wl = rng.standard_normal((4, 2, D))
    Zs = rng.standard_normal((30, 23, D))
    Q = score.lagged_moment(Zs, 3, 4)
    return m_hat, m_src, U, h, Wl, Q


def test_quadratic_form_equals_lagged_r():
    m_hat, m_src, U, h, Wl, Q = problem()
    G = rs.quad_r(Wl, U, h, Q, 0.7)
    A = 0.1 * np.random.default_rng(1).standard_normal((D, D))
    assert rs.vec(A) @ G @ rs.vec(A) == pytest.approx(score.harm_score_lagged(A, Wl, U, h, Q, 0.7), rel=1e-10)
    Gs = rs.quad_support(U, h)
    Hh = (U * np.sqrt(h)) @ U.T
    assert rs.vec(A) @ Gs @ rs.vec(A) == pytest.approx(np.linalg.norm(A @ Hh) ** 2, rel=1e-10)


def test_gamma_zero_gives_a0_and_larger_gamma_never_increases_r():
    m_hat, m_src, U, h, Wl, Q = problem()
    lam0 = 0.01
    G = rs.quad_r(Wl, U, h, Q, 0.7)
    assert np.allclose(rs.fit_penalized(m_hat, m_src, lam0), sim.fit_surrogate(m_hat, m_src, lam0), atol=1e-12)
    assert np.allclose(rs.fit_penalized(m_hat, m_src, lam0, G, 0.0), sim.fit_surrogate(m_hat, m_src, lam0), atol=1e-12)
    Rs = [rs.vec(A) @ G @ rs.vec(A) for A in (rs.fit_penalized(m_hat, m_src, lam0, G, g)
                                              for g in [0] + list(10.0 ** np.arange(-6, 3, 0.5)))]
    assert all(b <= a * (1 + 1e-9) + 1e-15 for a, b in zip(Rs, Rs[1:]))
    assert Rs[-1] < 0.01 * Rs[0]


def test_prediction_change_matches_the_adapter():
    X, V, d = make_day()
    dec = model.Decoder("center", None, 1.0).fit(X, V, H)
    m = ad.make("means", dec).fit(X, d, H, dict(X=X, direction=d, n_hist=H))
    m.A_ = 0.1 * np.random.default_rng(2).standard_normal((D, D))
    Z = ad._scores(dec, ad._sqrt_kept(dec, X))[..., :D]
    Zl = model.lagged(Z, H, model.N_LAGS)
    change = rs.prediction_change(m.A_, score.lag_weights(dec, D), Zl.reshape(-1, Zl.shape[-1]))
    assert np.allclose(change.reshape(m.predict(X, H).shape), m.predict(X, H) - dec.predict(X, H), atol=1e-10)


def test_direction_rmse():
    V = np.zeros((4, 5, 2))
    Vh = np.ones((4, 5, 2))
    d = np.array([0, 0, 1, 1])
    assert rs.direction_rmse(V, Vh, d, [0, 1], 2.0) == pytest.approx(np.sqrt(2) / 2)


def test_limit_matches_huge_gamma_and_removes_the_prediction_change():
    m_hat, m_src, U, h, Wl, Q = problem()
    lam0 = 0.01
    for G in (rs.quad_r(Wl, U, h, Q, 0.7), rs.quad_r(Wl, np.eye(D), np.ones(D), Q, 0.7), rs.quad_support(U, h)):
        A_inf, k = rs.fit_limit(m_hat, m_src, lam0, G)
        g_max = np.linalg.eigvalsh(G)[-1]
        gaps = [np.abs(rs.fit_penalized(m_hat, m_src, lam0, G, g / g_max) - A_inf).max() for g in (1e4, 1e6, 1e8)]
        assert gaps[0] > gaps[1] > gaps[2] and gaps[2] < 1e-4
        assert np.allclose(np.concatenate([w @ A_inf for w in Wl]), 0, atol=1e-10)
    assert k == 0                                                   # support-only: full rank -> A = 0
    # R with full-rank H and Q: limit = projection of A0 onto the null space of the stacked read-out
    Wbar = np.concatenate(list(Wl))
    P = np.eye(D) - np.linalg.pinv(Wbar) @ Wbar
    A_inf, k = rs.fit_limit(m_hat, m_src, lam0, rs.quad_r(Wl, U, h, Q, 0.7))
    assert k == D * (D - np.linalg.matrix_rank(Wbar))
    assert np.allclose(A_inf, P @ sim.fit_surrogate(m_hat, m_src, lam0), atol=1e-10)
