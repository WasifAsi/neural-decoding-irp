"""Drift size vs within-day noise, behaviour, behaviour matching and timing (rule: research log 2026-12-19).

Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §10).

    python scripts/run_drift_size.py                                  # Chewie development (default)
    python scripts/run_drift_size.py --monkey Mihili --role final     # final run (results/final/Mihili/drift_size)

Outputs in results/drift_size/ (development) or results/final/<monkey>/drift_size/:
    ratios.csv            per session x analysis x measure: cross, within, excess, ratio [2.5, 97.5 %]
                          analysis = unmatched (k from all trials), unmatched_at_km, matched (k = km)
    behaviour_trials.csv  per trial: rt_ms, duration_ms, peak_speed, path_dev
    behaviour_summary.csv per session x direction: medians and change from source
    matching.csv          per session: pairs, km, standardised median |difference| before / after
    timing.csv            per session x variant: n electrodes, mean signed ΔPD; pooled rows with CI
    growth.csv            Spearman rho of excess vs days (exploratory)
    verdict.txt, config.json, drift_size.png (copied to docs/figures/)
"""
import json
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from irp import data, drift_size as ds, model, pd_audit, sessions, study3, tuning
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import window_rates

MONKEY = "Chewie"
SOURCE = sessions.source(MONKEY)
TARGETS = sessions.development(MONKEY)
PLAN = sessions.run_plan([])                       # replaced in main() by the command line
R2_MIN = 0.10
SEED = 0
WINDOWS = {"main 0→+500": (0, 500), "−100→+400": (-100, 400), "0→+300": (0, 300), "+100→+600": (100, 600)}
FEATURES = ["peak_speed", "duration_ms"]
BLUE, ORANGE, GREEN, TEXT, MUTED, GRID = "#257de0", "#f47230", "#2a9d5c", "#1f1f1f", "#6b6b6b", "#e6e6e6"
MEASURE_LABEL = {"pop": "(a) population", "elec": "(b) per-electrode", "abs_dpd": "(c) |ΔPD|"}


def load_day(path, name):
    """Session, behaviour per trial, window rates and the variant rates for one day."""
    sessions.check_not_final(name)
    s = model.load(name)                                   # = data.load_session(path) for Study 1; Jango loader
    sel = model.select_trials(name)
    assert np.array_equal(sel["trial_id"], s.trial_id)
    b = sel["b"]
    move = data.find_movement(b["t"], b["vel"], b["go"][s.trial_id])
    assert np.allclose(move["onset"], s.onset_time)
    beh = ds.behaviour(b["t"], b["pos"], b["go"][s.trial_id], move).assign(
        session=name, date=s.date, direction=s.direction, trial_pos=np.arange(len(s.direction)))
    R = window_rates(s)
    win = s.bin_start_ms[s.n_hist:]
    rates = {v: ds.window_mean(R, win, a, e) for v, (a, e) in WINDOWS.items()}
    assert np.allclose(rates["main 0→+500"], tuning.movement_rates(s))
    peak_rates, ok = ds.peak_aligned(R, win, 1000 * (move["peak_time"] - s.onset_time))
    return dict(s=s, beh=beh, rates=rates, peak=(peak_rates, ok))


def well_tuned(r_a, d_a, r_b, d_b):
    with np.errstate(invalid="ignore"):
        return (tuning.fit_cosine(r_a, d_a)["r2"] >= R2_MIN) & (tuning.fit_cosine(r_b, d_b)["r2"] >= R2_MIN)


def balance(f_src, f_dev, d_src, d_dev, scale):
    """Median over directions of |median difference| / source SD, per feature."""
    out = {}
    for j, f in enumerate(FEATURES):
        diffs = [abs(np.median(f_dev[d_dev == d, j]) - np.median(f_src[d_src == d, j])) / scale[j]
                 for d in range(8) if (d_src == d).any() and (d_dev == d).any()]
        out[f] = float(np.median(diffs))
    return out


def ratio_rows(df, name, days, analysis):
    return ds.summarize(df).assign(session=name, days_since_source=days, analysis=analysis)


def main(argv=None):
    global MONKEY, SOURCE, TARGETS, PLAN
    PLAN = sessions.run_plan(argv, __doc__, extra=("Spike",))
    PLAN = study3.limit_plan(PLAN, load_paths()["results_root"])        # Spike final: only sessions that pass §13
    MONKEY, SOURCE, TARGETS = PLAN["monkey"], PLAN["source"], PLAN["targets"]
    n, n_min = len(TARGETS), PLAN["n_min"]
    paths = load_paths()
    out = sessions.out_dir(paths["results_root"], "drift_size", PLAN)
    out.mkdir(parents=True, exist_ok=True)
    files = {p.stem: p for p in paths["data_root"].rglob(f"{MONKEY}_*.mat")}

    src = load_day(files[SOURCE], SOURCE)
    s0 = src["s"]
    r0 = src["rates"]["main 0→+500"]
    f0 = src["beh"][FEATURES].to_numpy()
    scale = f0.std(0, ddof=1)
    beh_all, ratio_all, match_rows, timing_rows = [src["beh"]], [], [], []

    for i, name in enumerate(TARGETS):
        dev = load_day(files[name], name)
        s1, r1 = dev["s"], dev["rates"]["main 0→+500"]
        days = sessions.days_since_source(name)
        beh_all.append(dev["beh"])
        elec = well_tuned(r0, s0.direction, r1, s1.direction)

        # step 1: unmatched drift vs noise
        ratio_all.append(ratio_rows(ds.noise_compare(r0, s0.direction, r1, s1.direction, elec, seed=SEED + i),
                                    name, days, "unmatched"))

        # step 3: behaviour matching
        f1 = dev["beh"][FEATURES].to_numpy()
        ms, md = ds.match_trials(f0, s0.direction, f1, s1.direction, scale)
        km = ds.matched_k(s0.direction[ms], s1.direction[md])
        before = balance(f0, f1, s0.direction, s1.direction, scale)
        after = balance(f0[ms], f1[md], s0.direction[ms], s1.direction[md], scale)
        full_m = ds.measures(r0[ms], s0.direction[ms], r1[md], s1.direction[md], elec)
        match_rows.append(dict(session=name, days_since_source=days, n_src=len(s0.direction), n_dev=len(s1.direction),
                               pairs=len(ms), min_pairs_per_dir=int(np.bincount(s0.direction[ms], minlength=8).min()),
                               km=km, **{f"before_{f}": v for f, v in before.items()},
                               **{f"after_{f}": v for f, v in after.items()},
                               matched_signed_dpd_all_pairs=full_m["signed_dpd"]))
        if km >= 2:
            ratio_all.append(ratio_rows(ds.noise_compare(r0, s0.direction, r1, s1.direction, elec, k=km,
                                                         seed=SEED + 100 + i), name, days, "unmatched_at_km"))
            ratio_all.append(ratio_rows(ds.noise_compare(r0[ms], s0.direction[ms], r1[md], s1.direction[md], elec,
                                                         k=km, seed=SEED + 200 + i), name, days, "matched"))

        # step 4: timing variants (full-day ΔPD)
        for v in WINDOWS:
            a, b = src["rates"][v], dev["rates"][v]
            e = well_tuned(a, s0.direction, b, s1.direction)
            dpd = tuning.pd_difference(tuning.fit_cosine(a[:, e], s0.direction)["pd_deg"],
                                       tuning.fit_cosine(b[:, e], s1.direction)["pd_deg"])
            timing_rows.append(dict(session=name, variant=v, n=int(e.sum()), mean=float(dpd.mean()), dpd=dpd))
        (pa, oka), (pb, okb) = src["peak"], dev["peak"]
        a, da_ = pa[oka], s0.direction[oka]
        b, db_ = pb[okb], s1.direction[okb]
        e = well_tuned(a, da_, b, db_)
        dpd = tuning.pd_difference(tuning.fit_cosine(a[:, e], da_)["pd_deg"], tuning.fit_cosine(b[:, e], db_)["pd_deg"])
        timing_rows.append(dict(session=name, variant="peak ±250", n=int(e.sum()), mean=float(dpd.mean()), dpd=dpd,
                                dropped_src=int((~oka).sum()), dropped_dev=int((~okb).sum())))
        print(f"{name}: {len(s1.direction)} trials, {int(elec.sum())} tuned electrodes, {len(ms)} matched pairs, km {km}")

    # ---------------- tables
    beh = pd.concat(beh_all, ignore_index=True)
    beh.to_csv(out / "behaviour_trials.csv", index=False)
    cols = ["rt_ms", "duration_ms", "peak_speed", "path_dev"]
    bsum = beh.groupby(["session", "date", "direction"])[cols].median().reset_index()
    ref = bsum[bsum.session == SOURCE].set_index("direction")[cols]
    for c in cols:
        bsum[f"{c}_change"] = bsum[c] - bsum["direction"].map(ref[c])
    bsum.to_csv(out / "behaviour_summary.csv", index=False)
    bsess = beh.groupby("date")[cols].median()

    ratios = pd.concat(ratio_all, ignore_index=True)
    ratios.to_csv(out / "ratios.csv", index=False)
    match = pd.DataFrame(match_rows)
    match.to_csv(out / "matching.csv", index=False)

    timing = pd.DataFrame(timing_rows)
    pooled = {}
    for v, g in timing.groupby("variant", sort=False):
        pooled[v] = pd_audit.hierarchical_mean_ci(list(g["dpd"]), seed=SEED)
    tim_out = pd.concat([timing.drop(columns="dpd"),
                         pd.DataFrame([dict(session="POOLED", variant=v, n=int(timing[timing.variant == v].n.sum()),
                                            mean=p[0], ci_lo=p[1], ci_hi=p[2]) for v, p in pooled.items()])])
    tim_out.to_csv(out / "timing.csv", index=False)

    # ---------------- verdicts
    un = ratios[ratios.analysis == "unmatched"]
    v1 = {m: ds.exceeds_noise(un[un.measure == m].sort_values("session").ratio_lo, n_min) for m in ds.RATIO_MEASURES}
    v2 = {}
    for m in ds.RATIO_MEASURES:
        u = ratios[(ratios.analysis == "unmatched_at_km") & (ratios.measure == m)].set_index("session")
        mt = ratios[(ratios.analysis == "matched") & (ratios.measure == m)].set_index("session")
        common = u.index.intersection(mt.index)
        v2[m] = ds.behaviour_explains(u.loc[common, "excess"], mt.loc[common, "excess"], mt.loc[common, "ratio_lo"], n_min)
    main_v = pooled["main 0→+500"][0]
    v3 = ds.timing_sensitive(main_v, {v: p[0] for v, p in pooled.items() if v not in ("main 0→+500", "peak ±250")},
                             pooled["peak ±250"][1:])
    growth = []
    for m in list(ds.RATIO_MEASURES) + ["signed_dpd"]:
        g = un[un.measure == m]
        rho, p = spearmanr(g.days_since_source, g.excess)
        growth.append(dict(measure=m, spearman_rho=rho, p=p, n_sessions=len(g)))
    growth = pd.DataFrame(growth)
    growth.to_csv(out / "growth.csv", index=False)

    pd.set_option("display.width", 220)
    show = ["session", "analysis", "measure", "k", "cross", "within", "excess", "ratio", "ratio_lo", "ratio_hi"]
    lines = [f"Drift size vs noise, behaviour and timing (rule: research log 2026-12-19). {PLAN['label']} vs source.", "",
             "Ratios (cross-day / within-day, matched counts; interval = 2.5–97.5 % over 1,000 splits):",
             ratios[show].round(4).to_string(index=False), "",
             "Behaviour, session medians over trials:", bsess.round(4).to_string(), "",
             "Matching:", match.round(3).to_string(index=False), "",
             "Timing (full-day ΔPD, mean of session means, two-stage 95% CI):",
             tim_out.round(2).to_string(index=False), "",
             f"Growth with days (EXPLORATORY, {n} lags):", growth.round(3).to_string(index=False), "",
             f"VERDICT 1 Drift exceeds noise (lower bound > 1 in >= {n_min}/{n}): "
             + "; ".join(f"{MEASURE_LABEL[m]}: {'YES' if ok else 'NO'} ({c}/{n})" for m, (ok, c) in v1.items()),
             f"VERDICT 2 Behaviour explains drift (>= {n_min}/{n}): "
             + "; ".join(f"{MEASURE_LABEL[m]}: {'YES' if ok else 'NO'} ({c}/{len(match)})" for m, (ok, c) in v2.items()),
             f"VERDICT 3 Rotation is timing-sensitive: {'YES' if v3[0] else 'NO'} {v3[1]}"]
    text = "\n".join(lines)
    print("\n" + text)
    (out / "verdict.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, monkey=MONKEY, role=PLAN["role"], source=SOURCE, targets=TARGETS, n_min=n_min, r2_min=R2_MIN, n_rep=ds.N_REP, seed=SEED,
        caliper_sd=ds.CALIPER, match_features=FEATURES, windows=WINDOWS, peak_window="peak ±250 ms (50 ms bins)",
        pooled_ci="irp.pd_audit.hierarchical_mean_ci, B=10000"), indent=2, ensure_ascii=False), encoding="utf-8")
    figure(ratios, bsess, pooled, out / "drift_size.png")
    (REPO_ROOT / "docs" / "figures" / sessions.figure_name("drift_size.png", PLAN)).write_bytes((out / "drift_size.png").read_bytes())


def style(ax, zero=None):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, axis="y", zorder=0)
    ax.set_axisbelow(True)
    if zero is not None:
        ax.axhline(zero, color=TEXT, lw=1)


def figure(ratios, bsess, pooled, path):
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    cols = {"pop": BLUE, "elec": ORANGE, "abs_dpd": GREEN}
    for ax, analysis, title in ((axes[0, 0], "unmatched", "A  Cross-day / within-day ratio (matched counts)"),
                                (axes[0, 1], "matched", "B  Same, after behaviour matching")):
        r = ratios[ratios.analysis == analysis]
        dates = sorted(r.session.unique())
        for j, m in enumerate(ds.RATIO_MEASURES):
            g = r[r.measure == m].set_index("session").loc[dates]
            x = np.arange(len(dates)) + (j - 1) * 0.2
            ax.errorbar(x, g.ratio, yerr=[g.ratio - g.ratio_lo, g.ratio_hi - g.ratio], fmt="o", ms=6, color=cols[m],
                        mec="white", elinewidth=1.5, capsize=0, label=MEASURE_LABEL[m], zorder=3)
        ax.set_xticks(range(len(dates)))
        ax.set_xticklabels([sessions.date_of(d)[5:] for d in dates], fontsize=8)
        ax.set_title(title, fontsize=9, loc="left", color=TEXT)
        ax.set_ylabel("ratio (1 = noise level)", color=TEXT)
        style(ax, zero=1)
        ax.legend(frameon=False, fontsize=8)
    ax = axes[1, 0]
    rel = bsess / bsess.iloc[0] - 1
    for c, col in zip(rel.columns, (BLUE, ORANGE, GREEN, MUTED)):
        ax.plot(range(len(rel)), 100 * rel[c], "o-", color=col, ms=6, mec="white", label=c)
    ax.set_xticks(range(len(rel)))
    ax.set_xticklabels([d[5:] for d in rel.index], fontsize=8)
    ax.set_ylabel("% change from source (session median)", color=TEXT)
    ax.set_title("C  Behaviour vs source day", fontsize=9, loc="left", color=TEXT)
    style(ax, zero=0)
    ax.legend(frameon=False, fontsize=8)
    ax = axes[1, 1]
    names = list(pooled)
    for i, v in enumerate(names):
        m, lo, hi = pooled[v]
        ax.errorbar(i, m, yerr=[[m - lo], [hi - m]], fmt="o", ms=7, color=TEXT if i == 0 else BLUE, mec="white",
                    elinewidth=1.8, capsize=0, zorder=3)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names, fontsize=8)
    ax.set_ylabel("pooled signed ΔPD (°, 95% CI)", color=TEXT)
    ax.set_title("D  Timing: window variants and peak-speed alignment", fontsize=9, loc="left", color=TEXT)
    style(ax, zero=0)
    fig.suptitle(f"Drift size vs within-day noise, behaviour and timing — {PLAN['label']} vs source",
                 fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
