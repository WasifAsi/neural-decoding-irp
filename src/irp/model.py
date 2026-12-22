"""Source-day velocity decoder (plan 12): sqrt counts → drop low-firing channels → standardise →
PCA → lags 0..3 of the PCA scores → ridge to 2-D cursor velocity. Fitted ONCE on the source day,
then frozen (settings rule: research log 2026-12-19, "model.py: how the decoder settings are chosen").

Shapes (n = trials, H = 3 history bins, W = 20 window bins, C = channels, k = PCA dims, L = 4 lags):

    X                 (n, H + W, C)   spike counts per 50 ms bin (Session.X)
    V                 (n, W, 2)       cursor velocity (Session.V)
    features(X)       (n, W, L·k)     [scores(t), scores(t−1), scores(t−2), scores(t−3)], past only
    predict(X)        (n, W, 2)
    pca_basis         (k, C_kept)     orthonormal rows, in standardised channel space
    readout           (L, k, 2)       ridge weights per lag, PCA dim and velocity component
"""
import numpy as np
import pandas as pd

from irp import data, jango, sessions, spike
from irp.paths import load_paths

MIN_RATE_HZ = 1.0
N_LAGS = data.HIST_BINS + 1
STANDARDISE = ("center", "zscore")
PCA_DIMS = (5, 10, 15, 20, 30, 40, 60, None)          # None = all kept channels
ALPHAS = (0.01, 0.1, 1.0, 10.0, 100.0, 1_000.0, 10_000.0)
N_FOLDS = 5


def load(name, paths=None):
    """Load a session for decoding; refuses final-test sessions before touching any file."""
    sessions.check_not_final(name)
    paths = paths or load_paths()
    files = {p.stem: p for p in paths["data_root"].rglob(f"{name}.mat")}
    if sessions.monkey_of(name) == "Jango":                       # Study 2: force target, cursor-speed onset
        return jango.load_session(files[name], jango.common_channels(paths["data_root"]))
    if sessions.monkey_of(name) == "Spike":                       # Study 3: cursor-position target, window to +600 ms
        return spike.load_session(files[name], spike.common_channels(paths["data_root"]))
    return data.load_session(files[name])


def select_trials(name, paths=None) -> dict:
    """Behaviour-only trial selection of a session (no spikes): irp.jango / irp.spike.select_trials for
    those monkeys, else irp.data.select_trials. Same layout as load()'s trials (trial_id, onset, b = behaviour)."""
    paths = paths or load_paths()
    files = {p.stem: p for p in paths["data_root"].rglob(f"{name}.mat")}
    loader = dict(Jango=jango, Spike=spike).get(sessions.monkey_of(name), data)
    return loader.select_trials(files[name])


# ---------------------------------------------------------------- metrics
def r2(V, Vhat) -> float:
    """1 − SSE/SST pooled over both velocity components (SST around the mean of V)."""
    V, Vhat = np.asarray(V).reshape(-1, 2), np.asarray(Vhat).reshape(-1, 2)
    return float(1 - ((V - Vhat) ** 2).sum() / ((V - V.mean(0)) ** 2).sum())


def velocity_sd(V) -> float:
    """√(mean over the 2 components of the per-component variance over all bins)."""
    return float(np.sqrt(np.asarray(V).reshape(-1, 2).var(0).mean()))


def nrmse(V, Vhat, vel_sd) -> float:
    """RMSE over all bins and both components, divided by the source velocity SD."""
    return float(np.sqrt(np.mean((np.asarray(V) - np.asarray(Vhat)) ** 2)) / vel_sd)


# ---------------------------------------------------------------- features
def lagged(Z, n_hist, n_lags=N_LAGS) -> np.ndarray:
    """(n, W, n_lags·k) from Z (n, H + W, k): window bin j gets Z[n_hist + j − l] for l = 0..n_lags−1."""
    if n_lags - 1 > n_hist:
        raise ValueError(f"{n_lags - 1} past lags need at least that many history bins (have {n_hist})")
    W = Z.shape[1] - n_hist
    return np.concatenate([Z[:, n_hist - lag:n_hist - lag + W] for lag in range(n_lags)], axis=2)


class Decoder:
    """Linear velocity decoder. fit() once on the source day; afterwards it is frozen."""

    def __init__(self, standardise="zscore", n_pca=None, alpha=1.0, min_rate_hz=MIN_RATE_HZ,
                 bin_ms=data.BIN_MS):
        if standardise not in STANDARDISE:
            raise ValueError(f"standardise must be one of {STANDARDISE}")
        self.standardise, self.n_pca, self.alpha = standardise, n_pca, float(alpha)
        self.min_rate_hz, self.bin_ms = min_rate_hz, bin_ms
        self.fitted = False

    # -------- fitting (source day only)
    def fit(self, X, V, n_hist, channels=None):
        if self.fitted:
            raise RuntimeError("Decoder is frozen: it was already fitted on the source day")
        X = np.asarray(X, float)
        rate_hz = X[:, n_hist:].mean((0, 1)) / (self.bin_ms / 1000)
        self.keep_ = rate_hz >= self.min_rate_hz
        self.channels_ = list(channels) if channels is not None else None
        S = np.sqrt(X[..., self.keep_])
        rows = S[:, n_hist:].reshape(-1, S.shape[-1])
        self.mean_ = rows.mean(0)
        sd = rows.std(0)
        self.scale_ = np.where(sd > 0, sd, 1.0) if self.standardise == "zscore" else np.ones_like(sd)
        _, _, Vt = np.linalg.svd((rows - self.mean_) / self.scale_, full_matrices=False)
        k = Vt.shape[0] if self.n_pca is None else min(self.n_pca, Vt.shape[0])
        self.components_ = Vt[:k]
        F = self._lagged(X, n_hist).reshape(-1, N_LAGS * k)
        y = np.asarray(V, float).reshape(-1, 2)
        fm, ym = F.mean(0), y.mean(0)
        Fc = F - fm
        self.coef_ = np.linalg.solve(Fc.T @ Fc + self.alpha * np.eye(Fc.shape[1]), Fc.T @ (y - ym))
        self.intercept_ = ym - fm @ self.coef_
        self.n_hist_, self.vel_sd_ = n_hist, velocity_sd(V)
        self.fitted = True
        return self

    def fit_session(self, s):
        return self.fit(s.X, s.V, s.n_hist, s.channels)

    # -------- applying (any session; nothing is refitted)
    def _lagged(self, X, n_hist):
        S = np.sqrt(np.asarray(X, float)[..., self.keep_])
        Z = ((S - self.mean_) / self.scale_) @ self.components_.T
        return lagged(Z, n_hist)

    def _check(self):
        if not self.fitted:
            raise RuntimeError("Decoder is not fitted")

    def features(self, X, n_hist=None) -> np.ndarray:
        self._check()
        return self._lagged(X, self.n_hist_ if n_hist is None else n_hist)

    def predict(self, X, n_hist=None) -> np.ndarray:
        F = self.features(X, n_hist)
        return F @ self.coef_ + self.intercept_

    def _session_X(self, s):
        """Session.X with channels in the source order (matched by electrode name)."""
        if self.channels_ is None or list(s.channels) == self.channels_:
            return s.X
        return s.X[..., [list(s.channels).index(c) for c in self.channels_]]

    def session_X(self, s) -> np.ndarray:
        """Session counts (n, H + W, C) with channels in the source order (matched by name)."""
        return self._session_X(s)

    def features_session(self, s, trials=None) -> np.ndarray:
        """(n, W, L·k) frozen source features of a session (channels matched by name)."""
        X = self._session_X(s)
        return self.features(X if trials is None else X[trials], s.n_hist)

    def predict_session(self, s, trials=None) -> np.ndarray:
        X = self._session_X(s)
        return self.predict(X if trials is None else X[trials], s.n_hist)

    # -------- exposed for later analyses (potent / null)
    @property
    def kept_channels(self) -> list:
        self._check()
        return [c for c, k in zip(self.channels_, self.keep_) if k] if self.channels_ else list(np.flatnonzero(self.keep_))

    @property
    def pca_basis(self) -> np.ndarray:
        self._check()
        return self.components_

    @property
    def readout(self) -> np.ndarray:
        self._check()
        return self.coef_.reshape(N_LAGS, self.components_.shape[0], 2)

    def settings(self) -> dict:
        return dict(standardise=self.standardise, n_pca=self.n_pca, alpha=self.alpha, min_rate_hz=self.min_rate_hz,
                    n_lags=N_LAGS, k=int(self.components_.shape[0]) if self.fitted else None,
                    n_channels_kept=int(self.keep_.sum()) if self.fitted else None)


# ---------------------------------------------------------------- cross-validation (source day)
def chrono_folds(n, n_folds=N_FOLDS) -> list:
    """Contiguous blocks of trial indices in time order."""
    return np.array_split(np.arange(n), n_folds)


def cv_grid(X, V, n_hist, standardise=STANDARDISE, pca_dims=PCA_DIMS, alphas=ALPHAS, n_folds=N_FOLDS) -> pd.DataFrame:
    """One row per (setting, fold): held-out R²."""
    rows = []
    folds = chrono_folds(len(X), n_folds)
    for f, test in enumerate(folds):
        train = np.setdiff1d(np.arange(len(X)), test)
        for st in standardise:
            for k in pca_dims:
                for a in alphas:
                    dec = Decoder(st, k, a).fit(X[train], V[train], n_hist)
                    rows.append(dict(standardise=st, n_pca=k if k is not None else -1, alpha=a, fold=f,
                                     k_used=dec.components_.shape[0],
                                     r2=r2(V[test], dec.predict(X[test], n_hist))))
    return pd.DataFrame(rows)


def summarize_cv(cv) -> pd.DataFrame:
    g = cv.groupby(["standardise", "n_pca", "alpha"])
    out = g["r2"].agg(["mean", "std", "count"]).reset_index()
    out["se"] = out["std"] / np.sqrt(out["count"])
    out["k_used"] = g["k_used"].max().to_numpy()
    return out


def select(summary) -> dict:
    """Smallest PCA dimension within 1 SE of the best mean CV R²; ties -> highest mean."""
    best = summary.loc[summary["mean"].idxmax()]
    ok = summary[summary["mean"] >= best["mean"] - best["se"]]
    ok = ok[ok["k_used"] == ok["k_used"].min()]
    row = ok.loc[ok["mean"].idxmax()]
    return dict(standardise=row["standardise"], n_pca=None if row["n_pca"] == -1 else int(row["n_pca"]),
                alpha=float(row["alpha"]), cv_r2=float(row["mean"]), cv_se=float(row["se"]),
                best_r2=float(best["mean"]), best_se=float(best["se"]))
