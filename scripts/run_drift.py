"""drift.py (plan 16, incl. analysis C): drift vs the decoder's potent / null subspaces.
Rule: research log 2026-12-20, "drift.py: rule" (+ addition h), written before computing.
Sessions: a monkey's source + its development or final sessions (irp.sessions.run_plan; FROZEN.md §10).

    python scripts/run_drift.py [--monkey Chewie|Mihili --role development|final]

Outputs in results/drift/ (development) or results/final/<monkey>/drift/: shares.csv, chance.csv, noise_floor.csv,
source_variance.csv, angles.csv, link.csv (development only: needs the Plan B outcomes), reversion.csv,
summary.txt, config.json, drift.png (copied to docs/figures/).
The decoder is the monkey's own source decoder with the frozen hyperparameters (results/model/chosen.json).
"""
import json
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.linalg import null_space
from scipy.stats import spearmanr

from irp import adapters as ad, drift, model, sessions, within_day as wd
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import split_half_indices

MONKEY = "Chewie"
SOURCE, TARGETS = sessions.source(MONKEY), sessions.development(MONKEY)
PLAN = sessions.run_plan([])                       # replaced in main() by the command line
N_DRAWS, SEED, N_SPLITS = 1000, 2026, 20
PARTS = ("total", "shared", "direction")
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COL = dict(total="#1f1f1f", shared="#257de0", direction="#f47230", potent="#2a9d6f", null="#8a5cd6")


def window_sqrt(dec, s):
    """(n, 20, 53) sqrt counts of the kept channels, window bins."""
    return ad._sqrt_kept(dec, dec.session_X(s))[:, s.n_hist:]


def dir_bin_means(S, direction, move, trials=None):
    """(8, movement bins, channels) trial means per direction and movement bin."""
    idx = np.arange(len(direction)) if trials is None else np.asarray(trials)
    return np.stack([S[idx[direction[idx] == k]][:, move].mean(0) for k in range(8)])


def pca_basis(S, k):
    P = S.reshape(-1, S.shape[-1])
    return np.linalg.svd(P - P.mean(0), full_matrices=False)[2][:k].T


def halves(direction, seed):
    h1, h2 = split_half_indices(direction, np.arange(len(direction)), seed)
    return np.concatenate(h1), np.concatenate(h2)


def angle_summary(a):
    return dict(mean=float(a.mean()), max=float(a.max()))


def main(argv=None):
    global MONKEY, SOURCE, TARGETS, PLAN
    PLAN = sessions.run_plan(argv, __doc__)
    MONKEY, SOURCE, TARGETS = PLAN["monkey"], PLAN["source"], PLAN["targets"]
    n, n_min = len(TARGETS), PLAN["n_min"]
    paths = load_paths()
    out = sessions.out_dir(paths["results_root"], "drift", PLAN)
    out.mkdir(parents=True, exist_ok=True)
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    s0 = model.load(SOURCE, paths)
    dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
    if MONKEY == "Chewie":
        assert np.allclose(np.load(paths["results_root"] / "model" / "decoder.npz")["coef"], dec.coef_)
    move = s0.is_movement
    B, Bs = drift.potent_basis(dec), drift.summed_basis(dec)
    Nb = null_space(B.T)
    n_ch, p = B.shape
    S0 = window_sqrt(dec, s0)
    M0 = dir_bin_means(S0, s0.direction, move)
    X0 = S0[:, move].reshape(-1, n_ch)
    cov = np.cov(X0, rowvar=False)
    bases = dict(uniform=drift.random_bases(n_ch, p, N_DRAWS, SEED),
                 cov=drift.random_bases(n_ch, p, N_DRAWS, SEED, cov=cov))

    # h) source-day activity variance
    Mc = M0.reshape(-1, n_ch) - M0.reshape(-1, n_ch).mean(0)
    tr = lambda Bx: float(np.trace(Bx.T @ cov @ Bx) / np.trace(cov))  # noqa: E731
    srcvar = pd.DataFrame([dict(what="trial means (80, centred)", potent=drift.share(Mc, B), summed=drift.share(Mc, Bs),
                                **{f"{c}_{q}": np.percentile(drift.chance(Mc, bases[c]), q) for c in bases for q in (2.5, 50, 97.5)}),
                           dict(what="single trials (covariance)", potent=tr(B), summed=tr(Bs),
                                **{f"{c}_{q}": np.percentile([tr(b) for b in bases[c]], q) for c in bases for q in (2.5, 50, 97.5)})])
    srcvar.to_csv(out / "source_variance.csv", index=False)

    # noise floor: source split halves
    nf = []
    for sd in range(N_SPLITS):
        a, b = halves(s0.direction, sd)
        D = dir_bin_means(S0, s0.direction, move, a) - dir_bin_means(S0, s0.direction, move, b)
        nf += [dict(split=sd, part=k, potent=drift.share(v, B), norm=float(np.linalg.norm(v)))
               for k, v in drift.split_parts(D).items()]
    nf = pd.DataFrame(nf)
    nf.to_csv(out / "noise_floor.csv", index=False)

    # source within-day split-half angles
    ang_rows = []
    for k in (16, 40):
        a = [drift.principal_angles_deg(pca_basis(S0[h1], k), pca_basis(S0[h2], k))
             for h1, h2 in (halves(s0.direction, sd) for sd in range(N_SPLITS))]
        ang_rows.append(dict(session=SOURCE, k=k, kind="within-day split half",
                             **angle_summary(np.mean(a, axis=0))))

    share_rows, chance_rows, rev_rows = [], [], []
    for name in TARGETS:
        s = model.load(name, paths)
        S = window_sqrt(dec, s)
        D = dir_bin_means(S, s.direction, move) - M0
        for part, v in drift.split_parts(D).items():
            row = dict(session=name, part=part, norm=float(np.linalg.norm(v)), potent=drift.share(v, B),
                       summed=drift.share(v, Bs))
            for c, bs in bases.items():
                ch = drift.chance(v, bs)
                lo, med, hi = np.percentile(ch, [2.5, 50, 97.5])
                row.update({f"{c}_lo": lo, f"{c}_med": med, f"{c}_hi": hi,
                            f"{c}_pct": float((ch < row["potent"]).mean() * 100)})
                chance_rows += [dict(session=name, part=part, chance=c, draw=i, share=x) for i, x in enumerate(ch)]
            row["below"], row["above"] = row["potent"] < row["cov_lo"], row["potent"] > row["cov_hi"]
            share_rows.append(row)
        for k in (16, 40):
            ang_rows.append(dict(session=name, k=k, kind="source vs day",
                                 **angle_summary(drift.principal_angles_deg(dec.components_[:k].T, pca_basis(S, k)))))
            a = [drift.principal_angles_deg(pca_basis(S[h1], k), pca_basis(S[h2], k))
                 for h1, h2 in (halves(s.direction, sd) for sd in range(N_SPLITS))]
            ang_rows.append(dict(session=name, k=k, kind="within-day split half", **angle_summary(np.mean(a, axis=0))))
        bl = wd.blocks(len(s.direction))
        dirs = wd.shared_directions(s.direction, bl, s0.direction)
        m_src = wd.balanced_mean(S0, s0.direction, move, dirs)
        m = [wd.balanced_mean(S[b], s.direction[b], move, dirs) for b in bl]
        earlier, change = m[0] - m_src, m[3] - m[1]
        rev_rows.append(dict(session=name, n_dirs=len(dirs), reversion_potent=drift.reversion(change, earlier, B),
                             reversion_null=drift.reversion(change, earlier, Nb),
                             reversion_all=drift.reversion(change, earlier, np.eye(n_ch)),
                             potent_share_change=drift.share(change, B), potent_share_earlier=drift.share(earlier, B)))
        del s, S

    shares = pd.DataFrame(share_rows)
    shares.to_csv(out / "shares.csv", index=False)
    pd.DataFrame(chance_rows).to_csv(out / "chance.csv", index=False)
    angles = pd.DataFrame(ang_rows)
    angles.to_csv(out / "angles.csv", index=False)
    rev = pd.DataFrame(rev_rows)
    rev.to_csv(out / "reversion.csv", index=False)

    tot = shares[shares.part == "total"].set_index("session")
    link, link_text = None, ["Link to no-adaptation R² and harm: not computed here (needs the Plan B outcomes)."]
    score_fits = sessions.out_dir(paths["results_root"], "score_real", PLAN) / "fits.csv"
    if PLAN["role"] == "development" or score_fits.exists():     # final: after Plan B (score_real)
        link, link_text = link_table(paths, tot, out)

    v = drift.verdict(list(tot.below), list(tot.above), n_min)
    pd.set_option("display.width", 220)
    cols = ["session", "part", "norm", "potent", "cov_lo", "cov_med", "cov_hi", "cov_pct", "uniform_med", "uniform_pct",
            "summed", "below", "above"]
    nfs = nf.groupby("part")[["potent", "norm"]].mean()
    text = "\n".join([
        f"drift.py: drift vs the decoder's potent / null subspaces (rule: research log 2026-12-20). {PLAN['label']}.",
        f"Potent subspace: p = {p} of {n_ch} channels (all 4 lags); lag-summed read-out 2 dims. Chance: {N_DRAWS} draws, seed {SEED}.",
        "", "Potent share of drift Δ (movement bins) vs chance (cov = covariance-matched, PRIMARY; pct = percentile):",
        shares[cols].round(3).to_string(index=False), "",
        "Noise floor (source split halves, 20 splits, mean): " + "; ".join(
            f"{k}: potent share {r.potent:.3f}, norm {r.norm:.2f}" for k, r in nfs.iterrows()), "",
        "Source-day activity variance in the potent subspace (h, descriptive):", srcvar.round(3).to_string(index=False), "",
        "Principal angles (degrees; mean / largest):",
        angles.pivot_table(index="session", columns=["k", "kind"], values=["mean", "max"]).round(1).to_string(), "",
        *link_text, "",
        "Within-day reversion (change = b4 − b2, earlier = b1 − source; 1 = full return):", rev.round(3).to_string(index=False), "",
        f"Per session (total): below 2.5th pct {int(tot.below.sum())}/{n}, above 97.5th pct {int(tot.above.sum())}/{n} "
        f"(verdict needs >= {n_min}/{n})",
        f"VERDICT (primary, total drift): {v}"])
    print(text)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, monkey=MONKEY, role=PLAN["role"], source=SOURCE,
                                                     targets=TARGETS, n_min=n_min, decoder=chosen,
                                                     n_kept_channels=n_ch, n_pca=int(dec.components_.shape[0]),
                                                     potent_dim=p, n_draws=N_DRAWS,
                                                     seed=SEED, n_splits=N_SPLITS, verdict=v), indent=2), encoding="utf-8")
    figure(shares, nfs, srcvar, angles, link, rev, out / "drift.png")
    (REPO_ROOT / "docs" / "figures" / sessions.figure_name("drift.png", PLAN)).write_bytes((out / "drift.png").read_bytes())


def link_table(paths, tot, out):
    """Potent share vs no-adaptation R² and mean harm (Plan B outcomes). Development: none R² from adapters_fa;
    final: the frozen decoder's test-half R² from the final score_real fits (r2_none, same quantity)."""
    fits = pd.read_csv(sessions.out_dir(paths["results_root"], "score_real", PLAN) / "fits.csv")
    if PLAN["role"] == "development":
        none = pd.read_csv(paths["results_root"] / "adapters_fa" / "test_summary.csv")
        none = none[none.adapter == "none"].groupby("session").r2.mean()
    else:
        none = fits.groupby("session").r2_none.mean()
    harm = fits[fits.n_dirs < 8].groupby("session").harm_means.mean()
    link = pd.DataFrame(dict(potent_share=tot.potent, none_r2=none, mean_harm_means=harm)).loc[TARGETS]
    link.to_csv(out / "link.csv")
    rho_r2 = spearmanr(link.potent_share, link.none_r2).statistic
    rho_h = spearmanr(link.potent_share, link.mean_harm_means).statistic
    return link, [f"Link (n = {len(link)}, descriptive): Spearman potent share vs none R² {rho_r2:+.2f}; vs mean harm (means) {rho_h:+.2f}",
                  link.round(3).to_string()]


def style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=MUTED)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.set_axisbelow(True)


def link_panel(ax, link):
    """Panel C (development only): potent share vs mean harm and no-adaptation R²."""
    ax.scatter(link.potent_share, link.mean_harm_means, color=COL["direction"], label="mean harm (means)")
    ax.scatter(link.potent_share, link.none_r2, color=COL["shared"], label="no-adaptation R²")
    for sname, r in link.iterrows():
        ax.annotate(sname.split("_")[1][4:], (r.potent_share, r.mean_harm_means), fontsize=7, color=MUTED)
    ax.set_xlabel("potent share of drift (total)", color=TEXT)
    ax.set_title(f"C  link to harm (n = {len(link)}, descriptive)", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7)
    style(ax)


def figure(shares, nfs, srcvar, angles, link, rev, path):
    fig, axes = plt.subplots(1, 4, figsize=(19, 4.6), gridspec_kw=dict(width_ratios=[2.2, 1.2, 1, 1]))
    ax = axes[0]
    sess = [f"{s.split('_')[1][4:6]}-{s.split('_')[1][6:]}" for s in TARGETS]
    n = len(TARGETS)
    for j, part in enumerate(PARTS):
        d = shares[shares.part == part].set_index("session").loc[TARGETS]
        x = np.arange(n) + (j - 1) * 0.25
        ax.vlines(x, d.cov_lo, d.cov_hi, color=COL[part], alpha=0.35, lw=6)
        ax.scatter(x, d.potent, color=COL[part], zorder=3, s=28, label=f"{part}: observed (bar = cov-matched 95% chance)")
        ax.scatter(x, d.uniform_med, color=COL[part], marker="_", s=60, zorder=3)
    ax.axhline(nfs.loc["total", "potent"], color=MUTED, ls="--", lw=1, label="noise floor (source split halves)")
    ax.axhline(srcvar.potent[1], color=COL["potent"], ls=":", lw=1.2, label="source single-trial variance")
    ax.axhline(srcvar.potent[0], color=COL["potent"], ls="-.", lw=1.2, label="source trial-mean variance")
    ax.set_xticks(range(n), sess)
    ax.set_ylabel("share of energy in the potent subspace", color=TEXT)
    ax.set_title("A  potent share of drift (dash = uniform-chance median)", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7)
    style(ax)

    ax = axes[1]
    for k, mk in ((16, "o"), (40, "s")):
        a = angles[(angles.k == k)]
        cross = a[a.kind == "source vs day"].set_index("session").loc[TARGETS, "mean"]
        within = a[(a.kind == "within-day split half") & (a.session.isin(TARGETS))].set_index("session").loc[TARGETS, "mean"]
        ax.plot(range(n), cross, marker=mk, color=TEXT, label=f"top-{k}: source vs day")
        ax.plot(range(n), within, marker=mk, color=MUTED, ls="--", label=f"top-{k}: within-day halves")
    ax.set_xticks(range(n), sess)
    ax.set_ylabel("mean principal angle (deg)", color=TEXT)
    ax.set_title("B  PCA subspace angles", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7)
    style(ax)

    ax = axes[2]
    if link is None:
        ax.text(0.5, 0.5, "link to harm:\nPlan B (not run here)", ha="center", va="center", color=MUTED,
                transform=ax.transAxes)
        ax.set_axis_off()
    else:
        link_panel(ax, link)

    ax = axes[3]
    x = np.arange(n)
    ax.bar(x - 0.2, rev.reversion_potent, 0.4, color=COL["potent"], label="potent")
    ax.bar(x + 0.2, rev.reversion_null, 0.4, color=COL["null"], label="null")
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_xticks(x, sess)
    ax.set_ylabel("reversion fraction (b4 − b2 vs b1 − source)", color=TEXT)
    ax.set_title("D  within-day return towards source", fontsize=9, loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=7)
    style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
