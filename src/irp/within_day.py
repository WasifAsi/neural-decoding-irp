"""Within-day drift: blocks of trials, offset change, staleness of an offset calibration, behaviour.
Decision rule: research log 2026-12-19, "Within-day drift: decision rule" (written before computing).

Shapes: S (n, W, C) sqrt counts in the window (history bins removed), channels = decoder's kept channels;
move (W,) bool movement bins; direction (n,) 0..7.
"""
import numpy as np

from irp import adapters as ad, model

N_BLOCKS = 4
DRIFT_RATIO = 0.5          # verdict 1: ‖b4 − b1‖ >= 0.5 ‖b1 − source‖
KEPT_FRACTION = 0.5        # verdict 2: stale if gain kept at block 4 < 0.5 of the oracle gain
MIN_ORACLE = 0.02          # oracle R² gain below this: "no offset to correct"
MIN_DAYS = 3               # of 5 development days
SPEED_FRAC = 0.2           # duration ends when speed < 20% of the trial's peak


def blocks(n, n_blocks=N_BLOCKS) -> list:
    """Contiguous chronological blocks of trial positions (sizes differ by <= 1)."""
    return np.array_split(np.arange(n), n_blocks)


def shared_directions(direction, block_list, source_direction) -> list:
    """Directions present in every block and on the source day."""
    sets = [set(direction[b].tolist()) for b in block_list] + [set(np.asarray(source_direction).tolist())]
    return sorted(set.intersection(*sets))


def balanced_mean(S, direction, move, dirs) -> np.ndarray:
    """(C,) movement-bin mean per trial, averaged within each direction, then over dirs (equal weight)."""
    per_trial = S[:, move].mean(1)
    return np.stack([per_trial[direction == d].mean(0) for d in dirs]).mean(0)


def drift_norms(m_src, m_b1, m_b4) -> dict:
    """Within-day ‖b4 − b1‖, across-day ‖b1 − source‖ and their ratio."""
    within, across = float(np.linalg.norm(m_b4 - m_b1)), float(np.linalg.norm(m_b1 - m_src))
    return dict(within=within, across=across, ratio=within / across if across > 0 else np.inf)


def noise_floor(S, direction, move, dirs) -> float:
    """‖mean(half A) − mean(half B)‖ / √2 within one block, halves = alternate trials within each direction
    (sampling noise expected for a difference of two block means)."""
    rank = np.zeros(len(direction), int)
    for d in np.unique(direction):
        rank[direction == d] = np.arange((direction == d).sum())
    a, b = rank % 2 == 0, rank % 2 == 1
    ok = [d for d in dirs if (direction[a] == d).any() and (direction[b] == d).any()]
    diff = balanced_mean(S[a], direction[a], move, ok) - balanced_mean(S[b], direction[b], move, ok)
    return float(np.linalg.norm(diff) / np.sqrt(2))


def corr_ci(x, y) -> dict:
    """Pearson r with a 95% CI by Fisher z."""
    r = float(np.corrcoef(x, y)[0, 1])
    z, se = np.arctanh(np.clip(r, -0.999999, 0.999999)), 1 / np.sqrt(len(x) - 3)
    return dict(r=r, lo=float(np.tanh(z - 1.96 * se)), hi=float(np.tanh(z + 1.96 * se)))


def staleness(dec, X, V, direction, n_hist, block_list, source) -> list:
    """Per block b: R² of none, offset fitted on block 1 (fixed), offset fitted on block b (oracle).
    X (n, H + W, C) counts with channels in the decoder's order."""
    fixed = ad.make("offset", dec).fit(X[block_list[0]], direction[block_list[0]], n_hist, source)
    rows = []
    for b, idx in enumerate(block_list, start=1):
        oracle = ad.make("offset", dec).fit(X[idx], direction[idx], n_hist, source)
        r_none = model.r2(V[idx], dec.predict(X[idx]))
        r_fix = model.r2(V[idx], fixed.predict(X[idx], n_hist))
        r_orc = model.r2(V[idx], oracle.predict(X[idx], n_hist))
        rows.append(dict(block=b, n=len(idx), r2_none=r_none, r2_fixed=r_fix, r2_oracle=r_orc,
                         gain_fixed=r_fix - r_none, gain_oracle=r_orc - r_none))
    return rows


def stale_status(gain_fixed, gain_oracle) -> tuple:
    """(status, kept fraction) at block 4: 'stale', 'not stale' or 'no offset to correct'."""
    if gain_oracle < MIN_ORACLE:
        return "no offset to correct", np.nan
    kept = gain_fixed / gain_oracle
    return ("stale" if kept < KEPT_FRACTION else "not stale"), float(kept)


def behaviour(s) -> dict:
    """Per-trial reaction time (ms), peak speed (stored units) and duration (ms) from a Session."""
    rt = (s.onset_time - s.go_time) * 1000
    speed = np.linalg.norm(s.V, axis=-1)                                  # (n, W)
    t = s.bin_start_ms[s.n_hist:]
    after = t >= 0
    peak = np.where(after, speed, -np.inf).argmax(1)
    pk = speed[np.arange(len(speed)), peak]
    dur = np.empty(len(speed))
    for i in range(len(speed)):
        below = np.nonzero((np.arange(len(t)) > peak[i]) & (speed[i] < SPEED_FRAC * pk[i]))[0]
        dur[i] = t[below[0]] if len(below) else t[-1] + (t[1] - t[0])
    return dict(rt_ms=rt, peak_speed=pk, duration_ms=dur)


def trial_rate(go_time) -> float:
    """Kept trials per minute in a block: (n − 1) / (last go − first go)."""
    g = np.sort(np.asarray(go_time, float))
    return float((len(g) - 1) / (g[-1] - g[0]) * 60) if len(g) > 1 and g[-1] > g[0] else np.nan
