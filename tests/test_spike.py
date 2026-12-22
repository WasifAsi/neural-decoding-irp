"""Tests for irp.spike (Study 3 settings on the Jango loader; no data files needed)."""
import numpy as np
import pytest

from irp import jango, spike


def test_corrupted_target():
    ctr = np.array([[8, 0], [0, 8.2], [0, 0], [1, 1], [1e36, 0], [8, 0], [np.nan, 0], [3, 0]], float)
    b = dict(result=np.array(list("RRRRRRRF")), tgt_ctr=ctr)
    b["tgt_ctr"] = np.vstack([ctr, np.tile([-8.0, 0], (8, 1))])      # enough good trials for the median
    b["result"] = np.array(list("RRRRRRRF") + ["R"] * 8)
    bad = jango.corrupted_target(b)
    assert np.where(bad)[0].tolist() == [2, 3, 4, 6]                 # the failed trial (7) is not counted


def test_spike_settings(monkeypatch):
    """Spike = Jango's functions with +600 ms, the cursor-position target and corrupted targets dropped."""
    got = {}
    monkeypatch.setattr(jango, "select_trials", lambda path, **k: got.update(sel=k))
    monkeypatch.setattr(jango, "load_session", lambda path, ch, **k: got.update(load=k))
    spike.select_trials("x")
    spike.load_session("x", ["elec1"])
    assert got["sel"] == dict(post_ms=600, drop_corrupted=True, count_spikes=True)
    assert got["load"] == dict(post_ms=600, drop_corrupted=True, target="pos")


@pytest.fixture
def fake(monkeypatch):
    """Session with 1 ms samples: 40 trials of 2 s, cursor steps to the target after the go cue; two bad targets."""
    n, dt = 40, 0.001
    t = np.arange(0, 2 * n + 1, dt)
    start = 2.0 * np.arange(n)
    go, d = start + 0.6, np.arange(n) % 8
    ang = d * np.pi / 4
    pos = np.full((2, len(t)), 0.5)                                  # constant offset = the baseline
    for i in range(n):
        ramp = np.clip((t - go[i] - 0.2) / 0.2, 0, 1) * (t < start[i] + 1.99)
        pos += np.outer([np.cos(ang[i]), np.sin(ang[i])], ramp) * (t >= start[i])
    ctr = 8 * np.column_stack([np.cos(ang), np.sin(ang)])
    ctr[[4, 9]] = 0
    b = dict(t=t, dt=dt, pos=pos, vel=np.gradient(pos, dt, axis=1), force=None, result=np.array(["R"] * n),
             start=start, go=go, end=start + 1.9, tgt_dir_deg=d * 45.0, tgt_ctr=ctr, unit_names=["elec1", "elec2"])
    monkeypatch.setattr(jango, "read_behaviour", lambda path, count_spikes=True: b)
    return b


def test_select_and_load(fake, monkeypatch):
    from irp import data

    def cut(path, starts, step, length, n_hist, n_win, col, target):
        V = np.stack([target[:, a + n_hist * step:a + length].reshape(2, n_win, step).mean(-1).T for a in starts])
        return np.zeros((len(starts), n_hist + n_win, len(col))), V
    monkeypatch.setattr(data, "cut_and_bin", cut)
    s = spike.load_session("Spike_20120822_001.mat", ["elec2"])
    assert s.info["dropped_corrupted_target"] == 2 and not {4, 9} & set(s.trial_id.tolist())
    assert s.V.shape == (38, 18, 2) and s.X.shape == (38, 21, 1)     # 18 window bins + 3 history bins
    assert np.allclose(s.V[:, 0], 0, atol=1e-6)                      # baseline removed, although force is absent
    k = s.direction * np.pi / 4
    assert np.allclose(s.V[:, -1], np.column_stack([np.cos(k), np.sin(k)]), atol=1e-6)
