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
