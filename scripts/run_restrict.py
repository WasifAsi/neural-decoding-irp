"""restrict.py (plan 15, RQ3): selective penalty vs controls for the means adapter, development sessions.
Rule: research log 2026-12-20, "restrict.py: rule" (+ descriptive additions), written before running.
Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §10).

    python scripts/run_restrict.py --workers N [--monkey Chewie|Mihili --role development|final]

Final run (FROZEN.md §7, §8): no tuning. The penalties are the frozen grid points (FROZEN_IDX: fixed λ0 = λ0′·10⁶,
γ_P = λ0′/Ĝ_P·10^3.5, ρ = 10^−1.75), with λ0′ and τ of the monkey's own source day (Chewie 0.0018 / 0.0153 as in the
rule; Mihili from results/final_checks/constants.csv); the whole grid is still fitted for the trade-off curves.

One worker per session (1 BLAS thread); each session's grid of fits saved to batches/<session>.csv as soon as it
finishes and skipped on a re-run. Outputs in results/restrict/ (development) or results/final/<monkey>/restrict/: batches/, fits.csv, tuning.csv, outcomes.csv,
criterion.csv, by_layout.csv, summary.txt, config.json, memory.json, restrict.png (copied to docs/figures/).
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
import run_mmd_recheck as rc  # noqa: E402  (memory helpers)

from irp import adapters as ad, calib, model, restrict as rs, score, sessions, study3  # noqa: E402
from irp.model import N_LAGS  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEY = "Chewie"
DEVELOPMENT = sessions.development(MONKEY)
PLAN = sessions.run_plan([])                               # replaced in main() by the command line
D = ad.D_ADAPT
TAU, LAM0, VS_RULE = 0.0153, 0.0018, 0.2249
G_HAT = dict(R=0.030, supp=0.145, sens=0.918)              # median largest eigenvalues (timing test, in the rule)
C_GRID = np.arange(-2, 3.51, 0.5)                          # 12 exponents


def make_grids(lam0):
    """Penalty grids relative to the source day's λ0′ (Chewie: LAM0 as in the rule)."""
    return dict(lam=lam0 * 10.0 ** np.arange(0, 6.01, 0.5),
                rho=np.r_[0, 10.0 ** np.arange(-2.75, 0.01, 0.25)],
                **{k: np.r_[0, lam0 / g * 10.0 ** C_GRID] for k, g in G_HAT.items()})


GRIDS = make_grids(LAM0)
FROZEN_IDX = dict(none=0, A0=0, lam=12, rho=5, R=12, supp=12, sens=12)     # FROZEN.md §8 (grid points)
FROZEN_CHEWIE = dict(lam=1800, rho=0.0178, R=189.7, supp=39.26, sens=6.201)  # the §8 numbers, checked below
PILOT = dict(Jango="jango_pilot", Spike="spike_pilot")
FROZEN_V2_V3 = dict(Jango=dict(lam=4800.8, R=506.05, supp=104.70, sens=16.538, rho=0.0178),     # v2 §7, v3 §7
                    Spike=dict(lam=3093.2, R=326.05, supp=67.458, sens=10.655, rho=0.0178))
METHODS = ("none", "A0", "lam", "rho", "R", "supp", "sens")
NAMES = dict(none="none", A0="A0", lam="fixed λ0", rho="shrinkage ρA0", R="selective A_γ", supp="support-only",
             sens="sensitivity-only")
LABEL_OFFSET = dict(supp=(-4, 6), R=(4, -10), rho=(-4, 6), lam=(4, 6), none=(4, -10))   # panel D label placement
LAYOUTS = ("adjacent2", "opposite2", "adjacent4", "spread4")
DROP = "Chewie_20160930_001"
FIT_KEY = ["session", "cell", "arrangement", "rotation", "seed"]           # one calibration subset
N_BOOT, BOOT_SEED = 10_000, 2026
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COL = dict(none=MUTED, A0="#1f1f1f", lam="#8c6d31", rho="#257de0", R="#2a9d6f", supp="#8a5cd6", sens="#f47230")


def session_context(name, monkey="Chewie", lam0=LAM0, tau=TAU, subsets_dir="calib_subsets"):
    """Frozen decoder, source quantities and the test half of one target session; its 2- and 4-direction subsets."""
    paths = load_paths()
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    s0 = model.load(sessions.source(monkey), paths)
    dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)
    s = model.load(name, paths)
    X = dec.session_X(s)
    test = chronological_halves(len(s.direction))[1]
    Zl = model.lagged(ad._scores(dec, ad._sqrt_kept(dec, X))[..., :D], s.n_hist, N_LAGS)[test]
    subsets = calib.load_subsets(paths["results_root"] / subsets_dir)
    return dict(name=name, dec=dec, src=src, s=s, X=X, lam0=lam0, tau=tau,
                Zs=ad._scores(dec, ad._sqrt_kept(dec, src["X"]))[..., :D], Wl=score.lag_weights(dec, D),
                V_S=float((s0.V ** 2).sum(-1).mean()), Vt=s.V[test], dt=s.direction[test],
                none_t=dec.predict(X, s.n_hist)[test], Zl_flat=Zl.reshape(-1, Zl.shape[-1]),
                subsets=subsets[(subsets.session == name) & (subsets.n_dirs < 8)])


def fit_inputs(ctx, row):
    """Means adapter on one subset; omitted/calibrated lists; the three penalty matrices; A0; row metadata."""
    m = ad.make("means", ctx["dec"]).fit_trials(ctx["X"], ctx["s"].direction, ctx["s"].n_hist, ctx["src"], row.trial_pos)
    assert abs(m.lambda0_ / ctx["lam0"] - 1) < 0.03                 # Chewie: rule value 0.0018 (exact 0.001805)
    om, cal = list(row.omitted), list(row.calibrated)
    src, Wl, V_S = ctx["src"], ctx["Wl"], ctx["V_S"]
    Q = score.lagged_moment(ctx["Zs"][np.isin(src["direction"], om)], src["n_hist"], N_LAGS)
    U, h = score.support_weights(m.m_hat_, m.n_, ctx["tau"])
    G = dict(R=rs.quad_r(Wl, U, h, Q, V_S), supp=rs.quad_support(U, h), sens=rs.quad_r(Wl, np.eye(D), np.ones(D), Q, V_S))
    meta = dict(session=ctx["name"], cell=row.cell, arrangement=row.arrangement, n_dirs=row.n_dirs, r=row.r,
                rotation=row.rotation, seed=row.seed)
    return m, om, cal, G, rs.fit_penalized(m.m_hat_, m.m_src_, m.lambda0_), meta


def errors(ctx, A, om, cal, G_R):
    """E_O, E_C (test half) and R for update A (None = no adaptation)."""
    none_t, dec = ctx["none_t"], ctx["dec"]
    pred = none_t if A is None else none_t + rs.prediction_change(A, ctx["Wl"], ctx["Zl_flat"]).reshape(none_t.shape)
    return dict(E_O=rs.direction_rmse(ctx["Vt"], pred, ctx["dt"], om, dec.vel_sd_),
                E_C=rs.direction_rmse(ctx["Vt"], pred, ctx["dt"], cal, dec.vel_sd_),
                R=np.nan if A is None else float(rs.vec(A) @ G_R @ rs.vec(A)))


def session_job(job):
    """job = (target session, monkey, λ0′ for the grids, τ[, subsets folder]) (Study 2 passes jango_calib_subsets)."""
    name, monkey, lam0, tau = job[:4]
    ctx = session_context(name, monkey, lam0, tau, *job[4:])
    grids = make_grids(lam0)
    rows = []
    for row in ctx["subsets"].itertuples():
        m, om, cal, G, A0, meta = fit_inputs(ctx, row)
        configs = [("none", 0, 0.0, None), ("A0", 0, 1.0, A0)]
        configs += [("lam", i, v, rs.fit_penalized(m.m_hat_, m.m_src_, v)) for i, v in enumerate(grids["lam"])]
        configs += [("rho", i, v, v * A0) for i, v in enumerate(grids["rho"])]
        configs += [(k, i, v, rs.fit_penalized(m.m_hat_, m.m_src_, m.lambda0_, G[k], v))
                    for k in G_HAT for i, v in enumerate(grids[k])]
        for method, idx, value, A in configs:
            rows.append(dict(meta, method=method, idx=idx, value=value, **errors(ctx, A, om, cal, G["R"])))
    return name, pd.DataFrame(rows), ctx["V_S"], os.getpid(), rc.peak_mb(), rc.blas_threads()


def loso(fits, sess):
    """Per held-out session and method: grid index with the lowest mean E_O on the other sessions; tuned rows."""
    f = fits[fits.session.isin(sess)]
    means = f.groupby(["method", "session", "idx"]).E_O.mean().reset_index()
    tuned, choices = [], []
    for s in sess:
        for m in METHODS:
            t = means[(means.method == m) & (means.session != s)].groupby("idx").E_O.mean()
            i = int(t.idxmin())
            choices.append(dict(held_out=s, method=m, idx=i, value=float(GRIDS[m][i]) if m in GRIDS else np.nan,
                                n_grid=len(GRIDS[m]) if m in GRIDS else 1))
            tuned.append(f[(f.session == s) & (f.method == m) & (f.idx == i)])
    return pd.concat(tuned, ignore_index=True), pd.DataFrame(choices)


def frozen_choice(fits, sess):
    """Final run: the frozen grid point of every method (FROZEN.md §8), the same for every session; no tuning."""
    f = fits[fits.session.isin(sess)]
    tuned, choices = [], []
    for s in sess:
        for m in METHODS:
            i = FROZEN_IDX[m]
            choices.append(dict(held_out=s, method=m, idx=i, value=float(GRIDS[m][i]) if m in GRIDS else np.nan,
                                n_grid=len(GRIDS[m]) if m in GRIDS else 1))
            tuned.append(f[(f.session == s) & (f.method == m) & (f.idx == i)])
    return pd.concat(tuned, ignore_index=True), pd.DataFrame(choices)


def boot_ci(x, seed=BOOT_SEED, n=N_BOOT):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    b = x[rng.integers(0, len(x), (n, len(x)))].mean(1)
    return float(x.mean()), *np.percentile(b, [2.5, 97.5])


def analyse(fits, sess, label, final=False):
    tuned, choices = frozen_choice(fits, sess) if final else loso(fits, sess)
    wide = tuned.pivot_table(index=FIT_KEY, columns="method", values=["E_O", "E_C"])
    assert len(wide) == len(tuned) // len(METHODS), "one row per fit expected"
    per = wide.groupby("session").mean()
    rows = []
    for m in METHODS:
        if m == "R":
            continue
        d = per[("E_O", m)] - per[("E_O", "R")]
        mean, lo, hi = boot_ci(d)
        rows.append(dict(sessions=label, comparison=f"{NAMES[m]} − selective", mean=mean, ci_lo=lo, ci_hi=hi,
                         **{s.split("_")[1]: v for s, v in d.items()}))
    delta = per[("E_O", "R")] - per[("E_O", "rho")]
    mean, lo, hi = boot_ci(delta)
    ec_ratio = per[("E_C", "R")].mean() / per[("E_C", "rho")].mean()
    crit = dict(sessions=label, delta_mean=mean, ci_lo=lo, ci_hi=hi, ec_ratio=ec_ratio,
                part1=bool(mean < 0 and hi < 0), part2=bool(ec_ratio <= 1.05))
    crit["PASS"] = crit["part1"] and crit["part2"]
    out = pd.DataFrame([dict(sessions=label, method=m, E_O=per[("E_O", m)].mean(), E_C=per[("E_C", m)].mean(),
                             deterioration=float((wide[("E_O", m)] > wide[("E_O", "none")]).mean()))
                        for m in METHODS])
    lay = tuned.groupby(["method", "arrangement"])[["E_O", "E_C"]].mean().reset_index().assign(split="layout", sessions=label)
    byr = tuned.groupby(["method", "r"])[["E_O", "E_C"]].mean().reset_index().assign(split="r", sessions=label)
    choices["sessions"] = label
    flags = choices.groupby("method").idx.agg(lambda x: int(x.max() - x.min())).rename("spread").reset_index()
    flags["flag_gt1"] = flags.spread > 1
    choices = choices.merge(flags, on="method")
    choices["at_edge"] = [(m in GRIDS) and (i in (0, n - 1)) for m, i, n in zip(choices.method, choices.idx, choices.n_grid)]
    return dict(crit=crit, controls=pd.DataFrame(rows), outcomes=out, layout=pd.concat([lay, byr]), choices=choices,
                per=per, tuned=tuned)


def plan_constants(paths):
    """λ0′ (for the grids) and τ of the plan's monkey: the rule values for Chewie, else results/final_checks/constants.csv."""
    if PLAN["monkey"] == "Chewie":
        return LAM0, TAU
    if PLAN["monkey"] in PILOT:                            # Studies 2 and 3: own source day (FROZEN_v2 / v3 §6)
        c = json.loads((paths["results_root"] / PILOT[PLAN["monkey"]] / "source.json").read_text(encoding="utf-8"))
        return float(c["lambda0_means"]), float(c["tau"])
    c = pd.read_csv(paths["results_root"] / "final_checks" / "constants.csv").set_index("monkey").loc[PLAN["monkey"]]
    return float(c.lambda0_prime), float(c.tau)


def main(argv=None):
    global MONKEY, DEVELOPMENT, PLAN, GRIDS
    PLAN = sessions.run_plan(argv, __doc__, extra=("Spike",))
    PLAN = study3.limit_plan(PLAN, load_paths()["results_root"])        # Spike final: only sessions that pass §13
    MONKEY, DEVELOPMENT = PLAN["monkey"], PLAN["targets"]
    final = PLAN["role"] == "final" or MONKEY == "Spike"    # frozen penalties, no tuning (Spike: development too)
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args(PLAN["rest"])
    paths = load_paths()
    lam0, tau = plan_constants(paths)
    GRIDS = make_grids(lam0)
    if final and MONKEY == "Chewie":                       # the frozen points are the §8 numbers
        for m, v in FROZEN_CHEWIE.items():
            assert abs(GRIDS[m][FROZEN_IDX[m]] / v - 1) < 2e-3, (m, GRIDS[m][FROZEN_IDX[m]], v)
    if final and MONKEY in FROZEN_V2_V3:                   # the frozen descriptive RQ3 tables
        for m, v in FROZEN_V2_V3[MONKEY].items():
            assert abs(GRIDS[m][FROZEN_IDX[m]] / v - 1) < 2e-3, (m, GRIDS[m][FROZEN_IDX[m]], v)
    subsets_dir = f"{MONKEY.lower()}_calib_subsets" if MONKEY in PILOT else "calib_subsets"
    out = sessions.out_dir(paths["results_root"], "restrict", PLAN)
    (out / "batches").mkdir(parents=True, exist_ok=True)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    todo = [n for n in DEVELOPMENT if not (out / "batches" / f"{n}.csv").exists()]
    memory, t0 = {}, time.time()
    if todo:
        with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
            for name, df, V_S, pid, mem, thr in pool.imap_unordered(session_job, [(n, MONKEY, lam0, tau, subsets_dir) for n in todo]):
                assert MONKEY != "Chewie" or abs(V_S - VS_RULE) < 5e-5
                tmp = out / "batches" / f"{name}.csv.tmp"
                df.to_csv(tmp, index=False)
                tmp.replace(out / "batches" / f"{name}.csv")
                memory[pid] = dict(mem, blas_threads=thr)
                n_fit = len(df.drop_duplicates(FIT_KEY))
                print(f"{name}: {n_fit} fits × {len(df) // n_fit} configs saved, "
                      f"{time.time() - t0:.0f} s", flush=True)
        (out / "memory.json").write_text(json.dumps(dict(workers=min(opt.workers, len(todo)), seconds=round(time.time() - t0, 1),
                                                         main_peak=rc.peak_mb(), per_worker={str(k): v for k, v in memory.items()}),
                                                    indent=2), encoding="utf-8")
    fits = pd.concat([pd.read_csv(out / "batches" / f"{n}.csv") for n in DEVELOPMENT], ignore_index=True)
    fits.to_csv(out / "fits.csv", index=False)
    if final:                                              # FROZEN §9: no session flagged
        res = {all_label(): analyse(fits, DEVELOPMENT, all_label(), final=True)}
    else:
        res = {lab: analyse(fits, ss, lab) for lab, ss in
               (("all 5 sessions", DEVELOPMENT), ("without 09-30", [s for s in DEVELOPMENT if s != DROP]))}
    crit = pd.DataFrame([r["crit"] for r in res.values()])
    crit.to_csv(out / "criterion.csv", index=False)
    pd.concat([r["controls"] for r in res.values()]).to_csv(out / "controls.csv", index=False)
    pd.concat([r["outcomes"] for r in res.values()]).to_csv(out / "outcomes.csv", index=False)
    pd.concat([r["layout"] for r in res.values()]).to_csv(out / "by_layout.csv", index=False)
    pd.concat([r["choices"] for r in res.values()]).to_csv(out / "tuning.csv", index=False)

    pd.set_option("display.width", 230)
    lines = [f"restrict.py (RQ3): selective penalty vs controls, means adapter, {PLAN['label']} "
             "(rule: research log 2026-12-20).", f"Fits: {len(fits[fits.method == 'none'])} "
             "(2- and 4-direction); E = RMSE / source velocity SD, directions weighted equally; "
             + ("penalties = frozen values (FROZEN.md §8), no tuning." if final else "tuning = leave-one-session-out."),
             f"λ0′ for the grids {lam0:.6g}, τ {tau:.5g}; frozen values: "
             + ", ".join(f"{NAMES[m]} {GRIDS[m][FROZEN_IDX[m]]:.4g}" for m in ("lam", "rho", "R", "supp", "sens")), ""]
    for lab, r in res.items():
        c = r["crit"]
        ch = r["choices"]
        lines += [f"=== {lab} ===",
                  "Mean over held-out sessions:", r["outcomes"].drop(columns="sessions").round(4).to_string(index=False), "",
                  "Per held-out session E_O:", r["per"]["E_O"][list(METHODS)].round(4).to_string(), "",
                  f"Criterion: Δ = E_O(selective) − E_O(shrinkage) = {c['delta_mean']:+.4f} [{c['ci_lo']:+.4f}, {c['ci_hi']:+.4f}] "
                  f"(part 1 {'met' if c['part1'] else 'NOT met'}); E_C ratio selective / shrinkage = {c['ec_ratio']:.3f} "
                  f"(part 2 {'met' if c['part2'] else 'NOT met'}) -> {'PASS' if c['PASS'] else 'FAIL'}",
                  "Controls minus selective (E_O; < 0 = control better):",
                  r["controls"].drop(columns="sessions").round(4).to_string(index=False), "",
                  "Tuned grid index per held-out session (value in brackets; spread = max − min index):",
                  ch.pivot_table(index="method", columns="held_out", values="idx").to_string(),
                  ch.drop_duplicates("method")[["method", "spread", "flag_gt1"]].to_string(index=False),
                  "At a grid edge: " + (", ".join(f"{m} ({s.split('_')[1]})" for m, s in
                                                  zip(ch[ch.at_edge].method, ch[ch.at_edge].held_out)) or "none"), "",
                  "By layout (E_O / E_C):",
                  r["layout"][r["layout"].split == "layout"].pivot_table(index="arrangement", columns="method",
                                                                       values="E_O")[list(METHODS)].loc[list(LAYOUTS)].round(4).to_string(),
                  r["layout"][r["layout"].split == "layout"].pivot_table(index="arrangement", columns="method",
                                                                       values="E_C")[list(METHODS)].loc[list(LAYOUTS)].round(4).to_string(),
                  "By r (E_O):", r["layout"][r["layout"].split == "r"].pivot_table(index="r", columns="method",
                                                                                  values="E_O")[list(METHODS)].round(4).to_string(), ""]
    if final and MONKEY in PILOT:
        study = dict(Jango="Study 2, FROZEN_v2 §7", Spike="Study 3, FROZEN_v3 §7")[MONKEY]
        lines += [f"RQ3 criterion as computed (DESCRIPTIVE ONLY in {study}; not a test): "
                  f"{'met' if res[all_label()]['crit']['PASS'] else 'not met'}"]
    elif final:
        lines += [f"VERDICT (RQ3, {all_label()}): {'PASS' if res[all_label()]['crit']['PASS'] else 'FAIL'} (no session flagged)"]
    else:
        lines += [f"VERDICT (primary, all 5 sessions): {'PASS' if res['all 5 sessions']['crit']['PASS'] else 'FAIL'}; "
                  f"without 09-30: {'PASS' if res['without 09-30']['crit']['PASS'] else 'FAIL'}"]
    text = "\n".join(lines)
    print(text)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, monkey=MONKEY, role=PLAN["role"], targets=DEVELOPMENT,
                                                     frozen_idx=FROZEN_IDX if final else None, tau=tau, lambda0=lam0, g_hat=G_HAT,
                                                     grids={k: list(map(float, v)) for k, v in GRIDS.items()},
                                                     n_boot=N_BOOT, boot_seed=BOOT_SEED,
                                                     criterion=crit.to_dict(orient="records")), indent=2, default=str),
                                     encoding="utf-8")
    figure(res, out / "restrict.png")
    (REPO_ROOT / "docs" / "figures" / sessions.figure_name("restrict.png", PLAN)).write_bytes((out / "restrict.png").read_bytes())


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def all_label():
    """Label of the all-sessions analysis ('all 5 sessions' in the development run)."""
    return f"all {len(DEVELOPMENT)} sessions"


def figure(res, path):
    r = res[all_label()]
    n = len(DEVELOPMENT)
    fig, axes = plt.subplots(1, 4, figsize=(20, 4.6))
    labels = [f"{s.split('_')[1][4:6]}-{s.split('_')[1][6:]}" for s in DEVELOPMENT]
    ax = axes[0]
    per = r["per"]["E_O"].loc[DEVELOPMENT]
    for j, m in enumerate(METHODS):
        ax.plot(range(n), per[m], marker="o", ms=4, lw=2 if m in ("R", "rho") else 1, color=COL[m], label=NAMES[m])
    ax.set_xticks(range(n), labels)
    ax.set_ylabel("E_O (omitted RMSE / vel SD), " + ("frozen penalties" if PLAN["role"] == "final" or MONKEY == "Spike" else "LOSO-tuned"), color=TEXT)
    ax.set_title("A  omitted-direction error per held-out session", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7)
    style(ax)

    ax = axes[1]
    comps = [("rho", "shrinkage")] + [(m, NAMES[m]) for m in ("supp", "sens", "lam", "A0", "none")]
    for i, lab in enumerate(res):
        c = res[lab]
        for j, (m, nm) in enumerate(comps):
            if m == "rho":
                mean, lo, hi = -c["crit"]["delta_mean"], -c["crit"]["ci_hi"], -c["crit"]["ci_lo"]
            else:
                row = c["controls"][c["controls"].comparison == f"{NAMES[m]} − selective"].iloc[0]
                mean, lo, hi = row["mean"], row.ci_lo, row.ci_hi
            ax.errorbar(j + (i - 0.5) * 0.3, mean, yerr=[[mean - lo], [hi - mean]], fmt="os"[i], color=COL[m], capsize=3,
                        label=lab if j == 0 else None, mfc="white" if i else COL[m])
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_xticks(range(len(comps)), [nm for _, nm in comps], fontsize=7, rotation=20)
    ax.set_ylabel("E_O(control) − E_O(selective)  (> 0: selective better)", color=TEXT)
    title = f"all {n} sessions" if MONKEY == "Spike" else "filled: 5 sessions; open: without 09-30"
    ax.set_title(f"B  session-bootstrap 95% CI ({title})", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7)
    style(ax)

    ax = axes[2]
    lay = r["layout"][r["layout"].split == "layout"]
    x = np.arange(len(LAYOUTS))
    for j, m in enumerate(METHODS):
        v = lay[lay.method == m].set_index("arrangement").loc[list(LAYOUTS), "E_O"]
        ax.bar(x + (j - 3) * 0.12, v, 0.12, color=COL[m], label=NAMES[m])
    ax.set_xticks(x, LAYOUTS)
    lo = lay.E_O.min()
    ax.set_ylim(lo * 0.9, lay.E_O.max() * 1.03)
    ax.set_ylabel("E_O, mean over held-out sessions", color=TEXT)
    ax.set_title("C  omitted error by calibration layout", fontsize=9, loc="left", color=TEXT)
    style(ax)

    ax = axes[3]
    o = r["outcomes"].set_index("method")
    for m in METHODS:
        ax.scatter(o.E_C[m], o.E_O[m], color=COL[m], s=40, zorder=3)
        ax.annotate(NAMES[m], (o.E_C[m], o.E_O[m]), fontsize=7, color=COL[m], xytext=LABEL_OFFSET.get(m, (4, 3)),
                    textcoords="offset points", ha="right" if m in ("supp", "rho") else "left")
    ax.set_xlabel("E_C (represented)", color=TEXT)
    ax.set_ylabel("E_O (omitted)", color=TEXT)
    ax.set_title("D  trade-off, mean over held-out sessions", fontsize=9, loc="left", color=TEXT)
    style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
