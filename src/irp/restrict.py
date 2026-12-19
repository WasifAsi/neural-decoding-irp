"""Selective penalty and controls for the means adapter (plan 15, RQ3).
Rule: research log 2026-12-20, "restrict.py: rule" (written before running).

    A_γ = argmin_A [ D(A) + λ0 ‖A‖_F² + γ P(A) ]          (Methodology v5, eq:fitg)

D(A) = mean over calibration direction × bin points of ‖(I + A) m̂ − m_src‖² (the means adapter's data term).
Every penalty P used here is quadratic, P(A) = aᵀ G a with a = vec(A) (column-major), so the fit has a closed form:
    (S ⊗ I + λ0 I + γ G) a = vec(C − S),   S = m̂ᵀm̂ / N,  C = m_srcᵀ m̂ / N.
With γ = 0 this is A0 = (C − S)(S + λ0 I)⁻¹ (simulate.fit_surrogate).
Penalties: R (lagged real-data R, score.harm_score_lagged); support-only ‖A H_C^½‖_F²; sensitivity-only = R with
H_C = I. Prediction change of an update on the top d PCs: Σ_l W_l A z_{t−l} (exact; tests).
"""
import numpy as np

from irp import simulate as sim


def vec(A) -> np.ndarray:
    return np.asarray(A).flatten(order="F")


def unvec(a, d) -> np.ndarray:
    return np.asarray(a).reshape((d, d), order="F")


def quad_r(Wl, U, h, Q_lag, V_S, eps_rel=sim.EPS_REL) -> np.ndarray:
    """G with aᵀ G a = R(A) = tr(M̃ Q̃ M̃ᵀ)/(V_S + ε), M̃ = [W_0 A H^½, …, W_{L−1} A H^½]  (vec(W A H^½) = (H^½ ⊗ W) a)."""
    Hh = (U * np.sqrt(h)) @ U.T
    J = np.concatenate([np.kron(Hh, w) for w in Wl])               # (L·2·d, d²): vec(M̃) = J a
    G = J.T @ np.kron(Q_lag, np.eye(Wl.shape[1])) @ J
    return (G + G.T) / 2 / (V_S * (1 + eps_rel))


def quad_support(U, h) -> np.ndarray:
    """G with aᵀ G a = ‖A H_C^½‖_F² = tr(A H_C Aᵀ)  (support-only: no W, no Q_O)."""
    H = (U * h) @ U.T
    return np.kron(H, np.eye(len(H)))


def fit_penalized(m_hat, m_src, lam0, G=None, gamma=0.0) -> np.ndarray:
    """Closed-form A minimising D(A) + λ0 ‖A‖² + γ aᵀ G a."""
    X, Y = sim.points(m_hat), sim.points(m_src)
    N, d = X.shape
    S, C = X.T @ X / N, Y.T @ X / N
    M = np.kron(S, np.eye(d)) + lam0 * np.eye(d * d)
    if G is not None and gamma:
        M = M + gamma * G
    return unvec(np.linalg.solve(M, vec(C - S)), d)


def prediction_change(A, Wl, Z_lag) -> np.ndarray:
    """(n_points, 2) prediction change Σ_l W_l A z_{t−l} for lagged points Z_lag (n_points, L·d)."""
    M = np.concatenate([w @ A for w in Wl], axis=1)                 # (2, L·d)
    return Z_lag @ M.T


def direction_rmse(V, Vhat, direction, dirs, vel_sd) -> float:
    """Mean over `dirs` (equal weight) of each direction's RMSE (all its trials and window bins) / vel_sd."""
    out = []
    for k in dirs:
        m = direction == k
        out.append(np.sqrt(((V[m] - Vhat[m]) ** 2).sum(-1).mean()) / vel_sd)
    return float(np.mean(out))


def fit_limit(m_hat, m_src, lam0, G, rtol=1e-9):
    """γ → ∞ limit of fit_penalized: minimiser of D(A) + λ0‖A‖² on the null space of G (aᵀGa = 0).

    Null space = eigenvectors of G with eigenvalue ≤ rtol × the largest. Returns (A, null dimension).
    A full-rank G gives A = 0 (no adaptation).
    """
    X, Y = sim.points(m_hat), sim.points(m_src)
    N_pts, d = X.shape
    S, C = X.T @ X / N_pts, Y.T @ X / N_pts
    w, V = np.linalg.eigh((G + G.T) / 2)
    N = V[:, w <= rtol * w.max()]
    if N.shape[1] == 0:
        return np.zeros((d, d)), 0
    M = np.kron(S, np.eye(d)) + lam0 * np.eye(d * d)
    a = N @ np.linalg.solve(N.T @ M @ N, N.T @ vec(C - S))
    return unvec(a, d), N.shape[1]
