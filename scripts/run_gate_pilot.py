"""PILOT (development data): safety gate U < t, transfer check and GO / NO-GO for Spike.
Rule: research log 2026-12-22, "PILOT (development data): O3 safety gate" (written before computing).

    python scripts/run_gate_pilot.py

Input: results/gate_pilot/batches (run_gate_pilot_compute.py). Outputs: results/gate_pilot/{policies,grid,per_session,
go}.csv, summary.txt, posthoc.txt (diagnostic added AFTER the results; not part of the verdict); docs/figures/gate_pilot_{threshold,policies}.png.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from irp import gate, layout_test as lt, sessions, simulate as sim
from irp.paths import REPO_ROOT, load_paths

MONKEYS = ("Chewie", "Jango")
POLICIES = ("never", "always", "gate", "half")
COLORS = dict(never="#9a9a9a", always="#f47230", gate="#2a9d6f", half="#257de0")


def policy_values(df, t) -> dict:
    """Per policy: (accept, omitted harm, calibrated change, all-target change, direction-balanced all-target change)."""
    zero, yes = np.zeros(len(df)), np.ones(len(df), bool)
    parts = ("harm", "rep", "all", "allbal")
    return dict(never=(~yes, zero, zero, zero, zero),
                always=(yes, *(df[f"{p}_means"].to_numpy() for p in parts)),
                gate=((df.U_means < t).to_numpy(), *(gate.gated(df[f"{p}_means"], df.U_means, t) for p in parts)),
                half=(yes, *(df[f"{p}_half"].to_numpy() for p in parts)))


def main():
    out = load_paths()["results_root"] / "gate_pilot"
    names = [n for m in MONKEYS for n in sessions.development(m)]
    chk = pd.read_csv(out / "check_saved.csv")
    assert set(chk.session) == set(names) and chk.ok.all(), "saved-value check not passed"
    data = {m: pd.concat([pd.read_csv(out / "batches" / f"{n}.csv") for n in sessions.development(m)], ignore_index=True)
            for m in MONKEYS}
    for m, d in data.items():
        assert len(d) == 264 * len(sessions.development(m)) and d.notna().all().all(), f"{m}: fits missing"
    chosen = {m: gate.choose_t(d.all_means, d.U_means) for m, d in data.items()}
    grid = pd.DataFrame([dict(monkey=m, t=t, chosen_here=t == chosen[m],
                              **gate.metrics(*policy_values(d, t)["gate"][:4], d.harm_means))
                         for m, d in data.items() for t in gate.T_GRID])
    pol, per, go = [], [], []
    for tune, ev in (("Chewie", "Jango"), ("Jango", "Chewie")):
        d, t = data[ev], chosen[tune]
        vals, res = policy_values(d, t), {}
        for p in POLICIES:
            acc, harm, rep, al, bal = vals[p]
            res[p] = gate.metrics(acc, harm, rep, al, d.harm_means)
            ses = pd.DataFrame(dict(session=d.session, accepted=acc, omitted_harm=harm, calibrated_change=rep,
                                    all_target_change=al)).groupby("session").mean()
            lo, hi = lt.boot_ci(ses.all_target_change)
            pol.append(dict(tuned_on=tune, evaluated_on=ev, t=t, policy=p, **res[p], all_target_balanced=float(np.mean(bal)),
                            all_ci_low=lo, all_ci_high=hi))
            per.append(ses.reset_index().assign(tuned_on=tune, evaluated_on=ev, t=t, policy=p))
        go.append(dict(tuned_on=tune, evaluated_on=ev, t=t, **gate.go(res["gate"], res["always"]),
                       gate_beats_half=res["gate"]["all_target_change"] < res["half"]["all_target_change"]))
    pol, per, go = pd.DataFrame(pol), pd.concat(per, ignore_index=True), pd.DataFrame(go)
    for df, name in ((pol, "policies"), (grid, "grid"), (per, "per_session"), (go, "go")):
        df.to_csv(out / f"{name}.csv", index=False)
    verdict = "GO" if go.go.all() else "NO-GO"
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    quant = pd.DataFrame({m: d.U_means.quantile([0, 0.1, 0.25, 0.5, 0.75, 0.9, 1]) for m, d in data.items()})
    L = ["PILOT (development data): safety gate U < t (rule: research log 2026-12-22). Changes vs no update, / V_S; < 0 = better.",
         f"check vs saved development values: max |diff| {chk[['harm_means', 'rep_means', 'R_means']].to_numpy().max():.1e} "
         f"over {chk.fits.sum()} fits", "", "U quantiles:", quant.round(4).to_string(), "",
         f"chosen t: {chosen}", "", "gate at every t, both animals:", grid.round(4).to_string(index=False), "",
         "transfer check:", pol.round(4).to_string(index=False), "", "per session:", per.round(3).to_string(index=False), "",
         "GO criteria:", go.to_string(index=False), "", f"VERDICT FOR SPIKE: {verdict}"]
    (out / "summary.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    figures(data, grid, pol, per, chosen, verdict)
    text = posthoc(data, chosen)
    (out / "posthoc.txt").write_text(text + "\n", encoding="utf-8")
    print("\n" + text)


def posthoc(data, chosen) -> str:
    """POST HOC (written after the verdict was known): why the gate fails. Cannot change the verdict."""
    L = ["POST HOC diagnostic (added after the results; does not change the verdict)"]
    for m, d in data.items():
        t = chosen[MONKEYS[1 - MONKEYS.index(m)]]
        d = d.assign(accepted=d.U_means < t, harmful=d.harm_means > 0)
        auc = [sim.auroc(g.U_means, g.harmful) for _, g in d.groupby("session")]
        L += ["", f"{m}: AUROC of U for harmful updates, pooled {sim.auroc(d.U_means, d.harmful):.3f}, per session "
              + ", ".join(f"{a:.2f}" for a in auc)]
        for name, g in (("accepted", d[d.accepted]), ("refused", d[~d.accepted])):
            L.append(f"  {name} at t = {t:g}: {len(g)} updates, harmful {g.harmful.mean():.1%}, mean omitted harm "
                     f"{g.harm_means.mean():+.3f}, mean all-target change {g.all_means.mean():+.3f}")
        # every possible threshold on this same animal (best case for the gate): accept the k updates with smallest U
        s = d.sort_values("U_means")
        share = np.arange(1, len(s) + 1) / len(s)
        harm, al = s.harm_means.cumsum().to_numpy() / len(s), s.all_means.cumsum().to_numpy() / len(s)
        ok = (share >= gate.MIN_ACCEPT) & (harm <= 0) & (al < min(0, d.all_means.mean()))
        big = share >= gate.MIN_ACCEPT
        L += [f"  any threshold (not only the grid) meeting a, b and c on this animal itself: {'yes' if ok.any() else 'no'}; "
              f"largest share accepted with mean omitted harm <= 0: {share[harm <= 0].max() if (harm <= 0).any() else 0:.1%}; "
              f"lowest omitted harm with >= 20% accepted: {harm[big].min():+.4f}",
              d.groupby("arrangement").agg(updates=("harmful", "size"), harmful=("harmful", "mean"), median_U=("U_means", "median"),
                                           accepted=("accepted", "mean"), harm_full=("harm_means", "mean"),
                                           all_full=("all_means", "mean"), harm_half=("harm_half", "mean"),
                                           all_half=("all_half", "mean")).round(3).to_string()]
    return "\n".join(L)


def figures(data, grid, pol, per, chosen, verdict):
    figs = REPO_ROOT / "docs" / "figures"
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.6), constrained_layout=True)
    for j, m in enumerate(MONKEYS):
        d, g, other = data[m], grid[grid.monkey == m], MONKEYS[1 - j]
        ax = axes[0, j]
        ax.scatter(d.U_means, d.harm_means, s=6, alpha=0.35, color="#6b6b6b", lw=0)
        ax.axhline(0, color="k", lw=0.8)
        ax.set(xscale="log", xlabel="U (prediction change, / V_S)", ylabel="omitted harm (/ V_S)",
               title=f"{m} development: one dot = one update ({len(d)})")
        ax2 = axes[1, j]
        ax2.plot(g.t, g.all_target_change, "o-", color="#1f1f1f", label="all-target change")
        ax2.plot(g.t, g.omitted_harm, "s--", color="#f47230", label="omitted harm")
        ax2.axhline(0, color="k", lw=0.8)
        ax2.axhline(d.all_means.mean(), color="#9a9a9a", lw=1, label="always update, all-target")
        ax2.set(xscale="log", xlabel="threshold t (accept if U < t)", ylabel="mean change vs no update (/ V_S)",
                title=f"{m}: mean over all updates (refused = 0)")
        for a in (ax, ax2):
            a.set_xlim(min(0.008, d.U_means.min() * 0.8), max(2.5, d.U_means.max() * 1.2))
            a.axvline(chosen[other], color="#2a9d6f", lw=1.6, label=f"t chosen on {other} (used here)")
            a.axvline(chosen[m], color="#257de0", lw=1.2, ls=":", label=f"t chosen on {m} itself")
        ax2.legend(frameon=False, fontsize=8)
    fig.suptitle("PILOT (development data): the gate U < t")
    fig.savefig(figs / "gate_pilot_threshold.png", dpi=130)
    plt.close(fig)

    cols = (("all_target_change", "all 8 directions"), ("omitted_harm", "omitted directions"),
            ("calibrated_change", "calibrated directions"))
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.8), sharey="col", constrained_layout=True)
    for i, ev in enumerate(("Jango", "Chewie")):
        p, s = pol[pol.evaluated_on == ev].set_index("policy"), per[per.evaluated_on == ev]
        for ax, (c, title) in zip(axes[i], cols):
            for x, k in enumerate(POLICIES):
                v = s[s.policy == k][c]
                ax.bar(x, p.loc[k, c], color=COLORS[k], alpha=0.4, width=0.7)
                ax.scatter(x + np.linspace(-0.2, 0.2, len(v)), v, s=18, color=COLORS[k])
            ax.axhline(0, color="k", lw=0.8)
            ax.set_xticks(range(4), [f"{k}\n({p.loc[k, 'accepted']:.0%} used)" for k in POLICIES], fontsize=8)
            ax.set_title(f"{ev} (t = {p.t.iloc[0]:g} from {p.tuned_on.iloc[0]}): {title}", fontsize=9)
        axes[i, 0].set_ylabel("mean change vs no update (/ V_S)\n< 0: better")
    fig.suptitle(f"PILOT (development data): transfer check, dots = sessions. Verdict for Spike: {verdict}")
    fig.savefig(figs / "gate_pilot_policies.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
