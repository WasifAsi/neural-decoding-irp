"""restrict.py follow-up (descriptive, added after the RQ3 pilot results; no pass/fail): γ → ∞ limits and trade-off curves.
Log: research log 2026-12-20, "restrict.py: γ → ∞ limits and trade-off curves".
Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §7 descriptive).

    python scripts/run_restrict_tradeoff.py --workers N [--monkey Chewie|Mihili --role development|final]
    (needs scripts/run_restrict.py with the same --monkey / --role first)

1. Limits: for each fit and each penalty (selective R, support-only, sensitivity-only), the γ → ∞ limit computed
   directly (restrict.fit_limit: minimiser of D + λ0‖A‖² on the null space of the penalty), with E_O, E_C per session.
2. Trade-off curves: E_C against E_O across each method's whole grid (results/restrict/fits.csv), pooled over the 5
   sessions and per layout; is the selective curve below the shrinkage curve anywhere (same E_C, lower E_O)?
Outputs in results/restrict/tradeoff/ (development) or results/final/<monkey>/restrict/tradeoff/: limits/ (per-session batches), limits.csv, curves.csv, below.csv, summary.txt,
memory.json, restrict_tradeoff.png (copied to docs/figures/).
"""
import argparse
import json
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_mmd_recheck as rc  # noqa: E402  (memory helpers)
import run_restrict as rr  # noqa: E402  (frozen setup, grids, names, colours)

from irp import restrict as rs, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402

PENALTIES = ("R", "supp", "sens")
CURVES = ("rho", "lam", "R", "supp", "sens")
RHO_FINE = np.linspace(0, 1, 101)                         # exact shrinkage curve for the comparison (reference only)
TOL = 1e-6


def limit_job(job):
    """job = (target session, monkey, λ0′ for the grids, τ), as run_restrict.session_job."""
    ctx = rr.session_context(*job)
    rows = []
    for row in ctx["subsets"].itertuples():
        m, om, cal, G, A0, meta = rr.fit_inputs(ctx, row)
        rows.append(dict(meta, method="none", null_dim=np.nan, max_change=0.0, **rr.errors(ctx, None, om, cal, G["R"])))
        for k in PENALTIES:
            A, k_null = rs.fit_limit(m.m_hat_, m.m_src_, m.lambda0_, G[k])
            change = np.abs(np.concatenate([w @ A for w in ctx["Wl"]])).max()
            rows.append(dict(meta, method=k, null_dim=k_null, max_change=float(change), norm_ratio=float(
                np.linalg.norm(A) / np.linalg.norm(A0)), **rr.errors(ctx, A, om, cal, G["R"])))
        for i, v in enumerate(RHO_FINE):
            rows.append(dict(meta, method="rho_fine", idx=i, value=v, **rr.errors(ctx, v * A0, om, cal, G["R"])))
    return job[0], pd.DataFrame(rows), os.getpid(), rc.peak_mb(), rc.blas_threads()


def curves(fits, limits):
    """Mean E_O, E_C per (layout, method, grid point), incl. none, A0 and the γ → ∞ limits (idx = 99)."""
    lim = limits[limits.method.isin(PENALTIES)].assign(idx=99)
    pts = pd.concat([fits[fits.method.isin(CURVES + ("none", "A0"))], lim, limits[limits.method == "rho_fine"]],
                    ignore_index=True)
    out = [pts.groupby(["method", "idx"])[["E_O", "E_C"]].mean().reset_index().assign(layout="pooled")]
    out += [g.groupby(["method", "idx"])[["E_O", "E_C"]].mean().reset_index().assign(layout=lay)
            for lay, g in pts.groupby("arrangement")]
    return pd.concat(out, ignore_index=True)


def below(cur, tol=TOL):
    """Is each curve point below the exact shrinkage curve (101 ρ in [0, 1])? A point is below if no shrinkage point has
    E_C ≤ its E_C and E_O ≤ its E_O + tol (no interpolation). Points with E_C below every shrinkage E_C are counted
    separately ('left'): shrinkage has no curve there."""
    rows = []
    for lay, c in cur.groupby("layout"):
        sh = c[c.method == "rho_fine"]
        for k in PENALTIES + ("lam",):
            p = c[c.method == k]
            best = np.array([sh.E_O[sh.E_C <= ec].min() if (sh.E_C <= ec).any() else np.nan for ec in p.E_C])
            diff = p.E_O.values - best
            ok = ~np.isnan(diff)
            j = int(np.nanargmin(diff)) if ok.any() else None
            rows.append(dict(layout=lay, method=k, n_points=len(p), n_left=int((~ok).sum()),
                             shrink_E_C_min=float(sh.E_C.min()),
                             min_diff=float(diff[j]) if j is not None else np.nan,
                             at_idx=int(p.idx.values[j]) if j is not None else -1,
                             at_E_C=float(p.E_C.values[j]) if j is not None else np.nan,
                             n_below=int((diff[ok] < -tol).sum()), below_anywhere=bool((diff[ok] < -tol).any())))
    return pd.DataFrame(rows)


def main(argv=None):
    rr.PLAN = sessions.run_plan(argv, __doc__)
    rr.MONKEY, rr.DEVELOPMENT = rr.PLAN["monkey"], rr.PLAN["targets"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args(rr.PLAN["rest"])
    paths = load_paths()
    lam0, tau = rr.plan_constants(paths)
    base = sessions.out_dir(paths["results_root"], "restrict", rr.PLAN)
    out = base / "tradeoff"
    (out / "limits").mkdir(parents=True, exist_ok=True)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    todo = [n for n in rr.DEVELOPMENT if not (out / "limits" / f"{n}.csv").exists()]
    memory, t0 = {}, time.time()
    if todo:
        with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
            for name, df, pid, mem, thr in pool.imap_unordered(limit_job, [(n, rr.MONKEY, lam0, tau) for n in todo]):
                tmp = out / "limits" / f"{name}.csv.tmp"
                df.to_csv(tmp, index=False)
                tmp.replace(out / "limits" / f"{name}.csv")
                memory[pid] = dict(mem, blas_threads=thr)
                print(f"{name}: limits saved, {time.time() - t0:.0f} s", flush=True)
        (out / "memory.json").write_text(json.dumps(dict(workers=min(opt.workers, len(todo)), seconds=round(time.time() - t0, 1),
                                                         main_peak=rc.peak_mb(), per_worker={str(k): v for k, v in memory.items()}),
                                                    indent=2), encoding="utf-8")
    limits = pd.concat([pd.read_csv(out / "limits" / f"{n}.csv") for n in rr.DEVELOPMENT], ignore_index=True)
    limits.to_csv(out / "limits.csv", index=False)
    fits = pd.read_csv(base / "fits.csv")
    cur = curves(fits, limits)
    cur.to_csv(out / "curves.csv", index=False)
    bel = below(cur)
    bel.to_csv(out / "below.csv", index=False)

    per = limits.groupby(["session", "method"])[["E_O", "E_C"]].mean().unstack("method")
    none = limits[limits.method == "none"].set_index(rr.FIT_KEY)
    gap = {k: float(np.abs(limits[limits.method == k].set_index(rr.FIT_KEY)[["E_O", "E_C"]] - none[["E_O", "E_C"]]).max().max())
           for k in PENALTIES}
    lim = limits[limits.method.isin(PENALTIES)]
    pd.set_option("display.width", 220)
    lines = [f"restrict.py follow-up (descriptive; no pass/fail). {rr.PLAN['label']}.", "",
             "1. γ → ∞ limits (restrict.fit_limit, rel. eigenvalue cut-off 1e-9):",
             "Null-space dimension of the penalty (of 256): " + "; ".join(
                 f"{rr.NAMES[k]} {int(g.null_dim.min())}–{int(g.null_dim.max())}" for k, g in lim.groupby("method")),
             "Largest |W_l A_∞| entry (prediction change per unit input): " + "; ".join(
                 f"{rr.NAMES[k]} {g.max_change.max():.1e}" for k, g in lim.groupby("method")),
             "‖A_∞‖ / ‖A0‖ (median): " + "; ".join(f"{rr.NAMES[k]} {g.norm_ratio.median():.3f}" for k, g in lim.groupby("method")),
             "Largest |E(limit) − E(none)| over all fits: " + "; ".join(f"{rr.NAMES[k]} {v:.1e}" for k, v in gap.items()),
             "E_O per session (limits vs none):", per["E_O"][["none", *PENALTIES]].round(4).to_string(),
             "E_C per session:", per["E_C"][["none", *PENALTIES]].round(4).to_string(), "",
             f"2. Trade-off curves (mean over fits; pooled = all {len(limits[limits.method == 'none']):,} fits of the "
             f"{len(rr.DEVELOPMENT)} sessions):"]
    for lay in ("pooled",) + rr.LAYOUTS:
        c = cur[cur.layout == lay]
        lines.append(f"-- {lay}: none ({c[c.method == 'none'].E_C.iloc[0]:.4f}, {c[c.method == 'none'].E_O.iloc[0]:.4f}); "
                     f"A0 ({c[c.method == 'A0'].E_C.iloc[0]:.4f}, {c[c.method == 'A0'].E_O.iloc[0]:.4f})  [E_C, E_O]")
        for k in CURVES:
            p = c[c.method == k].sort_values("idx")
            lines.append(f"   {rr.NAMES[k]:>17}: E_C " + " ".join(f"{x:.3f}" for x in p.E_C) + " | E_O " + " ".join(f"{x:.3f}" for x in p.E_O))
    lines += ["", ("Below the shrinkage curve? Exact shrinkage curve (101 ρ in [0, 1]); diff = E_O − the lowest shrinkage E_O at "
               "E_C ≤ the point's E_C; below = diff < −1e-6; n_left = points with E_C lower than shrinkage ever reaches"),
              bel.round(4).to_string(index=False), "",
              "Selective curve below shrinkage anywhere: " + "; ".join(
                  f"{r.layout} {'YES' if r.below_anywhere else 'no'} (min {r.min_diff:+.4f}, {r.n_below} points)"
                  for r in bel[bel.method == "R"].itertuples())]
    text = "\n".join(lines)
    print(text)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    figure(cur, per, out / "restrict_tradeoff.png")
    (REPO_ROOT / "docs" / "figures" / sessions.figure_name("restrict_tradeoff.png", rr.PLAN)).write_bytes((out / "restrict_tradeoff.png").read_bytes())


def figure(cur, per, path):
    fig, axes = plt.subplots(2, 3, figsize=(17, 9.5))
    for ax, lay in zip(axes.flat, ("pooled",) + rr.LAYOUTS):
        c = cur[cur.layout == lay]
        for k in CURVES:
            p = c[(c.method == k) & (c.idx < 99)].sort_values("idx")
            ax.plot(p.E_C, p.E_O, marker="o", ms=3, lw=2 if k in ("R", "rho") else 1.2, color=rr.COL[k], label=rr.NAMES[k])
            if k == "rho":
                f = c[c.method == "rho_fine"].sort_values("idx")
                ax.plot(f.E_C, f.E_O, lw=0.8, ls=":", color=rr.COL[k], label="shrinkage, exact (101 ρ)")
            q = c[(c.method == k) & (c.idx == 99)]
            if len(q):
                ax.scatter(q.E_C, q.E_O, marker="x", s=50, color=rr.COL[k], zorder=4)
        for k, mk in (("none", "s"), ("A0", "D")):
            q = c[c.method == k]
            ax.scatter(q.E_C, q.E_O, marker=mk, s=45, color=rr.COL[k], zorder=5, label=k)
        ax.set_xlabel("E_C (represented)", color=rr.TEXT)
        ax.set_ylabel("E_O (omitted)", color=rr.TEXT)
        ax.set_title(f"{'A' if lay == 'pooled' else 'BCDE'[rr.LAYOUTS.index(lay)]}  {lay}: E_C vs E_O over each grid "
                     "(x = γ → ∞ limit)", fontsize=9, loc="left", color=rr.TEXT)
        rr.style(ax)
    axes[0, 0].legend(frameon=False, fontsize=7)
    ax = axes[1, 2]
    labels = [f"{s.split('_')[1][4:6]}-{s.split('_')[1][6:]}" for s in rr.DEVELOPMENT]
    x = np.arange(len(labels))
    for j, k in enumerate(("none",) + PENALTIES):
        ax.bar(x + (j - 1.5) * 0.2, per["E_O"].loc[rr.DEVELOPMENT, k], 0.2, color=rr.COL[k],
               label=rr.NAMES[k] + ("" if k == "none" else " (γ → ∞)"))
    ax.set_xticks(x, labels)
    ax.set_ylim(per["E_O"].values.min() * 0.95, per["E_O"].values.max() * 1.03)
    ax.set_ylabel("E_O per session", color=rr.TEXT)
    ax.set_title("F  γ → ∞ limits per session (E_O)", fontsize=9, loc="left", color=rr.TEXT)
    ax.legend(frameon=False, fontsize=7)
    rr.style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    main()
