"""Study 3 layout measures on Spike: D_s (spread4 − adjacent4), offset + spread4 harm vs 0, size / aim split.

    python scripts/run_spike_ds.py --workers 4 [--role development|final]

`--role development` is a dry run (research log 2026-12-22, 2f61ebb): it only checks that the code works; not a test.
`--role final` is refused (irp guard) until FROZEN_v3.md is frozen.

Per session: every frozen 4-direction subset; means and offset fitted with the frozen settings (run_score_real.setup).
Per-direction test MSE / V_S (irp.layout_test) and the split ‖y−q‖² − ‖y−p‖² = size + direction part
(irp.change_split), both direction-balanced over the omitted directions. Code checks (development): the trial-weighted
harm equals results/spike_pilot/fits.csv, and the two split parts add up to D_s.
Memory-safe: spawn pool, 1 BLAS thread per worker, one session per job, batches skipped on a re-run.
Outputs: results/spike_ds/<role>/ (batches/, check_harm.csv, ds.csv, split.csv, verdicts.csv, summary.txt, memory.json).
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
import run_score_real as sr  # noqa: E402  (frozen setup)

from irp import adapters as ad, calib, change_split as cs, layout_test as lt, model, sessions  # noqa: E402
from irp.paths import load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEY, SUBSETS = "Spike", "spike_calib_subsets"
ADAPTERS = ("means", "offset")
KEY = ["session", "cell", "arrangement", "rotation", "r", "seed"]
TOL = 1e-9


def session_job(name):
    """(per-direction MSE rows, split rows, trial-weighted harm per fit) of one session."""
    paths = load_paths()
    dec, src, _, _, V_S, _, _, _ = sr.setup(paths, MONKEY)
    s = model.load(name, paths)
    X, d, n_hist = dec.session_X(s), s.direction, s.n_hist
    test = chronological_halves(len(d))[1]
    y, p, dt = s.V[test], dec.predict(X, n_hist)[test], d[test]
    subs = calib.load_subsets(paths["results_root"] / SUBSETS)
    subs = subs[(subs.session == name) & (subs.n_dirs == 4)]
    dirs, split, harm = [], [], []
    for row in subs.itertuples():
        key, cal = {k: getattr(row, k) for k in KEY}, set(row.calibrated)
        q = {k: ad.make(k, dec).fit_trials(X, d, n_hist, src, row.trial_pos).predict(X, n_hist)[test] for k in ADAPTERS}
        om = ~np.isin(dt, list(cal))
        harm.append(dict(key, **{f"harm_{k}": (sr.mse(y[om], q[k][om]) - sr.mse(y[om], p[om])) / V_S for k in ADAPTERS}))
        dirs += [dict(r_, calibrated=r_["direction"] in cal) for r_ in lt.per_direction_rows(key, y, dt, dict(none=p, **q))]
        split += [dict(r_, calibrated=r_["direction"] in cal) for k in ADAPTERS
                  for r_ in cs.split_rows(dict(key, adapter=k), y, p, q[k], dt, V_S)]
    dirs = pd.DataFrame(dirs)
    dirs[[c for c in dirs if c.startswith("mse_")]] /= V_S
    return name, dirs, pd.DataFrame(split), pd.DataFrame(harm), os.getpid(), rc.peak_mb(), rc.blas_threads()


def analyse(dirs, split, out, names):
    n_min = sessions.min_sessions(len(names))
    tests = {f"D_s {k} (spread4 − adjacent4)": lt.d_s(dirs, k, "spread4", "adjacent4") for k in ADAPTERS}
    tests["H_spread4 offset (vs 0)"] = lt.family_harm(dirs, "offset", "spread4")
    ver = pd.DataFrame([dict(measure=m, **lt.verdict(v, n_min)) for m, v in tests.items()])
    ds = pd.DataFrame(tests)
    for k in ADAPTERS:
        for f in ("spread4", "adjacent4"):
            ds[f"H_{f} {k}"] = lt.family_harm(dirs, k, f)
    ds.to_csv(out / "ds.csv")
    ver.to_csv(out / "verdicts.csv", index=False)

    bal = cs.balanced(split).unstack("arrangement")
    sp = pd.DataFrame({"D_size": bal["size"].spread4 - bal["size"].adjacent4,
                       "D_direction": bal.direction_part.spread4 - bal.direction_part.adjacent4,
                       "size_spread4": bal["size"].spread4, "size_adjacent4": bal["size"].adjacent4,
                       "aim_spread4": bal.aim.spread4, "aim_adjacent4": bal.aim.adjacent4}).reset_index()
    sp["D_s"] = [tests[f"D_s {a} (spread4 − adjacent4)"][n] for n, a in zip(sp.session, sp.adapter)]
    sp["direction_share"] = sp.D_direction / sp.D_s
    sp.to_csv(out / "split.csv", index=False)
    return ds, ver, sp, float(np.abs(sp.D_size + sp.D_direction - sp.D_s).max())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--role", default="development", choices=("development", "final"))
    opt = ap.parse_args()
    dev = opt.role == "development"
    names = sessions.development(MONKEY) if dev else sessions.final(MONKEY)
    for n in names:
        sessions.check_not_final(n)                                   # refuse final before any work
    paths = load_paths()
    out = paths["results_root"] / "spike_ds" / opt.role
    (out / "batches").mkdir(parents=True, exist_ok=True)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    todo = [n for n in names if not (out / "batches" / f"{n}_harm.csv").exists()]
    memory, t0 = {}, time.time()
    if todo:
        with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
            for name, *tables, pid, mem, thr in pool.imap_unordered(session_job, todo):
                for part, df in zip(("dirs", "split", "harm"), tables):          # harm last = the "done" mark
                    tmp = out / "batches" / f"{name}_{part}.csv.tmp"
                    df.to_csv(tmp, index=False)
                    tmp.replace(out / "batches" / f"{name}_{part}.csv")
                memory[pid] = dict(mem, blas_threads=thr)
                print(f"{name}: {len(tables[2])} fits, {time.time() - t0:.0f} s", flush=True)
        (out / "memory.json").write_text(json.dumps(dict(workers=min(opt.workers, len(todo)),
                                                         seconds=round(time.time() - t0, 1), main_peak=rc.peak_mb(),
                                                         per_worker={str(k): v for k, v in memory.items()}), indent=2),
                                         encoding="utf-8")
    dirs, split, harm = (pd.concat([pd.read_csv(out / "batches" / f"{n}_{p}.csv") for n in names], ignore_index=True)
                         for p in ("dirs", "split", "harm"))

    L = [f"Study 3 layout measures, Spike — {'DRY RUN on development sessions (code check only; not a test)' if dev else 'FINAL'}"]
    if dev:
        saved = pd.read_csv(paths["results_root"] / "spike_pilot" / "fits.csv")
        m = harm.merge(saved, on=KEY, suffixes=("", "_pilot"), how="left")
        chk = pd.DataFrame([dict(adapter=k, fits=len(m), missing=int(m[f"harm_{k}_pilot"].isna().sum()),
                                 max_abs_diff=float((m[f"harm_{k}"] - m[f"harm_{k}_pilot"]).abs().max())) for k in ADAPTERS])
        chk.to_csv(out / "check_harm.csv", index=False)
        L += ["harm vs pilot fits.csv:", chk.to_string(index=False)]
        if chk.missing.any() or not (chk.max_abs_diff <= TOL).all():
            sys.exit("\n".join(L + ["STOP: harm does not match the pilot"]))
    ds, ver, sp, gap = analyse(dirs, split, out, names)
    L += [f"split parts vs D_s: max |difference| {gap:.1e}", "", "per session (× V_S, direction-balanced):",
          ds.round(3).T.to_string(), "", "summary (session bootstrap 95% CI, 10,000, seed 2026):",
          ver.round(3).to_string(index=False), "", "size / aim split of D_s:", sp.round(3).to_string(index=False)]
    text = "\n".join(L)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
