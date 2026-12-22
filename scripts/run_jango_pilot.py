"""Study 2, phase 2: Jango development pilot (source 08-01 + 4 development sessions; final sessions stay locked).

Decisions of 2026-12-21 (research log, commit 051b655): force target relative to the centre-hold baseline, cursor-speed
onset, Study 1's frozen decoder and adapter settings (FROZEN.md §4–6, no re-tuning), rule-based constants recomputed on
Jango's source day, frozen Jango subsets (results/jango_calib_subsets, SHA-256 dfaa6dd0…).

1. Trial selection of all 17 Jango sessions (behaviour only; spike_counts never read): drops per stage.
2. Source decoder: kept channels, k, constants (V_S, σ̂², τ, λ0′); source CV R² of the frozen setting (a check, not
   for tuning; 5 chronological folds, model.cv_grid with the single frozen setting).
3. Every frozen subset of the 4 development sessions: none, offset, means, mmd, fa (run_score_real.session_job,
   unchanged); harm = (omitted test MSE − none's) / V_S.
4. Descriptive: no-adaptation test-half R²; harm per adapter; spread4 vs adjacent4; by days since source.
5. "Harm measurable" check = FROZEN.md §1 Gate B criteria copied unchanged (means, 2- and 4-direction fits):
   (1) share harmful > 50% pooled; (2) mean harm > 0 in ⌈0.8 n⌉ = 4 of 4 sessions; (3) session-bootstrap 95% CI of
   the session-level mean harm above 0 (2,000 resamples, seed 2026). Fixed in this script before it was run.

Memory-safe: spawn pool, one BLAS thread per worker, one session per job, batches saved and skipped on a re-run.
Outputs: results/jango_pilot/ (selection.csv, source.json, batches/, fits.csv, per_session.csv, layout.csv,
summary.txt, memory.json) and docs/figures/jango_pilot_harm.png.

    python scripts/run_jango_pilot.py --workers 4
"""
import argparse
import json
import multiprocessing as mp
import os
import shutil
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
import run_score_real as sr  # noqa: E402  (session_job, setup, boot_auroc: the Study 1 code, unchanged)

from irp import adapters as ad, calib, model, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402

STUDY = dict(monkey="Jango", subsets="jango_calib_subsets", out="jango_pilot", figure="jango_pilot_harm.png",
             head="Study 2, phase 2: Jango", title="Study 2 (Jango ISO, force target)", unit="force units", digits=1)
ADAPTERS = ("offset", "means", "mmd", "fa")
N_BOOT, BOOT_SEED = 2000, 2026


def selection_table(monkey):
    """Drop counts per stage for all sessions of the monkey with a role (behaviour only)."""
    rows = []
    for name in [sessions.source(monkey)] + sessions.development(monkey) + sessions.final(monkey):
        sel = model.select_trials(name)
        rows.append(dict(session=name, role=sessions.role(name), days=sessions.days_since_source(name),
                         n_kept=len(sel["direction"]),
                         min_per_dir=int(np.bincount(sel["direction"], minlength=8).min()), **sel["info"]))
    return pd.DataFrame(rows)


def source_check(paths, monkey):
    """Frozen decoder on the source day: settings, constants, CV R² of the single frozen setting."""
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    dec, src, _sfa, _Zs, V_S, s2, tau, fa_k = sr.setup(paths, monkey)
    s0 = model.load(sessions.source(monkey), paths)
    cv = model.cv_grid(s0.X, s0.V, s0.n_hist, standardise=(chosen["standardise"],), pca_dims=(chosen["n_pca"],),
                       alphas=(chosen["alpha"],))
    return dict(source=sessions.source(monkey), n_trials=len(s0.direction), n_channels=len(s0.channels),
                **dec.settings(), V_S=V_S, sigma2=s2, tau=tau, fa_k=fa_k,
                lambda0_means=float(ad.means_ridge(dec, src)), target_sd=float(dec.vel_sd_),
                cv_r2=float(cv.r2.mean()), cv_se=float(cv.r2.std(ddof=1) / np.sqrt(len(cv))),
                cv_k_used=int(cv.k_used.iloc[0]), chewie_cv_r2=chosen["cv_r2"])


def boot_mean_ci(per_session, seed=BOOT_SEED, n_boot=N_BOOT):
    """95% percentile CI of the mean of session-level values over session resamples."""
    v = np.asarray(per_session, float)
    rng = np.random.default_rng(seed)
    m = [rng.choice(v, len(v), replace=True).mean() for _ in range(n_boot)]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def analyse(fits, src, out, study=STUDY):
    dp = study["digits"]
    days = {n: sessions.days_since_source(n) for n in fits.session.unique()}
    om = fits[fits.n_dirs < 8]
    per = []
    for name, g in fits.groupby("session"):
        o = g[g.n_dirs < 8]
        row = dict(session=name, days=days[name], fits_2_4=len(o), r2_none=g.r2_none.iloc[0])
        for k in ADAPTERS:
            row[f"r2_{k}_median"] = g[f"r2_{k}"].median()
            row[f"harm_{k}_mean"] = o[f"harm_{k}"].mean()
            row[f"harm_{k}_median"] = o[f"harm_{k}"].median()
            row[f"harm_{k}_share"] = (o[f"harm_{k}"] > 0).mean()
            row[f"rep_{k}_mean"] = o[f"rep_{k}"].mean()
        per.append(row)
    per = pd.DataFrame(per)
    per.to_csv(out / "per_session.csv", index=False)

    lay = (om.groupby(["session", "arrangement"])[[f"harm_{k}" for k in ADAPTERS]].mean().reset_index())
    lay.to_csv(out / "layout.csv", index=False)
    piv = {k: lay.pivot(index="session", columns="arrangement", values=f"harm_{k}") for k in ADAPTERS}

    # Gate-B criteria (copied), means
    share = (om.harm_means > 0).mean()
    sess_mean = per.harm_means_mean.to_numpy()
    n_pos, n_min = int((sess_mean > 0).sum()), sessions.min_sessions(len(sess_mean))
    lo, hi = boot_mean_ci(sess_mean)
    c1, c2, c3 = share > 0.5, n_pos >= n_min, lo > 0
    auc = {c: sr.boot_auroc(om, c, "harm_means") for c in ("R_means", "Rma_means")} \
        if om.harm_means.gt(0).nunique() == 2 else {}

    L = [f"{study['head']} development pilot (4 sessions; descriptive except the Gate-B-style check)",
         f"source {src['source']}: {src['n_trials']} trials, {src['n_channels']} channels -> {src['n_channels_kept']} "
         f"kept (1 Hz), k = {src['k']}; source CV R² {src['cv_r2']:.3f} ± {src['cv_se']:.3f} (Chewie "
         f"{src['chewie_cv_r2']:.3f}); V_S {src['V_S']:.{dp}f}; σ̂² {src['sigma2']:.4f}, τ {src['tau']:.5f}; "
         f"λ0′ {src['lambda0_means']:.5f}; FA k {src['fa_k']}; target SD {src['target_sd']:.{dp}f} ({study['unit']})",
         "", "per session (2- and 4-direction fits; harm in V_S):"]
    for r in per.itertuples():
        L.append(f"  {r.session} (+{r.days} d): no-adapt test R² {r.r2_none:.3f} | " + " | ".join(
            f"{k} mean {getattr(r, f'harm_{k}_mean'):+.3f} med {getattr(r, f'harm_{k}_median'):+.3f} "
            f"harmful {getattr(r, f'harm_{k}_share'):.0%}" for k in ADAPTERS))
    L += ["", "pooled (2- and 4-direction fits): " + "; ".join(
        f"{k} mean {om[f'harm_{k}'].mean():+.3f}, harmful {(om[f'harm_{k}'] > 0).mean():.1%}" for k in ADAPTERS)]
    L += ["", "spread4 vs adjacent4 (mean harm per session; descriptive):"]
    for k in ADAPTERS:
        p = piv[k]
        lower = int((p["spread4"] < p["adjacent4"]).sum())
        L.append(f"  {k}: spread4 lower in {lower}/{len(p)} sessions; spread4 {p['spread4'].mean():+.3f} vs "
                 f"adjacent4 {p['adjacent4'].mean():+.3f} (session means)")
    L += ["", "HARM MEASURABLE? (FROZEN.md §1 Gate B criteria, means, 2- and 4-direction fits):",
          f"  (1) share harmful {share:.1%} > 50%: {'YES' if c1 else 'NO'}",
          f"  (2) mean harm > 0 in {n_pos}/{len(sess_mean)} sessions (need {n_min}): {'YES' if c2 else 'NO'}",
          f"  (3) session-level mean {sess_mean.mean():+.3f}, bootstrap 95% CI [{lo:+.3f}, {hi:+.3f}] above 0: "
          f"{'YES' if c3 else 'NO'}",
          f"  => harm measurable: {'YES' if (c1 and c2 and c3) else 'NO'}"]
    if auc:
        L += ["", "scores (means; descriptive, 4 sessions only): " + "; ".join(
            f"{c} AUROC {v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]" for c, v in auc.items())]
    text = "\n".join(L)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    figure(per, piv, out, study)


def figure(per, piv, out, study):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    x = np.arange(len(per))
    w = 0.2
    for i, k in enumerate(ADAPTERS):
        axes[0].bar(x + (i - 1.5) * w, per[f"harm_{k}_mean"], w, label=k)
    axes[0].axhline(0, color="k", lw=0.8)
    axes[0].set_xticks(x, [f"{s[6:14]}\n+{d} d" for s, d in zip(per.session, per.days)])
    axes[0].set_ylabel("mean omitted-direction harm (× V_S)")
    axes[0].set_title("Harm per adapter (2- and 4-direction fits)")
    axes[0].legend(frameon=False, fontsize=8)
    for i, k in enumerate(ADAPTERS):
        p = piv[k]
        axes[1].scatter(p["adjacent4"], p["spread4"], label=k, s=30)
    lim = [min(axes[1].get_xlim()[0], axes[1].get_ylim()[0]), max(axes[1].get_xlim()[1], axes[1].get_ylim()[1])]
    axes[1].plot(lim, lim, color="grey", lw=0.8)
    axes[1].set_xlabel("adjacent4 mean harm (× V_S)")
    axes[1].set_ylabel("spread4 mean harm (× V_S)")
    axes[1].set_title("spread4 vs adjacent4 (one point per session; below line = spread4 safer)")
    axes[1].legend(frameon=False, fontsize=8)
    fig.suptitle(f"{study['title']}: development pilot, descriptive")
    fig.tight_layout()
    fig.savefig(out / study["figure"], dpi=130)
    plt.close(fig)
    shutil.copy(out / study["figure"], REPO_ROOT / "docs" / "figures" / study["figure"])


def main(study=STUDY):
    monkey, subsets = study["monkey"], study["subsets"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args()
    paths = load_paths()
    out = paths["results_root"] / study["out"]
    (out / "batches").mkdir(parents=True, exist_ok=True)
    calib.load_subsets(paths["results_root"] / subsets)                   # SHA-256 check before anything

    t0 = time.time()
    sel = selection_table(monkey)
    sel.to_csv(out / "selection.csv", index=False)
    print(sel[["session", "role", "n_kept", "min_per_dir", "dropped_no_go", "dropped_off_grid",
               "dropped_label_mismatch", "dropped_no_onset", "dropped_window_outside_trial"]].to_string(index=False))
    src = source_check(paths, monkey)
    (out / "source.json").write_text(json.dumps(src, indent=2), encoding="utf-8")
    print(f"selection + source check {time.time() - t0:.0f} s", flush=True)

    dev = sessions.development(monkey)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    todo = [n for n in dev if not (out / "batches" / f"{n}.csv").exists()]
    memory = {}
    if todo:
        with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
            for df, pid, mem, thr in pool.imap_unordered(sr.session_job, [(n, monkey, False, subsets) for n in todo]):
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
    analyse(fits, src, out, study)


if __name__ == "__main__":
    main()
