"""EXPLORATORY within-day control (rule: research log 2026-12-24, 5d684ec): is the layout effect
D = H_spread4 − H_adjacent4 already there when the decoder is trained and calibrated on the same day?

Per direction, day t's trials in time order (n of them):

    TRAIN = first ⌊n/2⌋ | CALIBRATE = next ⌊n/4⌋ | TEST = the rest

    WITHIN    decoder trained on day t's TRAIN
    ACROSS    decoder trained on the source day's first trials, the same number per direction
    SHUFFLED  day t's trials assigned to the three parts at random, same counts (descriptive)

WITHIN and ACROSS use the same CALIBRATE and TEST trials of day t; only the day of the training data differs.
"""
import zlib

import numpy as np
import pandas as pd

from irp import adapters as ad, calib, layout_test as lt, sessions
from irp.data import N_DIRS
from irp.model import Decoder

BUDGETS = (1, 2, 4)
LAYOUTS = ("adjacent4", "spread4")
ADAPTERS = ("means", "offset")
MIN_CAL = max(BUDGETS)
N_SHUFFLE = 5
HALF = 0.5                   # share line of the labels
MOSTLY_CHANGE, MOSTLY_SAME_DAY, MIXED, NOT_INTERPRETABLE = (
    "MOSTLY DAY-TO-DAY CHANGE", "MOSTLY PRESENT ON THE SAME DAY", "MIXED", "NOT INTERPRETABLE")


# ---------------------------------------------------------------- trials
def three_way(direction, rng=None) -> tuple:
    """(train, cal, test): sorted trial positions; per direction in time order (or shuffled if rng is given)."""
    parts = ([], [], [])
    for k in range(N_DIRS):
        idx = np.flatnonzero(np.asarray(direction) == k)
        if rng is not None:
            idx = rng.permutation(idx)
        a, b = len(idx) // 2, len(idx) // 2 + len(idx) // 4
        for p, q in zip(parts, (idx[:a], idx[a:b], idx[b:])):
            p.append(q)
    return tuple(np.sort(np.concatenate(p)) for p in parts)


def counts(direction, pos) -> np.ndarray:
    return np.bincount(np.asarray(direction)[pos], minlength=N_DIRS)


def enough(direction) -> bool:
    """At least MIN_CAL calibration trials in every direction."""
    return bool((np.bincount(direction, minlength=N_DIRS) // 4).min() >= MIN_CAL)


def first_trials(direction, n_per_dir) -> np.ndarray:
    """The first n_per_dir[k] trials of every direction k (time order), as sorted positions."""
    out = []
    for k, n in enumerate(n_per_dir):
        idx = np.flatnonzero(np.asarray(direction) == k)
        if len(idx) < n:
            raise ValueError(f"direction {k}: {len(idx)} trials, need {n}")
        out.append(idx[:n])
    return np.sort(np.concatenate(out))


def draws(name, direction, cal) -> list:
    """Calibration draws (dicts: arrangement, rotation, r, seed, calibrated, pos). As in irp.calib: one shuffle per
    (session, seed, direction), first r trials taken, shared by all layouts."""
    out = []
    for seed in calib.SEEDS:
        rng = np.random.default_rng(np.random.SeedSequence([zlib.crc32(name.encode()), seed, 1]))
        order = {k: rng.permutation(cal[direction[cal] == k]) for k in range(N_DIRS)}
        for kind in LAYOUTS:
            for rot in calib.distinct_rotations(kind):
                dirs = sorted(calib.arrangement(kind, rot))
                for r in BUDGETS:
                    out.append(dict(arrangement=kind, rotation=rot, r=r, seed=seed, calibrated=dirs,
                                    pos=np.sort(np.concatenate([order[k][:r] for k in dirs]))))
    return out


# ---------------------------------------------------------------- fits
def fit_rows(key, X_tr, V_tr, d_tr, X, V, d, test, cal_draws, n_hist, settings, V_S) -> tuple:
    """Train the decoder on (X_tr, V_tr), fit every adapter on every draw, test on day t's TEST trials.
    X, X_tr: counts of the monkey's frozen channels only. Returns (per-direction MSE / V_S rows, decoder)."""
    dec = Decoder(min_rate_hz=0.0, **settings).fit(X_tr, V_tr, n_hist)
    src = dict(X=X_tr, direction=d_tr, n_hist=n_hist)
    none = dec.predict(X[test], n_hist)
    rows = []
    for c in cal_draws:
        preds = {k: ad.make(k, dec).fit(X[c["pos"]], d[c["pos"]], n_hist, src).predict(X[test], n_hist)
                 for k in ADAPTERS}
        k_ = dict(key, **{f: c[f] for f in ("arrangement", "rotation", "r", "seed")})
        rows += [dict(row, calibrated=row["direction"] in c["calibrated"])
                 for row in lt.per_direction_rows(k_, V[test], d[test], dict(none=none, **preds))]
    df = pd.DataFrame(rows)
    df[[c for c in df if c.startswith("mse_")]] /= V_S
    return df, dec


def mean_activity(X, d, n_hist) -> np.ndarray:
    """(C,) mean sqrt count over the window bins, every direction weighted equally."""
    S = np.sqrt(np.asarray(X, float)[:, n_hist:]).mean(1)
    return np.stack([S[d == k].mean(0) for k in range(N_DIRS)]).mean(0)


# ---------------------------------------------------------------- rule
def share_ci(d_w, d_a, n_boot=lt.N_BOOT, seed=lt.SEED) -> tuple:
    """(S, low, high): S = mean D_W / mean D_A, sessions resampled in pairs."""
    w, a = np.asarray(d_w, float), np.asarray(d_a, float)
    i = np.random.default_rng(seed).integers(0, len(w), size=(n_boot, len(w)))
    s = w[i].mean(1) / a[i].mean(1)
    return float(w.mean() / a.mean()), float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))


def judge(t) -> dict:
    """Rule for one monkey and adapter. t: one row per session with D_W, D_A, change_within, change_across."""
    n_min = sessions.min_sessions(len(t))
    v = {k: lt.verdict(x, n_min) for k, x in dict(D_W=t.D_W, D_A=t.D_A, Delta=t.D_A - t.D_W).items()}
    n_change = int((t.change_across > t.change_within).sum())
    s, lo, hi = share_ci(t.D_W, t.D_A)
    interpretable = v["D_A"]["passes"] and n_change >= n_min
    if not interpretable:
        label = NOT_INTERPRETABLE
    elif v["Delta"]["passes"] and hi < HALF:
        label = MOSTLY_CHANGE
    elif lo > HALF:
        label = MOSTLY_SAME_DAY
    else:
        label = MIXED
    out = dict(n=len(t), n_min=n_min)
    for k, x in v.items():
        out.update({k: x["mean"], f"{k}_lo": x["ci_low"], f"{k}_hi": x["ci_high"], f"{k}_neg": x["n_negative"],
                    f"{k}_holds": x["passes"]})
    return dict(out, n_change_larger_across=n_change, share=s, share_lo=lo, share_hi=hi, label=label)
