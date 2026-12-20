"""Structure of day-to-day drift per electrode: models M0–M3 (leave-one-direction-out), reproducible
variance shares, and gain vs rotation (rule: research log 2026-12-19, "Drift models ... decision rule").

Drift Δr has shape (8, C): direction × electrode. Two independent halves give Δr^A and Δr^B.

    M0 = 0;  M1 = b;  M2 = b + u cos θ + v sin θ;  M3 = M2 + p cos 2θ + q sin 2θ
    (regressors from irp.geometry.design)

Noise-free quantities use cross-products of independent halves: E[a^A · a^B] = a_true² when the
noise of the two halves is independent.
"""
import numpy as np

from irp.data import N_DIRS
from irp.geometry import design
from irp.trajectories import split_half_indices

MODELS = ("M0", "M1", "M2", "M3")
THETA = np.radians(45.0 * np.arange(N_DIRS))
COMPONENTS = {"shared": [0], "h1": [1, 2], "h2": [3, 4], "rest": [5, 6, 7]}


def fourier_basis() -> np.ndarray:
    """(8, 8) orthonormal basis over 8 directions; columns: 1, cos θ, sin θ, cos 2θ, sin 2θ,
    cos 3θ, sin 3θ, cos 4θ (normalised)."""
    t = THETA
    cols = [np.ones(8), np.cos(t), np.sin(t), np.cos(2 * t), np.sin(2 * t), np.cos(3 * t), np.sin(3 * t),
            np.cos(4 * t)]
    B = np.column_stack(cols)
    return B / np.linalg.norm(B, axis=0)


def direction_means(rates, direction, idx) -> np.ndarray:
    """(8, C) mean of rates[idx] per direction."""
    d = direction[idx]
    return np.stack([rates[idx][d == k].mean(0) for k in range(N_DIRS)])


def half_drifts(r_src, d_src, r_dev, d_dev, seed) -> tuple:
    """(Δr^A, Δr^B), each (8, C), from random direction-balanced halves of both days."""
    sa, sb = split_half_indices(d_src, np.arange(len(d_src)), seed=seed)
    da, db = split_half_indices(d_dev, np.arange(len(d_dev)), seed=seed + 10_000)
    A = direction_means(r_dev, d_dev, np.concatenate(da)) - direction_means(r_src, d_src, np.concatenate(sa))
    B = direction_means(r_dev, d_dev, np.concatenate(db)) - direction_means(r_src, d_src, np.concatenate(sb))
    return A, B


# ---------------------------------------------------------------- models
def lodo_errors(dA, dB) -> dict:
    """Per model, (C,) mean squared error: fit on 7 directions of one half, predict the held-out
    direction of the other half; all 8 directions, both assignments."""
    err = {m: np.zeros(dA.shape[1]) for m in MODELS}
    for fit, test in ((dA, dB), (dB, dA)):
        for k in range(N_DIRS):
            others = [j for j in range(N_DIRS) if j != k]
            err["M0"] += test[k] ** 2
            for m in MODELS[1:]:
                coef = np.linalg.lstsq(design(others, m), fit[others], rcond=None)[0]
                err[m] += ((design([k], m) @ coef)[0] - test[k]) ** 2
    return {m: e / (2 * N_DIRS) for m, e in err.items()}


def noise_floor(dA, dB) -> np.ndarray:
    """(C,) noise variance of one half's Δr value, mean over directions: mean((Δr^A − Δr^B)² / 2)."""
    return np.mean((dA - dB) ** 2 / 2, axis=0)


# ---------------------------------------------------------------- variance shares
def component_energy(dA, dB) -> dict:
    """Noise-free energy per Fourier component, summed over electrodes: Σ proj^A · proj^B."""
    B = fourier_basis()
    PA, PB = B.T @ dA, B.T @ dB                                  # (8, C)
    return {c: float(np.sum(PA[idx] * PB[idx])) for c, idx in COMPONENTS.items()}


def shares(energy) -> dict:
    """Energy shares (sum of the four components = 1)."""
    tot = sum(energy.values())
    return {c: e / tot for c, e in energy.items()}


# ---------------------------------------------------------------- gain vs rotation
def harmonic1(d) -> tuple:
    """(u, v), each (C,): first-harmonic coefficients of Δr over the 8 directions."""
    return (2 / N_DIRS) * (np.cos(THETA) @ d), (2 / N_DIRS) * (np.sin(THETA) @ d)


def inphase_quadrature(d, pd_deg) -> tuple:
    """(g, q): first-harmonic drift along the source PD (gain) and perpendicular to it (rotation, + = CCW)."""
    u, v = harmonic1(d)
    phi = np.radians(pd_deg)
    return u * np.cos(phi) + v * np.sin(phi), -u * np.sin(phi) + v * np.cos(phi)


def gain_rotation_energy(dA, dB, pd_deg) -> tuple:
    """(E_g, E_q): noise-free in-phase and quadrature energy, summed over electrodes."""
    gA, qA = inphase_quadrature(dA, pd_deg)
    gB, qB = inphase_quadrature(dB, pd_deg)
    return float(np.sum(gA * gB)), float(np.sum(qA * qB))


def gain_xy(d, pd_deg, b0, depth) -> tuple:
    """(x, y) per electrode: relative depth change g/d and relative baseline change b/b0."""
    g, _ = inphase_quadrature(d, pd_deg)
    return g / depth, d.mean(0) / b0


def iv_slope(xA, xB, yA, yB) -> float:
    """Noise-free slope of y on x through the origin from independent halves."""
    return float(np.sum(yA * xB + yB * xA) / np.sum(2 * xA * xB))


def iv_slope_ci(xA, xB, yA, yB, n_boot=10_000, seed=0, level=0.95) -> tuple:
    """(slope, lo, hi), percentile bootstrap over electrodes."""
    xA, xB, yA, yB = map(np.asarray, (xA, xB, yA, yB))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(xA), (n_boot, len(xA)))
    boots = (yA[idx] * xB[idx] + yB[idx] * xA[idx]).sum(1) / (2 * xA[idx] * xB[idx]).sum(1)
    q = 100 * (1 - level) / 2
    return iv_slope(xA, xB, yA, yB), float(np.percentile(boots, q)), float(np.percentile(boots, 100 - q))


# ---------------------------------------------------------------- verdicts
def gain_or_rotation(E_g, E_q, n_min=4) -> str:
    """'mostly rotation' / 'mostly gain' / 'mixed' from per-session energies (n_min of n rule; 4 of 5)."""
    E_g, E_q = np.asarray(E_g), np.asarray(E_q)
    if np.sum(E_q > E_g) >= n_min:
        return "mostly rotation"
    if np.sum(E_g > E_q) >= n_min:
        return "mostly gain"
    return "mixed"
