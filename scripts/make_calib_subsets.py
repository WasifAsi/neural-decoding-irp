"""Draw and freeze the calibration subsets of every target session (plan step 11, decision 7).

Targets: all non-source sessions of both monkeys (irp.sessions: development + final).
Uses trial metadata only: irp.data.select_trials (labels, trial order, behaviour-based trial
selection); spike counts are never read (CLAUDE.md: allowed before FROZEN.md).
Output (once; refuses to overwrite): results/calib_subsets/{subsets.csv, config.json}.

Study 2 (Jango; decision 6 of 2026-12-21): `--monkey Jango` draws the same grid and 23 layouts for all Jango
development + final sessions with irp.jango.select_trials (behaviour only) into results/jango_calib_subsets/.

Run:  python scripts/make_calib_subsets.py [--monkey Jango]
"""
import argparse

import subprocess
from datetime import datetime, timezone

from irp import calib, data, jango, sessions
from irp.paths import REPO_ROOT, load_paths

OUT = REPO_ROOT / "results" / "calib_subsets"
MONKEYS = ("Chewie", "Mihili")
OUT_JANGO = REPO_ROOT / "results" / "jango_calib_subsets"


def git_commit() -> str:
    """Current commit hash, with '+dirty' if tracked files have uncommitted changes."""
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                           text=True, cwd=REPO_ROOT).stdout.strip()
    return head + ("+dirty" if dirty else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--monkey", choices=("Jango",), default=None, help="Study 2 monkey (default: Study 1)")
    opt = ap.parse_args()
    out, monkeys = (OUT_JANGO, ("Jango",)) if opt.monkey else (OUT, MONKEYS)
    select = jango.select_trials if opt.monkey else data.select_trials
    if (out / "subsets.csv").exists():
        raise FileExistsError(f"{out / 'subsets.csv'} exists: subsets are frozen, never regenerated")
    root = load_paths()["data_root"]
    rows, per_session = [], {}
    for monkey in monkeys:
        for name in sessions.development(monkey) + sessions.final(monkey):
            (path,) = sorted(root.rglob(f"{name}.mat"))
            sel = select(path)                                 # behaviour only, no spikes
            subs = calib.make_subsets(monkey, name, sel["direction"], sel["trial_id"], sessions.role(name))
            rows += subs
            per_session[name] = len(subs)
            print(f"{monkey:6s} {name:22s} {sessions.role(name):11s} kept {len(sel['direction']):3d}  subsets {len(subs)}")
    config = dict(
        created_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        code_commit=git_commit(),
        script="scripts/make_calib_subsets.py",
        decision=("CLAUDE.md decision 7; rotations and seed scheme approved 2026-12-17"
                  + ("; Study 2 decision 6 (Wasif, 2026-12-21)" if opt.monkey else "")),
        trials_per_dir=list(calib.TRIALS_PER_DIR),
        arrangements={k: list(v) for k, v in calib.ARRANGEMENTS.items()},
        rotations={k: calib.distinct_rotations(k) for k in calib.ARRANGEMENTS},
        seeds=list(calib.SEEDS),
        seed_scheme=calib.SEED_SCHEME,
        pool="first floor(n_kept/2) kept trials (irp.trajectories.chronological_halves)",
        trial_selection=f"irp.{'jango' if opt.monkey else 'data'}.select_trials (behaviour only; spike_counts never read)",
        direction_index="0..7, 0 = 0 deg, counter-clockwise",
        trial_pos="position in the loaded Session (0..n_kept-1)",
        trial_id="original trial index in the .mat file",
        sessions=per_session,
    )
    digest = calib.save_subsets(rows, out, config)
    print(f"\n{len(rows)} subsets -> {out / 'subsets.csv'}\nSHA-256 {digest}")


if __name__ == "__main__":
    main()
