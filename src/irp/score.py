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
