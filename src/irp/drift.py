"""Drift between days and the decoder's potent / null subspaces (plan 16, incl. analysis C).
Rule: research log 2026-12-20, "drift.py: rule" (written before computing).

Channel space = sqrt counts of the frozen decoder's kept channels (53). The decoder reads
    ŷ_t = Σ_{l=0..L−1} G_l (x_{t−l} − μ) + b,   G_l = W_lᵀ C diag(1/scale)   (2 × channels),
with C the PCA components (40 × channels) and W_l the lag-l block of the ridge coefficients. A change Δ added to
the activity (any bins) changes the prediction by Σ_l G_l Δ_{t−l}. The POTENT subspace is the row space of the
stacked [G_0; …; G_{L−1}] (≤ 2L = 8 dimensions): its orthogonal complement (NULL) is invisible at every lag, so the
potent part of any change reproduces the prediction change exactly and the null part changes no prediction.
"""
import numpy as np

from irp.model import N_LAGS


def lag_readouts(dec) -> np.ndarray:
    """(L, 2, channels) read-out of each lag in channel space (sqrt counts of the kept channels)."""
    k = dec.components_.shape[0]
    L = dec.coef_.shape[0] // k
    return np.stack([dec.coef_[lag * k:(lag + 1) * k].T @ dec.components_ / dec.scale_ for lag in range(L)])


def potent_basis(dec, tol=1e-10) -> np.ndarray:
    """(channels, p) orthonormal basis of the potent subspace (row space of all lag read-outs stacked)."""
    G = lag_readouts(dec).reshape(-1, dec.components_.shape[1])
    _, s, Vt = np.linalg.svd(G, full_matrices=False)
    return Vt[s > tol * s[0]].T


def summed_basis(dec) -> np.ndarray:
    """(channels, 2) orthonormal basis of the lag-summed read-out Σ_l G_l (exact for changes constant over L bins)."""
    q, _ = np.linalg.qr(lag_readouts(dec).sum(0).T)
    return q


def project(D, B) -> np.ndarray:
    """Part of D (..., channels) in the subspace with orthonormal basis B (channels, p)."""
    return (D @ B) @ B.T


def share(D, B) -> float:
    """Fraction of the (uncentred) energy of D (..., channels) inside span(B)."""
    D = np.asarray(D, float).reshape(-1, B.shape[0])
    return float(((D @ B) ** 2).sum() / (D ** 2).sum())


def split_parts(D) -> dict:
    """Δ (directions, bins, channels) → total, shared offset (mean over directions) and direction-dependent part."""
    shared = D.mean(0, keepdims=True)
    return dict(total=D, shared=np.broadcast_to(shared, D.shape), direction=D - shared)


def random_bases(n_ch, p, n_draws, seed, cov=None) -> np.ndarray:
    """(n_draws, channels, p) random orthonormal bases. cov=None: uniform (Haar) in channel space.
    cov given: alignment-index style (Elsayed et al. 2016): columns U Λ^½ g, g ~ N(0, I), then orthonormalised,
    so random directions follow the activity covariance."""
    rng = np.random.default_rng(seed)
    if cov is not None:
        lam, U = np.linalg.eigh(cov)
        M = U * np.sqrt(np.clip(lam, 0, None))
    out = np.empty((n_draws, n_ch, p))
    for i in range(n_draws):
        g = rng.standard_normal((n_ch, p))
        out[i] = np.linalg.qr(g if cov is None else M @ g)[0]
    return out


def chance(D, bases) -> np.ndarray:
    """Share of D in each random basis."""
    return np.array([share(D, B) for B in bases])


def principal_angles_deg(A, B) -> np.ndarray:
    """Principal angles (degrees, ascending) between span(A) and span(B), columns = basis vectors."""
    from scipy.linalg import subspace_angles
    return np.sort(np.degrees(subspace_angles(A, B)))


def verdict(below, above, n_min=4) -> str:
    """Primary verdict from per-session flags (share < 2.5th / > 97.5th percentile of the primary chance)."""
    if sum(below) >= n_min:
        return "drift avoids the read-out"
    if sum(above) >= n_min:
        return "drift is concentrated in the read-out"
    return "no preference"


def reversion(change, earlier, B) -> float:
    """Reversion fraction in span(B): −⟨P change, P earlier⟩ / ‖P earlier‖² (1 = full return to the source)."""
    a, e = project(change, B), project(earlier, B)
    return float(-(a * e).sum() / (e * e).sum())


assert N_LAGS == 4


# ---------------------------------------------------------------- noise-corrected shares (independent halves)
def cross_moment(DA, DB) -> np.ndarray:
    """Symmetrised cross-moment K = (D_Aᵀ D_B + D_Bᵀ D_A) / 2 over all points (channels × channels).
    For a subspace with projector P: ⟨D_A, P D_B⟩ = tr(Bᵀ K B); noise in independent halves cancels in expectation."""
    A = np.asarray(DA, float).reshape(-1, np.shape(DA)[-1])
    B = np.asarray(DB, float).reshape(-1, np.shape(DB)[-1])
    M = A.T @ B
    return (M + M.T) / 2


def corrected_energy(K, B=None) -> float:
    """Noise-corrected energy ⟨D_A, P D_B⟩ in span(B) (all channels if B is None)."""
    return float(np.trace(K) if B is None else np.trace(B.T @ K @ B))


def corrected_share(K, B) -> float:
    """Noise-corrected share ⟨D_A, P D_B⟩ / ⟨D_A, D_B⟩."""
    return corrected_energy(K, B) / corrected_energy(K)


def bootstrap_weights(direction, rng) -> np.ndarray:
    """Per-trial bootstrap multiplicities: within each direction, n_k draws with replacement from its n_k trials."""
    direction = np.asarray(direction)
    w = np.zeros(len(direction))
    for k in np.unique(direction):
        idx = np.flatnonzero(direction == k)
        w[idx] = rng.multinomial(len(idx), np.full(len(idx), 1 / len(idx)))
    return w


def half_drifts(T_src, d_src, T_dev, d_dev, seed, weights=None) -> tuple:
    """Independent-half drift estimates (D_A, D_B), each (8, bins, channels), from per-trial movement activity
    T (n, bins, channels). Halves: random within each direction on both days (`split_half_indices`).
    weights: (w_src, w_dev) bootstrap multiplicities from `bootstrap_weights`, drawn ONCE per bootstrap repetition
    and reused for every split; each trial stays in one half, so the halves stay independent."""
    from irp.trajectories import split_half_indices

    def means(T, d, halves, w):
        out = []
        for idx in halves:
            ww = None if w is None else w[idx]
            if ww is not None and ww.sum() == 0:              # every trial of this half drawn zero times
                ww = None
            out.append(np.average(T[idx], axis=0, weights=ww))
        return np.stack(out)

    sA, sB = split_half_indices(d_src, np.arange(len(d_src)), seed)
    dA, dB = split_half_indices(d_dev, np.arange(len(d_dev)), seed)
    ws, wd = (None, None) if weights is None else weights
    return (means(T_dev, d_dev, dA, wd) - means(T_src, d_src, sA, ws),
            means(T_dev, d_dev, dB, wd) - means(T_src, d_src, sB, ws))
