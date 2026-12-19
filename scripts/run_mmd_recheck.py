"""Plan 13 part 2b: MMD re-check of the B4 simulator (CLAUDE.md plan 13).
Rule: research log 2026-12-19, "adapters.py part 2: rules" (b), written before simulating.

Re-runs Gate A's A3, A4 (80 diagonal cells) and A5 with the MMD-fitted adapter A0_MMD
(irp.adapters.fit_mmd, λ0 = 1e-3 frozen) in place of the closed-form surrogate, and scores them with the
Gate A v2 thresholds. Cells, budgets and seed counts are Gate A's (imported from run_gate_a.py, not copied).
On every calibration draw the surrogate is refitted too (matched reference).

    python scripts/run_mmd_recheck.py --workers N          (full run)
    python scripts/run_mmd_recheck.py --tiny --workers N   (2 seeds, 20 A5 fits; own folder, no docs figure)

Memory-safe: one numpy/BLAS thread per worker (OMP/MKL/OPENBLAS_NUM_THREADS = 1, set before the pool starts
and inherited by the spawned workers); workers get only small indices and build their own simulated data
from fixed per-fit seeds, so results do not depend on the number of workers. Batches run in the order
A5, A3, A4; each is saved to batches/ as soon as it finishes and skipped on a re-run.

Outputs in results/mmd_recheck/ (tiny: results/mmd_recheck_tiny_w<N>/): batches/{a5,a3,a4}.csv (raw fits),
a3.csv, a4_cells.csv, a5_fits.csv, recheck.txt, config.json, memory.json, mmd_recheck.png
(full run only: copied to docs/figures/).
"""
import argparse
import importlib.util
import json
import multiprocessing as mp
import os
import subprocess
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from irp import adapters as ad, score, simulate as sim
from irp.paths import REPO_ROOT, load_paths

spec = importlib.util.spec_from_file_location("run_gate_a", Path(__file__).with_name("run_gate_a.py"))
ga = importlib.util.module_from_spec(spec)
sys.modules["run_gate_a"] = ga
spec.loader.exec_module(ga)

LAMBDA0_MMD = 1e-3
N_SRC_TRIALS = sim.N_SOURCE_PER_DIR
N_SRC_POINTS = ad.N_SRC_PER_DIR
SEEDS = dict(A3=200, A4=300)          # Gate A seed counts
N_A5 = 1000
TINY = dict(A3=2, A4=2, A5=20)
THREAD_VARS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")
PROGRESS_EVERY = 500
A3_LAM0 = 0.01                        # Gate A's surrogate penalty in A3
GATE_A_V2 = dict(A3="PASS", A4_spearman=0.993, A4_slope=0.955, A5_auroc=0.804)
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
SUR, MMD = "#6b6b6b", "#f47230"


EXTRA_SEED = 99                       # mmd-cause control: tag of the independent extra-source generator


def both_fits(system, C, r, lam0_sur, rng, with_score=False, src_mult=1, extra_rng=None, with_ma=False):
    """One calibration draw; surrogate and MMD fits; Δ²_O for both (and R for both if with_score).
    src_mult > 1 (mmd-cause control): the MMD source sample gets (src_mult − 1) × more trials and points per
    direction from `extra_rng`; `rng` is used exactly as with src_mult = 1, so every other draw is unchanged.
    with_ma (score.py part 1): also R_MA for both fits and the no-adaptation error, from the same source draw
    as R (drawn after the fits, so all earlier draws are unchanged)."""
    omit = sim.omitted(C)
    cal = sim.draw_trials(system, C, r, rng)
    m_hat = cal.mean(axis=1)
    A_sur = sim.fit_surrogate(m_hat, sim.to_source(system.means[C], system.A_star), lam0_sur)
    src = sim.to_source(sim.draw_trials(system, C, N_SRC_TRIALS, rng), system.A_star)
    Y = np.concatenate([sim.points(src[i])[rng.choice(N_SRC_TRIALS * sim.T_BINS, N_SRC_POINTS, replace=False)]
                        for i in range(len(C))])
    if src_mult > 1:
        k = src_mult - 1
        ext = sim.to_source(sim.draw_trials(system, C, k * N_SRC_TRIALS, extra_rng), system.A_star)
        Y = np.concatenate([Y] + [sim.points(ext[i])[extra_rng.choice(k * N_SRC_TRIALS * sim.T_BINS,
                                                                      k * N_SRC_POINTS, replace=False)]
                                  for i in range(len(C))])
    A_mmd, _, info = ad.fit_mmd(sim.points(cal), Y, LAMBDA0_MMD)
    Q = sim.omitted_moment_population(system, omit)
    out = dict(d_sur=sim.harm_sq(A_sur, system, Q), d_mmd=sim.harm_sq(A_mmd, system, Q), converged=info["success"],
               norm_mmd=float(np.linalg.norm(A_mmd)), norm_sur=float(np.linalg.norm(A_sur)))
    if with_score or with_ma:
        Q_O, V_S, F = sim.source_stats(system, omit, rng, return_points=True)
        U, h = sim.support_weights(m_hat, r * len(C))
        out.update(R_sur=sim.harm_score(A_sur, system.W, U, h, Q_O, V_S),
                   R_mmd=sim.harm_score(A_mmd, system.W, U, h, Q_O, V_S))
        if with_ma:
            W, eye = system.W, np.eye(system.d)
            out.update({f"Rma_{m}": score.r_ma(F, F @ (W @ (eye + A)).T, F @ W.T, U, h, V_S)
                        for m, A in (("sur", A_sur), ("mmd", A_mmd))},
                       noadapt=float(np.trace(W @ system.A_star @ Q @ system.A_star.T @ W.T)))
    return out


def a3_job(args):
    ci_, bi, seed = args
    name, excite, reads, noisy, judged = ga.A3_CELLS[ci_]
    r, c = ga.BUDGETS[bi]
    C = sim.arrangement(f"adjacent{c}")
    system = ga.a3_system(C, excite, reads, noisy)[0]
    return dict(cell=name, judged=judged, r=r, n_dirs=c, seed=seed,
                **both_fits(system, C, r, A3_LAM0, np.random.default_rng([3, ci_, bi, seed])))


_A4_CELLS = []


def a4_cell(i):
    """A4 cell i, rebuilt inside the worker (a4_cells() is deterministic, generator seed 2026)."""
    if not _A4_CELLS:
        _A4_CELLS.extend(ga.a4_cells())
    return _A4_CELLS[i]


def a4_job(args):
    i, seed, mult = (*args, 1) if len(args) == 2 else args
    cell = a4_cell(i)
    C = sim.arrangement(f"adjacent{cell['n_dirs']}")
    system = sim.diagonal_system(C, cell["lam"], cell["p"], cell["sd"], cell["sd"], cell["b"], cell["W"])
    extra = np.random.default_rng([4, cell["cell"], seed, EXTRA_SEED]) if mult > 1 else None
    row = dict(cell=cell["cell"], seed=seed, **both_fits(system, C, cell["r"], cell["lam0"],
                                                         np.random.default_rng([4, cell["cell"], seed]),
                                                         src_mult=mult, extra_rng=extra))
    return row if mult == 1 else dict(row, src_mult=mult)


def a5_job(args):
    i, mult = (args, 1) if np.ndim(args) == 0 else args
    rng = np.random.default_rng([5, i])
    extra = np.random.default_rng([5, i, EXTRA_SEED]) if mult > 1 else None
    system = sim.tuned_system(rng)
    kind = str(rng.choice(["adjacent2", "opposite2", "adjacent4", "spread4"]))
    C = sim.arrangement(kind, int(rng.integers(8)))
    r = int(rng.choice([1, 2, 4, 6]))
    lam0 = float(rng.choice([0.003, 0.01, 0.03])) * np.trace(sim.second_moment(system.means)) / sim.D_PAT
    row = dict(fit=i, arrangement=kind, r=r, lam0=lam0,
               **both_fits(system, C, r, lam0, rng, with_score=True, src_mult=mult, extra_rng=extra))
    return row if mult == 1 else dict(row, src_mult=mult)


JOBS = dict(A5=a5_job, A3=a3_job, A4=a4_job)
_BLAS_THREADS = []


def peak_mb() -> dict:
    """Peak working set and peak committed memory of this process, in MB (Windows: K32GetProcessMemoryInfo)."""
    if sys.platform != "win32":
        import resource
        return dict(peak_ws=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, peak_commit=np.nan)
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                           "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                           "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    c = Counters()
    c.cb = ctypes.sizeof(c)
    k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return dict(peak_ws=c.PeakWorkingSetSize / 2**20, peak_commit=c.PeakPagefileUsage / 2**20)


def blas_threads() -> int:
    """Largest thread count of any BLAS/OpenMP pool loaded in this process (threadpoolctl)."""
    if not _BLAS_THREADS:
        from threadpoolctl import threadpool_info
        _BLAS_THREADS.append(max([p["num_threads"] for p in threadpool_info()] or [1]))
    return _BLAS_THREADS[0]


def run_job(task):
    """Worker entry: (batch, small args) -> (row, pid, memory, BLAS threads)."""
    name, args = task
    return JOBS[name](args), os.getpid(), peak_mb(), blas_threads()


def batch_args(name, seeds, n_a5):
    if name == "A5":
        return list(range(n_a5))
    if name == "A3":
        return [(ci_, bi, s) for ci_ in range(len(ga.A3_CELLS)) for bi in range(len(ga.BUDGETS))
                for s in range(seeds["A3"])]
    return [(i, s) for i in range(len(ga.a4_cells())) for s in range(seeds["A4"])]


def run_batch(name, args, pool, path, workers, memory):
    """Run one batch unless it is already saved; save it as soon as it finishes; return the saved table."""
    if path.exists():
        print(f"{name}: already saved ({path.name}), skipped", flush=True)
        return pd.read_csv(path)
    rows, t0 = [], time.time()
    chunk = max(1, min(25, len(args) // (4 * workers)))
    for i, (row, pid, mem, thr) in enumerate(pool.imap(run_job, [(name, a) for a in args], chunksize=chunk), 1):
        rows.append(row)
        old = memory.get(pid, dict(peak_ws=0, peak_commit=0))
        memory[pid] = dict(peak_ws=max(old["peak_ws"], mem["peak_ws"]),
                           peak_commit=max(old["peak_commit"], mem["peak_commit"]), blas_threads=thr)
        if i % PROGRESS_EVERY == 0 or i == len(args):
            print(f"{name}: {i}/{len(args)} fits, {time.time() - t0:.0f} s", flush=True)
    tmp = path.with_suffix(".tmp")
    pd.DataFrame(rows).to_csv(tmp, index=False)
    tmp.replace(path)                                  # a half-written file never looks finished
    return pd.read_csv(path)


def a4_predictions(cells) -> pd.DataFrame:
    """Fixed §5.4 formula for each A4 diagonal cell (as Gate A)."""
    rows = []
    for cell in cells:
        C = sim.arrangement(f"adjacent{cell['n_dirs']}")
        system = sim.diagonal_system(C, cell["lam"], cell["p"], cell["sd"], cell["sd"], cell["b"], cell["W"])
        Q = sim.omitted_moment_population(system, sim.omitted(C))
        rows.append(dict(cell=cell["cell"], n_dirs=cell["n_dirs"], r=cell["r"], lam0=cell["lam0"],
                         predicted=sim.predicted_harm(cell["lam"], cell["sd"] ** 2 / cell["r"], cell["b"],
                                                      np.diag(cell["W"].T @ cell["W"]), np.diag(Q), cell["lam0"],
                                                      cell["n_dirs"] * sim.T_BINS)[0]))
    return pd.DataFrame(rows)


def a4_table(a4, cells) -> pd.DataFrame:
    """Per A4 cell: formula prediction and simulated mean Δ²_O (MMD and surrogate)."""
    g = a4.groupby("cell").agg(sim_mmd=("d_mmd", "mean"), sim_sur=("d_sur", "mean"),
                               converged=("converged", "mean")).reset_index()
    return a4_predictions(cells).merge(g, on="cell")


def rho_slope(predicted, simulated) -> tuple:
    """A4 statistics: Spearman ρ and least-squares slope through the origin."""
    return spearmanr(predicted, simulated).statistic, ga.slope0(predicted, simulated)


def a4_passes(rho, slope) -> bool:
    """Gate A v2 A4 threshold."""
    return bool(rho >= 0.9 and 0.8 <= slope <= 1.25)


def a3_score(df, col):
    """Gate A v2 A3 scoring of one fit method."""
    rows = []
    for (cell, judged, r, c), g in df.groupby(["cell", "judged", "r", "n_dirs"], sort=False):
        m, lo, hi = ga.ci(g[col])
        rows.append(dict(cell=cell, judged=judged, r=r, n_dirs=c, mean=m, ci_lo=lo, ci_hi=hi,
                         excludes_zero=bool(lo > 0 or hi < 0)))
    s = pd.DataFrame(rows)
    harm, zero = s[s.judged == "harm"], s[s.judged == "zero"]
    tol = ga.A3_V2_ZERO_TOL * harm["mean"].min()
    zero_pass = (~zero.excludes_zero) | (zero["mean"].abs() < tol)
    harm_pass = harm.excludes_zero & (harm["mean"] > 0)
    s["passes"] = pd.concat([harm_pass, zero_pass])
    ok = bool(harm_pass.all() and zero_pass.all())
    return s, ok, int(harm_pass.sum()), len(harm), int(zero_pass.sum()), len(zero)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1, help="worker processes (results do not depend on it)")
    ap.add_argument("--tiny", action="store_true", help="2 seeds and 20 A5 fits, in its own folder")
    ap.add_argument("--out", type=Path, help="output folder (default results/mmd_recheck[_tiny_w<N>])")
    opt = ap.parse_args()
    seeds = dict(A3=TINY["A3"], A4=TINY["A4"]) if opt.tiny else dict(SEEDS)
    n_a5 = TINY["A5"] if opt.tiny else N_A5
    out = opt.out or load_paths()["results_root"] / ("mmd_recheck" + (f"_tiny_w{opt.workers}" if opt.tiny else ""))
    (out / "batches").mkdir(parents=True, exist_ok=True)
    cells = ga.a4_cells()

    for v in THREAD_VARS:                              # inherited by the spawned workers before numpy loads
        os.environ[v] = "1"
    memory, t0 = {}, time.time()
    with mp.get_context("spawn").Pool(opt.workers) as pool:
        a5, a3, a4 = (run_batch(b, batch_args(b, seeds, n_a5), pool, out / "batches" / f"{b.lower()}.csv",
                                opt.workers, memory) for b in ("A5", "A3", "A4"))
    if memory:
        (out / "memory.json").write_text(json.dumps(dict(
            workers=opt.workers, seconds=round(time.time() - t0, 1), main_peak=peak_mb(),
            per_worker={str(k): v for k, v in memory.items()}), indent=2), encoding="utf-8")
    print(f"fits: A3 {len(a3)}, A4 {len(a4)}, A5 {len(a5)}", flush=True)

    # A3
    a3_res = {}
    tables = []
    for meth, col in [("mmd", "d_mmd"), ("surrogate", "d_sur")]:
        s, ok, hp, hn, zp, zn = a3_score(a3, col)
        a3_res[meth] = (ok, hp, hn, zp, zn)
        tables.append(s.assign(method=meth))
    a3_tab = pd.concat(tables)
    pred = {}
    for name, excite, reads, noisy, judged in ga.A3_CELLS:
        for r, c in ga.BUDGETS:
            C = sim.arrangement(f"adjacent{c}")
            system, lam, sd_cal, p, b = ga.a3_system(C, excite, reads, noisy)
            Q = sim.omitted_moment_population(system, sim.omitted(C))
            pred[(name, r, c)] = sim.predicted_harm(lam, sd_cal**2 / r, b, np.diag(system.W.T @ system.W),
                                                    np.diag(Q), A3_LAM0, c * sim.T_BINS)[0]
    a3_tab["predicted"] = [pred[(n, r, c)] for n, r, c in zip(a3_tab.cell, a3_tab.r, a3_tab.n_dirs)]
    a3_tab.to_csv(out / "a3.csv", index=False)

    # A4
    a4c = a4_table(a4, cells)
    a4c.to_csv(out / "a4_cells.csv", index=False)
    a4_res = {m: rho_slope(a4c.predicted, a4c[col]) for m, col in [("mmd", "sim_mmd"), ("surrogate", "sim_sur")]}
    a4_ok = {m: a4_passes(*v) for m, v in a4_res.items()}

    # A5
    a5["harmful_mmd"], a5["harmful_sur"] = a5.d_mmd > 0, a5.d_sur > 0
    a5.to_csv(out / "a5_fits.csv", index=False)
    a5_res = {"mmd": sim.auroc(a5.R_mmd, a5.harmful_mmd), "surrogate": sim.auroc(a5.R_sur, a5.harmful_sur)}
    a5_ok = {m: bool(v >= 0.7) for m, v in a5_res.items()}

    holds = bool(a3_res["mmd"][0] and a4_ok["mmd"] and a5_ok["mmd"])
    conv = pd.concat([a3.converged, a4.converged, a5.converged]).mean()
    by_cell = a3_tab[a3_tab.method == "mmd"].groupby(["cell", "judged"]).agg(
        mean_min=("mean", "min"), mean_max=("mean", "max"), passes=("passes", "sum"), n=("passes", "size"))
    def pf(ok):
        return "PASS" if ok else "FAIL"

    table = dict(
        A3=[GATE_A_V2["A3"]] + [f"{pf(a3_res[m][0])} (harm {a3_res[m][1]}/{a3_res[m][2]}, "
                                f"≈0 {a3_res[m][3]}/{a3_res[m][4]})" for m in ("surrogate", "mmd")],
        A4=[f"ρ {GATE_A_V2['A4_spearman']:.3f}, slope {GATE_A_V2['A4_slope']:.3f}"]
        + [f"{pf(a4_ok[m])} (ρ {a4_res[m][0]:.3f}, slope {a4_res[m][1]:.3f})" for m in ("surrogate", "mmd")],
        A5=[f"AUROC {GATE_A_V2['A5_auroc']:.3f}"]
        + [f"{pf(a5_ok[m])} (AUROC {a5_res[m]:.3f})" for m in ("surrogate", "mmd")])
    lines = [
        "MMD re-check of the B4 simulator (rule: research log 2026-12-19, part 2 b; Gate A v2 thresholds).",
        f"MMD λ0 = {LAMBDA0_MMD:g} (frozen); seeds: A3 {seeds['A3']}, A4 {seeds['A4']} per cell, A5 {n_a5} fits; "
        f"MMD optimiser converged in {conv:.1%} of fits.", "",
        f"{'check':<6}{'Gate A v2 (surrogate)':<26}{'surrogate, same draws':<36}{'MMD':<36}"]
    lines += [f"{k:<6}{v[0]:<26}{v[1]:<36}{v[2]:<36}" for k, v in table.items()]
    lines += [
        "",
        f"A5 share harmful: surrogate {a5.harmful_sur.mean():.0%}, MMD {a5.harmful_mmd.mean():.0%}; "
        f"‖A0‖_F median surrogate {a5.norm_sur.median():.2f}, MMD {a5.norm_mmd.median():.2f}",
        "A4 by |C| (MMD): " + "; ".join(
            f"|C|={c}: ρ {spearmanr(h.predicted, h.sim_mmd).statistic:.2f}, slope {ga.slope0(h.predicted, h.sim_mmd):.2f}"
            for c, h in a4c.groupby("n_dirs")),
        "A3 per cell (MMD; mean Δ²_O range over budgets, cells passing):", by_cell.to_string(), "",
        f"VERDICT: the surrogate's Prop. 3 conclusions {'HOLD' if holds else 'do NOT hold'} for D(A) "
        f"(A3 {'PASS' if a3_res['mmd'][0] else 'FAIL'}, A4 {'PASS' if a4_ok['mmd'] else 'FAIL'}, "
        f"A5 {'PASS' if a5_ok['mmd'] else 'FAIL'})"]
    text = "\n".join(lines)
    print("\n" + text)
    (out / "recheck.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, lambda0_mmd=LAMBDA0_MMD, seeds=seeds, n_a5=n_a5, n_src_trials=N_SRC_TRIALS,
        n_src_points_per_dir=N_SRC_POINTS, a3=dict(zip(["ok", "harm_pass", "harm_n", "zero_pass", "zero_n"],
                                                        a3_res["mmd"])),
        a4=dict(spearman=a4_res["mmd"][0], slope=a4_res["mmd"][1]), a5_auroc=a5_res["mmd"], holds=holds),
        indent=2, default=float), encoding="utf-8")
    figure(a3_tab, a4c, a5, a4_res, a5_res, out / "mmd_recheck.png")
    if not opt.tiny:
        (REPO_ROOT / "docs" / "figures" / "mmd_recheck.png").write_bytes((out / "mmd_recheck.png").read_bytes())


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def figure(a3_tab, a4c, a5, a4_res, a5_res, path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    ax = axes[0]
    judged = a3_tab[a3_tab.judged != "descriptive"]
    labels = [f"{r}×{c}" for r, c in ga.BUDGETS]
    x = np.arange(len(labels))
    for i, cell in enumerate(judged.cell.unique()):
        for meth, col, mk in [("surrogate", SUR, "s"), ("mmd", MMD, "o")]:
            d = judged[(judged.cell == cell) & (judged.method == meth)]
            ax.errorbar(x + (i - 1.5) * 0.18, d["mean"], yerr=[d["mean"] - d.ci_lo, d.ci_hi - d["mean"]], fmt=mk,
                        ms=4, color=col, alpha=0.4 + 0.2 * i, label=f"{meth}: {cell}")
    ax.axhline(0, color=TEXT, lw=0.8)
    ax.set_yscale("symlog", linthresh=1e-3)
    ax.set_xticks(x, labels, fontsize=7)
    ax.set_xlabel("budget: trials per direction × calibrated directions", color=TEXT)
    ax.set_ylabel("Δ²_O (mean, 95% CI; symlog)", color=TEXT)
    ax.set_title("A  A3 judged cells: surrogate (squares) vs MMD (circles)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=5.5, ncol=2)

    ax = axes[1]
    lim = [min(a4c.predicted.min(), a4c[["sim_mmd", "sim_sur"]].min().min()),
           max(a4c.predicted.max(), a4c[["sim_mmd", "sim_sur"]].max().max())]
    ax.plot(lim, lim, ls="--", color=MUTED, lw=1)
    ax.scatter(a4c.predicted, a4c.sim_sur, s=14, color=SUR,
               label=f"surrogate: ρ {a4_res['surrogate'][0]:.2f}, slope {a4_res['surrogate'][1]:.2f}")
    ax.scatter(a4c.predicted, a4c.sim_mmd, s=14, color=MMD,
               label=f"MMD: ρ {a4_res['mmd'][0]:.2f}, slope {a4_res['mmd'][1]:.2f}")
    ax.set_xlabel("formula E Δ²_O (§5.4, surrogate λ0′)", color=TEXT)
    ax.set_ylabel("simulated mean Δ²_O", color=TEXT)
    ax.set_title("B  A4: 80 diagonal cells (pass: ρ ≥ 0.9, slope 0.8–1.25)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[2]
    for meth, col, R, y in [("surrogate", SUR, a5.R_sur, a5.harmful_sur), ("mmd", MMD, a5.R_mmd, a5.harmful_mmd)]:
        fpr, tpr = ga.roc_points(R, y)
        ax.plot(fpr, tpr, color=col, lw=1.6, label=f"{meth}: AUROC {a5_res[meth]:.3f} ({y.mean():.0%} harmful)")
    ax.plot([0, 1], [0, 1], ls="--", color=MUTED, lw=0.8)
    ax.set_xlabel("false-positive rate", color=TEXT)
    ax.set_ylabel("true-positive rate", color=TEXT)
    ax.set_title("C  A5: does R flag harmful fits? (pass: AUROC ≥ 0.7)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
