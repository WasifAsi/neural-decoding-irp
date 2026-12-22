"""Study 3, phase 2: Spike development pilot (source 08-22 + 4 development sessions; final sessions stay locked).

The Jango pilot code (run_jango_pilot) with Spike's settings (research log 2026-12-22, 2f61ebb): trial selection of all
13 sessions (behaviour only), source decoder with Study 1's frozen settings and its CV R² (a check, not for tuning),
every frozen subset of the 4 development sessions, and the "harm measurable" check (Gate B criteria, fixed before
running). Outputs: results/spike_pilot/ and docs/figures/spike_pilot_harm.png.

    python scripts/run_spike_pilot.py --workers 4
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run_jango_pilot as jp  # noqa: E402

STUDY = dict(monkey="Spike", subsets="spike_calib_subsets", out="spike_pilot", figure="spike_pilot_harm.png",
             head="Study 3, phase 2: Spike", title="Study 3 (Spike ISO, cursor-position target)", unit="cursor units",
             digits=4)

if __name__ == "__main__":
    jp.main(STUDY)
