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
    means        z_16 ↦ (I + A) z_16, A = closed-form trajectory-means fit (maths_note §5.1, Gate A's surrogate) of
                 the calibration direction × bin means onto the source day's (rule: research log 2026-12-19,
                 "score.py part 1: rule")
    fa           FA stabilisation after Degenhart et al. 2020: new-day FA loadings aligned to the source
                 loadings on stable channels (rule: research log 2026-12-19, "adapters.py part 2: rules")
"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.spatial.distance import pdist
from sklearn.decomposition import FactorAnalysis

from irp import simulate as sim
from irp.data import N_DIRS
from irp.model import chrono_folds, lagged
from irp.trajectories import chronological_halves

D_ADAPT = 16
LAMBDA0_GRID = (1e-5, 1e-4, 1e-3, 1e-2, 1e-1)
BANDWIDTH_FACTORS = (0.5, 1.0, 2.0)
N_SRC_PER_DIR = 100
G_CLIP = (0.25, 4.0)
MAX_ITER = 200
KINDS = ("none", "offset", "gain_offset", "mmd", "fa", "means")
MEANS_RIDGE = 0.01       # means adapter: λ0′ = 0.01 × mean signal power of the source direction × bin means
FA_GRID = (2, 4, 6, 8, 10, 12, 16, 20)
STABLE_FRAC = 0.6        # B = round(0.6 × kept channels) = 32 of 53
PSI_FLOOR = 0.01         # new-day noise variance >= 0.01 × source channel variance
MAX_STABLE_ITER = 20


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

    def fit_trials(self, X, direction, n_hist, source, trial_pos):
        """Fit on the calibration trials of a whole session (refuses test-half positions)."""
        pos = calibration_trials(len(direction), trial_pos)
        return self.fit(np.asarray(X)[pos], np.asarray(direction)[pos], n_hist, source)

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


# ---------------------------------------------------------------- trajectory-means adapter (surrogate)
def dir_bin_means(Z, direction, n_hist, dirs) -> np.ndarray:
    """(len(dirs), W, d) direction × window-bin means of scores Z (n, H + W, d)."""
    return np.stack([Z[direction == k][:, n_hist:].mean(0) for k in dirs])


def means_ridge(dec, source, d=D_ADAPT, ridge=MEANS_RIDGE) -> float:
    """λ0′ of the means adapter: ridge × trace(second moment of the source direction × bin means of the top d PCs,
    all 8 directions) / d. Depends on the source day only (Chewie: 0.0018)."""
    Zs = _scores(dec, _sqrt_kept(dec, source["X"]))[..., :d]
    all_src = dir_bin_means(Zs, source["direction"], source["n_hist"], range(N_DIRS))
    return float(ridge * np.trace(sim.second_moment(all_src)) / d)


class MeansAdapter(Adapter):
    """Mean-matching adapter: the closed-form fit A0 = (C − S)(S + λ0′ I)⁻¹ of §5.1 in the top d PCs.

    Calibration direction × bin means are mapped onto the source day's means of the same directions.
    λ0′ = MEANS_RIDGE × trace(second moment of the source means over all 8 directions) / d (Gate A's ridge
    for realistic systems). Keeps m_hat_ and n_ (total calibration trials) for the weak-support weights H_C.
    """
    kind = "means"

    def __init__(self, dec, d_adapt=D_ADAPT, ridge=MEANS_RIDGE):
        super().__init__(dec)
        if d_adapt > dec.components_.shape[0]:
            raise ValueError("adapter space larger than the decoder's PCA")
        self.d, self.ridge = d_adapt, ridge

    def _fit(self, X_cal, dir_cal, n_hist, source):
        Zc = _scores(self.dec, _sqrt_kept(self.dec, X_cal))[..., :self.d]
        Zs = _scores(self.dec, _sqrt_kept(self.dec, source["X"]))[..., :self.d]
        all_src = dir_bin_means(Zs, source["direction"], source["n_hist"], range(N_DIRS))
        self.lambda0_ = means_ridge(self.dec, source, self.d, self.ridge)
        self.m_hat_ = dir_bin_means(Zc, dir_cal, n_hist, self.dirs_)
        self.m_src_ = all_src[self.dirs_]
        self.n_ = len(dir_cal)
        self.A_ = sim.fit_surrogate(self.m_hat_, self.m_src_, self.lambda0_)

    def _scores(self, X):
        Z = super()._scores(X)
        Z[..., :self.d] = Z[..., :self.d] @ (np.eye(self.d) + self.A_).T
        return Z


# ---------------------------------------------------------------- FA stabilisation
def window_points(dec, X, n_hist) -> np.ndarray:
    """(n, W, C_kept) sqrt counts of the window bins."""
    return _sqrt_kept(dec, X)[:, n_hist:]


def _fa(k):
    return FactorAnalysis(n_components=k, svd_method="lapack")


def fa_cv(P, grid=FA_GRID, n_folds=5):
    """Held-out mean log-likelihood per bin for each k; P (n, W, C) window points, chronological folds."""
    rows = []
    for f, test in enumerate(chrono_folds(len(P), n_folds)):
        train = np.setdiff1d(np.arange(len(P)), test)
        tr, te = P[train].reshape(-1, P.shape[-1]), P[test].reshape(-1, P.shape[-1])
        for k in grid:
            rows.append(dict(k=k, fold=f, loglik=float(_fa(k).fit(tr).score(te))))
    return rows


def select_k(rows) -> int:
    """Smallest k whose mean held-out log-likelihood is within 1 SE of the best mean."""
    g = pd.DataFrame(rows).groupby("k").loglik.agg(["mean", "std", "count"])
    g["se"] = g["std"] / np.sqrt(g["count"])
    best = g["mean"].idxmax()
    return int(g.index[g["mean"] >= g.loc[best, "mean"] - g.loc[best, "se"]].min())


def fit_source_fa(dec, source, k) -> dict:
    """Frozen source FA: loadings L (C, k), noise psi (C,), per-channel variance (C,)."""
    P = window_points(dec, source["X"], source["n_hist"]).reshape(-1, int(dec.keep_.sum()))
    fa = _fa(k).fit(P)
    return dict(k=k, L=fa.components_.T, psi=fa.noise_variance_, var=P.var(0))


def procrustes(A, B) -> np.ndarray:
    """Orthogonal O minimising ‖A O − B‖_F."""
    U, _, Vt = np.linalg.svd(A.T @ B)
    return U @ Vt


def stable_alignment(L_new, L_src, n_stable, max_iter=MAX_STABLE_ITER):
    """Iterate: O on the stable set S; keep the n_stable channels whose aligned loadings are closest."""
    S = np.ones(len(L_src), bool)
    for it in range(1, max_iter + 1):
        rot = procrustes(L_new[S], L_src[S])
        dist = np.linalg.norm(L_new @ rot - L_src, axis=1)
        S_new = np.zeros(len(L_src), bool)
        S_new[np.argsort(dist, kind="stable")[:n_stable]] = True
        if np.array_equal(S_new, S):
            break
        S = S_new
    rot = procrustes(L_new[S], L_src[S])
    return rot, S, it


class FAAdapter(Adapter):
    kind = "fa"

    def __init__(self, dec, source_fa, n_stable=None):
        super().__init__(dec)
        self.sfa = source_fa
        self.n_stable = n_stable or int(round(STABLE_FRAC * int(dec.keep_.sum())))

    def _fit(self, X_cal, dir_cal, n_hist, source):
        P = window_points(self.dec, X_cal, n_hist)
        fa = _fa(self.sfa["k"]).fit(P.reshape(-1, P.shape[-1]))
        L_new = fa.components_.T
        psi = np.maximum(fa.noise_variance_, PSI_FLOOR * self.sfa["var"])
        self.mu_new_ = _dir_means(_sqrt_kept(self.dec, X_cal), dir_cal, n_hist, self.dirs_).mean(0)
        self.mu_src_ = _dir_means(_sqrt_kept(self.dec, source["X"]), source["direction"], source["n_hist"],
                                  self.dirs_).mean(0)
        self.O_, self.stable_, self.n_iter_ = stable_alignment(L_new, self.sfa["L"], self.n_stable)
        LtPi = L_new.T / psi
        self.post_ = np.linalg.solve(np.eye(L_new.shape[1]) + LtPi @ L_new, LtPi)      # (k, C)
        self.M_ = self.sfa["L"] @ self.O_.T - L_new                                      # (C, k)
        self.L_new_ = L_new

    def transform(self, S):
        """Aligned sqrt counts: x − μ_new + μ_src + (L_src Oᵀ − L_new) ẑ_new."""
        D = S - self.mu_new_
        return D + self.mu_src_ + (D @ self.post_.T) @ self.M_.T

    def _scores(self, X):
        return _scores(self.dec, self.transform(_sqrt_kept(self.dec, X)))


def make(kind, dec, **options) -> Adapter:
    """Adapter factory: kind in KINDS."""
    cls = dict(none=NoAdapter, offset=OffsetAdapter, gain_offset=GainOffsetAdapter, mmd=MMDAdapter,
               fa=FAAdapter, means=MeansAdapter)[kind]
    return cls(dec, **options)


def unused_calibration_trials(direction, used_pos) -> dict:
    """Per direction 0..7: calibration-half positions not in used_pos (sorted arrays)."""
    pool = chronological_halves(len(direction))[0]
    free = np.setdiff1d(pool, np.asarray(list(used_pos), int))
    return {k: free[direction[free] == k] for k in range(N_DIRS)}
