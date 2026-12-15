"""Tests for irp.simulate (building blocks only; Gate A itself is scripts/run_gate_a.py)."""

import numpy as np
import pytest

from irp import simulate as sim


def small_diag(calibrated=(0, 1), seed=0, noise=0.2):
    rng = np.random.default_rng(seed)
    d = sim.D_PAT
    lam = rng.uniform(0.05, 1, d)
    p = rng.uniform(0.1, 1, d)
    b = rng.uniform(-0.3, 0.3, d)
    W = rng.standard_normal((2, d))
    sd = np.full(d, noise)
    return sim.diagonal_system(list(calibrated), lam, p, sd, sd, b, W), lam, p, b


def test_arrangement_and_omitted():
    assert sim.arrangement("opposite2", 6) == [6, 2]
    assert sim.arrangement("spread4", 1) == [1, 3, 5, 7]
    assert sim.omitted([0, 1]) == [2, 3, 4, 5, 6, 7]


def test_dct_basis_orthonormal_mean_square():
    phi = sim.dct_basis()
    G = phi.T @ phi / sim.T_BINS
    assert np.allclose(G, np.eye(sim.D_PAT), atol=1e-12)


def test_diagonal_system_excitation_is_exact():
    system, lam, p, _ = small_diag(calibrated=(2, 3, 4))
    assert np.allclose(sim.excitation(system.means[[2, 3, 4]]), np.diag(lam), atol=1e-12)
    assert np.allclose(sim.excitation(system.means[[0, 5]]), np.diag(p), atol=1e-12)


def test_fit_surrogate_is_minimiser():
    rng = np.random.default_rng(1)
    system, *_ = small_diag()
    m_hat = sim.draw_trials(system, [0, 1], 3, rng).mean(axis=1)
    m_src = sim.to_source(system.means[[0, 1]], system.A_star)
    lam0 = 0.01
    A0 = sim.fit_surrogate(m_hat, m_src, lam0)
    J = lambda A: sim.data_term(A, m_hat, m_src) + lam0 * (A**2).sum()  # noqa: E731
    for _ in range(5):
        B = 1e-3 * rng.standard_normal(A0.shape)
        assert J(A0 + B) > J(A0)


def test_noise_free_fit_matches_formula_mean():
    """Without noise the fit is deterministic: A0 = diag(b lam / (lam + lam0)) exactly."""
    system, lam, p, b = small_diag(noise=0.0)
    lam0 = 0.02
    A0 = sim.fit_surrogate(system.means[[0, 1]], sim.to_source(system.means[[0, 1]], system.A_star), lam0)
    assert np.allclose(A0, np.diag(b * lam / (lam + lam0)), atol=1e-10)
    Q = sim.omitted_moment_population(system, sim.omitted([0, 1]))
    # exact with a decoder whose W^T W is diagonal (the A4 pass/fail case)
    system.W = np.zeros_like(system.W)
    system.W[0, 0], system.W[1, 1] = 1.0, 2.0
    w = np.diag(system.W.T @ system.W)
    pred, _ = sim.predicted_harm(lam, np.zeros_like(lam), b, w, np.diag(Q), lam0, 40)
    assert np.isclose(sim.harm_sq(A0, system, Q), pred, rtol=1e-10)


def test_harm_sq_reference_points():
    system, *_ = small_diag()
    Q = sim.omitted_moment_population(system, [2, 3])
    assert sim.harm_sq(np.zeros((16, 16)), system, Q) == 0.0
    As, W = system.A_star, system.W
    assert np.isclose(sim.harm_sq(As, system, Q), -np.trace(W @ As @ Q @ As.T @ W.T))


def test_population_moment_matches_many_trials():
    rng = np.random.default_rng(2)
    system, *_ = small_diag(noise=0.3)
    Q = sim.omitted_moment_population(system, [4, 5])
    Q_emp = sim.second_moment(sim.draw_trials(system, [4, 5], 3000, rng))
    assert np.allclose(Q, Q_emp, atol=0.01)


def test_ar_noise_keeps_variance():
    rng = np.random.default_rng(3)
    system, *_ = small_diag(noise=0.5)
    system.noise_ar = 0.5
    x = sim.draw_trials(system, [0], 4000, rng) - system.means[[0]][:, None]
    assert np.isclose(x.var(), 0.25, rtol=0.03)


def test_support_weights_and_noise_estimate():
    rng = np.random.default_rng(4)
    system, *_ = small_diag(noise=0.3)
    cal = sim.draw_trials(system, [0, 1], 4, rng)
    assert sim.noise_of_means(cal[:, :1]) is None
    V = sim.noise_of_means(cal)
    assert np.isclose(np.trace(V) / 16, 0.09 / 4, rtol=0.25)
    U, h = sim.support_weights(np.zeros((2, 20, 16)), n=8)
    assert np.allclose(h, 1.0)
    U, h = sim.support_weights(cal.mean(axis=1), n=8, tau=1e-6)
    assert h.max() < 1e-3


def test_harm_score_zero_for_zero_update_and_scales():
    system, *_ = small_diag()
    U, h = np.eye(16), np.ones(16)
    Q = np.eye(16)
    assert sim.harm_score(np.zeros((16, 16)), system.W, U, h, Q, 1.0) == 0.0
    A = 0.1 * np.ones((16, 16))
    assert np.isclose(sim.harm_score(2 * A, system.W, U, h, Q, 1.0),
                      4 * sim.harm_score(A, system.W, U, h, Q, 1.0))


def test_auroc():
    assert sim.auroc([1, 2, 3, 4], [0, 0, 1, 1]) == 1.0
    assert sim.auroc([4, 3, 2, 1], [0, 0, 1, 1]) == 0.0
    assert sim.auroc([1, 1], [0, 1]) == 0.5
    assert np.isnan(sim.auroc([1, 2], [1, 1]))


def test_tuned_system_shapes():
    system = sim.tuned_system(np.random.default_rng(5))
    assert system.means.shape == (8, 20, 16)
    assert system.W.shape == (2, 16) and system.A_star.shape == (16, 16)


@pytest.mark.parametrize("kind", ["adjacent2", "opposite2", "adjacent4", "spread4"])
def test_simulate_fit_runs(kind):
    rng = np.random.default_rng(6)
    system = sim.tuned_system(rng)
    out = sim.simulate_fit(system, sim.arrangement(kind, 3), 2, 0.01, rng, with_score=True)
    assert np.isfinite(out["delta2"]) and out["R"] >= 0
