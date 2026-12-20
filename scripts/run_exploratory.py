"""EXPLORATORY (after final results): E1 Mihili vs Chewie, E2 the simple warning measure U, E3 calibration layout.

Nothing here changes or re-tests a confirmatory verdict (FROZEN.md, results/final are only read). No tuning, no new
settings. Inputs: the saved development and final outputs, plus scripts/run_exploratory_compute.py (Mihili source CV R²,
E_O / E_C for none, offset, means, fa).

    python scripts/run_exploratory.py

E1  one comparison table (Chewie development, Chewie final, Mihili final); sensitivity view: AUROC with "harmful" =
    harm > 0.1 V_S — a threshold CHOSEN AFTER SEEING THE RESULTS, not a test.
E2  U (unweighted prediction change, a frozen claim-2a baseline): pooled AUROC with session CI, per-session AUROC,
    next to R and R_MA (final sessions; U was never computed on development data).
E3  harm frequency, mean harm and E_O by layout and by r for means, offset and fa, against the calibration-geometry
    prediction (756ff7e); a plain recommendation table.

Outputs in results/exploratory/: exploratory_e1_*.csv, exploratory_e2_*.csv, exploratory_e3_*.csv, exploratory_summary.txt;
figures exploratory_e1_mihili_vs_chewie.png, exploratory_e2_warning_U.png, exploratory_e3_layout.png (copied to docs/figures/).
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_score_real as sr  # noqa: E402  (session-bootstrap AUROC, same seed and resamples as the frozen test)

from irp.paths import REPO_ROOT, load_paths  # noqa: E402

TAG = "EXPLORATORY (after final results)"
CLEAR = 0.1                                   # "clearly harmful": harm > 0.1 V_S, chosen AFTER seeing the results
LAYOUTS = ("adjacent2", "opposite2", "adjacent4", "spread4")
ADAPTERS = ("means", "offset", "fa")
GROUPS = ("Chewie development", "Chewie final", "Mihili final")
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COL = {"Chewie development": "#9bbce8", "Chewie final": "#257de0", "Mihili final": "#f47230",
       "R": "#2a9d6f", "R_MA": "#1a6b4b", "U": "#8a5cd6", "means": "#2a9d6f", "offset": "#257de0", "fa": "#8a5cd6",
       "none": MUTED}
GEOMETRY = dict(adjacent2="not identifiable (M2)", opposite2="not identifiable (M2; offset only)",
                adjacent4="M2 multiplier 4.34 (next to block) – 8.82 (far side)", spread4="M2 multiplier 0.75")


def group_dirs(root):
    return {"Chewie development": root, "Chewie final": root / "final" / "Chewie", "Mihili final": root / "final" / "Mihili"}


def rng(x, f="{:.3f}"):
    x = pd.Series(x).dropna()
    return f"{f.format(x.mean())} [{f.format(x.min())}, {f.format(x.max())}]"


# ---------------------------------------------------------------- E1
def e1(root):
    dirs = group_dirs(root)
    chosen = json.loads((root / "model" / "chosen.json").read_text(encoding="utf-8"))
    cv = pd.read_csv(root / "exploratory" / "exploratory_source_cv.csv").set_index("monkey")
    const = pd.read_csv(root / "final_checks" / "constants.csv").set_index("monkey")
    pcs = pd.read_csv(root / "final" / "pc_share.csv").set_index("monkey")
    rows, sens = {}, []
    for g, d in dirs.items():
        monkey = g.split()[0]
        fits = pd.read_csv(d / "score_real" / "fits.csv")
        om = fits[fits.n_dirs < 8]
        ratios = pd.read_csv(d / "drift_size" / "ratios.csv")
        pop = ratios[(ratios.analysis == "unmatched") & (ratios.measure == "pop")].ratio
        vs = pd.read_csv(d / "drift_models" / "variance_shares.csv")
        shared = vs[(vs.window == "0→+500") & (vs.component == "shared")].share
        per = pd.read_csv(d / "score_real" / "per_session_auroc.csv")
        test = pd.read_csv(d / "score_real" / "test.csv")
        t = test[(test.adapter == "means") & (test.sessions == test.sessions.iloc[0])].set_index("score")
        h = om.harm_means
        rows[g] = {
            "sessions": om.session.nunique(),
            "channels kept (source, ≥ 1 Hz)": int(const.channels_kept[monkey]),
            "source CV R² (frozen setting)": f"{(chosen['cv_r2'] if monkey == 'Chewie' else cv.cv_r2[monkey]):.3f}",
            "no-adaptation R², test half": rng(fits.groupby("session").r2_none.first()),
            "drift / noise ratio (population)": rng(pop, "{:.2f}"),
            "offset share of reproducible drift": rng(shared),
            "top-16 PC variance share (source)": f"{pcs.share_top16[monkey]:.3f}",
            "means: harm frequency (harm > 0)": f"{(h > 0).mean():.3f}",
            "means: mean harm (V_S)": f"{h.mean():+.3f}",
            "means: harm SD / IQR": f"{h.std():.3f} / {h.quantile(0.75) - h.quantile(0.25):.3f}",
            "means: harm frequency (harm > 0.1, post hoc)": f"{(h > CLEAR).mean():.3f}",
            "pooled AUROC R / R_MA (frozen test)": f"{t.auroc['R (means)']:.3f} / {t.auroc['R_MA (means)']:.3f}",
            "per-session AUROC R": rng(per["R (means)"]),
            "per-session AUROC R_MA": rng(per["R_MA (means)"]),
            "sessions with 100% harmful fits (AUROC undefined)": int(per["R (means)"].isna().sum()),
        }
        for col, name in (("R_means", "R"), ("Rma_means", "R_MA"), ("U_means", "U")):
            if col not in om:
                continue
            for thr in (0.0, CLEAR):
                a, lo, hi = sr.boot_auroc(om.assign(hc=om.harm_means - thr), col, "hc")
                sens.append(dict(group=g, score=name, harmful=f"harm > {thr:g} V_S" + (" (post hoc)" if thr else " (frozen)"),
                                 share_harmful=float((om.harm_means > thr).mean()), auroc=a, ci_lo=lo, ci_hi=hi))
    return pd.DataFrame(rows), pd.DataFrame(sens)


# ---------------------------------------------------------------- E2
def e2(root):
    rows, per_rows = [], []
    for g in GROUPS[1:]:
        d = group_dirs(root)[g]
        test = pd.read_csv(d / "score_real" / "test.csv").set_index("score")
        b = pd.read_csv(d / "score_real" / "claim2b.csv").set_index("score")
        per = pd.read_csv(d / "score_real" / "per_session_auroc.csv")
        for name, lab in (("R (means)", "R"), ("R_MA (means)", "R_MA"), ("unweighted prediction change U", "U")):
            r = test.loc[name]
            rows.append(dict(group=g, score=lab, pooled_auroc=r.auroc, ci_lo=r.ci_lo, ci_hi=r.ci_hi,
                             per_session_median=per[name].median(), per_session_min=per[name].min(),
                             per_session_max=per[name].max(),
                             minus_U=np.nan if lab == "U" else b.loc[name, "diff"],
                             minus_U_lo=np.nan if lab == "U" else b.loc[name, "ci_lo"],
                             minus_U_hi=np.nan if lab == "U" else b.loc[name, "ci_hi"]))
        for _, p in per.iterrows():
            per_rows.append(dict(group=g, session=p.session, harmful=p.harmful, R=p["R (means)"],
                                 R_MA=p["R_MA (means)"], U=p["unweighted prediction change U"]))
    return pd.DataFrame(rows), pd.DataFrame(per_rows)


# ---------------------------------------------------------------- E3
def e3(root):
    eo = pd.read_csv(root / "exploratory" / "exploratory_eo.csv")
    lay_rows, r_rows = [], []
    for g in GROUPS[1:]:
        d, monkey = group_dirs(root)[g], g.split()[0]
        om = pd.read_csv(d / "score_real" / "fits.csv").query("n_dirs < 8")
        e = eo[eo.monkey == monkey]
        for by, out in (("arrangement", lay_rows), ("r", r_rows)):
            for key, gg in om.groupby(by):
                ee = e[e[by] == key]
                row = {"group": g, by: key, "n_fits": len(gg), "E_O none": ee.E_O_none.mean()}
                for k in ADAPTERS:
                    row[f"harm freq {k}"] = (gg[f"harm_{k}"] > 0).mean()
                    row[f"mean harm {k}"] = gg[f"harm_{k}"].mean()
                    row[f"E_O {k}"] = ee[f"E_O_{k}"].mean()
                out.append(row)
    lay = pd.DataFrame(lay_rows)
    lay["geometry (756ff7e)"] = lay.arrangement.map(GEOMETRY)
    byr = pd.DataFrame(r_rows)
    # matched totals: spread4 vs adjacent4 at the same r (same total trials 4r), means adapter
    pairs = []
    for g in GROUPS[1:]:
        for k in ADAPTERS:
            for r_ in sorted(byr.r.unique()):
                om = pd.read_csv(group_dirs(root)[g] / "score_real" / "fits.csv").query("n_dirs == 4 and r == @r_")
                s, a = om[om.arrangement == "spread4"][f"harm_{k}"], om[om.arrangement == "adjacent4"][f"harm_{k}"]
                pairs.append(dict(group=g, adapter=k, r=r_, total_trials=4 * r_, spread4_freq=(s > 0).mean(),
                                  adjacent4_freq=(a > 0).mean(), spread4_mean=s.mean(), adjacent4_mean=a.mean()))
    pairs = pd.DataFrame(pairs)
    rec = []
    for g in GROUPS[1:]:
        L = lay[lay.group == g].set_index("arrangement")
        for k in ADAPTERS:
            f = L[f"harm freq {k}"]
            rec.append(dict(group=g, adapter=k, safest=f.idxmin(), safest_freq=f.min(),
                            safest_mean_harm=L.loc[f.idxmin(), f"mean harm {k}"], riskiest=f.idxmax(), riskiest_freq=f.max(),
                            beats_none_E_O=", ".join(a for a in LAYOUTS if L.loc[a, f"E_O {k}"] < L.loc[a, "E_O none"]) or "none"))
    return lay, byr, pairs, pd.DataFrame(rec)


# ---------------------------------------------------------------- figures
def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def fig_e1(root, sens, path):
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.4))
    dirs = group_dirs(root)
    ax = axes[0]
    for j, g in enumerate(GROUPS):
        h = pd.read_csv(dirs[g] / "score_real" / "fits.csv").query("n_dirs < 8").harm_means
        parts = ax.violinplot(h, positions=[j], showmedians=True, widths=0.7)
        for b in parts["bodies"]:
            b.set_facecolor(COL[g])
            b.set_alpha(0.6)
        ax.text(j, h.max(), f"{(h > 0).mean():.0%} > 0", ha="center", va="bottom", fontsize=8, color=TEXT)
    ax.axhline(0, color=TEXT, lw=1)
    ax.axhline(CLEAR, color=MUTED, lw=0.8, ls="--")
    ax.set_xticks(range(3), GROUPS, fontsize=8)
    ax.set_ylabel("harm of the means adapter (V_S); dashed = 0.1 (post hoc)", color=TEXT)
    ax.set_title("A  harm distribution, 2- and 4-direction fits", fontsize=9, loc="left", color=TEXT)
    style(ax)
    ax = axes[1]
    for j, g in enumerate(GROUPS):
        per = pd.read_csv(dirs[g] / "score_real" / "per_session_auroc.csv")
        for dx, col, lab in ((-0.12, "R (means)", "R"), (0.12, "R_MA (means)", "R_MA")):
            ax.scatter(np.full(len(per), j + dx), per[col], color=COL[lab], s=22, zorder=3, label=lab if j == 0 else None)
    ax.axhline(0.7, color=TEXT, lw=0.8, ls=":")
    ax.axhline(0.5, color=MUTED, lw=0.8, ls="--")
    ax.set_xticks(range(3), GROUPS, fontsize=8)
    ax.set_ylabel("per-session AUROC (harmful = harm > 0)", color=TEXT)
    ax.set_title("B  per-session AUROC of R and R_MA", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=8)
    style(ax)
    ax = axes[2]
    s = sens[sens.score.isin(["R", "R_MA"])]
    for i, (key, g) in enumerate(s.groupby(["group", "score"], sort=False)):
        for dx, thr in ((-0.15, "frozen"), (0.15, "post hoc")):
            r = g[g.harmful.str.contains(thr)].iloc[0]
            ax.errorbar(i + dx, r.auroc, yerr=[[r.auroc - r.ci_lo], [r.ci_hi - r.auroc]], fmt="o" if thr == "frozen" else "s",
                        color=COL[key[0]], mfc="white" if thr == "post hoc" else COL[key[0]], capsize=3)
    labels = [f"{a.replace(' development', ' dev')}\n{b}" for a, b in s[["group", "score"]].drop_duplicates().itertuples(index=False)]
    ax.set_xticks(range(len(labels)), labels, fontsize=7)
    ax.axhline(0.7, color=TEXT, lw=0.8, ls=":")
    ax.axhline(0.5, color=MUTED, lw=0.8, ls="--")
    ax.set_ylabel("pooled AUROC [session CI]", color=TEXT)
    ax.set_title("C  harmful = harm > 0 (filled) vs > 0.1 V_S (open, post hoc)", fontsize=9, loc="left", color=TEXT)
    style(ax)
    fig.suptitle(f"{TAG} — E1: why does Mihili differ from Chewie?", fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def fig_e2(e2_tab, per, path):
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.4))
    ax = axes[0]
    for i, (g, gg) in enumerate(e2_tab.groupby("group", sort=False)):
        for j, r in enumerate(gg.itertuples()):
            x = i * 4 + j
            ax.errorbar(x, r.pooled_auroc, yerr=[[r.pooled_auroc - r.ci_lo], [r.ci_hi - r.pooled_auroc]], fmt="o",
                        color=COL[r.score], capsize=3, label=r.score if i == 0 else None)
            pp = per[per.group == g][r.score]
            ax.scatter(np.full(len(pp), x + 0.25), pp, s=10, color=MUTED, zorder=3)
    ax.set_xticks([1, 5], list(e2_tab.group.unique()))
    ax.axhline(0.7, color=TEXT, lw=0.8, ls=":")
    ax.axhline(0.5, color=MUTED, lw=0.8, ls="--")
    ax.set_ylabel("AUROC (pooled [session CI]); grey = single sessions", color=TEXT)
    ax.set_title("A  R, R_MA and the unweighted prediction change U", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=8)
    style(ax)
    ax = axes[1]
    for g, gg in per.groupby("group", sort=False):
        ax.scatter(gg.U, gg.R_MA, color=COL[g], s=30, label=g, zorder=3)
    ax.plot([0.3, 1], [0.3, 1], color=MUTED, lw=0.8, ls="--")
    ax.set_xlabel("per-session AUROC of U", color=TEXT)
    ax.set_ylabel("per-session AUROC of R_MA", color=TEXT)
    ax.set_title("B  per session: above the line = R_MA better than U", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=8)
    style(ax)
    fig.suptitle(f"{TAG} — E2: the simple warning measure U", fontsize=11, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def fig_e3(lay, path):
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    x = np.arange(len(LAYOUTS))
    for i, g in enumerate(GROUPS[1:]):
        L = lay[lay.group == g].set_index("arrangement").loc[list(LAYOUTS)]
        ax = axes[i, 0]
        for j, k in enumerate(ADAPTERS):
            ax.bar(x + (j - 1) * 0.25, L[f"harm freq {k}"], 0.25, color=COL[k], label=k)
        ax.axhline(0.5, color=MUTED, lw=0.8, ls="--")
        ax.set_xticks(x, LAYOUTS)
        ax.set_ylabel("harm frequency (harm > 0)", color=TEXT)
        ax.set_title(f"{'AC'[i]}  {g}: how often the omitted directions get worse", fontsize=9, loc="left", color=TEXT)
        ax.legend(frameon=False, fontsize=8)
        style(ax)
        ax = axes[i, 1]
        for k in ("none",) + ADAPTERS:
            ax.plot(x, L[f"E_O {k}"], "o-", color=COL[k], label=k, lw=2 if k == "none" else 1.4)
        ax.set_xticks(x, LAYOUTS)
        ax.set_ylabel("E_O (omitted RMSE / source velocity SD)", color=TEXT)
        ax.set_title(f"{'BD'[i]}  {g}: omitted-direction error (lower = better)", fontsize=9, loc="left", color=TEXT)
        ax.legend(frameon=False, fontsize=8)
        style(ax)
    fig.suptitle(f"{TAG} — E3: calibration layout (geometry 756ff7e: spread4 0.75 < adjacent4 4.34–8.82; 2-direction sets"
                 " not identifiable)", fontsize=10, color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    paths = load_paths()
    root = paths["results_root"]
    out = root / "exploratory"
    e1_tab, sens = e1(root)
    e2_tab, per = e2(root)
    lay, byr, pairs, rec = e3(root)
    for df, f in ((e1_tab, "exploratory_e1_comparison.csv"), (sens, "exploratory_e1_threshold_sensitivity.csv"),
                  (e2_tab, "exploratory_e2_warning_U.csv"), (per, "exploratory_e2_per_session.csv"),
                  (lay, "exploratory_e3_by_layout.csv"), (byr, "exploratory_e3_by_r.csv"),
                  (pairs, "exploratory_e3_spread_vs_adjacent.csv"), (rec, "exploratory_e3_recommendation.csv")):
        df.to_csv(out / f, index=f == "exploratory_e1_comparison.csv")
    pd.set_option("display.width", 230)
    pd.set_option("display.max_colwidth", 60)
    text = "\n".join([
        f"{TAG}. Nothing here changes or re-tests a confirmatory verdict.", "",
        "E1  Chewie development vs Chewie final vs Mihili final (means adapter, 2- and 4-direction fits; ranges = mean [min, max]"
        " over sessions):", e1_tab.to_string(), "",
        f"E1  sensitivity view: harmful = harm > {CLEAR} V_S. THIS THRESHOLD WAS CHOSEN AFTER SEEING THE RESULTS (not a test):",
        sens.round(3).to_string(index=False), "",
        "E2  warning measures on the final sessions (U = unweighted prediction change; minus_U = AUROC(score) − AUROC(U),"
        " paired, = claim 2b):", e2_tab.round(3).to_string(index=False), "",
        "E2  per session:", per.round(3).to_string(index=False), "",
        "E3  by layout (harm frequency, mean harm in V_S, E_O):", lay.round(3).to_string(index=False), "",
        "E3  by r:", byr.round(3).to_string(index=False), "",
        "E3  spread4 vs adjacent4 at the same r (same total trials):", pairs.round(3).to_string(index=False), "",
        "E3  recommendation (lowest harm frequency per monkey and adapter; beats_none_E_O = layouts with E_O below none):",
        rec.round(3).to_string(index=False)])
    print(text)
    (out / "exploratory_summary.txt").write_text(text + "\n", encoding="utf-8")
    for fig, name, args in ((fig_e1, "exploratory_e1_mihili_vs_chewie.png", (root, sens)),
                            (fig_e2, "exploratory_e2_warning_U.png", (e2_tab, per)),
                            (fig_e3, "exploratory_e3_layout.png", (lay,))):
        fig(*args, out / name)
        (REPO_ROOT / "docs" / "figures" / name).write_bytes((out / name).read_bytes())


if __name__ == "__main__":
    main()
