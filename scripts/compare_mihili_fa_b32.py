"""FROZEN.md §14 fix (2026-12-21): Mihili FA with the frozen B = 32 vs the earlier B = 23 run. Reads outputs only.

Old (B = 23) outputs were kept in *_v1_invalid folders before the re-run:
  results/final/Mihili/score_real_v1_invalid, results/exploratory_v1_invalid, results/exploratory2_v1_invalid.
Checks:
  1. every NON-FA column of the Mihili Plan B fits is unchanged (max |difference|), and the confirmatory files
     test.csv / claim2b.csv are identical -> no confirmatory verdict is affected (FA is in none of the 10 tests);
  2. Chewie rows of the exploratory outputs are unchanged (Chewie already used B = 32);
  3. how the Mihili FA numbers changed: harm, share harmful, test-half R², R_MA AUROC (descriptive); E_O / E_C (E3);
     per-direction MSE (E4); spread4 vs adjacent4 per session.
Output: results/final/Mihili/fa_b32_compare.txt

    python scripts/compare_mihili_fa_b32.py
"""
import numpy as np
import pandas as pd

from irp import simulate as sim
from irp.paths import load_paths

KEY = ["session", "cell", "arrangement", "rotation", "r", "seed"]


def max_diff(a, b, cols):
    """Largest |a − b| over numeric columns (NaN in both places counts as equal)."""
    out = 0.0
    for c in cols:
        x, y = a[c].to_numpy(float), b[c].to_numpy(float)
        same_nan = np.isnan(x) & np.isnan(y)
        out = max(out, float(np.nanmax(np.where(same_nan, 0, np.abs(x - y)), initial=0)))
    return out


def fa_summary(f, tag):
    om = f[f.n_dirs < 8]
    y = om.harm_fa > 0
    return {f"{tag} mean harm": om.harm_fa.mean(), f"{tag} share harmful": y.mean(),
            f"{tag} R² (2/4/8 dirs)": " / ".join(f"{f[f.n_dirs == n].r2_fa.mean():.3f}" for n in (2, 4, 8)),
            f"{tag} R_MA AUROC (descriptive)": sim.auroc(om.Rma_fa, y)}


def main():
    root = load_paths()["results_root"]
    L = ["FROZEN.md §14 fix: Mihili FA stable set B = 32 (frozen) vs B = 23 (earlier run, *_v1_invalid)", ""]

    # 1. Plan B fits and confirmatory files
    d_old, d_new = root / "final" / "Mihili" / "score_real_v1_invalid", root / "final" / "Mihili" / "score_real"
    old = pd.read_csv(d_old / "fits.csv").sort_values(KEY).reset_index(drop=True)
    new = pd.read_csv(d_new / "fits.csv").sort_values(KEY).reset_index(drop=True)
    assert (old[KEY].values == new[KEY].values).all() and list(old.columns) == list(new.columns)
    num = [c for c in old.columns if c not in KEY and pd.api.types.is_numeric_dtype(old[c])]
    non_fa = [c for c in num if not c.endswith("_fa")]
    fa = [c for c in num if c.endswith("_fa")]
    L += ["1. Plan B (results/final/Mihili/score_real), 2,760 fits:",
          f"   non-FA columns ({len(non_fa)}): max |difference| = {max_diff(old, new, non_fa):.3g}",
          f"   FA columns ({', '.join(fa)}): max |difference| = {max_diff(old, new, fa):.3g}"]
    for f in ("test.csv", "claim2b.csv", "per_session_auroc.csv"):
        a, b = (pd.read_csv(d / f, dtype=str, keep_default_na=False) for d in (d_old, d_new))
        assert a.shape == b.shape
        rows = [i for i in range(len(a)) if not (a.iloc[i] == b.iloc[i]).all()]
        L.append(f"   {f}: " + ("identical" if not rows else f"{len(rows)} of {len(a)} rows differ: " + "; ".join(
            f"{a.score[i]} (primary={a.primary[i]}) AUROC {float(a.auroc[i]):.3f} -> {float(b.auroc[i]):.3f}"
            for i in rows)))
        if f == "test.csv":
            assert all(a.adapter[i] == "fa" and a.primary[i] == "False" for i in rows)   # only descriptive FA rows
    L += ["   -> FA is in none of the 10 confirmatory tests; their inputs and outputs are unchanged." , "",
          "   FA, 2- and 4-direction fits (harm in V_S):"]
    s_old, s_new = fa_summary(old, "B = 23"), fa_summary(new, "B = 32")
    for (k1, v1), v2 in zip(s_old.items(), s_new.values()):
        f1, f2 = (v if isinstance(v, str) else f"{v:+.3f}" if k1.endswith("mean harm") else f"{v:.3f}" for v in (v1, v2))
        L.append(f"   {k1.split(' ', 3)[-1]:28s} B = 23: {f1:>22s}   B = 32: {f2:>22s}")
    per = pd.DataFrame({"B23": old[old.n_dirs < 8].groupby("session").harm_fa.mean(),
                        "B32": new[new.n_dirs < 8].groupby("session").harm_fa.mean()})
    L += ["   per session mean harm (B = 23 -> B = 32): " + "; ".join(f"{s[7:15]} {r.B23:+.3f} -> {r.B32:+.3f}"
                                                                   for s, r in per.iterrows())]
    lay = lambda f: f[f.n_dirs < 8].groupby("arrangement").harm_fa.agg(["mean", lambda x: (x > 0).mean()])  # noqa: E731
    lo, ln = lay(old), lay(new)
    L += ["   by layout, mean harm / share harmful:"] + [
        f"     {a:10s} {lo.loc[a].iloc[0]:+.3f} / {lo.loc[a].iloc[1]:.2f}  ->  {ln.loc[a].iloc[0]:+.3f} / {ln.loc[a].iloc[1]:.2f}"
        for a in lo.index]
    sp = lambda f: f[f.n_dirs == 4].groupby(["session", "arrangement"]).harm_fa.mean().unstack()  # noqa: E731
    L += [f"   spread4 < adjacent4 (mean harm, per session): B = 23 {(sp(old).spread4 < sp(old).adjacent4).sum()}/10, "
          f"B = 32 {(sp(new).spread4 < sp(new).adjacent4).sum()}/10", ""]

    # 2./3. exploratory outputs
    eo_old = pd.read_csv(root / "exploratory_v1_invalid" / "exploratory_eo.csv")
    eo_new = pd.read_csv(root / "exploratory" / "exploratory_eo.csv")
    k = ["monkey"] + KEY
    eo_old, eo_new = (x.sort_values(k).reset_index(drop=True) for x in (eo_old, eo_new))
    cols = [c for c in eo_old.columns if c.startswith("E_")]
    ch = eo_old.monkey == "Chewie"
    L += ["2. Exploratory E_O / E_C (results/exploratory/exploratory_eo.csv):",
          f"   Chewie rows, all columns: max |difference| = {max_diff(eo_old[ch], eo_new[ch], cols):.3g}",
          f"   Mihili non-FA columns: max |difference| = "
          f"{max_diff(eo_old[~ch], eo_new[~ch], [c for c in cols if not c.endswith('_fa')]):.3g}",
          "   Mihili E_O_fa / E_C_fa by layout (B = 23 -> B = 32):"]
    for a, g in eo_new[~ch].groupby("arrangement"):
        go = eo_old[~ch & (eo_old.arrangement == a)]
        L.append(f"     {a:10s} E_O {go.E_O_fa.mean():.3f} -> {g.E_O_fa.mean():.3f};  E_C {go.E_C_fa.mean():.3f} -> {g.E_C_fa.mean():.3f}")
    dirs = []
    for d in ("exploratory2_v1_invalid", "exploratory2"):
        f = sorted((root / d / "batches").glob("*_dir.csv"))
        dirs.append(pd.concat([pd.read_csv(x) for x in f], ignore_index=True).sort_values(KEY + ["direction"])
                    .reset_index(drop=True))
    m = dirs[0].session.str.startswith("Mihili")
    mse = [c for c in dirs[0].columns if c.startswith("mse_")]
    L += ["3. Exploratory per-direction MSE (results/exploratory2/batches/*_dir.csv):",
          f"   non-Mihili rows, all columns: max |difference| = {max_diff(dirs[0][~m], dirs[1][~m], mse):.3g}",
          f"   Mihili non-FA columns: max |difference| = "
          f"{max_diff(dirs[0][m], dirs[1][m], [c for c in mse if c != 'mse_fa']):.3g}",
          f"   Mihili mse_fa: max |difference| = {max_diff(dirs[0][m], dirs[1][m], ['mse_fa']):.3g}", ""]
    for name in ("exploratory/exploratory_summary.txt", "exploratory2/exploratory2_summary.txt"):
        a = (root / name.replace("/", "_v1_invalid/", 1)).read_text(encoding="utf-8").splitlines()
        b = (root / name).read_text(encoding="utf-8").splitlines()
        changed = [(x, y) for x, y in zip(a, b) if x != y]
        L.append(f"Summary {name}: {len(changed)} of {len(b)} lines changed" + ("" if len(a) == len(b) else " (length differs)"))
        L += [f"   - {x}\n   + {y}" for x, y in changed]
    text = "\n".join(L)
    (root / "final" / "Mihili" / "fa_b32_compare.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
