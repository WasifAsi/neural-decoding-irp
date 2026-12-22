"""Study 3: all 8 tests of FROZEN_v3.md §7 in one table (S1 primary first), whatever the outcome.

    python scripts/run_spike_table.py [--role development|final]

development = dry run on the 4 development sessions: a code check, not a test. final is refused (irp guard) until
FROZEN_v3.md is frozen; it uses the sessions that pass §13 (results/final/Spike/final_checks/checks.csv) and adds the
§9 sensitivity set without 11-08.
Run first, same role: run_spike_ds.py, run_drift_size.py --monkey Spike, run_drift_models.py --monkey Spike.
Outputs: results/<role>/Spike/table/{tests.csv, per_session.csv, summary.txt}.
"""
import argparse

import pandas as pd

from irp import sessions, study3
from irp.paths import load_paths

MONKEY, CATCH = "Spike", "Spike_20121108_001"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", default="development", choices=("development", "final"))
    role = ap.parse_args().role
    names = sessions.development(MONKEY) if role == "development" else sessions.final(MONKEY)
    for s in names:
        sessions.check_not_final(s)                                   # refuse final before any work
    root = load_paths()["results_root"]
    rdir, layout = root / role / MONKEY, root / "spike_ds" / role
    sets = {f"all {len(names)}": names}
    if role == "final":
        chk = pd.read_csv(rdir / "final_checks" / "checks.csv")
        names = [s for s in names if s in set(chk.session[chk.passes.eq(True)])]
        sets = {f"all {len(names)}": names, "without 11-08": [s for s in names if s != CATCH]}
    dirs = pd.concat([pd.read_csv(layout / "batches" / f"{s}_dirs.csv") for s in names], ignore_index=True)
    per = study3.per_session(dirs, pd.read_csv(layout / "split.csv"), pd.read_csv(rdir / "drift_size" / "ratios.csv"),
                             pd.read_csv(rdir / "drift_models" / "model_errors.csv"),
                             pd.read_csv(rdir / "drift_models" / "model_diffs.csv"), names)
    tab = pd.concat([study3.tests(per.loc[v]).assign(set=k) for k, v in sets.items()], ignore_index=True)
    out = rdir / "table"
    out.mkdir(parents=True, exist_ok=True)
    per.to_csv(out / "per_session.csv", index_label="session")
    tab.to_csv(out / "tests.csv", index=False)

    # the drift counts must equal the ones the drift scripts printed (S5.2: explained = judged − not explained)
    text = "".join((rdir / d / "verdict.txt").read_text(encoding="utf-8") for d in ("drift_size", "drift_models"))
    n_all, judged = len(sessions.development(MONKEY) if role == "development" else sessions.final(MONKEY)), int(per.judged.sum())
    v1, v2 = (next(x for x in text.splitlines() if x.startswith(f"VERDICT {i} ") and "(a) population" in x) for i in (1, 2))
    m2 = next(x for x in text.splitlines() if x.startswith("VERDICT 1 M2"))
    same = (f"({int(per['ok_S5.1'].sum())}/{n_all})" in v1.split(";")[0]
            and f"({judged - int(per['ok_S5.2'].sum())}/{judged})" in v2.split(";")[0]
            and f"({int(per['ok_S5.3'].sum())}/{n_all}:" in m2) if len(names) == n_all else "not compared (sessions excluded)"

    L = ["Study 3 (Spike ISO 2012): all 8 tests, FROZEN_v3.md §7 — "
         + ("DRY RUN on development sessions (code check, not a test)" if role == "development" else "FINAL"),
         f"S5 counts equal the drift scripts' own counts: {same}", ""]
    for k in sets:
        t = tab[tab.set == k]
        n, need = int(t.n.iloc[0]), int(t.need.iloc[0])
        L += [f"=== {k}: need {need} of {n} (one-sided sign test p = {study3.sign_test_p(need, n):.4f}) ==="]
        for r in t.itertuples():
            ci = f" [{r.ci_low:+.3f}, {r.ci_high:+.3f}]" if pd.notna(r.ci_low) else ""
            mci = f" [{r.median_low:+.3f}, {r.median_high:+.3f}]" if pd.notna(r.median_low) else ""
            L.append(f"  {r.test:10s} {r.role:9s} {r.count}/{r.n} -> {r.verdict}   {r.quantity}: mean {r.mean:+.4f}{ci}; "
                     f"median {r.median:+.4f}{mci}")
        L.append("")
    L += ["S5.3 also: M0−M2 mean {:+.4f}, median {:+.4f}".format(per["M0−M2"].mean(), per["M0−M2"].median()),
          f"S5.2: {judged} of {len(per)} sessions had enough matched trials to judge", "", "Per session:",
          per.round(4).T.to_string()]
    (out / "summary.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    if same is False:
        raise SystemExit("STOP: S5 counts differ from the drift scripts")


if __name__ == "__main__":
    main()
