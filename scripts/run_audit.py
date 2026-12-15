"""Audit every session with irp.data.load_session (the same cleaning used by all later steps).

Writes to results/audit/:
  audit.csv                one row per session (counts per filter stage, label shift, RT, rates, ...)
  budget_feasibility.csv   each target session x budget cell (16/32/64 trials x 2/4/8 directions)
  budget_summary.csv       per monkey and role: in how many sessions each cell is feasible
  session_roles.csv        proposed roles vs Methodology v5 Table 4, with flags
and docs/figures/audit_trials_per_direction.png (heatmap).

Halves: irp.trajectories.chronological_halves (calibration = first floor(n/2) kept trials, test = the rest).
Budget cell (total T, k directions) needs T/k trials in each chosen direction, from the calibration half.
  feasible_any  : every direction has >= T/k  (so ANY set of k directions works: adjacent, spread, random, planned)
  feasible_some : at least k directions have >= T/k  (only SOME direction sets work)

Usage:  python scripts/run_audit.py
"""
import csv
import shutil
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from irp import data
from irp.trajectories import chronological_halves
from irp.paths import REPO_ROOT, load_paths

BUDGET_TOTALS = (16, 32, 64)
BUDGET_DIRS = (2, 4, 8)

# Methodology v5, Table 4 (provisional roles)
TABLE4 = {
    "Chewie": dict(source="2016-09-27", dev=("2016-09-28", "2016-10-07"), final=("2016-10-11", "2016-11-04")),
    "Mihili": dict(source="2014-02-03", dev=None, final=("2014-02-11", "2014-03-07")),
}


def table4_role(monkey, date):
    t = TABLE4[monkey]
    if date == t["source"]:
        return "source"
    if t["dev"] and t["dev"][0] <= date <= t["dev"][1]:
        return "development"
    if t["final"][0] <= date <= t["final"][1]:
        return "final"
    return "unassigned"


def per_dir(direction):
    return np.bincount(direction, minlength=data.N_DIRS)


def audit_session(path, union):
    """One audit row (dict) plus per-direction counts of the calibration half."""
    name, monkey, date = data.parse_name(path)
    names = data.read_unit_names(path)
    row = dict(session=name, monkey=monkey, date=date, channels_in_file=len(names),
               missing_electrodes=" ".join(u for u in union if u not in names) or "-")
    try:
        s = data.load_session(path)
    except data.SessionExcluded as e:
        row.update(excluded=str(e))
        return row, None

    i = s.info
    n = len(s.direction)
    calib_idx, test_idx = chronological_halves(n)
    calib, test = s.direction[calib_idx], s.direction[test_idx]
    W = s.V.shape[1]
    row.update(
        excluded="",
        channels_used=i["n_channels"],
        label_r2=i["label_r2"],
        n_trials_file=i["n_trials"],
        drop_not_rewarded=i["dropped_not_rewarded"], drop_bump=i["dropped_bump"],
        drop_no_label=i["dropped_no_label"], drop_label_mismatch=i["dropped_label_mismatch"],
        drop_no_onset=i["dropped_no_onset"], drop_outside_trial=i["dropped_window_outside_trial"],
        n_time_gaps=i["n_time_discontinuities"], drop_time_gap=i["dropped_time_gap"],
        n_kept=n, n_calib_half=len(calib), n_test_half=len(test),
        median_rt_ms=round(float(np.median((s.onset_time - s.go_time) * 1000)), 1),
        mean_rate_hz=round(float(s.X[:, s.n_hist:].mean() / (i["bin_ms"] / 1000)), 2),
        vel_sd_x=round(float(s.V[..., 0].std()), 4), vel_sd_y=round(float(s.V[..., 1].std()), 4),
        vel_sd=round(float(np.sqrt(s.V.reshape(-1, 2).var(0).mean())), 4),
        bin_ms=i["bin_ms"], window_bins=W, hist_bins=s.n_hist,
    )
    for name_, d in (("all", s.direction), ("calib", calib), ("test", test)):
        c = per_dir(d)
        row[f"min_dir_{name_}"] = int(c.min())
        for k in range(data.N_DIRS):
            row[f"{name_}_d{45 * k}"] = int(c[k])
    return row, per_dir(calib)


def propose_roles(rows):
    """Source = earliest eligible; Chewie dev = Table 4 dev dates; final = the rest."""
    out = []
    for monkey in ("Chewie", "Mihili"):
        ms = sorted((r for r in rows if r["monkey"] == monkey), key=lambda r: r["date"])
        eligible = [r for r in ms if not r.get("excluded")]
        source = eligible[0]["date"] if eligible else None
        dev = TABLE4[monkey]["dev"]
        for r in ms:
            if r.get("excluded"):
                prop = "excluded"
            elif r["date"] == source:
                prop = "source"
            elif dev and dev[0] <= r["date"] <= dev[1]:
                prop = "development"
            else:
                prop = "final"
            t4 = table4_role(monkey, r["date"])
            notes = []
            if r.get("drop_label_mismatch"):
                notes.append(f"{r['drop_label_mismatch']} trial(s) dropped: reach disagrees with tgtID")
            if r["missing_electrodes"] != "-":
                notes.append(f"missing {r['missing_electrodes']}")
            if not r.get("excluded") and r["min_dir_calib"] < 8:
                notes.append(f"calib half min/direction {r['min_dir_calib']}")
            out.append(dict(session=r["session"], monkey=monkey, date=r["date"], role_table4=t4,
                            role_proposed=prop, differs_from_table4="YES" if prop != t4 else "",
                            n_kept=r.get("n_kept", 0), notes="; ".join(notes)))
    return out


def budget_tables(rows, calib_counts, roles):
    role_of = {r["session"]: r["role_proposed"] for r in roles}
    feas = []
    for r in rows:
        role = role_of[r["session"]]
        if role in ("source", "excluded"):
            continue
        c = np.sort(calib_counts[r["session"]])[::-1]
        for T in BUDGET_TOTALS:
            for k in BUDGET_DIRS:
                need = T / k
                feas.append(dict(session=r["session"], monkey=r["monkey"], role=role,
                                 total=T, n_dirs=k, per_dir_needed=need,
                                 calib_min_dir=int(c.min()), calib_kth_largest=int(c[k - 1]),
                                 feasible_any=bool(c.min() >= need), feasible_some=bool(c[k - 1] >= need)))
    summary = []
    for monkey in ("Chewie", "Mihili"):
        for role in ("development", "final"):
            sub = [f for f in feas if f["monkey"] == monkey and f["role"] == role]
            n_sess = len({f["session"] for f in sub})
            if not n_sess:
                continue
            for T in BUDGET_TOTALS:
                for k in BUDGET_DIRS:
                    cell = [f for f in sub if f["total"] == T and f["n_dirs"] == k]
                    any_n = sum(f["feasible_any"] for f in cell)
                    some_n = sum(f["feasible_some"] for f in cell)
                    summary.append(dict(monkey=monkey, role=role, total=T, n_dirs=k, per_dir_needed=T / k,
                                        sessions=n_sess, feasible_any_in=any_n, feasible_some_in=some_n,
                                        ALL_feasible_any="YES" if any_n == n_sess else "",
                                        ALL_feasible_some="YES" if some_n == n_sess else ""))
    return feas, summary


def write_csv(path, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def plot_heatmap(rows, roles, out_path):
    """Kept trials per direction: whole session, calibration half, test half."""
    role_of = {r["session"]: r["role_proposed"] for r in roles}
    ok = [r for r in rows if not r.get("excluded")]
    abbrev = {"source": "S", "development": "D", "final": "F"}
    labels = [f"{r['monkey']} {r['date'][5:]} ({abbrev[role_of[r['session']]]})" for r in ok]
    fig, axes = plt.subplots(1, 3, figsize=(15, 9), sharey=True)
    mats = {p: np.array([[r[f"{p}_d{45 * k}"] for k in range(data.N_DIRS)] for r in ok])
            for p in ("all", "calib", "test")}
    half_max = max(mats["calib"].max(), mats["test"].max())    # both halves share one scale
    for ax, part, title in zip(axes, ("all", "calib", "test"),
                               ("Whole session", "Calibration half (earlier)", "Test half (later)")):
        M = mats[part]
        vmax = M.max() if part == "all" else half_max
        im = ax.imshow(M, cmap="Blues", vmin=0, vmax=vmax, aspect="auto")
        for (i, j), v in np.ndenumerate(M):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=8,
                    color="white" if v > 0.6 * vmax else "#1f1f1f")
        n_chewie = sum(r["monkey"] == "Chewie" for r in ok)
        ax.axhline(n_chewie - 0.5, color="#1f1f1f", lw=1.5)
        ax.set_xticks(range(data.N_DIRS), [f"{45 * k}°" for k in range(data.N_DIRS)])
        ax.set_title(title)
        ax.set_xlabel("target direction")
        fig.colorbar(im, ax=ax, fraction=0.05, pad=0.02, label="kept trials")
    axes[0].set_yticks(range(len(ok)), labels, fontsize=8)
    fig.suptitle("Kept trials per direction (S = source, D = development, F = final)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def main():
    paths = load_paths()
    out_dir = paths["results_root"] / "audit"
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(paths["data_root"].rglob("Chewie_*.mat")) + sorted(paths["data_root"].rglob("Mihili_*.mat"))

    unions = {}
    for monkey in ("Chewie", "Mihili"):
        names = set().union(*(data.read_unit_names(p) for p in files if p.stem.startswith(monkey)))
        unions[monkey] = sorted(names, key=data.electrode_number)

    rows, calib_counts = [], {}
    for path in files:
        row, cc = audit_session(path, unions[path.stem.split("_")[0]])
        rows.append(row)
        if cc is not None:
            calib_counts[row["session"]] = cc
        print(f"{row['session']}: kept {row.get('n_kept', 'EXCLUDED')}, label R² {row.get('label_r2')}, "
              f"min/dir all {row.get('min_dir_all')} calib {row.get('min_dir_calib')}")

    roles = propose_roles(rows)
    feas, summary = budget_tables(rows, calib_counts, roles)
    write_csv(out_dir / "audit.csv", rows)
    write_csv(out_dir / "session_roles.csv", roles)
    write_csv(out_dir / "budget_feasibility.csv", feas)
    write_csv(out_dir / "budget_summary.csv", summary)
    fig_path = out_dir / "audit_trials_per_direction.png"
    plot_heatmap(rows, roles, fig_path)
    shutil.copy(fig_path, REPO_ROOT / "docs" / "figures" / fig_path.name)
    print(f"\nWrote audit.csv, session_roles.csv, budget_feasibility.csv, budget_summary.csv to {out_dir}")
    print(f"Figure copied to docs/figures/{fig_path.name}")
    print("Roles differing from Table 4:", Counter(r["differs_from_table4"] for r in roles))


if __name__ == "__main__":
    main()
