"""EXPLORATORY ROBUSTNESS: decoder settings chosen on a monkey's own source day, lags included.
Rule: research log 2026-12-23, "each monkey's own decoder settings" (40b4116). The frozen modules are not changed.

Same grid, folds, score and selection rule as irp.model (427db50) plus the number of lags (1..4 = past bins 0..3).
A decoder with fewer lags is a normal irp.model.Decoder whose ridge is fitted on the first lags only and whose
weights for the other lags are 0, so every adapter works on it unchanged.
"""
import numpy as np
import pandas as pd

from irp import model
from irp.adapters import D_ADAPT

LAGS = (1, 2, 3, 4)          # lags 0..L−1; at most model.N_LAGS (3 past bins)
SETTING = ["standardise", "n_pca", "alpha", "n_lags"]


def _ridge(G, b, alpha):
    return np.linalg.solve(G + alpha * np.eye(len(G)), b)


def cv_grid(X, V, n_hist, lags=LAGS, n_folds=model.N_FOLDS) -> pd.DataFrame:
    """Held-out R² per (setting, fold); for n_lags = 4 the same numbers as model.cv_grid.
    Per fold the full PCA and its Gram matrix are computed once; each setting solves a sub-block."""
    rows = []
    for f, test in enumerate(model.chrono_folds(len(X), n_folds)):
        train = np.setdiff1d(np.arange(len(X)), test)
        for st in model.STANDARDISE:
            dec = model.Decoder(st, None, 1.0).fit(X[train], V[train], n_hist)          # all PCs
            K = dec.components_.shape[0]
            F = dec.features(X[train]).reshape(-1, model.N_LAGS * K)
            T = dec.features(X[test]).reshape(-1, model.N_LAGS * K)
            y = np.asarray(V[train], float).reshape(-1, 2)
            fm, ym = F.mean(0), y.mean(0)
            G, b = (F - fm).T @ (F - fm), (F - fm).T @ (y - ym)
            for n_pca in model.PCA_DIMS:
                k = K if n_pca is None else min(n_pca, K)
                for L in lags:
                    c = np.concatenate([lag * K + np.arange(k) for lag in range(L)])
                    for a in model.ALPHAS:
                        w = _ridge(G[np.ix_(c, c)], b[c], a)
                        rows.append(dict(standardise=st, n_pca=-1 if n_pca is None else n_pca, alpha=a, n_lags=L,
                                         fold=f, k_used=k, r2=model.r2(V[test], (T[:, c] - fm[c]) @ w + ym)))
    return pd.DataFrame(rows)


def summarize(cv) -> pd.DataFrame:
    g = cv.groupby(SETTING)
    out = g["r2"].agg(["mean", "std", "count"]).reset_index()
    out["se"] = out["std"] / np.sqrt(out["count"])
    out["k_used"] = g["k_used"].max().to_numpy()
    return out


def select(summary) -> dict:
    """Rule of 427db50: smallest PCA dimension within 1 SE of the best mean; ties by the highest mean."""
    best = summary.loc[summary["mean"].idxmax()]
    ok = summary[summary["mean"] >= best["mean"] - best["se"]]
    ok = ok[ok["k_used"] == ok["k_used"].min()]
    row = ok.loc[ok["mean"].idxmax()]
    return dict(standardise=row["standardise"], n_pca=None if row["n_pca"] == -1 else int(row["n_pca"]),
                alpha=float(row["alpha"]), n_lags=int(row["n_lags"]), k_used=int(row["k_used"]),
                cv_r2=float(row["mean"]), cv_se=float(row["se"]), best_r2=float(best["mean"]),
                best_se=float(best["se"]))


def fit_decoder(s, standardise, n_pca, alpha, n_lags=model.N_LAGS) -> model.Decoder:
    """Decoder fitted once on session s with lags 0..n_lags−1 (weights of the unused lags are 0)."""
    dec = model.Decoder(standardise, n_pca, alpha).fit_session(s)
    if n_lags < model.N_LAGS:
        F = dec.features_session(s)
        m = n_lags * dec.components_.shape[0]
        F, y = F.reshape(-1, F.shape[-1])[:, :m], np.asarray(s.V, float).reshape(-1, 2)
        fm, ym = F.mean(0), y.mean(0)
        w = _ridge((F - fm).T @ (F - fm), (F - fm).T @ (y - ym), dec.alpha)
        dec.coef_ = np.vstack([w, np.zeros((dec.coef_.shape[0] - m, 2))])
        dec.intercept_ = ym - fm @ w
    return dec


def d_adapt(dec) -> int:
    """Dimensions of the means adapter: the frozen 16, or all PCs of a smaller decoder."""
    return min(D_ADAPT, dec.components_.shape[0])


def at_edge(chosen, lags=LAGS) -> list:
    """Names of chosen values at an end of their grid (k: 5 or all kept channels)."""
    out = []
    if chosen["n_pca"] is None or chosen["n_pca"] == model.PCA_DIMS[0]:
        out.append("k")
    if chosen["alpha"] in (model.ALPHAS[0], model.ALPHAS[-1]):
        out.append("alpha")
    if len(lags) > 1 and chosen["n_lags"] in (lags[0], lags[-1]):
        out.append("lags")
    return out
