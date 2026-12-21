"""Study 2 layout tests H1–H3 (FROZEN_v2.md §7): direction-balanced D_s per session.

    python scripts/run_jango_ds.py --workers 4 [--role development|final]

`--role development` is the pre-freeze dry run (FROZEN_v2.md §12 (5)): it only checks that the code works and is not a test.
`--role final` is refused (irp.model.load guard) until FROZEN_v2.md is frozen.

Per session: every frozen 2- and 4-direction subset (results/jango_calib_subsets); none, offset, means and fa fitted
on the calibration trials with the frozen settings (run_score_real.setup, the Study 1 code); per-direction test MSE / V_S
(irp.layout_test.per_direction_rows, as in 24028b9). Check: the trial-weighted omitted harm rebuilt from these rows
equals results/jango_pilot/fits.csv (development).
  H1   means   spread4 − adjacent4        H2   offset, fa: spread4 − adjacent4        H3   offset: opposite2 − adjacent2
Memory-safe: spawn pool, 1 BLAS thread per worker, one session per job, batches skipped on a re-run.
Outputs: results/jango_ds/<role>/ (batches/, dirs.csv, ds.csv, verdicts.csv, check.txt, summary.txt, memory.json).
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

from irp import adapters as ad, calib, layout_test as lt, model, sessions  # noqa: E402
from irp.paths import load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEY = "Jango"
SUBSETS = "jango_calib_subsets"
ADAPTERS = ("offset", "means", "fa")
TESTS = (("H1", "means", "spread4", "adjacent4"), ("H2-offset", "offset", "spread4", "adjacent4"),
         ("H2-fa", "fa", "spread4", "adjacent4"), ("H3", "offset", "opposite2", "adjacent2"))
LAYOUTS = ("spread4", "adjacent4", "opposite2", "adjacent2")


def session_job(name):
    paths = load_paths()
    dec, src, sfa, _, V_S, _, _, _ = sr.setup(paths, MONKEY)
    s = model.load(name, paths)
    X, V, d, n_hist = dec.session_X(s), s.V, s.direction, s.n_hist
    test = chronological_halves(len(d))[1]
    subs = calib.load_subsets(paths["results_root"] / SUBSETS)
    subs = subs[(subs.session == name) & subs.arrangement.isin(LAYOUTS)]
    none = dec.predict(X, n_hist)[test]
    opts = dict(offset={}, means={}, fa=dict(source_fa=sfa))
    rows = []
    for row in subs.itertuples():
        preds = dict(none=none)
        for k in ADAPTERS:
            preds[k] = ad.make(k, dec, **opts[k]).fit_trials(X, d, n_hist, src, row.trial_pos).predict(X, n_hist)[test]
        key = dict(session=name, arrangement=row.arrangement, rotation=row.rotation, r=row.r, seed=row.seed,
                   cell=row.cell)
        for r_ in lt.per_direction_rows(key, V[test], d[test], preds):
            r_["calibrated"] = r_["direction"] in set(row.calibrated)
            rows.append(r_)
    df = pd.DataFrame(rows)
    for c in [c for c in df if c.startswith("mse_")]:
        df[c] /= V_S
    return name, df, os.getpid(), rc.peak_mb(), rc.blas_threads()


def check_against_pilot(dirs, paths):
    """Trial-weighted omitted harm rebuilt from per-direction rows vs the pilot's fits.csv (development only)."""
    fits = pd.read_csv(paths["results_root"] / "jango_pilot" / "fits.csv")
    om = dirs[~dirs.calibrated].copy()
    keys = ["session", "arrangement", "rotation", "r", "seed"]
    out = []
    for k in ADAPTERS:
        om["w"] = om.n_test * (om[f"mse_{k}"] - om.mse_none)
        g = om.groupby(keys).agg(w=("w", "sum"), n=("n_test", "sum")).reset_index()
        g["harm"] = g.w / g.n
        m = g.merge(fits[keys + [f"harm_{k}"]], on=keys)
        out.append(f"{k}: {len(m)} fits matched, max |difference| {np.abs(m.harm - m[f'harm_{k}']).max():.2e}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--role", default="development", choices=("development", "final"))
    opt = ap.parse_args()
    paths = load_paths()
    out = paths["results_root"] / "jango_ds" / opt.role
    (out / "batches").mkdir(parents=True, exist_ok=True)
    names = sessions.development(MONKEY) if opt.role == "development" else sessions.final(MONKEY)
    for n in names:
        sessions.check_not_final(n)                                   # refuse final before any work
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    todo = [n for n in names if not (out / "batches" / f"{n}.csv").exists()]
    memory, t0 = {}, time.time()
    if todo:
        with mp.get_context("spawn").Pool(min(opt.workers, len(todo))) as pool:
            for name, df, pid, mem, thr in pool.imap_unordered(session_job, todo):
                tmp = out / "batches" / f"{name}.csv.tmp"
                df.to_csv(tmp, index=False)
                tmp.replace(out / "batches" / f"{name}.csv")
                memory[pid] = dict(mem, blas_threads=thr)
                print(f"{name}: {df[['arrangement', 'rotation', 'r', 'seed']].drop_duplicates().shape[0]} fits, "
                      f"{time.time() - t0:.0f} s", flush=True)
        (out / "memory.json").write_text(json.dumps(dict(workers=min(opt.workers, len(todo)),
                                                         seconds=round(time.time() - t0, 1), main_peak=rc.peak_mb(),
                                                         per_worker={str(k): v for k, v in memory.items()}), indent=2),
                                         encoding="utf-8")
    dirs = pd.concat([pd.read_csv(out / "batches" / f"{n}.csv") for n in names], ignore_index=True)
    dirs.to_csv(out / "dirs.csv", index=False)

    check = check_against_pilot(dirs, paths) if opt.role == "development" else []
    (out / "check.txt").write_text("\n".join(check) + "\n", encoding="utf-8")

    n_min = sessions.min_sessions(len(names))
    ds_rows, ver = [], []
    for test, k, a, b in TESTS:
        ds = lt.d_s(dirs, k, a, b)
        ha, hb = lt.family_harm(dirs, k, a), lt.family_harm(dirs, k, b)
        for sname in ds.index:
            ds_rows.append(dict(test=test, adapter=k, family_a=a, family_b=b, session=sname,
                                days=sessions.days_since_source(sname), H_a=ha[sname], H_b=hb[sname], D_s=ds[sname]))
        ver.append(dict(test=test, adapter=k, comparison=f"{a} − {b}", **lt.verdict(ds, n_min)))
    pd.DataFrame(ds_rows).to_csv(out / "ds.csv", index=False)
    ver = pd.DataFrame(ver)
    ver.to_csv(out / "verdicts.csv", index=False)

    label = "DRY RUN on development sessions (code check only; FROZEN_v2.md §12 (5)); not a test" \
        if opt.role == "development" else "FINAL (FROZEN_v2.md §7)"
    L = [f"Study 2 layout tests H1–H3, Jango — {label}", f"sessions: {len(names)}, n_min = {n_min}", ""]
    L += ["check vs pilot fits.csv:"] + [f"  {c}" for c in check] + [""]
    dsf = pd.DataFrame(ds_rows)
    for v in ver.itertuples():
        per = dsf[dsf.test == v.test]
        L.append(f"{v.test} ({v.adapter}, {v.comparison}): D_s per session " +
                 ", ".join(f"{s_[6:14]} {x:+.3f}" for s_, x in zip(per.session, per.D_s)))
        L.append(f"   D_s < 0 in {v.n_negative}/{v.n_sessions} (need {v.n_min}); mean {v.mean:+.3f}, bootstrap 95% CI "
                 f"[{v.ci_low:+.3f}, {v.ci_high:+.3f}] -> {'would PASS' if v.passes else 'would FAIL'}"
                 + (" (dry run, not a test)" if opt.role == "development" else ""))
    text = "\n".join(L)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
