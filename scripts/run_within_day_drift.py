"""Within-day drift (extra analysis before any harm analysis).
Decision rule: research log 2026-12-19, "Within-day drift: decision rule" (written before computing).

Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §10):
--monkey Chewie|Mihili --role development|final (default Chewie development; final outputs in
results/final/<monkey>/within_day_drift/). Verdict counts: development >= 3/5 (wd.MIN_DAYS); final as FROZEN.md §7
(>= 5/6, >= 8/10). Earlier wording: final and Mihili sessions are never read
(irp.model.load refuses final sessions). Frozen subsets are not used or changed.

    python scripts/run_within_day_drift.py

Outputs in results/within_day_drift/: blocks.csv (per day × block: decoder, staleness, behaviour),
drift.csv (per day: norms, ratio, noise floor, correlations, staleness status), offsets.csv (per day ×
block × channel), source_halves.csv, verdict.txt, config.json, within_day_drift.png (copied to docs/figures/).
"""
import json
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import model, sessions, within_day as wd
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import chronological_halves

MONKEY = "Chewie"
SOURCE = sessions.source(MONKEY)
TARGETS = sessions.development(MONKEY)
PLAN = sessions.run_plan([])                       # replaced in main() by the command line
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
BLUE, ORANGE, GREEN = "#257de0", "#f47230", "#2a9d5c"


def block_rows(name, s, dec, src, bl, vel_sd):
    """Per block: frozen decoder, offset staleness and behaviour medians."""
    X = dec.session_X(s)
    beh = wd.behaviour(s)
    stale = wd.staleness(dec, X, s.V, s.direction, s.n_hist, bl, src) if src is not None else [{}] * len(bl)
    rows = []
    for b, (idx, st) in enumerate(zip(bl, stale), start=1):
        Vhat = dec.predict(X[idx])
        rows.append(dict(session=name, date=s.date, days_since_source=sessions.days_since_source(name), block=b,
                         n_trials=len(idx), first_trial=int(idx[0]), last_trial=int(idx[-1]),
                         r2_frozen=model.r2(s.V[idx], Vhat), nrmse_frozen=model.nrmse(s.V[idx], Vhat, vel_sd),
                         trial_rate_per_min=wd.trial_rate(s.go_time[idx]),
                         rt_ms=float(np.median(beh["rt_ms"][idx])), peak_speed=float(np.median(beh["peak_speed"][idx])),
                         duration_ms=float(np.median(beh["duration_ms"][idx])),
                         **{k: v for k, v in st.items() if k not in ("block", "n")}))
    return rows


def main(argv=None):
    global MONKEY, SOURCE, TARGETS, PLAN
    PLAN = sessions.run_plan(argv, __doc__)
    MONKEY, SOURCE, TARGETS = PLAN["monkey"], PLAN["source"], PLAN["targets"]
    n = len(TARGETS)
    min_days = wd.MIN_DAYS if PLAN["role"] == "development" else PLAN["n_min"]   # FROZEN.md §7
    paths = load_paths()
    out = sessions.out_dir(paths["results_root"], "within_day_drift", PLAN)
    out.mkdir(parents=True, exist_ok=True)
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    settings = (chosen["standardise"], chosen["n_pca"], chosen["alpha"])
    s0 = model.load(SOURCE, paths)
    dec = model.Decoder(*settings).fit_session(s0)
    if MONKEY == "Chewie":
        assert np.allclose(np.load(paths["results_root"] / "model" / "decoder.npz")["coef"], dec.coef_)
    vel_sd = dec.vel_sd_
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)
    sqrt_win = lambda s: np.sqrt(dec.session_X(s)[:, s.n_hist:][..., dec.keep_].astype(float))  # noqa: E731
    channels = dec.kept_channels

    # source day: first half -> second half, and its own blocks (descriptive)
    h1, h2 = chronological_halves(len(s0.direction))
    half = model.Decoder(*settings).fit(s0.X[h1], s0.V[h1], s0.n_hist)
    Vh = half.predict(s0.X[h2])
    src_half = pd.DataFrame([dict(session=SOURCE, n_train=len(h1), n_test=len(h2), r2=model.r2(s0.V[h2], Vh),
                                  nrmse=model.nrmse(s0.V[h2], Vh, vel_sd),
                                  r2_move=model.r2(s0.V[h2][:, s0.is_movement], Vh[:, s0.is_movement]),
                                  cv_r2_reference=chosen["cv_r2"] if MONKEY == "Chewie" else np.nan)])
    src_half.to_csv(out / "source_halves.csv", index=False)
    S0 = sqrt_win(s0)
    rows = block_rows(SOURCE, s0, dec, None, wd.blocks(len(s0.direction)), vel_sd)

    drift_rows, off_rows = [], []
    for name in TARGETS:
        s = model.load(name, paths)
        bl = wd.blocks(len(s.direction))
        dirs = wd.shared_directions(s.direction, bl, s0.direction)
        S = sqrt_win(s)
        m_src = wd.balanced_mean(S0, s0.direction, s0.is_movement, dirs)
        m = [wd.balanced_mean(S[b], s.direction[b], s.is_movement, dirs) for b in bl]
        norms = wd.drift_norms(m_src, m[0], m[3])
        floor = wd.noise_floor(S[bl[0]], s.direction[bl[0]], s.is_movement, dirs)
        prim = wd.corr_ci(m[3] - m[0], m[0] - m_src)
        ctrl = wd.corr_ci(m[3] - m[1], m[0] - m_src)
        brows = block_rows(name, s, dec, src, bl, vel_sd)
        rows += brows
        status, kept = wd.stale_status(brows[3]["gain_fixed"], brows[3]["gain_oracle"])
        drift_rows.append(dict(session=name, date=s.date, days_since_source=sessions.days_since_source(name),
                               n_trials=len(s.direction), n_dirs_used=len(dirs), within_norm=norms["within"],
                               across_norm=norms["across"], ratio=norms["ratio"],
                               within_important=norms["ratio"] >= wd.DRIFT_RATIO, noise_floor=floor,
                               within_over_floor=norms["within"] / floor,
                               r_primary=prim["r"], r_primary_lo=prim["lo"], r_primary_hi=prim["hi"],
                               r_control=ctrl["r"], r_control_lo=ctrl["lo"], r_control_hi=ctrl["hi"],
                               gain_fixed_b4=brows[3]["gain_fixed"], gain_oracle_b4=brows[3]["gain_oracle"],
                               kept_fraction_b4=kept, stale_status=status))
        for b, mb in enumerate(m, start=1):
            off_rows += [dict(session=name, block=b, channel=c, mean_sqrt=v, source_mean_sqrt=w)
                         for c, v, w in zip(channels, mb, m_src)]
        print(f"{name}: {len(s.direction)} trials, blocks {[len(b) for b in bl]}, {len(dirs)} directions")

    blk, drift = pd.DataFrame(rows), pd.DataFrame(drift_rows)
    blk.to_csv(out / "blocks.csv", index=False)
    drift.to_csv(out / "drift.csv", index=False)
    pd.DataFrame(off_rows).to_csv(out / "offsets.csv", index=False)

    n_imp = int(drift.within_important.sum())
    n_stale = int((drift.stale_status == "stale").sum())
    v1 = "YES" if n_imp >= min_days else "NO (descriptive)"
    v2 = "YES" if n_stale >= min_days else "NO (descriptive)"
    pd.set_option("display.width", 220)
    text = "\n".join([
        f"Within-day drift (rule: research log 2026-12-19). {PLAN['label']}.", "",
        "Source day, frozen settings, first half -> second half:", src_half.round(3).to_string(index=False), "",
        "Per day:", drift.drop(columns=["session"]).round(3).to_string(index=False), "",
        "Per block:", blk.drop(columns=["session", "first_trial", "last_trial"]).round(3).to_string(index=False), "",
        f"VERDICT 1 'Within-day drift is important' (ratio >= {wd.DRIFT_RATIO} in >= {min_days}/{n}): "
        f"{n_imp}/{n} -> {v1}",
        f"VERDICT 2 'Calibration goes stale' (kept < {wd.KEPT_FRACTION} at block 4 in >= {min_days}/{n}): "
        f"{n_stale}/{n} stale ({', '.join(drift.date.str[5:] + ': ' + drift.stale_status)}) -> {v2}",
        "Continuation (control r CI above 0): "
        + ", ".join(f"{d[5:]} {'yes' if lo > 0 else 'no'}" for d, lo in zip(drift.date, drift.r_control_lo))])
    print("\n" + text)
    (out / "verdict.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, monkey=MONKEY, role=PLAN["role"], source=SOURCE, targets=TARGETS, decoder=dec.settings(), n_blocks=wd.N_BLOCKS, drift_ratio=wd.DRIFT_RATIO,
        kept_fraction=wd.KEPT_FRACTION, min_oracle=wd.MIN_ORACLE, min_days=min_days,
        verdict1=v1, verdict2=v2), indent=2), encoding="utf-8")
    figure(blk, drift, out / "within_day_drift.png")
    (REPO_ROOT / "docs" / "figures" / sessions.figure_name("within_day_drift.png", PLAN)).write_bytes((out / "within_day_drift.png").read_bytes())


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def figure(blk, drift, path):
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.4))
    cols = dict(zip(drift.date, plt.get_cmap("plasma")(np.linspace(0, 0.85, len(drift)))))
    x = np.arange(len(drift))

    ax = axes[0, 0]
    ax.bar(x - 0.2, drift.across_norm, 0.4, color=MUTED, label="across day ‖block 1 − source‖")
    ax.bar(x + 0.2, drift.within_norm, 0.4, color=BLUE, label="within day ‖block 4 − block 1‖")
    ax.scatter(x + 0.2, drift.noise_floor, marker="_", s=300, color=TEXT, zorder=3, label="noise floor (block 1)")
    for i, r in drift.iterrows():
        ax.annotate(f"{r.ratio:.2f}", (i + 0.2, r.within_norm), xytext=(0, 3), textcoords="offset points",
                    ha="center", fontsize=8, color=TEXT)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{d[5:]}\n+{k} d" for d, k in zip(drift.date, drift.days_since_source)], fontsize=8)
    ax.set_ylabel("offset change (norm over kept channels, √count)", color=TEXT)
    ax.set_title("A  Offset change; numbers = within / across (rule: ≥ 0.5)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=7)

    ax = axes[0, 1]
    dev = blk[blk.session != SOURCE]
    for date, g in dev.groupby("date"):
        ax.plot(g.block, g.gain_oracle, "--", color=cols[date], lw=1.2)
        ax.plot(g.block, g.gain_fixed, "o-", color=cols[date], ms=5, mec="white", label=date[5:])
    ax.axhline(0, color=TEXT, lw=0.8)
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xlabel("block (chronological quarter of the day)", color=TEXT)
    ax.set_ylabel("R² gain over no adaptation", color=TEXT)
    ax.set_title("B  Offset fitted on block 1 (solid) vs oracle per block (dashed)", fontsize=9, loc="left",
                 color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=7)

    ax = axes[1, 0]
    for date, g in blk.groupby("date"):
        is_src = g.session.iloc[0] == SOURCE
        ax.plot(g.block, g.r2_frozen, "o-", color=TEXT if is_src else cols[date], ms=5, mec="white",
                label=("source " if is_src else "") + date[5:], lw=2 if is_src else 1.2)
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xlabel("block", color=TEXT)
    ax.set_ylabel("R², frozen source decoder", color=TEXT)
    ax.set_title("C  Frozen decoder per block (source blocks are in-sample)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=7)

    ax = axes[1, 1]
    for (meas, lab, mk) in [("rt_ms", "reaction time", "o"), ("peak_speed", "peak speed", "s"),
                            ("duration_ms", "duration", "^"), ("trial_rate_per_min", "trial rate", "D")]:
        rel = blk[meas] / blk.groupby("session")[meas].transform("first")
        m = rel.groupby(blk.block).mean()
        ax.plot(m.index, m.values, marker=mk, lw=1.5, label=lab)
    ax.axhline(1, color=TEXT, lw=0.8)
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xlabel("block", color=TEXT)
    ax.set_ylabel("median relative to block 1 (mean over 6 days)", color=TEXT)
    ax.set_title("D  Behaviour across the day", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
