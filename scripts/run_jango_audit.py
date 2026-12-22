"""Study 2, phase 1: Jango ISO 2015 data audit and session roles (metadata and data quality only).

Applies the rule written in docs/research_log.md (2026-12-21, commit 0bee8e0) BEFORE any file was loaded.
No decoder, drift, harm or score is computed. Spike data are used only for the mean firing rate per channel
(spike count / session duration; spike_counts is never read).

Writes results/jango_audit/:
  audit.csv              one row per session: checks, pass/fail, counts, timing, behaviour, channels, rates
  direction_counts.csv   session x direction x half (successful trials)
  channel_rates.csv      session x channel mean firing rate (Hz)
  field_diff.csv         xds fields and trial-table header: Jango vs Chewie source
  session_roles.csv      the rule's roles
  summary.txt
and docs/figures/jango_audit_counts.png (per-direction counts per half, with the 12-trial line).

Usage:  python scripts/run_jango_audit.py
"""
import shutil

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import data, jango, sessions
from irp.paths import REPO_ROOT, load_paths

FOLDER = "Jango_ISO_2015"


def chewie_reference(root):
    """Field list and trial-table header of the Chewie source session (metadata only)."""
    path = next(root.rglob(f"{sessions.source('Chewie')}.mat"))
    with h5py.File(path, "r") as f:
        x = f["xds"]
        return sorted(x.keys()), [data.to_str(f[r]) for r in x["trial_info_table_header"][()].ravel()]


def pct(v, q):
    if v is None:                                            # field absent (e.g. no force in Spike 08-21)
        return np.nan
    v = v[np.isfinite(v)]
    return float(np.percentile(v, q)) if len(v) else np.nan


def audit_one(path):
    """(audit row, counts (8, 2), per-channel rates, fields, header) for one session."""
    row = dict(session=path.stem, date=sessions.date_of(path.stem))
    try:
        b = jango.read_behaviour(path)
    except Exception as e:                                   # check 1: file loads
        row.update(loads=False, error=repr(e), passes=False, failed="loads")
        return row, None, None, None, None
    row["loads"] = True
    c = jango.session_checks(b)
    succ = jango.successful(b)
    direction, on_grid = jango.direction_from_deg(b["tgt_dir_deg"])
    res = pd.Series(b["result"]).value_counts().to_dict()
    rates = b["n_spikes"] / b["duration"]
    fx, fy = b["force"] if b["force"] is not None else (None, None)

    # label vs behaviour (data quality only; not part of the rule)
    s = succ & on_grid
    cur = jango.endpoints(b["t"], b["pos"], b["go"][s], b["end"][s])
    la = jango.label_agreement(direction[s], cur)
    lf = jango.label_agreement(direction[s], jango.endpoints(b["t"], b["force"], b["go"][s], b["end"][s])) \
        if b["force"] is not None else dict(r2=np.nan, n_mismatch=np.nan)
    ctr_ang = np.degrees(np.arctan2(b["tgt_ctr"][:, 1], b["tgt_ctr"][:, 0]))
    ctr_vs_dir = np.abs((ctr_ang - b["tgt_dir_deg"] + 180) % 360 - 180)

    failed = [k for k in ("trials_labels_readable", "eight_directions", "channels_present", "enough_per_dir_half")
              if not c[k]]
    row.update(
        passes=jango.passes(c), failed=";".join(failed),
        n_trials=len(b["result"]), n_R=res.get("R", 0), n_A=res.get("A", 0), n_F=res.get("F", 0),
        n_I=res.get("I", 0), n_success_on_grid=int(s.sum()), n_success_off_grid_dropped=c["n_off_grid"],
        n_dirs=len(np.unique(direction[s])), min_per_dir_half=c["min_per_dir_half"],
        min_calib_half=int(c["counts"][:, 0].min()), min_test_half=int(c["counts"][:, 1].min()),
        tgt_dirs_deg=" ".join(str(int(v)) for v in np.unique(b["tgt_dir_deg"][s])),
        tgt_radius=float(np.median(np.hypot(*b["tgt_ctr"][s].T))),
        tgtctr_vs_tgtdir_max_deg=float(np.nanmax(ctr_vs_dir[s])),
        n_catch=int(np.nansum(b["is_catch"])) if b["is_catch"] is not None else np.nan,
        go_nan_in_R=int(np.isnan(b["go"][succ]).sum()),
        go_minus_tgton_ms_median=1000 * pct(b["go"][succ] - b["tgt_on"][succ], 50),
        go_to_end_s_p5=pct(b["end"][succ] - b["go"][succ], 5),
        go_to_end_s_median=pct(b["end"][succ] - b["go"][succ], 50),
        go_to_end_s_p95=pct(b["end"][succ] - b["go"][succ], 95),
        time_gaps=len(data.find_discontinuities(b["t"], b["dt"])), bin_width_ms=1000 * b["dt"],
        duration_s=b["duration"],
        has_force=b["flags"].get("has_force"), has_cursor=b["flags"].get("has_cursor"),
        has_EMG=b["flags"].get("has_EMG"), n_emg=len(b["emg_names"]),
        force_p1_x=pct(fx, 1), force_p99_x=pct(fx, 99),
        force_median_x=pct(fx, 50), force_median_y=pct(fy, 50),
        curs_p_p1_x=pct(b["pos"][0], 1), curs_p_p99_x=pct(b["pos"][0], 99),
        cursor_label_r2=la["r2"], cursor_label_mismatch=la["n_mismatch"],
        cursor_disp_per_target_dir=float(np.sqrt(abs(np.linalg.det(la["map"])))),
        force_label_r2=lf["r2"], force_label_mismatch=lf["n_mismatch"],
        n_channels=len(b["unit_names"]), rate_median_hz=float(np.median(rates)),
        rate_min_hz=float(rates.min()), rate_max_hz=float(rates.max()),
        n_channels_below_1hz=int((rates < 1).sum()), n_channels_zero=int((b["n_spikes"] == 0).sum()),
        task=b["meta"].get("task"), cds_name=b["meta"].get("cdsName"),
    )
    chan = pd.DataFrame(dict(session=path.stem, channel=b["unit_names"], rate_hz=rates))
    return row, c["counts"], chan, b["fields"], b["header"]


def figure(counts, rows, out, title="Jango ISO 2015"):
    names = [r["session"] for r in rows if counts.get(r["session"]) is not None]
    fig, axes = plt.subplots(1, 2, figsize=(12, 6), sharey=True)
    for h, ax in enumerate(axes):
        M = np.array([counts[n][:, h] for n in names])
        im = ax.imshow(M, cmap="viridis", aspect="auto", vmin=0, vmax=M.max())
        for i in range(M.shape[0]):
            for j in range(M.shape[1]):
                ax.text(j, i, M[i, j], ha="center", va="center", fontsize=7,
                        color="red" if M[i, j] < jango.MIN_PER_DIR_HALF else "white")
        ax.set_xticks(range(8), [f"{45 * k}°" for k in range(8)])
        ax.set_title(["calibration half (first ⌊n/2⌋)", "test half"][h])
    axes[0].set_yticks(range(len(names)), [n.split("_")[1] for n in names], fontsize=8)
    fig.colorbar(im, ax=axes, shrink=0.6, label="successful trials")
    fig.suptitle(f"{title}: successful trials per direction and half (red = below {jango.MIN_PER_DIR_HALF})")
    fig.savefig(out, dpi=130, bbox_inches="tight")
    plt.close(fig)


def main():
    paths = load_paths()
    root = paths["data_root"]
    out = paths["results_root"] / "jango_audit"
    out.mkdir(parents=True, exist_ok=True)
    files = sorted((root / FOLDER).glob("Jango_*.mat"))
    print(f"{len(files)} Jango files")

    rows, counts, chans, fields, headers = [], {}, [], {}, {}
    for p in files:
        row, cnt, chan, flds, hdr = audit_one(p)
        rows.append(row)
        counts[p.stem] = cnt
        if chan is not None:
            chans.append(chan)
            fields[p.stem], headers[p.stem] = flds, hdr
        print(f"  {p.stem}: passes={row['passes']} min/dir/half={row.get('min_per_dir_half')} "
              f"R={row.get('n_R')} ch={row.get('n_channels')}")
    audit = pd.DataFrame(rows)
    audit.to_csv(out / "audit.csv", index=False)

    dc = [dict(session=n, direction=d, angle_deg=45 * d, half=["calibration", "test"][h], n=int(c[d, h]))
          for n, c in counts.items() if c is not None for d in range(8) for h in range(2)]
    pd.DataFrame(dc).to_csv(out / "direction_counts.csv", index=False)
    chan_df = pd.concat(chans)
    chan_df.to_csv(out / "channel_rates.csv", index=False)

    # field differences vs Chewie
    ch_fields, ch_header = chewie_reference(root)
    j_fields = sorted(set.union(*map(set, fields.values())))
    all_same_fields = all(f == fields[files[0].stem] for f in fields.values())
    all_same_header = all(h == headers[files[0].stem] for h in headers.values())
    j_header = headers[files[0].stem]
    fd = [dict(kind="xds field", name=k, chewie=k in ch_fields, jango=k in j_fields)
          for k in sorted(set(ch_fields) | set(j_fields))]
    fd += [dict(kind="trial table row", name=k, chewie=k in ch_header, jango=k in j_header)
           for k in list(dict.fromkeys(ch_header + j_header))]
    pd.DataFrame(fd).to_csv(out / "field_diff.csv", index=False)

    # channels common to passing sessions (matched by name)
    passed = audit["passes"].fillna(False).tolist()
    ok_names = [n for n, p in zip(audit["session"], passed) if p]
    common = set.intersection(*[set(chan_df.loc[chan_df.session == n, "channel"]) for n in ok_names]) \
        if ok_names else set()

    # roles
    roles = jango.assign_roles(audit["session"].tolist(), passed)
    rr = []
    for n, p, fail in zip(audit["session"], passed, audit["failed"].fillna("")):
        role = "excluded" if not p else ("unassigned" if roles is None else
                                         "source" if n == roles["source"] else
                                         "development" if n in roles["development"] else "final")
        rr.append(dict(session=n, date=sessions.date_of(n), passes=p, failed=fail, role=role,
                       role_in_sessions_py=sessions.role(n)))
    pd.DataFrame(rr).to_csv(out / "session_roles.csv", index=False)

    figure(counts, rows, out / "jango_audit_counts.png")
    shutil.copy(out / "jango_audit_counts.png", REPO_ROOT / "docs" / "figures" / "jango_audit_counts.png")

    a = audit[audit["loads"]]
    lines = [
        "Study 2, phase 1: Jango ISO 2015 audit (metadata and data quality only; no outcomes)",
        f"files: {len(files)}; load: {int(audit['loads'].sum())}; pass all checks: {sum(passed)}",
        "failed: " + "; ".join(f"{r.session} ({r.failed}, min/dir/half {r.min_per_dir_half})"
                               for r in audit.itertuples() if not r.passes),
        f"same xds fields in all sessions: {all_same_fields}; same trial-table header: {all_same_header}",
        f"Jango-only fields: {sorted(set(j_fields) - set(ch_fields))}",
        f"Chewie-only fields: {sorted(set(ch_fields) - set(j_fields))}",
        f"trial-table rows only in Chewie: {[k for k in ch_header if k not in j_header]}",
        f"trial-table rows only in Jango: {[k for k in j_header if k not in ch_header]}",
        f"successful (R) trials per session: {a.n_R.min()}-{a.n_R.max()}; min per direction per half "
        f"{a.min_per_dir_half.min()}-{a.min_per_dir_half.max()}",
        f"target angles (deg): {sorted(set(' '.join(a.tgt_dirs_deg).split()), key=float)}; "
        f"radius {a.tgt_radius.min():.2f}-{a.tgt_radius.max():.2f}; tgtCtr vs tgtDir max diff "
        f"{a.tgtctr_vs_tgtdir_max_deg.max():.3f} deg",
        f"go cue NaN among R trials: {a.go_nan_in_R.sum()} in total; go - tgtOn median "
        f"{a.go_minus_tgton_ms_median.min():.1f}-{a.go_minus_tgton_ms_median.max():.1f} ms; go->end median "
        f"{a.go_to_end_s_median.min():.2f}-{a.go_to_end_s_median.max():.2f} s",
        f"time gaps: {a.time_gaps.sum()}; bin width {a.bin_width_ms.unique()} ms; duration "
        f"{a.duration_s.min():.0f}-{a.duration_s.max():.0f} s",
        f"cursor endpoint vs label: R2 {a.cursor_label_r2.min():.3f}-{a.cursor_label_r2.max():.3f}, "
        f"mismatches {int(a.cursor_label_mismatch.sum())}; endpoint displacement {a.cursor_disp_per_target_dir.min():.2f}-"
        f"{a.cursor_disp_per_target_dir.max():.2f} cursor units (targets at radius 10)",
        f"successful trials with an off-grid target (dropped): {int(a.n_success_off_grid_dropped.sum())} "
        f"({', '.join(a.session[a.n_success_off_grid_dropped > 0])})",
        f"force endpoint vs label: R2 {a.force_label_r2.min():.3f}-{a.force_label_r2.max():.3f}, "
        f"mismatches {int(a.force_label_mismatch.sum())}; force median offset x "
        f"{a.force_median_x.min():.0f}..{a.force_median_x.max():.0f}, y {a.force_median_y.min():.0f}.."
        f"{a.force_median_y.max():.0f}",
        f"channels: {a.n_channels.min()}-{a.n_channels.max()}; common to passing sessions: {len(common)}; "
        f"median rate {a.rate_median_hz.min():.1f}-{a.rate_median_hz.max():.1f} Hz; channels < 1 Hz "
        f"{a.n_channels_below_1hz.min()}-{a.n_channels_below_1hz.max()}",
        f"EMG channels: {a.n_emg.min()}-{a.n_emg.max()}; catch trials: {a.n_catch.sum()}",
        "",
        "ROLES (rule of 2026-12-21, by date among passing sessions):",
    ]
    if roles is None:
        lines.append("  fewer than 6 sessions pass: NO ROLES ASSIGNED")
    else:
        lines += [f"  source: {roles['source']}", f"  development: {', '.join(roles['development'])}",
                  f"  final ({len(roles['final'])}): {', '.join(roles['final'])}"]
        lines.append("  sessions.py matches the rule: " + str(
            sessions.source("Jango") == roles["source"] and sessions.development("Jango") == roles["development"]
            and sessions.final("Jango") == roles["final"]) if "Jango" in sessions.ROLES else
            "  sessions.py has no Jango roles yet")
    text = "\n".join(lines)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
