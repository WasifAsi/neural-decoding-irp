"""EXPLORATORY E6: split an adapter's error change into a size part and a direction part (research log 2026-12-22).

    r = y − p   (error of the un-updated prediction)       c = q − p   (change made by the update)
    ‖y − q‖² − ‖y − p‖² = ‖c‖² − 2 r·c = size + direction
"""
import numpy as np
import pandas as pd

PARTS = ("size", "direction")


def split_rows(key, y, p, q, dir_test, V_S) -> list:
    """One row per direction for one fit: means over test trials and bins, all divided by V_S.
    rr = ‖r‖², rc = r·c, size = ‖c‖², direction = −2 r·c, change = ‖y−q‖² − ‖y−p‖² computed directly."""
    r, c = y - p, q - p
    per_trial = dict(rr=(r ** 2).sum(-1).mean(1), rc=(r * c).sum(-1).mean(1), size=(c ** 2).sum(-1).mean(1),
                     change=(((y - q) ** 2).sum(-1) - (r ** 2).sum(-1)).mean(1))
    rows = []
    for k in range(8):
        m = dir_test == k
        v = {name: float(x[m].mean() / V_S) for name, x in per_trial.items()}
        rows.append(dict(key, direction=k, n_test=int(m.sum()), direction_part=-2 * v["rc"], **v))
    return rows


def balanced(rows) -> pd.DataFrame:
    """Direction-balanced means per (session, adapter, arrangement), as H1: over the fits omitting k, then over k.
    Adds aim = rc / √(rr · size)."""
    om = rows[~rows.calibrated]
    cols = ["rr", "rc", "size", "direction_part", "change"]
    per_dir = om.groupby(["session", "adapter", "arrangement", "direction"])[cols].mean()
    n = per_dir.groupby(level=[0, 1, 2]).size()
    if (n != 8).any():
        raise ValueError(f"not every direction is omitted: {n[n != 8].to_dict()}")
    out = per_dir.groupby(level=[0, 1, 2]).mean()
    out["aim"] = out.rc / np.sqrt(out.rr * out["size"])
    return out
