"""Study 3, DESCRIPTIVE analyses of FROZEN_v3.md §7 on Spike (no PASS / FAIL): harm per adapter, harm prediction, and
the size / aim split of D_s.

    python scripts/run_spike_descriptive.py --workers 4 [--role development|final]

Harm: every frozen subset, all adapters, frozen settings (run_score_real.session_job, as Study 2's Plan B).
Harm prediction (2- and 4-direction means fits): pooled AUROC of R_MA with its session bootstrap (2,000, seed 2026) and
the AUROC of U and R_MA within each session. Split: results/spike_ds/<role>/split.csv (run_spike_ds.py, run first).
Restriction is run_restrict.py --monkey Spike --role <role>. final is refused until FROZEN_v3.md is frozen.
Memory-safe: spawn pool, 1 BLAS thread per worker, one session per job, saved batches skipped.
Outputs: results/<role>/Spike/score_real/ (batches/, fits.csv, harm_prediction.csv, prediction_per_session.csv,
harm_by_session.csv, harm_by_layout.csv, split_summary.csv, summary.txt, memory.json).
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_jango_final_b as fb  # noqa: E402  (fits, harm tables, AUROCs)

from irp import calib, layout_test as lt, study3  # noqa: E402
from irp.paths import load_paths  # noqa: E402

MONKEY, SUBSETS = "Spike", "spike_calib_subsets"
PARTS = ("D_s", "D_size", "D_direction", "D_aim")


def split_summary(split):
    """Mean over sessions with bootstrap CI of D_s, its two parts and the aim difference, per adapter."""
    split = split.assign(D_aim=split.aim_spread4 - split.aim_adjacent4)
    rows = []
    for (k, part) in [(k, p) for k in ("means", "offset") for p in PARTS]:
        v = split.loc[split.adapter == k, part]
        lo, hi = lt.boot_ci(v)
        rows.append(dict(adapter=k, part=part, mean=v.mean(), ci_low=lo, ci_high=hi, median=v.median(),
                         expected_sign=int(((v > 0) if part == "D_aim" else (v < 0)).sum()), n=len(v)))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--role", default="development", choices=("development", "final"))
    opt = ap.parse_args()
    root = load_paths()["results_root"]
    names = study3.analysed(opt.role, root)                           # refuses final before any work
    calib.load_subsets(root / SUBSETS)                                # SHA check first
    split = pd.read_csv(root / "spike_ds" / opt.role / "split.csv")
    if set(split.session) != set(names):
        raise SystemExit("run scripts/run_spike_ds.py for the same sessions first")
    out = root / opt.role / MONKEY / "score_real"
    fits = fb.run_fits(names, MONKEY, SUBSETS, out, opt.workers)

    res, per = fb.h4(fits, f"{opt.role} {len(names)}")
    pred = pd.DataFrame([dict(measure="R_MA (means), pooled AUROC", value=res.estimate[0], ci_low=res.ci_low[0],
                              ci_high=res.ci_high[0], n_sessions=res.n_sessions[0]),
                         dict(measure="U (means), median per-session AUROC", value=res.estimate[1],
                              n_sessions=res.n_sessions[1])])
    pred.to_csv(out / "harm_prediction.csv", index=False)
    per.to_csv(out / "prediction_per_session.csv", index=False)
    ss = split_summary(split)
    ss.to_csv(out / "split_summary.csv", index=False)
    L = [f"Study 3 DESCRIPTIVE analyses, Spike, {len(names)} {opt.role} sessions (FROZEN_v3.md §7; no test)"]
    L += fb.harm_tables(fits, out)
    L += ["Harm prediction (descriptive):", pred.round(3).to_string(index=False), "",
          per.drop(columns="set").round(3).to_string(index=False), "",
          "Size / aim split, spread4 − adjacent4 (session bootstrap 95% CI):", ss.round(3).to_string(index=False)]
    text = "\n".join(L)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
