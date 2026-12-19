"""Plan 13 part 1: adapters with full 8-direction calibration on the development sessions.
Design rule: research log 2026-12-19, "adapters.py part 1: design rule" (written before fitting).

Sessions: Chewie source + the 5 development sessions; final and Mihili sessions are never read
(irp.model.load refuses final sessions). Only the 8-direction cells (1x8, 2x8, 4x8, 6x8) of the frozen
calibration subsets are used; 2- and 4-direction cells are NOT run here.

    python scripts/run_adapters.py

1. λ0 for the MMD adapter: grid irp.adapters.LAMBDA0_GRID, scored by R² on the calibration-half trials
   NOT used by the subset (never the test half); best mean over sessions × seeds × r is chosen and fixed.
2. Test-half R² / nRMSE (full window and movement period) for none, offset, gain_offset, mmd (chosen λ0).
3. "Done when": an adapter beats none if its seed-mean test R² > none in >= 4 of 5 sessions, at every r.
4. Same-day control table: calibration-half trials not used by ANY frozen subset, per session and direction.

Outputs in results/adapters/: fits.csv, lambda0.csv, test_summary.csv, done_when.csv,
unused_calibration_trials.csv, verdict.txt, config.json, adapters.png (copied to docs/figures/).
"""
import json
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import adapters as ad, calib, model, sessions
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import chronological_halves

MONKEY = "Chewie"
SOURCE = sessions.source(MONKEY)
DEVELOPMENT = sessions.development(MONKEY)
ADAPTERS = ("none", "offset", "gain_offset", "mmd")
BLUE, ORANGE, GREEN, PURPLE, TEXT, MUTED, GRID = "#257de0", "#f47230", "#2a9d5c", "#8a5cd6", "#1f1f1f", "#6b6b6b", "#e6e6e6"
COLORS = dict(none=MUTED, offset=BLUE, gain_offset=GREEN, mmd=ORANGE)


def metrics(V, Vhat, move, vel_sd):
    return dict(r2=model.r2(V, Vhat), nrmse=model.nrmse(V, Vhat, vel_sd),
                r2_move=model.r2(V[:, move], Vhat[:, move]), nrmse_move=model.nrmse(V[:, move], Vhat[:, move], vel_sd))


def fit_and_score(job):
    """Fit one adapter on calibration trials; score on unused calibration-half trials and on the test half."""
    a = ad.make(job["kind"], job["dec"], **job["options"]).fit(job["X_cal"], job["d_cal"], job["n_hist"], job["src"])
    tune = model.r2(job["V_tune"], a.predict(job["X_tune"], job["n_hist"]))
    out = dict(job["meta"], adapter=job["kind"], lambda0=job["options"].get("lambda0", np.nan), tune_r2=tune,
               **metrics(job["V_test"], a.predict(job["X_test"], job["n_hist"]), job["move"], job["vel_sd"]))
    if job["kind"] == "mmd":
        out.update(converged=a.opt_["success"], n_iter=a.opt_["nit"], objective=a.opt_["objective"],
                   objective_at_0=a.opt_["objective_at_0"], norm_A=float(np.linalg.norm(a.A_)))
    return out


def main():
    paths = load_paths()
    out = paths["results_root"] / "adapters"
    out.mkdir(parents=True, exist_ok=True)
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    s0 = model.load(SOURCE, paths)
    dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
    assert np.allclose(np.load(paths["results_root"] / "model" / "decoder.npz")["coef"], dec.coef_)
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)
    vel_sd = dec.vel_sd_
    subsets = calib.load_subsets(paths["results_root"] / "calib_subsets")

    jobs, unused_rows = [], []
    for name in DEVELOPMENT:
        s = model.load(name, paths)
        X, n = dec.session_X(s), len(s.direction)
        test = chronological_halves(n)[1]
        sub = subsets[subsets.session == name]
        used_any = set().union(*map(set, sub.trial_pos))
        for k, pos in ad.unused_calibration_trials(s.direction, used_any).items():
            unused_rows.append(dict(session=name, date=s.date, direction=k, angle=45 * k, n_unused=len(pos),
                                    trial_pos=" ".join(map(str, pos))))
        for row in sub[sub.n_dirs == 8].itertuples():
            pos = ad.calibration_trials(n, row.trial_pos)
            tune = np.setdiff1d(chronological_halves(n)[0], pos)
            meta = dict(session=name, date=s.date, days_since_source=sessions.days_since_source(name),
                        r=row.r, seed=row.seed, n_cal=len(pos), n_tune=len(tune), n_test=len(test))
            base = dict(dec=dec, src=src, X_cal=X[pos], d_cal=s.direction[pos], n_hist=s.n_hist,
                        X_tune=X[tune], V_tune=s.V[tune], X_test=X[test], V_test=s.V[test], move=s.is_movement,
                        vel_sd=vel_sd, meta=meta)
            for kind in ("none", "offset", "gain_offset"):
                jobs.append(dict(base, kind=kind, options={}))
            for lam in ad.LAMBDA0_GRID:
                jobs.append(dict(base, kind="mmd", options=dict(lambda0=lam)))
        print(f"{name}: {len(sub[sub.n_dirs == 8])} eight-direction subsets")
    pd.DataFrame(unused_rows).to_csv(out / "unused_calibration_trials.csv", index=False)

    jobs.sort(key=lambda j: (j["kind"] != "mmd", -j["meta"]["r"], j["options"].get("lambda0", 1)))  # slow first
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 1)) as ex:
        rows = list(ex.map(fit_and_score, jobs, chunksize=1))
    fits = pd.DataFrame(rows).sort_values(["session", "r", "seed", "adapter", "lambda0"])
    fits.to_csv(out / "fits.csv", index=False)

    # 1. λ0 choice (calibration-half trials not in the subset; never the test half)
    mm = fits[fits.adapter == "mmd"]
    lam_tab = mm.groupby("lambda0").agg(tune_r2=("tune_r2", "mean"), test_r2=("r2", "mean"),
                                        converged=("converged", "mean"), norm_A=("norm_A", "mean")).reset_index()
    lam_tab.to_csv(out / "lambda0.csv", index=False)
    lam_star = float(lam_tab.loc[lam_tab.tune_r2.idxmax(), "lambda0"])
    chosen_fits = pd.concat([fits[fits.adapter != "mmd"], mm[mm.lambda0 == lam_star]])

    # 2. test-half summary
    summ = (chosen_fits.groupby(["adapter", "r", "session", "date"])
            [["r2", "nrmse", "r2_move", "nrmse_move", "tune_r2"]].mean().reset_index())
    summ.to_csv(out / "test_summary.csv", index=False)

    # 3. done-when
    piv = summ.pivot_table(index=["r", "session"], columns="adapter", values="r2")
    done_rows = []
    for a in ADAPTERS[1:]:
        for r in calib.TRIALS_PER_DIR:
            wins = int((piv.loc[r, a] > piv.loc[r, "none"]).sum())
            done_rows.append(dict(adapter=a, r=r, sessions_beating_none=wins, passes=wins >= 4))
    done = pd.DataFrame(done_rows)
    done.to_csv(out / "done_when.csv", index=False)
    verdicts = {a: bool(done[done.adapter == a].passes.all()) for a in ADAPTERS[1:]}

    pd.set_option("display.width", 200)
    lines = ["Adapters, full 8-direction calibration, development test halves (rule: research log 2026-12-19).", "",
             "λ0 tuning (MMD; score = R² on unused calibration-half trials):", lam_tab.round(4).to_string(index=False),
             f"chosen λ0 = {lam_star:g}", "",
             "Test-half R² (mean over seeds) per r and session:",
             piv.round(3).to_string(), "",
             "Test-half nRMSE (mean over seeds):",
             summ.pivot_table(index=["r", "session"], columns="adapter", values="nrmse").round(3).to_string(), "",
             "Done-when (seed-mean test R² > none in >= 4/5 sessions, at every r):",
             done.to_string(index=False), "",
             "VERDICT: " + "; ".join(f"{a}: {'beats none' if v else 'does NOT beat none'}" for a, v in verdicts.items())]
    text = "\n".join(lines)
    print("\n" + text)
    (out / "verdict.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, decoder=chosen, d_adapt=ad.D_ADAPT, lambda0_grid=ad.LAMBDA0_GRID, lambda0_chosen=lam_star,
        bandwidth_factors=ad.BANDWIDTH_FACTORS, n_src_per_dir=ad.N_SRC_PER_DIR, max_iter=ad.MAX_ITER,
        gain_clip=ad.G_CLIP, cells="8-direction only (1x8, 2x8, 4x8, 6x8), seeds 0-2"), indent=2, default=str),
        encoding="utf-8")
    figure(summ, lam_tab, lam_star, out / "adapters.png")
    (REPO_ROOT / "docs" / "figures" / "adapters_full_coverage.png").write_bytes((out / "adapters.png").read_bytes())


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def figure(summ, lam_tab, lam_star, path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    ax = axes[0]
    g = summ.groupby(["adapter", "r"]).r2.agg(["mean", "min", "max"]).reset_index()
    for a in ADAPTERS:
        h = g[g.adapter == a]
        ax.errorbar(h.r, h["mean"], yerr=[h["mean"] - h["min"], h["max"] - h["mean"]], fmt="o-", ms=6, capsize=0,
                    color=COLORS[a], mec="white", label=a, elinewidth=1)
    ax.set_xticks([1, 2, 4, 6])
    ax.set_xlabel("calibration trials per direction (8 directions)", color=TEXT)
    ax.set_ylabel("test-half R² (mean over sessions; bars = range)", color=TEXT)
    ax.set_title("A  Full-coverage adaptation, development sessions", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1]
    piv = summ[summ.r == 6].pivot(index="date", columns="adapter", values="r2")
    x = np.arange(len(piv))
    for j, a in enumerate(ADAPTERS):
        ax.bar(x + (j - 1.5) * 0.2, piv[a], 0.2, color=COLORS[a], label=a)
    ax.set_xticks(x)
    ax.set_xticklabels([d[5:] for d in piv.index], fontsize=8)
    ax.set_ylabel("test-half R² (r = 6, mean over seeds)", color=TEXT)
    ax.set_title("B  Per session, 6 trials per direction", fontsize=9, loc="left", color=TEXT)
    style(ax)

    ax = axes[2]
    ax.semilogx(lam_tab.lambda0, lam_tab.tune_r2, "o-", color=ORANGE, mec="white", label="tuning score (unused calib. trials)")
    ax.axvline(lam_star, color=TEXT, ls="--", lw=1)
    ax.set_xlabel("λ0", color=TEXT)
    ax.set_ylabel("mean R² (MMD adapter)", color=TEXT)
    ax.set_title(f"C  λ0 tuning; chosen λ0 = {lam_star:g}", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
