"""Adapters for a new day, applied before the frozen source decoder (plan 13, part 1).
Design rule: research log 2026-12-19, "adapters.py part 1: design rule".

One interface:  make(kind, decoder, **options).fit(X_cal, dir_cal, n_hist, source) -> adapter
                adapter.predict(X, n_hist) -> (n, W, 2) velocity

    X_cal   (n_cal, H + W, C)  counts of the calibration trials, channels in the decoder's order
    source  dict(X=(n_src, H + W, C), direction=(n_src,), n_hist=int): the source day

Adapters:
    none         the frozen decoder
    offset       sqrt(x) − shift; shift = calibration mean − source mean over the calibrated directions
    gain_offset  (sqrt(x) − o) / g per channel; calibration direction means ≈ g · source means + o
    mmd          z_16 ↦ (I + A) z_16, A = argmin MMD²(adapted calibration, composition-matched source)
                 + λ0 ‖A‖_F²   (docs/maths_note.md, eq:fit0)
"""
import numpy as np
from scipy.optimize import minimize
from scipy.spatial.distance import pdist

from irp.data import N_DIRS
from irp.model import lagged
from irp.trajectories import chronological_halves

D_ADAPT = 16
LAMBDA0_GRID = (1e-5, 1e-4, 1e-3, 1e-2, 1e-1)
BANDWIDTH_FACTORS = (0.5, 1.0, 2.0)
N_SRC_PER_DIR = 100
G_CLIP = (0.25, 4.0)
MAX_ITER = 200
KINDS = ("none", "offset", "gain_offset", "mmd")


def calibration_trials(n_trials, trial_pos) -> np.ndarray:
    """Check that every calibration trial lies in the calibration half (first chronological half)."""
    pos = np.asarray(trial_pos, int)
    pool = chronological_halves(n_trials)[0]
    if not np.isin(pos, pool).all():
        raise ValueError("calibration trials must come from the calibration half, never the test half")
    return pos


# ---------------------------------------------------------------- shared pieces
def _sqrt_kept(dec, X):
    return np.sqrt(np.asarray(X, float)[..., dec.keep_])


def _scores(dec, S):
    """(n, H + W, k) PCA scores from sqrt counts of the kept channels."""
    return ((S - dec.mean_) / dec.scale_) @ dec.components_.T


def _readout(dec, Z, n_hist):
    return lagged(Z, n_hist) @ dec.coef_ + dec.intercept_


def _dir_means(S, direction, n_hist, dirs):
    """(len(dirs), C) mean over trials and window bins per direction."""
    return np.stack([S[direction == d][:, n_hist:].mean((0, 1)) for d in dirs])


class Adapter:
    kind = "base"

    def __init__(self, dec):
        if not dec.fitted:
            raise RuntimeError("the decoder must be fitted on the source day first")
        self.dec = dec
        self.fitted = False

    def fit(self, X_cal, dir_cal, n_hist, source):
        self.dirs_ = sorted(set(np.asarray(dir_cal).tolist()))
        self._fit(np.asarray(X_cal, float), np.asarray(dir_cal), n_hist, source)
        self.fitted = True
        return self

    def _fit(self, X_cal, dir_cal, n_hist, source):
        pass

    def predict(self, X, n_hist):
        return _readout(self.dec, self._scores(X), n_hist)

    def _scores(self, X):
        return _scores(self.dec, _sqrt_kept(self.dec, X))


class NoAdapter(Adapter):
    kind = "none"


class OffsetAdapter(Adapter):
    kind = "offset"

    def _fit(self, X_cal, dir_cal, n_hist, source):
        cal = _dir_means(_sqrt_kept(self.dec, X_cal), dir_cal, n_hist, self.dirs_).mean(0)
        src = _dir_means(_sqrt_kept(self.dec, source["X"]), source["direction"], source["n_hist"], self.dirs_).mean(0)
        self.shift_ = cal - src

    def _scores(self, X):
        return _scores(self.dec, _sqrt_kept(self.dec, X) - self.shift_)


class GainOffsetAdapter(Adapter):
    kind = "gain_offset"

    def _fit(self, X_cal, dir_cal, n_hist, source):
        if len(self.dirs_) < 2:
            raise ValueError("gain_offset needs at least 2 calibrated directions")
        cal = _dir_means(_sqrt_kept(self.dec, X_cal), dir_cal, n_hist, self.dirs_)          # (|C|, C)
        src = _dir_means(_sqrt_kept(self.dec, source["X"]), source["direction"], source["n_hist"], self.dirs_)
        sc, cc = src - src.mean(0), cal - cal.mean(0)
        var = (sc ** 2).mean(0)
        flat = np.sqrt(var) < 1e-6
        g = np.where(flat, 1.0, (sc * cc).mean(0) / np.where(flat, 1.0, var))
        self.gain_ = np.clip(g, *G_CLIP)
        self.offset_ = cal.mean(0) - self.gain_ * src.mean(0)

    def _scores(self, X):
        return _scores(self.dec, (_sqrt_kept(self.dec, X) - self.offset_) / self.gain_)


# ---------------------------------------------------------------- MMD adapter (A0)
def mmd2_and_grad(P, Y, A, bandwidths):
    """Biased MMD² between X = P (I + A)ᵀ and Y (sum over RBF bandwidths) and its gradient in A.
    P (n, d) calibration patterns, Y (m, d) source patterns (equal weights)."""
    d = P.shape[1]
    X = P @ (np.eye(d) + A).T
    n, m = len(X), len(Y)
    sq_x = (X ** 2).sum(1)
    Dxx = np.maximum(sq_x[:, None] + sq_x[None, :] - 2 * X @ X.T, 0)
    Dxy = np.maximum(sq_x[:, None] + (Y ** 2).sum(1)[None, :] - 2 * X @ Y.T, 0)
    val, G = 0.0, np.zeros_like(X)
    for bw in bandwidths:
        gam = 1 / (2 * bw ** 2)
        Kxx, Kxy = np.exp(-gam * Dxx), np.exp(-gam * Dxy)
        val += Kxx.mean() - 2 * Kxy.mean()
        G += -(4 * gam / n ** 2) * (Kxx.sum(1)[:, None] * X - Kxx @ X)
        G += (4 * gam / (n * m)) * (Kxy.sum(1)[:, None] * X - Kxy @ Y)
    return val, G.T @ P


def fit_mmd(P, Y, lambda0, max_iter=MAX_ITER):
    """A = argmin MMD²(P (I + A)ᵀ, Y) + λ0 ‖A‖_F² from A = 0 (L-BFGS-B, analytic gradient).
    Bandwidths {0.5, 1, 2} × median pairwise distance of Y. Returns (A, bandwidths, optimiser info)."""
    d = P.shape[1]
    h = float(np.median(pdist(Y)))
    bws = tuple(f * h for f in BANDWIDTH_FACTORS)

    def f(a):
        A = a.reshape(d, d)
        v, g = mmd2_and_grad(P, Y, A, bws)
        return v + lambda0 * (A ** 2).sum(), (g + 2 * lambda0 * A).ravel()

    res = minimize(f, np.zeros(d * d), jac=True, method="L-BFGS-B", options=dict(maxiter=max_iter))
    info = dict(success=bool(res.success), nit=int(res.nit), objective=float(res.fun),
                objective_at_0=float(f(np.zeros(d * d))[0]))
    return res.x.reshape(d, d), bws, info


class MMDAdapter(Adapter):
    kind = "mmd"

    def __init__(self, dec, lambda0=1e-3, d_adapt=D_ADAPT, n_src_per_dir=N_SRC_PER_DIR, seed=0, max_iter=MAX_ITER):
        super().__init__(dec)
        if d_adapt > dec.components_.shape[0]:
            raise ValueError("adapter space larger than the decoder's PCA")
        self.lambda0, self.d, self.n_src, self.seed, self.max_iter = lambda0, d_adapt, n_src_per_dir, seed, max_iter

    def _fit(self, X_cal, dir_cal, n_hist, source):
        P = _scores(self.dec, _sqrt_kept(self.dec, X_cal))[:, n_hist:, :self.d].reshape(-1, self.d)
        Zs = _scores(self.dec, _sqrt_kept(self.dec, source["X"]))[:, source["n_hist"]:, :self.d]
        rng = np.random.default_rng(self.seed)
        ys = []
        for k in self.dirs_:                                    # composition-matched source sample
            pts = Zs[source["direction"] == k].reshape(-1, self.d)
            ys.append(pts[rng.choice(len(pts), min(self.n_src, len(pts)), replace=False)])
        Y = np.concatenate(ys)
        self.source_dirs_ = list(self.dirs_)
        self.A_, self.bandwidths_, self.opt_ = fit_mmd(P, Y, self.lambda0, self.max_iter)

    def _scores(self, X):
        Z = super()._scores(X)
        Z[..., :self.d] = Z[..., :self.d] @ (np.eye(self.d) + self.A_).T
        return Z


def make(kind, dec, **options) -> Adapter:
    """Adapter factory: kind in KINDS."""
    cls = dict(none=NoAdapter, offset=OffsetAdapter, gain_offset=GainOffsetAdapter, mmd=MMDAdapter)[kind]
    return cls(dec, **options)


def unused_calibration_trials(direction, used_pos) -> dict:
    """Per direction 0..7: calibration-half positions not in used_pos (sorted arrays)."""
    pool = chronological_halves(len(direction))[0]
    free = np.setdiff1d(pool, np.asarray(list(used_pos), int))
    return {k: free[direction[free] == k] for k in range(N_DIRS)}
