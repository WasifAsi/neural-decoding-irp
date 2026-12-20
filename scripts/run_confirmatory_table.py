"""All 10 confirmatory tests of FROZEN.md §7 in one table, whatever the outcome (no multiplicity correction).

RQ2: claims 2a and 2b × scores R and R_MA (means adapter) × Chewie and Mihili = 8 tests;
RQ3: one per monkey = 2 tests. Reads the final runs of scripts/run_score_real.py and scripts/run_restrict.py:

    python scripts/run_confirmatory_table.py   -> results/final/confirmatory_tests.csv, .txt
"""
import pandas as pd

from irp.paths import load_paths

MONKEYS = ("Chewie", "Mihili")
SCORES = (("R (means)", "R"), ("R_MA (means)", "R_MA"))


def rows_for(base, monkey):
    """The 5 tests of one monkey: 2a (R, R_MA), 2b (R, R_MA), RQ3."""
    test = pd.read_csv(base / "score_real" / "test.csv")
    b = pd.read_csv(base / "score_real" / "claim2b.csv")
    crit = pd.read_csv(base / "restrict" / "criterion.csv").iloc[0]
    out = []
    for name, short in SCORES:
        r = test[(test.adapter == "means") & (test.score == name)].iloc[0]
        out.append(dict(monkey=monkey, rq="RQ2", test=f"2a {short} predicts harm", estimate=r.auroc, ci_lo=r.ci_lo,
                        ci_hi=r.ci_hi, rule="AUROC ≥ 0.7 and CI lower end > 0.5",
                        PASS=bool(r.auroc >= 0.7 and r.ci_lo > 0.5)))
    for name, short in SCORES:
        r = b[b.score == name].iloc[0]
        out.append(dict(monkey=monkey, rq="RQ2", test=f"2b {short} − U (AUROC difference)", estimate=r["diff"],
                        ci_lo=r.ci_lo, ci_hi=r.ci_hi, rule="paired CI above 0", PASS=bool(r.ci_lo > 0)))
    out.append(dict(monkey=monkey, rq="RQ3", test="selective − shrinkage, E_O (Δ)", estimate=crit.delta_mean,
                    ci_lo=crit.ci_lo, ci_hi=crit.ci_hi,
                    rule=f"Δ < 0, CI excludes 0, E_C ratio ≤ 1.05 (ratio {crit.ec_ratio:.3f})",
                    PASS=bool(crit.PASS)))
    return out


def main():
    paths = load_paths()
    final = paths["results_root"] / "final"
    tab = pd.DataFrame([r for m in MONKEYS for r in rows_for(final / m, m)])
    assert len(tab) == 10
    tab["verdict"] = tab.PASS.map({True: "PASS", False: "FAIL"})
    tab.to_csv(final / "confirmatory_tests.csv", index=False)
    pd.set_option("display.width", 220)
    text = ("All 10 confirmatory tests (FROZEN.md §7; each at its own threshold, no multiplicity correction):\n"
            + tab.drop(columns="PASS").round(4).to_string(index=False)
            + f"\n\n{int(tab.PASS.sum())} of 10 PASS.")
    print(text)
    (final / "confirmatory_tests.txt").write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
