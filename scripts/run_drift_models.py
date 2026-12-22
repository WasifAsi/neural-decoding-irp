"""Drift models M0–M3, variance shares and gain vs rotation (rule: research log 2026-12-19).

Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §10):
--monkey Chewie|Mihili --role development|final (default Chewie development). Verdicts use the main window (onset → +500 ms); the
0 → +300 ms window is a sensitivity check.

    python scripts/run_drift_models.py

Outputs in results/drift_models/ (development) or results/final/<monkey>/drift_models/:
    model_errors.csv     per window x session x model: mean LODO error over electrodes, noise floor
    model_diffs.csv      per window x session: paired differences (M1−M2, M0−M2, M2−M3) with CIs
    variance_shares.csv  per window x session: reproducible energy and share per component
    gain_rotation.csv    per window x session (+ pooled): E_g, E_q, gain slope with CI
    electrodes.csv       per window x session x well-tuned electrode: g, q (mean of halves), x, y
    verdict.txt, config.json, drift_models.png (copied to docs/figures/)
"""
import json
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import drift_models as dm, model, sessions, study3, tuning
from irp.drift_size import window_mean
from irp.paths import REPO_ROOT, load_paths
from irp.pd_audit import bootstrap_mean_ci
from irp.trajectories import window_rates

MONKEY = "Chewie"
SOURCE = sessions.source(MONKEY)
TARGETS = sessions.development(MONKEY)
PLAN = sessions.run_plan([])                       # replaced in main() by the command line
WINDOWS = {"0→+500": (0, 500), "0→+300": (0, 300)}
MAIN = "0→+500"
N_SPLITS = 20
R2_MIN = 0.10
BLUE, ORANGE, GREEN, PURPLE, TEXT, MUTED, GRID = "#257de0", "#f47230", "#2a9d5c", "#8a5cd6", "#1f1f1f", "#6b6b6b", "#e6e6e6"


def load_rates(path, name):
    sessions.check_not_final(name)
    s = model.load(name)                                   # = data.load_session(path) for Study 1; Jango loader
    R, win = window_rates(s), s.bin_start_ms[s.n_hist:]
    return s.direction, {w: window_mean(R, win, a, b) for w, (a, b) in WINDOWS.items()}, s.date


def analyse(r0, d0, r1, d1, fit0, tuned):
    """All quantities for one window and session, averaged over N_SPLITS random splits."""
    C = r0.shape[1]
    err = {m: np.zeros(C) for m in dm.MODELS}
    noise = np.zeros(C)
    energy = {c: 0.0 for c in dm.COMPONENTS}
    Eg = Eq = 0.0
    nt = int(tuned.sum())
    num, den, gq = np.zeros(nt), np.zeros(nt), np.zeros((2, nt))
    pd_, depth, b0 = fit0["pd_deg"][tuned], fit0["depth"][tuned], fit0["b0"][tuned]
    for s in range(N_SPLITS):
        dA, dB = dm.half_drifts(r0, d0, r1, d1, seed=s)
        e = dm.lodo_errors(dA, dB)
        for m in err:
            err[m] += e[m] / N_SPLITS
        noise += dm.noise_floor(dA, dB) / N_SPLITS
        for c, v in dm.component_energy(dA, dB).items():
            energy[c] += v / N_SPLITS
        g, q = dm.gain_rotation_energy(dA[:, tuned], dB[:, tuned], pd_)
        Eg += g / N_SPLITS
        Eq += q / N_SPLITS
        xA, yA = dm.gain_xy(dA[:, tuned], pd_, b0, depth)
        xB, yB = dm.gain_xy(dB[:, tuned], pd_, b0, depth)
        num += (yA * xB + yB * xA) / N_SPLITS
        den += 2 * xA * xB / N_SPLITS
        gA, qA = dm.inphase_quadrature(dA[:, tuned], pd_)
        gB, qB = dm.inphase_quadrature(dB[:, tuned], pd_)
        gq += np.stack([(gA + gB) / 2, (qA + qB) / 2]) / N_SPLITS
    return dict(err=err, noise=noise, energy=energy, Eg=Eg, Eq=Eq, num=num, den=den, gq=gq)


def ratio_ci(num, den, n_boot=10_000, seed=0):
    """Slope Σnum/Σden with a percentile electrode bootstrap CI."""
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(num), (n_boot, len(num)))
    b = num[idx].sum(1) / den[idx].sum(1)
    return float(num.sum() / den.sum()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def main(argv=None):
    global MONKEY, SOURCE, TARGETS, PLAN
    PLAN = sessions.run_plan(argv, __doc__, extra=("Spike",))
    PLAN = study3.limit_plan(PLAN, load_paths()["results_root"])        # Spike final: only sessions that pass §13
    MONKEY, SOURCE, TARGETS = PLAN["monkey"], PLAN["source"], PLAN["targets"]
    n, n_min = len(TARGETS), PLAN["n_min"]
    paths = load_paths()
    out = sessions.out_dir(paths["results_root"], "drift_models", PLAN)
    out.mkdir(parents=True, exist_ok=True)
    files = {p.stem: p for p in paths["data_root"].rglob(f"{MONKEY}_*.mat")}
    d0, rates0, _ = load_rates(files[SOURCE], SOURCE)
    err_rows, diff_rows, share_rows, gr_rows, el_rows = [], [], [], [], []
    pooled = {w: dict(num=[], den=[]) for w in WINDOWS}
    for i, name in enumerate(TARGETS):
        d1, rates1, date = load_rates(files[name], name)
        days = sessions.days_since_source(name)
        for w in WINDOWS:
            r0, r1 = rates0[w], rates1[w]
            fit0 = tuning.fit_cosine(r0, d0)
            with np.errstate(invalid="ignore"):
                tuned = fit0["r2"] >= R2_MIN
            res = analyse(r0, d0, r1, d1, fit0, tuned)
            base = dict(window=w, session=name, date=date, days_since_source=days)
            for m, e in res["err"].items():
                err_rows.append(dict(base, model=m, error=float(e.mean()), noise_floor=float(res["noise"].mean())))
            for label, a, b in (("M1−M2", "M1", "M2"), ("M0−M2", "M0", "M2"), ("M2−M3", "M2", "M3")):
                m_, lo, hi = bootstrap_mean_ci(res["err"][a] - res["err"][b], seed=i)
                diff_rows.append(dict(base, comparison=label, mean_diff=m_, ci_lo=lo, ci_hi=hi,
                                      rel_to_second=m_ / res["err"][b].mean() if label != "M2−M3" else
                                      m_ / res["err"]["M2"].mean(),
                                      rel_noise_corrected=(m_ / (res["err"]["M2"].mean() - res["noise"].mean())
                                                           if label == "M2−M3" else np.nan)))
            sh = dm.shares(res["energy"])
            for c in dm.COMPONENTS:
                share_rows.append(dict(base, component=c, energy=res["energy"][c], share=sh[c]))
            slope = ratio_ci(res["num"], res["den"], seed=i)
            gr_rows.append(dict(base, n_tuned=int(tuned.sum()), E_inphase=res["Eg"], E_quadrature=res["Eq"],
                                quad_share=res["Eq"] / (res["Eg"] + res["Eq"]),
                                gain_slope=slope[0], slope_lo=slope[1], slope_hi=slope[2]))
            pooled[w]["num"].append(res["num"])
            pooled[w]["den"].append(res["den"])
            for j, ch in enumerate(np.flatnonzero(tuned)):
                el_rows.append(dict(base, channel=int(ch), g=res["gq"][0, j], q=res["gq"][1, j],
                                    pd_source=fit0["pd_deg"][ch], depth_source=fit0["depth"][ch]))
        print(f"{name}: done")
    for w in WINDOWS:
        s = ratio_ci(np.concatenate(pooled[w]["num"]), np.concatenate(pooled[w]["den"]))
        gr_rows.append(dict(window=w, session="POOLED", gain_slope=s[0], slope_lo=s[1], slope_hi=s[2]))

    errs, diffs = pd.DataFrame(err_rows), pd.DataFrame(diff_rows)
    shares_df, gr, el = pd.DataFrame(share_rows), pd.DataFrame(gr_rows), pd.DataFrame(el_rows)
    for df, f in ((errs, "model_errors"), (diffs, "model_diffs"), (shares_df, "variance_shares"),
                  (gr, "gain_rotation"), (el, "electrodes")):
        df.to_csv(out / f"{f}.csv", index=False)

    # ---------------- verdicts (main window)
    dmn = diffs[diffs.window == MAIN].set_index(["session", "comparison"])
    emn = errs[errs.window == MAIN].pivot(index="session", columns="model", values="error")
    v1_sessions = [s for s in TARGETS
                   if emn.loc[s, "M2"] < min(emn.loc[s, "M1"], emn.loc[s, "M0"])
                   and dmn.loc[(s, "M1−M2"), "ci_lo"] > 0 and dmn.loc[(s, "M0−M2"), "ci_lo"] > 0]
    v1 = len(v1_sessions) >= n_min
    m3_better = [s for s in TARGETS if dmn.loc[(s, "M2−M3"), "ci_lo"] > 0]
    improvement = float(np.mean([dmn.loc[(s, "M2−M3"), "rel_to_second"] for s in TARGETS]))
    v2 = (len(TARGETS) - len(m3_better) >= n_min) or improvement < 0.05
    gmn = gr[(gr.window == MAIN) & (gr.session != "POOLED")]
    v3 = dm.gain_or_rotation(gmn.E_inphase, gmn.E_quadrature, n_min)
    ps = gr[(gr.window == MAIN) & (gr.session == "POOLED")].iloc[0]
    v4 = ps.slope_lo <= 1 <= ps.slope_hi and not (ps.slope_lo <= 0 <= ps.slope_hi)

    pd.set_option("display.width", 220)
    lines = [f"Drift models, variance shares, gain vs rotation (rule: research log 2026-12-19). {PLAN['label']}; "
             f"verdicts need >= {n_min}/{n}.", "",
             "Mean LODO error per model (sqrt-count² units) and noise floor:",
             errs.pivot_table(index=["window", "session"], columns="model", values="error").round(5).join(
                 errs.groupby(["window", "session"]).noise_floor.first().round(5)).to_string(), "",
             "Paired differences (electrode bootstrap 95% CI):", diffs.round(5).to_string(index=False), "",
             "Variance shares:", shares_df.pivot_table(index=["window", "session"], columns="component",
                                                      values="share").round(3).to_string(), "",
             "Gain vs rotation:", gr.round(4).to_string(index=False), "",
             f"VERDICT 1 M2 beats M1 and M0: {'YES' if v1 else 'NO'} ({len(v1_sessions)}/{n}: {v1_sessions})",
             f"VERDICT 2 M3 adds little: {'YES' if v2 else 'NO'} (M3 better in {len(m3_better)}/{n}: {m3_better}; "
             f"mean improvement {100 * improvement:.2f}%)",
             f"VERDICT 3 Gain vs rotation: {v3} (E_q > E_g in {int((gmn.E_quadrature > gmn.E_inphase).sum())}/{n})",
             f"CHECK 4 Pure gain (pooled slope {ps.gain_slope:.3f} [{ps.slope_lo:.3f}, {ps.slope_hi:.3f}]): "
             f"{'consistent' if v4 else 'NOT consistent'} with pure gain"]
    text = "\n".join(lines)
    print("\n" + text)
    (out / "verdict.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, monkey=MONKEY, role=PLAN["role"], source=SOURCE, targets=TARGETS, n_min=n_min, windows=WINDOWS, main_window=MAIN,
        n_splits=N_SPLITS, r2_min_source=R2_MIN, bootstrap="electrodes, B=10000"), indent=2, ensure_ascii=False),
        encoding="utf-8")
    figure(errs, shares_df, gr, el, out / "drift_models.png", rates0[MAIN].shape[1])
    (REPO_ROOT / "docs" / "figures" / sessions.figure_name("drift_models.png", PLAN)).write_bytes((out / "drift_models.png").read_bytes())


def style(ax, zero=True):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, axis="y", zorder=0)
    ax.set_axisbelow(True)
    if zero:
        ax.axhline(0, color=TEXT, lw=1)


def figure(errs, shares_df, gr, el, path, n_ch):
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.5))
    e = errs[errs.window == MAIN]
    dates = [d[5:] for d in e.date.unique()]
    ax = axes[0, 0]
    for m, col in zip(dm.MODELS, (MUTED, BLUE, GREEN, ORANGE)):
        g = e[e.model == m]
        ax.plot(range(len(g)), g.error - g.noise_floor, "o-", color=col, ms=6, mec="white", label=m)
    ax.set_xticks(range(len(dates)))
    ax.set_xticklabels(dates, fontsize=8)
    ax.set_ylabel(f"LODO error − noise floor\n(mean over {n_ch} electrodes)", color=TEXT)
    ax.set_title("A  Held-out-direction error per model (0→+500 ms)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[0, 1]
    s = shares_df[shares_df.window == MAIN].pivot(index="date", columns="component", values="share")
    bottom = np.zeros(len(s))
    for c, col in zip(dm.COMPONENTS, (BLUE, GREEN, ORANGE, MUTED)):
        vals = s[c].to_numpy()
        ax.bar(range(len(s)), vals, bottom=bottom, color=col, edgecolor="white", label=c, width=0.7)
        bottom += vals
    ax.set_xticks(range(len(s)))
    ax.set_xticklabels([d[5:] for d in s.index], fontsize=8)
    ax.set_ylabel("share of reproducible drift energy", color=TEXT)
    ax.set_title("B  Variance shares of Δr (noise-free, independent halves)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.08))

    ax = axes[1, 0]
    g = gr[(gr.window == MAIN) & (gr.session != "POOLED")]
    x = np.arange(len(g))
    ax.bar(x - 0.18, g.E_inphase, 0.36, color=BLUE, label="in-phase (gain)")
    ax.bar(x + 0.18, g.E_quadrature, 0.36, color=ORANGE, label="quadrature (PD rotation)")
    ax.set_xticks(x)
    ax.set_xticklabels([d[5:] for d in g.date], fontsize=8)
    ax.set_ylabel("noise-free energy (sum over tuned electrodes)", color=TEXT)
    ax.set_title("C  1st-harmonic drift: along vs across the source PD", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1, 1]
    em = el[el.window == MAIN]
    ax.scatter(em.g, em.q, s=14, color=PURPLE, alpha=0.6, edgecolor="none")
    lim = 1.05 * np.nanmax(np.abs(np.r_[em.g, em.q]))
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.axvline(0, color=TEXT, lw=1)
    ax.set_xlabel("in-phase change g (gain)", color=TEXT)
    ax.set_ylabel("quadrature change q (+ = CCW rotation)", color=TEXT)
    ax.set_title(f"D  Per electrode, all {len(TARGETS)} sessions (mean of halves)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    fig.suptitle(f"Structure of day-to-day drift — {PLAN['label']} vs source (0→+500 ms)",
                 fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
