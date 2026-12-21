"""Tests for irp.layout_test (FROZEN_v2.md §7, H1–H3)."""
import numpy as np
import pandas as pd
import pytest

from irp import calib, layout_test as lt


def _dirs(harm_of):
    """Per-direction rows for one session: every rotation of spread4 / adjacent4, one fit each; harm_of(layout, k)."""
    rows = []
    for fam in ("spread4", "adjacent4"):
        for rot in calib.distinct_rotations(fam):
            cal = set(calib.arrangement(fam, rot))
            for k in range(8):
                rows.append(dict(session="S", arrangement=fam, rotation=rot, direction=k, calibrated=k in cal,
                                 n_test=10, mse_none=1.0, mse_means=1.0 + harm_of(fam, k)))
    return pd.DataFrame(rows)


def test_family_harm_is_direction_balanced():
    d = _dirs(lambda fam, k: k / 10.0)                       # harm grows with direction index
    assert np.isclose(lt.family_harm(d, "means", "spread4")["S"], np.mean(np.arange(8) / 10))
    assert np.isclose(lt.family_harm(d, "means", "adjacent4")["S"], np.mean(np.arange(8) / 10))


def test_d_s_sign():
    d = _dirs(lambda fam, k: 0.1 if fam == "spread4" else 0.4)
    assert np.isclose(lt.d_s(d, "means", "spread4", "adjacent4")["S"], -0.3)


def test_missing_direction_raises():
    d = _dirs(lambda fam, k: 0.0)
    d = d[~((d.arrangement == "spread4") & (d.direction == 3) & ~d.calibrated)]
    with pytest.raises(ValueError):
        lt.family_harm(d, "means", "spread4")


def test_verdict_rules():
    assert lt.verdict(pd.Series([-0.2] * 12), 10)["passes"]
    assert not lt.verdict(pd.Series([-0.2] * 9 + [0.1] * 3), 10)["passes"]          # only 9 of 12 negative
    v = lt.verdict(pd.Series([-0.01] * 10 + [2.0, 2.0]), 10)                        # 10/12 but CI not below 0
    assert v["n_negative"] == 10 and not v["passes"]


def test_per_direction_rows():
    V = np.zeros((4, 2, 2))
    P = {"none": np.ones((4, 2, 2))}
    rows = lt.per_direction_rows({"session": "S"}, V, np.array([0, 0, 1, 1]), P)
    assert rows[0]["mse_none"] == 2.0 and rows[0]["n_test"] == 2 and rows[5]["n_test"] == 0
