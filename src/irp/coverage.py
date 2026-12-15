"""Population coverage of an omitted direction by a calibration set (analysis A).

Input: direction means M (8, W, C) from irp.trajectories (W = 20 time bins, C = channels).

    calibration set S (e.g. 4 directions), omitted direction d (not in S)
    mu      = mean over S of M[s]                      (W, C)   subtracted from every trajectory
    X       = stack of (M[s] - mu) for s in S          (|S|·W, C) -> PCA, top k axes V (k, C)
    y       = M[d] - mu                                (W, C)
    coverage = ‖y − y Vᵀ V‖² / ‖y‖²                  0 = fully inside the calibration subspace, 1 = outside

Matched design (matched_sets): for omitted d, A = d+45°…d+180° and B = d+180°…d+315°; both sets
have the same angular distances to d (45, 90, 135, 180°) and share the opposite direction.
D(d) = coverage(A) − coverage(B). Inspired by Elsayed et al. (2016).
"""
import warnings

import numpy as np
from scipy.stats import spearmanr

from irp.data import N_DIRS

REL_EPS = 1e-6      # omitted trajectory smaller than this × the mean calibration size -> flagged (NaN)

# Gate N rule v1 (research log 2026-12-15, approved and committed c1803f1 before any reliability): FAIL 3/5
GATE_N = dict(k=6, n_splits=100, rho_min=0.5, sign_min=0.75, sessions_min=4)
# Gate N rule v2 (research log "Gate N rule v2"): v1 + Gaussian smoothing of sqrt counts, SD 100 ms = 2 bins
GATE_N_V2 = dict(GATE_N, smooth_sd_bins=2)
GATE_N_RULES = {"v1": GATE_N, "v2": GATE_N_V2}
K_SENSITIVITY = (2, 4, 8)          # reported only; cannot turn a FAIL into a PASS


def matched_sets(omitted) -> tuple:
    """(A, B) direction indices for omitted direction d (0..7, 45° steps, wraps around).
    Example: d = 6 (270°) -> A = [7, 0, 1, 2], B = [2, 3, 4, 5]."""
    d = int(omitted) % N_DIRS
    return [(d + j) % N_DIRS for j in (1, 2, 3, 4)], [(d + j) % N_DIRS for j in (4, 5, 6, 7)]


def calib_subspace(M, calib_dirs, k) -> tuple:
    """(mu (W, C), V (k, C), var_ratio (k,)) of the centred calibration trajectories.

    var_ratio = share of the centred calibration variance captured by each of the k axes.
    Raises ValueError if k exceeds the rank of the centred calibration data."""
    calib = list(calib_dirs)
    mu = M[calib].mean(0)
    X = (M[calib] - mu).reshape(-1, M.shape[-1])
    _, S, Vt = np.linalg.svd(X, full_matrices=False)
    rank = int((S > S[0] * 1e-10).sum()) if S.size and S[0] > 0 else 0
    if k > rank:
        raise ValueError(f"k = {k} exceeds the rank ({rank}) of the centred calibration trajectories")
    return mu, Vt[:k], S[:k] ** 2 / (S ** 2).sum()


def coverage(M, calib_dirs, omitted, k) -> float:
    """Share of the omitted direction's centred trajectory outside the k-D calibration subspace.

    Returns NaN (with a RuntimeWarning) if the centred omitted trajectory is near zero, i.e. smaller
    than REL_EPS × the mean squared size of a centred calibration trajectory."""
    calib = list(calib_dirs)
    if omitted in calib:
        raise ValueError(f"omitted direction {omitted} is in the calibration set {calib}")
    mu, V, _ = calib_subspace(M, calib, k)
    y = M[omitted] - mu
    total = float((y ** 2).sum())
    scale = float(((M[calib] - mu) ** 2).sum()) / len(calib)
    if total <= REL_EPS * scale:
        warnings.warn(f"omitted direction {omitted}: centred trajectory ~0 (‖y‖² = {total:.3g}); "
                      "coverage undefined", RuntimeWarning, stacklevel=2)
        return np.nan
    resid = y - (y @ V.T) @ V
    return float((resid ** 2).sum()) / total


def coverage_difference(M, k) -> np.ndarray:
    """(8,) D(d) = coverage(A) − coverage(B) for every omitted direction d (matched_sets).
    D < 0: set A covers d better; D > 0: set B covers d better."""
    out = np.empty(N_DIRS)
    for d in range(N_DIRS):
        A, B = matched_sets(d)
        out[d] = coverage(M, A, d, k) - coverage(M, B, d, k)
    return out


def split_half_reliability(D1, D2) -> tuple:
    """(rho, agree, n_used) for one split: Spearman correlation of D over directions, share of
    directions where sign(D1) == sign(D2) (D == 0 counts as disagreement). Directions with a NaN
    in either half are dropped; rho is NaN if fewer than 3 remain or a half is constant."""
    D1, D2 = np.asarray(D1, float), np.asarray(D2, float)
    ok = np.isfinite(D1) & np.isfinite(D2)
    a, b = D1[ok], D2[ok]
    if ok.sum() == 0:
        return np.nan, np.nan, 0
    agree = float(np.mean((np.sign(a) == np.sign(b)) & (a != 0) & (b != 0)))
    if ok.sum() < 3 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return np.nan, agree, int(ok.sum())
    return float(spearmanr(a, b)[0]), agree, int(ok.sum())


def gate_n_session_passes(rhos, agrees, rule=GATE_N) -> bool:
    """Session passes if median rho >= rho_min AND median sign agreement >= sign_min (over splits)."""
    return bool(np.nanmedian(rhos) >= rule["rho_min"] and np.nanmedian(agrees) >= rule["sign_min"])
