"""Calibration subsets for the decision-7 budget grid (plan step 11).

Grid: {1, 2, 4, 6} trials per direction x {2, 4, 8} calibrated directions (12 cells).
Arrangements (offsets from a rotation start, 45-deg steps):
    adjacent2 (0, 1)   opposite2 (0, 4)   adjacent4 (0, 1, 2, 3)   spread4 (0, 2, 4, 6)   all8
Rotations: every DISTINCT direction set of each arrangement (approved 2026-12-17):
    adjacent2 8, opposite2 4, adjacent4 8, spread4 2, all8 1 = 23 sets.

Pool: only the first chronological half of the kept trials (irp.trajectories.chronological_halves).

Seed scheme (approved 2026-12-17) -- paired and nested:
    key   = session name if it contains the monkey name, else "monkey/session"
    rng   = numpy default_rng(SeedSequence(entropy=[crc32(key), k]))   for seed k = 0, 1, 2
    per (session, k): each direction's pool trials are shuffled ONCE (directions 0..7 in order);
    a subset with r trials per direction takes the first r of that shuffle.
So 1 ⊂ 2 ⊂ 4 ⊂ 6 for the same (session, arrangement, rotation, k), and a direction gets the SAME
trials in every arrangement and rotation that calibrates it with seed k: arrangements and rotations
differ only in which directions are calibrated, never in trial luck.

Trial positions index the loaded Session (0 .. n_kept-1); trial_id is the original file trial index.
Subsets are saved once (save_subsets refuses to overwrite) and read back with load_subsets, which
checks the SHA-256 recorded in config.json.
"""

import hashlib
import json
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

from irp.data import N_DIRS
from irp.trajectories import chronological_halves

TRIALS_PER_DIR = (1, 2, 4, 6)
SEEDS = (0, 1, 2)
ARRANGEMENTS = {
    "adjacent2": (0, 1),
    "opposite2": (0, 4),
    "adjacent4": (0, 1, 2, 3),
    "spread4": (0, 2, 4, 6),
    "all8": tuple(range(N_DIRS)),
}
ARRANGEMENTS_BY_SIZE = {2: ("adjacent2", "opposite2"), 4: ("adjacent4", "spread4"), 8: ("all8",)}
SEED_SCHEME = ("per (session, k): one shuffle of each direction's calibration-pool trials with "
               "default_rng(SeedSequence([crc32(key), k])), key = session name if it contains the "
               "monkey else 'monkey/session'; first r trials taken; shared by all arrangements and "
               "rotations (paired), nested 1<2<4<6")
LIST_COLUMNS = ("calibrated", "omitted", "trial_pos", "trial_id")


def arrangement(kind, rotation=0) -> list:
    """Calibrated direction indices of one arrangement, rotated by `rotation` 45-deg steps."""
    return [(rotation + o) % N_DIRS for o in ARRANGEMENTS[kind]]


def omitted(calibrated) -> list:
    """Directions not in the calibrated set (ascending)."""
    return [k for k in range(N_DIRS) if k not in set(calibrated)]


def distinct_rotations(kind) -> list:
    """Rotations 0..7 that give different direction sets (the smallest rotation of each set)."""
    seen, out = set(), []
    for rot in range(N_DIRS):
        key = frozenset(arrangement(kind, rot))
        if key not in seen:
            seen.add(key)
            out.append(rot)
    return out


def seed_key(monkey, name) -> str:
    """Session key for seeding: the name if it already contains the monkey, else 'monkey/name'."""
    return name if monkey in name else f"{monkey}/{name}"


def session_rng(monkey, name, seed):
    """Random generator fixed by (monkey, session, seed k); independent of Python's hash seed."""
    key = zlib.crc32(seed_key(monkey, name).encode())
    return np.random.default_rng(np.random.SeedSequence([key, seed]))


def pool_orderings(monkey, name, direction, seed, max_r=max(TRIALS_PER_DIR)) -> dict:
    """{direction: first `max_r` calibration-pool positions, in the order fixed by (session, seed)}.

    Raises ValueError if a direction has fewer than max_r trials in the calibration pool."""
    direction = np.asarray(direction)
    pool, _ = chronological_halves(len(direction))
    rng = session_rng(monkey, name, seed)
    out = {}
    for k in range(N_DIRS):
        trials = pool[direction[pool] == k]
        if len(trials) < max_r:
            raise ValueError(f"{name}: direction {k} has {len(trials)} calibration-pool trials < {max_r}")
        out[k] = rng.permutation(trials)[:max_r]
    return out


def make_subsets(monkey, name, direction, trial_id=None, role="", seeds=SEEDS,
                 trials_per_dir=TRIALS_PER_DIR) -> list:
    """All calibration subsets of one session (one dict per subset; see module docstring).

    direction: (n_kept,) labels 0..7 of the kept trials in time order; trial_id: their original
    file indices (defaults to the positions)."""
    trial_id = np.arange(len(direction)) if trial_id is None else np.asarray(trial_id)
    out = []
    for seed in seeds:
        order = pool_orderings(monkey, name, direction, seed, max(trials_per_dir))
        for n_dirs, kinds in ARRANGEMENTS_BY_SIZE.items():
            for kind in kinds:
                for rot in distinct_rotations(kind):
                    cal = sorted(arrangement(kind, rot))
                    for r in trials_per_dir:
                        pos = np.sort(np.concatenate([order[k][:r] for k in cal]))
                        out.append(dict(monkey=monkey, session=name, role=role, cell=f"{r}x{n_dirs}",
                                        r=r, n_dirs=n_dirs, arrangement=kind, rotation=rot, seed=seed,
                                        calibrated=cal, omitted=omitted(cal), trial_pos=pos.tolist(),
                                        trial_id=trial_id[pos].tolist()))
    return out


def sha256(path) -> str:
    """SHA-256 hex digest of a file."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_subsets(rows, out_dir, config) -> str:
    """Write subsets.csv and config.json once; refuse to overwrite. Returns the SHA-256 of the CSV."""
    out_dir = Path(out_dir)
    csv_path, cfg_path = out_dir / "subsets.csv", out_dir / "config.json"
    for p in (csv_path, cfg_path):
        if p.exists():
            raise FileExistsError(f"{p} exists: calibration subsets are frozen and never regenerated")
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    for c in LIST_COLUMNS:
        df[c] = df[c].map(lambda v: " ".join(map(str, v)))
    df.to_csv(csv_path, index=False, lineterminator="\n")
    digest = sha256(csv_path)
    cfg = dict(config, n_rows=len(df), subsets_sha256=digest)
    cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return digest


def load_subsets(out_dir) -> pd.DataFrame:
    """Read frozen subsets; raises ValueError if subsets.csv does not match the recorded SHA-256."""
    out_dir = Path(out_dir)
    cfg = json.loads((out_dir / "config.json").read_text(encoding="utf-8"))
    digest = sha256(out_dir / "subsets.csv")
    if digest != cfg["subsets_sha256"]:
        raise ValueError(f"subsets.csv SHA-256 {digest} != recorded {cfg['subsets_sha256']}")
    df = pd.read_csv(out_dir / "subsets.csv", dtype={"role": str}, keep_default_na=False)
    for c in LIST_COLUMNS:
        df[c] = df[c].map(lambda s: [int(v) for v in str(s).split()])
    return df
