"""Drift size vs a matched within-day noise floor, behaviour per trial, behaviour matching, and
window / alignment variants (rule: research log 2026-12-19, "Drift size ... decision rule").

Shapes (n = trials, C = channels, W = window bins):
    rates         (n, C)   mean sqrt count per trial over a window
    M             (8, C)   direction means
    measures(...)          dict: pop (a), elec (b, median over electrodes), abs_dpd, signed_dpd (c)
    noise_compare(...)     DataFrame, one row per (repeat, measure): cross, within, ratio, excess
"""
import numpy as np
import pandas as pd

from irp.data import N_DIRS
from irp.tuning import fit_cosine, pd_difference

N_REP = 1000
CALIPER = 0.5
RATIO_MEASURES = ("pop", "elec", "abs_dpd")


# ---------------------------------------------------------------- measures
def direction_means(rates, direction) -> np.ndarray:
    """(8, C) mean rate per direction."""
    return np.stack([rates[direction == d].mean(0) for d in range(N_DIRS)])


def population_drift(M1, M2) -> float:
    """(a) RMS over all 8 x C entries of M2 - M1."""
    return float(np.sqrt(np.mean((M2 - M1) ** 2)))


def electrode_drift(M1, M2) -> np.ndarray:
    """(b) per electrode: RMS over the 8 directions of the change in its direction mean, (C,)."""
    return np.sqrt(np.mean((M2 - M1) ** 2, axis=0))


def measures(r1, d1, r2, d2, elec) -> dict:
    """(a)-(c) between two trial sets (rates, directions); elec = bool mask of electrodes for ΔPD."""
    M1, M2 = direction_means(r1, d1), direction_means(r2, d2)
    out = dict(pop=population_drift(M1, M2), elec=float(np.median(electrode_drift(M1, M2))))
    if elec.any():
        dpd = pd_difference(fit_cosine(r1[:, elec], d1)["pd_deg"], fit_cosine(r2[:, elec], d2)["pd_deg"])
        out.update(abs_dpd=float(np.median(np.abs(dpd))), signed_dpd=float(np.mean(dpd)))
    else:
        out.update(abs_dpd=np.nan, signed_dpd=np.nan)
    return out


# ---------------------------------------------------------------- noise floor
def matched_k(*directions) -> int:
    """k = floor(min over directions and trial sets of count / 2)."""
    return int(min(np.bincount(d, minlength=N_DIRS).min() for d in directions) // 2)


def split_halves(direction, k, rng) -> tuple:
    """Two disjoint index arrays with k trials of every direction each (random)."""
    a, b = [], []
    for d in range(N_DIRS):
        idx = rng.permutation(np.flatnonzero(direction == d))
        if len(idx) < 2 * k:
            raise ValueError(f"direction {d}: {len(idx)} trials < 2k = {2 * k}")
        a.append(idx[:k])
        b.append(idx[k:2 * k])
    return np.concatenate(a), np.concatenate(b)


def noise_compare(r_src, d_src, r_dev, d_dev, elec, k=None, n_rep=N_REP, seed=0) -> pd.DataFrame:
    """Cross-day vs within-day at matched counts, n_rep random splits. One row per (repeat, measure)."""
    k = matched_k(d_src, d_dev) if k is None else k
    rng = np.random.default_rng(seed)
    rows = []
    for rep in range(n_rep):
        sa, sb = split_halves(d_src, k, rng)
        da, db = split_halves(d_dev, k, rng)
        cross = measures(r_src[sa], d_src[sa], r_dev[da], d_dev[da], elec)
        w_src = measures(r_src[sa], d_src[sa], r_src[sb], d_src[sb], elec)
        w_dev = measures(r_dev[da], d_dev[da], r_dev[db], d_dev[db], elec)
        for m in cross:
            within = (w_src[m] + w_dev[m]) / 2
            rows.append(dict(rep=rep, k=k, measure=m, cross=cross[m], within=within,
                             ratio=cross[m] / within if m in RATIO_MEASURES else np.nan,
                             excess=cross[m] - within))
    return pd.DataFrame(rows)


def summarize(df) -> pd.DataFrame:
    """Per measure: medians of cross / within / excess, ratio median and 2.5–97.5 % interval."""
    g = df.groupby("measure")
    return pd.DataFrame(dict(
        k=g["k"].first(), cross=g["cross"].median(), within=g["within"].median(), excess=g["excess"].median(),
        ratio=g["ratio"].median(), ratio_lo=g["ratio"].quantile(0.025), ratio_hi=g["ratio"].quantile(0.975),
    )).reset_index()


# ---------------------------------------------------------------- behaviour
def path_deviation(xy) -> float:
    """Max perpendicular distance of a path (2, T) from the chord between its end points / chord length."""
    xy = np.asarray(xy, float)
    p0, p1 = xy[:, 0], xy[:, -1]
    chord = p1 - p0
    L = np.hypot(*chord)
    if L == 0:
        return np.nan
    rel = xy - p0[:, None]
    return float(np.max(np.abs(chord[0] * rel[1] - chord[1] * rel[0])) / L / L)


def behaviour(t, pos, go, move) -> pd.DataFrame:
    """Per trial: rt_ms, duration_ms, peak_speed, path_dev. move = irp.data.find_movement output."""
    rows = []
    for i in range(len(go)):
        s, e = np.searchsorted(t, [move["onset"][i], move["end"][i]])
        rows.append(dict(rt_ms=1000 * (move["onset"][i] - go[i]), duration_ms=1000 * (move["end"][i] - move["onset"][i]),
                         peak_speed=move["peak"][i], path_dev=path_deviation(pos[:, s:e + 1])))
    return pd.DataFrame(rows)


def match_trials(f_src, d_src, f_dev, d_dev, scale, caliper=CALIPER) -> tuple:
    """Within each direction, greedy global nearest-neighbour matching without reuse.

    f_*: (n, F) features; scale: (F,) divisor (source-day SD). Pairs farther than `caliper`
    (Euclidean, scaled units) are dropped. Returns (src_idx, dev_idx), equal length, paired."""
    src_out, dev_out = [], []
    for d in range(N_DIRS):
        i_s, i_d = np.flatnonzero(d_src == d), np.flatnonzero(d_dev == d)
        if not len(i_s) or not len(i_d):
            continue
        D = np.linalg.norm((f_src[i_s, None, :] - f_dev[None, i_d, :]) / scale, axis=2)
        used_s, used_d = set(), set()
        for flat in np.argsort(D, axis=None, kind="stable"):
            a, b = np.unravel_index(flat, D.shape)
            if D[a, b] > caliper:
                break
            if a in used_s or b in used_d:
                continue
            used_s.add(a)
            used_d.add(b)
            src_out.append(i_s[a])
            dev_out.append(i_d[b])
    return np.array(src_out, int), np.array(dev_out, int)


# ---------------------------------------------------------------- windows
def window_mean(R, win_start_ms, start_ms, end_ms, bin_ms=50) -> np.ndarray:
    """(n, C) mean of R (n, W, C) over the bins fully inside [start_ms, end_ms)."""
    m = (win_start_ms >= start_ms) & (win_start_ms + bin_ms <= end_ms)
    if not m.any():
        raise ValueError(f"no bins inside [{start_ms}, {end_ms})")
    return R[:, m].mean(1)


def peak_aligned(R, win_start_ms, peak_offset_ms, half_ms=250, bin_ms=50) -> tuple:
    """Per trial, mean over [peak - half, peak + half) with the peak rounded to the nearest bin.
    Returns (rates (n, C), ok (n,)); ok = False where the window leaves the stored bins."""
    n, _, C = R.shape
    out, ok = np.full((n, C), np.nan), np.zeros(n, bool)
    lo, hi = win_start_ms.min(), win_start_ms.max() + bin_ms
    for i, off in enumerate(np.asarray(peak_offset_ms, float)):
        c = bin_ms * np.round(off / bin_ms)
        if c - half_ms < lo or c + half_ms > hi:
            continue
        out[i] = window_mean(R[i:i + 1], win_start_ms, c - half_ms, c + half_ms, bin_ms)[0]
        ok[i] = True
    return out, ok


# ---------------------------------------------------------------- verdicts
def exceeds_noise(lo_by_session, n_min=4) -> tuple:
    """Verdict 1: (pass, count) with pass = ratio lower bound > 1 in >= n_min sessions (4 of 5; final: 5/6, 8/10)."""
    n = int(np.sum(np.asarray(lo_by_session) > 1))
    return n >= n_min, n


def behaviour_explains(excess_unmatched, excess_matched, lo_matched, n_min=4) -> tuple:
    """Verdict 2: per session, matched excess <= 50 % of unmatched OR matched ratio CI includes 1."""
    eu, em, lo = map(np.asarray, (excess_unmatched, excess_matched, lo_matched))
    hit = (em <= 0.5 * eu) | (lo <= 1)
    return int(hit.sum()) >= n_min, int(hit.sum())


def timing_sensitive(main, variants, peak_ci) -> tuple:
    """Verdict 3: any variant flips sign or moves by > 50 % of main, or the peak-aligned CI includes 0."""
    flags = {name: bool(np.sign(v) != np.sign(main) or abs(v - main) > 0.5 * abs(main))
             for name, v in variants.items()}
    flags["peak_ci_includes_0"] = bool(peak_ci[0] <= 0 <= peak_ci[1])
    return any(flags.values()), flags
