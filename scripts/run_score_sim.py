"""score.py part 1 (plan 14), item c: is R_MA usable for the surrogate and for MMD? Simulator only.
Rule: research log 2026-12-19, "score.py part 1: rule" (written before computing).

A4 (80 diagonal cells × 300 seeds) and A5 (1000 fits) with the SAME draws as the MMD re-check
(run_mmd_recheck.both_fits: surrogate and MMD per draw, λ0 = 1e-3); R_MA (eq:ma) and R (eq:risk) from one
source draw made after the fits. "R_MA usable" = A4 Spearman ≥ 0.9 (per-cell mean R_MA vs mean Δ²_O) and
A5 AUROC ≥ 0.7 (harmful = Δ²_O > 0) — Gate A v2 thresholds. Slope reported descriptively. Baselines
(descriptive): ‖A‖_F, |C|, no-adaptation error.

    python scripts/run_score_sim.py --workers N           (full run)
    python scripts/run_score_sim.py --tiny --workers N    (2 seeds, 20 A5 fits; own folder, no docs figure)

Memory-safe runner of the re-check (one BLAS thread per worker; batches saved and skipped on re-run).
Outputs in results/score_sim/ (tiny: results/score_sim_tiny/): batches/{a5,a4}.csv, a4_cells.csv, a5_fits.csv,
score_sim.txt, config.json, memory.json, score_sim.png (full run: copied to docs/figures/).
"""
import argparse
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

sys.path.insert(0, str(Path(__file__).parent))
import run_mmd_recheck as rc  # noqa: E402  (shared fits, runner and A4 scoring; not copied)

from irp import simulate as sim  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402

METHODS = dict(sur="surrogate", mmd="MMD")
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COL = dict(sur="#6b6b6b", mmd="#f47230")


def a4_ma_job(args):
    i, seed = args
    cell = rc.a4_cell(i)
    C = sim.arrangement(f"adjacent{cell['n_dirs']}")
    system = sim.diagonal_system(C, cell["lam"], cell["p"], cell["sd"], cell["sd"], cell["b"], cell["W"])
    return dict(cell=cell["cell"], seed=seed,
                **rc.both_fits(system, C, cell["r"], cell["lam0"], np.random.default_rng([4, cell["cell"], seed]),
                               with_ma=True))


def a5_ma_job(i):
    rng = np.random.default_rng([5, i])                    # exactly rc.a5_job's sequence of draws
    system = sim.tuned_system(rng)
    kind = str(rng.choice(["adjacent2", "opposite2", "adjacent4", "spread4"]))
    C = sim.arrangement(kind, int(rng.integers(8)))
    r = int(rng.choice([1, 2, 4, 6]))
    lam0 = float(rng.choice([0.003, 0.01, 0.03])) * np.trace(sim.second_moment(system.means)) / sim.D_PAT
    return dict(fit=i, arrangement=kind, n_dirs=len(C), r=r, lam0=lam0,
                **rc.both_fits(system, C, r, lam0, rng, with_ma=True))


rc.JOBS.update(A5ma=a5_ma_job, A4ma=a4_ma_job)            # module level: also registered in spawned workers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--tiny", action="store_true")
    opt = ap.parse_args()
    root = load_paths()["results_root"]
    seeds_a4, n_a5 = (rc.TINY["A4"], rc.TINY["A5"]) if opt.tiny else (rc.SEEDS["A4"], rc.N_A5)
    out = root / ("score_sim_tiny" if opt.tiny else "score_sim")
    (out / "batches").mkdir(parents=True, exist_ok=True)
    cells = rc.ga.a4_cells()

    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    memory, t0 = {}, time.time()
    with mp.get_context("spawn").Pool(opt.workers) as pool:
        a5 = rc.run_batch("A5ma", list(range(n_a5)), pool, out / "batches" / "a5.csv", opt.workers, memory)
        a4 = rc.run_batch("A4ma", [(i, s) for i in range(len(cells)) for s in range(seeds_a4)], pool,
                          out / "batches" / "a4.csv", opt.workers, memory)
    if memory:
        (out / "memory.json").write_text(json.dumps(dict(
            workers=opt.workers, seconds=round(time.time() - t0, 1), main_peak=rc.peak_mb(),
            per_worker={str(k): v for k, v in memory.items()}), indent=2), encoding="utf-8")

    # same draws as the re-check: Δ²_O of both fits (A4, A5) and R (A5) identical to the saved batches
    ref5 = pd.read_csv(root / "mmd_recheck" / "batches" / "a5.csv")
    ref4 = pd.read_csv(root / "mmd_recheck" / "batches" / "a4.csv")
    ref5, ref4 = ref5[ref5.fit < n_a5], ref4[ref4.seed < seeds_a4]
    key4 = ["cell", "seed"]
    same = dict(A5=bool(np.array_equal(a5.sort_values("fit")[["d_sur", "d_mmd", "R_sur", "R_mmd"]].values,
                                       ref5.sort_values("fit")[["d_sur", "d_mmd", "R_sur", "R_mmd"]].values)),
                A4=bool(np.array_equal(a4.sort_values(key4)[["d_sur", "d_mmd"]].values,
                                       ref4.sort_values(key4)[["d_sur", "d_mmd"]].values)))

    g = a4.groupby("cell").agg(**{f"{s}_{m}": (f"{s}_{m}", "mean") for s in ("d", "Rma", "R") for m in METHODS},
                               converged=("converged", "mean")).reset_index()
    a4c = rc.a4_predictions(cells).merge(g, on="cell")
    a4c.to_csv(out / "a4_cells.csv", index=False)
    a5.to_csv(out / "a5_fits.csv", index=False)

    res, lines = {}, ["score.py part 1 (c): R_MA validation in the simulator (rule: research log 2026-12-19).",
                      f"A4: 80 cells × {seeds_a4} seeds; A5: {n_a5} fits; same draws as the MMD re-check: "
                      f"A4 {same['A4']}, A5 {same['A5']}", ""]
    for m, name in METHODS.items():
        harmful = a5[f"d_{m}"] > 0
        r = {}
        for sc in ("Rma", "R"):
            rho, k = rc.rho_slope(a4c[f"{sc}_{m}"], a4c[f"d_{m}"])
            r[sc] = dict(a4_rho=rho, a4_slope=k, a5_auroc=sim.auroc(a5[f"{sc}_{m}"], harmful))
        r["usable"] = bool(r["Rma"]["a4_rho"] >= 0.9 and r["Rma"]["a5_auroc"] >= 0.7)
        r["baselines_auroc"] = {"update size ‖A‖_F": sim.auroc(a5[f"norm_{m}"], harmful),
                                "calibrated directions |C| (fewer = riskier)": sim.auroc(-a5.n_dirs, harmful),
                                "no-adaptation error": sim.auroc(a5.noadapt, harmful)}
        r["harmful_share"] = float(harmful.mean())
        res[m] = r
        lines += [f"{name}  (A5 harmful {harmful.mean():.0%})",
                  f"  R_MA: A4 Spearman {r['Rma']['a4_rho']:.3f} (pass ≥ 0.9), slope {r['Rma']['a4_slope']:.3f} "
                  f"(descriptive); A5 AUROC {r['Rma']['a5_auroc']:.3f} (pass ≥ 0.7) -> "
                  f"R_MA {'USABLE' if r['usable'] else 'NOT usable'} for {name}",
                  f"  R (descriptive): A4 Spearman {r['R']['a4_rho']:.3f}, slope {r['R']['a4_slope']:.3f}; "
                  f"A5 AUROC {r['R']['a5_auroc']:.3f}",
                  "  baselines, A5 AUROC (descriptive): " + "; ".join(f"{k} {v:.3f}"
                                                                     for k, v in r["baselines_auroc"].items()), ""]
    text = "\n".join(lines)
    print("\n" + text)
    (out / "score_sim.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, seeds_a4=seeds_a4, n_a5=n_a5,
                                                     same_draws=same, results=res), indent=2, default=float),
                                      encoding="utf-8")
    figure(a4c, a5, res, out / "score_sim.png")
    if not opt.tiny:
        (REPO_ROOT / "docs" / "figures" / "score_sim.png").write_bytes((out / "score_sim.png").read_bytes())


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def figure(a4c, a5, res, path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    for ax, m in zip(axes[:2], METHODS):
        ax.scatter(a4c[f"Rma_{m}"], a4c[f"d_{m}"], s=14, color=COL[m])
        ax.axhline(0, color=MUTED, lw=0.8)
        r = res[m]["Rma"]
        ax.set_xlabel("mean R_MA per cell", color=TEXT)
        ax.set_ylabel("simulated mean Δ²_O", color=TEXT)
        ax.set_title(f"{'AB'[list(METHODS).index(m)]}  A4, {METHODS[m]}: ρ {r['a4_rho']:.2f} (pass ≥ 0.9), "
                     f"slope {r['a4_slope']:.2f}", fontsize=9, loc="left", color=TEXT)
        style(ax)
    ax = axes[2]
    for m in METHODS:
        for sc, ls in (("Rma", "-"), ("R", ":")):
            fpr, tpr = rc.ga.roc_points(a5[f"{sc}_{m}"], a5[f"d_{m}"] > 0)
            ax.plot(fpr, tpr, color=COL[m], ls=ls, lw=1.6 if sc == "Rma" else 1.1,
                    label=f"{METHODS[m]} {'R_MA' if sc == 'Rma' else 'R'}: AUROC {res[m][sc]['a5_auroc']:.3f}")
    ax.plot([0, 1], [0, 1], ls="--", color=MUTED, lw=0.8)
    ax.set_xlabel("false-positive rate", color=TEXT)
    ax.set_ylabel("true-positive rate", color=TEXT)
    ax.set_title("C  A5: flagging harmful fits (pass: AUROC ≥ 0.7)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
