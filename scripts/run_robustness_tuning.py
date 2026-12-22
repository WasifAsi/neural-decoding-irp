"""EXPLORATORY ROBUSTNESS (after all final results; changes no verdict): does the calibration-layout effect depend on
using Chewie's decoder settings for every monkey? Rule: research log 2026-12-23 (40b4116, written before this script).

    python scripts/run_robustness_tuning.py --workers 4

1. Settings per monkey on its own source day (irp.own_settings): OWN = grid with lags; OWN-FIXED-LAGS = grid of 427db50.
   Check 1: the CV equals results/model/cv_grid.csv and the saved CV R² of the frozen settings (1e-9).
2. Final sessions with the FROZEN settings. Check 2: D_s and H_spread4 equal the saved values (1e-9).
3. Only if both checks pass: the final sessions with OWN and OWN-FIXED-LAGS.
Measures (direction-balanced, irp.layout_test): D_s of means and offset (spread4 − adjacent4), H_spread4 of offset.
Memory-safe: spawn pool, 1 BLAS thread per worker, one session per job, batches skipped on a re-run.
Outputs: results/robustness_tuning/ (source_cv/, batches/, settings.csv, check1.csv, check2.csv, per_session.csv,
summary.csv, summary.txt, robustness_tuning.png (copied to docs/figures/), config.json, memory.json).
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
import run_mmd_recheck as rc  # noqa: E402  (memory helpers)

from irp import adapters as ad, calib, layout_test as lt, model, own_settings as own, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEYS = ("Chewie", "Mihili", "Jango", "Spike")
SUBSETS = dict(Chewie="calib_subsets", Mihili="calib_subsets", Jango="jango_calib_subsets", Spike="spike_calib_subsets")
VARIANTS = ("frozen", "own", "own_fixed_lags")
NAMES = dict(frozen="Frozen (Chewie's settings)", own="Own settings, lags chosen", own_fixed_lags="Own settings, lags 0–3")
MEASURES = {"D_s means": "D_s means (spread4 − adjacent4)", "D_s offset": "D_s offset (spread4 − adjacent4)",
            "H_spread4 offset": "offset + spread4 harm (vs no update)"}
ADAPTERS = ("means", "offset")
TOL = 1e-9
COLORS = dict(frozen="#8c8c8c", own="#257de0", own_fixed_lags="#f47230")
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"


# ---------------------------------------------------------------- workers
def tune_job(monkey):
    """CV table of one monkey's source day (all 448 settings × 5 folds)."""
    s = model.load(sessions.source(monkey), load_paths())
    return monkey, own.cv_grid(s.X, s.V, s.n_hist), os.getpid(), rc.peak_mb(), rc.blas_threads()


def session_job(job):
    """Per-direction test MSE / V_S of every frozen 4-direction subset of one final session and one variant."""
    name, monkey, variant, st = job
    paths = load_paths()
    s0 = model.load(sessions.source(monkey), paths)
    dec = own.fit_decoder(s0, **st)
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)
    V_S = float((s0.V ** 2).sum(-1).mean())
    s = model.load(name, paths)
    X, d, n_hist = dec.session_X(s), s.direction, s.n_hist
    test = chronological_halves(len(d))[1]
    y, p = s.V[test], dec.predict(X, n_hist)[test]
    subs = calib.load_subsets(paths["results_root"] / SUBSETS[monkey])
    subs = subs[(subs.session == name) & (subs.n_dirs == 4)]
    opts = dict(means=dict(d_adapt=own.d_adapt(dec)), offset={})
    rows = []
    for row in subs.itertuples():
        preds = dict(none=p, **{k: ad.make(k, dec, **opts[k]).fit_trials(X, d, n_hist, src, row.trial_pos)
                                .predict(X, n_hist)[test] for k in ADAPTERS})
        key = dict(monkey=monkey, variant=variant, session=name, cell=row.cell, arrangement=row.arrangement,
                   rotation=row.rotation, r=row.r, seed=row.seed)
        rows += [dict(r_, calibrated=r_["direction"] in set(row.calibrated), r2_none=model.r2(y, p))
                 for r_ in lt.per_direction_rows(key, y, d[test], preds)]
    df = pd.DataFrame(rows)
    df[[c for c in df if c.startswith("mse_")]] /= V_S
    return (name, variant), df, os.getpid(), rc.peak_mb(), rc.blas_threads()


def run_pool(func, jobs, path_of, workers, memory):
    """Run the jobs whose output file is missing; write each result as soon as it is ready."""
    todo = [j for j in jobs if not path_of(j if isinstance(j, str) else (j[0], j[2])).exists()]
    if not todo:
        return
    t0 = time.time()
    with mp.get_context("spawn").Pool(min(workers, len(todo))) as pool:
        for key, df, pid, mem, thr in pool.imap_unordered(func, todo):
            tmp = path_of(key).with_suffix(".tmp")
            df.to_csv(tmp, index=False)
            tmp.replace(path_of(key))
            memory[f"{func.__name__}_{pid}"] = dict(mem, blas_threads=thr)
            print(f"  {key}: {len(df)} rows, {time.time() - t0:.0f} s", flush=True)


# ---------------------------------------------------------------- settings
def saved_cv_r2(res) -> dict:
    """Saved source CV R² of the frozen settings per monkey."""
    e = pd.read_csv(res / "exploratory" / "exploratory_source_cv.csv").set_index("monkey").cv_r2
    out = dict(Chewie=float(e["Chewie"]), Mihili=float(e["Mihili"]))
    for m in ("Jango", "Spike"):
        out[m] = json.loads((res / f"{m.lower()}_pilot" / "source.json").read_text(encoding="utf-8"))["cv_r2"]
    return out


def choose(res, out, frozen):
    """Settings table (3 variants × monkey) and check 1."""
    rows, chk, saved = [], [], saved_cv_r2(res)
    for m in MONKEYS:
        cv = pd.read_csv(out / "source_cv" / f"{m}.csv")
        summ = own.summarize(cv)
        summ.to_csv(out / "source_cv" / f"{m}_summary.csv", index=False)
        f = summ[(summ.standardise == frozen["standardise"]) & (summ.n_pca == frozen["n_pca"])
                 & (summ.alpha == frozen["alpha"]) & (summ.n_lags == model.N_LAGS)].iloc[0]
        fixed = summ[summ.n_lags == model.N_LAGS]
        best_all = summ["mean"].max()
        rows.append(dict(monkey=m, variant="frozen", **frozen, n_lags=model.N_LAGS, k_used=int(f.k_used),
                         cv_r2=f["mean"], cv_se=f.se, best_r2=best_all, edge=""))
        for v, table, lags in (("own", summ, own.LAGS), ("own_fixed_lags", fixed, (model.N_LAGS,))):
            c = own.select(table)
            rows.append(dict(monkey=m, variant=v, edge=" ".join(own.at_edge(c, lags)), **c))
        chk.append(dict(monkey=m, check="CV R² of the frozen settings", n=1, max_abs_diff=abs(f["mean"] - saved[m])))
        if m == "Chewie":
            old = pd.read_csv(res / "model" / "cv_grid.csv")
            j = old.merge(cv[cv.n_lags == model.N_LAGS], on=["standardise", "n_pca", "alpha", "fold"],
                          suffixes=("", "_new"), how="left")
            chk.append(dict(monkey=m, check="cv_grid.csv, every row", n=len(j),
                            max_abs_diff=float(np.abs(j.r2 - j.r2_new).max(skipna=False))))
    s = pd.DataFrame(rows)
    s["n_pca"] = s.n_pca.map(lambda k: "all" if k is None or pd.isna(k) else int(k))
    c1 = pd.DataFrame(chk)
    c1["ok"] = c1.max_abs_diff <= TOL                     # NaN also fails
    return s, c1


def settings_of(table, monkey, variant) -> dict:
    r = table[(table.monkey == monkey) & (table.variant == variant)].iloc[0]
    return dict(standardise=r.standardise, n_pca=None if r.n_pca == "all" else int(r.n_pca), alpha=float(r.alpha),
                n_lags=int(r.n_lags))


# ---------------------------------------------------------------- measures
def per_session(dirs) -> pd.DataFrame:
    """One row per session (one monkey, one variant) with the three measures and their parts."""
    H = {(k, f): lt.family_harm(dirs, k, f) for k in ADAPTERS for f in ("spread4", "adjacent4")}
    out = pd.DataFrame({f"H_{f} {k}": h for (k, f), h in H.items()})
    for k in ADAPTERS:
        out[f"D_s {k}"] = H[k, "spread4"] - H[k, "adjacent4"]
    out["r2_none"] = dirs.groupby("session").r2_none.first()
    return out.rename_axis("session").reset_index()


def saved_measures(res) -> pd.DataFrame:
    """Saved values with the frozen settings: monkey, session, D_s means, D_s offset, H_spread4 offset."""
    e = pd.read_csv(res / "exploratory3" / "exploratory_e6_per_session.csv")
    e = e[e.monkey.isin(["Chewie", "Mihili"])].pivot(index=["monkey", "session"], columns="adapter")
    study1 = pd.DataFrame({"D_s means": e.D_s.means, "D_s offset": e.D_s.offset,
                           "H_spread4 offset": e.H_spread4.offset}).reset_index()
    j = pd.read_csv(res / "jango_ds" / "final" / "ds.csv").pivot(index="session", columns="test")
    jango = pd.DataFrame({"D_s means": j.D_s["H1"], "D_s offset": j.D_s["H2-offset"],
                          "H_spread4 offset": j.H_a["H2-offset"]}).reset_index().assign(monkey="Jango")
    s = pd.read_csv(res / "spike_ds" / "final" / "ds.csv")
    spike = pd.DataFrame({"session": s.session, "D_s means": s["D_s means (spread4 − adjacent4)"], "monkey": "Spike",
                          "D_s offset": s["D_s offset (spread4 − adjacent4)"], "H_spread4 offset": s["H_spread4 offset"]})
    return pd.concat([study1, jango, spike], ignore_index=True)


def check2(per, saved) -> pd.DataFrame:
    rows = []
    f = per[per.variant == "frozen"]
    for m in MONKEYS:
        a = f[f.monkey == m].set_index("session")
        b = saved[saved.monkey == m].set_index("session").reindex(sessions.final(m))
        for q in MEASURES:
            rows.append(dict(monkey=m, measure=q, sessions=len(b),
                             max_abs_diff=float(np.abs(a[q].reindex(b.index) - b[q]).max(skipna=False))))
    out = pd.DataFrame(rows)
    out["ok"] = out.max_abs_diff <= TOL
    return out


def summarise(per) -> pd.DataFrame:
    """Reading rule: D_s holds = count and CI below 0; H_spread4 offset holds = count."""
    rows = []
    for m in MONKEYS:
        n_min = sessions.min_sessions(len(sessions.final(m)))
        for v in VARIANTS:
            g = per[(per.monkey == m) & (per.variant == v)].set_index("session")
            for q in MEASURES:
                r = lt.verdict(g[q], n_min)
                holds = r["n_negative"] >= n_min if q.startswith("H_") else r["passes"]
                rows.append(dict(monkey=m, measure=q, variant=v, n_sessions=r["n_sessions"], n_negative=r["n_negative"],
                                 n_min=n_min, mean=r["mean"], median=float(g[q].median()), ci_low=r["ci_low"],
                                 ci_high=r["ci_high"], holds=bool(holds)))
    out = pd.DataFrame(rows)
    fro = out[out.variant == "frozen"].set_index(["monkey", "measure"])
    idx = pd.MultiIndex.from_frame(out[["monkey", "measure"]])
    out["conclusion_changes"] = out.holds.to_numpy() != fro.holds.reindex(idx).to_numpy()
    out["mean_change"] = out["mean"].to_numpy() - fro["mean"].reindex(idx).to_numpy()
    return out


def answer(summ) -> str:
    o = summ[(summ.variant == "own") & summ.measure.str.startswith("D_s")]
    bad = [f"{r.monkey} {r.measure}" for r in o[~o.holds].itertuples()]
    if not bad:
        return "Layout effect: does NOT depend on using Chewie's settings (D_s means and offset hold in all 4 monkeys)."
    return "Layout effect: exceptions with own settings: " + ", ".join(bad)


# ---------------------------------------------------------------- figure
def figure(per, summ, path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8))
    for ax, (q, title), letter in zip(axes, MEASURES.items(), "ABC"):
        for i, m in enumerate(MONKEYS):
            for j, v in enumerate(VARIANTS):
                x = i + (j - 1) * 0.26
                g = per[(per.monkey == m) & (per.variant == v)][q]
                r = summ[(summ.monkey == m) & (summ.variant == v) & (summ.measure == q)].iloc[0]
                ax.scatter(x + np.linspace(-0.07, 0.07, len(g)), g, s=14, color=COLORS[v], alpha=0.45, lw=0, zorder=2)
                ax.errorbar(x, r["mean"], yerr=[[r["mean"] - r.ci_low], [r.ci_high - r["mean"]]], fmt="D", ms=6,
                            color=COLORS[v], mec="white", mew=0.8, lw=2, zorder=3, label=NAMES[v] if i == 0 else None)
        ax.axhline(0, color=TEXT, lw=1)
        ax.set_xticks(range(len(MONKEYS)), [f"{m}\n({len(sessions.final(m))} days)" for m in MONKEYS])
        ax.set_title(f"{letter}  {title}", fontsize=10, loc="left", color=TEXT)
        ax.tick_params(colors=MUTED)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].set_ylabel("× V_S (below 0 = better)", color=TEXT)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.suptitle("EXPLORATORY ROBUSTNESS: layout effect with each monkey's own decoder settings "
                 "(dots = final sessions; diamonds = mean, 95% session bootstrap)", fontsize=10, color=TEXT)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def stop_if_failed(name, table, path):
    table.to_csv(path, index=False)
    print(f"{name}:\n{table.to_string(index=False)}", flush=True)
    if not table.ok.all():
        sys.exit(f"STOP: {name} failed; nothing further was computed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args()
    res = load_paths()["results_root"]
    out = res / "robustness_tuning"
    for sub in ("source_cv", "batches"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    memory, t0 = {}, time.time()
    c = json.loads((res / "model" / "chosen.json").read_text(encoding="utf-8"))
    frozen = {k: c[k] for k in ("standardise", "n_pca", "alpha")}

    print("1. settings on the source days", flush=True)
    run_pool(tune_job, list(MONKEYS), lambda m: out / "source_cv" / f"{m}.csv", opt.workers, memory)
    table, c1 = choose(res, out, frozen)
    stop_if_failed("check 1 (CV)", c1, out / "check1.csv")
    table.to_csv(out / "settings.csv", index=False)
    print(table.round(4).to_string(index=False), flush=True)

    def batch(key):
        return out / "batches" / f"{key[0]}_{key[1]}.csv"

    def load(variant):
        """Per-session measures of one variant (a variant equal to an earlier one reuses its files)."""
        parts = []
        for m in MONKEYS:
            v = source_variant[m, variant]
            d = pd.concat([pd.read_csv(batch((n, v))) for n in sessions.final(m)], ignore_index=True)
            parts.append(per_session(d).assign(monkey=m, variant=variant))
        return pd.concat(parts, ignore_index=True)

    source_variant = {}                                    # equal settings are computed once
    for m in MONKEYS:
        for i, v in enumerate(VARIANTS):
            same = [w for w in VARIANTS[:i] if settings_of(table, m, w) == settings_of(table, m, v)]
            source_variant[m, v] = same[0] if same else v

    print("2. final sessions, frozen settings", flush=True)
    jobs = {v: [(n, m, v, settings_of(table, m, v)) for m in MONKEYS if source_variant[m, v] == v
                for n in sessions.final(m)] for v in VARIANTS}
    run_pool(session_job, jobs["frozen"], batch, opt.workers, memory)
    fro = load("frozen")
    stop_if_failed("check 2 (frozen settings reproduce the saved values)", check2(fro, saved_measures(res)),
                   out / "check2.csv")

    print("3. final sessions, own settings", flush=True)
    run_pool(session_job, jobs["own"] + jobs["own_fixed_lags"], batch, opt.workers, memory)
    per = pd.concat([fro, load("own"), load("own_fixed_lags")], ignore_index=True)
    per.to_csv(out / "per_session.csv", index=False)
    summ = summarise(per)
    summ.to_csv(out / "summary.csv", index=False)
    figure(per, summ, out / "robustness_tuning.png")
    (REPO_ROOT / "docs" / "figures" / "robustness_tuning.png").write_bytes((out / "robustness_tuning.png").read_bytes())

    extra = per.groupby(["monkey", "variant"], sort=False)[
        ["r2_none", "H_spread4 means", "H_adjacent4 means", "H_spread4 offset", "H_adjacent4 offset"]].mean().reset_index()
    text = "\n".join([
        "EXPLORATORY ROBUSTNESS (after all final results; changes no verdict): own decoder settings per monkey", "",
        "settings (source day only):", table.round(4).to_string(index=False), "",
        "measures on the final sessions (× V_S):", summ.round(3).to_string(index=False), "",
        "session means (descriptive):", extra.round(3).to_string(index=False), "", answer(summ),
        "Conclusion changes: " + (", ".join(f"{r.monkey} {r.measure} ({r.variant})" for r in
                                            summ[summ.conclusion_changes].itertuples()) or "none")])
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, rule_commit="40b4116", frozen=frozen, tol=TOL, lags=own.LAGS,
        reused={f"{m} {v}": w for (m, v), w in source_variant.items() if v != w}), indent=2), encoding="utf-8")
    if memory:
        (out / "memory.json").write_text(json.dumps(dict(seconds=round(time.time() - t0, 1), workers=opt.workers,
                                                         per_worker=memory), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
