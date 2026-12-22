"""Study 3: FROZEN_v3.md §13 session exclusion checks on Spike, run before any outcome (body: run_jango_final_checks).

    python scripts/run_spike_final_checks.py [--role development|final]

Loader and label R² > 0.5; 73 common electrodes; >= 6 calibration-pool trials per direction; frozen subsets match the
loaded trials; firing-rate re-check (reported only). final is refused until FROZEN_v3.md is frozen; development is a
code check. Outputs: results/<role>/Spike/final_checks/{checks.csv, rate_check.csv, summary.txt}.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run_jango_final_checks as jc  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", default="development", choices=("development", "final"))
    role = ap.parse_args().role
    jc.main(dict(monkey="Spike", n_channels=73, subsets="spike_calib_subsets", audit="spike_audit",
                 title=f"Study 3: FROZEN_v3.md §13 exclusion checks, Spike {role} sessions (before any outcome)"), role)
