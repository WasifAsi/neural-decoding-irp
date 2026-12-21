"""EXPLORATORY (after final results): the only new numbers the exploratory analyses need. No tuning, no new settings.

1. Source CV R² of the FROZEN decoder setting (center, k = 40, α = 100; 5 chronological folds, model.cv_grid with that
   single setting) on each monkey's source day. Chewie must reproduce results/model/chosen.json (0.7154).
2. E_O / E_C (omitted / calibrated per-direction RMSE / source velocity SD, test half) for none, offset, means and fa
   on every 2- and 4-direction frozen subset of Chewie's and Mihili's final sessions, fitted exactly as
   scripts/run_score_real.py does (fit_trials, frozen FA k). means must reproduce A0's E_O in results/final/<m>/restrict.

    python scripts/run_exploratory_compute.py --workers N

Memory-safe: one BLAS thread per worker, one job per session, batches saved and skipped on a re-run.
Outputs in results/exploratory/: exploratory_source_cv.csv, eo_batches/<session>.csv, exploratory_eo.csv, memory.json.
Nothing in results/final is written.
"""
import argparse
import json
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_mmd_recheck as rc  # noqa: E402  (memory helpers)
import run_score_real as sr  # noqa: E402  (frozen setup: decoder, source, source FA)

from irp import adapters as ad, calib, model, restrict as rs, sessions  # noqa: E402
from irp.paths import load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEYS = ("Chewie", "Mihili")
ADAPTERS = ("offset", "means", "fa")


def source_cv(monkey, paths, chosen):
    """Held-out R² (mean, SE over 5 chronological folds) of the frozen setting on the monkey's source day."""
    s0 = model.load(sessions.source(monkey), paths)
    cv = model.cv_grid(s0.X, s0.V, s0.n_hist, standardise=(chosen["standardise"],), pca_dims=(chosen["n_pca"],),
                       alphas=(chosen["alpha"],))
    return dict(monkey=monkey, cv_r2=float(cv.r2.mean()), cv_se=float(cv.r2.std(ddof=1) / np.sqrt(len(cv))),
                k_used=int(cv.k_used.iloc[0]), n_folds=len(cv))


def eo_job(job):
    """E_O / E_C per 2- and 4-direction subset of one final session. job = (session, monkey)."""
    name, monkey = job
    paths = load_paths()
    dec, src, sfa, _, _, _, _, _ = sr.setup(paths, monkey)
    s = model.load(name, paths)
    X, V, n_hist = dec.session_X(s), s.V, s.n_hist
    test = chronological_halves(len(s.direction))[1]
    Vt, dt = V[test], s.direction[test]
    none = dec.predict(X, n_hist)[test]
    subsets = calib.load_subsets(paths["results_root"] / "calib_subsets")
    subsets = subsets[(subsets.session == name) & (subsets.n_dirs < 8)]
    opts = dict(offset={}, means={}, fa=sr.fa_options(sfa, monkey))
    rows = []
    for row in subsets.itertuples():
        om, cal = list(row.omitted), list(row.calibrated)
        out = dict(monkey=monkey, session=name, cell=row.cell, n_dirs=row.n_dirs, arrangement=row.arrangement,
                   rotation=row.rotation, r=row.r, seed=row.seed,
                   E_O_none=rs.direction_rmse(Vt, none, dt, om, dec.vel_sd_),
                   E_C_none=rs.direction_rmse(Vt, none, dt, cal, dec.vel_sd_))
        for k in ADAPTERS:
            p = ad.make(k, dec, **opts[k]).fit_trials(X, s.direction, n_hist, src, row.trial_pos).predict(X, n_hist)[test]
            out[f"E_O_{k}"] = rs.direction_rmse(Vt, p, dt, om, dec.vel_sd_)
            out[f"E_C_{k}"] = rs.direction_rmse(Vt, p, dt, cal, dec.vel_sd_)
        rows.append(out)
    return name, pd.DataFrame(rows), os.getpid(), rc.peak_mb(), rc.blas_threads()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args()
    paths = load_paths()
    out = paths["results_root"] / "exploratory"
    (out / "eo_batches").mkdir(parents=True, exist_ok=True)
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))

    cv = pd.DataFrame([source_cv(m, paths, chosen) for m in MONKEYS])
    assert abs(cv.set_index("monkey").cv_r2["Chewie"] - chosen["cv_r2"]) < 1e-9, "Chewie CV R² differs from chosen.json"
    cv.to_csv(out / "exploratory_source_cv.csv", index=False)
    print(cv.round(4).to_string(index=False), flush=True)

    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    jobs = [(n, m) for m in MONKEYS for n in sessions.final(m)]
    todo = [j for j in jobs if not (out / "eo_batches" / f"{j[0]}.csv").exists()]
    memory, t0 = {}, time.time()
    if todo:
        with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
            for name, df, pid, mem, thr in pool.imap_unordered(eo_job, todo):
                tmp = out / "eo_batches" / f"{name}.csv.tmp"
                df.to_csv(tmp, index=False)
                tmp.replace(out / "eo_batches" / f"{name}.csv")
                memory[pid] = dict(mem, blas_threads=thr)
                print(f"{name}: {len(df)} subsets saved, {time.time() - t0:.0f} s", flush=True)
        (out / "memory.json").write_text(json.dumps(dict(workers=min(opt.workers, len(todo)), seconds=round(time.time() - t0, 1),
                                                         main_peak=rc.peak_mb(), per_worker={str(k): v for k, v in memory.items()}),
                                                    indent=2), encoding="utf-8")
    eo = pd.concat([pd.read_csv(out / "eo_batches" / f"{n}.csv") for n, _ in jobs], ignore_index=True)

    # check: means E_O / E_C = A0's in the final restrict run, none = none
    key = ["session", "cell", "arrangement", "rotation", "seed"]
    for m in MONKEYS:
        f = pd.read_csv(paths["results_root"] / "final" / m / "restrict" / "fits.csv")
        a0 = f[f.method == "A0"].set_index(key)[["E_O", "E_C"]]
        nn = f[f.method == "none"].set_index(key)[["E_O", "E_C"]]
        e = eo[eo.monkey == m].set_index(key)
        d = max(np.abs(e.loc[a0.index, "E_O_means"] - a0.E_O).max(), np.abs(e.loc[a0.index, "E_C_means"] - a0.E_C).max(),
                np.abs(e.loc[nn.index, "E_O_none"] - nn.E_O).max())
        print(f"{m}: largest |E(this) − E(restrict A0 / none)| = {d:.2e}", flush=True)
        assert d < 1e-8
    eo.to_csv(out / "exploratory_eo.csv", index=False)


if __name__ == "__main__":
    main()
