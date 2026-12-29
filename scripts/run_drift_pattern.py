"""EXPLORATORY (all monkeys already used; changes no verdict): is the drift pattern of earlier days similar later?
Rule: research log 2026-12-29 (7ba031c, written before this script). Calculations: irp.drift_pattern.

    python scripts/run_drift_pattern.py --stage check      # single-trial errors; no-update error = saved (1e-9)
    python scripts/run_drift_pattern.py --stage measure    # can the pattern be measured? (same-day halves only)
    python scripts/run_drift_pattern.py --stage compare    # earlier days against later days, labels, stop or go

Each stage refuses to start before the one above it is finished. One session is in memory at a time.
Outputs: results/drift_pattern/ (trials/, check1.csv, measurable.csv, similarity.csv, wrong_matches.csv, verdicts.csv,
descriptive.csv, summary.txt, config.json), docs/figures/drift_pattern.png.
"""
import argparse
import json
import subprocess
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import drift_pattern as dp, model, sessions
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import chronological_halves

MONKEYS, TOL, RULE = ("Chewie", "Mihili", "Jango", "Spike"), 1e-9, "7ba031c"
N_EARLY_MIHILI = 4                                                 # no development days: first four later days
BLUE, ORANGE, GREY, INK, MUTED = "#2a78d6", "#eb6834", "#b9b8b2", "#0b0b0b", "#52514e"


def early_later(m) -> tuple:
    dev, fin = sessions.development(m), sessions.final(m)
    return (dev, fin) if dev else (fin[:N_EARLY_MIHILI], fin[N_EARLY_MIHILI:])


def saved_none(res, name) -> pd.Series:
    """Saved no-update test MSE / V_S per direction (one value per direction in every fit)."""
    role, m = sessions.role(name), sessions.monkey_of(name)
    f = {"Jango": res / "jango_ds" / role / "batches" / f"{name}.csv",
         "Spike": res / "spike_ds" / role / "batches" / f"{name}_dirs.csv"}.get(
             m, res / "exploratory2" / "batches" / f"{name}_dir.csv")
    g = pd.read_csv(f).groupby("direction").mse_none
    if (g.max() - g.min()).max() > TOL:
        raise ValueError(f"{name}: saved no-update error differs between fits")
    return g.first()


# ---------------------------------------------------------------- stage check
def stage_check(res, out, paths):
    """Single-trial errors and activity of every day; check 1."""
    c = json.loads((res / "model" / "chosen.json").read_text(encoding="utf-8"))
    frozen = dict(standardise=c["standardise"], n_pca=c["n_pca"], alpha=c["alpha"])
    (out / "trials").mkdir(parents=True, exist_ok=True)
    rows = []

    def save(name, P, s, X, dec, A):
        e = dp.to_target_frame(dp.movement_mean(P - s.V, s.is_movement), A)
        act = dp.movement_mean(np.sqrt(np.asarray(X, float)[:, s.n_hist:][..., dec.keep_]), s.is_movement)
        np.savez(out / "trials" / f"{name}.npz", error=e, activity=act, direction=s.direction)

    for m in MONKEYS:
        s0 = model.load(sessions.source(m), paths)
        dec = model.Decoder(**frozen).fit_session(s0)
        A = dp.frame(s0.V, s0.direction, s0.is_movement)
        V_S = float((s0.V ** 2).sum(-1).mean())
        save(s0.name, dp.held_out_predictions(s0.X, s0.V, s0.n_hist, frozen), s0, dec.session_X(s0), dec, A)
        del s0
        for name in sum(early_later(m), []):
            s = model.load(name, paths)
            P, X = dec.predict_session(s), dec.session_X(s)
            save(name, P, s, X, dec, A)
            test = chronological_halves(len(s.direction))[1]
            se = ((s.V[test] - P[test]) ** 2).sum(-1).mean(1) / V_S
            new = np.array([se[s.direction[test] == k].mean() for k in range(8)])
            rows.append(dict(monkey=m, session=name, max_abs_diff=np.abs(new - saved_none(res, name).to_numpy()).max()))
            print(f"{name}: {rows[-1]['max_abs_diff']:.1e}", flush=True)
    t = pd.DataFrame(rows)
    t["ok"] = t.max_abs_diff <= TOL                                # NaN also fails
    t.to_csv(out / "check1.csv", index=False)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT)
    (out / "config.json").write_text(json.dumps(dict(
        rule_commit=RULE, code_commit=commit.stdout.strip(), frozen=frozen, splits=len(dp.SPLITS), line=dp.LINE,
        days={m: dict(zip(("earlier", "later"), early_later(m))) for m in MONKEYS}), indent=2), encoding="utf-8")
    if not t.ok.all() or len(t) != 49:
        sys.exit("STOP: check 1 failed")
    print(f"check 1 passed: {len(t)} days, largest difference {t.max_abs_diff.max():.1e}")


def read(out, name, what="error"):
    z = np.load(out / "trials" / f"{name}.npz")
    return z[what], z["direction"]


def monkey_data(out, m, what="error"):
    e, later = early_later(m)
    return read(out, sessions.source(m), what), [read(out, n, what) for n in e], \
        {n: read(out, n, what) for n in later}


# ---------------------------------------------------------------- stage measure
def stage_measure(out):
    if not (out / "check1.csv").exists() or not pd.read_csv(out / "check1.csv").ok.all():
        sys.exit("run --stage check first")
    rows = []
    for m in MONKEYS:
        src, early, later = monkey_data(out, m)
        r = {n: dp.same_day([x], src) for n, x in later.items()}
        e = dp.same_day(early, src)
        rows.append(dict(monkey=m, later_days=len(r), same_day_later=np.mean(list(r.values())),
                         lowest_later=min(r.values()), highest_later=max(r.values()), same_day_early=e,
                         measurable=dp.measurable(list(r.values()), e)))
        pd.Series(r, name="same_day").rename_axis("session").to_csv(out / f"same_day_{m}.csv")
    t = pd.DataFrame(rows)
    t.to_csv(out / "measurable.csv", index=False)
    print(t.round(3).to_string(index=False))


# ---------------------------------------------------------------- stage compare
def stage_compare(out):
    if not (out / "measurable.csv").exists():
        sys.exit("run --stage measure first")
    can = pd.read_csv(out / "measurable.csv").set_index("monkey").measurable
    sims, wrong, verd, desc = [], [], [], []
    for m in MONKEYS:
        src, early, later = monkey_data(out, m)
        nsrc, nearly, nlater = monkey_data(out, m, "activity")
        for n, x in later.items():
            sims.append(dict(monkey=m, session=n, days=sessions.days_since_source(n),
                             similarity=dp.across_days(early, x, src),
                             nothing_removed=dp.across_days(early, x, src, clean=lambda p: p),
                             activity=dp.across_days(nearly, nlater[n], nsrc, clean=dp.remove_shift)))
        w = [np.mean([dp.across_days(early, x, src, steps=j) for x in later.values()]) for j in range(1, 8)]
        wrong += [dict(monkey=m, turned_deg=45 * j, mean=v) for j, v in enumerate(w, 1)]
        g = pd.DataFrame([r for r in sims if r["monkey"] == m])
        verd.append(dict(monkey=m, **dp.label(g.similarity, w, can[m], sessions.min_sessions(len(g)))))
        desc.append(dict(monkey=m, similarity=g.similarity.mean(), nothing_removed=g.nothing_removed.mean(),
                         activity=g.activity.mean(), rho_with_days=g.similarity.corr(g.days, method="spearman")))
    sims, wrong, verd, desc = map(pd.DataFrame, (sims, wrong, verd, desc))
    for t, f in ((sims, "similarity"), (wrong, "wrong_matches"), (verd, "verdicts"), (desc, "descriptive")):
        t.to_csv(out / f"{f}.csv", index=False)
    text = "\n\n".join([verd.round(3).to_string(index=False), "DECISION: " + dp.decision(verd.label),
                        sims.round(3).to_string(index=False), wrong.pivot(index="monkey", columns="turned_deg",
                        values="mean").round(3).to_string(), desc.round(3).to_string(index=False)])
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    figure(out, sims, wrong, verd)


def figure(out, sims, wrong, verd):
    """Top: arrows of the earlier days and of the mean later day. Bottom: similarity of each later day."""
    fig, ax = plt.subplots(2, 4, figsize=(14, 7.6), dpi=200, facecolor="white", height_ratios=[1.25, 1])
    for i, m in enumerate(MONKEYS):
        src, early, later = monkey_data(out, m)
        s = dp.dir_mean(*src)
        pats = [dp.remove_shared(np.mean([dp.dir_mean(*x) for x in xs], axis=0) - s)
                for xs in (early, list(later.values()))]
        a = ax[0, i]
        a.add_patch(plt.Circle((0, 0), 1, fill=False, ec="#dddcd6"))
        for p, c in zip(pats, (BLUE, ORANGE)):
            p = p * 0.45 / np.sqrt((p ** 2).sum(1).mean())
            for k in range(8):
                a.annotate("", xy=dp.OUT[k] + p[k], xytext=dp.OUT[k],
                           arrowprops=dict(arrowstyle="-|>", lw=2, color=c, shrinkA=0, shrinkB=0))
        a.plot(*dp.OUT.T, "o", ms=5, color="#898781")
        a.set(xlim=(-1.9, 1.9), ylim=(-1.9, 1.9), aspect="equal")
        a.axis("off")
        v = verd[verd.monkey == m].iloc[0]
        a.set_title(f"{m}: {v.label}", fontsize=13, weight="bold", color=INK)
        b, g = ax[1, i], sims[sims.monkey == m]
        b.axhline(0, color=GREY, lw=1)
        b.axhline(dp.LINE, color=MUTED, lw=1, ls="--")
        b.plot(range(len(g)), g.similarity, "o", ms=8, color=ORANGE)
        b.plot([-.4, len(g) - .6], [v["mean"]] * 2, color=INK, lw=2)
        b.set(ylim=(-1.05, 1.05), xticks=range(len(g)), xticklabels=g.days, xlabel="later day (days since day 0)")
        b.tick_params(labelsize=8, colors=MUTED)
        b.spines[["top", "right"]].set_visible(False)
        b.text(.98, .03, f"average {v['mean']:.2f}\nbest wrong match {v.best_wrong:.2f}", transform=b.transAxes,
               ha="right", va="bottom", fontsize=9, color=INK)
    ax[1, 0].set_ylabel("similarity to the earlier days")
    fig.suptitle(f"Does the drift pattern of earlier days come back later?  {dp.decision(verd.label)}   (EXPLORATORY)",
                 fontsize=15, color=INK)
    fig.text(.5, .925, "Top: blue = earlier days, orange = average of the later days (each scaled to the same size).   "
             "Bottom: one dot per later day, black line = average, dashed = 0.5", ha="center", fontsize=10, color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, .92))
    for f in (out / "drift_pattern.png", REPO_ROOT / "docs" / "figures" / "drift_pattern.png"):
        fig.savefig(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("check", "measure", "compare"), required=True)
    stage = ap.parse_args().stage
    paths = load_paths()
    res = paths["results_root"]
    out = res / "drift_pattern"
    if stage == "check":
        stage_check(res, out, paths)
    else:
        (stage_measure if stage == "measure" else stage_compare)(out)


if __name__ == "__main__":
    main()
