"""EXPLORATORY: does the direction pattern of drift on earlier days look like the pattern on later days?
Rule: research log 2026-12-29, "is the drift pattern of earlier days similar on later days?" (7ba031c).

    error of a trial   = decoded − real movement, mean over the movement bins (frozen decoder, no update)
    arrows of a day    = (8, 2) mean error per direction on that day − the same on the source day
    pattern            = arrows without what all directions share: shift, shrink / stretch, turn
    similarity         = correlation of the 16 numbers of two patterns

Two patterns that are compared never share a source-day trial (random halves, swapped, 20 splits).
"""
import numpy as np

from irp import model
from irp.data import N_DIRS, fit_frame_map
from irp.trajectories import split_half_indices

SPLITS = range(20)
LINE = 0.5                                                          # measurable, and "strong enough"
SIMILAR, NOT_SIMILAR, CANNOT_TELL = "SIMILAR", "NOT SIMILAR", "CANNOT TELL"
THETA = 2 * np.pi * np.arange(N_DIRS) / N_DIRS
OUT = np.column_stack([np.cos(THETA), np.sin(THETA)])               # unit arrow outwards, per direction
SIDE = np.column_stack([-np.sin(THETA), np.cos(THETA)])             # unit arrow sideways (counter-clockwise)


# ---------------------------------------------------------------- errors of single trials
def movement_mean(A, is_movement) -> np.ndarray:
    """(n, W, ·) window bins -> (n, ·) mean over the movement bins (onset → onset + 500 ms)."""
    return np.asarray(A, float)[:, is_movement].mean(1)


def frame(V, direction, is_movement) -> np.ndarray:
    """2x2 map (source day) from the target frame to the monkey's movement signal."""
    return fit_frame_map(direction, movement_mean(V, is_movement))[0]


def to_target_frame(e, A) -> np.ndarray:
    return e @ np.linalg.inv(A).T


def held_out_predictions(X, V, n_hist, frozen) -> np.ndarray:
    """Source-day predictions; every time block is decoded by a decoder that did not see it."""
    P = np.empty(np.shape(V))
    for test in model.chrono_folds(len(X)):
        train = np.setdiff1d(np.arange(len(X)), test)
        P[test] = model.Decoder(**frozen).fit(X[train], V[train], n_hist).predict(X[test], n_hist)
    return P


# ---------------------------------------------------------------- patterns
def dir_mean(e, direction, groups=None) -> np.ndarray:
    """(8, ·) mean of the trial values per direction (groups: 8 index arrays; default all trials)."""
    if groups is None:
        groups = [np.flatnonzero(direction == k) for k in range(N_DIRS)]
    return np.stack([e[g].mean(0) for g in groups])


def remove_shared(p) -> np.ndarray:
    """Arrows (8, 2) without the shift, the shrink / stretch and the turn shared by all directions."""
    p = p - p.mean(0)
    return p - (p * OUT).sum() / N_DIRS * OUT - (p * SIDE).sum() / N_DIRS * SIDE


def remove_shift(p) -> np.ndarray:
    return p - p.mean(0)


def turned(p, steps) -> np.ndarray:
    """The whole pattern turned by steps · 45°: arrows move to another direction and turn with it."""
    a = 2 * np.pi * steps / N_DIRS
    return np.roll(p, steps, axis=0) @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])


def similarity(p, q) -> float:
    return float(np.corrcoef(np.ravel(p), np.ravel(q))[0, 1])


# ---------------------------------------------------------------- the two comparisons
def halves(e, direction, seed) -> tuple:
    """Direction means of two random halves without a common trial."""
    a, b = split_half_indices(direction, np.arange(len(direction)), seed=seed)
    return dir_mean(e, direction, a), dir_mean(e, direction, b)


def same_day(days, src, clean=remove_shared) -> float:
    """Similarity of two halves of the same day(s), each with its own source half; mean over the splits.
    days: list of (values, direction); several days are averaged into one pattern. src: the source day."""
    out = []
    for i in SPLITS:
        sa, sb = halves(*src, i)
        h = [halves(e, d, 10_000 + i) for e, d in days]
        out.append(similarity(clean(np.mean([a for a, _ in h], axis=0) - sa),
                              clean(np.mean([b for _, b in h], axis=0) - sb)))
    return float(np.mean(out))


def across_days(early, later, src, clean=remove_shared, steps=0) -> float:
    """Similarity of the mean earlier pattern (optionally turned) and one later day; mean over splits and swaps."""
    E, L = np.mean([dir_mean(*x) for x in early], axis=0), dir_mean(*later)
    out = []
    for i in SPLITS:
        s = halves(*src, i)
        for a, b in (s, s[::-1]):
            p = clean(E - a)
            out.append(similarity(turned(p, steps) if steps else p, clean(L - b)))
    return float(np.mean(out))


# ---------------------------------------------------------------- the rule
def measurable(same_day_later, same_day_early) -> bool:
    return bool(np.mean(same_day_later) >= LINE and same_day_early >= LINE)


def label(sims, wrong_means, can_measure, n_min) -> dict:
    """sims: one similarity per later day; wrong_means: 7 mean similarities with the turned earlier pattern."""
    m = float(np.mean(sims))
    a, b, c = int(np.sum(np.asarray(sims) > 0)) >= n_min, m >= LINE, m > np.max(wrong_means)
    name = CANNOT_TELL if not can_measure else SIMILAR if a and b and c else NOT_SIMILAR
    return dict(days=len(sims), days_above_0=int(np.sum(np.asarray(sims) > 0)), n_min=n_min, mean=m,
                best_wrong=float(np.max(wrong_means)), a=bool(a), b=bool(b), c=bool(c), label=name)


def decision(labels) -> str:
    labels = list(labels)
    if labels.count(SIMILAR) >= 3:
        return "GO"
    return "STOP, inconclusive" if labels.count(CANNOT_TELL) >= 2 else "STOP, not similar in general"
