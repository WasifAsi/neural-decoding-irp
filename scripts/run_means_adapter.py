"""score.py part 1, item a: the `means` adapter (closed-form trajectory-means fit) on real data, descriptive.
Rule: research log 2026-12-19, "score.py part 1: rule" (no done-when).

Sessions: Chewie source + the 5 development sessions (irp.model.load refuses final sessions); only the
8-direction cells of the frozen calibration subsets. none / offset / mmd / fa are read from
results/adapters_fa/fits.csv (not refitted); `none` is refitted once per subset as a check.

    python scripts/run_means_adapter.py

Outputs in results/means_adapter/: fits.csv, test_summary.csv, summary.txt, config.json, means_adapter.png
(copied to docs/figures/).
"""
import json
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_adapters_fa as fa_run  # noqa: E402  (same decoder load, metrics and fit_and_score)

from irp import calib, model, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

ORDER = ("none", "offset", "mmd", "fa", "means")
COLORS = dict(fa_run.COLORS, means="#2a9d6f")


def main():
    paths = load_paths()
    out = paths["results_root"] / "means_adapter"
    out.mkdir(parents=True, exist_ok=True)
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    s0 = model.load(fa_run.SOURCE, paths)
    dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)
    subsets = calib.load_subsets(paths["results_root"] / "calib_subsets")
    rows = []
    for name in fa_run.DEVELOPMENT:
        s = model.load(name, paths)
        X, n = dec.session_X(s), len(s.direction)
        test = chronological_halves(n)[1]
        for row in subsets[(subsets.session == name) & (subsets.n_dirs == 8)].itertuples():
            meta = dict(session=name, date=s.date, days_since_source=sessions.days_since_source(name),
                        r=row.r, seed=row.seed, n_cal=len(row.trial_pos), n_test=len(test))
            base = dict(dec=dec, src=src, X=X, V=s.V, direction=s.direction, n_hist=s.n_hist, pos=row.trial_pos,
                        test=test, move=s.is_movement, vel_sd=dec.vel_sd_, meta=meta, options={})
            rows += [fa_run.fit_and_score(dict(base, kind=k)) for k in ("means", "none")]
        del s, X
    new = pd.DataFrame(rows)
    old = pd.read_csv(paths["results_root"] / "adapters_fa" / "fits.csv")
    key = ["session", "r", "seed", "adapter"]
    chk = new[new.adapter == "none"].merge(old[old.adapter == "none"][key + ["r2"]], on=key, suffixes=("", "_old"))
    repro = float((chk.r2 - chk.r2_old).abs().max())
    fits = pd.concat([old, new[new.adapter == "means"]], ignore_index=True)
    fits = fits.sort_values(key).reset_index(drop=True)
    fits.to_csv(out / "fits.csv", index=False)
    summ = fits.groupby(["adapter", "r", "session", "date"])[["r2", "nrmse", "r2_move", "nrmse_move"]].mean().reset_index()
    summ.to_csv(out / "test_summary.csv", index=False)
    piv = summ.pivot_table(index=["r", "session"], columns="adapter", values="r2")[list(ORDER)]
    beats = pd.DataFrame({a: [(piv.loc[r, a] > piv.loc[r, "none"]).sum() for r in calib.TRIALS_PER_DIR]
                          for a in ORDER[1:]}, index=pd.Index(calib.TRIALS_PER_DIR, name="r"))
    pd.set_option("display.width", 200)
    text = "\n".join([
        "score.py part 1 (a): means adapter, full 8-direction calibration, development test halves (descriptive).",
        f"none refitted as a check: max |ΔR²| vs results/adapters_fa = {repro:.2e} over {len(chk)} fits", "",
        "Test-half R² (mean over seeds):", piv.round(3).to_string(), "",
        "Mean over sessions (R²):", summ.groupby(["r", "adapter"]).r2.mean().unstack()[list(ORDER)].round(3).to_string(), "",
        "Mean over sessions without 09-30 (R², sensitivity):",
        summ[summ.session != "Chewie_20160930_001"].groupby(["r", "adapter"]).r2.mean().unstack()[list(ORDER)]
        .round(3).to_string(), "",
        "Sessions (of 5) where the adapter's seed-mean R² > none:", beats.to_string(), "",
        "Test-half nRMSE (mean over seeds):",
        summ.pivot_table(index=["r", "session"], columns="adapter", values="nrmse")[list(ORDER)].round(3).to_string()])
    print("\n" + text)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, decoder=chosen, none_check=repro,
                                                     cells="8-direction only, seeds 0-2"), indent=2), encoding="utf-8")
    figure(summ, out / "means_adapter.png")
    (REPO_ROOT / "docs" / "figures" / "means_adapter.png").write_bytes((out / "means_adapter.png").read_bytes())


def figure(summ, path):
    sess = sorted(summ.session.unique())
    fig, axes = plt.subplots(1, len(sess), figsize=(3.2 * len(sess), 3.4), sharey=True)
    for ax, s in zip(axes, sess):
        for a in ORDER:
            d = summ[(summ.session == s) & (summ.adapter == a)].sort_values("r")
            ax.plot(d.r, d.r2, marker="o", ms=4, lw=2 if a == "means" else 1.2, color=COLORS[a], label=a)
        ax.set_title(s.split("_")[1], fontsize=9, color=fa_run.TEXT)
        ax.set_xlabel("trials per direction (8 directions)", fontsize=8, color=fa_run.TEXT)
        fa_run.style(ax)
    axes[0].set_ylabel("test-half R²", color=fa_run.TEXT)
    axes[-1].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
