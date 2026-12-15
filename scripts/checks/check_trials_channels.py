"""CHECK: direction units, electrodes per session, and the block-of-8 cause of wrong labels.

Supports research-log entry "2026-12-08 — Direction units, channels, block-of-8 cause,
movement onset" and CLAUDE.md decisions 3, 4 and 5.
  1. Target direction units: radians or degrees? Do they round to exactly 8 classes?
  2. Channels: which electrodes (unit_names) are present in which session?
  3. Block-of-8: do the directions actually reached form a permutation of all 8 in every
     block of 8 trials, and are the mislabelled trials one fixed slot per block?
Trial rules, label shift, mislabel flag and the reach direction in the target frame all come
from irp.data (base_trials, flag_mislabelled, frame_angles) and tgtdir_shift, so the
mislabelled trials here are exactly the ones the loader drops.

Output: results/trial_channel_check/channels.csv, blocks.csv
Usage:  python scripts/checks/check_trials_channels.py
"""
import csv
from collections import Counter

import h5py
import numpy as np

from irp import data
import tgtdir_shift
from irp.paths import load_paths


def reach_and_label(path):
    """Stored label (after the estimated shift) and reached direction per trial (NaN if none),
    the mislabel mask, the label shift and the raw tdir values."""
    b = data.read_behaviour(path)
    n = len(b["result"])
    _, base = data.base_trials(b)
    disp = data.reach_displacements(b["t"], b["pos"], b["go"])
    shift, _ = tgtdir_shift.estimate_label_shift(b["tdir"], disp, base)
    lab_i = tgtdir_shift.shifted_labels(b["tdir"], shift)
    idx = np.where(base & (lab_i >= 0) & np.isfinite(disp[:, 0]))[0]

    lab = np.where(lab_i >= 0, lab_i, np.nan).astype(float)
    act = np.full(n, np.nan)
    ang = data.frame_angles(lab_i[idx], disp[idx])
    act[idx] = np.round(ang / (2 * np.pi / data.N_DIRS)) % data.N_DIRS
    bad = np.zeros(n, bool)
    bad[idx] = data.flag_mislabelled(lab_i[idx], disp[idx])
    return lab, act, bad, shift, b["tdir"]


def block_stats(seq, phase):
    """Split seq into blocks of 8 starting at `phase`; fraction of blocks with
    no repeated direction among their non-NaN entries (only blocks with >= 6 entries)."""
    ok, total = 0, 0
    for b in range(phase, len(seq) - 7, 8):
        v = seq[b:b + 8]
        v = v[np.isfinite(v)]
        if len(v) >= 6:
            total += 1
            ok += len(set(v.tolist())) == len(v)
    return ok / max(total, 1), total


def main():
    paths = load_paths()
    out_dir = paths["results_root"] / "trial_channel_check"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(paths["data_root"].rglob("Chewie_*.mat")) + sorted(paths["data_root"].rglob("Mihili_*.mat"))

    names_by_session, block_rows = {}, []
    print(f"{'session':22s} {'dir min':>8s} {'dir max':>8s} {'n uniq':>6s}  cols  names")
    for path in files:
        name = path.stem
        names = data.read_unit_names(path)
        with h5py.File(path, "r") as f:
            n_cols = f["xds/spike_counts"].shape[0]
        names_by_session[name] = names
        lab, act, bad_mask, shift, tdir = reach_and_label(path)

        # ---- 1. direction units
        td = tdir[np.isfinite(tdir)]
        deg = np.degrees(td)
        off = np.abs(deg - 45 * np.round(deg / 45)).max()
        classes = sorted(set((45 * np.round(deg / 45) % 360).astype(int).tolist()))
        print(f"{name:22s} {td.min():8.4f} {td.max():8.4f} {len(np.unique(np.round(td, 3))):6d}  "
              f"{n_cols:4d}  {len(names)}   max off-45° {off:.2f}°  classes {classes}")

        # ---- 3. block-of-8
        lab_perm = [block_stats(lab, p)[0] for p in range(8)]
        act_perm = [block_stats(act, p)[0] for p in range(8)]
        # block start (phase) chosen on the actual reach sequence; labels break ties
        p_best = int(np.argmax(np.array(act_perm) + 1e-3 * np.array(lab_perm)))
        bad = np.where(bad_mask)[0]
        slot = Counter(((bad - p_best) % 8).tolist())
        # does a bad trial reach the direction that is missing from its block's labels?
        fills_gap, dup_label = 0, 0
        for i in bad:
            b0 = p_best + 8 * ((i - p_best) // 8)
            blk = lab[b0:b0 + 8]
            others = [v for j, v in enumerate(blk) if b0 + j != i and np.isfinite(v)]
            missing = set(range(data.N_DIRS)) - set(others)
            fills_gap += act[i] in missing
            dup_label += lab[i] in others
        block_rows.append(dict(session=name, label_shift=shift,
                               blocks_labels_perm=round(lab_perm[p_best], 3), best_phase=p_best,
                               blocks_actual_perm=round(act_perm[p_best], 3),
                               n_bad=len(bad), bad_slot=dict(slot),
                               bad_label_duplicates_block=dup_label, bad_reach_fills_block_gap=fills_gap))

    # ---- 2. channels
    print("\nChannels (electrodes missing relative to the union for that monkey):")
    ch_rows = []
    for monkey in ("Chewie", "Mihili"):
        sess = {k: v for k, v in names_by_session.items() if k.startswith(monkey)}
        union = sorted(set().union(*sess.values()), key=data.electrode_number)
        common = data.common_channels([p for p in files if p.stem.startswith(monkey)])
        print(f"  {monkey}: union {len(union)}, present in all sessions {len(common)}")
        for k, v in sess.items():
            missing = [u for u in union if u not in v]
            dups = [u for u, c in Counter(v).items() if c > 1]
            print(f"    {k}: {len(v)} names, missing {missing or '-'}{'  DUPLICATES ' + str(dups) if dups else ''}")
            ch_rows.append(dict(session=k, n_names=len(v), missing=" ".join(missing),
                                first_names=" ".join(v[:5])))
        print(f"    not in every session: {[u for u in union if u not in common] or '-'}")

    print("\nBlock-of-8 check (fraction of 8-trial blocks with no repeated direction):")
    for r in block_rows:
        print("  ", r)

    for fname, rows in (("channels.csv", ch_rows), ("blocks.csv", block_rows)):
        with open(out_dir / fname, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"\nSaved to {out_dir}")


if __name__ == "__main__":
    main()
