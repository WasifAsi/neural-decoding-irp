"""Tests for irp.data on small synthetic .mat (HDF5) files laid out like xds.

Each fake trial (3 s): start ─1 s─ go ─0.3 s─ reach starts (min-jerk, 0.5 s, 8 units) ─ hold ─ end (go + 1.5 s).
Directions are block-randomised in blocks of 8, as in the real data.
Labels are written twice, like the real files: tgtID (trial table row 6; the loader's label source,
dir = (2 - tgtID) mod 8) and tgtDir (radians; the old source, with planted errors it must ignore).
"""
import h5py
import numpy as np
import pytest

from irp import data

DT = 0.001
TRIAL_S, GO_AFTER_START, MOVE_AFTER_GO, MOVE_S, END_AFTER_GO = 3.0, 1.0, 0.3, 0.5, 1.5
NAMES = ["elec1", "elec2", "elec3", "elec4"]
CHEWIE_LIKE = 0.033 * np.array([[np.cos(np.radians(132)), np.sin(np.radians(132))],
                                [np.sin(np.radians(132)), -np.cos(np.radians(132))]])  # rotate + mirror


# ---------------------------------------------------------------- fake file builder
def make_session(path, n_blocks=6, tgtdir_shift=0, tgtdir_first_of_block_wrong=False,
                 tgtid_wrong=(), random_tgtid=False, bump=(), abort=(), gap_before_go_of=None,
                 frame=None, names=NAMES, col_order=None, seed=0):
    """Write a fake session and return the ground truth as a dict."""
    rng = np.random.default_rng(seed)
    n = 8 * n_blocks
    true_dir = np.concatenate([rng.permutation(8) for _ in range(n_blocks)])
    start = 1.0 + TRIAL_S * np.arange(n)
    go = start + GO_AFTER_START
    move = go + MOVE_AFTER_GO
    end = go + END_AFTER_GO
    T = int(round((start[-1] + TRIAL_S + 1.0) / DT))
    t = (np.arange(T) + 1) * DT
    frame = np.eye(2) if frame is None else np.asarray(frame)

    # cursor: min-jerk reach along the target direction, back to centre after the trial
    pos = np.zeros((2, T))
    vel = np.zeros((2, T))
    for i in range(n):
        if i in abort:
            continue
        u = frame @ np.array([np.cos(true_dir[i] * np.pi / 4), np.sin(true_dir[i] * np.pi / 4)]) * 8
        a, b = int(round(move[i] / DT)) - 1, int(round(end[i] / DT)) - 1
        tau = np.clip((t[a:b] - move[i]) / MOVE_S, 0, 1)
        pos[:, a:b] = np.outer(u, 10 * tau**3 - 15 * tau**4 + 6 * tau**5)
        vel[:, a:b] = np.outer(u, (30 * tau**2 - 60 * tau**3 + 30 * tau**4) / MOVE_S)

    spikes = (rng.random((len(NAMES), T)) < 0.02).astype(float)

    # tgtID: correct unless planted errors (90° off) or fully random
    tgt_id_dir = true_dir.copy()
    for i in tgtid_wrong:
        tgt_id_dir[i] = (tgt_id_dir[i] + 2) % 8
    if random_tgtid:
        tgt_id_dir = rng.integers(0, 8, n)
    tgt_id = ((2 - tgt_id_dir) % 8).astype(float)

    # tgtDir (radians), with the real files' errors: first-of-block wrong and/or shifted by trials
    lab = true_dir.copy()
    if tgtdir_first_of_block_wrong:
        lab[::8] = (lab[::8] + 2) % 8
    stored = np.full(n, np.nan)
    for i in range(n):                                     # trial i's tgtDir sits at i + shift
        if 0 <= i + tgtdir_shift < n:
            stored[i + tgtdir_shift] = lab[i] * np.pi / 4
    stored = np.angle(np.exp(1j * stored))                 # wrap to (−π, π] like the real files

    result = np.array(["R"] * n)
    go_stored = go.copy()
    for i in abort:
        result[i], go_stored[i], stored[i], tgt_id[i] = "A", np.nan, np.nan, np.nan
    bump_t = np.full(n, np.nan)
    for i in bump:
        bump_t[i] = go[i] + 0.1

    # optional time gap 50 ms before the go cue of one trial (inside its history bins)
    if gap_before_go_of is not None:
        g_time = go[gap_before_go_of] - 0.05
        g = int(np.searchsorted(t, g_time))
        t[g:] += 0.5
        for arr in (start, go_stored, end, bump_t):
            arr[arr >= g_time] += 0.5

    # write HDF5 laid out like xds
    order = list(range(len(names))) if col_order is None else list(col_order)
    with h5py.File(path, "w") as f:
        refs = f.create_group("#refs#")
        x = f.create_group("xds")

        def char_ref(s, key):
            ds = refs.create_dataset(key, data=np.array([ord(c) for c in s], np.uint16).reshape(-1, 1))
            ds.attrs["MATLAB_class"] = np.bytes_("char")
            return ds.ref

        def num_ref(v, key):
            return refs.create_dataset(key, data=np.array([[v]], float)).ref

        x["unit_names"] = np.array([[char_ref(names[k], f"u{k}")] for k in order], dtype=h5py.ref_dtype)
        x["spike_counts"] = spikes[order]
        x["time_frame"] = t[None, :]
        x["bin_width"] = np.array([[DT]])
        x["curs_p"], x["curs_v"] = pos, vel
        x["trial_start_time"], x["trial_gocue_time"] = start[None, :], go_stored[None, :]
        x["trial_end_time"], x["trial_target_dir"] = end[None, :], stored[None, :]
        x["trial_result"] = np.array([[ord(c) for c in result]], np.uint16)
        dummy = num_ref(0.0, "dummy")
        table = np.full((14, n), dummy, dtype=h5py.ref_dtype)
        for i in range(n):
            table[data.ROW_TGT_ID, i] = num_ref(tgt_id[i], f"tid{i}")
            table[data.ROW_BUMP_TIME, i] = num_ref(bump_t[i], f"bump{i}")
        x["trial_info_table"] = table

    return dict(true_dir=true_dir, move=move, go=go, t=t, vel=vel, spikes=spikes, n=n)


@pytest.fixture
def fake(tmp_path):
    path = tmp_path / "Chewie_20160101_001.mat"
    return path, make_session(path)


# ---------------------------------------------------------------- unit helpers
def test_tgtid_direction_mapping():
    # tgtID 0 = 90°, then clockwise; NaN -> -1
    assert data.tgtid_direction([0, 1, 2, 3, 4, 5, 6, 7, np.nan]).tolist() == [2, 1, 0, 7, 6, 5, 4, 3, -1]


def test_direction_index_radians_to_0_7():
    rad = np.array([0.0008, 0.7858, 1.5708, 2.359, -3.1392, 3.1416, -2.3542, -1.5692, -0.7842, np.nan])
    assert data.direction_index(rad).tolist() == [0, 1, 2, 3, 4, 4, 5, 6, 7, -1]


def test_find_discontinuities():
    t = np.r_[np.arange(10) * DT, 0.5 + np.arange(10) * DT]
    assert data.find_discontinuities(t, DT).tolist() == [9]


# ---------------------------------------------------------------- clean session
def test_clean_session_shapes_and_labels(fake):
    path, truth = fake
    s = data.load_session(path)
    n = truth["n"]
    assert s.X.shape == (n, 3 + 20, 4)
    assert s.V.shape == (n, 20, 2)
    assert s.bin_start_ms[0] == -450 and s.bin_start_ms[-1] == 650
    assert s.is_movement.shape == (20,)
    assert np.where(s.is_movement)[0].tolist() == list(range(6, 16))   # 0 … 500 ms
    assert (s.direction == truth["true_dir"]).all()
    assert s.info["dropped_label_mismatch"] == 0 and s.info["label_r2"] > 0.95
    assert s.info["trials_per_direction"] == [6] * 8


def test_onset_matches_min_jerk_threshold(fake):
    path, truth = fake
    s = data.load_session(path)
    # min-jerk speed reaches 20 % of its peak at 12.8 % of the movement time (= 64 ms)
    assert np.allclose(s.onset_time - truth["move"], 0.128 * MOVE_S, atol=0.002)


def test_binning_matches_raw_data(fake):
    path, truth = fake
    s = data.load_session(path)
    t, spikes, vel = truth["t"], truth["spikes"], truth["vel"]
    for k in range(s.X.shape[0]):
        a = np.searchsorted(t, s.onset_time[k]) - 450
        assert s.X[k].sum(0).tolist() == spikes[:, a:a + 1150].sum(1).tolist()
        expect_v = vel[:, a + 150:a + 1150].reshape(2, 20, 50).mean(-1).T
        assert np.allclose(s.V[k], expect_v, atol=1e-5)


# ---------------------------------------------------------------- labels
def test_tgtdir_errors_do_not_affect_labels(tmp_path):
    """The real files' tgtDir errors (+1 shift, wrong first-of-block) must change nothing."""
    path = tmp_path / "Mihili_20140101_001.mat"
    truth = make_session(path, tgtdir_shift=1, tgtdir_first_of_block_wrong=True, frame=CHEWIE_LIKE)
    s = data.load_session(path)
    assert len(s.trial_id) == truth["n"]
    assert s.info["dropped_label_mismatch"] == 0 and s.info["dropped_no_label"] == 0
    assert (s.direction == truth["true_dir"]).all()


def test_tgtid_errors_caught_by_reach_check_in_mirrored_frame(tmp_path):
    path = tmp_path / "Chewie_20160101_001.mat"
    wrong = (5, 17, 30)
    truth = make_session(path, tgtid_wrong=wrong, frame=CHEWIE_LIKE)
    s = data.load_session(path)
    assert s.info["dropped_label_mismatch"] == len(wrong)
    assert not np.isin(wrong, s.trial_id).any()
    assert (s.direction == truth["true_dir"][s.trial_id]).all()


def test_random_tgtid_excludes_session(tmp_path):
    path = tmp_path / "Chewie_20160101_001.mat"
    make_session(path, random_tgtid=True)
    with pytest.raises(data.SessionExcluded):
        data.load_session(path)


# ---------------------------------------------------------------- other trial filters
def test_bump_and_aborted_trials_dropped(tmp_path):
    path = tmp_path / "Chewie_20160101_001.mat"
    make_session(path, bump=(3, 20), abort=(10,))
    s = data.load_session(path)
    assert s.info["dropped_bump"] == 2 and s.info["dropped_not_rewarded"] == 1
    assert not np.isin([3, 10, 20], s.trial_id).any()


def test_trial_spanning_time_gap_dropped(tmp_path):
    path = tmp_path / "Chewie_20160101_001.mat"
    truth = make_session(path, gap_before_go_of=12)
    s = data.load_session(path)
    assert s.info["n_time_discontinuities"] == 1
    assert s.info["dropped_time_gap"] == 1
    assert 12 not in s.trial_id and len(s.trial_id) == truth["n"] - 1


# ---------------------------------------------------------------- channels
def test_channels_matched_by_name_not_column(tmp_path):
    a, b = tmp_path / "Chewie_20160101_001.mat", tmp_path / "Chewie_20160102_001.mat"
    make_session(a, seed=1)
    make_session(b, seed=1, col_order=[2, 0, 3, 1])          # same data, columns shuffled
    sa, sb = data.load_session(a), data.load_session(b)
    assert sa.channels == sb.channels == NAMES
    assert np.array_equal(sa.X, sb.X)


def test_common_channels_and_missing_channel(tmp_path):
    a, b = tmp_path / "Chewie_20160101_001.mat", tmp_path / "Chewie_20160102_001.mat"
    make_session(a)
    make_session(b, names=["elec1", "elec9", "elec3", "elec4"])
    assert data.common_channels([a, b]) == ["elec1", "elec3", "elec4"]
    assert data.load_session(a).channels == ["elec1", "elec3", "elec4"]
    with pytest.raises(KeyError):
        data.load_session(b, channels=["elec2"])


def test_select_trials_matches_load_session(fake):
    path, _ = fake
    sel, s = data.select_trials(path), data.load_session(path)
    assert np.array_equal(sel["direction"], s.direction)
    assert np.array_equal(sel["trial_id"], s.trial_id)
    assert np.array_equal(sel["onset"], s.onset_time)


def test_select_trials_never_reads_spike_counts(fake):
    """With spike_counts deleted from the file, select_trials still works; load_session cannot."""
    path, _ = fake
    expected = data.select_trials(path)
    with h5py.File(path, "a") as f:
        del f["xds/spike_counts"]
    sel = data.select_trials(path)
    assert np.array_equal(sel["direction"], expected["direction"])
    assert np.array_equal(sel["trial_id"], expected["trial_id"])
    with pytest.raises(KeyError):
        data.load_session(path, channels=NAMES)
