"""Study 3, phase 1: Spike ISO 2012 data audit and session roles (metadata and data quality only).

Applies the rule written in docs/research_log.md (2026-12-22, commit bfbdce8) BEFORE any file was loaded.
No decoder, drift, harm or score is computed. Spike data are used only for the mean firing rate per channel
(spike count / session duration; spike_counts is never read). The per-session audit is Jango's, unchanged
(run_jango_audit.audit_one); extra_one adds checks for things that differ in these files.

Writes results/spike_audit/:
  audit.csv              one row per session: checks, pass/fail, counts, timing, behaviour, channels, rates
  extra.csv              target layout, unreadable target centres, force-vs-cursor map, meta, and the trials that
                         Jango's frozen behaviour-only selection (jango.select_trials) would keep (NOT part of the rule)
  direction_counts.csv   session x direction x half (successful trials)
  channel_rates.csv      session x channel mean firing rate (Hz)
  field_diff.csv         xds fields, trial-table header and meta fields: Jango source vs Spike
  session_roles.csv      the rule's roles
  summary.txt
and docs/figures/spike_audit_counts.png, spike_audit_quality.png.

Usage:  python scripts/run_spike_audit.py
"""
import shutil
from concurrent.futures import ProcessPoolExecutor

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from run_jango_audit import audit_one, figure

from irp import data, jango, sessions
from irp.paths import REPO_ROOT, load_paths

FOLDER = "Spike_ISO_2012_test/Spike_ISO_2012"
WORKERS = 4
POST_MS = (700, 600, 500)    # window end after onset (ms) for the trial-fit comparison
CTR_TOL = 0.5                # a target centre is "readable" if its radius is within 0.5 of the session's median


def force_cursor_map(b):
    """Affine map force = A · cursor + c over the whole session (every 20th sample), per force axis: R² (NaN-free),
    SD, and the gain on the matching cursor axis (the diagonal of A)."""
    keys = [f"{k}_{a}" for k in ("force_cursor_r2", "force_sd", "force_per_cursor") for a in "xy"]
    if b["force"] is None:
        return dict.fromkeys(keys, np.nan)
    P, F = b["pos"][:, ::20].T, b["force"][:, ::20].T
    X = np.column_stack([P, np.ones(len(P))])
    W = np.linalg.lstsq(X, F, rcond=None)[0]
    r2 = 1 - ((F - X @ W) ** 2).sum(0) / ((F - F.mean(0)) ** 2).sum(0)
    return dict(zip(keys, map(float, [*r2, *F.std(0), W[0, 0], W[1, 1]])))


def extra_one(path):
    """Checks for Spike's differences, plus the trial counts of Jango's frozen selection. Behaviour only."""
    b = jango.read_behaviour(path)
    succ = jango.successful(b)
    radius = np.hypot(*b["tgt_ctr"].T)
    med = np.median(radius[succ])
    bad = succ & ~(np.abs(radius - med) <= CTR_TOL)
    direction, on_grid = jango.direction_from_deg(b["tgt_dir_deg"])
    idx = np.where(succ & on_grid)[0]                             # same endpoint check as audit_one
    disp = jango.endpoints(b["t"], b["pos"], b["go"][idx], b["end"][idx])
    fin = np.all(np.isfinite(disp), axis=1)
    off = np.zeros(len(succ), bool)
    off[idx[fin]] = data.flag_mislabelled(direction[idx][fin], disp[fin])
    good = succ & on_grid & ~bad                                  # would dropping corrupted targets change the rule?
    side = np.abs(b["corners"][:, 0] - b["corners"][:, 2])
    y, m, d = b["meta"]["dateTime"].split()[0].split("/")
    row = dict(session=path.stem, target_radius=float(med), target_side=float(np.median(side[succ])),
               n_R_bad_target_centre=int(bad.sum()), bad_centre_trials=" ".join(map(str, np.where(bad)[0])),
               n_bad_centre_uncaught=int((bad & on_grid & ~off).sum()),
               min_half_without_bad=int(jango.half_counts(direction[good]).min()),
               label_mismatch_trials=" ".join(map(str, np.where(off)[0])),
               has_force_field=b["force"] is not None, **force_cursor_map(b),
               start_to_go_s_p5=float(np.nanpercentile((b["go"] - b["start"])[succ], 5)),
               meta_date_matches=f"{y}-{int(m):02d}-{int(d):02d}" == sessions.date_of(path.stem),
               raw_file=b["meta"]["rawFileName"], data_source=b["meta"]["dataSource"])
    for post in POST_MS:                                          # 700 = Jango's frozen window; others for comparison
        sel = jango.select_trials(path, post_ms=post)
        cnt = jango.half_counts(sel["direction"])
        if post == 700:
            row.update({k: v for k, v in sel["info"].items() if k.startswith("dropped")})
        row.update({f"out_{post}": sel["info"]["dropped_window_outside_trial"], f"kept_{post}": len(sel["direction"]),
                    f"min_calib_{post}": int(cnt[:, 0].min()), f"min_test_{post}": int(cnt[:, 1].min())})
    return row, dict(meta=sorted(b["meta"]))


def one(path):
    out = audit_one(path)
    return path.stem, out, extra_one(path) if out[0]["loads"] else (dict(session=path.stem), dict(meta=[]))


def quality_figure(audit, extra, out):
    """Rates, target radius and label mismatches per session, in date order."""
    lab = [d[5:] for d in audit["date"]]
    x, col = np.arange(len(lab)), np.where(audit["passes"], "tab:blue", "lightgray")
    fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    ax[0].bar(x, audit["rate_median_hz"], color=col)
    ax[0].set_ylabel("median rate (Hz)")
    ax[1].bar(x, extra["target_radius"], color=col)
    ax[1].set_ylabel("target distance\n(cursor units)")
    ax[2].bar(x - 0.2, audit["cursor_label_mismatch"], 0.4, color="tab:red", label="endpoint > 33.75° from label")
    ax[2].bar(x + 0.2, extra["n_R_bad_target_centre"], 0.4, color="tab:orange", label="corrupted target centre")
    ax[2].set_ylabel("rewarded trials")
    ax[2].legend(fontsize=8)
    ax[2].set_xticks(x, lab, rotation=45)
    fig.suptitle("Spike ISO 2012: data quality per session (blue = passes the rule, gray = fails)")
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def main():
    paths = load_paths()
    root, out = paths["data_root"], paths["results_root"] / "spike_audit"
    out.mkdir(parents=True, exist_ok=True)
    files = sorted((root / FOLDER).glob("Spike_*.mat"))
    dates = [sessions.date_of(p.stem) for p in files]
    if len(set(dates)) != len(dates):
        raise SystemExit("two files share a date: apply the rule (lower file number) before continuing")
    with ProcessPoolExecutor(WORKERS) as ex:
        res = list(ex.map(one, files))
    jb = jango.read_behaviour(next(root.rglob(f"{sessions.source('Jango')}.mat")))      # reference for field_diff

    audit = pd.DataFrame([r[1][0] for r in res])
    counts = {n: a[1] for n, a, _ in res}
    chan = pd.concat([a[2] for _, a, _ in res if a[2] is not None])
    extra = pd.DataFrame([e[0] for _, _, e in res])
    fields = {n: a[3] for n, a, _ in res if a[3] is not None}
    headers = {n: a[4] for n, a, _ in res if a[4] is not None}
    metas = {n: e[1]["meta"] for n, _, e in res}
    audit.to_csv(out / "audit.csv", index=False)
    extra.to_csv(out / "extra.csv", index=False)
    chan.to_csv(out / "channel_rates.csv", index=False)
    pd.DataFrame([dict(session=n, direction=d, angle_deg=45 * d, half=["calibration", "test"][h], n=int(c[d, h]))
                  for n, c in counts.items() if c is not None for d in range(8) for h in range(2)]
                 ).to_csv(out / "direction_counts.csv", index=False)
    fd = [dict(kind=kind, name=k, jango_source=k in ref, n_spike_sessions=sum(k in v for v in got.values()))
          for kind, ref, got in (("xds field", jb["fields"], fields), ("trial table header", jb["header"], headers),
                                 ("meta field", sorted(jb["meta"]), metas))
          for k in sorted(set(ref).union(*got.values()))]
    fd = pd.DataFrame(fd)
    fd.to_csv(out / "field_diff.csv", index=False)

    passed = audit["passes"].tolist()
    ok = [n for n, p in zip(audit["session"], passed) if p]
    common = set.intersection(*[set(chan.loc[chan.session == n, "channel"]) for n in ok])
    roles = jango.assign_roles(audit["session"].tolist(), passed)
    role = {n: "excluded" for n in audit["session"]}
    if roles:
        role.update({roles["source"]: "source"} | {n: "development" for n in roles["development"]}
                    | {n: "final" for n in roles["final"]})
    pd.DataFrame([dict(session=n, date=sessions.date_of(n), passes=p, failed=f, role=role[n],
                       role_in_sessions_py=sessions.role(n))
                  for n, p, f in zip(audit["session"], passed, audit["failed"])]
                 ).to_csv(out / "session_roles.csv", index=False)

    rows = [a[0] for _, a, _ in res]
    figure(counts, rows, out / "spike_audit_counts.png", title="Spike ISO 2012")
    quality_figure(audit, extra, out / "spike_audit_quality.png")
    for f in ("spike_audit_counts.png", "spike_audit_quality.png"):
        shutil.copy(out / f, REPO_ROOT / "docs" / "figures" / f)

    diff = fd[(fd.jango_source & (fd.n_spike_sessions < len(files))) | (~fd.jango_source & (fd.n_spike_sessions > 0))]
    show = audit.merge(extra, on="session").assign(role=[role[n] for n in audit["session"]])
    a_cols = ["date", "role", "failed", "n_R", "n_F", "min_calib_half", "min_test_half", "n_success_off_grid_dropped",
              "n_channels", "rate_median_hz", "rate_min_hz", "rate_max_hz", "n_channels_below_1hz",
              "cursor_label_r2", "cursor_label_mismatch", "go_nan_in_R"]
    b_cols = ["date", "tgt_radius", "target_side", "n_catch", "n_R_bad_target_centre", "n_bad_centre_uncaught",
              "min_half_without_bad", "cursor_disp_per_target_dir", "go_minus_tgton_ms_median", "start_to_go_s_p5", "go_to_end_s_median", "time_gaps",
              "duration_s"]
    f_cols = ["date", "has_force_field", "force_label_r2", "force_median_x", "force_median_y"] \
        + [c for c in extra if c.startswith(("force_cursor", "force_sd", "force_per"))]
    c_cols = ["date"] + [c for c in extra if c.startswith(("dropped", "out_", "kept", "min_calib_", "min_test_"))]
    lines = ["Study 3, phase 1: Spike ISO 2012 audit (metadata and data quality only; no outcomes)",
             f"files {len(files)}; load {int(audit['loads'].sum())}; pass {sum(passed)}; channels common to passing "
             f"sessions {len(common)}; meta date = file-name date in {int(extra['meta_date_matches'].sum())}",
             "", "differences from the Jango source file:", diff.to_string(index=False),
             "", "checks:", show[a_cols].round(3).to_string(index=False),
             "", "task and behaviour:", show[b_cols].round(3).to_string(index=False),
             "", "force signal (per axis; the cursor is an affine read-out of force):",
             show[f_cols].round(4).to_string(index=False),
             "", "Jango's frozen behaviour-only trial selection (not part of the rule), window end +700 (frozen), +600, +500 ms:",
             show[c_cols].to_string(index=False), "", "ROLES (rule of 2026-12-22, by date among passing sessions):"]
    if roles is None:
        lines.append("  fewer than 6 sessions pass: NO ROLES ASSIGNED")
    else:
        lines += [f"  source: {roles['source']}", f"  development: {', '.join(roles['development'])}",
                  f"  final ({len(roles['final'])}): {', '.join(roles['final'])}"]
        lines.append(f"  sessions.py matches the rule: {sessions.ROLES.get('Spike') == roles}")
    text = "\n".join(lines)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
