"""Layout tests of Study 2 (FROZEN_v2.md §7, H1–H3): direction-balanced harm per family and D_s per session.

Input: one row per (fit, direction) with the per-direction test MSE / V_S of none and each adapter (as in
scripts/run_exploratory2_compute.py, 24028b9):

    session, arrangement, rotation, r, seed, direction, calibrated, n_test, mse_none, mse_<adapter>, ...

    h_k(fit)      = mse_<adapter> − mse_none of omitted direction k
    H_F(session)  = mean over k = 0..7 of [ mean over the fits of family F in which k is omitted of h_k ]
    D_s           = H_A − H_B        (H1/H2: A = spread4, B = adjacent4; H3: A = opposite2, B = adjacent2)
    PASS          = D_s < 0 in >= n_min sessions AND the session-bootstrap 95% CI of mean D_s is entirely < 0
                    (10,000 resamples of sessions with replacement, percentile, seed 2026)
"""
import numpy as np
import pandas as pd

N_BOOT, SEED = 10_000, 2026


def per_direction_rows(key, V_test, dir_test, preds) -> list:
    """Rows of per-direction test MSE (‖v − v̂‖² averaged over bins and trials) for one fit.
    key: fit description (dict); preds: {name: (n_test, W, 2) predictions}; MSE is not divided by V_S here."""
    rows = []
    for k in range(8):
        m = dir_test == k
        rows.append(dict(key, direction=k, n_test=int(m.sum()),
                         **{f"mse_{a}": float(((V_test[m] - p[m]) ** 2).sum(-1).mean()) for a, p in preds.items()}))
    return rows


def family_harm(dirs, adapter, family) -> pd.Series:
    """Direction-balanced harm H_F per session (index = session)."""
    d = dirs[(dirs.arrangement == family) & ~dirs.calibrated]
    h = (d[f"mse_{adapter}"] - d.mse_none).rename("h")
    per_dir = h.groupby([d.session, d.direction]).mean()
    n_dirs = per_dir.groupby(level=0).size()
    if (n_dirs != 8).any():
        raise ValueError(f"{family}: not every direction is omitted in some fit: {n_dirs[n_dirs != 8].to_dict()}")
    return per_dir.groupby(level=0).mean()


def d_s(dirs, adapter, fam_a, fam_b) -> pd.Series:
    """D_s = H_fam_a − H_fam_b per session."""
    return family_harm(dirs, adapter, fam_a) - family_harm(dirs, adapter, fam_b)


def boot_ci(values, n_boot=N_BOOT, seed=SEED, stat=np.mean) -> tuple:
    """95% percentile CI of the mean (or stat, e.g. np.median) over session resamples (with replacement)."""
    v = np.asarray(values, float)
    rng = np.random.default_rng(seed)
    means = stat(v[rng.integers(0, len(v), size=(n_boot, len(v)))], axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def verdict(ds, n_min, n_boot=N_BOOT, seed=SEED) -> dict:
    """H1–H3 verdict from per-session D_s."""
    lo, hi = boot_ci(ds.to_numpy(), n_boot, seed)
    n_neg = int((ds < 0).sum())
    return dict(n_sessions=len(ds), n_negative=n_neg, n_min=n_min, mean=float(ds.mean()), ci_low=lo, ci_high=hi,
                passes=bool(n_neg >= n_min and hi < 0))
