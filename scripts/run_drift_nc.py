"""Noise-corrected potent share of drift (follow-up to drift.py).
Rule: research log 2026-12-20, "Noise-corrected potent share: rule" (written before computing).
Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §10).

    python scripts/run_drift_nc.py --workers N [--monkey Chewie|Mihili --role development|final]

One worker per session (1 BLAS thread each); each session's result saved to batches/<session>.npz as soon as it
finishes and skipped on a re-run. Outputs in results/drift_nc/ (development) or results/final/<monkey>/drift_nc/: batches/, shares.csv, boot.csv, chance.csv,
summary.txt, config.json, memory.json, drift_nc.png (copied to docs/figures/).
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

from irp import adapters as ad, drift, model, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402

MONKEY = "Chewie"
SOURCE, TARGETS = sessions.source(MONKEY), sessions.development(MONKEY)
PLAN = sessions.run_plan([])                       # replaced in main() by the command line
N_SPLITS, N_BOOT, SEED, N_DRAWS = 100, 1000, 2026, 1000
PARTS = ("total", "shared", "direction")
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COL = dict(total="#1f1f1f", shared="#257de0", direction="#f47230")


def source_setup(paths, source):
    """The monkey's source decoder (frozen hyperparameters), source session and its movement-bin sqrt counts."""
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    s0 = model.load(source, paths)
    dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
    T0 = ad._sqrt_kept(dec, dec.session_X(s0))[:, s0.n_hist:][:, s0.is_movement]
    return dec, s0, T0


def ks(DA, DB):
    """Cross-moments per part, and the uncorrected energy ‖D_A‖² per part."""
    pa, pb = drift.split_parts(DA), drift.split_parts(DB)
    return {p: drift.cross_moment(pa[p], pb[p]) for p in PARTS}, {p: float((pa[p] ** 2).sum()) for p in PARTS}


def session_job(job):
    """job = (target session, source session, seed index = position in the target list)."""
    name, source, index = job
    paths = load_paths()
    dec, s0, T0 = source_setup(paths, source)
    B = drift.potent_basis(dec)
    s = model.load(name, paths)
    T = ad._sqrt_kept(dec, dec.session_X(s))[:, s.n_hist:][:, s.is_movement]
    K = {p: np.zeros((B.shape[0],) * 2) for p in PARTS}
    unc = {p: 0.0 for p in PARTS}
    ratios = {p: [] for p in PARTS}
    for i in range(N_SPLITS):
        k, u = ks(*drift.half_drifts(T0, s0.direction, T, s.direction, SEED + i))
        for p in PARTS:
            K[p] += k[p] / N_SPLITS
            unc[p] += u[p] / N_SPLITS
            ratios[p].append(drift.corrected_share(k[p], B))
    rng = np.random.default_rng([SEED, index])
    boot = {f"{q}_{p}": np.zeros(N_BOOT) for p in PARTS for q in ("E", "Epot")}
    for b in range(N_BOOT):
        Kb = {p: np.zeros_like(K[p]) for p in PARTS}
        w = (drift.bootstrap_weights(s0.direction, rng), drift.bootstrap_weights(s.direction, rng))   # one resample
        for i in range(N_SPLITS):
            k, _ = ks(*drift.half_drifts(T0, s0.direction, T, s.direction, SEED + i, weights=w))
            for p in PARTS:
                Kb[p] += k[p] / N_SPLITS
        for p in PARTS:
            boot[f"E_{p}"][b], boot[f"Epot_{p}"][b] = drift.corrected_energy(Kb[p]), drift.corrected_energy(Kb[p], B)
    res = dict(**{f"K_{p}": K[p] for p in PARTS}, **{f"unc_{p}": unc[p] for p in PARTS},
               **{f"ratiomean_{p}": float(np.mean(ratios[p])) for p in PARTS}, **boot)
    return name, res, os.getpid(), rc.peak_mb(), rc.blas_threads()


def main(argv=None):
    global MONKEY, SOURCE, TARGETS, PLAN
    PLAN = sessions.run_plan(argv, __doc__)
    MONKEY, SOURCE, TARGETS = PLAN["monkey"], PLAN["source"], PLAN["targets"]
    n, n_min = len(TARGETS), PLAN["n_min"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args(PLAN["rest"])
    paths = load_paths()
    out = sessions.out_dir(paths["results_root"], "drift_nc", PLAN)
    (out / "batches").mkdir(parents=True, exist_ok=True)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    todo = [n for n in TARGETS if not (out / "batches" / f"{n}.npz").exists()]
    for n in set(TARGETS) - set(todo):
        print(f"{n}: already saved, skipped", flush=True)
    memory, t0 = {}, time.time()
    if todo:
        with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
            jobs = [(name, SOURCE, TARGETS.index(name)) for name in todo]
            for name, res, pid, mem, thr in pool.imap_unordered(session_job, jobs):
                tmp = out / "batches" / f"{name}.tmp.npz"
                np.savez(tmp, **res)
                tmp.replace(out / "batches" / f"{name}.npz")
                memory[pid] = dict(mem, blas_threads=thr)
                print(f"{name}: saved, {time.time() - t0:.0f} s", flush=True)
        (out / "memory.json").write_text(json.dumps(dict(workers=min(opt.workers, len(todo)), seconds=round(time.time() - t0, 1),
                                                         main_peak=rc.peak_mb(), per_worker={str(k): v for k, v in memory.items()}),
                                                    indent=2), encoding="utf-8")

    dec, s0, T0 = source_setup(paths, SOURCE)
    if MONKEY == "Chewie":
        assert np.allclose(np.load(paths["results_root"] / "model" / "decoder.npz")["coef"], dec.coef_)
    B = drift.potent_basis(dec)
    cov = np.cov(T0.reshape(-1, B.shape[0]), rowvar=False)
    bases = drift.random_bases(B.shape[0], B.shape[1], N_DRAWS, SEED, cov=cov)
    rows, boots, chances = [], [], []
    for name in TARGETS:
        r = np.load(out / "batches" / f"{name}.npz")
        for p in PARTS:
            K = r[f"K_{p}"]
            E, Epot = drift.corrected_energy(K), drift.corrected_energy(K, B)
            sh_b = r[f"Epot_{p}"] / r[f"E_{p}"]
            ch = np.array([drift.corrected_share(K, b) for b in bases])
            lo, med, hi = np.percentile(ch, [2.5, 50, 97.5])
            E_lo, E_hi = np.percentile(r[f"E_{p}"], [2.5, 97.5])
            share = Epot / E
            rows.append(dict(session=name, part=p, share=share, share_ci_lo=np.percentile(sh_b, 2.5),
                             share_ci_hi=np.percentile(sh_b, 97.5), share_ratio_mean=float(r[f"ratiomean_{p}"]),
                             E=E, E_ci_lo=E_lo, E_ci_hi=E_hi, uncorrected=float(r[f"unc_{p}"]),
                             signal_fraction=E / float(r[f"unc_{p}"]), signal_present=bool(E_lo > 0),
                             chance_lo=lo, chance_med=med, chance_hi=hi, chance_pct=float((ch < share).mean() * 100),
                             below=bool(share < lo), above=bool(share > hi)))
            boots.append(pd.DataFrame(dict(session=name, part=p, boot=np.arange(N_BOOT), E=r[f"E_{p}"], Epot=r[f"Epot_{p}"])))
            chances.append(pd.DataFrame(dict(session=name, part=p, draw=np.arange(N_DRAWS), share=ch)))
    sh = pd.DataFrame(rows)
    sh.to_csv(out / "shares.csv", index=False)
    pd.concat(boots).to_csv(out / "boot.csv", index=False)
    pd.concat(chances).to_csv(out / "chance.csv", index=False)

    verdicts = {}
    for p in PARTS:
        d = sh[sh.part == p]
        v = drift.verdict(list(d.below), list(d.above), n_min)
        verdicts[p] = v.replace("drift is concentrated in the read-out", "concentrated in the read-out") \
                       .replace("drift avoids the read-out", "avoids the read-out")
    pd.set_option("display.width", 220)
    cols = ["session", "part", "share", "share_ci_lo", "share_ci_hi", "share_ratio_mean", "chance_lo", "chance_med",
            "chance_hi", "chance_pct", "E", "E_ci_lo", "E_ci_hi", "signal_fraction", "signal_present", "below", "above"]
    d = sh[sh.part == "direction"].set_index("session")
    text = "\n".join([
        f"Noise-corrected potent share (rule: research log 2026-12-20). {PLAN['label']}. Independent halves, "
        f"{N_SPLITS} splits, {N_BOOT} trial bootstraps; chance = {N_DRAWS} covariance-matched 8-dim subspaces (drift.py).",
        "", sh[cols].round(3).to_string(index=False), "",
        *(["10-06 and 10-07 individually (direction-dependent part): " + "; ".join(
            f"{s.split('_')[1]}: share {d.share[s]:.3f} [{d.share_ci_lo[s]:.3f}, {d.share_ci_hi[s]:.3f}], chance pct "
            f"{d.chance_pct[s]:.1f}, signal {'present' if d.signal_present[s] else 'NOT present'}"
            for s in TARGETS[3:]), ""] if PLAN["role"] == "development" else []),
        "Direction-dependent signal present (E CI lower end > 0): "
        f"{int(d.signal_present.sum())}/{n}; signal fraction of the uncorrected energy "
        + ", ".join(f"{x:.2f}" for x in d.signal_fraction), "",
        f"Per session (direction-dependent part): below chance {int(d.below.sum())}/{n}, above chance "
        f"{int(d.above.sum())}/{n} (verdict needs >= {n_min}/{n})",
        f"VERDICT (primary, direction-dependent part): {verdicts['direction']}",
        f"Descriptive: total drift: {verdicts['total']}; shared offset: {verdicts['shared']}"])
    print(text)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, monkey=MONKEY, role=PLAN["role"], source=SOURCE,
                                                     targets=TARGETS, n_min=n_min, n_splits=N_SPLITS, n_boot=N_BOOT, seed=SEED,
                                                     n_draws=N_DRAWS, potent_dim=int(B.shape[1]), verdicts=verdicts), indent=2),
                                     encoding="utf-8")
    figure(sh, out / "drift_nc.png")
    (REPO_ROOT / "docs" / "figures" / sessions.figure_name("drift_nc.png", PLAN)).write_bytes((out / "drift_nc.png").read_bytes())


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def figure(sh, path):
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.6), gridspec_kw=dict(width_ratios=[2, 1]))
    labels = [f"{s.split('_')[1][4:6]}-{s.split('_')[1][6:]}" for s in TARGETS]
    n = len(TARGETS)
    ax = axes[0]
    for j, p in enumerate(PARTS):
        d = sh[sh.part == p].set_index("session").loc[TARGETS]
        x = np.arange(n) + (j - 1) * 0.25
        ax.vlines(x, d.chance_lo, d.chance_hi, color=COL[p], alpha=0.3, lw=7)
        ax.errorbar(x, d.share, yerr=[d.share - d.share_ci_lo, d.share_ci_hi - d.share], fmt="o", ms=5, color=COL[p],
                    capsize=3, label=f"{p}: corrected share [trial-bootstrap CI] (bar = chance 95%)")
    ax.set_xticks(range(n), labels)
    ax.set_ylabel("noise-corrected potent share", color=TEXT)
    ax.set_title("A  noise-corrected potent share vs covariance-matched chance", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7.5)
    style(ax)
    ax = axes[1]
    d = sh[sh.part == "direction"].set_index("session").loc[TARGETS]
    ax.errorbar(range(n), d.E, yerr=[d.E - d.E_ci_lo, d.E_ci_hi - d.E], fmt="o", color=COL["direction"], capsize=3,
                label="corrected energy [CI]")
    ax.scatter(range(n), d.uncorrected, marker="x", color=MUTED, label="uncorrected ‖D_A‖²")
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_xticks(range(n), labels)
    ax.set_ylabel("energy (direction-dependent part)", color=TEXT)
    ax.set_title("B  is there direction-dependent signal?", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7.5)
    style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
