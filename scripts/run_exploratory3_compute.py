"""EXPLORATORY E6 (after final results), compute step: size / direction split of the error change per direction.
Rule: research log 2026-12-22, "EXPLORATORY E6" (written before this script).

Frozen pipeline (run_score_real.setup, frozen subsets), 4-direction fits of means and offset, final sessions of Jango,
Chewie and Mihili. In each session the recomputed trial-weighted omitted harm must first match the saved
results/final/<monkey>/score_real/fits.csv (1e-9); otherwise the run stops and that session's split is neither
computed nor saved.

    python scripts/run_exploratory3_compute.py --workers 4

Memory-safe (spawn pool, 1 BLAS thread per worker, batches skipped on a re-run).
Outputs: results/exploratory3/batches/<session>.csv, check_harm.csv, memory.json, config.json.
"""
import argparse
import json
import multiprocessing as mp
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_mmd_recheck as rc  # noqa: E402  (memory helpers)
import run_score_real as sr  # noqa: E402  (frozen setup)

from irp import adapters as ad, calib, change_split as cs, model, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEYS = ("Jango", "Chewie", "Mihili")
ADAPTERS = ("means", "offset")
KEY = ["session", "cell", "arrangement", "rotation", "r", "seed"]
TOL = 1e-9


def session_job(job):
    name, monkey = job
    paths = load_paths()
    dec, src, _, _, V_S, _, _, _ = sr.setup(paths, monkey)
    s = model.load(name, paths)
    X, V, d, n_hist = dec.session_X(s), s.V, s.direction, s.n_hist
    test = chronological_halves(len(d))[1]
    y, p, dt = V[test], dec.predict(X, n_hist)[test], d[test]
    subs = calib.load_subsets(paths["results_root"] / ("jango_calib_subsets" if monkey == "Jango" else "calib_subsets"))
    subs = subs[(subs.session == name) & (subs.n_dirs == 4)]
    saved = pd.read_csv(paths["results_root"] / "final" / monkey / "score_real" / "fits.csv").set_index(KEY)
    fits, worst = [], 0.0
    for row in subs.itertuples():
        key = {k: getattr(row, k) for k in KEY}
        om = ~np.isin(dt, list(row.calibrated))
        for k in ADAPTERS:
            q = ad.make(k, dec).fit_trials(X, d, n_hist, src, row.trial_pos).predict(X, n_hist)[test]
            harm = sr.mse(y[om], q[om]) / V_S - sr.mse(y[om], p[om]) / V_S
            worst = float(np.maximum(worst, abs(harm - saved.loc[tuple(key.values()), f"harm_{k}"])))   # keeps NaN
            fits.append((dict(key, adapter=k), set(row.calibrated), q))
    if not worst <= TOL:                                                # check 1, before any split (NaN also fails)
        return name, None, len(fits), worst, os.getpid(), rc.peak_mb(), rc.blas_threads()
    rows = [dict(r_, calibrated=r_["direction"] in cal) for key, cal, q in fits
            for r_ in cs.split_rows(key, y, p, q, dt, V_S)]
    return name, pd.DataFrame(rows), len(fits), worst, os.getpid(), rc.peak_mb(), rc.blas_threads()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args()
    out = load_paths()["results_root"] / "exploratory3"
    (out / "batches").mkdir(parents=True, exist_ok=True)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    jobs = [(n, m) for m in MONKEYS for n in sessions.final(m)]
    todo = [j for j in jobs if not (out / "batches" / f"{j[0]}.csv").exists()]
    if not todo:
        print("all sessions done")
        return
    memory, checks, t0 = {}, [], time.time()
    with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
        for name, df, n, worst, pid, mem, thr in pool.imap_unordered(session_job, todo):
            checks.append(dict(session=name, fits=n, max_abs_diff=worst, ok=df is not None))
            memory[pid] = dict(mem, blas_threads=thr)
            if df is None:
                pd.DataFrame(checks).to_csv(out / "check_harm.csv", index=False)
                sys.exit(f"STOP: {name}: recomputed harm differs from the saved harm by {worst:.3g} (> {TOL})")
            tmp = out / "batches" / f"{name}.csv.tmp"
            df.to_csv(tmp, index=False)
            tmp.replace(out / "batches" / f"{name}.csv")
            print(f"{name}: {n} fits, max |harm − saved| {worst:.1e}, {time.time() - t0:.0f} s", flush=True)
    old = pd.read_csv(out / "check_harm.csv") if (out / "check_harm.csv").exists() else pd.DataFrame()
    pd.concat([old, pd.DataFrame(checks)]).to_csv(out / "check_harm.csv", index=False)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, monkeys=MONKEYS, adapters=ADAPTERS, tol=TOL)),
                                     encoding="utf-8")
    (out / "memory.json").write_text(json.dumps(dict(seconds=round(time.time() - t0, 1), workers=opt.workers,
                                                     per_worker={str(k): v for k, v in memory.items()}), indent=2),
                                     encoding="utf-8")
    print("ALL DONE")


if __name__ == "__main__":
    main()
