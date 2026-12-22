"""EXPLORATORY E6 (after final results): does spread4 win by smaller or by better-aimed changes?
Rule: research log 2026-12-22, "EXPLORATORY E6" (written before computing). Reads saved outputs only.

    python scripts/run_exploratory3.py

Inputs: results/exploratory3/batches (run_exploratory3_compute.py); saved D_s and H: results/jango_ds/final/ds.csv
(Jango), results/exploratory2/batches/*_dir.csv (Chewie, Mihili); results/final/<monkey>/score_real/fits.csv.
Outputs: results/exploratory3/{exploratory_e6_per_session,exploratory_e6_layout,exploratory_e6_summary,
exploratory_e6_spread_below_zero}.csv, exploratory3_summary.txt; docs/figures/exploratory_e6_{split,spread_harm}.png.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import change_split as cs, layout_test as lt, sessions
from irp.paths import REPO_ROOT, load_paths

MONKEYS = ("Jango", "Chewie", "Mihili")
ADAPTERS = ("means", "offset")
TOL = 1e-9
COL = dict(D_s="#1f1f1f", D_size="#257de0", D_direction="#f47230")
LABEL = dict(D_s="total D_s", D_size="size part", D_direction="direction part")


def saved_harm(root, monkey):
    """Saved direction-balanced H per (session, adapter): columns spread4, adjacent4."""
    if monkey == "Jango":
        d = pd.read_csv(root / "jango_ds" / "final" / "ds.csv")
        d = d[d.test.isin(["H1", "H2-offset"])]
        return d.set_index(["session", "adapter"])[["H_a", "H_b"]].set_axis(["spread4", "adjacent4"], axis=1)
    dirs = pd.concat([pd.read_csv(root / "exploratory2" / "batches" / f"{n}_dir.csv") for n in sessions.final(monkey)])
    out = {(s, k): dict(spread4=a, adjacent4=lt.family_harm(dirs, k, "adjacent4")[s])
           for k in ADAPTERS for s, a in lt.family_harm(dirs, k, "spread4").items()}
    return pd.DataFrame(out).T.rename_axis(["session", "adapter"])


def recheck_harm(rows, root) -> tuple:
    """Check 1 again, independently: trial-weighted omitted change per fit from the split rows vs the saved harm.
    Returns (fits compared, NaN differences, max |difference|)."""
    key = ["session", "cell", "arrangement", "rotation", "r", "seed"]
    fits = pd.concat([pd.read_csv(root / "final" / m / "score_real" / "fits.csv") for m in MONKEYS]).set_index(key)
    om = rows[~rows.calibrated].assign(w=lambda d: d.change * d.n_test)
    diffs = []
    for k, g in om.groupby("adapter"):
        s = g.groupby(key)[["w", "n_test"]].sum()
        diffs.append((s.w / s.n_test - fits[f"harm_{k}"].reindex(s.index)).abs())
    d = pd.concat(diffs)
    return len(d), int(d.isna().sum()), float(d.max())


def criterion(x, sign=-1):
    """Rule: the difference has the given sign in >= ceil(0.8 n) sessions and its session-bootstrap CI excludes 0."""
    lo, hi = lt.boot_ci(x)
    n_ok = int((sign * x > 0).sum())
    ok = n_ok >= sessions.min_sessions(len(x)) and (hi < 0 if sign < 0 else lo > 0)
    return dict(mean=float(np.mean(x)), ci_low=lo, ci_high=hi, n_ok=n_ok, contributes=bool(ok))


def reading(size, direction, aim):
    if not size and not direction:
        return "unclear"
    useful = "better-aimed changes" if aim else "a larger useful push (aim not higher)"
    text = " and ".join((["smaller changes"] if size else []) + ([useful] if direction else []))
    return text + ("" if direction or not aim else " (aim per unit of change is also higher)")


def main():
    root = load_paths()["results_root"]
    out = root / "exploratory3"
    names = [n for m in MONKEYS for n in sessions.final(m)]
    chk = pd.read_csv(out / "check_harm.csv")
    assert set(chk.session) == set(names) and chk.ok.all() and (chk.max_abs_diff <= TOL).all(), "check 1 not passed"
    rows = pd.concat([pd.read_csv(out / "batches" / f"{n}.csv") for n in names], ignore_index=True)
    n_fit, n_nan, harm_err = recheck_harm(rows, root)
    assert n_fit == 240 * len(names) and n_nan == 0 and harm_err <= TOL, f"check 1 (again) failed: {n_fit, n_nan, harm_err}"
    split_err = float((rows["size"] + rows.direction_part - rows.change).abs().max())
    assert split_err <= TOL, f"check 2 failed: {split_err}"
    bal = cs.balanced(rows)
    bal.to_csv(out / "exploratory_e6_layout.csv")

    per, ds_err = [], 0.0
    for m in MONKEYS:
        H = saved_harm(root, m)
        fits = pd.read_csv(root / "final" / m / "score_real" / "fits.csv")
        tw = fits[fits.arrangement == "spread4"].groupby("session")[[f"harm_{k}" for k in ADAPTERS]].mean()
        for n in sessions.final(m):
            for k in ADAPTERS:
                a, b = bal.loc[(n, k, "spread4")], bal.loc[(n, k, "adjacent4")]
                h = H.loc[(n, k)]
                ds_err = max(ds_err, abs(a.change - b.change - (h.spread4 - h.adjacent4)))
                per.append(dict(monkey=m, session=n, days=sessions.days_since_source(n), adapter=k,
                                D_s=h.spread4 - h.adjacent4, D_size=a["size"] - b["size"],
                                D_direction=a.direction_part - b.direction_part,
                                size_spread4=a["size"], size_adjacent4=b["size"],
                                direction_spread4=a.direction_part, direction_adjacent4=b.direction_part,
                                aim_spread4=a.aim, aim_adjacent4=b.aim, D_aim=a.aim - b.aim,
                                H_spread4=h.spread4, H_adjacent4=h.adjacent4, spread4_below_0=h.spread4 < 0,
                                trial_weighted_spread4=tw.loc[n, f"harm_{k}"]))
    per = pd.DataFrame(per)
    sum_err = float((per.D_size + per.D_direction - per.D_s).abs().max())
    assert max(sum_err, ds_err) <= TOL, f"check 3 failed: {sum_err}, {ds_err}"
    per.to_csv(out / "exploratory_e6_per_session.csv", index=False)

    res, below = [], []
    for (m, k), g in per.groupby(["monkey", "adapter"], sort=False):
        c = {q: criterion(g[q].to_numpy(), 1 if q == "D_aim" else -1) for q in ("D_s", "D_size", "D_direction", "D_aim")}
        res.append(dict(monkey=m, adapter=k, n=len(g), size_share=c["D_size"]["mean"] / c["D_s"]["mean"],
                        **{f"{q}_{f}": v for q, d in c.items() for f, v in d.items()},
                        **{q: g[q].mean() for q in ("size_spread4", "size_adjacent4", "direction_spread4",
                                                    "direction_adjacent4", "aim_spread4", "aim_adjacent4")},
                        reading=reading(c["D_size"]["contributes"], c["D_direction"]["contributes"],
                                        c["D_aim"]["contributes"])))
        below.append(dict(monkey=m, adapter=k, n=len(g), sessions_below_0=int((g.H_spread4 < 0).sum()),
                          mean_H_spread4=g.H_spread4.mean(), max_H_spread4=g.H_spread4.max(),
                          not_below=", ".join(f"{s.split('_')[1]} ({h:+.3f})" for s, h in
                                              zip(g.session, g.H_spread4) if h >= 0) or "none",
                          trial_weighted_below_0=int((g.trial_weighted_spread4 < 0).sum()),
                          adjacent4_below_0=int((g.H_adjacent4 < 0).sum())))
    res, below = pd.DataFrame(res), pd.DataFrame(below)
    res.to_csv(out / "exploratory_e6_summary.csv", index=False)
    below.to_csv(out / "exploratory_e6_spread_below_zero.csv", index=False)

    L = ["EXPLORATORY E6 (after final results): why spread4 harms less than adjacent4 (rule: research log 2026-12-22)",
         f"check 1, recomputed vs saved harm: max |diff| {chk.max_abs_diff.max():.1e} over {chk.fits.sum()} fits; again from the "
         f"split rows: {harm_err:.1e} over {n_fit} fits, {n_nan} missing",
         f"check 2, size + direction = error change: {split_err:.1e}",
         f"check 3, parts add up to the saved D_s: {max(sum_err, ds_err):.1e}", "",
         "spread4 − adjacent4 (× V_S), mean over sessions [95% session bootstrap], sessions with the expected sign:"]
    for r in res.itertuples():
        L.append(f"{r.monkey} {r.adapter} (n = {r.n}): {r.reading}; size share of D_s {r.size_share:.0%}")
        L += [f"   {q:12s} {getattr(r, q + '_mean'):+.3f} [{getattr(r, q + '_ci_low'):+.3f}, "
              f"{getattr(r, q + '_ci_high'):+.3f}]  {getattr(r, q + '_n_ok')}/{r.n}" for q in (*COL, "D_aim")]
        L.append(f"   spread4 / adjacent4: size {r.size_spread4:.3f} / {r.size_adjacent4:.3f}, direction "
                 f"{r.direction_spread4:+.3f} / {r.direction_adjacent4:+.3f}, aim {r.aim_spread4:.3f} / {r.aim_adjacent4:.3f}")
    L += ["", "Is spread4 better than no update (direction-balanced H_spread4 < 0)? From saved outputs:",
          below.round(3).to_string(index=False)]
    text = "\n".join(L)
    (out / "exploratory3_summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    figures(per)


def figures(per):
    figs = REPO_ROOT / "docs" / "figures"
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.6), sharey="row", constrained_layout=True)
    for i, k in enumerate(ADAPTERS):
        for ax, m in zip(axes[i], MONKEYS):
            g = per[(per.monkey == m) & (per.adapter == k)]
            for x, q in enumerate(COL):
                ax.bar(x, g[q].mean(), color=COL[q], alpha=0.35, width=0.7)
                ax.scatter(x + np.linspace(-0.22, 0.22, len(g)), g[q], s=16, color=COL[q])
            ax.axhline(0, color="k", lw=0.8)
            ax.set_xticks(range(3), [LABEL[q] for q in COL])
            ax.set_title(f"{m}, {k} adapter ({len(g)} sessions)", fontsize=10)
        axes[i, 0].set_ylabel("spread4 − adjacent4 (× V_S)\n< 0: spread4 is better")
    fig.suptitle("EXPLORATORY E6: total layout difference = size part + direction part (dots = sessions)")
    fig.savefig(figs / "exploratory_e6_split.png", dpi=130)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True, constrained_layout=True)
    for ax, k in zip(axes, ADAPTERS):
        g = per[per.adapter == k].reset_index(drop=True)
        ax.scatter(g.index, g.H_adjacent4, s=22, color="#9a9a9a", label="adjacent4")
        ax.scatter(g.index, g.H_spread4, s=26, color="#2a9d6f", label="spread4")
        ax.axhline(0, color="k", lw=0.8)
        for m in MONKEYS:
            idx = g.index[g.monkey == m]
            if idx[0]:
                ax.axvline(idx[0] - 0.5, color="#c8c8c8", lw=0.8)
        ax.set_xticks([g.index[g.monkey == m].to_numpy().mean() for m in MONKEYS], MONKEYS)
        ax.set_title(f"{k} adapter", fontsize=10)
    axes[0].set_ylabel("harm vs no update (× V_S)\n< 0: better than no update")
    axes[0].legend(frameon=False)
    fig.suptitle("EXPLORATORY E6: direction-balanced omitted-direction harm per final session")
    fig.savefig(figs / "exploratory_e6_spread_harm.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
