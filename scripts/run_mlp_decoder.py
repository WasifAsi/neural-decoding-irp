"""EXPLORATORY (all monkeys already used; changes no verdict): does the layout effect hold with a small neural network?
Rule: research log 2026-12-29 (46bb7ad, written before this script). Code of the network: irp.mlp_decoder.

    python scripts/run_mlp_decoder.py --stage check  --workers 4    # ridge through the new code = saved values (1e-9)
    python scripts/run_mlp_decoder.py --stage source --workers 4    # settings and entry check, source day only
    python scripts/run_mlp_decoder.py --stage later  --workers 4    # the final days, for monkeys that are fit to test

Each stage refuses to start before the one above it is finished. Memory-safe: spawn pool, 1 BLAS thread per worker,
one day per job, finished jobs are skipped on a re-run.
Outputs: results/mlp_decoder/ (checks/, source_day/, later_days/), docs/figures/mlp_decoder.png.
"""
import argparse
import json
import multiprocessing as mp
import os
import subprocess
import sys
import time
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_mmd_recheck as rc  # noqa: E402  (memory helpers)
import run_robustness_tuning as rt  # noqa: E402  (saved ridge values)

from irp import adapters as ad, calib, layout_test as lt, mlp_decoder as mlp, model, own_settings as own  # noqa: E402
from irp import sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEYS, ADAPTERS, TOL = rt.MONKEYS, rt.ADAPTERS, rt.TOL
RIDGE, MLP, TEXT, MUTED, GRID = "#8c8c8c", "#2b7a3f", "#1f1f1f", "#6b6b6b", "#e6e6e6"


def frozen_settings(res) -> dict:
    c = json.loads((res / "model" / "chosen.json").read_text(encoding="utf-8"))
    return {k: c[k] for k in ("standardise", "n_pca", "alpha")}


# ---------------------------------------------------------------- workers
def fold_job(job):
    """One time block of one source day: ridge and every MLP setting and start."""
    monkey, fold, frozen, _ = job
    s = model.load(sessions.source(monkey), load_paths())
    return job, mlp.fold_scores(s.X, s.V, s.n_hist, frozen, fold), rc.peak_mb()


def day_job(job):
    """Per-direction test MSE / V_S of every frozen 4-direction subset of one final day.
    Read-outs: 'ridge' (check stage) or the frozen networks 'mlp0'..'mlp4' (later stage), on the same inputs."""
    name, monkey, frozen, net_file = job
    paths = load_paths()
    s0 = model.load(sessions.source(monkey), paths)
    dec = model.Decoder(**frozen).fit_session(s0)
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)
    V_S = float((s0.V ** 2).sum(-1).mean())
    nets = joblib.load(net_file) if net_file else None
    read = {f"mlp{n.start}": n.predict for n in nets} if nets else {"ridge": lambda F: mlp.ridge_readout(dec, F)}
    s = model.load(name, paths)
    X, d, n_hist = dec.session_X(s), s.direction, s.n_hist
    test = chronological_halves(len(d))[1]
    y = s.V[test]

    def predict(adapter):
        F = mlp.adapted_features(adapter, X, n_hist)[test]
        return {k: f(F) for k, f in read.items()}

    none = predict(ad.make("none", dec))
    subs = calib.load_subsets(paths["results_root"] / rt.SUBSETS[monkey])
    subs = subs[(subs.session == name) & (subs.n_dirs == 4)]
    opts = dict(means=dict(d_adapt=own.d_adapt(dec)), offset={})
    rows = []
    for row in subs.itertuples():
        preds = {f"none_{k}": p for k, p in none.items()}
        for a in ADAPTERS:
            fitted = ad.make(a, dec, **opts[a]).fit_trials(X, d, n_hist, src, row.trial_pos)
            preds |= {f"{a}_{k}": p for k, p in predict(fitted).items()}
        key = dict(monkey=monkey, session=name, cell=row.cell, arrangement=row.arrangement, rotation=row.rotation,
                   r=row.r, seed=row.seed)
        rows += [dict(q, calibrated=q["direction"] in set(row.calibrated))
                 for q in lt.per_direction_rows(key, y, d[test], preds)]
    df = pd.DataFrame(rows)
    df[[c for c in df if c.startswith("mse_")]] /= V_S
    for k, p in none.items():
        df[f"r2_none_{k}"] = model.r2(y, p)
    return job, df, rc.peak_mb()


def run_pool(func, jobs, path_of, workers):
    """Run the jobs whose file is missing; each result is written as soon as it is ready. Returns peak MB."""
    todo, peak, t0 = [j for j in jobs if not path_of(j).exists()], 0.0, time.time()
    print(f"  {len(jobs)} jobs, {len(todo)} to run", flush=True)
    if todo:
        with mp.get_context("spawn").Pool(min(workers, len(todo))) as pool:
            for job, df, mem in pool.imap_unordered(func, todo):
                tmp = path_of(job).with_suffix(".tmp")
                df.to_csv(tmp, index=False)
                tmp.replace(path_of(job))
                peak = max(peak, mem["peak_ws"])
                print(f"  {job[0]} {job[1]}: {len(df)} rows, {time.time() - t0:.0f} s", flush=True)
    return peak


# ---------------------------------------------------------------- measures
def day_measures(dirs, readout) -> pd.DataFrame:
    """One row per day for one read-out: harm of both layouts, D_s of both updates, R² without update."""
    d = dirs.rename(columns={f"mse_{a}_{readout}": f"mse_{a}" for a in ("none", *ADAPTERS)})
    out = pd.DataFrame({f"H_{f} {a}": lt.family_harm(d, a, f) for a in ADAPTERS for f in ("spread4", "adjacent4")})
    for a in ADAPTERS:
        out[f"D_s {a}"] = out[f"H_spread4 {a}"] - out[f"H_adjacent4 {a}"]
    out["r2_none"] = dirs.groupby("session")[f"r2_none_{readout}"].first()
    return out


def save_config(out, frozen, **more):
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        rule_commit="46bb7ad", code_commit=commit, frozen=frozen, penalties=mlp.PENALTIES, passes=mlp.PASSES,
        starts=mlp.STARTS, hidden=mlp.HIDDEN, learning_rate=mlp.LEARNING_RATE, batch=mlp.BATCH, **more), indent=2),
        encoding="utf-8")


# ---------------------------------------------------------------- stages
def stage_check(res, root, frozen, workers):
    """Checks 1 and 2 of the rule."""
    out, t0 = root / "checks", time.time()
    (out / "ridge_days").mkdir(parents=True, exist_ok=True)
    jobs = [(n, m, frozen, None) for m in MONKEYS for n in sessions.final(m)]
    peak = run_pool(day_job, jobs, lambda j: out / "ridge_days" / f"{j[0]}.csv", workers)
    ridge = pd.concat([day_measures(pd.read_csv(out / "ridge_days" / f"{n}.csv"), "ridge").assign(monkey=m)
                       for n, m, *_ in jobs])
    ridge.to_csv(out / "ridge_per_day.csv")
    saved, rows = rt.saved_measures(res), []
    for m in MONKEYS:
        b = saved[saved.monkey == m].set_index("session").reindex(sessions.final(m))
        a = ridge[ridge.monkey == m].reindex(b.index)
        for q in ("D_s means", "D_s offset"):
            rows.append(dict(monkey=m, check=q, n=len(b), max_abs_diff=float(np.abs(a[q] - b[q]).max(skipna=False))))
    r2_saved = rt.saved_cv_r2(res)
    for m in MONKEYS:
        s = model.load(sessions.source(m), load_paths())
        r2 = np.mean([mlp.fold_scores(s.X, s.V, s.n_hist, frozen, f, penalties=()).r2.iloc[0]
                      for f in range(model.N_FOLDS)])
        rows.append(dict(monkey=m, check="source-day R²", n=model.N_FOLDS, max_abs_diff=abs(r2 - r2_saved[m])))
    t = pd.DataFrame(rows)
    t["ok"] = t.max_abs_diff <= TOL                                                   # NaN also fails
    save_config(out, frozen, seconds=round(time.time() - t0), peak_mb=round(peak))
    rt.stop_if_failed("checks 1 and 2", t, out / "checks.csv")


def stage_source(res, root, frozen, workers):
    """Settings per monkey, entry check, and the networks frozen for the later days."""
    if not pd.read_csv(root / "checks" / "checks.csv").ok.all():
        sys.exit("STOP: the checks did not pass")
    out, t0 = root / "source_day", time.time()
    (out / "cv").mkdir(parents=True, exist_ok=True)

    def path_of(j):
        return out / "cv" / f"{j[0]}_{j[1]}.csv"

    jobs = [(m, f, frozen, None) for m in MONKEYS for f in range(model.N_FOLDS)]
    peak = run_pool(fold_job, jobs, path_of, workers)
    rows = []
    for m in MONKEYS:
        cv = pd.concat([pd.read_csv(path_of(j)) for j in jobs if j[0] == m])
        c, r2_ridge = mlp.choose(cv), cv[cv.decoder == "ridge"].r2.mean()
        ok = mlp.fit_to_test(c["r2"], r2_ridge)
        s = model.load(sessions.source(m), load_paths())
        dec = model.Decoder(**frozen).fit_session(s)
        F = dec.features_session(s)
        nets = [mlp.MLPReadout(c["penalty"], c["passes"], i).fit(F, s.V) for i in mlp.STARTS]
        joblib.dump(nets, out / f"{m}_mlp.joblib")
        rows.append(dict(monkey=m, penalty=c["penalty"], passes=c["passes"], edge=c["edge"], r2_mlp=c["r2"],
                         r2_ridge=r2_ridge, pass_mark=r2_ridge - mlp.MAX_R2_GAP, fit_to_test=ok,
                         not_linear=np.mean([mlp.not_linear_share(F, n.predict(F)) for n in nets])))
    t = pd.DataFrame(rows)
    t.to_csv(out / "source_day.csv", index=False)
    save_config(out, frozen, seconds=round(time.time() - t0), peak_mb=round(peak))
    print(t.round(4).to_string(index=False))


def stage_later(res, root, frozen, workers):
    """The final days, only for monkeys that are fit to test; labels and overall answer."""
    src = pd.read_csv(root / "source_day" / "source_day.csv").set_index("monkey")
    out, t0 = root / "later_days", time.time()
    (out / "days").mkdir(parents=True, exist_ok=True)
    fit = [m for m in MONKEYS if src.fit_to_test[m]]
    jobs = [(n, m, frozen, str(root / "source_day" / f"{m}_mlp.joblib")) for m in fit for n in sessions.final(m)]
    peak = run_pool(day_job, jobs, lambda j: out / "days" / f"{j[0]}.csv", workers)
    starts = pd.concat([day_measures(pd.read_csv(out / "days" / f"{n}.csv"), f"mlp{i}").assign(monkey=m, start=i)
                        for n, m, *_ in jobs for i in mlp.STARTS]).reset_index()
    starts.to_csv(out / "per_day_and_start.csv", index=False)
    day = starts.drop(columns="start").groupby(["monkey", "session"], sort=False).mean()       # the day is the unit
    ridge = pd.read_csv(root / "checks" / "ridge_per_day.csv").set_index(["monkey", "session"])
    day.join(ridge.add_suffix(" ridge")).to_csv(out / "per_day.csv")
    rows = []
    for a in ADAPTERS:
        q = f"D_s {a}"
        for m in MONKEYS:
            n_min = sessions.min_sessions(len(sessions.final(m)))
            r = mlp.label(ridge.loc[m][q], n_min)
            rows.append(dict(adapter=a, monkey=m, decoder="ridge", **r))
            if m not in fit:
                rows.append(dict(adapter=a, monkey=m, decoder="mlp", label="INCONCLUSIVE"))
                continue
            same = [mlp.label(g[q], n_min)["label"] for _, g in starts[starts.monkey == m].groupby("start")]
            r = mlp.label(day.loc[m][q], n_min)
            rows.append(dict(adapter=a, monkey=m, decoder="mlp", **r, starts_same_label=same.count(r["label"])))
    t = pd.DataFrame(rows)
    t.to_csv(out / "summary.csv", index=False)
    answer = {a: mlp.overall(t[(t.adapter == a) & (t.decoder == "mlp")].set_index("monkey").label.to_dict())
              for a in ADAPTERS}
    extra = pd.concat({"mlp": day.groupby("monkey", sort=False).mean(),
                       "ridge": ridge.groupby("monkey", sort=False).mean()}, names=["decoder"]).drop(
                           columns=[f"D_s {a}" for a in ADAPTERS])
    text = "\n".join(["EXPLORATORY: layout effect with a small neural network (D_s = harm spread4 - harm adjacent4)", "",
                      t.round(3).to_string(index=False), "", "means over days (descriptive):",
                      extra.round(3).to_string(), "", f"OVERALL (means update): {answer['means']}",
                      f"offset update (cannot change the answer): {answer['offset']}"])
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    figure(day, ridge, t, answer["means"], out / "mlp_decoder.png")
    (REPO_ROOT / "docs" / "figures" / "mlp_decoder.png").write_bytes((out / "mlp_decoder.png").read_bytes())
    save_config(out, frozen, seconds=round(time.time() - t0), peak_mb=round(peak))


def figure(day, ridge, t, answer, path):
    """D_s per day, ridge next to MLP, for the means and offset updates."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4), sharey=True)
    for ax, a in zip(axes, ADAPTERS):
        for i, m in enumerate(MONKEYS):
            for dx, name, src, color in ((-0.17, "ridge", ridge, RIDGE), (0.17, "mlp", day, MLP)):
                r = t[(t.adapter == a) & (t.monkey == m) & (t.decoder == name)].iloc[0]
                if r.label == "INCONCLUSIVE":
                    ax.text(i + dx, -0.02, "not\ntested", ha="center", va="top", fontsize=9, color=MUTED)
                    continue
                g = src.loc[m][f"D_s {a}"]
                ax.scatter(i + dx + np.linspace(-0.07, 0.07, len(g)), g, s=22, color=color, alpha=0.4, lw=0, zorder=2)
                ax.errorbar(i + dx, r["mean"], yerr=[[r["mean"] - r.ci_low], [r.ci_high - r["mean"]]], fmt="D", ms=7,
                            color=color, mec="white", mew=0.8, lw=2.5, zorder=3,
                            label={"ridge": "Ridge (straight line)", "mlp": "MLP (small network)"}[name]
                            if i == 0 else None)
        ax.axhline(0, color=TEXT, lw=1)
        ax.set_xticks(range(4), [f"{m}\n{t[(t.adapter == a) & (t.monkey == m) & (t.decoder == 'mlp')].label.iloc[0]}"
                                 for m in MONKEYS])
        ax.set_title(f"{a} update" + (" (decides the answer)" if a == "means" else " (reported next to it)"),
                     loc="left", fontsize=11, color=TEXT)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Harm of spread-out minus harm of neighbouring\n(× V_S, below 0 = spread-out is safer)")
    fig.legend(*axes[1].get_legend_handles_labels(), loc="lower center", ncol=2, frameon=False)
    fig.suptitle(f"EXPLORATORY. {answer}\n(dots = days, diamonds = mean with 95% interval)", fontsize=11, color=TEXT)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("check", "source", "later"), required=True)
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args()
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    res = load_paths()["results_root"]
    stages = dict(check=stage_check, source=stage_source, later=stage_later)
    stages[opt.stage](res, res / "mlp_decoder", frozen_settings(res), opt.workers)


if __name__ == "__main__":
    main()
