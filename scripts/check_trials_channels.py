"""Three data checks over all sessions, before writing the loader.

1. Target direction units: radians or degrees?
2. Channels: which electrodes (unit_names) are present in which session?
3. Block-of-8 hypothesis: are targets block-randomised in runs of 8 trials,
   and is the ~11% of mislabelled trials one fixed slot per block?

The "actual" direction of a rewarded trial is taken from the reach itself:
displacement after the go cue, mapped back to the target frame with the 2x2
map fitted per session (this handles Chewie's mirrored, scaled frame).

Outputs (results/trial_channel_check/): channels.csv, blocks.csv
Usage:  python scripts/check_trials_channels.py
"""
import csv
from collections import Counter

import h5py
import numpy as np

from irp.paths import load_paths
from plot_reaches import endpoints, fit_map, to_str

N_DIRS = 8
LABEL_SHIFT = {"Mihili_20140203_001": 1, "Mihili_20140218_001": 1, "Mihili_20140228_001": 1}


def read_session(path):
    """Read the few fields these checks need."""
    with h5py.File(path, "r") as f:
        x = f["xds"]
        names = [to_str(f[r]) for r in x["unit_names"][()].ravel()]
        n_cols = x["spike_counts"].shape[0]
        d = dict(
            names=names, n_cols=n_cols,
            t=x["time_frame"][0, :], pos=x["curs_p"][()],
            result=to_str(x["trial_result"]),
            go=x["trial_gocue_time"][0, :], tdir=x["trial_target_dir"][0, :],
        )
    return d


def actual_directions(d, shift):
    """Direction (0..7) each rewarded trial actually reached, NaN otherwise.
    Also returns the stored label (0..7 or NaN) after applying the label shift."""
    n = len(d["result"])
    lab = np.full(n, np.nan)
    src = np.arange(n) + shift
    ok = (src >= 0) & (src < n)
    lab[ok] = np.round(d["tdir"][src[ok]] / (2 * np.pi / N_DIRS)) % N_DIRS   # NaN stays NaN

    rew = np.array([c == "R" for c in d["result"]]) & np.isfinite(d["go"]) & np.isfinite(lab)
    idx = np.where(rew)[0]
    starts = np.searchsorted(d["t"], d["go"][idx])
    pos = np.stack([d["pos"][:, s:s + 1000] for s in starts])
    disp = endpoints(pos)
    labels = lab[idx].astype(int)
    good = np.ones(len(idx), bool)
    for _ in range(2):                      # fit on all, then refit on agreeing trials
        A = fit_map(labels[good], disp[good])["A"]
        mapped = disp @ np.linalg.inv(A).T
        ang = np.arctan2(mapped[:, 1], mapped[:, 0])
        err = np.angle(np.exp(1j * (ang - labels * 2 * np.pi / N_DIRS)))
        good = np.abs(err) < 1.5 * np.pi / N_DIRS
    act = np.full(n, np.nan)
    act[idx] = np.round(ang / (2 * np.pi / N_DIRS)) % N_DIRS
    return lab, act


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
        d = read_session(path)
        names_by_session[name] = d["names"]

        # ---- 1. direction units
        td = d["tdir"][np.isfinite(d["tdir"])]
        deg = np.degrees(td)
        off = np.abs(deg - 45 * np.round(deg / 45)).max()
        classes = sorted(set((45 * np.round(deg / 45) % 360).astype(int).tolist()))
        print(f"{name:22s} {td.min():8.4f} {td.max():8.4f} {len(np.unique(np.round(td, 3))):6d}  "
              f"{d['n_cols']:4d}  {len(d['names'])}   max off-45° {off:.2f}°  classes {classes}")

        # ---- 3. block-of-8
        shift = LABEL_SHIFT.get(name, 0)
        lab, act = actual_directions(d, shift)
        lab_perm = [block_stats(lab, p)[0] for p in range(8)]
        act_perm = [block_stats(act, p)[0] for p in range(8)]
        # block start (phase) chosen on the actual reach sequence; labels break ties
        p_best = int(np.argmax(np.array(act_perm) + 1e-3 * np.array(lab_perm)))
        bad = np.where(np.isfinite(act) & (act != lab))[0]
        slot = Counter(((bad - p_best) % 8).tolist())
        # does a bad trial reach the direction that is missing from its block's labels?
        fills_gap, dup_label = 0, 0
        for i in bad:
            b0 = p_best + 8 * ((i - p_best) // 8)
            blk = lab[b0:b0 + 8]
            others = [v for j, v in enumerate(blk) if b0 + j != i and np.isfinite(v)]
            missing = set(range(N_DIRS)) - set(others)
            fills_gap += act[i] in missing
            dup_label += lab[i] in others
        row = dict(session=name, label_shift=shift,
                   blocks_labels_perm=round(lab_perm[p_best], 3), best_phase=p_best,
                   blocks_actual_perm=round(act_perm[p_best], 3),
                   n_bad=len(bad), bad_slot=dict(slot),
                   bad_label_duplicates_block=dup_label, bad_reach_fills_block_gap=fills_gap)
        block_rows.append(row)

    # ---- 2. channels
    print("\nChannels (electrodes missing relative to the union for that monkey):")
    ch_rows = []
    for monkey in ("Chewie", "Mihili"):
        sess = {k: v for k, v in names_by_session.items() if k.startswith(monkey)}
        union = sorted(set().union(*sess.values()), key=lambda s: int("".join(c for c in s if c.isdigit()) or 0))
        common = set.intersection(*(set(v) for v in sess.values()))
        print(f"  {monkey}: union {len(union)}, present in all sessions {len(common)}")
        for k, v in sess.items():
            missing = [u for u in union if u not in v]
            dups = [u for u, c in Counter(v).items() if c > 1]
            print(f"    {k}: {len(v)} names, missing {missing or '-'}{'  DUPLICATES ' + str(dups) if dups else ''}")
            ch_rows.append(dict(session=k, n_names=len(v), missing=" ".join(missing),
                                first_names=" ".join(v[:5])))
        not_common = [u for u in union if u not in common]
        print(f"    not in every session: {not_common or '-'}")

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
