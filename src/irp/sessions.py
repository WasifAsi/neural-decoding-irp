"""Session roles per monkey: the single source of truth for CLAUDE.md decision 7 (= Methodology v5 Table 4).

    Chewie  source 2016-09-27 | development 09-28 09-29 09-30 10-06 10-07 | final 10-11 10-12 10-13 11-02 11-03 11-04
    Mihili  source 2014-02-03 | (no development sessions)              | final 02-11 … 03-07 (10 sessions)
    Jango   (Study 2) source 2015-08-01 | development 08-05 08-06 08-07 08-08 | final 08-09 … 11-02 (12 sessions)
            set by the rule in docs/research_log.md (2026-12-21, written before loading), applied by
            scripts/run_jango_audit.py; 07-30, 07-31, 08-31 fail the 12-per-direction-per-half check.
    Spike   (Study 3) source 2012-08-22 | development 08-23 08-24 10-15 10-17 | final 10-18 … 11-12 (8 sessions)
            same rule (docs/research_log.md, 2026-12-22, bfbdce8), applied by scripts/run_spike_audit.py;
            08-21, 08-29, 08-31, 09-05, 09-28 fail the 12-per-direction-per-half check.

Final sessions are not touched until settings are frozen in FROZEN.md: scripts that must not
see them call check_not_final(name) before loading. The guard is lifted only while FROZEN.md's status
line says FROZEN (set in the gate-B commit, 2026-12-20). Study 2 (Jango) has its own lock: its final
sessions stay locked until FROZEN_v2.md is frozen (same status-line test). Study 3 (Spike): FROZEN_v3.md.
"""
from datetime import date

from irp.data import parse_name
from irp.paths import REPO_ROOT

FROZEN_FILE = REPO_ROOT / "FROZEN.md"
FROZEN_V2_FILE = REPO_ROOT / "FROZEN_v2.md"       # Study 2 (Jango)
FROZEN_V3_FILE = REPO_ROOT / "FROZEN_v3.md"       # Study 3 (Spike); does not exist yet = locked
STUDY1 = ("Chewie", "Mihili")
FROZEN_MARK = "> **STATUS: FROZEN"

ROLES = {
    "Chewie": dict(
        source="Chewie_20160927_001",
        development=["Chewie_20160928_001", "Chewie_20160929_001", "Chewie_20160930_001",
                     "Chewie_20161006_001", "Chewie_20161007_001"],
        final=["Chewie_20161011_001", "Chewie_20161012_001", "Chewie_20161013_001",
               "Chewie_20161102_001", "Chewie_20161103_001", "Chewie_20161104_001"],
    ),
    "Mihili": dict(
        source="Mihili_20140203_001",
        development=[],
        final=["Mihili_20140211_001", "Mihili_20140217_001", "Mihili_20140218_001",
               "Mihili_20140225_001", "Mihili_20140227_001", "Mihili_20140228_001",
               "Mihili_20140303_001", "Mihili_20140304_001", "Mihili_20140306_001",
               "Mihili_20140307_001"],
    ),
    "Jango": dict(                                   # Study 2; results/jango_audit/session_roles.csv
        source="Jango_20150801_001",
        development=["Jango_20150805_001", "Jango_20150806_001", "Jango_20150807_001", "Jango_20150808_001"],
        final=["Jango_20150809_001", "Jango_20150820_001", "Jango_20150824_001", "Jango_20150825_001",
               "Jango_20150826_001", "Jango_20150827_001", "Jango_20150828_001", "Jango_20150905_001",
               "Jango_20150906_001", "Jango_20150908_001", "Jango_20151029_001", "Jango_20151102_001"],
    ),
    "Spike": dict(                                   # Study 3; results/spike_audit/session_roles.csv
        source="Spike_20120822_001",
        development=["Spike_20120823_003", "Spike_20120824_001", "Spike_20121015_001", "Spike_20121017_001"],
        final=["Spike_20121018_001", "Spike_20121023_002", "Spike_20121025_001", "Spike_20121105_001",
               "Spike_20121107_001", "Spike_20121108_001", "Spike_20121109_001", "Spike_20121112_001"],
    ),
}


def source(monkey) -> str:
    """Name of the monkey's source session, e.g. 'Chewie_20160927_001'."""
    return ROLES[monkey]["source"]


def development(monkey) -> list:
    """Development session names, in date order (empty for Mihili)."""
    return list(ROLES[monkey]["development"])


def final(monkey) -> list:
    """Final-test session names, in date order."""
    return list(ROLES[monkey]["final"])


def monkey_of(name) -> str:
    """'Chewie_20160928_001' -> 'Chewie'."""
    return parse_name(name)[1]


def date_of(name) -> str:
    """'Chewie_20160928_001' -> '2016-09-28'."""
    return parse_name(name)[2]


def role(name) -> str:
    """'source', 'development', 'final' or 'unassigned' for a session name."""
    r = ROLES.get(monkey_of(name))
    if r is None:
        return "unassigned"
    if name == r["source"]:
        return "source"
    if name in r["development"]:
        return "development"
    if name in r["final"]:
        return "final"
    return "unassigned"


def days_since_source(name) -> int:
    """Calendar days from the monkey's source session to this session (source -> 0)."""
    d0 = date.fromisoformat(date_of(source(monkey_of(name))))
    return (date.fromisoformat(date_of(name)) - d0).days


def frozen(path=None) -> bool:
    """True if FROZEN.md exists and its status line starts with '> **STATUS: FROZEN'."""
    path = FROZEN_FILE if path is None else path
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return False
    return any(line.startswith(FROZEN_MARK) for line in lines)


def lock_file(name):
    """The freeze file that unlocks this session's final sessions: FROZEN.md (Study 1), FROZEN_v2.md (Jango) or
    FROZEN_v3.md (Spike)."""
    monkey = monkey_of(name)
    return FROZEN_FILE if monkey in STUDY1 else FROZEN_V3_FILE if monkey == "Spike" else FROZEN_V2_FILE


def check_not_final(name):
    """Raise ValueError if `name` is a final-test session and its freeze file (FROZEN.md for Chewie / Mihili,
    FROZEN_v2.md for Jango, FROZEN_v3.md for Spike) is not frozen. Call before loading neural data."""
    lock = lock_file(name)
    if role(name) == "final" and not frozen(lock):
        raise ValueError(f"{name} is a final-test session; it must not be used before {lock.name} is frozen")


ROLES_RUN = ("development", "final")


def min_sessions(n) -> int:
    """Session-count verdict threshold = ⌈0.8 n⌉: 5 → 4 (development rule), 6 → 5, 10 → 8 (FROZEN.md §7, §13)."""
    return -(-4 * int(n) // 5)


def run_plan(argv=None, description=None, extra=()) -> dict:
    """Which sessions a Plan A script runs on (FROZEN.md §10): --monkey Chewie|Mihili, --role development|final.

    Default = Chewie development (the development run, outputs unchanged). Returns monkey, role, source, targets
    (date order), n_min (= min_sessions(len(targets))), label (e.g. 'Mihili, 10 final days') and the options not
    used here (rest, for the script's own arguments). extra: monkeys only some scripts support (Spike: the two
    drift scripts of FROZEN_v3 §7 S5); every other script refuses them."""
    import argparse
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--monkey", default="Chewie", choices=[*STUDY1, "Jango", *extra])
    ap.add_argument("--role", default="development", choices=ROLES_RUN)
    opt, rest = ap.parse_known_args(argv)
    targets = development(opt.monkey) if opt.role == "development" else final(opt.monkey)
    if not targets:
        ap.error(f"{opt.monkey} has no {opt.role} sessions")
    return dict(monkey=opt.monkey, role=opt.role, source=source(opt.monkey), targets=targets,
                n_min=min_sessions(len(targets)), label=f"{opt.monkey}, {len(targets)} {opt.role} days", rest=rest)


def out_dir(results_root, name, plan):
    """results/<name> for the Chewie development run (unchanged); results/final/<monkey>/<name> otherwise."""
    if plan["role"] == "development" and plan["monkey"] == "Chewie":
        return results_root / name
    return results_root / plan["role"] / plan["monkey"] / name


def figure_name(name, plan) -> str:
    """docs/figures file name: unchanged for the development run, else '<role>_<monkey>_<name>'."""
    if plan["role"] == "development" and plan["monkey"] == "Chewie":
        return name
    return f"{plan['role']}_{plan['monkey'].lower()}_{name}"
