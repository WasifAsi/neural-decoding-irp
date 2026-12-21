"""Tests for irp.jango (Study 2 audit helpers; no data files needed)."""
import numpy as np

from irp import jango


def test_direction_from_deg():
    idx, ok = jango.direction_from_deg([0, 45, 90, 135, 180, -135, -90, -45, -19.7, np.nan])
    assert idx[:8].tolist() == [0, 1, 2, 3, 4, 5, 6, 7]          # 0° = right, counter-clockwise
    assert ok[:8].all() and not ok[8] and not ok[9]              # off-grid and NaN are not directions


def test_half_counts_chronological():
    d = np.array([0, 1, 0, 1, 2])                                # first ⌊5/2⌋ = 2 trials = calibration half
    c = jango.half_counts(d)
    assert c.shape == (8, 2) and c[:, 0].tolist()[:3] == [1, 1, 0] and c[:, 1].tolist()[:3] == [1, 1, 1]


def _session(n_per_dir, extra_deg=()):
    deg = np.r_[np.tile(np.arange(8) * 45.0, n_per_dir), extra_deg]
    return dict(tgt_dir_deg=deg, result=np.array(["R"] * len(deg)), unit_names=["elec1"])


def test_session_checks_rule():
    ok = jango.session_checks(_session(24))                       # 12 per direction in each half
    assert jango.passes(ok) and ok["min_per_dir_half"] == 12
    short = jango.session_checks(_session(23))
    assert not jango.passes(short) and not short["enough_per_dir_half"]
    odd = jango.session_checks(_session(24, extra_deg=[-19.7]))   # one off-grid trial: dropped, session passes
    assert jango.passes(odd) and odd["n_off_grid"] == 1


def test_assign_roles():
    names = [f"Jango_201508{d:02d}_001" for d in range(1, 9)]
    passed = [False, True, True, True, True, True, True, True]
    r = jango.assign_roles(names[::-1], passed[::-1])             # order of input does not matter
    assert r["source"] == names[1] and r["development"] == names[2:6] and r["final"] == names[6:]
    assert jango.assign_roles(names[:6], [True] * 5 + [False]) is None   # fewer than 6 pass: no roles
