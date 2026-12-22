"""PILOT (development data), compute step: U and error changes of the full and half-size means update.
Rule: research log 2026-12-22, "PILOT (development data): O3 safety gate" (written before this script).

Development sessions only (Chewie 5, Jango 4); frozen pipeline (run_score_real.setup) and frozen subsets. Per session,
recomputed harm, represented change and R must equal the saved development fits (1e-9), else the run stops and
that session is not saved.

    python scripts/run_gate_pilot_compute.py --workers 4

Memory-safe (spawn pool, 1 BLAS thread per worker, batches skipped on a re-run).
Outputs: results/gate_pilot/batches/<session>.csv, check_saved.csv, memory.json, config.json.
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

from irp import adapters as ad, calib, model, score, sessions  # noqa: E402
from irp.data import N_DIRS  # noqa: E402
from irp.model import N_LAGS  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEYS = dict(Chewie=("calib_subsets", "score_real"), Jango=("jango_calib_subsets", "jango_pilot"))   # subsets, saved fits
KEY = ["session", "cell", "arrangement", "rotation", "r", "seed"]
CHECKED = ("harm_means", "rep_means", "R_means")
TOL = 1e-9


def session_job(job):
    name, monkey = job
    if sessions.role(name) != "development":
        raise ValueError(f"{name} is not a development session")
    paths = load_paths()
    subsets_dir, saved_dir = MONKEYS[monkey]
    dec, src, _, Zs, V_S, _, tau, _ = sr.setup(paths, monkey)
    s = model.load(name, paths)
    X, V, d, n_hist = dec.session_X(s), s.V, s.direction, s.n_hist
    test = chronological_halves(len(d))[1]
    y, dt = V[test], d[test]
    err_none = ((y - dec.predict(X, n_hist)[test]) ** 2).sum(-1).mean(1) / V_S               # per test trial
    Wl = score.lag_weights(dec, sr.D)
    subs = calib.load_subsets(paths["results_root"] / subsets_dir)
    subs = subs[(subs.session == name) & (subs.n_dirs < N_DIRS)]
    saved = pd.read_csv(paths["results_root"] / saved_dir / "fits.csv").set_index(KEY)
    Q, rows = {}, []
    for row in subs.itertuples():
        omit = tuple(row.omitted)
        if omit not in Q:
            Q[omit] = score.lagged_moment(Zs[np.isin(src["direction"], omit)], src["n_hist"], N_LAGS)
        a = ad.make("means", dec).fit_trials(X, d, n_hist, src, row.trial_pos)
        out = dict({k: getattr(row, k) for k in KEY}, n_dirs=row.n_dirs)
        U_, h = score.support_weights(a.m_hat_, a.n_, tau)
        out["R_means"] = score.harm_score_lagged(a.A_, Wl, U_, h, Q[omit], V_S)
        out["U_means"] = score.harm_score_lagged(a.A_, Wl, np.eye(sr.D), np.ones(sr.D), Q[omit], V_S)
        om, A = np.isin(dt, omit), a.A_
        for label, scale in (("means", 1.0), ("half", 0.5)):
            a.A_ = scale * A
            ch = ((y - a.predict(X, n_hist)[test]) ** 2).sum(-1).mean(1) / V_S - err_none
            out.update({f"harm_{label}": ch[om].mean(), f"rep_{label}": ch[~om].mean(), f"all_{label}": ch.mean(),
                        f"allbal_{label}": np.mean([ch[dt == k].mean() for k in range(N_DIRS)])})
        rows.append(out)
    df = pd.DataFrame(rows)
    old = saved.loc[pd.MultiIndex.from_frame(df[KEY])]
    diff = {c: float(np.max(np.abs(df[c].to_numpy(float) - old[c].to_numpy(float)))) for c in CHECKED}     # keeps NaN
    ok = len(df) == 264 and all(v <= TOL for v in diff.values())
    return name, df if ok else None, dict(session=name, fits=len(df), ok=ok, **diff), os.getpid(), rc.peak_mb(), rc.blas_threads()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args()
    out = load_paths()["results_root"] / "gate_pilot"
    (out / "batches").mkdir(parents=True, exist_ok=True)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    todo = [(n, m) for m in MONKEYS for n in sessions.development(m) if not (out / "batches" / f"{n}.csv").exists()]
    if not todo:
        print("all sessions done")
        return
    chk = out / "check_saved.csv"
    checks = pd.read_csv(chk).to_dict("records") if chk.exists() else []
    memory, t0 = {}, time.time()
    with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
        for name, df, check, pid, mem, thr in pool.imap_unordered(session_job, todo):
            checks.append(check)
            pd.DataFrame(checks).to_csv(chk, index=False)
            memory[pid] = dict(mem, blas_threads=thr)
            if df is None:
                sys.exit(f"STOP: recomputed values differ from the saved development values: {check}")
            tmp = out / "batches" / f"{name}.csv.tmp"
            df.to_csv(tmp, index=False)
            tmp.replace(out / "batches" / f"{name}.csv")
            print(f"{check}, {time.time() - t0:.0f} s", flush=True)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, sessions=[j[0] for j in todo], tol=TOL)), encoding="utf-8")
    (out / "memory.json").write_text(json.dumps(dict(seconds=round(time.time() - t0, 1), workers=opt.workers,
                                                     per_worker={str(k): v for k, v in memory.items()}), indent=2), encoding="utf-8")
    print("ALL DONE")


if __name__ == "__main__":
    main()
