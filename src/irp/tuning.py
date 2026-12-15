"""Cosine tuning per electrode and preferred-direction (PD) drift between sessions.

Per trial, one number per electrode: mean sqrt spike count over the movement bins
(session.is_movement = onset .. onset + 500 ms). Per electrode, a least-squares cosine fit over trials:

    rate = b0 + b1·cos θ + b2·sin θ  =  b0 + depth·cos(θ − PD),   θ = direction × 45°
    PD = atan2(b2, b1) (degrees, 0..360), depth = sqrt(b1² + b2²), R² over trials

Shapes (n = trials, C = channels):
    movement_rates(session)        (n, C)
    fit_cosine(rates, direction)   dict of (C,) arrays: b0, b1, b2, pd_deg, depth, r2
    shuffle_r2(...)                (n_shuffles, C)   R² with direction labels shuffled (chance level)

Georgopoulos et al. (1982).
"""
import numpy as np

from irp.data import N_DIRS
from irp.trajectories import window_rates


def wrap360(deg) -> np.ndarray:
    """Angles in degrees wrapped to [0, 360). (Plain `% 360` can return exactly 360.0 for a tiny
    negative angle such as -1e-15, so 360 is mapped back to 0.)"""
    out = np.mod(deg, 360.0)
    return np.where(out >= 360.0, 0.0, out)


def movement_rates(session, transform="sqrt") -> np.ndarray:
    """(n, C) mean (sqrt) spike count per trial over the movement bins (onset .. +500 ms)."""
    return window_rates(session, transform)[:, session.is_movement].mean(1)


def design(direction) -> np.ndarray:
    """(n, 3) regressors [1, cos θ, sin θ] for direction indices 0..7."""
    theta = np.asarray(direction) * 2 * np.pi / N_DIRS
    return np.column_stack([np.ones_like(theta), np.cos(theta), np.sin(theta)])


def _r2(Y, Yhat) -> np.ndarray:
    """(C,) R² per column; NaN for a column with no variance (e.g. a silent channel)."""
    ss_tot = ((Y - Y.mean(0)) ** 2).sum(0)
    ss_res = ((Y - Yhat) ** 2).sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(ss_tot > 0, 1 - ss_res / ss_tot, np.nan)


def fit_cosine(rates, direction) -> dict:
    """Least-squares cosine fit for every column of rates (n, C). Returns dict of (C,) arrays."""
    Y = np.asarray(rates, float)
    D = design(direction)
    B, *_ = np.linalg.lstsq(D, Y, rcond=None)                 # (3, C)
    b0, b1, b2 = B
    return dict(b0=b0, b1=b1, b2=b2,
                pd_deg=wrap360(np.degrees(np.arctan2(b2, b1))),
                depth=np.hypot(b1, b2),
                r2=_r2(Y, D @ B))


def cosine_curve(fit, theta_deg, channel) -> np.ndarray:
    """Fitted rate of one channel at angles theta_deg (degrees)."""
    t = np.radians(theta_deg)
    return fit["b0"][channel] + fit["b1"][channel] * np.cos(t) + fit["b2"][channel] * np.sin(t)


def shuffle_r2(rates, direction, n_shuffles=200, seed=0) -> np.ndarray:
    """(n_shuffles, C) R² after randomly permuting the direction labels: what chance alone gives."""
    rng = np.random.default_rng(seed)
    direction = np.asarray(direction)
    return np.stack([fit_cosine(rates, rng.permutation(direction))["r2"] for _ in range(n_shuffles)])


def pd_difference(pd_from, pd_to) -> np.ndarray:
    """Circular difference pd_to − pd_from in degrees, wrapped to [−180, +180).
    Example: from 350° to 10° -> +20°."""
    return wrap360(np.asarray(pd_to, float) - np.asarray(pd_from, float) + 180) - 180
