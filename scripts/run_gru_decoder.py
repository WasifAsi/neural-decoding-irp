"""EXPLORATORY (all monkeys already used; changes no verdict): does the layout effect hold with a small GRU?
Rule: research log 2026-12-29 (e0269a5, written before this script). Code of the network: irp.gru_decoder.

    python scripts/run_gru_decoder.py --stage check  --workers 4    # ridge and MLP through the new code = saved (1e-9)
    python scripts/run_gru_decoder.py --stage source --workers 4    # settings and entry check, source day only
    python scripts/run_gru_decoder.py --stage later  --workers 4    # the final days, for monkeys that are fit to test

Each stage refuses to start before the one above it is finished. Memory-safe: spawn pool, 1 thread per worker,
finished jobs are skipped on a re-run. Helpers shared with the MLP test come from run_mlp_decoder.
Outputs: results/gru_decoder/ (checks/, source_day/, later_days/), docs/figures/gru_decoder.png.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_mlp_decoder as rm  # noqa: E402
import run_mmd_recheck as rc  # noqa: E402
import run_robustness_tuning as rt  # noqa: E402

from irp import adapters as ad, calib, gru_decoder as gru, layout_test as lt, mlp_decoder as mlp, model  # noqa: E402
from irp import own_settings as own, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEYS, ADAPTERS, TOL = rt.MONKEYS, rt.ADAPTERS, rt.TOL
GRU_COLOR = "#1f5fa8"


# ---------------------------------------------------------------- workers
def fold_job(job):
    """One time block and one penalty of one source day: every length and start."""
    monkey, fold, penalty, frozen = job
    s = model.load(sessions.source(monkey), load_paths())
    return job, gru.fold_scores(s.X, s.V, s.n_hist, frozen, fold, penalty), rc.peak_mb()


def day_job(job):
    """Per-direction test MSE / V_S of every frozen 4-direction subset of one final day.
    kind 'old': ridge and the saved MLPs (check stage); 'gru': the frozen GRUs. All read the same adapted scores."""
    name, monkey, kind, frozen, net_file = job
    paths = load_paths()
    s0 = model.load(sessions.source(monkey), paths)
    dec = model.Decoder(**frozen).fit_session(s0)
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)
    V_S = float((s0.V ** 2).sum(-1).mean())
    s = model.load(name, paths)
    X, d, n_hist = dec.session_X(s), s.direction, s.n_hist
    test = chronological_halves(len(d))[1]
    y = s.V[test]
    nets = joblib.load(net_file)

    def predict(adapter):
        Z = adapter._scores(X)[test]
        if kind == "gru":
            return {f"gru{n.start}": n.predict(Z) for n in nets}
        F = model.lagged(Z, n_hist)
        return {"ridge": mlp.ridge_readout(dec, F)} | {f"mlp{n.start}": n.predict(F) for n in nets}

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


def save_config(out, frozen, **more):
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        rule_commit="e0269a5", code_commit=commit, torch=gru.torch.__version__, frozen=frozen,
        penalties=gru.PENALTIES, passes=gru.PASSES, starts=gru.STARTS, hidden=gru.HIDDEN,
        learning_rate=gru.LEARNING_RATE, batch_trials=gru.BATCH_TRIALS, max_grad_norm=gru.MAX_GRAD_NORM,
        penalty_divisor=gru.PENALTY_DIVISOR, **more), indent=2), encoding="utf-8")


# ---------------------------------------------------------------- stages
def stage_check(res, root, frozen, workers):
    """Checks 1 and 2 of the rule."""
    out, t0, old = root / "checks", time.time(), res / "mlp_decoder"
    (out / "days").mkdir(parents=True, exist_ok=True)
    jobs = [(n, m, "old", frozen, str(old / "source_day" / f"{m}_mlp.joblib"))
            for m in MONKEYS for n in sessions.final(m)]
    peak = rm.run_pool(day_job, jobs, lambda j: out / "days" / f"{j[0]}.csv", workers)
    dirs = {j[0]: pd.read_csv(out / "days" / f"{j[0]}.csv") for j in jobs}
    ridge_saved = rt.saved_measures(res).set_index(["monkey", "session"])
    mlp_saved = pd.read_csv(old / "later_days" / "per_day_and_start.csv").set_index(["monkey", "start", "session"])
    rows = []
    for m in MONKEYS:
        names = sessions.final(m)
        reads = [("ridge", "ridge", ridge_saved.loc[m])] + [
            (f"mlp start {i}", f"mlp{i}", mlp_saved.loc[(m, i)]) for i in mlp.STARTS]
        for label, read, saved in reads:
            new = pd.concat([rm.day_measures(dirs[n], read) for n in names]).reindex(names)
            for q in ("D_s means", "D_s offset"):
                diff = np.abs(new[q].to_numpy() - saved[q].reindex(names).to_numpy())
                rows.append(dict(monkey=m, decoder=label, check=q, n=len(names), max_abs_diff=float(diff.max())))
        s = model.load(sessions.source(m), load_paths())
        r2 = np.mean([mlp.fold_scores(s.X, s.V, s.n_hist, frozen, f, penalties=()).r2.iloc[0]
                      for f in range(model.N_FOLDS)])
        rows.append(dict(monkey=m, decoder="ridge", check="source-day R²", n=model.N_FOLDS,
                         max_abs_diff=abs(r2 - rt.saved_cv_r2(res)[m])))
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
        return out / "cv" / f"{j[0]}_{j[1]}_{j[2]:g}.csv"

    jobs = [(m, f, a, frozen) for m in MONKEYS for f in range(model.N_FOLDS) for a in gru.PENALTIES]
    peak = rm.run_pool(fold_job, jobs, path_of, workers)
    r2_ridge, rows = rt.saved_cv_r2(res), []
    r2_mlp = pd.read_csv(res / "mlp_decoder" / "source_day" / "source_day.csv").set_index("monkey").r2_mlp
    for m in MONKEYS:
        cv = pd.concat([pd.read_csv(path_of(j)) for j in jobs if j[0] == m])
        c = mlp.choose(cv, "gru", passes=gru.PASSES)
        s = model.load(sessions.source(m), load_paths())
        dec = model.Decoder(**frozen).fit_session(s)
        Z = ad.make("none", dec)._scores(dec.session_X(s))
        nets = [gru.GRUReadout(c["penalty"], c["passes"], i).fit(Z, s.V, s.n_hist) for i in gru.STARTS]
        joblib.dump(nets, out / f"{m}_gru.joblib")
        rows.append(dict(monkey=m, penalty=c["penalty"], passes=c["passes"], edge=c["edge"], r2_gru=c["r2"],
                         r2_mlp=r2_mlp[m], r2_ridge=r2_ridge[m], pass_mark=r2_ridge[m] - mlp.MAX_R2_GAP,
                         fit_to_test=mlp.fit_to_test(c["r2"], r2_ridge[m]),
                         memory_share=np.mean([gru.memory_share(n, Z) for n in nets])))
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
    jobs = [(n, m, "gru", frozen, str(root / "source_day" / f"{m}_gru.joblib"))
            for m in fit for n in sessions.final(m)]
    peak = rm.run_pool(day_job, jobs, lambda j: out / "days" / f"{j[0]}.csv", workers)
    starts = pd.concat([rm.day_measures(pd.read_csv(out / "days" / f"{j[0]}.csv"), f"gru{i}")
                        .assign(monkey=j[1], start=i) for j in jobs for i in gru.STARTS]).reset_index()
    starts.to_csv(out / "per_day_and_start.csv", index=False)
    idx = ["monkey", "session"]
    days = dict(gru=starts.drop(columns="start").groupby(idx, sort=False).mean(),              # the day is the unit
                mlp=pd.read_csv(res / "mlp_decoder" / "later_days" / "per_day_and_start.csv")
                .drop(columns="start").groupby(idx, sort=False).mean(),
                ridge=pd.read_csv(res / "mlp_decoder" / "checks" / "ridge_per_day.csv").set_index(idx))
    pd.concat(days, names=["decoder"]).to_csv(out / "per_day.csv")
    rows = []
    for a in ADAPTERS:
        q = f"D_s {a}"
        for m in MONKEYS:
            n_min = sessions.min_sessions(len(sessions.final(m)))
            for k in ("ridge", "mlp", "gru"):
                if k == "gru" and m not in fit:
                    rows.append(dict(adapter=a, monkey=m, decoder=k, label="INCONCLUSIVE"))
                    continue
                r = dict(adapter=a, monkey=m, decoder=k, **mlp.label(days[k].loc[m][q], n_min))
                if k == "gru":
                    same = [mlp.label(g[q], n_min)["label"] for _, g in starts[starts.monkey == m].groupby("start")]
                    r["starts_same_label"] = same.count(r["label"])
                rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(out / "summary.csv", index=False)
    answer = {a: mlp.overall(t[(t.adapter == a) & (t.decoder == "gru")].set_index("monkey").label.to_dict(), "GRU")
              for a in ADAPTERS}
    extra = pd.concat({k: v.groupby("monkey", sort=False).mean() for k, v in days.items()}, names=["decoder"])
    text = "\n".join(["EXPLORATORY: layout effect with a small GRU (D_s = harm spread4 - harm adjacent4)", "",
                      t.round(3).to_string(index=False), "", "means over days (descriptive):",
                      extra.round(3).to_string(), "", f"OVERALL (means update): {answer['means']}",
                      f"offset update (cannot change the answer): {answer['offset']}"])
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    figure(days, t, answer["means"], out / "gru_decoder.png")
    (REPO_ROOT / "docs" / "figures" / "gru_decoder.png").write_bytes((out / "gru_decoder.png").read_bytes())
    save_config(out, frozen, seconds=round(time.time() - t0), peak_mb=round(peak))


def figure(days, t, answer, path):
    """D_s per day for ridge, MLP and GRU, means and offset updates."""
    looks = (("ridge", -0.26, rm.RIDGE, "Ridge (straight line)"), ("mlp", 0.0, rm.MLP, "MLP (small network)"),
             ("gru", 0.26, GRU_COLOR, "GRU (network with memory)"))
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4), sharey=True)
    for ax, a in zip(axes, ADAPTERS):
        for i, m in enumerate(MONKEYS):
            for k, dx, color, name in looks:
                r = t[(t.adapter == a) & (t.monkey == m) & (t.decoder == k)].iloc[0]
                if r.label == "INCONCLUSIVE":
                    ax.text(i + dx, -0.02, "not\ntested", ha="center", va="top", fontsize=9, color=rm.MUTED)
                    continue
                g = days[k].loc[m][f"D_s {a}"]
                ax.scatter(i + dx + np.linspace(-0.07, 0.07, len(g)), g, s=20, color=color, alpha=0.4, lw=0, zorder=2)
                ax.errorbar(i + dx, r["mean"], yerr=[[r["mean"] - r.ci_low], [r.ci_high - r["mean"]]], fmt="D", ms=7,
                            color=color, mec="white", mew=0.8, lw=2.5, zorder=3, label=name if i == 0 else None)
        ax.axhline(0, color=rm.TEXT, lw=1)
        ax.set_xticks(range(4), [f"{m}\n{t[(t.adapter == a) & (t.monkey == m) & (t.decoder == 'gru')].label.iloc[0]}"
                                 for m in MONKEYS])
        ax.set_title(f"{a} update" + (" (decides the answer)" if a == "means" else " (reported next to it)"),
                     loc="left", fontsize=11, color=rm.TEXT)
        ax.grid(axis="y", color=rm.GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Harm of spread-out minus harm of neighbouring\n(× V_S, below 0 = spread-out is safer)")
    fig.legend(*axes[1].get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False)
    fig.suptitle(f"EXPLORATORY. {answer}\n(dots = days, diamonds = mean with 95% interval; labels are for the GRU)",
                 fontsize=11, color=rm.TEXT)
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
    stages[opt.stage](res, res / "gru_decoder", rm.frozen_settings(res), opt.workers)


if __name__ == "__main__":
    main()
