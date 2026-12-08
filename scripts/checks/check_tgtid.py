"""CHECK: is tgtID a correct direction label, and does it fix the tgtDir label errors?

Supports research-log entries "2026-12-08 — Do TCLA's labels contain the first-of-block errors?"
and "2026-12-08 — Committed tgtID check".
For every rewarded, non-bump trial of all 23 sessions it compares three directions (0..7, 0 = 0°, CCW):
  tgtID   trial_info_table row 6, mapped with  dir = (2 - tgtID) mod 8   (irp.data.tgtid_direction;
          ID 0 = 90°, then clockwise) — the loader's label source since 2026-12-08
  tgtDir  trial_target_dir, with the historical label shift (tgtdir_shift; the old label source)
  reached the reach itself, mapped into the target frame (irp.data.frame_angles, fitted with tgtID labels)
and counts how many trials the old tgtDir loader dropped (mislabelled / no label) that tgtID labels correctly.
Trial rules and the mislabel flag come from irp.data; the tgtDir shift test from tgtdir_shift.

Output: results/tgtid_check/tgtid_check.csv (one row per session + TOTAL)
Usage:  python scripts/checks/check_tgtid.py
"""
import csv

import numpy as np

from irp import data
import tgtdir_shift
from irp.paths import load_paths


def check_session(path) -> dict:
    b = data.read_behaviour(path)
    _, base = data.base_trials(b)
    disp = data.reach_displacements(b["t"], b["pos"], b["go"])
    tid_dir = data.tgtid_direction(b["tgt_id"])

    # tgtID vs the reached direction (frame map fitted with tgtID labels, independent of tgtDir)
    idx = np.where(base & (tid_dir >= 0) & np.isfinite(disp[:, 0]))[0]
    ang = data.frame_angles(tid_dir[idx], disp[idx])
    err = np.degrees(np.angle(np.exp(1j * (ang - tid_dir[idx] * np.pi / 4))))
    disagree = idx[np.abs(err) > data.MISLABEL_DEG]

    # what the old tgtDir-based loader did (label shift + mislabel flag)
    shift, r2 = tgtdir_shift.estimate_label_shift(b["tdir"], disp, base)
    lab = tgtdir_shift.shifted_labels(b["tdir"], shift)
    j = np.where(base & (lab >= 0) & np.isfinite(disp[:, 0]))[0]
    flagged = set(j[data.flag_mislabelled(lab[j], disp[j])].tolist())
    no_label = [i for i in idx if lab[i] < 0]
    differ = set(idx[lab[idx] != tid_dir[idx]].tolist()) - set(no_label)
    # dropped trials whose tgtID label agrees with the reach = recovered by tgtID
    ok = set(idx.tolist()) - set(disagree.tolist())
    return dict(
        session=path.stem, tgtdir_label_shift=shift, tgtdir_shift_r2=round(r2[shift], 4),
        n_usable=len(idx), tgtid_nan=int((base & (tid_dir < 0)).sum()),
        tgtid_agrees_reach=len(idx) - len(disagree), tgtid_disagrees_reach=len(disagree),
        tgtid_disagree_trials=" ".join(map(str, disagree.tolist())) or "-",
        tgtdir_differs_from_tgtid=len(differ),
        loader_mislabelled=len(flagged), loader_no_label=len(no_label),
        recovered_mislabelled=len(flagged & ok), recovered_no_label=len(set(no_label) & ok),
        tgtdir_wrong_but_kept=len(differ - flagged),
    )


def main():
    paths = load_paths()
    out_dir = paths["results_root"] / "tgtid_check"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(paths["data_root"].rglob("Chewie_*.mat")) + sorted(paths["data_root"].rglob("Mihili_*.mat"))

    rows = []
    for path in files:
        r = check_session(path)
        rows.append(r)
        print(f"{r['session']:22s} shift {r['tgtdir_label_shift']:+d}  tgtID agrees {r['tgtid_agrees_reach']}/"
              f"{r['n_usable']}  loader drops: mislabelled {r['loader_mislabelled']}, no label "
              f"{r['loader_no_label']}  recovered {r['recovered_mislabelled']}+{r['recovered_no_label']}  "
              f"tgtDir wrong but kept {r['tgtdir_wrong_but_kept']}")
    total = {k: (sum(r[k] for r in rows) if isinstance(rows[0][k], int) else "") for k in rows[0]}
    total["session"] = "TOTAL"
    rows.append(total)
    print(f"\nTOTAL: tgtID agrees with the reach in {total['tgtid_agrees_reach']} / {total['n_usable']} trials; "
          f"tgtID NaN {total['tgtid_nan']}; recovered {total['recovered_mislabelled']} mislabelled + "
          f"{total['recovered_no_label']} no-label; tgtDir wrong but kept by loader {total['tgtdir_wrong_but_kept']}")

    with open(out_dir / "tgtid_check.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"Saved to {out_dir / 'tgtid_check.csv'}")


if __name__ == "__main__":
    main()
