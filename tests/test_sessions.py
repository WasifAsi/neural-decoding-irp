"""Tests for irp.sessions (session roles = CLAUDE.md decision 7)."""
import pytest

from irp import sessions


def test_counts_match_decision_7():
    assert len(sessions.development("Chewie")) == 5 and len(sessions.final("Chewie")) == 6
    assert sessions.development("Mihili") == [] and len(sessions.final("Mihili")) == 10


def test_roles_are_chronological_and_disjoint():
    for monkey in sessions.ROLES:
        names = [sessions.source(monkey)] + sessions.development(monkey) + sessions.final(monkey)
        dates = [sessions.date_of(n) for n in names]
        assert dates == sorted(dates) and len(set(names)) == len(names)   # source < dev < final in time


@pytest.mark.parametrize("name, expected", [
    ("Chewie_20160927_001", "source"), ("Chewie_20161007_001", "development"),
    ("Chewie_20161011_001", "final"), ("Mihili_20140203_001", "source"),
    ("Mihili_20140307_001", "final"), ("Chewie_20990101_001", "unassigned"), ("Other_20160101_001", "unassigned"),
    ("Jango_20150801_001", "source"), ("Jango_20150808_001", "development"), ("Jango_20150809_001", "final"),
    ("Jango_20150730_001", "unassigned"), ("Jango_20150831_001", "unassigned"),
    ("Spike_20120822_001", "source"), ("Spike_20121017_001", "development"), ("Spike_20121018_001", "final"),
    ("Spike_20120821_001", "unassigned"), ("Spike_20120928_001", "unassigned"),
])
def test_role(name, expected):
    assert sessions.role(name) == expected


@pytest.mark.parametrize("name, days", [("Chewie_20160927_001", 0), ("Chewie_20160928_001", 1),
                                        ("Chewie_20161007_001", 10), ("Mihili_20140211_001", 8)])
def test_days_since_source(name, days):
    assert sessions.days_since_source(name) == days


def test_check_not_final(monkeypatch):
    sessions.check_not_final("Chewie_20160928_001")               # development: fine
    monkeypatch.setattr(sessions, "frozen", lambda path=None: False)
    with pytest.raises(ValueError, match="final-test"):
        sessions.check_not_final("Chewie_20161104_001")
    monkeypatch.setattr(sessions, "frozen", lambda path=None: True)
    sessions.check_not_final("Chewie_20161104_001")               # allowed once FROZEN.md is frozen


def test_frozen_reads_the_status_line(tmp_path):
    f = tmp_path / "FROZEN.md"
    assert not sessions.frozen(f)                                  # missing file
    f.write_text("# x\n\n> **STATUS: DRAFT (2026-12-20), NOT FROZEN.**\n", encoding="utf-8")
    assert not sessions.frozen(f)
    f.write_text("# x\n\n> **STATUS: FROZEN (2026-12-20).** Approved.\n", encoding="utf-8")
    assert sessions.frozen(f)


def test_lists_are_copies():
    sessions.development("Chewie").append("x")
    assert "x" not in sessions.development("Chewie")


def test_min_sessions_matches_the_frozen_counts():
    assert [sessions.min_sessions(n) for n in (5, 6, 10, 9, 4)] == [4, 5, 8, 8, 4]


def test_run_plan_defaults_and_final(tmp_path):
    p = sessions.run_plan([])
    assert p["monkey"] == "Chewie" and p["role"] == "development" and p["n_min"] == 4 and len(p["targets"]) == 5
    assert sessions.out_dir(tmp_path, "drift", p) == tmp_path / "drift" and sessions.figure_name("d.png", p) == "d.png"
    q = sessions.run_plan(["--monkey", "Mihili", "--role", "final", "--workers", "3"])
    assert q["n_min"] == 8 and q["source"] == "Mihili_20140203_001" and q["rest"] == ["--workers", "3"]
    assert sessions.out_dir(tmp_path, "drift", q) == tmp_path / "final" / "Mihili" / "drift"
    assert sessions.figure_name("d.png", q) == "final_mihili_d.png"
    with pytest.raises(SystemExit):
        sessions.run_plan(["--monkey", "Mihili"])          # Mihili has no development sessions


def test_jango_counts_match_the_audit_rule():
    assert len(sessions.development("Jango")) == 4 and len(sessions.final("Jango")) == 12


def test_jango_final_locked_until_frozen_v2(monkeypatch):
    """Jango final sessions are locked by FROZEN_v2.md, independently of Study 1's FROZEN.md."""
    assert sessions.lock_file("Jango_20151102_001") == sessions.FROZEN_V2_FILE
    assert sessions.lock_file("Chewie_20161104_001") == sessions.FROZEN_FILE
    monkeypatch.setattr(sessions, "frozen", lambda path=None: path == sessions.FROZEN_FILE)  # v1 frozen, v2 not
    sessions.check_not_final("Chewie_20161104_001")                # Study 1 final: unlocked
    sessions.check_not_final("Jango_20150801_001")                 # Jango source: fine
    sessions.check_not_final("Jango_20150808_001")                 # Jango development: fine
    with pytest.raises(ValueError, match="FROZEN_v2.md"):
        sessions.check_not_final("Jango_20151102_001")
    monkeypatch.setattr(sessions, "frozen", lambda path=None: True)
    sessions.check_not_final("Jango_20151102_001")                 # allowed once FROZEN_v2.md is frozen


def test_jango_final_unlocked_by_frozen_v2():
    """FROZEN_v2.md was frozen on 2026-12-21 (tag study2-frozen): Jango final sessions are now allowed."""
    assert sessions.frozen(sessions.FROZEN_V2_FILE)
    for name in sessions.final("Jango"):
        sessions.check_not_final(name)


def test_run_plan_jango():
    p = sessions.run_plan(["--monkey", "Jango", "--role", "final"])
    assert p["source"] == "Jango_20150801_001" and len(p["targets"]) == 12 and p["n_min"] == 10


def test_spike_final_locked_until_frozen_v3(monkeypatch):
    """Study 3: all Spike final sessions are refused until FROZEN_v3.md is frozen, whatever FROZEN(_v2).md say."""
    assert len(sessions.development("Spike")) == 4 and len(sessions.final("Spike")) == 8
    monkeypatch.setattr(sessions, "frozen", lambda path=None: path != sessions.FROZEN_V3_FILE)   # v1, v2 frozen; v3 not
    for name in [sessions.source("Spike")] + sessions.development("Spike"):
        sessions.check_not_final(name)
    for name in sessions.final("Spike"):
        with pytest.raises(ValueError, match="FROZEN_v3.md"):
            sessions.check_not_final(name)
    sessions.check_not_final("Jango_20151102_001")                 # Study 2 unaffected
    monkeypatch.setattr(sessions, "frozen", lambda path=None: True)
    sessions.check_not_final("Spike_20121112_001")                 # allowed once FROZEN_v3.md is frozen


def test_spike_final_unlocked_by_frozen_v3():
    """FROZEN_v3.md was frozen on 2026-12-22 (tag study3-frozen): Spike final sessions are now allowed."""
    assert sessions.frozen(sessions.FROZEN_V3_FILE)
    for name in sessions.final("Spike"):
        sessions.check_not_final(name)


def test_spike_model_load_refused(monkeypatch):
    """model.load refuses a final Spike session before it looks for any file."""
    from irp import model
    monkeypatch.setattr(sessions, "frozen", lambda path=None: path != sessions.FROZEN_V3_FILE)
    with pytest.raises(ValueError, match="FROZEN_v3.md"):
        model.load("Spike_20121112_001", paths={"data_root": "does-not-exist"})


def test_run_plan_refuses_spike():
    with pytest.raises(SystemExit):
        sessions.run_plan(["--monkey", "Spike"])
