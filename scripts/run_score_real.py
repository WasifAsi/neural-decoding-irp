"""score.py part 2 (plan 14): harm and harm scores on real data, development sessions only.
Rule: research log 2026-12-20, "score.py part 2: rule" (written before running; per-session AUROC added before
running). Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §10).

    python scripts/run_score_real.py --workers N [--monkey Chewie|Mihili --role development|final]

Final run (FROZEN.md §7): claims 2a and 2b for R and R_MA (means); 2b compares with the unweighted prediction change
U = R with H_C = I (column U_means, final run only: never piloted on development data); the same 2,000 session
resamples (seed 2026) for both AUROCs. Test-half R² per adapter (r2_*) is reported descriptively (FROZEN.md §10 B1).
No session is flagged (§9), so "without flagged sessions" equals "all sessions" and is not repeated.

Per fit (frozen 2-, 4- and 8-direction subsets): none, offset, means, mmd, fa fitted on the calibration trials;
harm = (omitted-direction test MSE − none's) / V_S; represented change likewise; R (lagged, eq:risk) for means
and mmd; R_MA (eq:ma) for every adapter; baselines ‖A‖_F, −|C|, no-adaptation error on the calibration trials.
Primary test (means): pooled AUROC ≥ 0.7 and session-bootstrap 95% CI lower end > 0.5; with and without 09-30.

Memory-safe: one BLAS thread per worker, one job per session (it loads only the source day and that session),
each session's fits saved to batches/ as soon as they finish and skipped on a re-run.
Outputs in results/score_real/ (development) or results/final/<monkey>/score_real/: batches/<session>.csv, fits.csv, test.csv, per_session_auroc.csv,
deterioration.csv, summary.txt, config.json, memory.json, score_real_*.png (copied to docs/figures/).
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
import run_mmd_recheck as rc  # noqa: E402  (memory helpers, ROC points)

from irp import adapters as ad, calib, model, score, sessions, simulate as sim  # noqa: E402
from irp.model import N_LAGS  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEY = "Chewie"
PLAN = sessions.run_plan([])                     # replaced in main() by the command line
D = ad.D_ADAPT
LAMBDA0_MMD = 1e-3
TAU_RULE, VS_RULE = 0.0153, 0.2249               # stated in the rule (checked against the computed values)
ADAPTERS = ("offset", "means", "mmd", "fa")
N_BOOT, BOOT_SEED = 2000, 2026
DROP = "Chewie_20160930_001"                     # pre-registered sensitivity
SCORES = dict(R_means="R (means)", Rma_means="R_MA (means)", normA_means="‖A‖_F", neg_ndirs="fewer directions (−|C|)",
              noadapt_cal="no-adaptation error (calibration)")
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COLORS = dict(R_means="#2a9d6f", Rma_means="#1a6b4b", normA_means="#257de0", neg_ndirs="#8a5cd6",
              noadapt_cal="#f47230", offset="#257de0", means="#2a9d6f", mmd="#f47230", fa="#8a5cd6")


def mse(V, Vhat) -> float:
    return float(((V - Vhat) ** 2).sum(-1).mean())


FA_B_STUDY1 = 32      # FROZEN.md §10: stable set B = 32 for Study 1 (Chewie and Mihili); fix of 2026-12-21 (§14)


def fa_options(sfa, monkey):
    """FA adapter options: Study 1 uses the frozen B = 32 (FROZEN.md §10); Study 2 (Jango) keeps
    B = round(0.6 × kept) = 40 (FROZEN_v2 §5). Before the 2026-12-21 fix, Mihili used round(0.6 × 38) = 23."""
    return dict(source_fa=sfa, n_stable=FA_B_STUDY1 if monkey in sessions.STUDY1 else None)


def setup(paths, monkey=MONKEY):
    """Frozen decoder, source dict, source FA, V_S and τ (the monkey's source day only)."""
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    s0 = model.load(sessions.source(monkey), paths)
    dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist, V=s0.V)
    fa_k = json.loads((paths["results_root"] / "adapters_fa" / "config.json").read_text(encoding="utf-8"))["fa_k"]
    Zs = ad._scores(dec, ad._sqrt_kept(dec, src["X"]))[..., :D]
    s2, tau = score.source_noise_tau(Zs[:, s0.n_hist:], s0.direction)
    V_S = float((s0.V ** 2).sum(-1).mean())
    return dec, src, ad.fit_source_fa(dec, src, fa_k), Zs, V_S, s2, tau, fa_k


def session_job(job):
    """All fits of one target session (worker entry). job = (session, monkey, final run?[, subsets folder]);
    the subsets folder defaults to results/calib_subsets (Study 2 passes jango_calib_subsets)."""
    name, monkey, final = job[:3]
    subsets_dir = job[3] if len(job) > 3 else "calib_subsets"
    paths = load_paths()
    dec, src, sfa, Zs, V_S, _, tau, _ = setup(paths, monkey)
    s = model.load(name, paths)
    X, V, n_hist = dec.session_X(s), s.V, s.n_hist
    test = chronological_halves(len(s.direction))[1]
    Zt = ad._scores(dec, ad._sqrt_kept(dec, X))[..., :D]
    Wl = score.lag_weights(dec, D)
    subsets = calib.load_subsets(paths["results_root"] / subsets_dir)
    subsets = subsets[subsets.session == name]
    cache, rows = {}, []
    none = dec.predict(X, n_hist)                                         # frozen decoder, once
    for row in subsets.itertuples():
        C, omit = list(row.calibrated), list(row.omitted)
        pos = ad.calibration_trials(len(s.direction), row.trial_pos)
        key = tuple(omit)
        if omit and key not in cache:                                        # omitted source examples P_O
            om = np.isin(src["direction"], omit)
            cache[key] = dict(X=src["X"][om], F=Zs[om][:, src["n_hist"]:].reshape(-1, D),
                              Q=score.lagged_moment(Zs[om], src["n_hist"], N_LAGS),
                              y_old=dec.predict(src["X"][om], src["n_hist"]).reshape(-1, 2))
        m_hat = ad.dir_bin_means(Zt[pos], s.direction[pos], n_hist, C)
        U, h = score.support_weights(m_hat, len(pos), tau)
        t_om, t_rep = test[np.isin(s.direction[test], omit)], test[np.isin(s.direction[test], C)]
        out = dict(session=name, cell=row.cell, n_dirs=row.n_dirs, arrangement=row.arrangement, rotation=row.rotation,
                   r=row.r, seed=row.seed, n_cal=len(pos), n_test_om=len(t_om), n_test_rep=len(t_rep),
                   neg_ndirs=-row.n_dirs, noadapt_cal=mse(V[pos], none[pos]) / V_S,
                   mse_rep_none=mse(V[t_rep], none[t_rep]) / V_S, r2_none=model.r2(V[test], none[test]))
        if omit:
            out["mse_om_none"] = mse(V[t_om], none[t_om]) / V_S
        opts = dict(offset={}, means={}, mmd=dict(lambda0=LAMBDA0_MMD), fa=fa_options(sfa, monkey))
        for k in ADAPTERS:
            a = ad.make(k, dec, **opts[k]).fit_trials(X, s.direction, n_hist, src, row.trial_pos)
            p = a.predict(X, n_hist)
            out[f"r2_{k}"] = model.r2(V[test], p[test])                     # descriptive (FROZEN.md §10 B1)
            out[f"rep_{k}"] = mse(V[t_rep], p[t_rep]) / V_S - out["mse_rep_none"]
            if hasattr(a, "A_"):
                out[f"normA_{k}"] = score.update_size(a.A_)
            if k == "mmd":
                out["mmd_converged"] = bool(a.opt_["success"])
            if not omit:
                continue
            out[f"harm_{k}"] = mse(V[t_om], p[t_om]) / V_S - out["mse_om_none"]
            c = cache[key]
            out[f"Rma_{k}"] = score.r_ma(c["F"], a.predict(c["X"], src["n_hist"]).reshape(-1, 2), c["y_old"], U, h, V_S)
            if hasattr(a, "A_"):
                out[f"R_{k}"] = score.harm_score_lagged(a.A_, Wl, U, h, c["Q"], V_S)
            if final and k == "means":                                       # claim 2b: R with H_C = I
                out["U_means"] = score.harm_score_lagged(a.A_, Wl, np.eye(D), np.ones(D), c["Q"], V_S)
        rows.append(out)
    return pd.DataFrame(rows), os.getpid(), rc.peak_mb(), rc.blas_threads()


def boot_auroc_diff(df, col_a, col_b, harm_col, seed=BOOT_SEED, n_boot=N_BOOT):
    """AUROC(col_a) − AUROC(col_b), paired: the same session resamples as boot_auroc (same seed, same draws)."""
    groups = {s: g for s, g in df.groupby("session")}
    names = list(groups)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        g = pd.concat([groups[n] for n in rng.choice(names, len(names), replace=True)])
        vals.append(sim.auroc(g[col_a], g[harm_col] > 0) - sim.auroc(g[col_b], g[harm_col] > 0))
    lo, hi = np.nanpercentile(np.array(vals, float), [2.5, 97.5])
    return sim.auroc(df[col_a], df[harm_col] > 0) - sim.auroc(df[col_b], df[harm_col] > 0), lo, hi


def boot_auroc(df, score_col, harm_col, seed=BOOT_SEED, n_boot=N_BOOT):
    """Pooled AUROC and session-level bootstrap 95% percentile CI."""
    groups = {s: g for s, g in df.groupby("session")}
    names = list(groups)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        g = pd.concat([groups[n] for n in rng.choice(names, len(names), replace=True)])
        vals.append(sim.auroc(g[score_col], g[harm_col] > 0))
    vals = np.array(vals, float)
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return sim.auroc(df[score_col], df[harm_col] > 0), lo, hi


def main(argv=None):
    global MONKEY, PLAN
    PLAN = sessions.run_plan(argv, __doc__)
    MONKEY = PLAN["monkey"]
    final = PLAN["role"] == "final"
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args(PLAN["rest"])
    paths = load_paths()
    out = sessions.out_dir(paths["results_root"], "score_real", PLAN)
    (out / "batches").mkdir(parents=True, exist_ok=True)
    dev = PLAN["targets"]
    _, _, _, _, V_S, s2, tau, fa_k = setup(paths, MONKEY)
    tau_rule, vs_rule = rule_constants(paths)
    print(f"source day: σ̂² {s2:.4f}, τ {tau:.5f} (rule {tau_rule}), V_S {V_S:.4f} (rule {vs_rule}); FA k {fa_k}", flush=True)
    assert abs(tau / tau_rule - 1) < 5e-3 and abs(V_S / vs_rule - 1) < 5e-3, "source constants differ from the rule"

    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    todo = [n for n in dev if not (out / "batches" / f"{n}.csv").exists()]
    for n in dev:
        if n not in todo:
            print(f"{n}: already saved, skipped", flush=True)
    memory, t0 = {}, time.time()
    if todo:
        with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
            for df, pid, mem, thr in pool.imap_unordered(session_job, [(n, MONKEY, final) for n in todo]):
                name = df.session.iloc[0]
                tmp = out / "batches" / f"{name}.csv.tmp"
                df.to_csv(tmp, index=False)
                tmp.replace(out / "batches" / f"{name}.csv")
                memory[pid] = dict(mem, blas_threads=thr)
                print(f"{name}: {len(df)} fits saved, {time.time() - t0:.0f} s", flush=True)
        (out / "memory.json").write_text(json.dumps(dict(workers=min(opt.workers, len(todo)),
                                                         seconds=round(time.time() - t0, 1), main_peak=rc.peak_mb(),
                                                         per_worker={str(k): v for k, v in memory.items()}), indent=2),
                                         encoding="utf-8")
    fits = pd.concat([pd.read_csv(out / "batches" / f"{n}.csv") for n in dev], ignore_index=True)
    fits.to_csv(out / "fits.csv", index=False)
    analyse(fits, out, dict(V_S=V_S, sigma2=s2, tau=tau, fa_k=fa_k, monkey=MONKEY, role=PLAN["role"]))


def rule_constants(paths):
    """τ and V_S as fixed before running: the development rule (Chewie) or results/final_checks/constants.csv
    (computed by the frozen rules on the monkey's source day before any outcome, FROZEN.md §10)."""
    if MONKEY == "Chewie":
        return TAU_RULE, VS_RULE
    c = pd.read_csv(paths["results_root"] / "final_checks" / "constants.csv").set_index("monkey").loc[MONKEY]
    return float(c.tau), float(c.V_S)


def analyse(fits, out, consts):
    om = fits[fits.n_dirs < 8].copy()
    n = om.session.nunique()
    if consts.get("role", "development") == "development":
        all_lab = "all 5 sessions"
        sets = {all_lab: om, "without 09-30": om[om.session != DROP]}
    else:
        all_lab = f"all {n} sessions"
        sets = {all_lab: om}                                  # FROZEN §9: no session flagged
    scores = dict(SCORES, **({"U_means": "unweighted prediction change U"} if "U_means" in om else {}))
    rows = []
    for label, df in sets.items():
        for col, name in scores.items():
            a, lo, hi = boot_auroc(df, col, "harm_means")
            works = bool(a >= 0.7 and lo > 0.5)
            rows.append(dict(sessions=label, adapter="means", score=name, auroc=a, ci_lo=lo, ci_hi=hi,
                             works=works if col in ("R_means", "Rma_means") else None, primary=col in ("R_means", "Rma_means")))
        for k in ("offset", "mmd", "fa"):
            for col in [f"Rma_{k}"] + ([f"R_{k}"] if f"R_{k}" in df else []):
                a, lo, hi = boot_auroc(df, col, f"harm_{k}")
                rows.append(dict(sessions=label, adapter=k, score=f"{col.split('_')[0].replace('Rma', 'R_MA')} "
                                 f"({k}, unvalidated)", auroc=a, ci_lo=lo, ci_hi=hi, works=None, primary=False))
    test = pd.DataFrame(rows)
    test.to_csv(out / "test.csv", index=False)
    claim2b = None
    if "U_means" in om:                                       # claim 2b (final run only)
        claim2b = pd.DataFrame([dict(sessions=lab, score=SCORES[col], diff=d, ci_lo=lo, ci_hi=hi, PASS=bool(lo > 0))
                                for lab, df in sets.items() for col in ("R_means", "Rma_means")
                                for d, lo, hi in [boot_auroc_diff(df, col, "U_means", "harm_means")]])
        claim2b.to_csv(out / "claim2b.csv", index=False)

    per = pd.DataFrame([dict(session=s, n=len(g), harmful=float((g.harm_means > 0).mean()),
                             **{name: sim.auroc(g[col], g.harm_means > 0) for col, name in scores.items()
                                if col != "neg_ndirs" or g.n_dirs.nunique() > 1})
                        for s, g in om.groupby("session")])
    per.to_csv(out / "per_session_auroc.csv", index=False)
    det = pd.concat([df.groupby(["arrangement", "r"]).agg(**{k: (f"harm_{k}", lambda x: (x > 0).mean())
                                                             for k in ADAPTERS}).reset_index()
                     .assign(sessions="all 5" if lab == "all 5 sessions" else lab) for lab, df in sets.items()])
    det.to_csv(out / "deterioration.csv", index=False)

    pd.set_option("display.width", 220)
    harm_tab = pd.concat({lab: pd.DataFrame({k: [df[f"harm_{k}"].mean(), df[f"harm_{k}"].median(),
                                                  (df[f"harm_{k}"] > 0).mean(), df[f"rep_{k}"].mean()]
                                              for k in ADAPTERS},
                                             index=["mean harm", "median harm", "deterioration freq.",
                                                    "mean represented change"]) for lab, df in sets.items()})
    eight = fits[fits.n_dirs == 8]
    r2_cols = ["r2_none"] + [f"r2_{k}" for k in ADAPTERS]
    r2_tab = fits.groupby("n_dirs")[r2_cols].mean() if r2_cols[0] in fits else None
    lines = [f"score.py part 2: harm and harm scores on real data (rule: research log 2026-12-20). "
             f"{consts.get('monkey', 'Chewie')}, {consts.get('role', 'development')} sessions.",
             f"Source day: σ̂² {consts['sigma2']:.4f}, τ {consts['tau']:.5f}, V_S {consts['V_S']:.4f}; FA k {consts['fa_k']}; "
             f"MMD converged {fits.mmd_converged.mean():.1%}",
             f"Fits with omitted directions: {len(om)} ({len(om) // om.session.nunique()} per session); 8-direction: {len(eight)}", "",
             "Harm per adapter (harm = Δ omitted test MSE / V_S; > 0 = harmful):", harm_tab.round(4).to_string(), "",
             "8-direction subsets (comparison only), mean represented change / V_S: "
             + ", ".join(f"{k} {eight[f'rep_{k}'].mean():+.4f}" for k in ADAPTERS), "",
             *(["Test-half R² (descriptive), mean over fits by number of calibrated directions:",
                r2_tab.round(4).to_string(), ""] if r2_tab is not None else []),
             "Pre-registered test (primary = means): works if pooled AUROC ≥ 0.7 and bootstrap CI lower end > 0.5",
             test.assign(auroc=test.auroc.round(3), ci_lo=test.ci_lo.round(3), ci_hi=test.ci_hi.round(3))
             .drop(columns="primary").to_string(index=False), "",
             "Per-session AUROC, means fits (descriptive; added before running):", per.round(3).to_string(index=False), "",
             "Deterioration frequency by arrangement and r:", det.round(2).to_string(index=False), ""]
    if claim2b is not None:
        lines += ["Claim 2b: AUROC(score) − AUROC(U), paired session bootstrap (same 2,000 resamples, seed 2026); "
                  "PASS if the 95% CI is above 0:", claim2b.round(4).to_string(index=False), ""]
    for lab in sets:
        t = test[(test.sessions == lab) & test.primary]
        lines.append(f"VERDICT ({lab}): " + "; ".join(f"{r.score} {'WORKS' if r.works else 'does NOT work'} "
                                                       f"(AUROC {r.auroc:.3f}, CI {r.ci_lo:.3f}–{r.ci_hi:.3f})"
                                                       for r in t.itertuples()))
    text = "\n".join(lines)
    print("\n" + text)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, **consts, lambda0_mmd=LAMBDA0_MMD,
                                                     n_boot=N_BOOT, boot_seed=BOOT_SEED,
                                                     sessions=sorted(fits.session.unique())), indent=2, default=float),
                                     encoding="utf-8")
    figures(om, test, per, det, out, all_lab, consts)


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def figures(om, test, per, det, out, all_lab="all 5 sessions", consts=None):
    consts = consts or {}
    dev = consts.get("role", "development") == "development"
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.6))
    ax = axes[0]
    t = test[(test.sessions == all_lab) & (test.adapter == "means")].set_index("score")
    for col, name in SCORES.items():
        fpr, tpr = rc.ga.roc_points(om[col], om.harm_means > 0)
        ax.plot(fpr, tpr, color=COLORS[col], lw=2 if col in ("R_means", "Rma_means") else 1.1,
                label=f"{name}: {t.auroc[name]:.2f} [{t.ci_lo[name]:.2f}, {t.ci_hi[name]:.2f}]")
    ax.plot([0, 1], [0, 1], ls="--", color=MUTED, lw=0.8)
    ax.set_xlabel("false-positive rate", color=TEXT)
    ax.set_ylabel("true-positive rate", color=TEXT)
    ax.set_title(f"A  means adapter, {all_lab}: AUROC [session-bootstrap 95% CI]", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7.5, loc="lower right")
    style(ax)

    ax = axes[1]
    names = list(SCORES.values())
    for i, name in enumerate(names):
        for lab, mk, dx in ((("all 5 sessions", "o", -0.12), ("without 09-30", "s", 0.12)) if dev else ((all_lab, "o", 0),)):
            r = test[(test.sessions == lab) & (test.adapter == "means") & (test.score == name)].iloc[0]
            ax.errorbar(i + dx, r.auroc, yerr=[[r.auroc - r.ci_lo], [r.ci_hi - r.auroc]], fmt=mk, ms=5,
                        color=list(COLORS.values())[i], capsize=3, label=lab if i == 0 else None)
        if name in per:
            ax.scatter(np.full(len(per), i + 0.3), per[name], s=10, color=MUTED, zorder=3,
                       label="single sessions" if i == 0 else None)
    ax.axhline(0.7, color=TEXT, lw=0.8, ls=":")
    ax.axhline(0.5, color=MUTED, lw=0.8, ls="--")
    ax.set_xticks(range(len(names)), [n.replace(" (", "\n(") for n in names], fontsize=7)
    ax.set_ylabel("AUROC (harmful = omitted MSE rises)", color=TEXT)
    ax.set_title("B  pooled AUROC with CI (circle: 5 sessions; square: without 09-30); grey: per session",
                 fontsize=8.5, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7.5)
    style(ax)

    ax = axes[2]
    d = det[det.sessions == ("all 5" if dev else all_lab)]
    arr = ["adjacent2", "opposite2", "adjacent4", "spread4"]
    x = np.arange(len(arr))
    for j, k in enumerate(ADAPTERS):
        vals = [d[d.arrangement == a][k].mean() for a in arr]
        ax.bar(x + (j - 1.5) * 0.2, vals, 0.2, color=COLORS[k], label=k)
    ax.set_xticks(x, arr)
    ax.set_ylabel("deterioration frequency (share of fits with harm > 0)", color=TEXT)
    ax.set_title(f"C  omitted-direction deterioration, {all_lab}, mean over r", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=8)
    style(ax)
    fig.tight_layout()
    fig.savefig(out / "score_real.png", dpi=130)
    plt.close(fig)
    (REPO_ROOT / "docs" / "figures" / sessions.figure_name("score_real.png", PLAN)).write_bytes((out / "score_real.png").read_bytes())


if __name__ == "__main__":
    main()
