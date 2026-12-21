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


def test_baseline_is_mean_before_go():
    t = np.arange(0, 2, 0.001)
    sig = np.vstack([t, -t])                                        # ramps
    b = jango.baseline(t, sig, np.array([1.0, np.nan]))
    assert np.allclose(b[0], [0.9, -0.9], atol=1e-3)                # mean over [0.8, 1.0)
    assert np.isnan(b[1]).all()                                     # no go cue -> NaN


def test_window_bounds_inside_trial():
    from irp import data
    t = np.arange(0, 10, 0.001)
    onset = np.array([1.0, 0.2, 5.0])                               # 2nd starts before the trial start
    s0, length, inside, gap, n_gaps = data.window_bounds(t, 0.001, onset, np.array([0.0, 0.1, 4.0]),
                                                         np.array([3.0, 3.0, 5.5]), 50, 3, 300, 50, 20)
    assert length == 23 * 50 and n_gaps == 0 and not gap.any()
    assert inside.tolist() == [True, False, False]                  # 3rd ends after the trial end


def test_model_load_refuses_jango_final_before_reading(monkeypatch):
    import pytest
    from irp import model, sessions
    monkeypatch.setattr(sessions, "frozen", lambda path=None: path != sessions.FROZEN_V2_FILE)   # as before the freeze
    with pytest.raises(ValueError, match="FROZEN_v2"):
        model.load("Jango_20151102_001", paths={"data_root": "does-not-exist"})
