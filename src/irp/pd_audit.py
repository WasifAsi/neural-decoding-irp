"""Audit of a shared preferred-direction (PD) rotation: bootstrap CIs, within-day split controls,
reach-angle rotation, and the pre-written decision rule (research log, 2026-12-19).

Angles are in degrees; a signed change is wrapped to [-180, 180), positive = counter-clockwise.

    circ_mean_deg(a)                       circular mean of angles
    bootstrap_mean_ci(x, w)                (mean, lo, hi), resampling items (electrodes)
    hierarchical_mean_ci(groups, weights)  (mean of group means, lo, hi), resampling groups
                                           (sessions), then items within each drawn group
    split_dpd(rates, direction, h1, h2)    signed PD change between two trial halves, per electrode
    reach_angles(disp, A)                  reach angle (deg) after mapping into the target frame
    direction_circ_means(ang, direction)   (8,) circular mean reach angle per direction
    similar(x, ref)                        same sign as ref and |x| >= 50 % of |ref|
    verdict(...)                           apply the rule -> (label, criteria dict)
"""
import numpy as np

from irp.data import N_DIRS
from irp.tuning import fit_cosine, pd_difference

N_BOOT = 10_000
SIMILAR_FRAC = 0.5


def wrap180(deg) -> np.ndarray:
    """Angles wrapped to [-180, 180)."""
    return pd_difference(0.0, deg)


def circ_mean_deg(a, w=None) -> float:
    """Circular mean of angles a (deg), optional weights; result in [-180, 180)."""
    r = np.radians(np.asarray(a, float))
    w = np.ones_like(r) if w is None else np.asarray(w, float)
    return float(wrap180(np.degrees(np.arctan2((w * np.sin(r)).sum(), (w * np.cos(r)).sum()))))


def _wmean(x, w):
    return float(np.sum(w * x) / np.sum(w))


def bootstrap_mean_ci(x, w=None, n_boot=N_BOOT, seed=0, level=0.95) -> tuple:
    """(mean, lo, hi): (weighted) mean of x and its percentile bootstrap CI (resample items)."""
    x = np.asarray(x, float)
    w = np.ones_like(x) if w is None else np.asarray(w, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), (n_boot, len(x)))
    boots = (w[idx] * x[idx]).sum(1) / w[idx].sum(1)
    q = 100 * (1 - level) / 2
    return _wmean(x, w), float(np.percentile(boots, q)), float(np.percentile(boots, 100 - q))


def hierarchical_mean_ci(groups, weights=None, n_boot=N_BOOT, seed=0, level=0.95) -> tuple:
    """(mean of group means, lo, hi). Two-stage bootstrap: draw groups with replacement, then
    items with replacement inside each drawn group; statistic = mean of the group (weighted) means."""
    groups = [np.asarray(g, float) for g in groups]
    weights = [np.ones_like(g) for g in groups] if weights is None else [np.asarray(w, float) for w in weights]
    est = float(np.mean([_wmean(g, w) for g, w in zip(groups, weights)]))
    rng = np.random.default_rng(seed)
    G = len(groups)
    boots = np.empty(n_boot)
    for b in range(n_boot):
        means = []
        for k in rng.integers(0, G, G):
            i = rng.integers(0, len(groups[k]), len(groups[k]))
            means.append(_wmean(groups[k][i], weights[k][i]))
        boots[b] = np.mean(means)
    q = 100 * (1 - level) / 2
    return est, float(np.percentile(boots, q)), float(np.percentile(boots, 100 - q))


def split_dpd(rates, direction, h1, h2, r2_min=0.10) -> np.ndarray:
    """Signed PD change (half 2 − half 1) for electrodes with R² >= r2_min in both halves.

    rates (n, C), direction (n,), h1 / h2: trial index arrays. Returns a 1-D array (kept electrodes)."""
    direction = np.asarray(direction)
    f1 = fit_cosine(rates[h1], direction[h1])
    f2 = fit_cosine(rates[h2], direction[h2])
    with np.errstate(invalid="ignore"):
        ok = (f1["r2"] >= r2_min) & (f2["r2"] >= r2_min)
    return pd_difference(f1["pd_deg"], f2["pd_deg"])[ok]


def reach_angles(disp, A) -> np.ndarray:
    """(n,) angle (deg, [-180, 180)) of each displacement (n, 2) after mapping it into the target
    frame with a fixed 2x2 frame map A (disp ≈ A @ unit_target), e.g. the source day's map."""
    mapped = np.asarray(disp, float) @ np.linalg.inv(A).T
    return wrap180(np.degrees(np.arctan2(mapped[:, 1], mapped[:, 0])))


def direction_circ_means(ang, direction) -> np.ndarray:
    """(8,) circular mean angle (deg) per direction index 0..7 (NaN if a direction has no trials)."""
    direction = np.asarray(direction)
    return np.array([circ_mean_deg(ang[direction == d]) if np.any(direction == d) else np.nan
                     for d in range(N_DIRS)])


def similar(x, ref, frac=SIMILAR_FRAC) -> bool:
    """True if x has the same sign as ref and |x| >= frac * |ref| (rule: "a similar amount")."""
    return bool(np.sign(x) == np.sign(ref) and ref != 0 and abs(x) >= frac * abs(ref))


def verdict(pooled, session_means, within, reach, n_min=4) -> tuple:
    """Apply the decision rule of 2026-12-19.

    pooled: (mean, lo, hi) of the pooled signed ΔPD; session_means: per-session means;
    within: dict split_type -> (mean, lo, hi) pooled within-day ΔPD; reach: pooled reach rotation.
    n_min: sessions with the pooled sign needed for S2 (4 of 5; final 5 of 6, 8 of 10).
    Returns (label, criteria) with label in {"Behavioural", "Not different from noise",
    "Shared rotation (real)", "Inconclusive"}."""
    m, lo, hi = pooled
    ci_excl = not (lo <= 0 <= hi)
    n_same = int(np.sum(np.sign(session_means) == np.sign(m)))
    within_incl = all(w_lo <= 0 <= w_hi for _, w_lo, w_hi in within.values())
    within_sim = any(similar(w_m, m) for w_m, _, _ in within.values())
    reach_sim = similar(reach, m)
    c = dict(S1_pooled_ci_excludes_0=ci_excl, S2_same_sign_sessions=n_same,
             S2_pass=n_same >= n_min, S3_within_cis_include_0=within_incl,
             within_similar_shift=within_sim, S4_reach_not_similar=not reach_sim)
    if reach_sim:
        label = "Behavioural"
    elif not ci_excl or within_sim:
        label = "Not different from noise"
    elif ci_excl and n_same >= n_min and within_incl and not reach_sim:
        label = "Shared rotation (real)"
    else:
        label = "Inconclusive"
    return label, c
