"""Jango ISO 2015 (isometric wrist task) xds reader: Study 2, phase 1 (metadata and data quality only).

Jango files use the same xds layout as Chewie / Mihili (MATLAB v7.3, read with h5py), with these differences:
  * extra fields: force (2 x T, JR3 load cell), EMG (7 x T) + EMG_names, spike_waveforms;
  * trial_info_table has 11 rows (header: number, startTime, endTime, result, tgtOnTime, goCueTime,
    tgtCorners, tgtCtr, tgtDir, isCatch, adapt); there is NO tgtID and NO bumpTime row;
  * tgtDir is in DEGREES here (0 = right, 90 = up, counter-clockwise; Chewie's is radians);
  * no movement- or force-onset field (README: force onset must be computed).
Rows are looked up by header name, never by position.

Direction index 0..7 = 0°, 45°, ... counter-clockwise, as in irp.data.

Phase 1 (audit): read_behaviour reads the trial table, cursor, force, channel names and the spike count per
channel (length of each `spikes` cell); it does not read spike_counts.

Phase 2 (decisions of 2026-12-21, research log): select_trials (behaviour only) and load_session:

    successful ('R'), target on the 8-direction grid, go cue present
      ─► endpoint-vs-label check (hold-period cursor endpoint, > 33.75° off: drop)
      ─► onset = Study 1 rule on CURSOR SPEED (irp.data.find_onsets / valid_onsets)
      ─► window onset − 300 → + 700 ms (+ 3 history bins) inside the trial (else dropped and counted)
      ─► bin spikes of the 85 common electrodes; target V = 2-D FORCE minus the trial's centre-hold baseline
         (mean force in [go − 200 ms, go): the centre hold is ≥ 0.2 s in this task, README)

Final sessions are refused by irp.model.load (sessions.check_not_final: Jango until FROZEN_v2.md is frozen).
"""
from functools import lru_cache
from pathlib import Path

import h5py
import numpy as np

from irp import data, sessions
from irp.trajectories import chronological_halves

N_DIRS = data.N_DIRS
MIN_PER_DIR_HALF = 12        # rule (research log 2026-12-21): >= 12 successful trials per direction per half
GRID_TOL_DEG = 1.0           # a target angle counts as one of the 8 outer directions if within 1° of k·45°
END_WIN_S = (0.5, 0.1)       # endpoint = mean position in [end − 0.5 s, end − 0.1 s] (hold period)
N_DEV = 4                    # development sessions after the source


# ---------------------------------------------------------------- reading
def _cell(f, ref):
    """One trial_info_table cell: a string for char cells, else a flat float array."""
    d = f[ref]
    if d.attrs.get("MATLAB_class") == b"char":
        return data.to_str(d)
    return np.asarray(d[()], dtype=float).ravel()


def _scalar(f, ref) -> float:
    v = _cell(f, ref)
    return float(v[0]) if len(v) else np.nan


def read_behaviour(path, count_spikes=True) -> dict:
    """Trial table, cursor, force, channel names and per-channel spike counts of one Jango session.
    count_spikes=False never opens `spikes` (n_spikes = None): for counts that must use behaviour only."""
    path = Path(path)
    with h5py.File(path, "r") as f:
        x = f["xds"]
        header = [data.to_str(f[r]) for r in x["trial_info_table_header"][()].ravel()]
        table = x["trial_info_table"]
        row = {name: i for i, name in enumerate(header[: table.shape[0]])}

        def col(name, scalar=True):
            refs = table[row[name], :]
            return np.array([_scalar(f, r) for r in refs]) if scalar else np.array([_cell(f, r) for r in refs])

        meta = {}
        for k in x["meta"].keys():
            d = x["meta"][k]
            if isinstance(d, h5py.Dataset) and d.dtype != object:
                meta[k] = data.to_str(d) if d.attrs.get("MATLAB_class") == b"char" else d[()].ravel().tolist()
        t = x["time_frame"][0, :]
        dt = float(x["bin_width"][0, 0])
        out = dict(
            name=path.stem, fields=sorted(x.keys()), header=header, meta=meta,
            t=t, dt=dt, duration=float(t[-1] - t[0] + dt),
            pos=x["curs_p"][()], vel=x["curs_v"][()],
            force=x["force"][()] if "force" in x else None,
            result=np.array(list(data.to_str(x["trial_result"]))),
            start=x["trial_start_time"][0, :], go=x["trial_gocue_time"][0, :], end=x["trial_end_time"][0, :],
            tgt_on=col("tgtOnTime"), tgt_dir_deg=col("tgtDir"),
            tgt_ctr=np.vstack(col("tgtCtr", scalar=False)),
            corners=x["trial_target_corners"][()].T,
            is_catch=col("isCatch") if "isCatch" in row else None,
            unit_names=[data.to_str(f[r]) for r in x["unit_names"][()].ravel()],
            emg_names=[data.to_str(f[r]) for r in x["EMG_names"][()].ravel()] if "EMG_names" in x else [],
            n_spikes=np.array([f[r].size for r in x["spikes"][()].ravel()]) if count_spikes else None,
            flags={k: float(x[k][()].ravel()[0]) for k in x.keys() if k.startswith("has_")},
        )
    return out


# ---------------------------------------------------------------- labels and counts
def direction_from_deg(deg) -> tuple:
    """(direction index 0..7, on_grid) from tgtDir in degrees. on_grid = within GRID_TOL_DEG of k·45°."""
    deg = np.asarray(deg, dtype=float)
    k = np.round(deg / 45.0)
    on_grid = np.isfinite(deg) & (np.abs(deg - 45.0 * k) <= GRID_TOL_DEG)
    idx = np.where(on_grid, k, 0).astype(int) % N_DIRS
    return idx, on_grid


def successful(b) -> np.ndarray:
    """Successful trials = reward result code 'R' (rule, research log 2026-12-21)."""
    return b["result"] == "R"


def half_counts(direction) -> np.ndarray:
    """(8, 2) trials per direction in the calibration half (first ⌊n/2⌋) and the test half, in time order."""
    cal, test = chronological_halves(len(direction))
    return np.column_stack([np.bincount(direction[cal], minlength=N_DIRS),
                            np.bincount(direction[test], minlength=N_DIRS)])


def endpoints(t, sig, start_times, end_times, win=END_WIN_S) -> np.ndarray:
    """(n, 2) displacement: mean signal in [end − win[0], end − win[1]] minus the value at the start time."""
    out = np.full((len(end_times), 2), np.nan)
    for i, (s, e) in enumerate(zip(start_times, end_times)):
        if not (np.isfinite(s) and np.isfinite(e)):
            continue
        a, b = np.searchsorted(t, [e - win[0], e - win[1]])
        if b > a:
            out[i] = sig[:, a:b].mean(1) - sig[:, min(np.searchsorted(t, s), sig.shape[1] - 1)]
    return out


def label_agreement(direction, disp) -> dict:
    """Endpoint-vs-label check (as CLAUDE.md decision 3): fitted 2x2 map R², and trials > 33.75° off."""
    ok = np.all(np.isfinite(disp), axis=1)
    A, r2 = data.fit_frame_map(direction[ok], disp[ok])
    bad = data.flag_mislabelled(direction[ok], disp[ok])
    return dict(map=A, r2=r2, n_checked=int(ok.sum()), n_mismatch=int(bad.sum()))


# ---------------------------------------------------------------- rule
def session_checks(b) -> dict:
    """The five data checks of the 2026-12-21 rule for one session (file loading = check 1, done by the caller)."""
    succ = successful(b)
    direction, on_grid = direction_from_deg(b["tgt_dir_deg"])
    labels_ok = bool(succ.sum() > 0 and np.all(np.isfinite(b["tgt_dir_deg"][succ])))
    d = direction[succ & on_grid]                 # off-grid targets (not one of the 8 outer ones) are dropped
    counts = half_counts(d)
    return dict(
        trials_labels_readable=labels_ok,
        n_off_grid=int((succ & ~on_grid).sum()),
        eight_directions=bool(len(np.unique(d)) == N_DIRS),
        channels_present=len(b["unit_names"]) > 0,
        min_per_dir_half=int(counts.min()),
        enough_per_dir_half=bool(counts.min() >= MIN_PER_DIR_HALF),
        counts=counts,
    )


def passes(checks) -> bool:
    return all(checks[k] for k in ("trials_labels_readable", "eight_directions", "channels_present",
                                   "enough_per_dir_half"))


def assign_roles(names, passed) -> dict:
    """Roles among passing sessions by date (file name order): source = earliest, development = next N_DEV,
    final = the rest. Returns None if fewer than N_DEV + 2 sessions pass (rule: no roles then)."""
    ok = sorted(n for n, p in zip(names, passed) if p)
    if len(ok) < N_DEV + 2:
        return None
    return dict(source=ok[0], development=ok[1:1 + N_DEV], final=ok[1 + N_DEV:])


# ---------------------------------------------------------------- phase 2: trials, windows, binned sessions
BASELINE_MS = 200            # centre-hold baseline = mean force in [go − 200 ms, go)


@lru_cache(maxsize=4)
def common_channels(root, monkey="Jango") -> list:
    """Electrodes present in every session of the monkey with a role (source, development, final), by name."""
    names = [sessions.source(monkey)] + sessions.development(monkey) + sessions.final(monkey)
    return tuple(data.common_channels([next(Path(root).rglob(f"{n}.mat")) for n in names]))


def baseline(t, sig, go, ms=BASELINE_MS) -> np.ndarray:
    """(n, 2) mean of sig (2, T) in [go − ms, go) per trial; NaN where go is missing."""
    out = np.full((len(go), 2), np.nan)
    for i, g in enumerate(go):
        if np.isfinite(g):
            a, b = np.searchsorted(t, [g - ms / 1000, g])
            if b > a:
                out[i] = sig[:, a:b].mean(1)
    return out


CTR_TOL = 0.5                # a target entry is corrupted if its distance is > 0.5 from the session median


def corrupted_target(b) -> np.ndarray:
    """Successful trials whose target centre is not at the session's target distance (Spike; research log
    2026-12-22). The median is over successful trials."""
    succ, radius = successful(b), np.hypot(*b["tgt_ctr"].T)
    return succ & ~(np.abs(radius - np.nanmedian(radius[succ])) <= CTR_TOL)


def select_trials(path, bin_ms=data.BIN_MS, pre_ms=data.PRE_MS, post_ms=data.POST_MS,
                  hist_bins=data.HIST_BINS, drop_corrupted=False, count_spikes=True) -> dict:
    """Behaviour-only trial selection for a Jango session (never reads spike_counts). Same return layout as
    irp.data.select_trials (direction, trial_id, onset of kept trials in time order; b, s0, step, length,
    n_hist, n_win; info with drop counts)."""
    path = Path(path)
    name, monkey, date = data.parse_name(path)
    b = read_behaviour(path, count_spikes)
    t, dt = b["t"], b["dt"]
    step = int(round(bin_ms / 1000 / dt))
    info = dict(n_trials=len(b["result"]))

    succ = successful(b)
    info["dropped_not_rewarded"] = int((~succ).sum())
    direction, on_grid = direction_from_deg(b["tgt_dir_deg"])
    info["dropped_off_grid"] = int((succ & ~on_grid).sum())
    base = succ & on_grid
    has_go = np.isfinite(b["go"])
    info["dropped_no_go"] = int((base & ~has_go).sum())
    base &= has_go
    if drop_corrupted:                                          # Spike only (irp.spike)
        corrupt = corrupted_target(b)
        info["dropped_corrupted_target"] = int((base & corrupt).sum())
        base &= ~corrupt
    keep = base.copy()

    idx = np.where(base)[0]                                     # endpoint vs label (decision 3 method)
    disp = endpoints(t, b["pos"], b["go"][idx], b["end"][idx])
    ok = np.all(np.isfinite(disp), axis=1)
    _A, r2 = data.fit_frame_map(direction[idx][ok], disp[ok])
    info["label_r2"] = round(r2, 4)
    bad = np.zeros(len(succ), bool)
    bad[idx[ok]] = data.flag_mislabelled(direction[idx][ok], disp[ok])
    info["dropped_label_mismatch"] = int((keep & bad).sum())
    keep &= ~bad

    onset, peak = data.find_onsets(t, b["vel"], b["go"])         # Study 1 onset rule on cursor speed
    valid = data.valid_onsets(onset, peak, b["go"], base)
    info["dropped_no_onset"] = int((keep & ~valid).sum())
    keep &= valid

    n_hist, n_win = hist_bins, (pre_ms + post_ms) // bin_ms
    s0, length, inside, spans_gap, n_gaps = data.window_bounds(t, dt, onset, b["start"], b["end"], step, n_hist,
                                                               pre_ms, bin_ms, n_win)
    info["dropped_window_outside_trial"] = int((keep & ~inside).sum())
    keep &= inside
    info["n_time_discontinuities"] = n_gaps
    info["dropped_time_gap"] = int((keep & spans_gap).sum())
    keep &= ~spans_gap

    ids = np.where(keep)[0]
    return dict(name=name, monkey=monkey, date=date, direction=direction[ids], trial_id=ids, onset=onset[ids],
                b=b, s0=s0, step=step, length=length, n_hist=n_hist, n_win=n_win, info=info)


def load_session(path, channels, bin_ms=data.BIN_MS, pre_ms=data.PRE_MS, post_ms=data.POST_MS,
                 hist_bins=data.HIST_BINS, drop_corrupted=False, target="force") -> data.Session:
    """Onset-aligned binned trials as an irp.data.Session; V = target minus centre-hold baseline (n, W, 2), with
    target = "force" (Jango) or "pos" (cursor position; Spike, see irp.spike).
    Call through irp.model.load (it applies the final-session guard first)."""
    path = Path(path)
    sel = select_trials(path, bin_ms, pre_ms, post_ms, hist_bins, drop_corrupted)
    b, ids = sel["b"], sel["trial_id"]
    missing = [c for c in channels if c not in b["unit_names"]]
    if missing:
        raise KeyError(f"{sel['name']}: channels not in file: {missing}")
    col = np.array([b["unit_names"].index(c) for c in channels])
    X, F = data.cut_and_bin(path, sel["s0"][ids], sel["step"], sel["length"], sel["n_hist"], sel["n_win"], col,
                            b[target])
    base = baseline(b["t"], b[target], b["go"][ids])
    V = (F - base[:, None, :]).astype(np.float32)
    bin_start_ms, is_movement = data.bin_layout(sel["n_hist"], bin_ms, pre_ms, post_ms)
    info = dict(sel["info"], n_kept=len(ids), bin_ms=bin_ms, pre_ms=pre_ms, post_ms=post_ms,
                n_channels=len(channels), target=f"{dict(force='force', pos='cursor position')[target]} − centre-hold baseline",
                trials_per_direction=np.bincount(sel["direction"], minlength=N_DIRS).tolist())
    return data.Session(name=sel["name"], monkey=sel["monkey"], date=sel["date"], X=X, V=V,
                        direction=sel["direction"], trial_id=ids, go_time=b["go"][ids], onset_time=sel["onset"],
                        is_movement=is_movement, bin_start_ms=bin_start_ms, n_hist=sel["n_hist"],
                        channels=list(channels), info=info)
