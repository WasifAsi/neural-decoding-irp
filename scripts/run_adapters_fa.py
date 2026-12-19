"""Plan 13 part 2a: FA stabilisation (after Degenhart et al. 2020) next to none / offset / mmd.
Rule: research log 2026-12-19, "adapters.py part 2: rules" (written before fitting).

Sessions: Chewie source + the 5 development sessions; final and Mihili sessions are never read
(irp.model.load refuses final sessions). Only the 8-direction cells of the frozen calibration subsets.

    python scripts/run_adapters_fa.py

1. Number of FA factors on the source day: chronological 5-fold CV of the held-out log-likelihood,
   smallest k within 1 SE of the best; then the source FA is fitted once and frozen.
2. none, offset, mmd (λ0 = 1e-3 frozen) and fa on every 8-direction subset; test-half R² / nRMSE.
   none / offset / mmd must reproduce part 1 (results/adapters/fits.csv).
3. Done when: fa's seed-mean test R² > none in >= 4/5 sessions at every r.

Outputs in results/adapters_fa/: fa_k_cv.csv, fits.csv, test_summary.csv, done_when.csv, verdict.txt,
config.json, adapters_fa.png (copied to docs/figures/).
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
LAMBDA0 = 1e-3                       # frozen in plan 13 part 1
ADAPTERS = ("none", "offset", "mmd", "fa")
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COLORS = dict(none=MUTED, offset="#257de0", mmd="#f47230", fa="#8a5cd6")


def metrics(V, Vhat, move, vel_sd):
    return dict(r2=model.r2(V, Vhat), nrmse=model.nrmse(V, Vhat, vel_sd),
                r2_move=model.r2(V[:, move], Vhat[:, move]), nrmse_move=model.nrmse(V[:, move], Vhat[:, move], vel_sd))


def fit_and_score(job):
    """Fit one adapter on the subset's calibration trials (fit_trials refuses test-half positions)."""
    a = ad.make(job["kind"], job["dec"], **job["options"]).fit_trials(
        job["X"], job["direction"], job["n_hist"], job["src"], job["pos"])
    test = job["test"]
    out = dict(job["meta"], adapter=job["kind"],
               **metrics(job["V"][test], a.predict(job["X"][test], job["n_hist"]), job["move"], job["vel_sd"]))
    if job["kind"] == "fa":
        out.update(stable_iterations=a.n_iter_, rotation_from_identity=float(np.linalg.norm(a.O_ - np.eye(len(a.O_)))),
                   unstable_channels=" ".join(c for c, s in zip(job["dec"].kept_channels, a.stable_) if not s))
    if job["kind"] == "mmd":
        out.update(converged=a.opt_["success"])
    return out


def main():
    paths = load_paths()
    out = paths["results_root"] / "adapters_fa"
    out.mkdir(parents=True, exist_ok=True)
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    s0 = model.load(SOURCE, paths)
    dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
    assert np.allclose(np.load(paths["results_root"] / "model" / "decoder.npz")["coef"], dec.coef_)
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)

    # 1. FA factors on the source day only
    cv = pd.DataFrame(ad.fa_cv(ad.window_points(dec, src["X"], s0.n_hist)))
    cv.to_csv(out / "fa_k_cv.csv", index=False)
    k = ad.select_k(cv)
    sfa = ad.fit_source_fa(dec, src, k)
    print(f"FA factors on the source day: k = {k}")

    # 2. all adapters on the 8-direction subsets
    subsets = calib.load_subsets(paths["results_root"] / "calib_subsets")
    jobs = []
    for name in DEVELOPMENT:
        s = model.load(name, paths)
        X, n = dec.session_X(s), len(s.direction)
        test = chronological_halves(n)[1]
        for row in subsets[(subsets.session == name) & (subsets.n_dirs == 8)].itertuples():
            meta = dict(session=name, date=s.date, days_since_source=sessions.days_since_source(name),
                        r=row.r, seed=row.seed, n_cal=len(row.trial_pos), n_test=len(test))
            base = dict(dec=dec, src=src, X=X, V=s.V, direction=s.direction, n_hist=s.n_hist, pos=row.trial_pos,
                        test=test, move=s.is_movement, vel_sd=dec.vel_sd_, meta=meta)
            opts = dict(none={}, offset={}, mmd=dict(lambda0=LAMBDA0), fa=dict(source_fa=sfa))
            jobs += [dict(base, kind=a, options=opts[a]) for a in ADAPTERS]
    jobs.sort(key=lambda j: (j["kind"] != "mmd", -j["meta"]["r"]))
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 1)) as ex:
        fits = pd.DataFrame(list(ex.map(fit_and_score, jobs, chunksize=1)))
    fits = fits.sort_values(["session", "r", "seed", "adapter"]).reset_index(drop=True)
    fits.to_csv(out / "fits.csv", index=False)

    # part-1 reproduction check
    p1 = pd.read_csv(paths["results_root"] / "adapters" / "fits.csv")
    p1 = p1[(p1.adapter != "mmd") | (p1.lambda0 == LAMBDA0)]
    m = fits.merge(p1[["session", "r", "seed", "adapter", "r2"]], on=["session", "r", "seed", "adapter"],
                   suffixes=("", "_part1"))
    repro = float((m.r2 - m.r2_part1).abs().max())

    summ = fits.groupby(["adapter", "r", "session", "date"])[["r2", "nrmse", "r2_move", "nrmse_move"]].mean().reset_index()
    summ.to_csv(out / "test_summary.csv", index=False)
    piv = summ.pivot_table(index=["r", "session"], columns="adapter", values="r2")[list(ADAPTERS)]
    done = pd.DataFrame([dict(adapter=a, r=r, sessions_beating_none=int((piv.loc[r, a] > piv.loc[r, "none"]).sum()))
                         for a in ADAPTERS[1:] for r in calib.TRIALS_PER_DIR])
    done["passes"] = done.sessions_beating_none >= 4
    done.to_csv(out / "done_when.csv", index=False)
    fa_ok = bool(done[done.adapter == "fa"].passes.all())

    fa = fits[fits.adapter == "fa"]
    unstable = pd.Series(" ".join(fa.unstable_channels.fillna("")).split()).value_counts()
    pd.set_option("display.width", 200)
    text = "\n".join([
        "Adapters part 2a: FA stabilisation, full 8-direction calibration, development test halves.",
        f"(rule: research log 2026-12-19; λ0 = {LAMBDA0:g} frozen)", "",
        f"FA factors (source day, 1-SE rule): k = {k}",
        cv.groupby("k").loglik.agg(["mean", "std"]).round(4).to_string(), "",
        f"Reproduction of part 1 (none / offset / mmd): max |ΔR²| = {repro:.2e} over {len(m)} fits", "",
        "Test-half R² (mean over seeds):", piv.round(3).to_string(), "",
        "Test-half nRMSE (mean over seeds):",
        summ.pivot_table(index=["r", "session"], columns="adapter", values="nrmse")[list(ADAPTERS)].round(3).to_string(), "",
        "Mean over sessions (R²):", summ.groupby(["r", "adapter"]).r2.mean().unstack()[list(ADAPTERS)].round(3).to_string(), "",
        "Done when (seed-mean test R² > none in >= 4/5 sessions, at every r):", done.to_string(index=False), "",
        f"FA diagnostics: stable-set iterations median {fa.stable_iterations.median():.0f} (max {fa.stable_iterations.max()}); "
        f"‖O − I‖_F median {fa.rotation_from_identity.median():.2f}; most often unstable: "
        + ", ".join(f"{c} ({v}/{len(fa)})" for c, v in unstable.head(8).items()), "",
        f"VERDICT (fa): {'beats none' if fa_ok else 'does NOT beat none'} -> plan 13 part 2a done-when "
        f"{'MET' if fa_ok else 'NOT met'}"])
    print("\n" + text)
    (out / "verdict.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, decoder=chosen, lambda0=LAMBDA0, fa_k=k, fa_grid=ad.FA_GRID,
        n_stable=int(round(ad.STABLE_FRAC * int(dec.keep_.sum()))), psi_floor=ad.PSI_FLOOR,
        max_stable_iter=ad.MAX_STABLE_ITER, reproduction_max_abs_diff=repro, verdict_fa=fa_ok,
        cells="8-direction only (1x8, 2x8, 4x8, 6x8), seeds 0-2"), indent=2, default=str), encoding="utf-8")
    figure(summ, cv, k, out / "adapters_fa.png")
    (REPO_ROOT / "docs" / "figures" / "adapters_fa.png").write_bytes((out / "adapters_fa.png").read_bytes())


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def figure(summ, cv, k, path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    ax = axes[0]
    g = summ.groupby(["adapter", "r"]).r2.agg(["mean", "min", "max"]).reset_index()
    for a in ADAPTERS:
        h = g[g.adapter == a]
        ax.errorbar(h.r, h["mean"], yerr=[h["mean"] - h["min"], h["max"] - h["mean"]], fmt="o-", ms=6,
                    color=COLORS[a], mec="white", label=a, elinewidth=1)
    ax.set_xticks([1, 2, 4, 6])
    ax.set_xlabel("calibration trials per direction (8 directions)", color=TEXT)
    ax.set_ylabel("test-half R² (mean over sessions; bars = range)", color=TEXT)
    ax.set_title("A  Full-coverage adaptation incl. FA", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1]
    piv = summ[summ.r == 6].pivot(index="date", columns="adapter", values="r2")
    x = np.arange(len(piv))
    for j, a in enumerate(ADAPTERS):
        ax.bar(x + (j - 1.5) * 0.2, piv[a], 0.2, color=COLORS[a], label=a)
    ax.axhline(0, color=TEXT, lw=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels([d[5:] for d in piv.index], fontsize=8)
    ax.set_ylabel("test-half R² (r = 6, mean over seeds)", color=TEXT)
    ax.set_title("B  Per session, 6 trials per direction", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=7)

    ax = axes[2]
    c = cv.groupby("k").loglik.agg(["mean", "std", "count"])
    ax.errorbar(c.index, c["mean"], yerr=c["std"] / np.sqrt(c["count"]), fmt="o-", color=COLORS["fa"], mec="white")
    ax.axvline(k, color=TEXT, ls="--", lw=1)
    ax.set_xlabel("FA factors k", color=TEXT)
    ax.set_ylabel("held-out log-likelihood per bin (mean ± SE)", color=TEXT)
    ax.set_title(f"C  Source-day FA factors; chosen k = {k}", fontsize=9, loc="left", color=TEXT)
    style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
