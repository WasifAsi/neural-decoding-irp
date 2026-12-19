"""Plan 12: choose and freeze the source decoder, then the "no adaptation" baseline.

Rule: research log 2026-12-19, "model.py: how the decoder settings are chosen" (written before fitting).
Sessions: Chewie source + the 5 development sessions; final and Mihili sessions are never read
(irp.model.load refuses final sessions).

    python scripts/run_model.py

(a) 5-fold chronological CV on the source day over the settings grid -> chosen settings -> fitted once
    on the whole source day and frozen.
(b) The frozen decoder on the test half (second chronological half) of each development session:
    R² and RMSE / source velocity SD, overall and per direction, full window and movement period.

Outputs in results/model/: cv_grid.csv, cv_summary.csv, chosen.json, source_cv.csv, baseline.csv,
baseline_per_direction.csv, decoder.npz, model.png (copied to docs/figures/).
"""
import json
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import model, sessions
from irp.data import N_DIRS
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import chronological_halves

MONKEY = "Chewie"
SOURCE = sessions.source(MONKEY)
DEVELOPMENT = sessions.development(MONKEY)
BLUE, ORANGE, GREEN, TEXT, MUTED, GRID = "#257de0", "#f47230", "#2a9d5c", "#1f1f1f", "#6b6b6b", "#e6e6e6"


def scores(V, Vhat, move, vel_sd):
    """R² and nRMSE over the full window and over the movement bins."""
    return dict(r2=model.r2(V, Vhat), nrmse=model.nrmse(V, Vhat, vel_sd),
                r2_move=model.r2(V[:, move], Vhat[:, move]), nrmse_move=model.nrmse(V[:, move], Vhat[:, move], vel_sd))


def main():
    paths = load_paths()
    out = paths["results_root"] / "model"
    out.mkdir(parents=True, exist_ok=True)

    # (a) source-day CV and selection
    s0 = model.load(SOURCE, paths)
    cv = model.cv_grid(s0.X, s0.V, s0.n_hist)
    cv.to_csv(out / "cv_grid.csv", index=False)
    summ = model.summarize_cv(cv)
    summ.to_csv(out / "cv_summary.csv", index=False)
    chosen = model.select(summ)
    print("chosen:", chosen)

    vel_sd = model.velocity_sd(s0.V)
    src_rows = []
    for f, test in enumerate(model.chrono_folds(len(s0.direction))):
        train = np.setdiff1d(np.arange(len(s0.direction)), test)
        d = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit(s0.X[train], s0.V[train],
                                                                                      s0.n_hist)
        src_rows.append(dict(fold=f, n_test=len(test), **scores(s0.V[test], d.predict(s0.X[test]), s0.is_movement,
                                                              vel_sd)))
    src_cv = pd.DataFrame(src_rows)
    src_cv.to_csv(out / "source_cv.csv", index=False)

    dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
    np.savez(out / "decoder.npz", keep=dec.keep_, mean=dec.mean_, scale=dec.scale_, components=dec.components_,
             coef=dec.coef_, intercept=dec.intercept_, channels=np.array(dec.channels_), vel_sd=dec.vel_sd_)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "chosen.json").write_text(json.dumps(dict(
        chosen, code_commit=commit, source=SOURCE, settings=dec.settings(), vel_sd_source=vel_sd,
        dropped_channels=[c for c, k in zip(dec.channels_, dec.keep_) if not k],
        grid=dict(standardise=model.STANDARDISE, pca_dims=[k if k else "all" for k in model.PCA_DIMS],
                  alphas=model.ALPHAS, folds=model.N_FOLDS)), indent=2), encoding="utf-8")

    # (b) no-adaptation baseline on the development test halves
    base_rows, dir_rows = [], []
    for name in DEVELOPMENT:
        s = model.load(name, paths)
        test = chronological_halves(len(s.direction))[1]
        Vhat = dec.predict_session(s, test)
        V = s.V[test]
        days = sessions.days_since_source(name)
        base_rows.append(dict(session=name, date=s.date, days_since_source=days, n_test=len(test),
                              **scores(V, Vhat, s.is_movement, vel_sd)))
        for k in range(N_DIRS):
            m = s.direction[test] == k
            dir_rows.append(dict(session=name, date=s.date, days_since_source=days, direction=k, angle=45 * k,
                                 n_test=int(m.sum()), **scores(V[m], Vhat[m], s.is_movement, vel_sd)))
        print(f"{name}: test half {len(test)} trials")
    base, per_dir = pd.DataFrame(base_rows), pd.DataFrame(dir_rows)
    base.to_csv(out / "baseline.csv", index=False)
    per_dir.to_csv(out / "baseline_per_direction.csv", index=False)

    pd.set_option("display.width", 200)
    print("\nTop settings by mean CV R²:")
    print(summ.sort_values("mean", ascending=False).head(10).round(4).to_string(index=False))
    print(f"\nDecoder: {dec.settings()}, dropped {len(dec.channels_) - int(dec.keep_.sum())} channels")
    print("\nSource within-day CV (chosen settings):")
    print(src_cv.round(3).to_string(index=False))
    print(src_cv[["r2", "nrmse", "r2_move", "nrmse_move"]].agg(["mean", "std"]).round(3).to_string())
    print("\nNo-adaptation baseline (development test halves):")
    print(base.round(3).to_string(index=False))
    print("\nPer direction nRMSE:")
    print(per_dir.pivot(index="angle", columns="date", values="nrmse").round(3).to_string())
    figure(summ, chosen, src_cv, base, per_dir, out / "model.png")
    (REPO_ROOT / "docs" / "figures" / "model_baseline.png").write_bytes((out / "model.png").read_bytes())


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def figure(summ, chosen, src_cv, base, per_dir, path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
    ax = axes[0]
    s = summ[summ.standardise == chosen["standardise"]]
    cmap = plt.get_cmap("viridis")
    for i, a in enumerate(sorted(s.alpha.unique())):
        g = s[s.alpha == a].sort_values("k_used")
        ax.errorbar(g.k_used, g["mean"], yerr=g.se, fmt="o-", ms=4, lw=1.2, capsize=0,
                    color=cmap(i / (s.alpha.nunique() - 1)), label=f"α={a:g}")
    k_chosen = s[(s.alpha == chosen["alpha"]) & (s.n_pca == (chosen["n_pca"] or -1))].k_used.iloc[0]
    ax.axvline(k_chosen, color=TEXT, ls="--", lw=1)
    ax.set_xlabel("PCA dimension k", color=TEXT)
    ax.set_ylabel("source CV R² (mean ± SE, 5 chronological folds)", color=TEXT)
    ax.set_title(f"A  Settings ({chosen['standardise']}); chosen k={k_chosen}, α={chosen['alpha']:g}",
                 fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=7, ncol=2)

    ax = axes[1]
    ax.axhline(src_cv.r2.mean(), color=ORANGE, ls="--", lw=1.5, label=f"source within-day CV ({src_cv.r2.mean():.2f})")
    ax.plot(base.days_since_source, base.r2, "o-", color=BLUE, ms=7, mec="white", label="R², full window")
    ax.plot(base.days_since_source, base.r2_move, "s--", color=GREEN, ms=6, mec="white", label="R², movement period")
    for _, r in base.iterrows():
        ax.annotate(r.date[5:], (r.days_since_source, r.r2), xytext=(0, 6), textcoords="offset points",
                    ha="center", fontsize=7, color=MUTED)
    ax.set_xlabel("days since source", color=TEXT)
    ax.set_ylabel("R² on the development test half", color=TEXT)
    ax.set_title("B  No adaptation: frozen source decoder", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[2]
    for (date, g), col in zip(per_dir.groupby("date"), plt.get_cmap("plasma")(np.linspace(0, 0.85, 5))):
        ax.plot(g.angle, g.nrmse, "o-", color=col, ms=5, label=f"{date[5:]} (+{g.days_since_source.iloc[0]} d)")
    ax.set_xticks(range(0, 360, 45))
    ax.set_xlabel("reach direction (°)", color=TEXT)
    ax.set_ylabel("RMSE / source velocity SD", color=TEXT)
    ax.set_title("C  No adaptation, per direction", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax.legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
