"""EXPLORATORY time trend (after all final results; changes no verdict): does D_s = H_spread4 − H_adjacent4 get more
negative with days since the source day? Rule: research log 2026-12-24 (fc38c9f, written before this script).

    python scripts/run_time_trend.py

Reads saved results only (frozen decoder settings): exploratory2/batches/*_dir.csv (Chewie, Mihili),
jango_ds and spike_ds (development, final), drift_size/ratios.csv; robustness_tuning/per_session.csv for check 2.
Outputs: results/time_trend/ (sessions.csv, checks.csv, trends.csv, descriptive.csv, summary.txt, config.json,
time_trend.png (copied to docs/figures/)).
"""
import json
import subprocess
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import layout_test as lt, sessions, time_trend as tt
from irp.paths import REPO_ROOT, load_paths

MONKEYS = ("Chewie", "Mihili", "Jango", "Spike")
ADAPTERS = ("means", "offset")
TOL = 1e-9
SETUP_CHANGE = ("Jango_20151029_001", "Jango_20151102_001")
BLUE, TEXT, MUTED, GRID = "#257de0", "#1f1f1f", "#6b6b6b", "#e6e6e6"


# ---------------------------------------------------------------- load
def saved_harm(res) -> pd.DataFrame:
    """One row per session: H_spread4 and H_adjacent4 of both adapters (× V_S, direction-balanced)."""
    parts = []
    for m in ("Chewie", "Mihili"):
        names = sessions.development(m) + sessions.final(m)
        d = pd.concat([pd.read_csv(res / "exploratory2" / "batches" / f"{n}_dir.csv") for n in names])
        parts.append(pd.DataFrame({f"H_{f} {k}": lt.family_harm(d, k, f) for k in ADAPTERS
                                   for f in ("spread4", "adjacent4")}))
    for role in ("development", "final"):
        j = pd.read_csv(res / "jango_ds" / role / "ds.csv")
        j = j[j.adapter.isin(ADAPTERS) & (j.family_a == "spread4") & (j.family_b == "adjacent4")]
        j = j.pivot(index="session", columns="adapter")
        parts.append(pd.DataFrame({f"H_{f} {k}": j[c][k] for k in ADAPTERS
                                   for f, c in (("spread4", "H_a"), ("adjacent4", "H_b"))}))
        s = pd.read_csv(res / "spike_ds" / role / "ds.csv").set_index("session")
        parts.append(s[[f"H_{f} {k}" for k in ADAPTERS for f in ("spread4", "adjacent4")]])
    h = pd.concat(parts)
    for k in ADAPTERS:
        h[f"D_s {k}"] = h[f"H_spread4 {k}"] - h[f"H_adjacent4 {k}"]
    return h.rename_axis("session")


def saved_drift(res) -> pd.DataFrame:
    """Population drift (excess over the within-day noise) and the saved days, one row per session."""
    parts = []
    for m in MONKEYS:
        for role in ("development", "final"):
            plan = dict(monkey=m, role=role)
            if m == "Mihili" and role == "development":
                continue
            r = pd.read_csv(sessions.out_dir(res, "drift_size", plan) / "ratios.csv")
            r = r[(r.measure == "pop") & (r.analysis == "unmatched")]
            parts.append(r.set_index("session")[["excess", "days_since_source"]])
    return pd.concat(parts).rename(columns={"excess": "drift", "days_since_source": "days_saved"})


def build(res) -> tuple:
    """Session table and the three checks of the rule."""
    harm, drift = saved_harm(res), saved_drift(res)
    want = [n for m in MONKEYS for n in sessions.development(m) + sessions.final(m)]
    same = sorted(harm.index) == sorted(want) and sorted(drift.index) == sorted(want)
    t = harm.join(drift).reindex(want)
    t.insert(0, "monkey", [sessions.monkey_of(n) for n in want])
    t.insert(1, "role", [sessions.role(n) for n in want])
    t.insert(2, "days", [sessions.days_since_source(n) for n in want])
    rob = pd.read_csv(res / "robustness_tuning" / "per_session.csv")
    rob = rob[rob.variant == "frozen"].set_index("session")
    fin = t[t.role == "final"]
    cols = [f"D_s {k}" for k in ADAPTERS]
    diff = float(np.abs(fin[cols] - rob[cols].reindex(fin.index)).to_numpy().max())      # NaN fails below
    checks = pd.DataFrame([
        dict(check="1 sessions = irp.sessions, no value missing", value=len(t), ok=same and not t.isna().any().any()),
        dict(check="2 D_s of the final sessions = saved (max |difference|)", value=diff, ok=diff <= TOL),
        dict(check="3 saved days = days_since_source (max |difference|)",
             value=float((t.days_saved - t.days).abs().max()), ok=bool((t.days_saved == t.days).all()))])
    return t.drop(columns="days_saved").reset_index(), checks


# ---------------------------------------------------------------- trends
def groups(t, x, y) -> dict:
    return {m: (g[x].to_numpy(), g[y].to_numpy()) for m, g in t.groupby("monkey", sort=False)}


def trend_rows(t, x, y, label) -> list:
    """One row per monkey plus the combined row."""
    r = tt.trend(groups(t, x, y))
    rows = [dict(set=label, x=x, y=y, monkey=m, n=len(v[0]), rho=r["rho"][m], p_negative=r["p"][m],
                 slope_per_10_days=tt.slope_per_10_days(*v) if x == "days" else np.nan, verdict="")
            for m, v in groups(t, x, y).items()]
    return rows + [dict(set=label, x=x, y=y, monkey="combined", n=len(t), rho=r["combined"], p_negative=r["p_negative"],
                        p_positive=r["p_positive"], monkeys_negative=r["n_negative"], verdict=r["verdict"])]


# ---------------------------------------------------------------- figure
def verdict_text(tr, k) -> str:
    """Verdict of the main set, marked NOT ROBUST if the final days alone give another one."""
    v = tr[(tr.y == f"D_s {k}") & (tr.monkey == "combined")].set_index("set").verdict
    a, b = v["all later days"], v["final days only"]
    return a if a == b else f"{a} - NOT ROBUST (final days only: {b})"


def figure(t, tr, path):
    """D_s against days: one row per adapter, one panel per monkey."""
    fig, axes = plt.subplots(2, 4, figsize=(15, 8), sharey="row", sharex="col")
    for row, k in zip(axes, ADAPTERS):
        main = tr[(tr.set == "all later days") & (tr.y == f"D_s {k}")].set_index("monkey")
        for ax, m in zip(row, MONKEYS):
            g = t[t.monkey == m]
            x = np.array([g.days.min(), g.days.max()])
            ax.plot(x, np.polyval(np.polyfit(g.days, g[f"D_s {k}"], 1), x), color=MUTED, lw=2, ls="--", zorder=2,
                    label="straight-line fit")
            for role, face, lab in (("development", "white", "development day"), ("final", BLUE, "final day")):
                q = g[g.role == role]
                ax.scatter(q.days, q[f"D_s {k}"], s=55, facecolor=face, edgecolor=BLUE, lw=1.6, zorder=3, label=lab)
            ax.axhline(0, color=TEXT, lw=1)
            ax.set_title(f"{m}: ρ = {main.rho[m]:+.2f}", fontsize=11, loc="left", color=TEXT)
            ax.grid(axis="y", color=GRID, lw=0.8)
            ax.set_axisbelow(True)
            ax.tick_params(colors=MUTED)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
        row[0].set_ylabel(f"{k} adapter\nspread − adjacent harm (× V_S)\nlower = spread wins by more", color=TEXT)
    for ax in axes[1]:
        ax.set_xlabel("days since the source day", color=TEXT)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False)
    c = tr[(tr.set == "all later days") & (tr.monkey == "combined")].set_index("y")
    lines = [f"{k}: mean ρ = {c.rho[f'D_s {k}']:+.2f}, p = {c.p_negative[f'D_s {k}']:.4f}, verdict {verdict_text(tr, k)}"
             for k in ADAPTERS]
    fig.suptitle("EXPLORATORY: does the advantage of spread directions grow with time?\n" + "\n".join(lines),
                 fontsize=12, color=TEXT)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    res = load_paths()["results_root"]
    out = res / "time_trend"
    out.mkdir(exist_ok=True)
    t, checks = build(res)
    checks.to_csv(out / "checks.csv", index=False)
    print(checks.to_string(index=False))
    if not checks.ok.all():
        sys.exit("STOP: a check failed; no trend was computed")
    t.to_csv(out / "sessions.csv", index=False)

    fin = t[t.role == "final"]
    tr = pd.DataFrame([r for k in ADAPTERS for lab, d in (("all later days", t), ("final days only", fin))
                       for r in trend_rows(d, "days", f"D_s {k}", lab)])
    tr.to_csv(out / "trends.csv", index=False)
    no_setup = t[~t.session.isin(SETUP_CHANGE)]
    de = pd.DataFrame([r for k in ADAPTERS for r in
                       trend_rows(t, "days", f"H_spread4 {k}", "all later days")
                       + trend_rows(t, "days", f"H_adjacent4 {k}", "all later days")
                       + trend_rows(t, "drift", f"D_s {k}", "all later days")
                       + trend_rows(no_setup, "days", f"D_s {k}", "without Jango 10-29, 11-02")]
                      + trend_rows(t, "days", "drift", "all later days")).drop(columns="verdict")
    de.to_csv(out / "descriptive.csv", index=False)

    lines = ["EXPLORATORY time trend (after all final results; changes no verdict). Rule: fc38c9f", "",
             checks.to_string(index=False), "", tr.round(4).to_string(index=False), ""]
    lines += [f"D_s {k}: {verdict_text(tr, k)}" for k in ADAPTERS]
    lines += ["", "descriptive (no verdict; p_negative = one-sided p for a negative rho):",
              de.round(4).to_string(index=False)]
    text = "\n".join(lines)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    figure(t, tr, out / "time_trend.png")
    (REPO_ROOT / "docs" / "figures" / "time_trend.png").write_bytes((out / "time_trend.png").read_bytes())
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, rule_commit="fc38c9f", n_perm=tt.N_PERM,
                                                     seed=tt.SEED, tol=TOL), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
