"""Retrospective audit of the mean signed ΔPD = +6.8° (research log: rule of 2026-12-19, written first).

Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §10).
On the final sessions this is a pre-registered test (FROZEN.md §10, rule e5026cb), S2 needs >= 5/6 or >= 8/10.

    python scripts/run_pd_shift_audit.py [--monkey Chewie|Mihili --role development|final]
    (needs scripts/run_tuning.py --r2-min 0.10 with the same --monkey / --role first)

Step 2  per-session and pooled signed ΔPD from results/tuning/pd_change.csv (no spikes needed)
Step 3  within-day controls: chronological halves and a random balanced split, source + target days
Step 4  reach angle (onset -> onset + 500 ms) in the source day's target frame, per direction
Step 5  robustness: (a) fixed source-day channel set, (b) R² >= 0.20, (c) depth-weighted

Outputs in results/pd_shift_audit/ (development) or results/final/<monkey>/pd_shift_audit/: session_dpd.csv, within_day.csv, reach_angles.csv,
robustness.csv, verdict.txt, config.json, pd_shift_audit.png (copied to docs/figures/).
"""
import json
import shutil
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import data, pd_audit, sessions, tuning
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import chronological_halves, split_half_indices

MONKEY = "Chewie"
SOURCE = sessions.source(MONKEY)
TARGETS = sessions.development(MONKEY)
PLAN = sessions.run_plan([])                       # replaced in main() by the command line
R2_MIN = 0.10
SEED = 0
BLUE, ORANGE, GREEN, TEXT, MUTED, GRID = "#257de0", "#f47230", "#2a9d5c", "#1f1f1f", "#6b6b6b", "#e6e6e6"


# ---------------------------------------------------------------- step 2 / 5
def dpd_summary(chg, mask, weight=None, label="main"):
    """Per-session table + pooled (mean of session means, two-stage CI) for the rows in mask."""
    rows, groups, wts = [], [], []
    for k, (name, g) in enumerate(chg[mask].groupby("session", sort=True)):
        x = g["dpd"].to_numpy()
        w = None if weight is None else weight[g.index].to_numpy()
        m, lo, hi = pd_audit.bootstrap_mean_ci(x, w, seed=SEED + k)
        rows.append(dict(variant=label, session=name, date=g["date"].iloc[0],
                         days_since_source=int(g["days_since_source"].iloc[0]), n=len(x),
                         mean=m, ci_lo=lo, ci_hi=hi, median=float(np.median(x)),
                         circ_mean=pd_audit.circ_mean_deg(x, w)))
        groups.append(x)
        wts.append(np.ones_like(x) if w is None else w)
    pooled = pd_audit.hierarchical_mean_ci(groups, wts, seed=SEED)
    tab = pd.DataFrame(rows)
    allx, allw = np.concatenate(groups), np.concatenate(wts)
    summary = dict(variant=label, n=int(len(allx)), pooled_mean=pooled[0], ci_lo=pooled[1], ci_hi=pooled[2],
                   electrode_pooled_mean=float(np.sum(allw * allx) / allw.sum()),
                   n_positive=int((tab["mean"] > 0).sum()), n_negative=int((tab["mean"] < 0).sum()))
    return tab, summary


# ---------------------------------------------------------------- step 3 / 4
def reach_displacement(sel, move_ms=data.MOVE_MS):
    """(n, 2) cursor displacement from movement onset to onset + move_ms, kept trials."""
    b = sel["b"]
    t, pos = b["t"], b["pos"]
    s = np.searchsorted(t, sel["onset"])
    e = s + int(round(move_ms / 1000 / b["dt"]))
    return (pos[:, e] - pos[:, s]).T


def within_and_reach(paths):
    files = {p.stem: p for p in paths["data_root"].rglob(f"{MONKEY}_*.mat")}
    within_rows, reach_rows, A_src = [], [], None
    for name in [SOURCE] + TARGETS:
        sessions.check_not_final(name)                       # guard: final sessions only once FROZEN.md is frozen
        s = data.load_session(files[name])
        sel = data.select_trials(files[name])
        assert np.array_equal(sel["trial_id"], s.trial_id)
        rates = tuning.movement_rates(s)
        n = len(s.direction)
        h1, h2 = split_half_indices(s.direction, np.arange(n), seed=SEED)
        splits = {"chronological": chronological_halves(n), "random": (np.concatenate(h1), np.concatenate(h2))}
        for kind, (a, b) in splits.items():
            for v in pd_audit.split_dpd(rates, s.direction, a, b, R2_MIN):
                within_rows.append(dict(session=name, date=s.date, split=kind, dpd=v))
        disp = reach_displacement(sel)
        if name == SOURCE:
            A_src, r2 = data.fit_frame_map(s.direction, disp)
            print(f"source frame map R² = {r2:.3f}")
        ang = pd_audit.reach_angles(disp, A_src)
        means = pd_audit.direction_circ_means(ang, s.direction)
        for d in range(data.N_DIRS):
            reach_rows.append(dict(session=name, date=s.date, days_since_source=sessions.days_since_source(name),
                                   direction=d, target_deg=45 * d, n=int((s.direction == d).sum()),
                                   reach_circ_mean=means[d]))
        print(f"{name}: {n} trials")
    reach = pd.DataFrame(reach_rows)
    src = reach[reach.session == SOURCE].set_index("direction")["reach_circ_mean"]
    reach["change_from_source"] = pd_audit.wrap180(reach["reach_circ_mean"] - reach["direction"].map(src))
    return pd.DataFrame(within_rows), reach


def within_summary(within):
    out, pooled = [], {}
    for kind, g in within.groupby("split"):
        groups = []
        for k, (name, gg) in enumerate(g.groupby("session", sort=True)):
            m, lo, hi = pd_audit.bootstrap_mean_ci(gg["dpd"].to_numpy(), seed=SEED + k)
            out.append(dict(split=kind, session=name, date=gg["date"].iloc[0], n=len(gg), mean=m, ci_lo=lo, ci_hi=hi,
                            median=float(gg["dpd"].median()), circ_mean=pd_audit.circ_mean_deg(gg["dpd"])))
            groups.append(gg["dpd"].to_numpy())
        pooled[kind] = pd_audit.hierarchical_mean_ci(groups, seed=SEED)
        out.append(dict(split=kind, session=f"POOLED ({len(TARGETS) + 1} days)", date="", n=int(len(g)), mean=pooled[kind][0],
                        ci_lo=pooled[kind][1], ci_hi=pooled[kind][2], median=float(g["dpd"].median()),
                        circ_mean=pd_audit.circ_mean_deg(g["dpd"])))
    return pd.DataFrame(out), pooled


# ---------------------------------------------------------------- figure
def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, axis="y", zorder=0)
    ax.set_axisbelow(True)
    ax.axhline(0, color=TEXT, lw=1)


def ci_plot(ax, labels, m, lo, hi, color, pooled_idx=None):
    x = np.arange(len(labels))
    for i in x:
        c = TEXT if i == pooled_idx else color
        ax.errorbar(i, m[i], yerr=[[m[i] - lo[i]], [hi[i] - m[i]]], fmt="o", ms=7, color=c,
                    mec="white", mew=1.5, elinewidth=1.8, capsize=0, zorder=3)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)


def figure(main_tab, main_sum, wtab, reach_sess, rob, label, out_path):
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    ax = axes[0, 0]
    labs = [f"{d[5:]}\n+{k} d" for d, k in zip(main_tab.date, main_tab.days_since_source)] + ["pooled"]
    ci_plot(ax, labs, np.r_[main_tab["mean"], main_sum["pooled_mean"]], np.r_[main_tab.ci_lo, main_sum["ci_lo"]],
            np.r_[main_tab.ci_hi, main_sum["ci_hi"]], BLUE, pooled_idx=len(main_tab))
    ax.set_title("A  Day vs source: mean signed ΔPD (95% CI)", fontsize=9, loc="left", color=TEXT)
    ax.set_ylabel("signed ΔPD (°, + = CCW)", color=TEXT)
    style(ax)

    ax = axes[0, 1]
    for kind, col, off in (("chronological", ORANGE, -0.15), ("random", GREEN, 0.15)):
        g = wtab[wtab.split == kind].reset_index(drop=True)
        x = np.arange(len(g)) + off
        ax.errorbar(x, g["mean"], yerr=[g["mean"] - g.ci_lo, g.ci_hi - g["mean"]], fmt="o", ms=6, color=col,
                    mec="white", mew=1.2, elinewidth=1.5, capsize=0, zorder=3, label=f"{kind} halves")
        dates = [d[5:] if d else "pooled" for d in g.date]
    ax.set_xticks(np.arange(len(dates)))
    ax.set_xticklabels(dates, fontsize=8)
    ax.set_title("B  Within-day control: half 2 − half 1 (95% CI)", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=8)
    style(ax)

    ax = axes[1, 0]
    ax.plot(reach_sess.days_since_source, reach_sess.reach_rotation, "o-", color=BLUE, ms=7, mec="white",
            label="reach rotation (mean over 8 directions)")
    ax.plot(main_tab.days_since_source, main_tab["mean"], "s--", color=MUTED, ms=6, mec="white",
            label="mean signed ΔPD (panel A)")
    ax.set_xlabel("days since source", color=TEXT)
    ax.set_ylabel("change from source (°, + = CCW)", color=TEXT)
    ax.set_title("C  Behaviour: does the reach itself rotate?", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=8)
    style(ax)

    ax = axes[1, 1]
    ci_plot(ax, [f"{v}\n(n={n})" for v, n in zip(rob.variant, rob.n)], rob.pooled_mean.to_numpy(),
            rob.ci_lo.to_numpy(), rob.ci_hi.to_numpy(), BLUE)
    ax.set_title("D  Robustness: pooled mean of session means (95% CI)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    fig.suptitle(f"ΔPD audit, {PLAN['label']} + source — verdict: {label}",
                 fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def main(argv=None):
    global MONKEY, SOURCE, TARGETS, PLAN
    PLAN = sessions.run_plan(argv, __doc__)
    MONKEY, SOURCE, TARGETS = PLAN["monkey"], PLAN["source"], PLAN["targets"]
    n, n_min = len(TARGETS), PLAN["n_min"]
    paths = load_paths()
    out = sessions.out_dir(paths["results_root"], "pd_shift_audit", PLAN)
    out.mkdir(parents=True, exist_ok=True)

    chg = pd.read_csv(sessions.out_dir(paths["results_root"], "tuning", PLAN) / "pd_change.csv").dropna(subset=["dpd"])
    assert sorted(chg.session.unique()) == sorted(TARGETS), "pd_change.csv is from another run"
    for name in chg.session.unique():
        sessions.check_not_final(name)
    tuned = chg["well_tuned_both"].astype(bool)
    print(f"check: {tuned.sum()} well-tuned pairs, electrode-pooled mean signed ΔPD "
          f"{chg.loc[tuned, 'dpd'].mean():+.2f}° (development log: +6.8°, 134 pairs)")

    main_tab, main_sum = dpd_summary(chg, tuned, label="main (R²≥0.10 both)")
    variants = [
        (main_tab, main_sum),
        dpd_summary(chg, chg.r2_source >= R2_MIN, label="(a) source-day set"),
        dpd_summary(chg, (chg.r2_source >= 0.20) & (chg.r2_dev >= 0.20), label="(b) R²≥0.20 both"),
        dpd_summary(chg, tuned, weight=np.sqrt(chg.depth_source * chg.depth_dev), label="(c) depth-weighted"),
    ]
    pd.concat([t for t, _ in variants]).to_csv(out / "session_dpd.csv", index=False)
    rob = pd.DataFrame([s for _, s in variants])
    rob.to_csv(out / "robustness.csv", index=False)

    within, reach = within_and_reach(paths)
    wtab, wpooled = within_summary(within)
    wtab.to_csv(out / "within_day.csv", index=False)
    reach.to_csv(out / "reach_angles.csv", index=False)
    reach_sess = (reach[reach.session != SOURCE].groupby(["session", "date", "days_since_source"])
                  ["change_from_source"].mean().rename("reach_rotation").reset_index())
    reach_pooled = float(reach_sess.reach_rotation.mean())

    pooled = (main_sum["pooled_mean"], main_sum["ci_lo"], main_sum["ci_hi"])
    label, crit = pd_audit.verdict(pooled, main_tab["mean"].to_numpy(), wpooled, reach_pooled, n_min)

    lines = [f"ΔPD audit (rule: research log 2026-12-19). {PLAN['label']} + source; S2 needs >= {n_min}/{n}.", "",
             "Step 2 (main, R² >= 0.10 both):", main_tab.round(2).to_string(index=False),
             f"pooled mean of session means {pooled[0]:+.2f}° [{pooled[1]:+.2f}, {pooled[2]:+.2f}]; "
             f"electrode-pooled {main_sum['electrode_pooled_mean']:+.2f}° (n = {main_sum['n']}); "
             f"signs: {main_sum['n_positive']} +, {main_sum['n_negative']} −", "",
             "Step 3 (within-day):", wtab.round(2).to_string(index=False), "",
             "Step 4 (reach rotation vs source, mean over 8 directions):", reach_sess.round(2).to_string(index=False),
             f"pooled reach rotation {reach_pooled:+.2f}°", "",
             "Step 5 (robustness):", rob.round(2).to_string(index=False), "",
             f"Criteria: {crit}", f"VERDICT: {label}"]
    text = "\n".join(lines)
    print("\n" + text)
    (out / "verdict.txt").write_text(text + "\n", encoding="utf-8")

    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, monkey=MONKEY, role=PLAN["role"], source=SOURCE, targets=TARGETS, n_min=n_min, r2_min=R2_MIN,
        n_boot=pd_audit.N_BOOT, seed=SEED, similar_frac=pd_audit.SIMILAR_FRAC, move_ms=data.MOVE_MS,
        input="results/tuning/pd_change.csv", reach_frame="source-day fit_frame_map",
        depth_weight="sqrt(depth_source * depth_dev)"), indent=2), encoding="utf-8")

    fig_path = out / "pd_shift_audit.png"
    figure(main_tab, main_sum, wtab, reach_sess, rob, label, fig_path)
    shutil.copy(fig_path, REPO_ROOT / "docs" / "figures" / sessions.figure_name("pd_shift_audit.png", PLAN))


if __name__ == "__main__":
    main()
