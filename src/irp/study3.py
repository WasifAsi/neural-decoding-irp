"""The 8 tests of Study 3 (FROZEN_v3.md §7), computed from saved per-session tables. No fitting here.

Inputs: dirs (per-direction MSE rows) and split (aim per session) from scripts/run_spike_ds.py, ratios from
scripts/run_drift_size.py, errors and diffs from scripts/run_drift_models.py.

    S1, S2      D_s < 0 in >= n_min sessions AND bootstrap 95% CI of the mean < 0 (irp.layout_test.verdict)
    S3          H_spread4(offset) < 0 in >= n_min sessions; mean / median with CIs are descriptive
    S4          aim(spread4) > aim(adjacent4) in >= n_min sessions
    S5.1        drift / noise ratio, lower bound > 1 in >= n_min sessions
    S5.2        "behaviour explains the drift" NOT met in >= 80% (rounded up) of the judgeable sessions (enough
                matched trials, km >= 2); "not testable" if fewer than 6 of 8 (= 75%, rounded up) are judgeable
    S5.3        M2 has the lowest error and both electrode-bootstrap CIs are > 0 in >= n_min sessions
"""
import numpy as np
import pandas as pd

from irp import drift_size as ds, layout_test as lt, sessions

MAIN = "0→+500"
TESTS = ("S1", "S2", "S3", "S4-means", "S4-offset", "S5.1", "S5.2", "S5.3")


def sign_test_p(k, n) -> float:
    """One-sided sign test: P(at least k of n) with probability 1/2 per session."""
    from math import comb
    return sum(comb(n, i) for i in range(k, n + 1)) / 2 ** n


def analysed(role, results_root) -> list:
    """Development sessions, or the final sessions that passed §13 (scripts/run_spike_final_checks.py, run first)."""
    if role == "development":
        return sessions.development("Spike")
    names = sessions.final("Spike")
    for s in names:
        sessions.check_not_final(s)                                   # refuse before any work while v3 is a draft
    f = results_root / "final" / "Spike" / "final_checks" / "checks.csv"
    if not f.exists():
        raise FileNotFoundError("run scripts/run_spike_final_checks.py --role final first (FROZEN_v3.md §13)")
    chk = pd.read_csv(f)
    return [s for s in names if s in set(chk.session[chk.passes.eq(True)])]


def limit_plan(plan, results_root) -> dict:
    """A run_plan for Spike restricted to the analysed sessions; any other monkey's plan is returned unchanged."""
    if plan["monkey"] != "Spike":
        return plan
    names = analysed(plan["role"], results_root)
    return dict(plan, targets=names, n_min=sessions.min_sessions(len(names)),
                label=f"Spike, {len(names)} {plan['role']} days")


def m2_wins(errors, diffs) -> pd.Series:
    """Per session (main window): M2 has the lowest error of M0, M1, M2 and both paired CIs lie above 0."""
    e = errors[errors.window == MAIN].pivot(index="session", columns="model", values="error")
    lo = diffs[diffs.window == MAIN].pivot(index="session", columns="comparison", values="ci_lo")
    return (e.M2 < e[["M1", "M0"]].min(axis=1)) & (lo["M1−M2"] > 0) & (lo["M0−M2"] > 0)


def not_explained(ratios) -> pd.DataFrame:
    """Per session with matched trials (population): share = matched / unmatched excess; not_explained = Study 1's
    per-session condition (irp.drift_size.behaviour_explains) is not met."""
    p = ratios[ratios.measure == "pop"]
    u = p[p.analysis == "unmatched_at_km"].set_index("session")
    m = p[p.analysis == "matched"].set_index("session")
    rows = {s: dict(share=m.excess[s] / u.excess[s],
                    not_explained=not ds.behaviour_explains([u.excess[s]], [m.excess[s]], [m.ratio_lo[s]], 1)[0])
            for s in m.index}
    return pd.DataFrame.from_dict(rows, orient="index", columns=["share", "not_explained"])


def per_session(dirs, split, ratios, errors, diffs, names) -> pd.DataFrame:
    """One row per session: the tested values and whether the session counts for S5.1–S5.3."""
    names = list(names)
    aim = split.assign(d=split.aim_spread4 - split.aim_adjacent4).pivot(index="session", columns="adapter", values="d")
    un = ratios[(ratios.analysis == "unmatched") & (ratios.measure == "pop")].set_index("session")
    dm = diffs[diffs.window == MAIN].pivot(index="session", columns="comparison", values="mean_diff")
    out = pd.DataFrame({
        "S1": lt.d_s(dirs, "means", "spread4", "adjacent4"), "S2": lt.d_s(dirs, "offset", "spread4", "adjacent4"),
        "S3": lt.family_harm(dirs, "offset", "spread4"), "S4-means": aim.means, "S4-offset": aim.offset,
        "ratio": un.ratio, "ratio_lo": un.ratio_lo, "M1−M2": dm["M1−M2"], "M0−M2": dm["M0−M2"]}).reindex(names)
    if out.isna().any().any():
        raise ValueError(f"missing values:\n{out[out.isna().any(axis=1)]}")
    ne = not_explained(ratios).reindex(names)                      # NaN = too few matched trials to judge
    out["excess_share"] = ne.share.astype(float)
    out["judged"] = ne.share.notna()
    out["ok_S5.1"] = out.ratio_lo > 1
    out["ok_S5.2"] = ne.not_explained.eq(True)
    out["ok_S5.3"] = m2_wins(errors, diffs).reindex(names).eq(True)
    return out


def tests(per) -> pd.DataFrame:
    """The 8 tests on the sessions (rows) of per_session()."""
    n, n_min = len(per), sessions.min_sessions(len(per))
    rows = []
    for t in TESTS:
        r = dict(test=t, role="primary" if t == "S1" else "secondary", n=n, need=n_min)
        if t.startswith("S5"):
            col = {"S5.1": "ratio", "S5.2": "excess_share", "S5.3": "M1−M2"}[t]
            r.update(count=int(per[f"ok_{t}"].sum()), quantity=col, mean=per[col].mean(), median=per[col].median())
            passes = r["count"] >= n_min
            if t == "S5.2":
                judged = int(per.judged.sum())
                r.update(n=judged, need=sessions.min_sessions(judged))
                passes = r["count"] >= r["need"]
                if judged < -(-3 * n // 4):
                    rows.append(dict(r, verdict="not testable"))
                    continue
        else:
            v = per[t]
            r.update(count=int((v > 0).sum() if t.startswith("S4") else (v < 0).sum()),
                     quantity={"S1": "D_s", "S2": "D_s", "S3": "H_spread4"}.get(t, "aim difference"),
                     mean=v.mean(), median=v.median())
            passes = r["count"] >= n_min
            if t in ("S1", "S2", "S3"):
                r["ci_low"], r["ci_high"] = lt.boot_ci(v)
                r["median_low"], r["median_high"] = lt.boot_ci(v, stat=np.median)
            if t in ("S1", "S2"):
                passes = lt.verdict(v, n_min)["passes"]
        rows.append(dict(r, verdict="PASS" if passes else "FAIL"))
    return pd.DataFrame(rows)
