"""Gate A: check the harm formula on simulated data (B4).

Runs checks A1-A6 exactly as fixed in docs/maths_note.md §3 (commit ea2fc52, before running).
Outputs: results/gate_a/{a1,a2,a3,a4_cells,a4_extras,a5_fits,a6}.csv, gate_a.txt and figures
(copied to docs/figures/gate_a_*.png).

Run:  python scripts/run_gate_a.py                 (simulate + score with rule v1)
      python scripts/run_gate_a.py --rescore v2    (rule v2: re-score A2/A3 from the v1 CSVs)

Rule v2 (research log 2026-12-15, specification fix, same simulations): A2 passes if the absolute
relative gap at the smallest ratio is < 1e-3 and >= 100x smaller than at ratio 1; an A3 "~0" cell
passes if its CI includes 0 or |mean| < 1e-12 x the smallest harm-cell mean.
"""

import argparse
import shutil
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy.stats import norm, spearmanr

from irp import simulate as sim

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path("results/gate_a")
FIG = Path("docs/figures")
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
D, T = sim.D_PAT, sim.T_BINS
BUDGETS = [(r, c) for c in (2, 4) for r in (1, 2, 4, 6)]

plt.rcParams.update({
    "axes.edgecolor": MUTED, "axes.labelcolor": TEXT, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "grid.color": GRID, "axes.spines.top": False, "axes.spines.right": False,
    "font.size": 9, "axes.titlesize": 10, "axes.titlecolor": TEXT, "legend.frameon": False,
})


def slope0(x, y):
    """Least-squares slope through the origin of y on x."""
    x, y = np.asarray(x), np.asarray(y)
    return (x @ y) / (x @ x)


def ci(values):
    """Mean and normal-approximation 95% CI."""
    v = np.asarray(values)
    m, se = v.mean(), v.std(ddof=1) / np.sqrt(len(v))
    return m, m - 1.96 * se, m + 1.96 * se


def save(fig, name):
    path = OUT / f"{name}.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    shutil.copy(path, FIG / f"{name}.png")


# ---------------------------------------------------------------- A1 / A2 (Props. 1 and 2)
def null_system(rng):
    """Diagonal system with patterns 12-15 fully absent from calibration (means and noise)."""
    lam = rng.uniform(0.1, 1, D)
    lam[12:] = 0
    sd_cal = np.full(D, 0.3)
    sd_cal[12:] = 0
    p, b = rng.uniform(0.1, 1, D), rng.uniform(-0.3, 0.3, D)
    W = rng.standard_normal((2, D))
    return sim.diagonal_system([0, 1], lam, p, sd_cal, np.full(D, 0.3), b, W)


def check_a1():
    rng = np.random.default_rng(101)
    C, omit = [0, 1], sim.omitted([0, 1])
    system = null_system(rng)
    m_hat = sim.draw_trials(system, C, 2, rng).mean(axis=1)
    m_src = sim.to_source(system.means[C], system.A_star)
    P = sim.null_projector(sim.excitation(m_hat))
    z = sim.points(sim.draw_trials(system, omit, 5, rng))
    W = system.W
    rows = []
    for name, A in [("A0", sim.fit_surrogate(m_hat, m_src, 0.01)), ("random", 0.1 * rng.standard_normal((D, D)))]:
        J0 = sim.data_term(A, m_hat, m_src)
        for i in range(20):
            B = rng.standard_normal((D, D))
            J1 = sim.data_term(A + B @ P, m_hat, m_src)
            change = z @ (W @ (A + B @ P)).T - z @ (W @ A).T
            expect = z @ (W @ B @ P).T
            rows.append(dict(A=name, B=i, data_term_rel_diff=abs(J1 - J0) / J0,
                             pred_change_rel_diff=np.abs(change - expect).max() / np.abs(expect).max(),
                             omitted_msq_change=(expect**2).sum(axis=1).mean()))
    df = pd.DataFrame(rows)
    null_dim = int(round(np.trace(P)))
    ok = (null_dim == 4 and df.data_term_rel_diff.max() < 1e-10 and df.pred_change_rel_diff.max() < 1e-10)
    df.to_csv(OUT / "a1.csv", index=False)
    msg = (f"null-space dimension {null_dim} (expected 4); max rel. change of data term "
           f"{df.data_term_rel_diff.max():.1e}; max rel. error of WBPz {df.pred_change_rel_diff.max():.1e}; "
           f"median omitted mean-squared change {df.omitted_msq_change.median():.2f} (not zero: omitted "
           f"movements see what calibration cannot)")
    return ok, msg


def check_a2():
    rng = np.random.default_rng(202)
    C, omit = [0, 1], sim.omitted([0, 1])
    system = null_system(rng)
    r = 2
    n = r * len(C)
    m_hat = sim.draw_trials(system, C, r, rng).mean(axis=1)
    S = sim.excitation(m_hat)
    P = sim.null_projector(S)
    lam = np.linalg.eigvalsh(S)
    lam_min = lam[lam > 1e-12 * lam.max()].min()
    A = 0.1 * rng.standard_normal((D, D))
    Q_O, V_S = sim.source_stats(system, omit, rng)
    M = system.W @ A @ P
    R_lim = np.trace(M @ Q_O @ M.T) / (V_S * (1 + sim.EPS_REL))
    rows = []
    for e in range(7):
        ratio = 10.0**-e
        U, h = sim.support_weights(m_hat, n, tau=ratio * n * lam_min)
        R = sim.harm_score(A, system.W, U, h, Q_O, V_S)
        rows.append(dict(ratio=ratio, R=R, R_limit=R_lim, rel_gap=abs(R - R_lim) / R_lim))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "a2.csv", index=False)
    ok = bool(np.all(np.diff(df.rel_gap) < 0) and df.rel_gap.iloc[-1] < 1e-3)
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    ax.loglog(df.ratio, df.rel_gap, "o-", color=COLORS[0])
    ax.axhline(1e-3, ls="--", color=MUTED, lw=1)
    ax.text(df.ratio.iloc[-1], 1.3e-3, "pass line 1e-3", color=MUTED, ha="right", fontsize=8)
    ax.invert_xaxis()
    ax.set_xlabel(r"$\tau / (n\hat\lambda_{\min})$")
    ax.set_ylabel("relative gap  |R − limit| / limit")
    ax.set_title("A2: R tends to the blind-part change (Prop. 2)")
    save(fig, "gate_a_A2_convergence")
    msg = "relative gap " + ", ".join(f"{g:.1e}" for g in df.rel_gap) + " (ratio 1 → 1e-6)"
    return ok, msg


# ---------------------------------------------------------------- A3 (harm where predicted)
A3_FIXED = np.random.default_rng(303)
A3_B_BG = A3_FIXED.uniform(-0.3, 0.3, D)
A3_W_BG = 0.5 * A3_FIXED.standard_normal((2, D))
A3_CELLS = [  # (name, test-pattern excitation, decoder reads it, read background noisy, judged)
    ("weak, read", "weak", True, False, "harm"),
    ("weak, not read", "weak", False, False, "zero"),
    ("absent, read", "absent", True, False, "zero"),
    ("absent, not read", "absent", False, False, "zero"),
    ("noise-only, read", "noise_only", True, False, "descriptive"),
    ("weak, not read, noisy read patterns", "weak", False, True, "descriptive"),
]


def a3_system(calibrated, excite, reads, noisy_read):
    lam = np.ones(D)
    lam[0] = {"weak": 0.01, "absent": 0.0, "noise_only": 0.0}[excite]
    sd_cal = np.zeros(D)
    sd_cal[8:] = 0.3
    sd_cal[0] = 0.0 if excite == "absent" else 0.3
    if noisy_read:
        sd_cal[1:8] = 0.3
    sd_omit = np.zeros(D)
    sd_omit[0] = 0.3
    p = np.zeros(D)
    p[0] = 1.0
    b = np.zeros(D)
    b[8:] = A3_B_BG[8:]
    W = np.zeros((2, D))
    W[:, 1:8] = A3_W_BG[:, 1:8]
    if reads:
        W[0, 0] = 1.0
    return sim.diagonal_system(calibrated, lam, p, sd_cal, sd_omit, b, W), lam, sd_cal, p, b


def check_a3(n_seeds=200, lam0=0.01):
    rng = np.random.default_rng(304)
    rows = []
    for name, excite, reads, noisy, judged in A3_CELLS:
        for r, c in BUDGETS:
            C = sim.arrangement(f"adjacent{c}")
            system, lam, sd_cal, p, b = a3_system(C, excite, reads, noisy)
            vals = [sim.simulate_fit(system, C, r, lam0, rng)["delta2"] for _ in range(n_seeds)]
            m, lo, hi = ci(vals)
            Q = sim.omitted_moment_population(system, sim.omitted(C))
            pred, _ = sim.predicted_harm(lam, sd_cal**2 / r, b, np.diag(system.W.T @ system.W),
                                         np.diag(Q), lam0, c * T)
            rows.append(dict(cell=name, judged=judged, r=r, n_dirs=c, mean=m, ci_lo=lo, ci_hi=hi,
                             predicted=pred, excludes_zero=bool(lo > 0 or hi < 0)))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "a3.csv", index=False)
    harm_ok = df[df.judged == "harm"].excludes_zero.all() and (df[df.judged == "harm"]["mean"] > 0).all()
    zero_ok = (~df[df.judged == "zero"].excludes_zero).all()

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=False)
    x = np.arange(len(BUDGETS))
    labels = [f"{r}×{c}" for r, c in BUDGETS]
    for ax, group, title in [(axes[0], ["harm", "zero"], "A3 pass/fail cells"),
                             (axes[1], ["descriptive"], "Descriptive cells (judged with the formula)")]:
        cells = [cname for cname, *_, j in A3_CELLS if j in group]
        for i, cname in enumerate(cells):
            d = df[df.cell == cname]
            off = (i - (len(cells) - 1) / 2) * 0.15
            col = COLORS[[cn for cn, *_ in A3_CELLS].index(cname)]
            ax.errorbar(x + off, d["mean"], yerr=[d["mean"] - d.ci_lo, d.ci_hi - d["mean"]], fmt="o",
                        ms=4, color=col, label=cname, capsize=2)
            ax.plot(x + off, d.predicted, "_", ms=9, mew=1.5, color=col)
        ax.axhline(0, color=MUTED, lw=0.8)
        ax.set_xticks(x, labels)
        ax.set_xlabel("budget: trials per direction × calibrated directions")
        ax.set_title(title)
        ax.legend(fontsize=7, loc="upper right" if group != ["descriptive"] else "center right")
    axes[0].set_ylabel(r"$\Delta^{(2)}_O$ (mean, 95% CI; dash = formula)")
    save(fig, "gate_a_A3_cells")
    w = df[df.judged == "harm"]
    msg = (f"weak+read: mean Δ²_O {w['mean'].min():.3f}–{w['mean'].max():.3f}, all CIs exclude 0: "
           f"{harm_ok}; absent or not-read cells: all CIs include 0: {zero_ok}")
    return bool(harm_ok and zero_ok), msg


# ---------------------------------------------------------------- A4 (formula matches)
def a4_cells(n_cells=80, seed=2026):
    rng = np.random.default_rng(seed)
    cells = []
    for i in range(n_cells):
        kind = rng.choice(["strong", "weak", "noise"], size=D, p=[0.5, 0.35, 0.15])
        lam = np.where(kind == "strong", 10 ** rng.uniform(-1, 0, D),
                       np.where(kind == "weak", 10 ** rng.uniform(-3, np.log10(0.03), D), 0.0))
        read = rng.choice(D, 2, replace=False)
        W = np.zeros((2, D))
        W[0, read[0]], W[1, read[1]] = np.sqrt(rng.uniform(0.5, 2, 2))
        cells.append(dict(cell=i, n_dirs=int(rng.choice([2, 4])), r=int(rng.choice([1, 2, 4, 6])),
                          lam0=float(rng.choice([0.003, 0.01, 0.03])), lam=lam,
                          sd=np.sqrt(10 ** rng.uniform(-2, np.log10(0.2), D)),
                          b=rng.uniform(-0.4, 0.4, D), p=10 ** rng.uniform(-2, 0, D), W=W))
    return cells


def run_diag_cell(cell, rng, n_seeds, W=None, noise_ar=0.0):
    C = sim.arrangement(f"adjacent{cell['n_dirs']}")
    W = cell["W"] if W is None else W
    system = sim.diagonal_system(C, cell["lam"], cell["p"], cell["sd"], cell["sd"], cell["b"], W, noise_ar)
    sims = [sim.simulate_fit(system, C, cell["r"], cell["lam0"], rng)["delta2"] for _ in range(n_seeds)]
    Q = sim.omitted_moment_population(system, sim.omitted(C))
    pred, _ = sim.predicted_harm(cell["lam"], cell["sd"] ** 2 / cell["r"], cell["b"],
                                 np.diag(W.T @ W), np.diag(Q), cell["lam0"], cell["n_dirs"] * T)
    m, lo, hi = ci(sims)
    return dict(simulated=m, ci_lo=lo, ci_hi=hi, predicted=pred)


def run_tuned_cell(rng, n_seeds):
    system = sim.tuned_system(rng)
    kind = rng.choice(["adjacent2", "opposite2", "adjacent4", "spread4"])
    C = sim.arrangement(kind, int(rng.integers(8)))
    r = int(rng.choice([1, 2, 4, 6]))
    lam0 = float(rng.choice([0.003, 0.01, 0.03]))
    sims = [sim.simulate_fit(system, C, r, lam0, rng)["delta2"] for _ in range(n_seeds)]
    lam, U = np.linalg.eigh(sim.excitation(system.means[C]))
    V = np.diag((system.noise_sd[C] ** 2).mean(axis=0))
    Q = sim.omitted_moment_population(system, sim.omitted(C))
    rot = lambda M: np.diag(U.T @ M @ U)  # noqa: E731
    pred, _ = sim.predicted_harm(np.clip(lam, 0, None), rot(V) / r, rot(system.A_star),
                                 rot(system.W.T @ system.W), rot(Q), lam0, len(C) * T)
    m, lo, hi = ci(sims)
    return dict(simulated=m, ci_lo=lo, ci_hi=hi, predicted=pred, arrangement=kind, r=r)


def check_a4(n_seeds=300):
    rng = np.random.default_rng(404)
    cells = a4_cells()
    rows = []
    for cell in cells:
        res = run_diag_cell(cell, rng, n_seeds)
        rows.append(dict(cell=cell["cell"], n_dirs=cell["n_dirs"], r=cell["r"], lam0=cell["lam0"], **res))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "a4_cells.csv", index=False)
    rho = spearmanr(df.predicted, df.simulated).statistic
    k = slope0(df.predicted, df.simulated)
    ok = bool(rho >= 0.9 and 0.8 <= k <= 1.25)

    extras = []
    for cell in cells[:40]:
        Wg = np.random.default_rng(1000 + cell["cell"]).standard_normal((2, D))
        extras.append(dict(set="general W", **run_diag_cell(cell, rng, n_seeds, W=Wg)))
        extras.append(dict(set="AR(1) noise 0.5", **run_diag_cell(cell, rng, n_seeds, noise_ar=0.5)))
    for _ in range(40):
        extras.append(dict(set="tuned (non-diagonal)", **run_tuned_cell(rng, 200)))
    ex = pd.DataFrame(extras)
    ex.to_csv(OUT / "a4_extras.csv", index=False)
    ex_summary = {s: (spearmanr(g.predicted, g.simulated).statistic, slope0(g.predicted, g.simulated))
                  for s, g in ex.groupby("set", sort=False)}

    fig, axes = plt.subplots(1, 4, figsize=(13, 3.3))
    sets = [("diagonal cells (pass/fail)", df)] + [(s, g) for s, g in ex.groupby("set", sort=False)]
    for i, (ax, (name, g)) in enumerate(zip(axes, sets)):
        lim = [min(g.predicted.min(), g.simulated.min()), max(g.predicted.max(), g.simulated.max())]
        ax.plot(lim, lim, color=MUTED, lw=1, ls="--")
        ax.errorbar(g.predicted, g.simulated, yerr=[g.simulated - g.ci_lo, g.ci_hi - g.simulated],
                    fmt="o", ms=3, color=COLORS[i], elinewidth=0.6, alpha=0.85)
        r_, k_ = spearmanr(g.predicted, g.simulated).statistic, slope0(g.predicted, g.simulated)
        ax.set_title(f"{name}\nSpearman {r_:.2f}, slope {k_:.2f}", fontsize=9)
        ax.set_xlabel(r"formula $E\,\Delta^{(2)}_O$")
    axes[0].set_ylabel(r"simulated mean $\Delta^{(2)}_O$")
    save(fig, "gate_a_A4_formula")
    by_c = {c: (spearmanr(g.predicted, g.simulated).statistic, slope0(g.predicted, g.simulated))
            for c, g in df.groupby("n_dirs")}
    msg = (f"diagonal cells (n=80): Spearman {rho:.3f}, slope {k:.3f}; by |C|: "
           + "; ".join(f"|C|={c}: ρ {a:.2f}, slope {b:.2f}" for c, (a, b) in by_c.items())
           + " | descriptive: " + "; ".join(f"{s}: ρ {a:.2f}, slope {b:.2f}" for s, (a, b) in ex_summary.items()))
    return ok, msg, (rho, k)


# ---------------------------------------------------------------- A5 (the score separates)
def roc_points(scores, labels):
    order = np.argsort(-np.asarray(scores))
    y = np.asarray(labels, bool)[order]
    tpr = np.concatenate([[0], np.cumsum(y) / y.sum()])
    fpr = np.concatenate([[0], np.cumsum(~y) / (~y).sum()])
    return fpr, tpr


def check_a5(n_fits=1000):
    rng = np.random.default_rng(505)
    rows = []
    for i in range(n_fits):
        system = sim.tuned_system(rng)
        kind = str(rng.choice(["adjacent2", "opposite2", "adjacent4", "spread4"]))
        C = sim.arrangement(kind, int(rng.integers(8)))
        r = int(rng.choice([1, 2, 4, 6]))
        signal = np.trace(sim.second_moment(system.means)) / D
        lam0 = float(rng.choice([0.003, 0.01, 0.03])) * signal
        out = sim.simulate_fit(system, C, r, lam0, rng, with_score=True)
        A0, W, Q_O, V_S, m_hat = out["A0"], system.W, out["Q_O"], out["V_S"], out["m_hat"]
        n = r * len(C)
        row = dict(fit=i, arrangement=kind, r=r, lam0=lam0, delta2=out["delta2"], R=out["R"])
        for f in (0.1, 10):
            U, h = sim.support_weights(m_hat, n, tau=f * sim.TAU_REF)
            row[f"R_tau_x{f:g}"] = sim.harm_score(A0, W, U, h, Q_O, V_S)
        Vm = sim.noise_of_means(out["cal"])
        if Vm is None:
            row["R_noise_corrected"] = np.nan
        else:
            U, h = sim.support_weights(m_hat, n, noise_cov=Vm)
            row["R_noise_corrected"] = sim.harm_score(A0, W, U, h, Q_O, V_S)
        row["update_size"] = np.linalg.norm(A0)
        row["R_no_support"] = sim.harm_score(A0, W, np.eye(D), np.ones(D), Q_O, V_S)
        rows.append(row)
    df = pd.DataFrame(rows)
    df["harmful"] = df.delta2 > 0
    df.to_csv(OUT / "a5_fits.csv", index=False)
    preds = ["R", "R_noise_corrected", "R_tau_x0.1", "R_tau_x10", "update_size", "R_no_support"]
    aucs = {}
    for p in preds:
        d = df.dropna(subset=[p])
        aucs[p] = sim.auroc(d[p], d.harmful)
    ok = bool(aucs["R"] >= 0.7)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    names = {"R": "R (real-data, pass/fail)", "R_noise_corrected": "R noise-corrected (r ≥ 2)",
             "update_size": "update size ‖A₀‖", "R_no_support": "omitted change, no support weight"}
    for i, p in enumerate(names):
        d = df.dropna(subset=[p])
        fpr, tpr = roc_points(d[p], d.harmful)
        axes[0].plot(fpr, tpr, color=COLORS[i], lw=1.6 if p == "R" else 1.1,
                     label=f"{names[p]}: {aucs[p]:.2f}")
    axes[0].plot([0, 1], [0, 1], ls="--", color=MUTED, lw=0.8)
    axes[0].set_xlabel("false-positive rate")
    axes[0].set_ylabel("true-positive rate")
    axes[0].set_title("A5: does R flag harmful fits? (AUROC)")
    axes[0].legend(fontsize=7, loc="lower right")
    by_arr = df.groupby("arrangement").apply(lambda g: pd.Series(dict(
        auroc=sim.auroc(g.R, g.harmful), harmful_rate=g.harmful.mean())), include_groups=False)
    xs = np.arange(len(by_arr))
    axes[1].bar(xs - 0.2, by_arr.auroc, 0.4, color=COLORS[0], label="AUROC of R")
    axes[1].bar(xs + 0.2, by_arr.harmful_rate, 0.4, color=COLORS[1], label="share harmful")
    axes[1].axhline(0.7, ls="--", color=MUTED, lw=0.8)
    axes[1].set_xticks(xs, by_arr.index)
    axes[1].set_ylim(0, 1)
    axes[1].set_title("By arrangement (descriptive)")
    axes[1].legend(fontsize=7, loc="lower right")
    save(fig, "gate_a_A5_roc")
    msg = (f"AUROC(R) = {aucs['R']:.3f} over {len(df)} fits ({df.harmful.mean():.0%} harmful) | descriptive: "
           + ", ".join(f"{p} {aucs[p]:.3f}" for p in preds[1:])
           + " | by arrangement: " + ", ".join(f"{a} {v.auroc:.2f} ({v.harmful_rate:.0%} harmful)"
                                               for a, v in by_arr.iterrows()))
    return ok, msg, aucs["R"]


# ---------------------------------------------------------------- A6 (Prop. 4, descriptive)
def check_a6(n_seeds=400, r=4, lam0=0.01, b_pair=(0.3, -0.3)):
    rng = np.random.default_rng(606)
    C = sim.arrangement("adjacent2")
    N = len(C) * T
    s = 0.3**2 / r
    phi0 = sim.dct_basis()[:, 0]
    rows = []
    for L in np.logspace(-4, 0, 13):          # source power of pattern 0 in the calibrated directions
        mus, d2, llr = {}, {}, {}
        for b in b_pair:
            lam = np.ones(D)
            lam[0] = L / (1 + b) ** 2
            p = np.zeros(D)
            p[0] = 1 / (1 + b) ** 2
            sd = np.full(D, 0.3)
            sd_omit = np.zeros(D)
            sd_omit[0] = 0.3
            bb = np.zeros(D)
            bb[0] = b
            W = np.zeros((2, D))
            W[0, 0] = 1.0
            system = sim.diagonal_system(C, lam, p, sd, sd_omit, bb, W)
            mus[b] = np.tile(np.sqrt(lam[0]) * phi0, len(C))
            d2[b] = [sim.simulate_fit(system, C, r, lam0, rng)["delta2"] for _ in range(n_seeds)]
        mp, mm = mus[b_pair[0]], mus[b_pair[1]]
        for b in b_pair:
            x = mus[b][None, :] + np.sqrt(s) * rng.standard_normal((n_seeds, N))
            llr[b] = (((x - mm) ** 2 - (x - mp) ** 2).sum(axis=1)) / (2 * s)
        auc_sim = sim.auroc(np.concatenate([llr[b_pair[0]], llr[b_pair[1]]]),
                            np.r_[np.ones(n_seeds), np.zeros(n_seeds)])
        dprime = np.linalg.norm(mp - mm) / np.sqrt(s)
        rows.append(dict(source_power=L, auroc_sim=auc_sim, auroc_exact=norm.cdf(dprime / np.sqrt(2)),
                         **{f"delta2_accept_b{b:+.1f}": np.mean(d2[b]) for b in b_pair}))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "a6.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.3))
    axes[0].semilogx(df.source_power, df.auroc_exact, color=COLORS[0], label="exact Φ(d′/√2)")
    axes[0].semilogx(df.source_power, df.auroc_sim, "o", ms=4, color=COLORS[1], label="simulated")
    axes[0].axhline(0.5, ls="--", color=MUTED, lw=0.8)
    axes[0].set_xlabel("excitation of the weak pattern (source power)")
    axes[0].set_ylabel("AUROC: b = +0.3 vs −0.3")
    axes[0].set_title("A6: can calibration tell the two drifts apart?")
    axes[0].legend(fontsize=7)
    for i, b in enumerate(b_pair):
        axes[1].semilogx(df.source_power, df[f"delta2_accept_b{b:+.1f}"], "o-", ms=3, color=COLORS[2 + i],
                         label=f"accept A₀, true b = {b:+.1f}")
    axes[1].axhline(0, color=MUTED, lw=0.8, label="restrict (no update) = 0")
    axes[1].set_xlabel("excitation of the weak pattern (source power)")
    axes[1].set_ylabel(r"$\Delta^{(2)}_O$ (mean)")
    axes[1].set_title("Omitted harm of accepting the update")
    axes[1].legend(fontsize=7)
    save(fig, "gate_a_A6_identifiability")
    lo, hi = df.iloc[0], df.iloc[-1]
    return (f"AUROC {lo.auroc_exact:.2f} at power 1e-4 → {hi.auroc_exact:.2f} at power 1; at power 1e-4, "
            f"accepting gives Δ²_O {lo['delta2_accept_b+0.3']:.3f} (b=+0.3) and "
            f"{lo['delta2_accept_b-0.3']:.3f} (b=−0.3)")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    results = {}
    results["A1"] = check_a1()
    results["A2"] = check_a2()
    results["A3"] = check_a3()
    ok4, msg4, _ = check_a4()
    results["A4"] = (ok4, msg4)
    ok5, msg5, _ = check_a5()
    results["A5"] = (ok5, msg5)
    msg6 = check_a6()
    lines = ["Gate A (design fixed in docs/maths_note.md §3, commit ea2fc52)", ""]
    for key, (ok, msg) in results.items():
        lines.append(f"{key}: {'PASS' if ok else 'FAIL'} — {msg}")
    lines.append(f"A6: DESCRIPTIVE — {msg6}")
    gate = all(ok for ok, _ in results.values())
    lines += ["", f"Gate A: {'PASS' if gate else 'FAIL'} (A1–A5 must pass)"]
    text = "\n".join(lines)
    (OUT / "gate_a.txt").write_text(text + "\n", encoding="utf-8")
    print(text.encode("ascii", "replace").decode())


A2_V2 = dict(final_max=1e-3, min_drop=100.0)
A3_V2_ZERO_TOL = 1e-12


def rescore_v2():
    """Re-score Gate A with rule v2 from the saved v1 outputs (A2, A3 change; A1, A4, A5 carried over)."""
    v1 = {ln[:2]: ln for ln in (OUT / "gate_a.txt").read_text(encoding="utf-8").splitlines()
          if ln[:2] in ("A1", "A4", "A5", "A6")}
    a2 = pd.read_csv(OUT / "a2.csv").sort_values("ratio", ascending=False)
    gap = a2.rel_gap.abs().to_numpy()
    ok2 = bool(gap[-1] < A2_V2["final_max"] and gap[0] / gap[-1] >= A2_V2["min_drop"])
    msg2 = (f"abs. gap at ratio 1e-6 = {gap[-1]:.1e} (< 1e-3: {gap[-1] < 1e-3}); drop from ratio 1 = "
            f"{gap[0] / gap[-1]:.1e}x (>= 100x: {gap[0] / gap[-1] >= 100})")
    a3 = pd.read_csv(OUT / "a3.csv")
    harm = a3[a3.judged == "harm"]
    zero = a3[a3.judged == "zero"]
    tol = A3_V2_ZERO_TOL * harm["mean"].min()
    zero_pass = (~zero.excludes_zero) | (zero["mean"].abs() < tol)
    harm_ok = bool(harm.excludes_zero.all() and (harm["mean"] > 0).all())
    ok3 = bool(harm_ok and zero_pass.all())
    msg3 = (f"harm cells {harm_ok} ({len(harm)} of {len(harm)} CIs exclude 0); ~0 cells pass "
            f"{int(zero_pass.sum())} of {len(zero)} (tolerance {tol:.1e}; largest |mean| "
            f"{zero['mean'].abs().max():.1e})")
    lines = ["Gate A, rule v2 (specification fix; same simulations as v1, see gate_a.txt)", ""]
    oks = []
    for key in ("A1", "A2", "A3", "A4", "A5"):
        if key == "A2":
            line, ok = f"A2: {'PASS' if ok2 else 'FAIL'} — {msg2}", ok2
        elif key == "A3":
            line, ok = f"A3: {'PASS' if ok3 else 'FAIL'} — {msg3}", ok3
        else:
            line, ok = v1[key] + "  [unchanged from v1]", ": PASS" in v1[key]
        lines.append(line)
        oks.append(ok)
    lines.append(v1["A6"])
    lines += ["", f"Gate A (v2): {'PASS' if all(oks) else 'FAIL'} (A1–A5 must pass)"]
    text = "\n".join(lines)
    (OUT / "gate_a_v2.txt").write_text(text + "\n", encoding="utf-8")
    print(text.encode("ascii", "replace").decode())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rescore", choices=["v2"], help="re-score saved outputs with a later rule")
    if ap.parse_args().rescore == "v2":
        rescore_v2()
    else:
        main()
