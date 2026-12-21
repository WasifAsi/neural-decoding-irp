"""EXPLORATORY (after final results), batch 2: the numbers E4 and E5 need that are not saved anywhere.

Frozen pipeline only (scripts/run_score_real.py setup and adapters, frozen subsets); no tuning, no new settings.
Per session (Chewie development 5, Chewie final 6, Mihili final 10), every frozen subset (2, 4 and 8 directions):
  E4  test-half MSE per direction (all 8) for none, offset, means, mmd, fa  (/ V_S), with the trial count per direction
  E5  offset-adapter shift error e = shift_fit − b8 (b8 = equal-weight mean over 8 directions of calibration-half mean −
      source mean); B_obs = ‖G e‖² / V_S, G = static decoder gain; ‖e‖²; and per direction set the predicted bias
      B_pred from the fitted shared + 1st + 2nd harmonic drift (rule: research log 2026-12-20, E5 rule).

    python scripts/run_exploratory2_compute.py --workers N

Memory-safe: spawn pool, one BLAS thread per worker, one job per session, batches written via .tmp and skipped on a
re-run. Outputs: results/exploratory2/batches/<session>_{dir,e5,sets}.csv, memory.json. Nothing in results/final written.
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
import run_score_real as sr  # noqa: E402  (frozen setup and adapter options)

from irp import adapters as ad, calib, geometry, model, sessions  # noqa: E402
from irp.data import N_DIRS  # noqa: E402
from irp.paths import load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

GROUPS = (("Chewie", "development"), ("Chewie", "final"), ("Mihili", "final"))
ADAPTERS = ("offset", "means", "mmd", "fa")


def static_gain(dec):
    """(C_kept, 2): velocity change per unit constant sqrt-count shift (all lags, all bins shifted)."""
    return (dec.components_ / dec.scale_).T @ dec.readout.sum(0)


def drift_by_direction(dec, X, direction, n_hist, src):
    """(8, C_kept) calibration-half direction means − source direction means (window bins, sqrt counts)."""
    pool = chronological_halves(len(direction))[0]
    cal = ad._dir_means(ad._sqrt_kept(dec, X[pool]), direction[pool], n_hist, range(N_DIRS))
    s = ad._dir_means(ad._sqrt_kept(dec, src["X"]), src["direction"], src["n_hist"], range(N_DIRS))
    return cal - s


def session_job(job):
    name, monkey = job
    paths = load_paths()
    dec, src, sfa, _, V_S, _, _, _ = sr.setup(paths, monkey)
    s = model.load(name, paths)
    X, V, d, n_hist = dec.session_X(s), s.V, s.direction, s.n_hist
    test = chronological_halves(len(d))[1]
    G = static_gain(dec)
    delta = drift_by_direction(dec, X, d, n_hist, src)
    b8 = delta.mean(0)
    beta = np.linalg.lstsq(geometry.design(range(N_DIRS), "M3"), delta, rcond=None)[0]        # (5, C)
    harmonic = geometry.design(range(N_DIRS), "M3")[:, 1:] @ beta[1:]                       # (8, C) 1st + 2nd
    sets = []
    for kind in calib.ARRANGEMENTS:
        for rot in calib.distinct_rotations(kind):
            S = calib.arrangement(kind, rot)
            e_hat = harmonic[S].mean(0)
            sets.append(dict(session=name, arrangement=kind, rotation=rot, B_pred=float(((e_hat @ G) ** 2).sum() / V_S),
                             e2_pred=float((e_hat ** 2).sum()),
                             B_full=float((((delta[S].mean(0) - b8) @ G) ** 2).sum() / V_S)))
    subsets = calib.load_subsets(paths["results_root"] / "calib_subsets")
    subsets = subsets[subsets.session == name]
    preds = {"none": sr_predict_none(dec, X, n_hist)}
    opts = dict(offset={}, means={}, mmd=dict(lambda0=sr.LAMBDA0_MMD), fa=sr.fa_options(sfa, monkey))
    dir_rows, e5_rows = [], []
    dt, Vt = d[test], V[test]
    n_k = np.array([(dt == k).sum() for k in range(N_DIRS)])
    for row in subsets.itertuples():
        key = dict(session=name, cell=row.cell, n_dirs=row.n_dirs, arrangement=row.arrangement, rotation=row.rotation,
                   r=row.r, seed=row.seed)
        P = dict(none=preds["none"][test])
        for k in ADAPTERS:
            a = ad.make(k, dec, **opts[k]).fit_trials(X, d, n_hist, src, row.trial_pos)
            P[k] = a.predict(X, n_hist)[test]
            if k == "offset":
                e = a.shift_ - b8
                e5_rows.append(dict(key, B_obs=float(((e @ G) ** 2).sum() / V_S), e2_obs=float((e ** 2).sum())))
        cal = set(row.calibrated)
        for j in range(N_DIRS):
            m = dt == j
            dir_rows.append(dict(key, direction=j, calibrated=j in cal, n_test=int(n_k[j]),
                                 **{f"mse_{k}": float(((Vt[m] - p[m]) ** 2).sum(-1).mean() / V_S) for k, p in P.items()}))
    return name, pd.DataFrame(dir_rows), pd.DataFrame(e5_rows), pd.DataFrame(sets), os.getpid(), rc.peak_mb(), rc.blas_threads()


def sr_predict_none(dec, X, n_hist):
    return dec.predict(X, n_hist)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args()
    paths = load_paths()
    out = paths["results_root"] / "exploratory2" / "batches"
    out.mkdir(parents=True, exist_ok=True)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    jobs = [(n, m) for m, role in GROUPS for n in (sessions.development(m) if role == "development" else sessions.final(m))]
    todo = [j for j in jobs if not (out / f"{j[0]}_sets.csv").exists()]
    memory, t0 = {}, time.time()
    if todo:
        with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
            for name, dr, e5, st, pid, mem, thr in pool.imap_unordered(session_job, todo):
                for df, suf in ((dr, "dir"), (e5, "e5"), (st, "sets")):   # sets last: it marks the batch complete
                    tmp = out / f"{name}_{suf}.csv.tmp"
                    df.to_csv(tmp, index=False)
                    tmp.replace(out / f"{name}_{suf}.csv")
                memory[pid] = dict(mem, blas_threads=thr)
                print(f"{name}: {len(e5)} fits, {time.time() - t0:.0f} s, {mem}", flush=True)
        (out.parent / "memory.json").write_text(json.dumps(dict(workers=min(opt.workers, len(todo)), seconds=round(time.time() - t0, 1),
                                                                main_peak=rc.peak_mb(), per_worker={str(k): v for k, v in memory.items()}),
                                                           indent=2), encoding="utf-8")
    print("ALL DONE", flush=True)


if __name__ == "__main__":
    main()
