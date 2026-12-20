"""Phase 1 (analysis B): cosine tuning per electrode and preferred-direction (PD) drift.

Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §10):
--monkey Chewie|Mihili --role development|final (default Chewie development; outputs then in results/tuning/,
otherwise in results/final/<monkey>/tuning/ and the figures copied as docs/figures/final_<monkey>_tuning_*.png).

Stage A (no cut-off):   python scripts/run_tuning.py
    results/tuning/tuning_fits.csv   one row per session x electrode: b0, b1, b2, PD, depth, R²,
                                     shuffle-null R² (95th pct) and p-value, split-half PD difference
    results/tuning/r2_distribution.png  observed R² vs shuffled-label R² (chance)
    prints the R² distribution per session

Stage B (cut-off fixed): python scripts/run_tuning.py --r2-min 0.XX
    results/tuning/pd_change.csv     development vs source, per electrode; well-tuned = R² >= cut-off
                                     in BOTH sessions
    results/tuning/tuning_curves_example.png, pd_change_hist.png, pd_change_vs_days.png
    key figures copied to docs/figures/

Within-day noise floor: per session, PDs fitted on two random halves of the trials (balanced per
direction, irp.trajectories.split_half_indices); |ΔPD| between halves shows how much a PD "moves"
from noise alone (half the data per fit, so it overstates the noise of a full-session fit).
"""
import argparse
import shutil
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import data, sessions, tuning
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import split_half_indices

MONKEY = "Chewie"                       # Mihili has no development sessions
SOURCE = sessions.source(MONKEY)
TARGETS = sessions.development(MONKEY)
SOURCE_DATE = sessions.date_of(SOURCE)
PLAN = sessions.run_plan([])                       # replaced in main() by the command line
N_SHUFFLES = 1000
SEED = 0

BLUE, ORANGE, TEXT, MUTED, GRID = "#257de0", "#f47230", "#1f1f1f", "#6b6b6b", "#e6e6e6"


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------- stage A
def fit_session(s):
    """One row per electrode: cosine fit, shuffle null, split-half PD difference."""
    rates = tuning.movement_rates(s)                                      # (n, C)
    fit = tuning.fit_cosine(rates, s.direction)
    null = tuning.shuffle_r2(rates, s.direction, N_SHUFFLES, seed=SEED)   # (N_SHUFFLES, C)
    h1, h2 = split_half_indices(s.direction, np.arange(len(s.direction)), seed=SEED)
    f1 = tuning.fit_cosine(rates[np.concatenate(h1)], s.direction[np.concatenate(h1)])
    f2 = tuning.fit_cosine(rates[np.concatenate(h2)], s.direction[np.concatenate(h2)])
    with np.errstate(invalid="ignore"):
        p = (1 + (null >= fit["r2"]).sum(0)) / (1 + N_SHUFFLES)
    return pd.DataFrame(dict(
        session=s.name, date=s.date, role="source" if s.name == SOURCE else PLAN["role"],
        days_since_source=sessions.days_since_source(s.name), n_trials=len(s.direction),
        channel=s.channels, mean_sqrt_count=rates.mean(0),
        b0=fit["b0"], b1=fit["b1"], b2=fit["b2"], pd_deg=fit["pd_deg"], depth=fit["depth"], r2=fit["r2"],
        r2_null_p95=np.percentile(null, 95, axis=0), p_shuffle=p,
        pd_split_diff=tuning.pd_difference(f1["pd_deg"], f2["pd_deg"]),
    ))


def plot_r2_distribution(fits, null_pooled, out_path):
    fig, ax = plt.subplots(figsize=(7, 4.2))
    bins = np.linspace(0, max(0.8, fits["r2"].max() + 0.02), 41)
    ax.hist(fits["r2"].dropna(), bins=bins, color=BLUE, edgecolor="white", lw=1,
            label=f"observed ({len(fits)} electrode-sessions)", zorder=2)
    w = np.full(len(null_pooled), len(fits) / len(null_pooled))     # rescale to the same total
    ax.hist(null_pooled, bins=bins, weights=w, histtype="step", color=ORANGE, lw=2,
            label="shuffled direction labels (chance)", zorder=3)
    for q, ls in ((95, "--"), (99, ":")):
        v = np.percentile(null_pooled, q)
        ax.axvline(v, color=TEXT, ls=ls, lw=1)
        ax.annotate(f"chance {q}th pct = {v:.3f}", (v, ax.get_ylim()[1] * (0.9 if q == 95 else 0.78)),
                    xytext=(4, 0), textcoords="offset points", fontsize=8, color=TEXT)
    ax.set_xlabel("cosine-fit R² (single trials, movement period)", color=TEXT)
    ax.set_ylabel("electrode-sessions", color=TEXT)
    ax.set_title(f"{PLAN['label']} + source: how well does a cosine explain each electrode?",
                 fontsize=9, color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def stage_a(paths, out_dir):
    files = {p.stem: p for p in paths["data_root"].rglob(f"{MONKEY}_*.mat")}
    loaded, frames, null_all = {}, [], []
    for name in [SOURCE] + TARGETS:
        sessions.check_not_final(name)                  # guard: never load a final session here
        s = data.load_session(files[name])
        df = fit_session(s)
        null_all.append(tuning.shuffle_r2(tuning.movement_rates(s), s.direction, 100, seed=SEED + 1).ravel())
        frames.append(df)
        loaded[name] = s
        print(f"{name}: {len(s.direction)} trials, {len(s.channels)} electrodes")
    fits = pd.concat(frames, ignore_index=True)
    fits.to_csv(out_dir / "tuning_fits.csv", index=False)
    null_pooled = np.concatenate(null_all)
    null_pooled = null_pooled[np.isfinite(null_pooled)]
    plot_r2_distribution(fits, null_pooled, out_dir / "r2_distribution.png")
    return fits, null_pooled, loaded


def print_r2_summary(fits, null_pooled):
    q = [0.10, 0.25, 0.50, 0.75, 0.90]
    tab = fits.groupby("date")["r2"].quantile(q).unstack()
    tab.columns = [f"p{int(100 * c)}" for c in q]
    tab["p_shuffle<0.01"] = fits.groupby("date")["p_shuffle"].apply(lambda p: int((p < 0.01).sum()))
    tab["n"] = fits.groupby("date").size()
    print("\nR² per session (quantiles over electrodes):")
    print(tab.round(3).to_string())
    print(f"\nChance (shuffled labels, pooled): median {np.median(null_pooled):.4f}, "
          f"95th {np.percentile(null_pooled, 95):.4f}, 99th {np.percentile(null_pooled, 99):.4f}")
    for c in (0.05, 0.10, 0.15, 0.20, 0.30):
        per = fits.assign(ok=fits["r2"] >= c).pivot(index="channel", columns="date", values="ok")
        both = [(per[SOURCE_DATE] & per[d]).sum() for d in per.columns if d != SOURCE_DATE]
        print(f"cut-off R² >= {c:.2f}: {int((fits['r2'] >= c).sum()):4d} / {len(fits)} electrode-sessions; "
              f"well-tuned in source AND dev session: {min(both)}–{max(both)} electrodes")


# ---------------------------------------------------------------- stage B
def pd_change_table(fits, r2_min):
    src = fits[fits.role == "source"].set_index("channel")
    rows = []
    for name, dev in fits[fits.role != "source"].groupby("session"):
        dev = dev.set_index("channel")
        rows.append(pd.DataFrame(dict(
            session=name, date=dev["date"], days_since_source=dev["days_since_source"],
            pd_source=src["pd_deg"], pd_dev=dev["pd_deg"],
            dpd=tuning.pd_difference(src["pd_deg"], dev["pd_deg"]),
            r2_source=src["r2"], r2_dev=dev["r2"],
            depth_source=src["depth"], depth_dev=dev["depth"],
            well_tuned_both=(src["r2"] >= r2_min) & (dev["r2"] >= r2_min),
        )).reset_index())
    return pd.concat(rows, ignore_index=True)


def plot_example_curves(loaded, fits, channel, out_path):
    names = [SOURCE] + TARGETS
    ncol = -(-len(names) // 2)
    fig, axes = plt.subplots(2, ncol, figsize=(10 * ncol / 3, 5.6), sharey=True)
    th = np.linspace(0, 360, 181)
    for ax, name in zip(axes.ravel(), names):
        s = loaded[name]
        c = s.channels.index(channel)
        r = tuning.movement_rates(s)[:, c]
        m = np.array([r[s.direction == d].mean() for d in range(8)])
        se = np.array([r[s.direction == d].std(ddof=1) / np.sqrt((s.direction == d).sum()) for d in range(8)])
        fit = tuning.fit_cosine(r[:, None], s.direction)
        ax.plot(th, tuning.cosine_curve(fit, th, 0), color=BLUE, lw=2, zorder=2)
        ax.errorbar(np.arange(8) * 45, m, yerr=se, fmt="o", ms=6, color=TEXT, mfc="white", mew=1.5,
                    elinewidth=1, capsize=0, zorder=3)
        pd_ = fit["pd_deg"][0]
        ax.axvline(pd_, color=MUTED, ls="--", lw=1)
        row = fits[(fits.session == name) & (fits.channel == channel)].iloc[0]
        tag = "source" if name == SOURCE else f"+{row.days_since_source} d"
        ax.set_title(f"{s.date} ({tag})\nPD {pd_:.0f}°, R² {fit['r2'][0]:.2f}", fontsize=9, color=TEXT)
        ax.set_xticks(range(0, 361, 90))
        ax.set_xlim(-10, 370)
        style(ax)
    for ax in axes[1]:
        ax.set_xlabel("reach direction (°)", color=TEXT)
    for ax in axes[:, 0]:
        ax.set_ylabel("√spike count / bin\n(movement period)", color=TEXT)
    fig.suptitle(f"Example electrode {channel}: trial means ± SEM (dots) and cosine fit (line); "
                 "dashed = preferred direction", fontsize=10, color=TEXT)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def plot_hist(chg, noise, r2_min, out_path):
    ok = chg[chg.well_tuned_both]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    bins = np.arange(-180, 181, 10)
    ax.hist(ok["dpd"], bins=bins, color=BLUE, edgecolor="white", lw=1, zorder=2,
            label=f"{PLAN['role']} vs source ({len(ok)} electrode pairs, {len(TARGETS)} sessions)")
    w = np.full(len(noise), len(ok) / max(len(noise), 1))
    ax.hist(noise, bins=bins, weights=w, histtype="step", color=ORANGE, lw=2, zorder=3,
            label="within-day split halves (noise reference, rescaled)")
    ax.axvline(0, color=TEXT, lw=1)
    ax.set_xticks(range(-180, 181, 45))
    ax.set_xlabel("change in preferred direction, development − source (°)", color=TEXT)
    ax.set_ylabel("electrodes", color=TEXT)
    ax.set_title(f"Preferred-direction change, electrodes with R² ≥ {r2_min} in both sessions; "
                 f"median |ΔPD| = {ok['dpd'].abs().median():.1f}°", fontsize=9, color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def plot_vs_days(chg, noise_by_session, r2_min, out_path):
    ok = chg[chg.well_tuned_both].assign(adpd=lambda d: d["dpd"].abs())
    g = ok.groupby(["date", "days_since_source"])["adpd"]
    tab = pd.DataFrame(dict(median=g.median(), q25=g.quantile(0.25), q75=g.quantile(0.75), n=g.size())).reset_index()
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.errorbar(tab.days_since_source, tab["median"],
                yerr=[tab["median"] - tab.q25, tab.q75 - tab["median"]],
                fmt="o", ms=8, color=BLUE, mec="white", mew=2, elinewidth=1.5, capsize=0, zorder=3,
                label="median |ΔPD| vs source (bars: 25–75%)")
    for _, r in tab.iterrows():
        ax.annotate(f"{r.date[5:]}\nn={r.n}", (r.days_since_source, r.q75), xytext=(0, 4), ha="center",
                    va="bottom", textcoords="offset points", fontsize=8, color=TEXT)   # above the bar
    nmed = np.median(noise_by_session)
    ax.axhline(nmed, color=ORANGE, lw=2, ls="--", zorder=2,
               label=f"within-day split-half |ΔPD| (median over sessions, {nmed:.1f}°)")
    ax.set_xlim(0, max(tab.days_since_source) + 2)
    ax.set_ylim(0, tab.q75.max() * 1.25)                          # room for the labels
    ax.set_xlabel(f"days since source session ({SOURCE_DATE})", color=TEXT)
    ax.set_ylabel("|ΔPD| (°)", color=TEXT)
    ax.set_title(f"Does preferred-direction change grow with time? (R² ≥ {r2_min} in both sessions)",
                 fontsize=9, color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)
    return tab


def stage_b(fits, loaded, r2_min, out_dir):
    chg = pd_change_table(fits, r2_min)
    chg.to_csv(out_dir / "pd_change.csv", index=False)
    # noise reference: split-half |ΔPD| of electrodes well-tuned in that session
    tuned = fits[fits.r2 >= r2_min]
    noise = tuned["pd_split_diff"].to_numpy()
    noise_by_session = tuned.assign(a=tuned.pd_split_diff.abs()).groupby("date")["a"].median().to_numpy()

    # example electrode: highest minimum R² over all sessions (stable, clearly tuned)
    channel = fits.groupby("channel")["r2"].min().idxmax()
    figs = [out_dir / "tuning_curves_example.png", out_dir / "pd_change_hist.png",
            out_dir / "pd_change_vs_days.png"]
    plot_example_curves(loaded, fits, channel, figs[0])
    plot_hist(chg, noise, r2_min, figs[1])
    tab = plot_vs_days(chg, noise_by_session, r2_min, figs[2])
    for f in figs + [out_dir / "r2_distribution.png"]:              # docs/figures/tuning_*.png
        dst = f.name if f.name.startswith("tuning") else f"tuning_{f.name}"
        shutil.copy(f, REPO_ROOT / "docs" / "figures" / sessions.figure_name(dst, PLAN))

    ok = chg[chg.well_tuned_both]
    print(f"\nCut-off R² >= {r2_min}; example electrode: {channel}")
    print(tab.round(1).to_string(index=False))
    print(f"Pooled: {len(ok)} electrode pairs, median |ΔPD| {ok.dpd.abs().median():.1f}°, "
          f"mean signed ΔPD {ok.dpd.mean():+.1f}°")
    print(f"Within-day split-half |ΔPD| (well-tuned, all {len(TARGETS) + 1} sessions): median {np.median(np.abs(noise)):.1f}°; "
          f"per session {np.round(noise_by_session, 1).tolist()}")


def main(argv=None):
    global MONKEY, SOURCE, TARGETS, SOURCE_DATE, PLAN
    PLAN = sessions.run_plan(argv, __doc__)
    MONKEY, SOURCE, TARGETS = PLAN["monkey"], PLAN["source"], PLAN["targets"]
    SOURCE_DATE = sessions.date_of(SOURCE)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--r2-min", type=float, default=None, help="well-tuned cut-off (stage B)")
    args = ap.parse_args(PLAN["rest"])
    paths = load_paths()
    out_dir = sessions.out_dir(paths["results_root"], "tuning", PLAN)
    out_dir.mkdir(parents=True, exist_ok=True)
    fits, null_pooled, loaded = stage_a(paths, out_dir)
    print_r2_summary(fits, null_pooled)
    if args.r2_min is not None:
        stage_b(fits, loaded, args.r2_min, out_dir)
    else:
        print("\nStage A only: choose a cut-off, then run with --r2-min.")


if __name__ == "__main__":
    main()
