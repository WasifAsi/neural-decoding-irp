"""Study 2: one table with all 16 tests (FROZEN_v2.md §7; H1 primary first), plus the pre-registered sensitivity results
(§9: without 10-29 and 11-02; without flagged sessions). Reads saved outputs only; fits nothing.

Inputs (results/final/Jango/): final_checks/checks.csv (§13), within_day_drift/drift.csv (§9 flag),
drift_size/ratios.csv and drift_models/{model_errors,model_diffs,gain_rotation}.csv (H5), score_real/fits.csv (H4),
and results/jango_ds/final/dirs.csv (H1–H3). H5 verdicts are recomputed per session set with the same library functions
and logic as scripts/run_drift_size.py / run_drift_models.py (checked: the full set reproduces their verdict.txt).
Outputs: results/final/Jango/table/{tests.csv, summary.txt}, docs/figures/final_jango_ds.png.

    python scripts/run_jango_table.py
"""
import shutil
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_jango_final_b as fb  # noqa: E402  (h4)

from irp import drift_models as dm, drift_size as ds, layout_test as lt, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402

MONKEY = "Jango"
ISO_CO = ("Jango_20151029_001", "Jango_20151102_001")
MAIN = "0→+500"
DS_TESTS = (("H1", "means", "spread4", "adjacent4"), ("H2-offset", "offset", "spread4", "adjacent4"),
            ("H2-fa", "fa", "spread4", "adjacent4"), ("H3", "offset", "opposite2", "adjacent2"))
H5_ITEMS = (("H5.1", "drift size V1 drift exceeds noise (a) population", "YES"),
            ("H5.2", "drift size V1 drift exceeds noise (b) per-electrode", "YES"),
            ("H5.3", "drift size V1 drift exceeds noise (c) |ΔPD|", "YES"),
            ("H5.4", "drift size V2 behaviour explains drift (a) population", "NO"),
            ("H5.5", "drift size V2 behaviour explains drift (b) per-electrode", "NO"),
            ("H5.6", "drift size V2 behaviour explains drift (c) |ΔPD|", "NO"),
            ("H5.7", "drift models V1 M2 beats M1 and M0", "YES"),
            ("H5.8", "drift models V2 M3 adds little", "YES"),
            ("H5.9", "drift models V3 gain vs rotation", "mostly gain"))


def h1_h3(dirs, names, label):
    rows, per = [], []
    n_min = sessions.min_sessions(len(names))
    d = dirs[dirs.session.isin(names)]
    for test, k, a, b in DS_TESTS:
        v = lt.verdict(lt.d_s(d, k, a, b), n_min)
        per += [dict(set=label, test=test, session=s, D_s=x) for s, x in lt.d_s(d, k, a, b).items()]
        rows.append(dict(set=label, test=test, estimate=v["mean"], ci_low=v["ci_low"], ci_high=v["ci_high"],
                         n_sessions=v["n_sessions"], verdict="PASS" if v["passes"] else "FAIL",
                         note=f"{k}, {a} − {b}; D_s < 0 in {v['n_negative']}/{v['n_sessions']} (need {n_min}); "
                              "CI = session bootstrap 10,000, seed 2026"))
    return rows, per


def h5(fdir, names, label):
    """The 9 Plan A verdicts on a session set (same functions / logic as the Plan A scripts)."""
    n_min = sessions.min_sessions(len(names))
    rat = pd.read_csv(fdir / "drift_size" / "ratios.csv")
    rat = rat[rat.session.isin(names)]
    out = {}
    un = rat[rat.analysis == "unmatched"]
    for i, m in enumerate(ds.RATIO_MEASURES):
        ok, c = ds.exceeds_noise(un[un.measure == m].sort_values("session").ratio_lo, n_min)
        out[f"H5.{i + 1}"] = ("YES" if ok else "NO", c)
        u = rat[(rat.analysis == "unmatched_at_km") & (rat.measure == m)].set_index("session")
        mt = rat[(rat.analysis == "matched") & (rat.measure == m)].set_index("session")
        common = u.index.intersection(mt.index)
        ok, c = ds.behaviour_explains(u.loc[common, "excess"], mt.loc[common, "excess"], mt.loc[common, "ratio_lo"],
                                      n_min)
        out[f"H5.{i + 4}"] = ("YES" if ok else "NO", c)
    errs = pd.read_csv(fdir / "drift_models" / "model_errors.csv")
    diffs = pd.read_csv(fdir / "drift_models" / "model_diffs.csv")
    gr = pd.read_csv(fdir / "drift_models" / "gain_rotation.csv")
    dmn = diffs[(diffs.window == MAIN) & diffs.session.isin(names)].set_index(["session", "comparison"])
    emn = errs[(errs.window == MAIN) & errs.session.isin(names)].pivot(index="session", columns="model", values="error")
    v1 = [s for s in names if emn.loc[s, "M2"] < min(emn.loc[s, "M1"], emn.loc[s, "M0"])
          and dmn.loc[(s, "M1−M2"), "ci_lo"] > 0 and dmn.loc[(s, "M0−M2"), "ci_lo"] > 0]
    out["H5.7"] = ("YES" if len(v1) >= n_min else "NO", len(v1))
    m3_better = [s for s in names if dmn.loc[(s, "M2−M3"), "ci_lo"] > 0]
    imp = float(np.mean([dmn.loc[(s, "M2−M3"), "rel_to_second"] for s in names]))
    out["H5.8"] = ("YES" if (len(names) - len(m3_better) >= n_min) or imp < 0.05 else "NO", len(names) - len(m3_better))
    g = gr[(gr.window == MAIN) & gr.session.isin(names)]
    out["H5.9"] = (dm.gain_or_rotation(g.E_inphase, g.E_quadrature, n_min), int((g.E_inphase > g.E_quadrature).sum()))
    rows = []
    for t, desc, want in H5_ITEMS:
        got, c = out[t]
        rows.append(dict(set=label, test=t, estimate=f"{got} ({c}/{len(names)})", ci_low=np.nan, ci_high=np.nan,
                         n_sessions=len(names), verdict="PASS" if got == want else "FAIL",
                         note=f"{desc}; Study 1 development verdict {want}; need {n_min}/{len(names)}"))
    return rows


def figure(per, path):
    p = pd.DataFrame(per)
    p = p[p.set == p.set.iloc[0]]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for i, (t, g) in enumerate(p.groupby("test", sort=False)):
        ax.scatter(np.full(len(g), i) + np.linspace(-0.2, 0.2, len(g)), g.D_s, s=22, label=t)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(range(p.test.nunique()), list(dict.fromkeys(p.test)))
    ax.set_ylabel("D_s (× V_S; < 0 = first layout less harmful)")
    ax.set_title("Study 2, Jango final sessions: direction-balanced D_s per session (H1 primary)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    paths = load_paths()
    fdir = paths["results_root"] / "final" / MONKEY
    out = fdir / "table"
    out.mkdir(parents=True, exist_ok=True)
    checks = pd.read_csv(fdir / "final_checks" / "checks.csv")
    analysed = list(checks.session[checks.passes])
    stale = pd.read_csv(fdir / "within_day_drift" / "drift.csv")
    flagged = list(stale.session[stale.stale_status == "stale"])
    sets = {f"all {len(analysed)}": analysed,
            "without 10-29, 11-02": [s for s in analysed if s not in ISO_CO]}
    if flagged:
        sets["without flagged"] = [s for s in analysed if s not in flagged]

    dirs = pd.read_csv(paths["results_root"] / "jango_ds" / "final" / "dirs.csv")
    fits = pd.read_csv(fdir / "score_real" / "fits.csv")
    rows, per = [], []
    for label, names in sets.items():
        r13, p13 = h1_h3(dirs, names, label)
        h4res, _ = fb.h4(fits[fits.session.isin(names)], label)
        rows += r13 + h4res.to_dict("records") + h5(fdir, names, label)
        per += p13
    tab = pd.DataFrame(rows)                                  # already in order: set, then H1, H2, H3, H4, H5
    tab["role"] = np.where(tab.test == "H1", "primary", "secondary")
    tab.to_csv(out / "tests.csv", index=False)
    pd.DataFrame(per).to_csv(out / "ds_per_session.csv", index=False)

    full_ds = (fdir / "drift_size" / "verdict.txt").read_text(encoding="utf-8")
    full_dm = (fdir / "drift_models" / "verdict.txt").read_text(encoding="utf-8")
    t12 = tab[tab.set == next(iter(sets))].set_index("test")
    consistency = [("H5.1", "(a) population: YES"), ("H5.4", "(a) population: NO"), ("H5.7", "M2 beats M1 and M0: YES"),
                   ("H5.9", "mostly gain")]
    cons_ok = all(((t12.loc[t, "verdict"] == "PASS") == (txt in (full_ds + full_dm))) for t, txt in consistency)

    def fmt(r):
        est = r.estimate if isinstance(r.estimate, str) else f"{r.estimate:+.3f}" if r.test[:2] in ("H1", "H2", "H3") \
            else f"{r.estimate:.3f}"
        ci = f" [{r.ci_low:+.3f}, {r.ci_high:+.3f}]" if isinstance(r.ci_low, float) and np.isfinite(r.ci_low) else ""
        return f"  {r.test:10s} {r.role:9s} {est}{ci}  -> {r.verdict}   ({r.note})"

    L = ["Study 2 (Jango ISO 2015): all 16 tests, FROZEN_v2.md §7 (H1 primary first); whatever the outcome",
         f"sessions analysed: {len(analysed)} of 12 (§13); flagged (§9): {', '.join(flagged) or 'none'}",
         f"H5 recomputation reproduces the Plan A verdict files: {cons_ok}", ""]
    for label in sets:
        L += [f"=== {label} ({len(sets[label])} sessions; n_min {sessions.min_sessions(len(sets[label]))}) ==="]
        L += [fmt(r) for r in tab[tab.set == label].itertuples()] + [""]
    if not flagged:
        L.append("=== without flagged sessions === none flagged (§9): identical to the primary set")
    text = "\n".join(L)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    figure(per, out / "final_jango_ds.png")
    shutil.copy(out / "final_jango_ds.png", REPO_ROOT / "docs" / "figures" / "final_jango_ds.png")


if __name__ == "__main__":
    main()
