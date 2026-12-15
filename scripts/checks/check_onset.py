"""CHECK: is the movement-onset rule reliable, and does the window hold the whole reach?

Supports research-log entry "2026-12-08 — Direction units, channels, block-of-8 cause,
movement onset" (onset part) and CLAUDE.md decision 6.
Uses the loader's own rules from irp.data:
  onset  = data.find_movement (last point before peak speed below 20 % of the peak)
  valid  = data.valid_onsets  (peak >= 30 % of session median, onset 100-700 ms after go)
  window = [onset - data.PRE_MS, onset + data.POST_MS] in data.BIN_MS bins, + data.HIST_BINS history
Per session it reports reaction times, onset sensitivity to a 10 % / 30 % threshold, whether
the window (with history) stays inside the trial and whether the reach ends inside it.

Output: results/onset_check/onset_stats.csv, onset_<session>.png for the two source sessions
Usage:  python scripts/checks/check_onset.py
"""
import csv

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from irp import data, sessions
from irp.paths import load_paths

PRE_S, POST_S, BIN_S = data.PRE_MS / 1000, data.POST_MS / 1000, data.BIN_MS / 1000
EXAMPLES = (sessions.source("Chewie"), sessions.source("Mihili"))   # the two source sessions


def quartiles_ms(v, valid):
    """25th / 50th / 75th percentile of v (s) over valid trials, in whole ms."""
    return np.nanpercentile(v[valid] * 1000, [25, 50, 75]).round().astype(int).tolist()


def main():
    paths = load_paths()
    out_dir = paths["results_root"] / "onset_check"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(paths["data_root"].rglob("Chewie_*.mat")) + sorted(paths["data_root"].rglob("Mihili_*.mat"))

    rows = []
    for path in files:
        name = path.stem
        b = data.read_behaviour(path)
        _, base = data.base_trials(b)
        t, vel = b["t"], b["vel"]
        go, st, en = b["go"][base], b["start"][base], b["end"][base]
        m = data.find_movement(t, vel, go)
        onset = m["onset"]
        valid = data.valid_onsets(onset, m["peak"], go, np.ones(len(go), bool))
        w0 = onset - PRE_S - data.HIST_BINS * BIN_S
        w1 = onset + POST_S
        inside = valid & (w0 >= st) & (w1 <= en)
        covers = valid & (m["end"] <= w1)
        # sensitivity of onset to the threshold fraction
        d10 = np.nanmedian((data.find_onsets(t, vel, go, 0.10)[0] - onset)[valid]) * 1000
        d30 = np.nanmedian((data.find_onsets(t, vel, go, 0.30)[0] - onset)[valid]) * 1000

        row = dict(session=name, n_trials=len(go), valid_pct=round(100 * valid.mean(), 1),
                   rt_ms_q25_50_75=quartiles_ms(onset - go, valid),
                   onset_to_peak_ms=quartiles_ms(m["peak_time"] - onset, valid),
                   duration_ms=quartiles_ms(m["end"] - onset, valid),
                   window_inside_trial_pct=round(100 * inside.sum() / valid.sum(), 1),
                   reach_ends_in_window_pct=round(100 * covers.sum() / valid.sum(), 1),
                   onset_shift_10pct_ms=round(d10), onset_shift_30pct_ms=round(d30))
        rows.append(row)
        print(row)
        if name in EXAMPLES:
            plot_examples(name, t, np.hypot(*vel), go, onset, valid, out_dir / f"onset_{name}.png")

    with open(out_dir / "onset_stats.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\nSaved to {out_dir}")


def plot_examples(name, t, speed, go, onset, valid, out_path, n_show=15):
    """Speed of a few trials aligned to go cue vs aligned to onset, plus RT histogram."""
    dt = t[1] - t[0]
    rng = np.random.default_rng(0)
    pick = rng.choice(np.where(valid)[0], size=min(n_show, valid.sum()), replace=False)
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.5))
    lag = np.arange(int(-0.6 / dt), int(1.0 / dt))
    for i in pick:
        for a, ref in ((ax[0], go[i]), (ax[1], onset[i])):
            s = np.searchsorted(t, ref)
            a.plot(lag * dt, speed[s + lag], color="0.3", lw=0.8, alpha=0.7)
        ax[0].axvline(onset[i] - go[i], color="tab:red", lw=0.5, alpha=0.5)
    ax[0].axvline(0, color="k", ls="--")
    ax[0].set_title("Aligned to go cue (red ticks = detected onset)")
    # window and history shading, 50 ms bin edges
    ax[1].axvspan(-PRE_S - data.HIST_BINS * BIN_S, -PRE_S, color="tab:orange", alpha=0.15,
                  label=f"history (≤{data.HIST_BINS} bins)")
    ax[1].axvspan(-PRE_S, POST_S, color="tab:blue", alpha=0.12,
                  label=f"window ({round((PRE_S + POST_S) / BIN_S)} × {data.BIN_MS} ms)")
    for e in np.arange(-PRE_S, POST_S + 1e-9, BIN_S):
        ax[1].axvline(e, color="tab:blue", lw=0.3, alpha=0.5)
    ax[1].axvline(0, color="k", ls="--")
    ax[1].set_title(f"Aligned to movement onset ({int(data.ONSET_FRAC * 100)}% of peak speed)")
    ax[1].legend(fontsize=8, loc="upper right")
    for a in ax[:2]:
        a.set_xlabel("time (s)")
        a.set_ylabel("cursor speed (curs_v units)")
    rt = (onset[valid] - go[valid]) * 1000
    ax[2].hist(rt, bins=30, color="0.5")
    ax[2].set_title(f"Reaction time, median {np.median(rt):.0f} ms (n={valid.sum()})")
    ax[2].set_xlabel("onset − go cue (ms)")
    fig.suptitle(name)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    main()
