"""Tests for irp.score (R, R_MA, baselines) and the `means` adapter (synthetic data, no files)."""
import numpy as np
import pytest

from irp import adapters as ad, model, score, simulate as sim
from test_adapters import H, make_day

D = sim.D_PAT


def test_r_equals_gate_a_computation_on_the_same_draws():
    """R in score.py is Gate A's R: identical values for simulated surrogate fits (A5-type systems)."""
    for i in range(5):
        rng = np.random.default_rng([5, i])
        system = sim.tuned_system(rng)
        C = sim.arrangement("adjacent2", i % 8)
        out = sim.simulate_fit(system, C, 4, 0.01, rng, with_score=True)
        U, h = score.support_weights(out["m_hat"], 4 * len(C))
        assert score.harm_score(out["A0"], system.W, U, h, out["Q_O"], out["V_S"]) == out["R"]


def test_r_worked_example():
    """maths_note §1 worked example: R = 0.082 for diag(0.1, 0.3) and 0.0016 for diag(0.3, 0)."""
    U, h = np.eye(2), np.array([1 / 11, 1 / (10 * 0.01 + 1)])
    Q = np.diag([0.2, 1.0])
    assert score.harm_score(np.diag([0.1, 0.3]), np.eye(2), U, h, Q, 1.0) == pytest.approx(0.0820, abs=5e-4)
    assert score.harm_score(np.diag([0.3, 0.0]), np.eye(2), U, h, Q, 1.0) == pytest.approx(0.0016, abs=5e-5)


def null_setup(seed=101):
    """Gate A's A1 system: patterns 12-15 absent from calibration (exact null space)."""
    rng = np.random.default_rng(seed)
    lam = rng.uniform(0.1, 1, D)
    lam[12:] = 0
    sd_cal = np.full(D, 0.3)
    sd_cal[12:] = 0
    system = sim.diagonal_system([0, 1], lam, rng.uniform(0.1, 1, D), sd_cal, np.full(D, 0.3),
                                 rng.uniform(-0.3, 0.3, D), rng.standard_normal((2, D)))
    m_hat = sim.draw_trials(system, [0, 1], 2, rng).mean(axis=1)
    m_src = sim.to_source(system.means[[0, 1]], system.A_star)
    F = sim.points(sim.to_source(sim.draw_trials(system, sim.omitted([0, 1]), 5, rng), system.A_star))
    return rng, system, m_hat, m_src, F


def ma(A, W, F, U, h, V_S=1.0):
    """R_MA of the update z -> (I + A) z, from predictions only."""
    return score.r_ma(F, F @ (W @ (np.eye(len(A)) + A)).T, F @ W.T, U, h, V_S)


def test_r_ma_depends_only_on_predictions():
    """Changes in A that leave every prediction unchanged (W B = 0) leave R_MA unchanged."""
    rng, system, m_hat, m_src, F = null_setup()
    U, h = score.support_weights(m_hat, 4)
    A = sim.fit_surrogate(m_hat, m_src, 0.01)
    W = system.W
    N_W = np.eye(D) - np.linalg.pinv(W) @ W                         # projector onto the null space of W
    for _ in range(5):
        B = N_W @ rng.standard_normal((D, D))
        assert np.allclose(W @ B, 0, atol=1e-12)
        assert ma(A + B, W, F, U, h) == pytest.approx(ma(A, W, F, U, h), rel=1e-10)


def test_prop1_null_space_change_unseen_by_calibration_but_seen_by_r_ma():
    """Prop. 1: A + B P_N has the same calibration data term as A, but changes omitted predictions by W B P_N z;
    R_MA equals the support-weighted mean of exactly that change (A = 0), and the weights are ≈ 1 on the
    null space and ≈ 0 on well-supported directions (Prop. 2 limit, tiny τ)."""
    rng, system, m_hat, m_src, F = null_setup()
    P = sim.null_projector(sim.excitation(m_hat))
    assert round(np.trace(P)) == 4
    U, h = score.support_weights(m_hat, 4, tau=1e-9)
    A = sim.fit_surrogate(m_hat, m_src, 0.01)
    W = system.W
    for _ in range(5):
        B = rng.standard_normal((D, D))
        J0, J1 = sim.data_term(A, m_hat, m_src), sim.data_term(A + B @ P, m_hat, m_src)
        assert abs(J1 - J0) / J0 < 1e-10
        w = (np.einsum("ij,jk,ik->i", F, P, F)) / (F ** 2).sum(axis=1)   # share of each example in N
        expect = (w * ((F @ (W @ B @ P).T) ** 2).sum(axis=1)).mean()
        assert ma(B @ P, W, F, U, h) == pytest.approx(expect, rel=1e-6)
        assert ma(B @ P, W, F, U, h) > 0
    e = np.eye(D)
    assert score.ma_weights(e[[13]], U, h)[0] == pytest.approx(1, abs=1e-6)
    assert score.ma_weights(e[[0]], U, h)[0] == pytest.approx(0, abs=1e-6)


def test_eps_w_is_in_pattern_units():
    """Scaling the patterns leaves the weights unchanged (ε_w scales with ‖f‖²)."""
    rng = np.random.default_rng(0)
    F, U = rng.standard_normal((50, 4)), np.linalg.qr(rng.standard_normal((4, 4)))[0]
    h = rng.uniform(0, 1, 4)
    assert np.allclose(score.ma_weights(F, U, h), score.ma_weights(1e-4 * F, U, h), rtol=1e-12)


def test_baselines():
    assert score.update_size(np.diag([3.0, 4.0])) == 5.0
    assert score.no_adaptation_error([1.0, 3.0]) == 2.0


@pytest.fixture(scope="module")
def setup():
    X, V, d = make_day()
    dec = model.Decoder("center", None, 1.0).fit(X, V, H)
    return dec, dict(X=X, direction=d, n_hist=H)


def test_means_adapter_recovers_a_known_pattern_space_shift(setup):
    """Target scores = (I + B)⁻¹ × source scores in the top 16 PCs → the means adapter returns A ≈ B and
    the adapted target predictions equal the source predictions."""
    dec, src0 = setup
    src = dict(src0, X=src0["X"] + 9.0)                     # sqrt counts >= 3, so small changes stay positive
    k = dec.components_.shape[0]
    assert k == int(dec.keep_.sum()) >= ad.D_ADAPT                       # full PCA: scores ↔ sqrt counts
    rng = np.random.default_rng(4)
    B = 0.05 * rng.standard_normal((ad.D_ADAPT, ad.D_ADAPT))
    Z = ad._scores(dec, ad._sqrt_kept(dec, src["X"]))
    Z[..., :ad.D_ADAPT] = Z[..., :ad.D_ADAPT] @ np.linalg.inv(np.eye(ad.D_ADAPT) + B).T
    S = (Z @ dec.components_) * dec.scale_ + dec.mean_
    assert S.min() > 0
    Xt = src["X"].copy()
    Xt[..., dec.keep_] = S ** 2
    m = ad.make("means", dec, ridge=1e-12).fit(Xt, src["direction"], H, src)
    assert np.allclose(m.A_, B, atol=1e-6)
    assert np.allclose(m.predict(Xt, H), dec.predict(src["X"]), atol=1e-6)
    assert m.n_ == len(Xt) and m.m_hat_.shape == (8, Xt.shape[1] - H, ad.D_ADAPT)


def test_means_adapter_uses_only_calibrated_directions(setup):
    dec, src = setup
    sel = np.isin(src["direction"], [2, 3])
    m = ad.make("means", dec).fit(src["X"][sel], src["direction"][sel], H, src)
    assert m.dirs_ == [2, 3] and m.m_src_.shape[0] == 2 and m.lambda0_ > 0
    assert np.linalg.norm(m.A_) < 0.5                                   # same day: near-identity


def test_lagged_r_equals_exact_prediction_change(setup):
    """Real-data R with H_C = I equals the mean squared change of the decoder's predictions on the omitted
    source bins for a pure linear update A on the top 16 PCs (lags included), up to the factor (1 + ε)."""
    dec, src = setup
    d = ad.D_ADAPT
    rng = np.random.default_rng(9)
    m = ad.make("means", dec).fit(src["X"], src["direction"], H, src)
    m.A_ = 0.1 * rng.standard_normal((d, d))                            # any pure linear update
    om = np.isin(src["direction"], [3, 4, 5, 6, 7])
    X = src["X"][om]
    change = ((m.predict(X, H) - dec.predict(X, H)) ** 2).sum(-1).mean()
    Z = ad._scores(dec, ad._sqrt_kept(dec, X))[..., :d]
    L = score.lag_weights(dec, d).shape[0]
    R = score.harm_score_lagged(m.A_, score.lag_weights(dec, d), np.eye(d), np.ones(d),
                                score.lagged_moment(Z, H, L), 1.0)
    assert R * (1 + score.EPS_REL) == pytest.approx(change, rel=1e-10)
    assert L == model.N_LAGS


def test_source_noise_tau_recovers_known_noise():
    rng = np.random.default_rng(1)
    direction = np.repeat(np.arange(8), 200)
    means = rng.standard_normal((8, 20, 3))
    Z = means[direction] + np.sqrt(0.3) * rng.standard_normal((len(direction), 20, 3))
    s2, tau = score.source_noise_tau(Z, direction)
    assert s2 == pytest.approx(0.3, rel=0.02) and tau == pytest.approx(s2 / 20)
