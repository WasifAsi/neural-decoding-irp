"""Calibration geometry of the 23 frozen direction sets (angles only, no spikes, no subsets.csv).

    python scripts/run_calib_geometry.py

Sets come from irp.calib.arrangement / distinct_rotations (adjacent2 8, opposite2 4, adjacent4 8,
spread4 2, all8 1). For every omitted direction: angular distance to the nearest calibrated direction
and the drift-estimate variance multipliers of irp.geometry (M1 = 1/n, M2 = x0ᵀ(XᵀX)⁻¹x0, NaN if
not identifiable). Variance of the estimated drift = σ² · multiplier / r. NOT decoder harm.

Outputs in results/calib_geometry/:
    geometry.csv    one row per (set, omitted direction); all8 has one row with no omitted direction
    per_r.csv       multiplier / r for r in {1, 2, 4, 6}
    summary.csv     per arrangement (and per distance) M2 multiplier
    matched.csv     matched comparisons: same omitted direction, same number of directions
                    (so the same total trials r · n at every r), different direction sets
    calib_geometry.png  circle diagram per arrangement (rotation 0), omitted coloured by M2 multiplier
"""
import json
from itertools import combinations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import Normalize

from irp import calib, geometry
from irp.paths import REPO_ROOT, load_paths

TEXT, MUTED = "#1f1f1f", "#6b6b6b"


def frozen_sets() -> list:
    """(arrangement, rotation, calibrated) for the 23 frozen direction sets."""
    return [(kind, rot, sorted(calib.arrangement(kind, rot)))
            for kind in calib.ARRANGEMENTS for rot in calib.distinct_rotations(kind)]


def geometry_table(sets) -> pd.DataFrame:
    rows = []
    for kind, rot, cal in sets:
        base = dict(arrangement=kind, rotation=rot, n_dirs=len(cal), calibrated=" ".join(map(str, cal)))
        table = geometry.omitted_table(cal)
        if not table:                                         # all8: nothing omitted
            rows.append(dict(base, omitted=np.nan, identifiable_m2=geometry.identifiable(cal)))
        for r in table:
            rows.append(dict(base, omitted=r["direction"], omitted_deg=r["angle_deg"],
                             distance_deg=r["distance_deg"], m1=r["m1"], m2=r["m2"],
                             identifiable_m2=r["identifiable_m2"], rank_m2=r["rank_m2"],
                             m2_min_norm_check=r["m2_lstsq_min_norm"]))
    return pd.DataFrame(rows)


def per_r_table(geo) -> pd.DataFrame:
    om = geo.dropna(subset=["omitted"])
    return pd.concat([om[["arrangement", "rotation", "omitted", "distance_deg"]]
                      .assign(r=r, m1_over_r=om.m1 / r, m2_over_r=om.m2 / r) for r in calib.TRIALS_PER_DIR],
                     ignore_index=True)


def summary_table(geo) -> pd.DataFrame:
    om = geo.dropna(subset=["omitted"])
    by_kind = om.groupby("arrangement").agg(n_sets=("rotation", "nunique"), n_omitted_rows=("m2", "size"),
                                            identifiable_m2=("identifiable_m2", "all"), m1=("m1", "first"),
                                            m2_min=("m2", "min"), m2_median=("m2", "median"),
                                            m2_max=("m2", "max")).reset_index().assign(distance_deg="all")
    by_dist = om.groupby(["arrangement", "distance_deg"]).agg(n_omitted_rows=("m2", "size"), m1=("m1", "first"),
                                                              m2_min=("m2", "min"), m2_median=("m2", "median"),
                                                              m2_max=("m2", "max")).reset_index()
    out = pd.concat([by_kind, by_dist], ignore_index=True)
    return out.astype({"n_sets": "Int64"})


def matched_table(geo) -> pd.DataFrame:
    """All pairs of different sets with the same number of directions that omit the same direction."""
    om = geo.dropna(subset=["omitted"])
    rows = []
    for (n, d), g in om.groupby(["n_dirs", "omitted"]):
        for (_, a), (_, b) in combinations(g.iterrows(), 2):
            rows.append(dict(n_dirs=n, omitted=int(d), set_a=f"{a.arrangement} r{a.rotation}",
                             set_b=f"{b.arrangement} r{b.rotation}",
                             cross_arrangement=a.arrangement != b.arrangement,
                             distance_a=a.distance_deg, distance_b=b.distance_deg, m2_a=a.m2, m2_b=b.m2))
    return pd.DataFrame(rows)


def figure(geo, out_path):
    kinds = list(calib.ARRANGEMENTS)
    vals = geo.m2.dropna()
    norm = Normalize(0, vals.max())
    cmap = plt.get_cmap("viridis_r")
    fig, axes = plt.subplots(1, len(kinds), figsize=(15, 3.9))
    for ax, kind in zip(axes, kinds):
        g = geo[(geo.arrangement == kind) & (geo.rotation == calib.distinct_rotations(kind)[0])]
        cal = [int(c) for c in g.calibrated.iloc[0].split()]
        ax.add_patch(plt.Circle((0, 0), 1, fill=False, color=MUTED, lw=1))
        for d in range(8):
            th = np.radians(45 * d)
            x, y = np.cos(th), np.sin(th)
            if d in cal:
                ax.plot(x, y, "o", ms=16, color=TEXT, zorder=3)
            else:
                m = g.loc[g.omitted == d, "m2"].iloc[0]
                if np.isfinite(m):
                    ax.plot(x, y, "o", ms=16, color=cmap(norm(m)), mec="white", zorder=3)
                    ax.annotate(f"{m:.2f}", (1.38 * x, 1.38 * y), ha="center", va="center", fontsize=8, color=TEXT)
                else:
                    ax.plot(x, y, "o", ms=16, mfc="white", mec=MUTED, mew=1.5, zorder=3)
                    ax.annotate("n.i.", (1.38 * x, 1.38 * y), ha="center", va="center", fontsize=8, color=MUTED)
            ax.annotate(f"{45 * d}°", (0.62 * x, 0.62 * y), ha="center", va="center", fontsize=7, color=MUTED)
        ax.set_xlim(-1.7, 1.7)
        ax.set_ylim(-1.7, 1.7)
        ax.set_aspect("equal")
        ax.axis("off")
        n_rot = len(calib.distinct_rotations(kind))
        ax.set_title(f"{kind} (rotation 0 of {n_rot})", fontsize=10, color=TEXT)
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    cb = fig.colorbar(sm, ax=axes, fraction=0.015, pad=0.01)
    cb.set_label("M2 variance multiplier\n(× σ²/r)", color=TEXT)
    fig.suptitle("Drift-estimate variance at omitted directions under M2 (black = calibrated; "
                 "n.i. = not identifiable). Not decoder harm.", fontsize=10, color=TEXT)
    fig.savefig(out_path, dpi=130, bbox_inches="tight")
    plt.close(fig)


def main():
    out = load_paths()["results_root"] / "calib_geometry"
    out.mkdir(parents=True, exist_ok=True)
    sets = frozen_sets()
    assert len(sets) == 23, len(sets)
    geo = geometry_table(sets)
    geo.to_csv(out / "geometry.csv", index=False)
    per_r = per_r_table(geo)
    per_r.to_csv(out / "per_r.csv", index=False)
    summ = summary_table(geo)
    summ.to_csv(out / "summary.csv", index=False)
    matched = matched_table(geo)
    matched.to_csv(out / "matched.csv", index=False)
    (out / "config.json").write_text(json.dumps(dict(
        sets="irp.calib.arrangement / distinct_rotations", n_sets=len(sets), models=geometry.MODELS,
        trials_per_dir=list(calib.TRIALS_PER_DIR)), indent=2), encoding="utf-8")
    figure(geo, out / "calib_geometry.png")
    (REPO_ROOT / "docs" / "figures").mkdir(exist_ok=True)
    (REPO_ROOT / "docs" / "figures" / "calib_geometry.png").write_bytes((out / "calib_geometry.png").read_bytes())

    pd.set_option("display.width", 200)
    print(f"{len(sets)} sets; {geo.omitted.notna().sum()} (set, omitted direction) rows")
    max_dev = (geo.m2 - geo.m2_min_norm_check).abs().max()
    print(f"closed form vs min-norm lstsq (identifiable rows): max |diff| {max_dev:.1e}")
    print("\nSummary (M2 multiplier):")
    print(summ.round(4).to_string(index=False))
    print("\nM2 multiplier / r (identifiable sets), by arrangement and distance:")
    tab = (per_r.dropna(subset=["m2_over_r"]).groupby(["arrangement", "distance_deg", "r"])["m2_over_r"]
           .first().unstack("r"))
    print(tab.round(4).to_string())
    print("\nMatched comparisons (same omitted direction, same number of directions => same total trials):")
    cnt = matched.groupby(["n_dirs", "cross_arrangement"]).size().rename("pairs").reset_index()
    print(cnt.to_string(index=False))
    ex = matched[(matched.n_dirs == 4) & (matched.omitted == 0)]
    print("\nExample, 4 directions, omitted 0°:")
    print(ex.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
