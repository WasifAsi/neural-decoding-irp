"""scripts/make_results_manifest.py: verify() accepts an exact copy and finds changed and missing files."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import make_results_manifest as mm  # noqa: E402


def test_verify_finds_changed_and_missing(tmp_path):
    (tmp_path / "final" / "a").mkdir(parents=True)
    for name in ("x.csv", "a/y.csv"):
        (tmp_path / "final" / name).write_text(name)
    (tmp_path / "other.csv").write_text("not listed")
    files = mm.listed_files(tmp_path)
    assert files == ["final/a/y.csv", "final/x.csv"]
    manifest = {f: mm.sha256(tmp_path / f) for f in files}
    assert mm.verify(tmp_path, manifest) == []
    (tmp_path / "final" / "x.csv").write_text("changed")
    (tmp_path / "final" / "a" / "y.csv").unlink()
    assert mm.verify(tmp_path, manifest) == ["missing: final/a/y.csv", "different: final/x.csv"]


def test_add_folder_keeps_old_lines(tmp_path):
    root, backup = tmp_path / "results", tmp_path / "backup"
    for d in (root, backup):
        (d / "final").mkdir(parents=True)
        (d / "final" / "x.csv").write_text("x")
    old = f"{mm.sha256(root / 'final' / 'x.csv')}  final/x.csv\n"
    (root / mm.NAME).write_text(old, newline="\n")
    (root / "exploratory3").mkdir()
    (root / "exploratory3" / "y.csv").write_text("y")
    mm.add_folder(root, "exploratory3", backup)
    text = (root / mm.NAME).read_text()
    assert text.startswith(old) and text.count("\n") == 2
    assert (backup / mm.NAME).read_text() == text and (backup / "exploratory3" / "y.csv").read_text() == "y"
