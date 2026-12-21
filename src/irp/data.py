"""Load one centre-out session into onset-aligned, binned trials.

Pipeline for one .mat file (all rules: CLAUDE.md "Data-cleaning decisions"):

    read_behaviour ─► tgtid_direction ─► reach-vs-label check ─► find_onsets
          │           (2 − tgtID) mod 8    (> 33.75° off: drop;     (20 % of peak)
          │                                 session R² ≤ 0.5: exclude)
          ▼
    trial filters ─► window inside trial, no time gap ─► cut + bin spikes / velocity ─► Session

Shapes of a Session (n = kept trials, H = history bins, W = window bins, C = channels):

    X            (n, H + W, C)   spike counts per 50 ms bin; first H bins are past-only history
    V            (n, W, 2)       mean curs_v per bin (window bins only)
    is_movement  (W,)            True for bins inside [onset, onset + 500 ms]
    bin_start_ms (H + W,)        bin start relative to onset, e.g. −450, −400, …, 650
"""
from dataclasses import dataclass, field
from pathlib import Path

import h5py
import numpy as np

N_DIRS = 8

# Approved settings (CLAUDE.md decision 6)
BIN_MS = 50
PRE_MS = 300
POST_MS = 700
HIST_BINS = 3
MOVE_MS = 500            # movement period for the sensitivity metric
ONSET_FRAC = 0.20        # onset = last point below 20 % of peak speed, before the peak
MIN_PEAK_FRAC = 0.30     # peak must be >= 30 % of the session median peak
RT_MIN_MS, RT_MAX_MS = 100, 700
SEARCH_MS = 1000         # peak searched in [go, go + 1 s]
MIN_LABEL_R2 = 0.5       # session excluded if the reach-vs-label fit is this poor
MISLABEL_DEG = 33.75     # 1.5 × half the 45° spacing

# Rows of xds.trial_info_table (header: number, startTime, endTime, result, tgtOnTime,
# goCueTime, tgtID, tgtCorners, tgtDir, tgtCtr, bumpTime, ...)
ROW_TGT_ID = 6
ROW_BUMP_TIME = 10


class SessionExcluded(Exception):
    """Raised when a session fails a whole-session check (reach-vs-label fit R² <= MIN_LABEL_R2)."""


@dataclass
class Session:
    """Onset-aligned, binned trials of one session. See module docstring for shapes."""
    name: str
    monkey: str
    date: str
    X: np.ndarray
    V: np.ndarray
    direction: np.ndarray        # (n,) int 0..7, 0 = 0°, counter-clockwise
    trial_id: np.ndarray         # (n,) index into the original trial arrays
    go_time: np.ndarray          # (n,) s
    onset_time: np.ndarray       # (n,) s
    is_movement: np.ndarray      # (W,) bool
    bin_start_ms: np.ndarray     # (H + W,)
    n_hist: int
    channels: list
    info: dict = field(default_factory=dict)


# ---------------------------------------------------------------- small helpers
def to_str(ds) -> str:
    """MATLAB char dataset (uint16 codes) -> str. Empty -> ''; non-char -> '<class: values>'."""
    if ds.attrs.get("MATLAB_empty", 0):
        return ""
    arr = np.array(ds).ravel()
    if arr.dtype.kind in "iu":
        return "".join(chr(c) for c in arr)
    cls = ds.attrs.get("MATLAB_class", b"?")
    return f"<{cls.decode() if isinstance(cls, bytes) else cls}: {arr.tolist()}>"


def parse_name(path) -> tuple:
    """'Chewie_20160927_001.mat' -> ('Chewie_20160927_001', 'Chewie', '2016-09-27')."""
    stem = Path(path).stem
    monkey, ymd = stem.split("_")[:2]
    return stem, monkey, f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}"


def tgtid_direction(tgt_id) -> np.ndarray:
    """Target ID (trial table 'tgtID', 0..7) -> direction index 0..7 (0 = 0°, CCW). NaN -> -1.

    tgtID 0 is the 90° target and IDs go clockwise, so dir = (2 - tgtID) mod 8.
    (Checked against the reached direction in all 23 sessions: scripts/checks/check_tgtid.py.)"""
    tgt_id = np.asarray(tgt_id, float)
    idx = (2 - np.nan_to_num(tgt_id).astype(int)) % N_DIRS
    return np.where(np.isfinite(tgt_id), idx, -1)


def direction_index(rad) -> np.ndarray:
    """Target direction in radians (tgtDir) -> index 0..7 (nearest 45°). NaN -> -1.
    The loader no longer uses tgtDir (it has label errors); kept for the checks."""
    rad = np.asarray(rad, float)
    deg = np.degrees(np.nan_to_num(rad))
    idx = np.round(deg / (360 / N_DIRS)).astype(int) % N_DIRS
    return np.where(np.isfinite(rad), idx, -1)


def electrode_number(name: str) -> int:
    """'elec78' -> 78 (for sorting)."""
    digits = "".join(c for c in name if c.isdigit())
    return int(digits) if digits else -1


def find_discontinuities(t, dt, tol=1e-6) -> np.ndarray:
    """Indices i where t[i+1] - t[i] is not one sample step (jump or gap)."""
    return np.where(np.abs(np.diff(t) - dt) > tol)[0]


# ---------------------------------------------------------------- channels
def read_unit_names(path) -> list:
    with h5py.File(path, "r") as f:
        return [to_str(f[r]) for r in f["xds/unit_names"][()].ravel()]


def common_channels(paths) -> list:
    """Electrode names present in every given session, sorted by electrode number."""
    sets = [set(read_unit_names(p)) for p in paths]
    return sorted(set.intersection(*sets), key=electrode_number)


def sibling_sessions(path) -> list:
    """All sessions of the same monkey in the same folder."""
    path = Path(path)
    _, monkey, _ = parse_name(path)
    return sorted(path.parent.glob(f"{monkey}_*.mat"))


# ---------------------------------------------------------------- behaviour
def read_behaviour(path) -> dict:
    """Everything except spikes: 1 ms time, cursor, trial arrays, unit names."""
    with h5py.File(path, "r") as f:
        x = f["xds"]
        table = x["trial_info_table"]
        return dict(
            t=x["time_frame"][0, :],
            dt=float(x["bin_width"][0, 0]),
            pos=x["curs_p"][()],
            vel=x["curs_v"][()],
            result=np.array(list(to_str(x["trial_result"]))),
            start=x["trial_start_time"][0, :],
            go=x["trial_gocue_time"][0, :],
            end=x["trial_end_time"][0, :],
            tdir=x["trial_target_dir"][0, :],
            tgt_id=np.array([np.array(f[r]).ravel()[0] for r in table[ROW_TGT_ID, :]]),
            bump=np.array([np.array(f[r]).ravel()[0] for r in table[ROW_BUMP_TIME, :]]),
            unit_names=[to_str(f[r]) for r in x["unit_names"][()].ravel()],
        )


def base_trials(b) -> tuple:
    """(rewarded, base) masks from read_behaviour output.
    rewarded = result 'R' with a go cue; base = rewarded and not a bump trial."""
    rewarded = (b["result"] == "R") & np.isfinite(b["go"])
    return rewarded, rewarded & np.isnan(b["bump"])


def reach_displacements(t, pos, go, search_ms=SEARCH_MS) -> np.ndarray:
    """(n, 2) displacement from the go-cue position to the farthest point within search_ms."""
    dt = t[1] - t[0]
    n = int(round(search_ms / 1000 / dt))
    out = np.full((len(go), 2), np.nan)
    for i, s in enumerate(np.searchsorted(t, go)):
        seg = pos[:, s:s + n] - pos[:, s:s + 1]
        if seg.shape[1]:
            out[i] = seg[:, np.argmax(np.hypot(*seg))]
    return out


def fit_frame_map(direction, disp) -> tuple:
    """Least-squares 2x2 map A with disp ≈ A @ unit_target. Returns (A, R²).

    Handles each monkey's cursor frame (Chewie: mirrored, rotated, scaled)."""
    ang = direction * 2 * np.pi / N_DIRS
    u = np.column_stack([np.cos(ang), np.sin(ang)])
    A_T, *_ = np.linalg.lstsq(u, disp, rcond=None)
    resid = disp - u @ A_T
    r2 = 1 - (resid ** 2).sum() / ((disp - disp.mean(0)) ** 2).sum()
    return A_T.T, float(r2)


def frame_angles(direction, disp) -> np.ndarray:
    """Angle (rad) of each reach after mapping it back into the target frame.

    The 2x2 frame map is fitted on all trials, then refitted on the trials within
    MISLABEL_DEG of their label, so mislabelled trials do not distort the map."""
    good = np.ones(len(direction), bool)
    for _ in range(2):
        A, _r2 = fit_frame_map(direction[good], disp[good])
        mapped = disp @ np.linalg.inv(A).T
        ang = np.arctan2(mapped[:, 1], mapped[:, 0])
        err = np.angle(np.exp(1j * (ang - direction * 2 * np.pi / N_DIRS)))
        good = np.abs(np.degrees(err)) <= MISLABEL_DEG
    return ang


def flag_mislabelled(direction, disp) -> np.ndarray:
    """True where the reach, mapped into the target frame, is > MISLABEL_DEG from its label."""
    err = np.angle(np.exp(1j * (frame_angles(direction, disp) - direction * 2 * np.pi / N_DIRS)))
    return np.abs(np.degrees(err)) > MISLABEL_DEG


def find_movement(t, vel, go, frac=ONSET_FRAC) -> dict:
    """Per trial: onset, peak time, movement end (s) and peak speed; NaN where not found.

    peak  = max speed in [go, go + SEARCH_MS]
    onset = last time before the peak where speed < frac * peak
    end   = first time after the peak where speed < frac * peak (window end if never)"""
    dt = t[1] - t[0]
    n = int(round(SEARCH_MS / 1000 / dt))
    speed = np.hypot(*vel)
    out = {k: np.full(len(go), np.nan) for k in ("onset", "peak_time", "end", "peak")}
    for i, s in enumerate(np.searchsorted(t, go)):
        seg = speed[s:s + n]
        if seg.size < n:
            continue
        p = int(np.argmax(seg))
        thr = frac * seg[p]
        below = np.where(seg[:p] < thr)[0]
        if below.size == 0:
            continue
        after = np.where(seg[p:] < thr)[0]
        out["onset"][i] = t[s + below[-1] + 1]
        out["peak_time"][i] = t[s + p]
        out["end"][i] = t[s + (p + after[0] if after.size else n - 1)]
        out["peak"][i] = seg[p]
    return out


def find_onsets(t, vel, go, frac=ONSET_FRAC) -> tuple:
    """Movement onset (s) and peak speed per trial (see find_movement)."""
    m = find_movement(t, vel, go, frac)
    return m["onset"], m["peak"]


def valid_onsets(onset, peak, go, ref) -> np.ndarray:
    """Onset is valid if found, the peak is >= MIN_PEAK_FRAC of the median peak over the
    reference trials `ref` (bool mask), and onset - go is RT_MIN_MS..RT_MAX_MS."""
    rt_ms = (onset - go) * 1000
    return (np.isfinite(onset) & (peak >= MIN_PEAK_FRAC * np.nanmedian(peak[ref]))
            & (rt_ms >= RT_MIN_MS) & (rt_ms <= RT_MAX_MS))


# ---------------------------------------------------------------- windows (shared with irp.jango)
def window_bounds(t, dt, onset, start, end, step, n_hist, pre_ms, bin_ms, n_win) -> tuple:
    """Per trial: first sample s0 of the window with history, its length in samples, whether it lies inside
    [trial start, trial end] and the recording, and whether it spans a time gap; plus the number of gaps."""
    lead = n_hist * step + pre_ms * step // bin_ms           # samples before onset
    length = (n_hist + n_win) * step
    s0 = np.searchsorted(t, np.nan_to_num(onset)) - lead
    w_start = t[np.clip(s0, 0, len(t) - 1)]
    w_end = w_start + length * dt
    inside = (s0 >= 0) & (s0 + length <= len(t)) & (w_start >= start) & (w_end <= end)
    gaps = find_discontinuities(t, dt)
    spans_gap = np.array([np.any((gaps >= s) & (gaps < s + length - 1)) for s in s0])
    return s0, length, inside, spans_gap, int(len(gaps))


def cut_and_bin(path, starts, step, length, n_hist, n_win, col, target) -> tuple:
    """X (n, H + W, C) spike counts per bin of the channels `col`, and the target (2, T) averaged per window
    bin (n, W, 2), for windows starting at samples `starts`. The only reader of spike_counts."""
    n_bins = n_hist + n_win
    X = np.zeros((len(starts), n_bins, len(col)), np.float32)
    V = np.zeros((len(starts), n_win, 2), np.float32)
    with h5py.File(path, "r") as f:
        spikes = f["xds/spike_counts"]
        for k, a in enumerate(starts):
            raw = spikes[:, a:a + length][col]                         # (C, length)
            X[k] = raw.reshape(len(col), n_bins, step).sum(-1).T
            v = target[:, a + n_hist * step:a + length]                 # window only
            V[k] = v.reshape(2, n_win, step).mean(-1).T
    return X, V


def bin_layout(n_hist, bin_ms, pre_ms, post_ms) -> tuple:
    """bin_start_ms (H + W,) relative to onset, and is_movement (W,) = window bins inside [onset, onset + MOVE_MS]."""
    bin_start_ms = np.arange(-(n_hist * bin_ms + pre_ms), post_ms, bin_ms)
    win_start = bin_start_ms[n_hist:]
    return bin_start_ms, (win_start >= 0) & (win_start + bin_ms <= MOVE_MS)


# ---------------------------------------------------------------- main entry
def select_trials(path, bin_ms=BIN_MS, pre_ms=PRE_MS, post_ms=POST_MS, hist_bins=HIST_BINS) -> dict:
    """Behaviour-only trial selection (steps 1-5 of load_session); never reads spike_counts.

    Uses read_behaviour only: trial table (result, tgtID, go cue, bump), cursor position/velocity
    (reach check, movement onset) and trial timing. Returns a dict with name, monkey, date,
    direction / trial_id / onset of the kept trials (time order), plus what load_session needs to
    cut the windows (b, s0, step, length, n_hist, n_win) and the drop counts (info).
    Raises SessionExcluded if the reach-vs-label fit has R² <= MIN_LABEL_R2."""
    path = Path(path)
    name, monkey, date = parse_name(path)
    b = read_behaviour(path)
    t, dt = b["t"], b["dt"]
    step = int(round(bin_ms / 1000 / dt))
    if not np.isclose(step * dt, bin_ms / 1000):
        raise ValueError(f"bin_ms={bin_ms} is not a multiple of the {dt * 1000:g} ms sample")
    if pre_ms % bin_ms or post_ms % bin_ms:
        raise ValueError("pre_ms and post_ms must be multiples of bin_ms")

    n_all = len(b["result"])
    info = dict(n_trials=n_all)

    # 1. rewarded, with a go cue, not a bump trial
    rewarded, base = base_trials(b)
    info["dropped_not_rewarded"] = int((~rewarded).sum())
    info["dropped_bump"] = int((rewarded & ~base).sum())

    # 2. direction label from tgtID
    direction = tgtid_direction(b["tgt_id"])
    keep = base & (direction >= 0)
    info["dropped_no_label"] = int((base & (direction < 0)).sum())

    # 3. safety check: reach must agree with the label (whole session, then per trial)
    disp = reach_displacements(t, b["pos"], b["go"])
    idx = np.where(keep & np.isfinite(disp[:, 0]))[0]
    _A, r2 = fit_frame_map(direction[idx], disp[idx])
    info["label_r2"] = round(r2, 4)
    if r2 <= MIN_LABEL_R2:
        raise SessionExcluded(f"{name}: reach-vs-tgtID fit R² {r2:.2f} <= {MIN_LABEL_R2}")
    bad = np.zeros(n_all, bool)
    bad[idx] = flag_mislabelled(direction[idx], disp[idx])
    info["dropped_label_mismatch"] = int((keep & bad).sum())
    keep &= ~bad

    # 4. movement onset (median peak over all rewarded non-bump trials)
    onset, peak = find_onsets(t, b["vel"], b["go"])
    valid = valid_onsets(onset, peak, b["go"], base)
    info["dropped_no_onset"] = int((keep & ~valid).sum())
    keep &= valid

    # 5. window (with history) inside the trial, and no time discontinuity inside it
    n_hist, n_win = hist_bins, (pre_ms + post_ms) // bin_ms
    s0, length, inside, spans_gap, n_gaps = window_bounds(t, dt, onset, b["start"], b["end"], step, n_hist,
                                                          pre_ms, bin_ms, n_win)
    info["dropped_window_outside_trial"] = int((keep & ~inside).sum())
    keep &= inside
    info["n_time_discontinuities"] = n_gaps
    info["dropped_time_gap"] = int((keep & spans_gap).sum())
    keep &= ~spans_gap

    ids = np.where(keep)[0]
    return dict(name=name, monkey=monkey, date=date, direction=direction[ids], trial_id=ids,
                onset=onset[ids], b=b, s0=s0, step=step, length=length, n_hist=n_hist,
                n_win=n_win, info=info)


def load_session(path, channels="common", bin_ms=BIN_MS, pre_ms=PRE_MS, post_ms=POST_MS,
                 hist_bins=HIST_BINS) -> Session:
    """Load one session as onset-aligned binned trials.

    channels: "common" = electrodes present in every session of this monkey in the same
              folder (by name), or an explicit list of electrode names.
    Trials are chosen by select_trials (labels from tgtID; trials whose reach disagrees with the
    label are dropped). Raises SessionExcluded if the reach-vs-label fit has R² <= MIN_LABEL_R2."""
    path = Path(path)
    sel = select_trials(path, bin_ms, pre_ms, post_ms, hist_bins)
    name, monkey, date, info = sel["name"], sel["monkey"], sel["date"], sel["info"]
    if channels == "common":
        channels = common_channels(sibling_sessions(path))
    channels = list(channels)
    b, s0, step, length = sel["b"], sel["s0"], sel["step"], sel["length"]
    n_hist, n_win = sel["n_hist"], sel["n_win"]
    missing = [c for c in channels if c not in b["unit_names"]]
    if missing:
        raise KeyError(f"{name}: channels not in file: {missing}")
    col = np.array([b["unit_names"].index(c) for c in channels])

    # 6. cut and bin (the only step that reads spikes)
    ids = sel["trial_id"]
    X, V = cut_and_bin(path, s0[ids], step, length, n_hist, n_win, col, b["vel"])
    bin_start_ms, is_movement = bin_layout(n_hist, bin_ms, pre_ms, post_ms)

    info.update(n_kept=len(ids), bin_ms=bin_ms, pre_ms=pre_ms, post_ms=post_ms,
                n_channels=len(channels),
                trials_per_direction=np.bincount(sel["direction"], minlength=N_DIRS).tolist())
    return Session(name=name, monkey=monkey, date=date, X=X, V=V,
                   direction=sel["direction"], trial_id=ids, go_time=b["go"][ids],
                   onset_time=sel["onset"], is_movement=is_movement, bin_start_ms=bin_start_ms,
                   n_hist=n_hist, channels=channels, info=info)
