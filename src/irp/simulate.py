"""Synthetic pattern-space data with controlled excitation and known drift (step B4, Gate A).

Works directly in the d-dimensional pattern space z (no spikes, no PCA): the propositions in
docs/maths_note.md assume a fixed pattern map f and decoder W, so every quantity in the harm
formula can be set exactly here.

Shapes used throughout:
    means      (8, T, d)   noise-free TARGET direction means, direction k, bin t, pattern j
    noise_sd   (8, d)      trial-noise SD per direction and pattern
    A_star     (d, d)      true drift: source = (I + A_star) @ target
    W          (2, d)      fixed decoder, velocity = W @ z_source
    calibration trials  (|C|, r, T, d);  calibration means  (|C|, T, d)
"""

from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata

N_DIR = 8
T_BINS = 20
D_PAT = 16
EPS_REL = 1e-8          # epsilon = EPS_REL * V_S (decided 2026-12-15)
SIGMA_REF2 = 0.08       # reference noise variance for the fixed tau (maths_note §3)
TAU_REF = SIGMA_REF2 / T_BINS
N_SOURCE_PER_DIR = 30   # simulated source trials per direction (for Q_O and V_S)

ARRANGEMENTS = {        # offsets from a rotation start (decision 7 arrangements)
    "adjacent2": (0, 1),
    "opposite2": (0, 4),
    "adjacent4": (0, 1, 2, 3),
    "spread4": (0, 2, 4, 6),
    "all8": tuple(range(8)),
}


@dataclass
class System:
    """A simulated target session plus its drift and the source decoder."""

    means: np.ndarray
    noise_sd: np.ndarray
    A_star: np.ndarray
    W: np.ndarray
    noise_ar: float = 0.0   # AR(1) coefficient of trial noise across bins (0 = independent)

    @property
    def d(self):
        return self.means.shape[2]


def arrangement(kind, rotation=0):
    """Calibrated direction indices for one arrangement, rotated by `rotation` steps."""
    return [(rotation + o) % N_DIR for o in ARRANGEMENTS[kind]]


def omitted(calibrated):
    """Directions not in the calibrated set."""
    return [k for k in range(N_DIR) if k not in set(calibrated)]


def dct_basis(T=T_BINS, d=D_PAT):
    """(T, d) orthogonal cosine time courses, each with mean square 1."""
    t = np.arange(T)
    phi = np.stack([np.cos(np.pi * (t + 0.5) * j / T) for j in range(d)], axis=1)
    return phi / np.sqrt((phi**2).mean(axis=0))


def diagonal_system(calibrated, lam, p, sd_cal, sd_omit, b, W, noise_ar=0.0):
    """System whose excitation, omitted use, noise and drift are diagonal in the pattern basis.

    Pattern j has time course phi_j (orthogonal DCT), power `lam[j]` in calibrated directions and
    `p[j]` in omitted ones; noise SD `sd_cal[j]` / `sd_omit[j]`; drift A_star = diag(b).
    So S_bar_C = diag(lam) exactly, for any calibrated set.
    """
    phi = dct_basis(T_BINS, len(lam))
    cal = np.isin(np.arange(N_DIR), calibrated)[:, None]
    amp = np.where(cal, np.sqrt(lam)[None, :], np.sqrt(p)[None, :])        # (8, d)
    means = amp[:, None, :] * phi[None, :, :]
    noise_sd = np.where(cal, np.asarray(sd_cal)[None, :], np.asarray(sd_omit)[None, :])
    return System(means, noise_sd.astype(float), np.diag(b).astype(float), np.asarray(W, float),
                  noise_ar)


def tuned_system(rng, d=D_PAT):
    """Realistic random system (A5): direction-tuned patterns, random full drift and decoder."""
    theta = 2 * np.pi * np.arange(N_DIR) / N_DIR
    t = np.arange(T_BINS)
    amp = 0.8 ** np.arange(d)
    means = np.zeros((N_DIR, T_BINS, d))
    for j in range(d):
        centre, width = rng.uniform(4, 16), rng.uniform(2, 5)
        course = np.exp(-0.5 * ((t - centre) / width) ** 2) * rng.choice([-1, 1])
        course /= np.sqrt((course**2).mean())
        if j == 0:
            profile = np.ones(N_DIR)                       # condition-independent pattern
        else:
            h, ph = rng.integers(1, 4), rng.uniform(0, 2 * np.pi)
            profile = np.sqrt(2) * np.cos(h * theta - ph)
        means[:, :, j] = amp[j] * profile[:, None] * course[None, :]
    sd = np.sqrt(rng.uniform(0.02, 0.15, size=d))
    A_star = rng.uniform(0.05, 0.5) * rng.standard_normal((d, d)) / np.sqrt(d)
    W = rng.standard_normal((2, d)) * amp[None, :]
    return System(means, np.tile(sd, (N_DIR, 1)), A_star, W)


def draw_trials(system, directions, n_per_dir, rng):
    """Target trials (len(directions), n_per_dir, T, d): means + (optionally AR(1)) noise."""
    m = system.means[directions][:, None]                      # (K, 1, T, d)
    sd = system.noise_sd[directions][:, None, None, :]         # (K, 1, 1, d)
    xi = rng.standard_normal((len(directions), n_per_dir, T_BINS, system.d))
    a = system.noise_ar
    if a:
        for t in range(1, T_BINS):
            xi[:, :, t] = a * xi[:, :, t - 1] + np.sqrt(1 - a**2) * xi[:, :, t]
    return m + sd * xi


def to_source(z, A_star):
    """Map target patterns to source patterns: z_source = (I + A_star) z."""
    return z @ (np.eye(len(A_star)) + A_star).T


def points(x):
    """Flatten (..., d) to (N, d) points."""
    return x.reshape(-1, x.shape[-1])


def fit_surrogate(m_hat, m_src, lam0):
    """Closed-form trajectory-means surrogate fit A0 = (C_hat - S_hat)(S_hat + lam0 I)^-1 (§5.1)."""
    X, Y = points(m_hat), points(m_src)
    N, d = X.shape
    S = X.T @ X / N
    C = Y.T @ X / N
    return np.linalg.solve((S + lam0 * np.eye(d)).T, (C - S).T).T


def data_term(A, m_hat, m_src):
    """Data term of the surrogate: mean over points of ||(I + A) m_hat - m_src||^2."""
    X, Y = points(m_hat), points(m_src)
    R = X @ (np.eye(len(A)) + A).T - Y
    return (R**2).sum(axis=1).mean()


def excitation(m_hat):
    """Measured excitation matrix S_bar_C from calibration direction means (eq:sbar)."""
    X = points(m_hat)
    return X.T @ X / len(X)


def null_projector(S, tol=1e-12):
    """Projector onto the null space of a symmetric PSD matrix S."""
    lam, U = np.linalg.eigh(S)
    U0 = U[:, lam < tol * max(lam.max(), 1e-300)]
    return U0 @ U0.T


def noise_of_means(cal_trials):
    """Estimated noise covariance of one calibration mean: pooled within-direction cov / r.

    Returns None when r = 1 (no within-direction spread to estimate from).
    """
    K, r, T, d = cal_trials.shape
    if r < 2:
        return None
    resid = cal_trials - cal_trials.mean(axis=1, keepdims=True)
    V = points(resid).T @ points(resid) / (K * T * (r - 1))
    return V / r


def support_weights(m_hat, n, tau=TAU_REF, noise_cov=None):
    """Weak-support weights from MEASURED calibration means: (U_hat, h) with h_j = tau/(n lam_j + tau).

    With `noise_cov` (noise of the means), uses the noise-corrected max(lam_hat - s_hat, 0).
    """
    lam, U = np.linalg.eigh(excitation(m_hat))
    lam = np.clip(lam, 0, None)
    if noise_cov is not None:
        s_hat = np.einsum("ij,ik,kj->j", U, noise_cov, U)
        lam = np.clip(lam - s_hat, 0, None)
    return U, tau / (n * lam + tau)


def second_moment(z):
    """Uncentred second moment over all points of z (..., d)."""
    X = points(z)
    return X.T @ X / len(X)


def omitted_moment_population(system, omitted_dirs):
    """Q_O^tgt: population second moment of omitted TARGET data (means + trial noise)."""
    Q = np.zeros((system.d, system.d))
    for k in omitted_dirs:
        M = system.means[k]
        Q += M.T @ M / len(M) + np.diag(system.noise_sd[k] ** 2)
    return Q / len(omitted_dirs)


def harm_sq(A, system, Q_tgt):
    """Delta^(2)_O: change in mean squared omitted velocity error vs no adaptation (A = 0)."""
    E, As, W = A - system.A_star, system.A_star, system.W
    return np.trace(W @ E @ Q_tgt @ E.T @ W.T) - np.trace(W @ As @ Q_tgt @ As.T @ W.T)


def source_stats(system, omitted_dirs, rng, n_per_dir=N_SOURCE_PER_DIR):
    """Q_O (source, omitted directions) and V_S from simulated source trials."""
    src = to_source(draw_trials(system, list(range(N_DIR)), n_per_dir, rng), system.A_star)
    Q_O = second_moment(src[omitted_dirs])
    V_S = (points(src @ system.W.T) ** 2).sum(axis=1).mean()
    return Q_O, V_S


def harm_score(A, W, U, h, Q_O, V_S):
    """R(A) = tr(W A H^1/2 Q_O H^1/2 A^T W^T) / (V_S + eps), H = U diag(h) U^T (eq:risk)."""
    Hh = (U * np.sqrt(h)) @ U.T
    M = W @ A @ Hh
    return np.trace(M @ Q_O @ M.T) / (V_S * (1 + EPS_REL))


def simulate_fit(system, calibrated, r, lam0, rng, with_score=False, tau=TAU_REF):
    """One calibration draw and fit. Returns a dict with A0, Delta^(2)_O and (optionally) scores."""
    omit = omitted(calibrated)
    cal = draw_trials(system, calibrated, r, rng)
    m_hat = cal.mean(axis=1)
    m_src = to_source(system.means[calibrated], system.A_star)    # exact source means
    A0 = fit_surrogate(m_hat, m_src, lam0)
    out = {"A0": A0, "delta2": harm_sq(A0, system, omitted_moment_population(system, omit))}
    if with_score:
        n = r * len(calibrated)
        Q_O, V_S = source_stats(system, omit, rng)
        U, h = support_weights(m_hat, n, tau)
        out.update(R=harm_score(A0, system.W, U, h, Q_O, V_S), V_S=V_S, Q_O=Q_O, m_hat=m_hat,
                   cal=cal)
    return out


def predicted_harm(lam, s, b, w, q, lam0, N):
    """Fixed formula (maths_note §5.4) for E Delta^(2)_O, diagonal case.

    lam, s, b, w, q: per-pattern (d,) arrays (excitation, noise of a mean, drift, decoder use,
    omitted use). Returns (total, per-pattern contributions).
    """
    lam, s, b, w, q = (np.asarray(x, float) for x in (lam, s, b, w, q))
    D = lam + s + lam0
    mu = (b * lam - s) / D
    # V[i, j] = Var of A0[i, j]
    V = ((b - mu)[:, None] ** 2 * s[None, :] * lam[:, None]
         + (1 + mu)[:, None] ** 2 * s[:, None] * lam[None, :]
         + (1 + mu)[:, None] ** 2 * s[:, None] * s[None, :]) / (N * D[None, :] ** 2)
    V[np.diag_indices_from(V)] = ((b - 1 - 2 * mu) ** 2 * s * lam + 2 * (1 + mu) ** 2 * s**2) / (N * D**2)
    mean_part = w * q * ((mu - b) ** 2 - b**2)
    noise_part = q * (w @ V)
    per = mean_part + noise_part
    return per.sum(), per


def auroc(scores, labels):
    """Area under the ROC curve (rank formula; ties get half credit)."""
    scores, labels = np.asarray(scores, float), np.asarray(labels, bool)
    n1, n0 = labels.sum(), (~labels).sum()
    if n1 == 0 or n0 == 0:
        return np.nan
    ranks = rankdata(scores)
    return (ranks[labels].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
