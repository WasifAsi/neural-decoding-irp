"""Phase 2 (analysis A): coverage pilot and Gate N on the Chewie development sessions.

Rules: research log "Gate N rule v1" (committed c1803f1; FAIL) and "Gate N rule v2" (v1 + Gaussian
smoothing, SD 2 bins) = irp.coverage.GATE_N_RULES. Choose with --rule (default v1).
For each development session, 100 random balanced split-halves (seeds 0..99): in each half,
D(d) = coverage(A) − coverage(B) for the 8 omitted directions; per split, Spearman rho(D1, D2) and
sign agreement. Decision uses k = 6 only; k = 2, 4, 8 are sensitivity. Chance reference: D2
shuffled across directions (reported, not part of the rule).

Usage:
    python scripts/run_coverage_pilot.py --session Chewie_20160928_001   # pilot of the code, prints only
    python scripts/run_coverage_pilot.py                                  # all 5 development sessions -> Gate N v1
    python scripts/run_coverage_pilot.py --rule v2                        # rule v2 -> results/coverage_pilot_v2/

Writes (all sessions run) to results/coverage_pilot/:
    D_values.csv          session, k, split, half, omitted direction, coverage A, coverage B, D
    D_full.csv            the same on full-session balanced means (no split), descriptive
    splits.csv            per session, k, split: rho, sign agreement, chance rho/agreement
    session_summary.csv   per session and k: medians, IQR, pass/fail (k = 6 decides)
    gate_n.txt            the decision
and docs/figures/coverage_D_half1_vs_half2.png, coverage_reliability_per_session.png.
"""
import argparse
import shutil
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import coverage as cv
from irp import data, sessions
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import direction_means, split_half_means

MONKEY = "Chewie"
RULE, RULE_NAME = cv.GATE_N, "v1"  # set from --rule in main()
K_ALL = (RULE["k"],) + cv.K_SENSITIVITY
COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BLUE, ORANGE, TEXT, MUTED, GRID = "#257de0", "#f47230", "#1f1f1f", "#6b6b6b", "#e6e6e6"


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def coverage_rows(M, k, **meta):
    """One row per omitted direction: coverage of A and B and D (NaN-flagged values kept)."""
    rows = []
    for d in range(8):
        A, B = cv.matched_sets(d)
        ca, cb = cv.coverage(M, A, d, k), cv.coverage(M, B, d, k)
        rows.append(dict(**meta, k=k, omitted=d, omitted_deg=45 * d, cov_A=ca, cov_B=cb, D=ca - cb))
    return rows


def run_session(name, root):
    """All splits and all k for one session. Returns (D rows, split rows, full-session rows, n_half)."""
    sessions.check_not_final(name)
    s = data.load_session(next(root.rglob(f"{name}.mat")))
    n_half = int(np.bincount(s.direction, minlength=8).min() // 2)
    meta = dict(session=name, date=s.date)
    sm = RULE.get("smooth_sd_bins")
    M_full, _ = direction_means(s, n_per_dir=2 * n_half, seed=0, smooth_sd_bins=sm)
    full = [r for k in K_ALL for r in coverage_rows(M_full, k, **meta)]
    D_rows, split_rows = [], []
    rng = np.random.default_rng(12345)                              # chance reference only
    for seed in range(RULE["n_splits"]):
        M1, M2, _ = split_half_means(s, seed=seed, n_per_dir=n_half, smooth_sd_bins=sm)
        perm = rng.permutation(8)
        for k in K_ALL:
            r1 = coverage_rows(M1, k, **meta, split=seed, half=1)
            r2 = coverage_rows(M2, k, **meta, split=seed, half=2)
            D_rows += r1 + r2
            D1, D2 = np.array([r["D"] for r in r1]), np.array([r["D"] for r in r2])
            rho, agree, n_used = cv.split_half_reliability(D1, D2)
            rho0, agree0, _ = cv.split_half_reliability(D1, D2[perm])
            split_rows.append(dict(**meta, k=k, split=seed, rho=rho, sign_agree=agree, n_used=n_used,
                                   rho_chance=rho0, sign_agree_chance=agree0))
    return D_rows, split_rows, full, n_half


def summarise(splits, n_halves):
    rows = []
    for (name, date_, k), g in splits.groupby(["session", "date", "k"]):
        rows.append(dict(
            session=name, date=date_, k=k, n_per_dir_per_half=n_halves[name], n_splits=len(g),
            rho_median=g.rho.median(), rho_q25=g.rho.quantile(.25), rho_q75=g.rho.quantile(.75),
            sign_median=g.sign_agree.median(), sign_q25=g.sign_agree.quantile(.25),
            sign_q75=g.sign_agree.quantile(.75),
            rho_chance_median=g.rho_chance.median(), sign_chance_median=g.sign_agree_chance.median(),
            n_nan_splits=int(g.rho.isna().sum()), min_directions_used=int(g.n_used.min()),
            passes=cv.gate_n_session_passes(g.rho, g.sign_agree, RULE),
            decides_gate=(k == RULE["k"])))
    return pd.DataFrame(rows).sort_values(["k", "date"])


def plot_scatter(Dv, out_path):
    """D in half 1 vs half 2 at k = 6: one panel per session, 100 splits × 8 directions."""
    k = RULE["k"]
    d6 = Dv[Dv.k == k].pivot_table(index=["date", "split", "omitted"], columns="half", values="D").reset_index()
    dates = sorted(d6.date.unique())
    lim = np.nanmax(np.abs(d6[[1, 2]].to_numpy())) * 1.05
    fig, axes = plt.subplots(1, len(dates), figsize=(3.3 * len(dates), 3.9), sharex=True, sharey=True)
    for ax, dt in zip(np.atleast_1d(axes), dates):
        g = d6[d6.date == dt]
        ax.axhline(0, color=MUTED, lw=0.8)
        ax.axvline(0, color=MUTED, lw=0.8)
        ax.plot([-lim, lim], [-lim, lim], color=MUTED, lw=0.8, ls="--")
        for d in range(8):
            h = g[g.omitted == d]
            ax.scatter(h[1], h[2], s=8, color=COLOURS[d], alpha=0.25, lw=0, zorder=2)
            ax.scatter(h[1].mean(), h[2].mean(), s=60, color=COLOURS[d], edgecolor="white", lw=1.5, zorder=3,
                       label=f"{45 * d}°")
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal")
        ax.set_title(dt, fontsize=9, color=TEXT)
        ax.set_xlabel("D, half 1", color=TEXT)
        style(ax)
    np.atleast_1d(axes)[0].set_ylabel("D, half 2", color=TEXT)
    np.atleast_1d(axes)[-1].legend(frameon=False, fontsize=7, title="omitted", title_fontsize=7,
                                   loc="center left", bbox_to_anchor=(1.0, 0.5))
    fig.suptitle(f"Gate N {RULE_NAME}: coverage difference D = coverage(A) − coverage(B), k = {k}: half 1 vs half 2 "
                 "(small dots: 100 splits; large dots: mean per direction)", fontsize=9, color=TEXT)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def plot_reliability(splits, summary, out_path):
    k = RULE["k"]
    sp = splits[splits.k == k]
    sm = summary[summary.k == k].set_index("date")
    dates = sorted(sp.date.unique())
    x = np.arange(len(dates))
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, col, chance, thr, lab in ((axes[0], "rho", "rho_chance", RULE["rho_min"], "Spearman ρ(D half 1, D half 2)"),
                                      (axes[1], "sign_agree", "sign_agree_chance", RULE["sign_min"],
                                       "share of directions with the same sign of D")):
        vals = [sp[sp.date == d][col].dropna() for d in dates]
        nulls = [sp[sp.date == d][chance].dropna() for d in dates]
        for xi, v, n0 in zip(x, vals, nulls):
            ax.errorbar(xi + 0.12, n0.median(), yerr=[[n0.median() - n0.quantile(.25)], [n0.quantile(.75) - n0.median()]],
                        fmt="o", ms=7, color=MUTED, mfc="white", mew=1.5, elinewidth=1.2, zorder=3)
            ax.errorbar(xi - 0.12, v.median(), yerr=[[v.median() - v.quantile(.25)], [v.quantile(.75) - v.median()]],
                        fmt="o", ms=9, color=BLUE, mec="white", mew=2, elinewidth=1.8, zorder=4)
        ax.axhline(thr, color=ORANGE, lw=2, ls="--", zorder=2)
        ax.annotate(f"pass line {thr}", (x[-1] + 0.35, thr), xytext=(0, 3), textcoords="offset points",
                    ha="right", fontsize=8, color=TEXT)
        ax.set_xticks(x, [f"{d[5:]}\n{'PASS' if sm.loc[d, 'passes'] else 'fail'}" for d in dates])
        ax.set_ylabel(lab, color=TEXT)
        ax.set_xlim(-0.5, len(dates) - 0.5)
        style(ax)
    axes[0].set_ylim(-1.05, 1.05)
    axes[1].set_ylim(-0.02, 1.05)
    axes[0].plot([], [], "o", ms=9, color=BLUE, mec="white", mew=2, label="real halves (median, 25–75%)")
    axes[0].plot([], [], "o", ms=7, color=MUTED, mfc="white", mew=1.5, label="chance: half 2 shuffled")
    axes[0].legend(frameon=False, fontsize=8, loc="lower left")
    n_pass = int(sm.passes.sum())
    verdict = "PASS" if n_pass >= RULE["sessions_min"] else "FAIL"
    fig.suptitle(f"Gate N {RULE_NAME} (k = {k}, 100 split-halves per session): {n_pass} of {len(dates)} sessions pass "
                 f"(need {RULE['sessions_min']}) → {verdict}", fontsize=10, color=TEXT)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session", help="run one development session only (prints, writes nothing)")
    ap.add_argument("--rule", choices=sorted(cv.GATE_N_RULES), default="v1", help="Gate N rule version")
    args = ap.parse_args()
    global RULE, RULE_NAME
    RULE, RULE_NAME = cv.GATE_N_RULES[args.rule], args.rule
    tag = "" if args.rule == "v1" else f"_{args.rule}"
    print(f"Gate N rule {args.rule}: {RULE}")
    paths = load_paths()
    names = [args.session] if args.session else sessions.development(MONKEY)
    warnings.simplefilter("always", RuntimeWarning)

    D_rows, split_rows, full_rows, n_halves = [], [], [], {}
    for name in names:
        with warnings.catch_warnings(record=True) as w:
            d, sp, fu, n = run_session(name, paths["data_root"])
        n_flag = sum("undefined" in str(x.message) for x in w)
        D_rows += d
        split_rows += sp
        full_rows += fu
        n_halves[name] = n
        print(f"{name}: {n} trials per direction per half, {RULE['n_splits']} splits, "
              f"flagged (NaN) coverages: {n_flag}")
    Dv, splits = pd.DataFrame(D_rows), pd.DataFrame(split_rows)
    summary = summarise(splits, n_halves)

    cols = ["date", "k", "n_per_dir_per_half", "rho_median", "rho_q25", "rho_q75", "sign_median",
            "rho_chance_median", "sign_chance_median", "n_nan_splits", "passes"]
    k = RULE["k"]
    print(f"\nDecision (k = {k}):")
    print(summary[summary.k == k][cols].round(3).to_string(index=False))
    print("\nSensitivity only (cannot change a FAIL into a PASS):")
    print(summary[summary.k != k][cols].round(3).to_string(index=False))
    if args.session:
        print("\nSingle-session pilot: nothing written; run without --session for Gate N.")
        return

    n_pass = int(summary[summary.k == k].passes.sum())
    verdict = "PASS" if n_pass >= RULE["sessions_min"] else "FAIL"
    out = paths["results_root"] / f"coverage_pilot{tag}"
    out.mkdir(parents=True, exist_ok=True)
    Dv.to_csv(out / "D_values.csv", index=False)
    pd.DataFrame(full_rows).to_csv(out / "D_full.csv", index=False)
    splits.to_csv(out / "splits.csv", index=False)
    summary.to_csv(out / "session_summary.csv", index=False)
    (out / "gate_n.txt").write_text(
        f"Gate N rule {args.rule} {RULE}\nsessions passing at k = {k}: {n_pass} of {len(names)}\n"
        f"GATE N: {verdict}\n", encoding="utf-8")
    figs = [out / f"coverage_D_half1_vs_half2{tag}.png", out / f"coverage_reliability_per_session{tag}.png"]
    plot_scatter(Dv, figs[0])
    plot_reliability(splits, summary, figs[1])
    for f in figs:
        shutil.copy(f, REPO_ROOT / "docs" / "figures" / f.name)
    print(f"\nSessions passing at k = {k}: {n_pass} of {len(names)} (need {RULE['sessions_min']})")
    print(f"GATE N: {verdict}")
    print(f"Wrote {out}; figures copied to docs/figures/")


if __name__ == "__main__":
    main()
