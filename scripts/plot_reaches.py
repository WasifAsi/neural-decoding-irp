"""Sanity-check the cursor signal: do rewarded reaches fan out towards their targets?

For each session this script
  * prints meta info (monkey, date, knownProblems, ...),
  * plots cursor position from go cue to go cue + 1 s (one colour per direction),
  * plots mean speed over time per direction,
  * fits a 2x2 map  displacement ~= A @ ideal_target  to measure scale / rotation / flip,
  * checks that curs_v is the time-derivative of curs_p.

Figures and summary.csv go to results/reach_check/.

Usage:
    python scripts/plot_reaches.py              # all Chewie + first 2 Mihili sessions
    python scripts/plot_reaches.py --mihili 11  # more Mihili sessions
"""
import argparse
import csv

import h5py
import matplotlib

matplotlib.use("Agg")  # save to file, no window
import matplotlib.pyplot as plt
import numpy as np

from irp.paths import load_paths

WINDOW_S = 1.0          # seconds after go cue
TARGET_DIST_CM = 8.0    # from tgtCtr in the trial table
N_DIRS = 8
COLORS = plt.cm.hsv(np.arange(N_DIRS) / N_DIRS)


# ---------- reading helpers ----------
def to_str(ds):
    """MATLAB char array (uint16 codes) -> Python str. Empty / non-char -> repr text."""
    if ds.attrs.get("MATLAB_empty", 0):
        return ""
    arr = np.array(ds).ravel()
    if arr.dtype.kind in "iu":
        return "".join(chr(c) for c in arr)
    cls = ds.attrs.get("MATLAB_class", b"?")
    return f"<{cls.decode() if isinstance(cls, bytes) else cls}: {arr.tolist()}>"


def read_meta(f):
    """Return meta fields as {name: str/number}, and knownProblems as a list of str."""
    meta = {}
    for name, ds in f["xds/meta"].items():
        cls = ds.attrs.get("MATLAB_class", b"").decode()
        if cls == "char":
            meta[name] = to_str(ds)
        elif cls == "cell":
            continue
        else:
            v = np.array(ds).ravel()
            meta[name] = v[0] if v.size == 1 else v.tolist()
    problems = [to_str(f[r]) for r in f["xds/meta/knownProblems"][()].ravel(order="F")]
    return meta, [p.strip() for p in problems if p.strip()]


def load_reaches(path):
    """Load cursor signals and the rewarded, non-bump trials of one session."""
    with h5py.File(path, "r") as f:
        x = f["xds"]
        meta, problems = read_meta(f)
        t = x["time_frame"][0, :]
        pos = x["curs_p"][()]          # (2, T)
        vel = x["curs_v"][()]          # (2, T)
        result = to_str(x["trial_result"])
        go = x["trial_gocue_time"][0, :]
        tdir = x["trial_target_dir"][0, :]
        table = x["trial_info_table"]
        bump_t = np.array([np.array(f[r]).ravel()[0] for r in table[10, :]])
        tgt_ctr = np.array([np.array(f[r]).ravel()[:2] for r in table[9, :]])
        bin_w = float(x["bin_width"][0, 0])
    tgt_ctr[np.abs(tgt_ctr) > 100] = np.nan   # some sessions hold garbage like -1e34

    base = np.array([c == "R" for c in result]) & np.isfinite(go) & np.isnan(bump_t)
    return dict(meta=meta, problems=problems, t=t, pos=pos, vel=vel, bin_w=bin_w,
                go_all=go, tdir_all=tdir, ctr_all=tgt_ctr, base=base)


def select_trials(d, shift=0):
    """Pick rewarded non-bump trials; label trial i with the target of trial i+shift."""
    n = d["base"].size
    src = np.arange(n) + shift
    ok = d["base"] & (src >= 0) & (src < n)
    src = np.where(ok, src, 0)
    tdir = d["tdir_all"][src]
    ok &= np.isfinite(tdir)
    dir_idx = np.round(np.nan_to_num(tdir) / (2 * np.pi / N_DIRS)).astype(int) % N_DIRS
    return dict(d, go=d["go_all"][ok], dir_idx=dir_idx[ok], tgt_ctr=d["ctr_all"][src[ok]])


# ---------- analysis helpers ----------
def cut_trials(d):
    """Cut pos / speed from go cue to go cue + WINDOW_S for every kept trial."""
    n = int(round(WINDOW_S / d["bin_w"]))
    starts = np.searchsorted(d["t"], d["go"])
    ok = starts + n <= d["t"].size
    pos = np.stack([d["pos"][:, s:s + n] for s in starts[ok]])            # (trials, 2, n)
    speed = np.stack([np.hypot(*d["vel"][:, s:s + n]) for s in starts[ok]])  # (trials, n)
    return pos, speed, d["dir_idx"][ok], d["tgt_ctr"][ok]


def endpoints(pos):
    """Displacement at the point of max distance from the go-cue position (before any return)."""
    rel = pos - pos[:, :, :1]
    far = np.argmax(np.hypot(rel[:, 0], rel[:, 1]), axis=1)
    return rel[np.arange(len(far)), :, far]


def fit_map(dir_idx, disp):
    """Least-squares 2x2 map A with disp ~= A @ ideal_target. Returns summary numbers."""
    ang = dir_idx * 2 * np.pi / N_DIRS
    ideal = TARGET_DIST_CM * np.column_stack([np.cos(ang), np.sin(ang)])   # (trials, 2)
    A_T, *_ = np.linalg.lstsq(ideal, disp, rcond=None)
    A = A_T.T
    pred = ideal @ A_T
    r2 = 1 - ((disp - pred) ** 2).sum() / ((disp - disp.mean(0)) ** 2).sum()
    det = np.linalg.det(A)
    flip = det < 0
    B = A @ np.diag([1, -1]) if flip else A   # undo a y-flip before reading the rotation
    rot = np.degrees(np.arctan2(B[1, 0] - B[0, 1], B[0, 0] + B[1, 1]))
    disp_ang = np.arctan2(disp[:, 1], disp[:, 0])
    err = np.angle(np.exp(1j * (disp_ang - ang)))
    hit = np.mean(np.abs(err) < np.pi / N_DIRS)   # naive: within +-22.5 deg of target
    return dict(A=A, scale=np.sqrt(abs(det)), rotation_deg=rot, flip=flip, r2=r2,
                naive_hit_rate=hit)


def vel_matches_pos(d):
    """Compare curs_v with the numerical derivative of curs_p (corr, ratio of std)."""
    sl = slice(0, min(d["t"].size, 300_000))
    dpos = np.gradient(d["pos"][:, sl], d["bin_w"], axis=1)
    v = d["vel"][:, sl]
    corr = [np.corrcoef(dpos[i], v[i])[0, 1] for i in range(2)]
    ratio = [v[i].std() / dpos[i].std() for i in range(2)]
    return np.mean(corr), np.mean(ratio)


# ---------- plotting ----------
def plot_session(name, pos, speed, dir_idx, tgt_ctr, centre, fit, best_shift, out_path):
    fig, ax = plt.subplots(1, 3, figsize=(16, 5))
    tt = np.arange(speed.shape[1]) * WINDOW_S / speed.shape[1]
    r = np.hypot(*endpoints(pos).T).mean()   # draw ideal targets at the mean reach length
    for k in range(N_DIRS):
        m = dir_idx == k
        if not m.any():
            continue
        c = COLORS[k]
        lbl = f"{45 * k}°"
        for p in pos[m]:
            ax[0].plot(p[0], p[1], color=c, lw=0.6, alpha=0.5)
            ax[1].plot(p[0] - p[0, 0], p[1] - p[1, 0], color=c, lw=0.6, alpha=0.5)
        tc = np.nanmedian(tgt_ctr[m], axis=0)
        ax[0].plot(*tc, "s", color=c, ms=10, mec="k")
        a = np.radians(45 * k)
        ax[1].plot(r * np.cos(a), r * np.sin(a), "s", color=c, ms=10, mec="k")
        ax[2].plot(tt, speed[m].mean(0), color=c, label=f"{lbl} (n={m.sum()})")

    ax[0].plot(*centre, "k+", ms=14, mew=2)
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


# ---------- main ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mihili", type=int, default=2, help="number of Mihili sessions")
    args = ap.parse_args()

    paths = load_paths()
    root = paths["data_root"]
    out_dir = paths["results_root"] / "reach_check"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(root.rglob("Chewie_*.mat")) + sorted(root.rglob("Mihili_*.mat"))[:args.mihili]

    rows = []
    for path in files:
        name = path.stem
        d = load_reaches(path)
        print("=" * 70, f"\n{name}")
        m = d["meta"]
        for k in ["monkey", "dateTime", "task", "array", "lab", "dataSource", "rawFileName",
                  "numTrials", "numReward", "hasKinematics", "hasBumps", "hasSorting", "duration"]:
            print(f"  {k:14s} {m.get(k)}")
        print(f"  bin_width      {d['bin_w']}")
        print("  knownProblems:")
        for p in d["problems"]:
            print(f"    - {p}")

        # label-shift test: which offset between reach and target label fits best?
        shift_r2 = {}
        for shift in range(-2, 3):
            pos_s, _, dir_s, _ = cut_trials(select_trials(d, shift))
            shift_r2[shift] = fit_map(dir_s, endpoints(pos_s))["r2"]
        best_shift = max(shift_r2, key=shift_r2.get)
        print("  R² by label shift:", {k: round(float(v), 2) for k, v in shift_r2.items()})

        # main fit and figure use the labels as stored (shift 0)
        pos, speed, dir_idx, tgt_ctr = cut_trials(select_trials(d, 0))
        centre = np.median(pos[:, :, 0], axis=0)
        disp = endpoints(pos)
        fit = fit_map(dir_idx, disp)
        vcorr, vratio = vel_matches_pos(d)

        row = dict(session=name, n_trials=len(dir_idx),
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
        print("  A =", np.round(fit["A"], 3).tolist())
        plot_session(name, pos, speed, dir_idx, tgt_ctr, centre, fit, best_shift,
                     out_dir / f"{name}.png")

    with open(out_dir / "summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\nSaved {len(rows)} figures + summary.csv to {out_dir}")


if __name__ == "__main__":
    main()
