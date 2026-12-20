"""EXPLORATORY (after final results), batch 2: E4 harm severity and E5 offset-bias mechanism.

Nothing here changes or re-tests a confirmatory verdict; FROZEN.md and results/final are only read.
Inputs: saved score_real fits (development and final) + scripts/run_exploratory2_compute.py batches.

    python scripts/run_exploratory2.py

E4  per group (Chewie development, Chewie final, Mihili final) and adapter (means, offset, mmd, fa), by layout and r:
    median / mean / 90th-percentile harm; calibrated-direction benefit (= −represented change); overall (all 8
    directions) test-MSE change vs none; share of fits where the overall error gets worse; per-session ordering
    spread4 vs adjacent4; direction-balanced harm (each omitted physical direction weighted equally within session).
E5  rule: research log 2026-12-20 "E5 mechanism — rule (written BEFORE computing)". Offset adapter only.
Outputs: results/exploratory2/exploratory_e4_*.csv, exploratory_e5_*.csv, exploratory2_summary.txt;
figures exploratory_e4_severity.png, exploratory_e5_mechanism.png (copied to docs/figures/).
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).parent))
import run_score_real as sr  # noqa: E402  (bootstrap seed and size)

from irp import calib, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402

TAG = "EXPLORATORY (after final results)"
GROUPS = {"Chewie development": ("Chewie", "development"), "Chewie final": ("Chewie", "final"),
          "Mihili final": ("Mihili", "final")}
ADAPTERS = ("means", "offset", "mmd", "fa")
LAYOUTS = ("adjacent2", "opposite2", "adjacent4", "spread4")
TOL = dict(offset=1e-9, means=1e-9, fa=1e-9, mmd=1e-6)
RHO_MIN = 0.5
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COL = {"means": "#2a9d6f", "offset": "#257de0", "mmd": "#f47230", "fa": "#8a5cd6",
       "Chewie development": "#9bbce8", "Chewie final": "#257de0", "Mihili final": "#f47230"}


def fits_path(root, monkey, role):
    return root / "score_real" / "fits.csv" if role == "development" else root / "final" / monkey / "score_real" / "fits.csv"


def load(root):
    b = root / "exploratory2" / "batches"
    fits, dirs, e5, sets = [], [], [], []
    for g, (m, role) in GROUPS.items():
        names = sessions.development(m) if role == "development" else sessions.final(m)
        fits.append(pd.read_csv(fits_path(root, m, role)).assign(group=g))
        for n in names:
            dirs.append(pd.read_csv(b / f"{n}_dir.csv").assign(group=g))
            e5.append(pd.read_csv(b / f"{n}_e5.csv").assign(group=g))
            sets.append(pd.read_csv(b / f"{n}_sets.csv").assign(group=g))
    return [pd.concat(x, ignore_index=True) for x in (fits, dirs, e5, sets)]


KEY = ["session", "cell", "arrangement", "rotation", "r", "seed"]


def check(fits, dirs):
    """Trial-weighted per-direction MSE must reproduce the saved harm_k and rep_k."""
    rows = []
    for omitted, col in ((True, "harm"), (False, "rep")):
        d = dirs[dirs.calibrated != omitted]
        d = d[d.n_dirs < 8] if omitted else d
        for k in ADAPTERS:
            w = d.assign(x=(d[f"mse_{k}"] - d.mse_none) * d.n_test)
            pooled = w.groupby(KEY).x.sum() / w.groupby(KEY).n_test.sum()
            saved = fits.set_index(KEY)[f"{col}_{k}"].loc[pooled.index]
            diff = float(np.abs(pooled - saved).max())
            rows.append(dict(quantity=f"{col}_{k}", max_abs_diff=diff, tolerance=TOL[k], ok=diff <= TOL[k]))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- E4
def overall_change(f, k):
    """All-8-direction test-MSE change vs none (/ V_S): trial-weighted mix of omitted and represented changes."""
    harm = f[f"harm_{k}"].fillna(0.0)
    return (f.n_test_om * harm + f.n_test_rep * f[f"rep_{k}"]) / (f.n_test_om + f.n_test_rep)


def e4(fits, dirs):
    rows, r_rows, order = [], [], []
    for k in ADAPTERS:
        fits[f"overall_{k}"] = overall_change(fits, k)
        fits[f"benefit_{k}"] = -fits[f"rep_{k}"]
    agree = {k: float(((fits[f"overall_{k}"] > 0) == (fits[f"r2_{k}"] < fits.r2_none)).mean()) for k in ADAPTERS}
    for by, out in (("arrangement", rows), ("r", r_rows)):
        for (g, key), f in fits.groupby(["group", by], sort=False):
            for k in ADAPTERS:
                h = f[f"harm_{k}"].dropna()
                out.append({"group": g, by: key, "adapter": k, "n_fits": len(f),
                            "harm median": h.median() if len(h) else np.nan, "harm mean": h.mean() if len(h) else np.nan,
                            "harm p90": h.quantile(0.9) if len(h) else np.nan,
                            "harm freq": (h > 0).mean() if len(h) else np.nan,
                            "calibrated benefit mean": f[f"benefit_{k}"].mean(),
                            "overall change mean": f[f"overall_{k}"].mean(),
                            "overall change median": f[f"overall_{k}"].median(),
                            "overall worse share": (f[f"overall_{k}"] > 0).mean()})
    for g, f in fits[fits.n_dirs == 4].groupby("group", sort=False):
        for k in ADAPTERS:
            m = f.groupby(["session", "arrangement"])[f"harm_{k}"].mean().unstack()
            order.append(dict(group=g, adapter=k, sessions=len(m), spread4_lower=int((m.spread4 < m.adjacent4).sum()),
                              spread4_mean=m.spread4.mean(), adjacent4_mean=m.adjacent4.mean()))
    # direction-balanced: per (session, layout, direction) mean over fits, then equal weight over directions, then sessions
    om = dirs[~dirs.calibrated & (dirs.n_dirs < 8)].copy()
    bal = []
    for k in ADAPTERS:
        om[f"dh_{k}"] = om[f"mse_{k}"] - om.mse_none
    for by in ("arrangement", "r"):
        for k in ADAPTERS:
            per_dir = om.groupby(["group", "session", by, "direction"]).agg(h=(f"dh_{k}", "mean"),
                                                                           f=(f"dh_{k}", lambda x: (x > 0).mean()))
            per_ses = per_dir.groupby(["group", "session", by]).mean()
            res = per_ses.groupby(["group", by]).agg(balanced_harm_mean=("h", "mean"), balanced_harm_freq=("f", "mean"))
            bal.append(res.reset_index().assign(adapter=k, by=by).rename(columns={by: "level"}))
    bal = pd.concat(bal, ignore_index=True)
    return pd.DataFrame(rows), pd.DataFrame(r_rows), pd.DataFrame(order), bal, agree


# ---------------------------------------------------------------- E5
def cancellation():
    rows = []
    for kind in calib.ARRANGEMENTS:
        th = [np.radians(45.0 * np.array(calib.arrangement(kind, rot))) for rot in calib.distinct_rotations(kind)]
        h1 = max(max(abs(np.cos(t).mean()), abs(np.sin(t).mean())) for t in th)
        h2 = max(max(abs(np.cos(2 * t).mean()), abs(np.sin(2 * t).mean())) for t in th)
        rows.append(dict(layout=kind, angles=" / ".join("{" + ",".join(f"{int(round(np.degrees(x)))}" for x in t) + "}" for t in th),
                         max_mean_1st=h1, cancels_1st=h1 < 1e-12, max_mean_2nd=h2, cancels_2nd=h2 < 1e-12))
    return pd.DataFrame(rows)


def boot_spearman(df, x, y, seed=sr.BOOT_SEED, n_boot=sr.N_BOOT):
    groups = {s: g for s, g in df.groupby("session")}
    names = list(groups)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        g = pd.concat([groups[n] for n in rng.choice(names, len(names), replace=True)])
        vals.append(spearmanr(g[x], g[y]).statistic)
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return float(spearmanr(df[x], df[y]).statistic), float(lo), float(hi)


def e5(fits, e5df, sets):
    j = e5df.merge(fits[KEY + ["group", "harm_offset"]], on=KEY + ["group"], how="left")
    j = j[j.n_dirs < 8]
    per_set = j.groupby(["group", "session", "arrangement", "rotation"]).agg(B_obs=("B_obs", "mean"),
                                                                            harm=("harm_offset", "mean")).reset_index()
    per_set = per_set.merge(sets, on=["group", "session", "arrangement", "rotation"])
    c_rows, d_rows, lay = [], [], []
    for g, p in per_set.groupby("group", sort=False):
        rho, lo, hi = boot_spearman(p, "B_pred", "B_obs")
        c_rows.append(dict(group=g, units=len(p), spearman=rho, ci_lo=lo, ci_hi=hi, matches=rho >= RHO_MIN and lo > 0))
    for (g, s), f in j.groupby(["group", "session"], sort=False):
        within = [spearmanr(x.B_obs, x.harm_offset).statistic for _, x in f.groupby("arrangement")]
        d_rows.append(dict(group=g, session=s, n_fits=len(f), spearman=spearmanr(f.B_obs, f.harm_offset).statistic,
                           within_layout_median=float(np.median(within))))
    d = pd.DataFrame(d_rows)
    d_sum = []
    for g, x in d.groupby("group", sort=False):
        need = sessions.min_sessions(len(x))
        n_ok = int((x.spearman >= RHO_MIN).sum())
        d_sum.append(dict(group=g, sessions=len(x), at_least=need, n_rho_ge_05=n_ok, median_rho=x.spearman.median(),
                          explains=n_ok >= need))
    lay = per_set.groupby(["group", "arrangement"], sort=False)[["B_pred", "B_full", "B_obs", "harm"]].mean().reset_index()
    c, ds = pd.DataFrame(c_rows), pd.DataFrame(d_sum)
    both = c.set_index("group").matches & ds.set_index("group").explains
    verdict = "YES" if both.all() else ("PARTIAL" if both.any() else "NO")
    return c, d, ds, lay, per_set, verdict


# ---------------------------------------------------------------- figures
def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def fig_e4(fits, path):
    fig, axes = plt.subplots(3, 2, figsize=(15, 11))
    x = np.arange(len(LAYOUTS))
    for i, g in enumerate(GROUPS):
        f = fits[fits.group == g]
        ax = axes[i, 0]
        for jj, k in enumerate(ADAPTERS):
            data = [f[f.arrangement == lay][f"harm_{k}"] for lay in LAYOUTS]
            pos = x + (jj - 1.5) * 0.2
            ax.boxplot(data, positions=pos, widths=0.17, whis=(10, 90), showfliers=False, patch_artist=True,
                       boxprops=dict(facecolor=COL[k], alpha=0.6, color=COL[k]), medianprops=dict(color=TEXT),
                       whiskerprops=dict(color=COL[k]), capprops=dict(color=COL[k]))
            ax.plot([], [], color=COL[k], lw=6, alpha=0.6, label=k)
        ax.axhline(0, color=TEXT, lw=0.8)
        ax.set_xticks(x, LAYOUTS)
        ax.set_ylabel("harm (V_S); box = IQR, whiskers = 10–90%", color=TEXT)
        ax.set_title(f"{'ACE'[i]}  {g}: omitted-direction harm", fontsize=9, loc="left", color=TEXT)
        ax.legend(frameon=False, fontsize=8, ncol=4)
        style(ax)
        ax = axes[i, 1]
        lays = LAYOUTS + ("all8",)
        xx = np.arange(len(lays))
        for jj, k in enumerate(ADAPTERS):
            ax.bar(xx + (jj - 1.5) * 0.2, [(f[f.arrangement == lay][f"overall_{k}"] > 0).mean() for lay in lays], 0.2,
                   color=COL[k], label=k)
        ax.axhline(0.5, color=MUTED, lw=0.8, ls="--")
        ax.set_xticks(xx, lays)
        ax.set_ylabel("share of fits: all-8-direction error worse than none", color=TEXT)
        ax.set_title(f"{'BDF'[i]}  {g}: does the whole decoder get worse?", fontsize=9, loc="left", color=TEXT)
        style(ax)
    fig.suptitle(f"{TAG} — E4: how severe is the harm?", fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def fig_e5(per_set, d, lay, path):
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.6))
    ax = axes[0]
    for g, p in per_set.groupby("group", sort=False):
        ax.scatter(p.B_pred + 1e-6, p.B_obs + 1e-6, s=12, color=COL[g], alpha=0.7, label=g)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("predicted bias B_pred (harmonic fit, V_S)", color=TEXT)
    ax.set_ylabel("observed offset error B_obs (mean over r, seed)", color=TEXT)
    ax.set_title("A  (c) per session × set; x = 1e-6: prediction exactly 0 (spread4)", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=8)
    style(ax)
    ax = axes[1]
    for i, (g, x) in enumerate(d.groupby("group", sort=False)):
        ax.scatter(np.full(len(x), i), x.spearman, color=COL[g], s=26, zorder=3)
    ax.axhline(RHO_MIN, color=TEXT, lw=0.8, ls=":")
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_xticks(range(3), list(GROUPS), fontsize=8)
    ax.set_ylabel("Spearman B_obs vs harm (offset), per session", color=TEXT)
    ax.set_title("B  (d) does the offset error explain harm? (rule: ≥ 0.5)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax = axes[2]
    xx = np.arange(len(LAYOUTS))
    for i, g in enumerate(GROUPS):
        L = lay[lay.group == g].set_index("arrangement").loc[list(LAYOUTS)]
        ax.plot(xx, L.B_obs, "o-", color=COL[g], label=f"{g}: observed")
        ax.plot(xx, L.B_pred, "s--", color=COL[g], mfc="white", label=f"{g}: predicted")
    ax.set_xticks(xx, LAYOUTS)
    ax.set_ylabel("offset bias power (V_S), mean", color=TEXT)
    ax.set_title("C  by layout: observed (filled) and predicted (open)", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7)
    style(ax)
    fig.suptitle(f"{TAG} — E5: does layout cause harm through a biased offset? (offset adapter)", fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    root = load_paths()["results_root"]
    out = root / "exploratory2"
    fits, dirs, e5df, sets = load(root)
    chk = check(fits, dirs)
    lay4, byr4, order, bal, agree = e4(fits, dirs)
    canc = cancellation()
    c, d, ds, lay5, per_set, verdict = e5(fits, e5df, sets)
    for df, f in ((chk, "exploratory2_checks.csv"), (lay4, "exploratory_e4_by_layout.csv"), (byr4, "exploratory_e4_by_r.csv"),
                  (order, "exploratory_e4_session_order.csv"), (bal, "exploratory_e4_direction_balanced.csv"),
                  (canc, "exploratory_e5_cancellation.csv"), (c, "exploratory_e5_c_match.csv"),
                  (d, "exploratory_e5_d_per_session.csv"), (ds, "exploratory_e5_d_summary.csv"),
                  (lay5, "exploratory_e5_by_layout.csv"), (per_set, "exploratory_e5_per_set.csv")):
        df.to_csv(out / f, index=False)
    pd.set_option("display.width", 250)
    text = "\n".join([
        f"{TAG}. Nothing here changes or re-tests a confirmatory verdict.", "",
        "Checks (per-direction MSE, trial-weighted, vs saved harm / represented change):", chk.to_string(index=False),
        "Sign agreement overall-change > 0 vs R² below none: " + ", ".join(f"{k} {v:.4f}" for k, v in agree.items()), "",
        "E4 by layout (harm in V_S; benefit = calibrated-direction MSE drop; overall = all 8 directions):",
        lay4.round(3).to_string(index=False), "", "E4 by r:", byr4.round(3).to_string(index=False), "",
        "E4 per-session ordering, spread4 vs adjacent4 (4-direction fits; mean harm per session):",
        order.round(3).to_string(index=False), "",
        "E4 direction-balanced (each omitted physical direction equal weight within session, then sessions):",
        bal[bal.by == "arrangement"].pivot_table(index=["group", "level"], columns="adapter",
                                                 values=["balanced_harm_mean", "balanced_harm_freq"]).round(3).to_string(), "",
        "E5 analytic cancellation (mean of the harmonic over the calibrated set, worst rotation):",
        canc.to_string(index=False), "",
        f"E5 (c) predicted vs observed offset bias (Spearman over session × direction set; matches if ρ ≥ {RHO_MIN} and CI low > 0):",
        c.round(3).to_string(index=False), "",
        f"E5 (d) offset error vs harm per session (explains if ρ ≥ {RHO_MIN} in ≥ 80% of sessions):",
        ds.round(3).to_string(index=False), d.round(3).to_string(index=False), "",
        "E5 by layout (means; B_full = error of the set's mean drift using ALL its calibration-half trials: no subset "
        "sampling noise, but pool noise and 3rd/4th harmonics remain):",
        lay5.round(4).to_string(index=False), "", f"E5 VERDICT (exploratory rule): {verdict}"])
    print(text)
    (out / "exploratory2_summary.txt").write_text(text + "\n", encoding="utf-8")
    for fn, name, args in ((fig_e4, "exploratory_e4_severity.png", (fits,)),
                           (fig_e5, "exploratory_e5_mechanism.png", (per_set, d, lay5))):
        fn(*args, out / name)
        (REPO_ROOT / "docs" / "figures" / name).write_bytes((out / name).read_bytes())


if __name__ == "__main__":
    main()
