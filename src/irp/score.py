"""Harm scores (plan 14, part 1). Rule: research log 2026-12-19, "score.py part 1: rule".

Decision (Wasif, 2026-12-19, option A):
    R     (eq:risk)  only for a mean-matching adapter (the surrogate fit; `means` on real data), where Gate A
                     validated it: R(A) = tr(W A H_C^1/2 Q_O H_C^1/2 Aᵀ Wᵀ) / (V_S + ε)
    R_MA  (eq:ma)    for any adapter (MMD, FA, ...); uses only predictions, never the method's parameters:
                     R_MA = 1/(|P_O| (V_S + ε)) Σ_x [fᵀ(x) H_C f(x) / (‖f(x)‖² + ε_w)] ‖ŷ_new(x) − ŷ_old(x)‖²

H_C is exactly Gate A's (simulate.support_weights): Û diag(τ / (n λ̂_j + τ)) Ûᵀ from the measured calibration
direction × bin means, n = total calibration trials; no κ term.
Constants (maths_note decision 6, units fixed 2026-12-19): ε = 1e-8 V_S; ε_w = 1e-8 · mean_x ‖f(x)‖².

Shapes: F (n_points, d) patterns of the omitted source examples; Y_new, Y_old (n_points, 2) predictions.
"""
import numpy as np

from irp import simulate as sim

EPS_REL = sim.EPS_REL
support_weights = sim.support_weights          # H_C (Gate A), re-exported: one definition only


def h_matrix(U, h) -> np.ndarray:
    """H_C = U diag(h) Uᵀ."""
    return (U * h) @ U.T


def harm_score(A, W, U, h, Q_O, V_S) -> float:
    """R(A), eq:risk (same code as Gate A)."""
    return float(sim.harm_score(A, W, U, h, Q_O, V_S))


def ma_weights(F, U, h, eps_rel=EPS_REL) -> np.ndarray:
    """Per-example weak-support weight fᵀ H_C f / (‖f‖² + ε_w), ε_w = eps_rel · mean ‖f‖² (pattern units)."""
    F = np.asarray(F, float)
    sq = (F ** 2).sum(axis=1)
    return np.einsum("ij,jk,ik->i", F, h_matrix(U, h), F) / (sq + eps_rel * sq.mean())


def r_ma(F, Y_new, Y_old, U, h, V_S, eps_rel=EPS_REL) -> float:
    """R_MA, eq:ma: support-weighted mean squared prediction change on omitted source examples."""
    change = ((np.asarray(Y_new, float) - np.asarray(Y_old, float)) ** 2).sum(axis=1)
    return float((ma_weights(F, U, h, eps_rel) * change).mean() / (V_S * (1 + eps_rel)))


# ---------------------------------------------------------------- baselines (listed in the rule, item d)
def update_size(A) -> float:
    """‖A‖_F."""
    return float(np.linalg.norm(A))


def no_adaptation_error(err_sq_omitted) -> float:
    """Omitted-direction mean squared error of the frozen decoder (given per-example squared errors)."""
    return float(np.mean(err_sq_omitted))


# ---------------------------------------------------------------- real data (score.py part 2)
# The decoder reads lags 0..N_LAGS−1 of the PCA scores: ŷ_t = Σ_l W_l z_{t−l} + b. An adapter z ↦ (I + A) z on the
# top d PCs (applied in every bin) changes the prediction by Σ_l W_l[:, :d] A z_{t−l, :d}. With the lagged points
# x̃_t = [z_t; z_{t−1}; ...] (d each) and W̃ = [W_0 … W_{L−1}] (2 × L·d), R(A) is eq:risk with W A → W̃ (I_L ⊗ A H^½):
#     R(A) = mean_t ‖Σ_l W_l A H_C^½ z_{t−l}‖² / (V_S + ε) = tr(M̃ Q̃ M̃ᵀ) / (V_S + ε),  M̃_l = W_l A H_C^½,
# Q̃ = second moment of the lagged omitted source points. With H_C = I it is exactly the mean squared change in
# the omitted source predictions (tests/test_score.py).
def lag_weights(dec, d) -> np.ndarray:
    """(L, 2, d) read-out blocks W_l of the first d PCs, from the decoder's lagged coefficients."""
    k = dec.components_.shape[0]
    L = dec.coef_.shape[0] // k
    return np.stack([dec.coef_[lag * k:lag * k + d].T for lag in range(L)])


def lagged_moment(Z, n_hist, n_lags) -> np.ndarray:
    """Q̃: (L·d, L·d) second moment of lagged window points from scores Z (n, H + W, d)."""
    from irp.model import lagged
    P = lagged(Z, n_hist, n_lags).reshape(-1, n_lags * Z.shape[-1])
    return P.T @ P / len(P)


def harm_score_lagged(A, Wl, U, h, Q_lag, V_S) -> float:
    """R(A) for the lagged decoder (see above)."""
    Hh = (U * np.sqrt(h)) @ U.T
    M = np.concatenate([w @ A @ Hh for w in Wl], axis=1)              # (2, L·d)
    return float(np.trace(M @ Q_lag @ M.T) / (V_S * (1 + EPS_REL)))


def source_noise_tau(Z, direction, n_dirs=8) -> tuple:
    """τ for real data from the SOURCE day only (rule 2026-12-20): σ̂² = single-trial noise variance of the
    scores Z (n, T, d) (window bins), residuals from the direction × bin means, pooled, df-corrected, averaged
    over the d patterns; τ = σ̂² / T (Gate A: τ = σ²_ref / T). Returns (σ̂², τ)."""
    Z, direction = np.asarray(Z, float), np.asarray(direction)
    res = np.concatenate([Z[direction == k] - Z[direction == k].mean(0) for k in range(n_dirs)])
    T = Z.shape[1]
    s2 = float(((res ** 2).sum((0, 1)) / (len(res) * T - n_dirs * T)).mean())
    return s2, s2 / T
