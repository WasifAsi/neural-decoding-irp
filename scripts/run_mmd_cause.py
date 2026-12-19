"""MMD cause control: does Prop. 3 fail for MMD because of the objective, or the finite source sample?
Rule: research log 2026-12-19, "MMD cause control: rule" (written before running). Simulator only.

A4 (80 diagonal cells × 300 seeds) and A5 (1000 fits) exactly as in the re-check (same draws, λ0 = 1e-3),
with a 3× larger MMD source sample. The 1× reference is the saved re-check (results/mmd_recheck/batches/).
Uses the re-check's memory-safe runner (one BLAS thread per worker, batches saved and skipped on re-run).

    python scripts/run_mmd_cause.py --workers N           (full run)
    python scripts/run_mmd_cause.py --tiny --workers N    (2 seeds, 20 A5 fits; own folder, no docs figure)

Outputs in results/mmd_cause/ (tiny: results/mmd_cause_tiny/): batches/{a5,a4}.csv, a4_cells.csv,
a5_fits.csv, cause.txt, config.json, memory.json, mmd_cause.png (full run: copied to docs/figures/).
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
import run_mmd_recheck as rc  # noqa: E402  (shared runner, fits and scoring; not copied)

from irp import simulate as sim  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402

MULT = 3                                # chosen in the rule from timing (≈ 33 min with 13 workers)
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
X1, X3, SUR = "#f2a36b", "#c4461a", "#6b6b6b"


def stats(a4, a5, cells):
    """A4 ρ / slope (all, by |C|), A5 AUROC, share harmful, median ‖A0‖ for the MMD fits of one source size."""
    a4c = rc.a4_table(a4, cells)
    rho, k = rc.rho_slope(a4c.predicted, a4c.sim_mmd)
    harmful = a5.d_mmd > 0
    out = dict(a4_rho=rho, a4_slope=k, a4_pass=rc.a4_passes(rho, k),
               a5_auroc=sim.auroc(a5.R_mmd, harmful), a5_harmful=float(harmful.mean()),
               norm_median=float(a5.norm_mmd.median()), converged=float(pd.concat([a4.converged, a5.converged]).mean()))
    out["a5_pass"] = bool(out["a5_auroc"] >= 0.7)
    for c, h in a4c.groupby("n_dirs"):
        out[f"a4_rho_C{c}"], out[f"a4_slope_C{c}"] = rc.rho_slope(h.predicted, h.sim_mmd)
    return out, a4c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--tiny", action="store_true")
    opt = ap.parse_args()
    root = load_paths()["results_root"]
    seeds_a4, n_a5 = (rc.TINY["A4"], rc.TINY["A5"]) if opt.tiny else (rc.SEEDS["A4"], rc.N_A5)
    out = root / ("mmd_cause_tiny" if opt.tiny else "mmd_cause")
    (out / "batches").mkdir(parents=True, exist_ok=True)
    cells = rc.ga.a4_cells()

    for v in rc.THREAD_VARS:                       # inherited by the spawned workers before numpy loads
        os.environ[v] = "1"
    memory, t0 = {}, time.time()
    with mp.get_context("spawn").Pool(opt.workers) as pool:
        a5 = rc.run_batch("A5", [(i, MULT) for i in range(n_a5)], pool, out / "batches" / "a5.csv", opt.workers,
                          memory)
        a4 = rc.run_batch("A4", [(i, s, MULT) for i in range(len(cells)) for s in range(seeds_a4)], pool,
                          out / "batches" / "a4.csv", opt.workers, memory)
    if memory:
        (out / "memory.json").write_text(json.dumps(dict(
            workers=opt.workers, seconds=round(time.time() - t0, 1), main_peak=rc.peak_mb(),
            per_worker={str(k): v for k, v in memory.items()}), indent=2), encoding="utf-8")

    # 1× reference: the saved re-check fits, restricted to the same fits and seeds
    ref5 = pd.read_csv(root / "mmd_recheck" / "batches" / "a5.csv")
    ref4 = pd.read_csv(root / "mmd_recheck" / "batches" / "a4.csv")
    ref5, ref4 = ref5[ref5.fit < n_a5].reset_index(drop=True), ref4[ref4.seed < seeds_a4].reset_index(drop=True)
    same = dict(A5=bool(np.array_equal(a5[["d_sur", "R_sur", "norm_sur"]].values, ref5[["d_sur", "R_sur", "norm_sur"]].values)),
                A4=bool(np.array_equal(a4.sort_values(["cell", "seed"])[["d_sur", "norm_sur"]].values,
                                       ref4.sort_values(["cell", "seed"])[["d_sur", "norm_sur"]].values)))
    s1, a4c1 = stats(ref4, ref5, cells)
    s3, a4c3 = stats(a4, a5, cells)
    a4c1.merge(a4c3[["cell", "sim_mmd"]], on="cell", suffixes=("_x1", f"_x{MULT}")).to_csv(out / "a4_cells.csv",
                                                                                         index=False)
    paired = ref5[["fit", "arrangement", "r", "d_sur", "R_sur", "d_mmd", "R_mmd", "norm_mmd"]].merge(
        a5[["fit", "d_mmd", "R_mmd", "norm_mmd"]], on="fit", suffixes=("_x1", f"_x{MULT}"))
    paired.to_csv(out / "a5_fits.csv", index=False)
    rho_s, k_s = rc.rho_slope(a4c1.predicted, a4c1.sim_sur)

    if s3["a4_pass"] and s3["a5_pass"]:
        verdict = "finite-sample cause"
    elif not s3["a4_pass"] and not s3["a5_pass"]:
        verdict = "objective cause (not fixed by a 3x source sample)"
    else:
        verdict = "mixed (reported descriptively)"
    rows = [("A4 Spearman (pass ≥ 0.9)", "a4_rho", "{:.3f}"), ("A4 slope (pass 0.8–1.25)", "a4_slope", "{:.3f}"),
            ("A4 |C|=2 Spearman / slope", None, None), ("A4 |C|=4 Spearman / slope", None, None),
            ("A5 AUROC (pass ≥ 0.7)", "a5_auroc", "{:.3f}"), ("A5 share harmful", "a5_harmful", "{:.0%}"),
            ("median ‖A0_MMD‖_F (A5)", "norm_median", "{:.3f}"), ("optimiser converged", "converged", "{:.1%}")]
    lines = ["MMD cause control (rule: research log 2026-12-19, 'MMD cause control: rule').",
             f"A4: 80 cells × {seeds_a4} seeds; A5: {n_a5} fits; λ0 = {rc.LAMBDA0_MMD:g}; source sample "
             f"{rc.N_SRC_POINTS} → {MULT * rc.N_SRC_POINTS} points per direction.",
             f"Same draws as the re-check (surrogate results identical): A4 {same['A4']}, A5 {same['A5']}", "",
             f"{'':<30}{'surrogate':<18}{'MMD 1×':<18}{f'MMD {MULT}×':<18}"]
    for label, key, fmt in rows:
        if key is None:
            c = label.split("|C|=")[1][0]
            v = [f"{s[f'a4_rho_C{c}']:.2f} / {s[f'a4_slope_C{c}']:.2f}" for s in (s1, s3)]
            lines.append(f"{label:<30}{'':<18}{v[0]:<18}{v[1]:<18}")
        else:
            sur = dict(a4_rho=f"{rho_s:.3f}", a4_slope=f"{k_s:.3f}",
                       a5_auroc=f"{sim.auroc(ref5.R_sur, ref5.d_sur > 0):.3f}",
                       a5_harmful=f"{(ref5.d_sur > 0).mean():.0%}", norm_median=f"{ref5.norm_sur.median():.3f}").get(key, "")
            lines.append(f"{label:<30}{sur:<18}{fmt.format(s1[key]):<18}{fmt.format(s3[key]):<18}")
    lines += ["", f"Per-fit change of ‖A0_MMD‖ (A5, {MULT}× − 1×): median {(paired[f'norm_mmd_x{MULT}'] - paired.norm_mmd_x1).median():+.3f}; "
              f"Δ²_O change median {(paired[f'd_mmd_x{MULT}'] - paired.d_mmd_x1).median():+.4f}",
              f"A4 at {MULT}×: {'PASS' if s3['a4_pass'] else 'FAIL'}; A5 at {MULT}×: {'PASS' if s3['a5_pass'] else 'FAIL'}",
              f"VERDICT: {verdict}"]
    text = "\n".join(lines)
    print("\n" + text)
    (out / "cause.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, mult=MULT, seeds_a4=seeds_a4, n_a5=n_a5, lambda0=rc.LAMBDA0_MMD, same_draws=same,
        x1=s1, x3=s3, verdict=verdict), indent=2, default=float), encoding="utf-8")
    figure(a4c1, a4c3, paired, s1, s3, out / "mmd_cause.png")
    if not opt.tiny:
        (REPO_ROOT / "docs" / "figures" / "mmd_cause.png").write_bytes((out / "mmd_cause.png").read_bytes())


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def figure(a4c1, a4c3, paired, s1, s3, path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    ax = axes[0]
    lim = [a4c1.predicted.min(), a4c1.predicted.max()]
    ax.plot(lim, lim, ls="--", color=MUTED, lw=1)
    ax.scatter(a4c1.predicted, a4c1.sim_sur, s=12, color=SUR, alpha=0.6, label="surrogate")
    ax.scatter(a4c1.predicted, a4c1.sim_mmd, s=14, color=X1, label=f"MMD 1×: ρ {s1['a4_rho']:.2f}, slope {s1['a4_slope']:.2f}")
    ax.scatter(a4c3.predicted, a4c3.sim_mmd, s=14, color=X3, label=f"MMD {MULT}×: ρ {s3['a4_rho']:.2f}, slope {s3['a4_slope']:.2f}")
    ax.set_xlabel("formula E Δ²_O (§5.4)", color=TEXT)
    ax.set_ylabel("simulated mean Δ²_O", color=TEXT)
    ax.set_title("A  A4: 80 diagonal cells (pass: ρ ≥ 0.9, slope 0.8–1.25)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1]
    for lab, col, R, d in [("1×", X1, paired.R_mmd_x1, paired.d_mmd_x1),
                           (f"{MULT}×", X3, paired[f"R_mmd_x{MULT}"], paired[f"d_mmd_x{MULT}"])]:
        fpr, tpr = rc.ga.roc_points(R, d > 0)
        ax.plot(fpr, tpr, color=col, lw=1.6, label=f"MMD {lab}: AUROC {sim.auroc(R, d > 0):.3f} ({(d > 0).mean():.0%} harmful)")
    fpr, tpr = rc.ga.roc_points(paired.R_sur, paired.d_sur > 0)
    ax.plot(fpr, tpr, color=SUR, lw=1.2, label=f"surrogate: AUROC {sim.auroc(paired.R_sur, paired.d_sur > 0):.3f}")
    ax.plot([0, 1], [0, 1], ls="--", color=MUTED, lw=0.8)
    ax.set_xlabel("false-positive rate", color=TEXT)
    ax.set_ylabel("true-positive rate", color=TEXT)
    ax.set_title("B  A5: does R flag harmful MMD fits? (pass: AUROC ≥ 0.7)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8, loc="lower right")

    ax = axes[2]
    hi = float(np.quantile(np.r_[paired.norm_mmd_x1, paired[f"norm_mmd_x{MULT}"]], 0.99))
    ax.plot([0, hi], [0, hi], ls="--", color=MUTED, lw=1)
    ax.scatter(paired.norm_mmd_x1, paired[f"norm_mmd_x{MULT}"], s=6, color=X3, alpha=0.5)
    ax.set_xlim(0, hi)
    ax.set_ylim(0, hi)
    ax.set_xlabel("‖A0_MMD‖_F, 1× source sample", color=TEXT)
    ax.set_ylabel(f"‖A0_MMD‖_F, {MULT}× source sample", color=TEXT)
    ax.set_title(f"C  Same A5 fits: update size; median {s1['norm_median']:.2f} → {s3['norm_median']:.2f}", fontsize=9,
                 loc="left", color=TEXT)
    style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
