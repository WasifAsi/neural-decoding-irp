"""Study 2, Plan B on the 12 Jango final sessions (FROZEN_v2.md §7, §8): adapters, harm, H4a (R_MA) and H4b (U).

Every frozen subset (results/jango_calib_subsets): none, offset, means, mmd, fa fitted on the calibration trials with the
frozen settings (run_score_real.session_job, the Study 1 code, unchanged; final=True adds U_means = R with H_C = I).
  H4a  R_MA (means): pooled AUROC over all 2- and 4-direction means fits (harmful = harm_means > 0) >= 0.7 AND the
       lower end of the session-level bootstrap 95% CI > 0.5 (2,000 resamples, seed 2026; run_score_real.boot_auroc).
  H4b  U (means): AUROC within each session; median over sessions >= 0.7. A session with one class only has no AUROC:
       left out and reported; fewer than 6 sessions with an AUROC -> "not testable".
  Descriptive: harm and share harmful per adapter (by session, layout, r, days), test-half R², R / R_MA of other adapters.
H1–H3 are computed by scripts/run_jango_ds.py --role final; RQ3 (descriptive) by run_restrict.py --monkey Jango.
Sessions: all 12 (primary) and the pre-registered sensitivity sets (FROZEN_v2 §9), written by run_jango_table.py.

Memory-safe: spawn pool, 1 BLAS thread per worker, one session per job, batches skipped on a re-run.
Outputs: results/final/Jango/score_real/ (batches/, fits.csv, h4.csv, h4b_per_session.csv, harm_by_session.csv,
harm_by_layout.csv, summary.txt, memory.json).

    python scripts/run_jango_final_b.py --workers 4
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
import run_score_real as sr  # noqa: E402  (session_job, boot_auroc)

from irp import calib, sessions, simulate as sim  # noqa: E402
from irp.paths import load_paths  # noqa: E402

MONKEY = "Jango"
SUBSETS = "jango_calib_subsets"
ADAPTERS = ("offset", "means", "mmd", "fa")
AUROC_MIN, CI_LOW_MIN, H4B_MIN_SESSIONS = 0.7, 0.5, 6


def h4(fits, label):
    """H4a and H4b on the 2- and 4-direction means fits of the given sessions."""
    om = fits[fits.n_dirs < 8]
    a, lo, hi = sr.boot_auroc(om, "Rma_means", "harm_means")
    per = []
    for name, g in om.groupby("session"):
        y = g.harm_means > 0
        per.append(dict(set=label, session=name, n_fits=len(g), share_harmful=float(y.mean()),
                        auroc_U=sim.auroc(g.U_means, y) if y.nunique() == 2 else np.nan,
                        auroc_Rma=sim.auroc(g.Rma_means, y) if y.nunique() == 2 else np.nan))
    per = pd.DataFrame(per)
    defined = per.auroc_U.dropna()
    med = float(defined.median()) if len(defined) else np.nan
    h4b = "not testable" if len(defined) < H4B_MIN_SESSIONS else ("PASS" if med >= AUROC_MIN else "FAIL")
    rows = [dict(set=label, test="H4a", estimate=a, ci_low=lo, ci_high=hi, n_sessions=om.session.nunique(),
                 verdict="PASS" if (a >= AUROC_MIN and lo > CI_LOW_MIN) else "FAIL",
                 note="pooled AUROC of R_MA (means); CI = session bootstrap 2,000, seed 2026"),
            dict(set=label, test="H4b", estimate=med, ci_low=np.nan, ci_high=np.nan, n_sessions=len(defined),
                 verdict=h4b, note=f"median per-session AUROC of U; sessions without AUROC: "
                                   f"{', '.join(per.session[per.auroc_U.isna()]) or 'none'}")]
    return pd.DataFrame(rows), per


def run_fits(names, monkey, subsets, out, workers):
    """All frozen subsets of the sessions (one job per session; saved batches are skipped); returns the fits."""
    (out / "batches").mkdir(parents=True, exist_ok=True)
    for v in rc.THREAD_VARS:
        os.environ[v] = "1"
    todo = [n for n in names if not (out / "batches" / f"{n}.csv").exists()]
    memory, t0 = {}, time.time()
    if todo:
        with mp.get_context("spawn").Pool(min(workers, len(todo))) as pool:
            for df, pid, mem, thr in pool.imap_unordered(sr.session_job, [(n, monkey, True, subsets) for n in todo]):
                name = df.session.iloc[0]
                tmp = out / "batches" / f"{name}.csv.tmp"
                df.to_csv(tmp, index=False)
                tmp.replace(out / "batches" / f"{name}.csv")
                memory[pid] = dict(mem, blas_threads=thr)
                print(f"{name}: {len(df)} fits saved, {time.time() - t0:.0f} s", flush=True)
        (out / "memory.json").write_text(json.dumps(dict(workers=min(workers, len(todo)),
                                                         seconds=round(time.time() - t0, 1), main_peak=rc.peak_mb(),
                                                         per_worker={str(k): v for k, v in memory.items()}), indent=2),
                                         encoding="utf-8")
    fits = pd.concat([pd.read_csv(out / "batches" / f"{n}.csv") for n in names], ignore_index=True)
    fits["days"] = fits.session.map(sessions.days_since_source)
    fits.to_csv(out / "fits.csv", index=False)
    return fits


def harm_tables(fits, out):
    """harm_by_session.csv, harm_by_layout.csv and their summary lines."""
    om = fits[fits.n_dirs < 8]
    by_s = []
    for name, g in fits.groupby("session"):
        o = g[g.n_dirs < 8]
        row = dict(session=name, days=sessions.days_since_source(name), r2_none=g.r2_none.iloc[0])
        for k in ADAPTERS:
            row.update({f"r2_{k}_median": g[f"r2_{k}"].median(), f"harm_{k}_mean": o[f"harm_{k}"].mean(),
                        f"harm_{k}_median": o[f"harm_{k}"].median(), f"harm_{k}_share": (o[f"harm_{k}"] > 0).mean()})
        by_s.append(row)
    by_s = pd.DataFrame(by_s)
    by_s.to_csv(out / "harm_by_session.csv", index=False)
    lay = om.groupby(["arrangement", "r"])[[f"harm_{k}" for k in ADAPTERS]].agg(["mean", lambda x: (x > 0).mean()])
    lay.to_csv(out / "harm_by_layout.csv")
    L = [f"fits: {len(fits)} ({len(om)} with 2 or 4 directions); mmd converged {fits.mmd_converged.mean():.1%}", "",
         "per session (2- and 4-direction fits; harm in V_S; mean / share harmful):"]
    for r in by_s.itertuples():
        L.append(f"  {r.session[6:14]} (+{r.days} d): no-adapt R² {r.r2_none:.3f} | " + " | ".join(
            f"{k} {getattr(r, f'harm_{k}_mean'):+.3f} / {getattr(r, f'harm_{k}_share'):.0%}" for k in ADAPTERS))
    return L + ["", "pooled: " + "; ".join(f"{k} mean {om[f'harm_{k}'].mean():+.3f}, harmful "
                                           f"{(om[f'harm_{k}'] > 0).mean():.1%}" for k in ADAPTERS), ""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args()
    paths = load_paths()
    out = paths["results_root"] / "final" / MONKEY / "score_real"
    calib.load_subsets(paths["results_root"] / SUBSETS)                     # SHA check first
    fits = run_fits(sessions.final(MONKEY), MONKEY, SUBSETS, out, opt.workers)

    res, per = h4(fits, "all 12")
    res.to_csv(out / "h4.csv", index=False)
    per.to_csv(out / "h4b_per_session.csv", index=False)
    L = ["Study 2, Plan B: Jango final sessions (12), FROZEN_v2.md §7"] + harm_tables(fits, out)
    for t in res.itertuples():
        L.append(f"{t.test}: {t.estimate:.3f}" + (f" [{t.ci_low:.3f}, {t.ci_high:.3f}]" if np.isfinite(t.ci_low) else "")
                 + f" (n = {t.n_sessions}) -> {t.verdict}; {t.note}")
    L.append("H4b per-session AUROC of U: " + ", ".join(f"{s[6:14]} {a:.3f}" for s, a in zip(per.session, per.auroc_U)))
    text = "\n".join(L)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
