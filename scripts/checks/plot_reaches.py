"""CHECK: does the cursor go where the stored target label says?

Supports research-log entry "2026-12-08 — Reach sanity check (all 23 sessions)".
For each session it
  * prints meta info (monkey, date, knownProblems, ...),
  * plots cursor position from go cue to go cue + 1 s (one colour per stored direction),
  * plots mean speed over time per direction,
  * fits the 2x2 frame map (irp.data.fit_frame_map) and reports scale / rotation / flip,
  * runs the historical tgtDir label-shift test (tgtdir_shift.estimate_label_shift),
  * checks that curs_v is the time-derivative of curs_p.
All trial rules come from irp.data, so this check uses exactly the loader's logic.

Output: results/reach_check/<session>.png and summary.csv
Usage:
    python scripts/checks/plot_reaches.py              # all 23 sessions
    python scripts/checks/plot_reaches.py --mihili 2   # all Chewie + first 2 Mihili
"""
import argparse
import csv

import h5py
import matplotlib

matplotlib.use("Agg")  # save to file, no window
import matplotlib.pyplot as plt
import numpy as np

from irp import data
import tgtdir_shift
from irp.paths import load_paths

WINDOW_S = 1.0          # seconds after go cue (same as data.SEARCH_MS)
TARGET_DIST_CM = 8.0    # target distance from the centre (tgtCtr in the trial table)
COLORS = plt.cm.hsv(np.arange(data.N_DIRS) / data.N_DIRS)
ROW_TGT_CTR = 9         # trial_info_table row holding the target centre


def read_meta_and_targets(path):
    """meta fields, knownProblems (list of str) and target centres (n, 2) - plotting only."""
    with h5py.File(path, "r") as f:
        meta = {}
        for name, ds in f["xds/meta"].items():
            cls = ds.attrs.get("MATLAB_class", b"").decode()
            if cls == "char":
                meta[name] = data.to_str(ds)
            elif cls != "cell":
                v = np.array(ds).ravel()
                meta[name] = v[0] if v.size == 1 else v.tolist()
        problems = [data.to_str(f[r]) for r in f["xds/meta/knownProblems"][()].ravel(order="F")]
        table = f["xds/trial_info_table"]
        ctr = np.array([np.array(f[r]).ravel()[:2] for r in table[ROW_TGT_CTR, :]])
    ctr[np.abs(ctr) > 100] = np.nan        # some sessions hold garbage like -1e34
    return meta, [p.strip() for p in problems if p.strip()], ctr


def cut(t, x, go, n):
    """(trials, 2, n) segments of a (2, T) signal starting at each go cue."""
    return np.stack([x[:, s:s + n] for s in np.searchsorted(t, go)])


def describe_map(A, direction, disp):
    """Scale (relative to 8 cm targets), rotation (deg), mirror flag, naive hit rate."""
    det = np.linalg.det(A)
    flip = det < 0
    B = A @ np.diag([1, -1]) if flip else A          # undo a y-flip before reading the rotation
    rot = np.degrees(np.arctan2(B[1, 0] - B[0, 1], B[0, 0] + B[1, 1]))
    err = np.angle(np.exp(1j * (np.arctan2(disp[:, 1], disp[:, 0]) - direction * np.pi / 4)))
    hit = np.mean(np.abs(err) < np.pi / data.N_DIRS)  # raw angle within ±22.5° of the label
    return dict(scale=np.sqrt(abs(det)) / TARGET_DIST_CM, rotation_deg=rot, flip=flip, naive_hit_rate=hit)


def vel_matches_pos(b):
    """Compare curs_v with the numerical derivative of curs_p (corr, ratio of std)."""
    sl = slice(0, min(b["t"].size, 300_000))
    dpos = np.gradient(b["pos"][:, sl], b["dt"], axis=1)
    v = b["vel"][:, sl]
    corr = [np.corrcoef(dpos[i], v[i])[0, 1] for i in range(2)]
    ratio = [v[i].std() / dpos[i].std() for i in range(2)]
    return np.mean(corr), np.mean(ratio)


def plot_session(name, pos, speed, direction, tgt_ctr, disp, fit, best_shift, out_path):
    fig, ax = plt.subplots(1, 3, figsize=(16, 5))
    tt = np.arange(speed.shape[1]) * WINDOW_S / speed.shape[1]
    r = np.hypot(*disp.T).mean()             # draw ideal targets at the mean reach length
    for k in range(data.N_DIRS):
        m = direction == k
        if not m.any():
            continue
        c = COLORS[k]
        for p in pos[m]:
            ax[0].plot(p[0], p[1], color=c, lw=0.6, alpha=0.5)
            ax[1].plot(p[0] - p[0, 0], p[1] - p[1, 0], color=c, lw=0.6, alpha=0.5)
        ax[0].plot(*np.nanmedian(tgt_ctr[m], axis=0), "s", color=c, ms=10, mec="k")
        a = np.radians(45 * k)
        ax[1].plot(r * np.cos(a), r * np.sin(a), "s", color=c, ms=10, mec="k")
        ax[2].plot(tt, speed[m].mean(0), color=c, label=f"{45 * k}° (n={m.sum()})")

    ax[0].plot(*np.median(pos[:, :, 0], axis=0), "k+", ms=14, mew=2)
    ax[0].set_title("Raw cursor position (squares = tgtCtr from table)")
    ax[1].plot(0, 0, "k+", ms=14, mew=2)
    ax[1].set_title(f"Displacement from go-cue position\n(squares = target directions at mean reach {r:.2f})")
    for a in ax[:2]:
        a.set_aspect("equal")
        a.set_xlabel("x")
        a.set_ylabel("y")
    ax[2].set_title("Mean speed per direction")
    ax[2].set_xlabel("time after go cue (s)")
    ax[2].set_ylabel("speed (curs_v units)")
    ax[2].legend(fontsize=7)
    fig.suptitle(f"{name}   scale={fit['scale']:.2f}  rot={fit['rotation_deg']:+.0f}°  "
                 f"flip={fit['flip']}  R²={fit['r2']:.2f}  naive hit={fit['naive_hit_rate']:.0%}  "
                 f"(labels as stored; best label shift = {best_shift:+d})")
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mihili", type=int, default=11, help="number of Mihili sessions")
    args = ap.parse_args()

    paths = load_paths()
    root = paths["data_root"]
    out_dir = paths["results_root"] / "reach_check"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(root.rglob("Chewie_*.mat")) + sorted(root.rglob("Mihili_*.mat"))[:args.mihili]

    rows = []
    for path in files:
        name = path.stem
        b = data.read_behaviour(path)
        meta, problems, ctr = read_meta_and_targets(path)
        print("=" * 70, f"\n{name}")
        for k in ["monkey", "dateTime", "task", "array", "lab", "dataSource", "rawFileName",
                  "numTrials", "numReward", "hasKinematics", "hasBumps", "hasSorting", "duration"]:
            print(f"  {k:14s} {meta.get(k)}")
        print(f"  bin_width      {b['dt']}")
        print("  knownProblems:")
        for p in problems:
            print(f"    - {p}")

        _, base = data.base_trials(b)
        disp_all = data.reach_displacements(b["t"], b["pos"], b["go"])
        best_shift, shift_r2 = tgtdir_shift.estimate_label_shift(b["tdir"], disp_all, base)
        print("  R² by label shift:", {k: round(float(v), 2) for k, v in shift_r2.items()})

        # main fit and figure use the labels as stored (shift 0)
        direction = tgtdir_shift.shifted_labels(b["tdir"], 0)
        idx = np.where(base & (direction >= 0))[0]
        n = int(round(WINDOW_S / b["dt"]))
        idx = idx[np.searchsorted(b["t"], b["go"][idx]) + n <= b["t"].size]
        direction, disp = direction[idx], disp_all[idx]
        pos = cut(b["t"], b["pos"], b["go"][idx], n)
        speed = np.hypot(*cut(b["t"], b["vel"], b["go"][idx], n).transpose(1, 0, 2))
        A, r2 = data.fit_frame_map(direction, disp)
        fit = dict(describe_map(A, direction, disp), r2=r2)
        vcorr, vratio = vel_matches_pos(b)
        centre = np.median(pos[:, :, 0], axis=0)

        row = dict(session=name, n_trials=len(idx),
                   centre_x=centre[0], centre_y=centre[1],
                   mean_reach=np.hypot(*disp.T).mean(), peak_speed=speed.mean(0).max(),
                   scale=fit["scale"], rotation_deg=fit["rotation_deg"],
                   flip=bool(fit["flip"]), r2=fit["r2"], naive_hit_rate=fit["naive_hit_rate"],
                   best_shift=best_shift, r2_best_shift=shift_r2[best_shift],
                   vel_vs_dpos_corr=vcorr, vel_vs_dpos_ratio=vratio)
        row = {k: round(float(v), 3) if isinstance(v, (float, np.floating)) else v
               for k, v in row.items()}
        rows.append(row)
        print("  check:", {k: v for k, v in row.items() if k != "session"})
        plot_session(name, pos, speed, direction, ctr[idx], disp, fit, best_shift,
                     out_dir / f"{name}.png")

    with open(out_dir / "summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\nSaved {len(rows)} figures + summary.csv to {out_dir}")


if __name__ == "__main__":
    main()
