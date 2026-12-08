"""Historical label-shift test for tgtDir (trial_target_dir). Used only by the check scripts.

Supports research-log entries "2026-12-08 — Reach sanity check (all 23 sessions)" and
"2026-12-08 — Loader switched to tgtID labels".
Until 2026-12-08 the loader took labels from tgtDir and had to test a shift of −2..+2 trials
(Mihili 02-03, 02-18, 02-28 need +1). The loader now uses tgtID, which needs no shift; these
functions are kept so the checks can still show the tgtDir problems.
"""
import numpy as np

from irp import data

SHIFTS = range(-2, 3)


def shifted_labels(tdir, shift) -> np.ndarray:
    """Direction index of trial i taken from tdir[i + shift]; -1 if out of range or NaN."""
    n = len(tdir)
    src = np.arange(n) + shift
    ok = (src >= 0) & (src < n)
    lab = np.full(n, -1)
    lab[ok] = data.direction_index(tdir[src[ok]])
    return lab


def estimate_label_shift(tdir, disp, base) -> tuple:
    """Best shift in SHIFTS and the R² of every shift (reach-vs-label fit), using trials in `base`."""
    r2 = {}
    for s in SHIFTS:
        lab = shifted_labels(tdir, s)
        m = base & (lab >= 0) & np.isfinite(disp[:, 0])
        r2[s] = data.fit_frame_map(lab[m], disp[m])[1] if m.sum() >= 2 * data.N_DIRS else -np.inf
    best = max(r2, key=r2.get)
    return best, r2
