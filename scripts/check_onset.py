"""Movement onset: define it, check it on all sessions, and plot aligned trials.

Proposed definition (per rewarded, non-bump trial; speed = |curs_v| at 1 ms):
  1. peak  = time of maximum speed in [go cue, go cue + 1.0 s]   (task: reach within 1 s)
  2. onset = last time before the peak where speed < ONSET_FRAC * peak speed
  3. valid if  peak speed >= MIN_PEAK_FRAC * session median peak speed
           and go + 100 ms <= onset <= go + 700 ms
Relative thresholds make the rule unit-free (Chewie's cursor units differ from Mihili's).

Proposed window: [onset - 300 ms, onset + 700 ms] = 20 bins of 50 ms,
plus up to 3 past-only history bins (150 ms) before it. Windows must lie inside
[trial_start, trial_end] so they never cross trials.

Outputs (results/onset_check/): onset_stats.csv, onset_<session>.png for two example sessions
Usage:  python scripts/check_onset.py
"""
import csv

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from irp.paths import load_paths
from plot_reaches import to_str

ONSET_FRAC = 0.20
MIN_PEAK_FRAC = 0.30
SEARCH_S = 1.0
RT_MIN_S, RT_MAX_S = 0.10, 0.70
PRE_S, POST_S, BIN_S, HIST_BINS = 0.30, 0.70, 0.05, 3   # +500 ms cut off 16-69% of reaches
EXAMPLES = ("Chewie_20160927_001", "Mihili_20140203_001")   # the two source sessions


def read_trials(path):
    """Speed at 1 ms plus timing of rewarded, non-bump trials."""
    with h5py.File(path, "r") as f:
        x = f["xds"]
        t = x["time_frame"][0, :]
        speed = np.hypot(*x["curs_v"][()])
        res = to_str(x["trial_result"])
        go, st, en = (x[k][0, :] for k in ("trial_gocue_time", "trial_start_time", "trial_end_time"))
        bump = np.array([np.array(f[r]).ravel()[0] for r in x["trial_info_table"][10, :]])
    keep = np.array([c == "R" for c in res]) & np.isfinite(go) & np.isnan(bump)
    return t, speed, go[keep], st[keep], en[keep]


def find_onsets(t, speed, go, frac=ONSET_FRAC):
    """Return onset, peak, movement-end times (s) and peak speed per trial (NaN if not found)."""
    dt = t[1] - t[0]
    n = int(round(SEARCH_S / dt))
    out = np.full((len(go), 4), np.nan)
    for i, g in enumerate(go):
        s = np.searchsorted(t, g)
        seg = speed[s:s + n]
        if seg.size < n:
            continue
        p = int(np.argmax(seg))
        thr = frac * seg[p]
        below = np.where(seg[:p] < thr)[0]
        after = np.where(seg[p:] < thr)[0]
        if below.size == 0:
            continue
        on = below[-1] + 1
        end = p + after[0] if after.size else n - 1
        out[i] = t[s + on], t[s + p], t[s + end], seg[p]
    return out


def main():
    paths = load_paths()
    out_dir = paths["results_root"] / "onset_check"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(paths["data_root"].rglob("Chewie_*.mat")) + sorted(paths["data_root"].rglob("Mihili_*.mat"))

    rows = []
    for path in files:
        name = path.stem
        t, speed, go, st, en = read_trials(path)
        o = find_onsets(t, speed, go)
        onset, peak, mend, pk = o.T
        rt = onset - go
        valid = (np.isfinite(onset) & (pk >= MIN_PEAK_FRAC * np.nanmedian(pk))
                 & (rt >= RT_MIN_S) & (rt <= RT_MAX_S))
        w0 = onset - PRE_S - HIST_BINS * BIN_S
        w1 = onset + POST_S
        inside = valid & (w0 >= st) & (w1 <= en)
        covers = valid & (mend <= w1)
        # sensitivity of onset to the threshold fraction
        d10 = np.nanmedian((find_onsets(t, speed, go, 0.10)[:, 0] - onset)[valid]) * 1000
        d30 = np.nanmedian((find_onsets(t, speed, go, 0.30)[:, 0] - onset)[valid]) * 1000
        q = lambda v: np.nanpercentile(v[valid] * 1000, [25, 50, 75]).round().astype(int).tolist()
        row = dict(session=name, n_trials=len(go), valid_pct=round(100 * valid.mean(), 1),
                   rt_ms_q25_50_75=q(rt), onset_to_peak_ms=q(peak - onset), duration_ms=q(mend - onset),
                   window_inside_trial_pct=round(100 * inside.sum() / valid.sum(), 1),
                   reach_ends_in_window_pct=round(100 * covers.sum() / valid.sum(), 1),
                   onset_shift_10pct_ms=round(d10), onset_shift_30pct_ms=round(d30))
        rows.append(row)
        print(row)
        if name in EXAMPLES:
            plot_examples(name, t, speed, go, o, valid, out_dir / f"onset_{name}.png")

    with open(out_dir / "onset_stats.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\nSaved to {out_dir}")


def plot_examples(name, t, speed, go, o, valid, out_path, n_show=15):
    """Speed of a few trials aligned to go cue vs aligned to onset, plus RT histogram."""
    dt = t[1] - t[0]
    rng = np.random.default_rng(0)
    pick = rng.choice(np.where(valid)[0], size=min(n_show, valid.sum()), replace=False)
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.5))
    lag = np.arange(int(-0.6 / dt), int(1.0 / dt))
    for i in pick:
        for a, ref in ((ax[0], go[i]), (ax[1], o[i, 0])):
            s = np.searchsorted(t, ref)
            a.plot(lag * dt, speed[s + lag], color="0.3", lw=0.8, alpha=0.7)
        ax[0].axvline(o[i, 0] - go[i], color="tab:red", lw=0.5, alpha=0.5)
    ax[0].axvline(0, color="k", ls="--")
    ax[0].set_title("Aligned to go cue (red ticks = detected onset)")
    # window and history shading, 50 ms bin edges
    ax[1].axvspan(-PRE_S - HIST_BINS * BIN_S, -PRE_S, color="tab:orange", alpha=0.15, label="history (≤3 bins)")
    ax[1].axvspan(-PRE_S, POST_S, color="tab:blue", alpha=0.12, label=f"window ({round((PRE_S + POST_S) / BIN_S)} × 50 ms)")
    for e in np.arange(-PRE_S, POST_S + 1e-9, BIN_S):
        ax[1].axvline(e, color="tab:blue", lw=0.3, alpha=0.5)
    ax[1].axvline(0, color="k", ls="--")
    ax[1].set_title(f"Aligned to movement onset ({int(ONSET_FRAC * 100)}% of peak speed)")
    ax[1].legend(fontsize=8, loc="upper right")
    for a in ax[:2]:
        a.set_xlabel("time (s)")
        a.set_ylabel("cursor speed (curs_v units)")
    rt = (o[valid, 0] - go[valid]) * 1000
    ax[2].hist(rt, bins=30, color="0.5")
    ax[2].set_title(f"Reaction time, median {np.median(rt):.0f} ms (n={valid.sum()})")
    ax[2].set_xlabel("onset − go cue (ms)")
    fig.suptitle(name)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    main()
