"""Calibration geometry: how well a set of calibrated directions pins down a drift model (angles only).

Drift models for the change of one electrode's direction mean, Δr(θ), θ = k · 45°:

    M1  Δr = b                                      x = [1]                       (shared offset)
    M2  Δr = b + u cos θ + v sin θ                  x = [1, cos θ, sin θ]         (offset + cosine)
    M3  M2 + u2 cos 2θ + v2 sin 2θ                  x = [1, cos θ, sin θ, cos 2θ, sin 2θ]

Fit by least squares on the calibrated direction means, each with variance σ²/r (independent, equal).
The variance of the predicted drift at a direction x0 is σ²/r · m, with the variance multiplier

    m = x0ᵀ (XᵀX)⁻¹ x0          X = design rows of the calibrated directions

(only defined when X has full column rank; otherwise NaN and identifiable = False).
Example: spread-4 [45, 135, 225, 315] gives XᵀX = diag(4, 2, 2), so at 0°: m = 1/4 + 1/2 = 0.75.
This is the variance of a drift estimate, NOT decoder harm.
"""
import numpy as np

from irp.data import N_DIRS

MODELS = {"M1": 1, "M2": 3, "M3": 5}          # number of parameters


def design(dirs, model="M2") -> np.ndarray:
    """(n, p) design rows for direction indices dirs (0..7, k · 45°)."""
    th = np.radians(45.0 * np.asarray(dirs, float).ravel())
    cols = [np.ones_like(th), np.cos(th), np.sin(th), np.cos(2 * th), np.sin(2 * th)]
    return np.column_stack(cols[:MODELS[model]])


def rank(dirs, model="M2") -> int:
    """Column rank of the design for the calibrated directions."""
    return int(np.linalg.matrix_rank(design(dirs, model), tol=1e-10))


def identifiable(dirs, model="M2") -> bool:
    """True if every parameter of the model is determined by these directions (full column rank)."""
    return rank(dirs, model) == MODELS[model]


def multiplier(calibrated, target, model="M2") -> float:
    """Exact closed form x0ᵀ(XᵀX)⁻¹x0; NaN if the model is not identifiable from `calibrated`."""
    if not identifiable(calibrated, model):
        return float("nan")
    X, x0 = design(calibrated, model), design([target], model)[0]
    return float(x0 @ np.linalg.solve(X.T @ X, x0))


def multiplier_lstsq(calibrated, target, model="M2") -> float:
    """Check: min-norm least-squares weights w = pinv(X)ᵀ x0 (prediction = wᵀ means), m = |w|².
    Equals `multiplier` when identifiable; defined (minimum-norm) even when it is not."""
    X, x0 = design(calibrated, model), design([target], model)[0]
    w = np.linalg.lstsq(X.T, x0, rcond=None)[0]
    return float(w @ w)


def estimable(calibrated, x0) -> bool:
    """True if the linear combination x0 (length p) is estimable: x0 lies in the row space of X.
    Example: an opposite pair estimates b ([1, 0, 0]) but not the full M2 prediction."""
    X = design(calibrated, "M2" if len(x0) == 3 else {1: "M1", 5: "M3"}[len(x0)])
    x0 = np.asarray(x0, float)
    return bool(np.allclose(X.T @ np.linalg.lstsq(X.T, x0, rcond=None)[0], x0, atol=1e-9))


def angular_distance(d, calibrated) -> float:
    """Degrees from direction d to the nearest calibrated direction (45 · steps on the circle)."""
    steps = [min((d - c) % N_DIRS, (c - d) % N_DIRS) for c in calibrated]
    return 45.0 * min(steps)


def omitted_table(calibrated) -> list:
    """One dict per omitted direction: direction, angle, distance, M1/M2/M3 multipliers, flags."""
    cal = sorted(set(int(c) for c in calibrated))
    rows = []
    for d in (k for k in range(N_DIRS) if k not in cal):
        rows.append(dict(direction=d, angle_deg=45 * d, distance_deg=angular_distance(d, cal),
                         m1=multiplier(cal, d, "M1"), m2=multiplier(cal, d, "M2"),
                         m3=multiplier(cal, d, "M3"), m2_lstsq_min_norm=multiplier_lstsq(cal, d, "M2"),
                         identifiable_m2=identifiable(cal, "M2"), identifiable_m3=identifiable(cal, "M3"),
                         rank_m2=rank(cal, "M2")))
    return rows
