"""Study 3 tests (irp.study3): thresholds at the edge, direction of every inequality, missing data."""
import numpy as np
import pandas as pd
import pytest

from irp import sessions, study3 as s3

NAMES = sessions.final("Spike")


def table(**change):
    """A per-session table where every test passes 8/8; change = {column: values}."""
    t = pd.DataFrame({"S1": -0.3, "S2": -0.1, "S3": -0.2, "S4-means": 0.2, "S4-offset": 0.1, "ratio": 5.0, "ratio_lo": 4.0,
                      "M1−M2": 0.01, "M0−M2": 0.02, "excess_share": 0.9, "judged": True, "ok_S5.1": True,
                      "ok_S5.2": True, "ok_S5.3": True}, index=NAMES)
    for k, v in change.items():
        t[k] = v
    return t


def verdicts(t):
    return s3.tests(t).set_index("test").verdict


def test_eight_tests_one_primary():
    t = s3.tests(table())
    assert list(t.test) == list(s3.TESTS) and len(t) == 8 and (t.role == "primary").sum() == 1
    assert (t.verdict == "PASS").all() and (t.need == 7).all()
    assert s3.tests(table().drop("Spike_20121108_001")).need.eq(6).all()
    assert s3.sign_test_p(7, 8) == 9 / 256 and s3.sign_test_p(6, 7) == 8 / 128


@pytest.mark.parametrize("col,test,good,bad", [
    ("S3", "S3", -0.01, 5.0), ("S4-means", "S4-means", 0.01, -5.0), ("S4-offset", "S4-offset", 0.01, 0.0),
    ("ok_S5.1", "S5.1", True, False), ("ok_S5.2", "S5.2", True, False), ("ok_S5.3", "S5.3", True, False)])
def test_seven_pass_six_fail(col, test, good, bad):
    assert verdicts(table(**{col: [good] * 7 + [bad]}))[test] == "PASS"
    v = verdicts(table(**{col: [good] * 6 + [bad] * 2}))
    assert v[test] == "FAIL" and (v.drop(test) == "PASS").all()


@pytest.mark.parametrize("judged,ok,verdict", [(7, 6, "PASS"), (7, 5, "FAIL"), (6, 5, "PASS"), (6, 4, "FAIL"),
                                                (5, 5, "not testable"), (0, 0, "not testable")])
def test_s52_counts_judgeable_sessions_only(judged, ok, verdict):
    t = table(**{"judged": [True] * judged + [False] * (8 - judged), "ok_S5.2": [True] * ok + [False] * (8 - ok)})
    v = verdicts(t)
    assert v["S5.2"] == verdict and (v.drop("S5.2") == "PASS").all()


def test_s52_without_one_session():
    t = table(**{"judged": [True] * 6 + [False, True], "ok_S5.2": [True] * 5 + [False] * 3}).iloc[:7]
    r = s3.tests(t).set_index("test").loc["S5.2"]                  # 7 sessions, 6 judgeable: need 5
    assert (r["n"], r.need, r["count"], r.verdict) == (6, 5, 5, "PASS")
    t["judged"] = [True] * 5 + [False] * 2
    assert verdicts(t)["S5.2"] == "not testable"


def test_analysed_needs_the_checks(tmp_path, monkeypatch):
    monkeypatch.setattr(sessions, "frozen", lambda path=None: False)
    with pytest.raises(ValueError, match="FROZEN_v3"):
        s3.analysed("final", tmp_path)
    monkeypatch.setattr(sessions, "check_not_final", lambda s: None)
    with pytest.raises(FileNotFoundError):
        s3.analysed("final", tmp_path)
    d = tmp_path / "final" / "Spike" / "final_checks"
    d.mkdir(parents=True)
    pd.DataFrame(dict(session=NAMES, passes=[True] * 7 + [False])).to_csv(d / "checks.csv", index=False)
    assert s3.analysed("final", tmp_path) == NAMES[:7]
    plan = dict(monkey="Jango", targets=["x"])
    assert s3.limit_plan(plan, tmp_path) is plan
    assert s3.limit_plan(dict(monkey="Spike", role="final"), tmp_path)["n_min"] == 6


def test_s1_needs_the_ci_but_s3_does_not():
    x = [-0.01] * 7 + [5.0]                                       # 7 of 8 below 0, mean CI not
    v = verdicts(table(S1=x, S2=x, S3=x))
    assert v["S1"] == "FAIL" and v["S2"] == "FAIL" and v["S3"] == "PASS"


def drift_tables():
    r = [dict(session=s, analysis=a, measure="pop", excess=e, ratio=5.0, ratio_lo=lo) for s, em, lo_m in
         (("a", 0.9, 2.0), ("b", 0.5, 2.0), ("c", 0.9, 1.0)) for a, e, lo in
         (("unmatched", 1.0, 3.0), ("unmatched_at_km", 1.0, 3.0), ("matched", em, lo_m))]
    r.append(dict(session="d", analysis="unmatched", measure="pop", excess=1.0, ratio=5.0, ratio_lo=1.0))
    e = [dict(window=w, session=s, model=m, error=x) for w in (s3.MAIN, "0→+300") for s in "abcd"
         for m, x in dict(M0=3, M1=2, M2=2.5 if s == "b" else 1, M3=0).items()]
    d = [dict(window=w, session=s, comparison=c, mean_diff=1.0, ci_lo=0.0 if (s, c) == ("c", "M1−M2") else 0.5)
         for w in (s3.MAIN, "0→+300") for s in "abcd" for c in ("M1−M2", "M0−M2", "M2−M3")]
    return pd.DataFrame(r), pd.DataFrame(e), pd.DataFrame(d)


def layout_tables():
    dirs = [dict(session=s, arrangement=f, direction=k, calibrated=False, mse_none=1.0, mse_means=m, mse_offset=o)
            for s in "abcd" for k in range(8) for f, m, o in (("spread4", 0.9, 0.8), ("adjacent4", 1.2, 0.9))]
    split = [dict(session=s, adapter=a, aim_spread4=0.6, aim_adjacent4=0.2) for s in "abcd" for a in ("means", "offset")]
    return pd.DataFrame(dirs), pd.DataFrame(split)


def test_per_session_values_and_s5_conditions():
    p = s3.per_session(*layout_tables(), *drift_tables(), list("abcd"))
    assert np.allclose(p[["S1", "S2", "S3", "S4-means"]], [[-0.3, -0.1, -0.2, 0.4]] * 4)
    assert list(p["ok_S5.1"]) == [True, True, True, False]
    assert list(p["ok_S5.2"]) == [True, False, False, False]      # b: 50% share, c: interval includes 1, d: no match
    assert list(p["judged"]) == [True, True, True, False]
    assert list(p["ok_S5.3"]) == [True, False, False, True]       # b: M1 is lower, c: CI touches 0


def test_missing_session_is_an_error():
    with pytest.raises(ValueError, match="missing"):
        s3.per_session(*layout_tables(), *drift_tables(), list("abcde"))
