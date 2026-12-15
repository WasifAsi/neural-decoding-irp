"""Trial-averaged neural trajectories per reach direction (shared helper for tuning, coverage, drift).

Shapes (n = trials, H = history bins, W = 20 window bins, C = channels, 8 directions):

    session.X                      (n, H + W, C)   spike counts per 50 ms bin
    window_rates(session)          (n, W, C)       history bins dropped, sqrt(counts)
    direction_means(...)  -> M     (8, W, C)       mean over the trials of each direction
                             counts (8,)           trials averaged per direction
    split_half_means(...) -> M1, M2 (8, W, C)      same, from two disjoint random halves

No fitted steps here (no standardising, no channel dropping): those are learned on the
source session and live in model.py.
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d

from irp.data import N_DIRS

TRANSFORMS = ("sqrt", "none")


def chronological_halves(n) -> tuple:
    """Split n kept trials (in time order) into (calib_idx, test_idx).

    Calibration pool = first floor(n/2) trials, test block = the rest (CLAUDE.md decision 7).
    Example: n = 5 -> ([0, 1], [2, 3, 4])."""
    idx = np.arange(n)
    return idx[: n // 2], idx[n // 2:]


def window_rates(session, transform="sqrt", smooth_sd_bins=None) -> np.ndarray:
    """(n, W, C) window bins only (first session.n_hist history bins dropped), sqrt of counts.

    smooth_sd_bins: if given, Gaussian smoothing along time (SD in bins; scipy gaussian_filter1d,
    mode "reflect", truncate 4 SD) over ALL H + W bins (history included), before the history bins
    are dropped. Used by the coverage analysis (Gate N rule v2), not by the decoder."""
    if transform not in TRANSFORMS:
        raise ValueError(f"transform must be one of {TRANSFORMS}, got {transform!r}")
    R = session.X.astype(np.float64)
    if transform == "sqrt":
        R = np.sqrt(R)
    if smooth_sd_bins:
        R = gaussian_filter1d(R, sigma=smooth_sd_bins, axis=1, mode="reflect", truncate=4.0)
    return R[:, session.n_hist:]


def _trials(session, trials) -> np.ndarray:
    """Trial indices to use: all trials if None, else the given index array."""
    return np.arange(len(session.direction)) if trials is None else np.asarray(trials, int)


def _check_count(d, have, need):
    if have < need:
        raise ValueError(f"direction {d} ({45 * d}°) has {have} trial(s), need {need}")


def balanced_indices(direction, trials, n_per_dir, seed=0) -> list:
    """For each direction 0..7: exactly n_per_dir trials drawn without replacement (sorted).

    direction: (n,) labels; trials: candidate indices. Raises ValueError if a direction has fewer."""
    rng = np.random.default_rng(seed)
    out = []
    for d in range(N_DIRS):
        idx = trials[direction[trials] == d]
        _check_count(d, len(idx), n_per_dir)
        out.append(np.sort(rng.choice(idx, n_per_dir, replace=False)))
    return out


def split_half_indices(direction, trials, seed=0, n_per_dir=None) -> tuple:
    """Per direction, a random split into two equal, disjoint halves (one trial dropped if odd).

    n_per_dir: if given, each half gets exactly n_per_dir trials of every direction (balanced
    counts; the rest are unused). Returns (halves1, halves2): lists of 8 sorted index arrays.
    Raises ValueError if a direction has fewer than 2 (or 2 * n_per_dir) trials."""
    rng = np.random.default_rng(seed)
    h1, h2 = [], []
    for d in range(N_DIRS):
        idx = rng.permutation(trials[direction[trials] == d])
        _check_count(d, len(idx), 2 if n_per_dir is None else 2 * n_per_dir)
        h = len(idx) // 2 if n_per_dir is None else n_per_dir
        h1.append(np.sort(idx[:h]))
        h2.append(np.sort(idx[h:2 * h]))
    return h1, h2


def _means(R, groups) -> np.ndarray:
    """(8, W, C) mean of R over each direction's index array."""
    return np.stack([R[g].mean(0) for g in groups])


def direction_means(session, trials=None, n_per_dir=None, seed=0, transform="sqrt",
                    smooth_sd_bins=None) -> tuple:
    """(M, counts): mean trajectory per direction, M (8, W, C), counts (8,).

    trials: optional index array (e.g. the calibration half from chronological_halves).
    n_per_dir: if given, exactly that many trials per direction are drawn (seeded), so every
    direction is averaged over the same number of trials; ValueError if a direction has fewer."""
    trials = _trials(session, trials)
    if n_per_dir is None:
        groups = [trials[session.direction[trials] == d] for d in range(N_DIRS)]
        for d, g in enumerate(groups):
            _check_count(d, len(g), 1)
    else:
        groups = balanced_indices(session.direction, trials, n_per_dir, seed)
    R = window_rates(session, transform, smooth_sd_bins)
    return _means(R, groups), np.array([len(g) for g in groups])


def split_half_means(session, trials=None, seed=0, transform="sqrt", n_per_dir=None,
                     smooth_sd_bins=None) -> tuple:
    """(M1, M2, counts): direction means from two disjoint random halves of each direction's trials.

    M1, M2 (8, W, C); counts (8,) = trials per half for each direction (all equal to n_per_dir if
    given). For the Gate N split-half reliability check."""
    trials = _trials(session, trials)
    h1, h2 = split_half_indices(session.direction, trials, seed, n_per_dir)
    R = window_rates(session, transform, smooth_sd_bins)
    return _means(R, h1), _means(R, h2), np.array([len(g) for g in h1])
