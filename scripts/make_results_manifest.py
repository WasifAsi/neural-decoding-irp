"""SHA-256 manifest of the reported results (results stay git-ignored; only the manifest is committed).

    python scripts/make_results_manifest.py                  # write results/MANIFEST.sha256 (refuses to overwrite)
    python scripts/make_results_manifest.py --copy-to DIR    # copy the listed files to DIR (must not exist), then verify
    python scripts/make_results_manifest.py --add FOLDER [--backup DIR]   # append results/FOLDER; existing lines are kept
    python scripts/make_results_manifest.py --verify DIR     # check DIR against the manifest (DIR may be results/)

One line per file: "<sha256>  <path relative to results/>", the format `sha256sum -c` reads. Fits nothing.
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

from irp.paths import load_paths

PATTERNS = ("final", "jango_ds", "exploratory*", "gate_pilot", "spike_audit", "spike_pilot", "spike_ds",
            "development/Spike", "spike_match_counts",
            "calib_subsets", "jango_calib_subsets", "spike_calib_subsets", "robustness_tuning", "time_trend", "same_day",
            "mlp_decoder", "gru_decoder", "drift_pattern", "cycle_gan_pilot", "cycle_gan")
NAME = "MANIFEST.sha256"


def sha256(path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def listed_files(root) -> list:
    """Every file under the reported folders (and top-level files matching a pattern), as sorted relative paths."""
    tops = [p for pat in PATTERNS for p in root.glob(pat)]
    files = [f for t in tops for f in ([t] if t.is_file() else t.rglob("*")) if f.is_file()]
    return sorted(f.relative_to(root).as_posix() for f in files)


def read_manifest(path) -> dict:
    return {line[66:]: line[:64] for line in path.read_text(encoding="utf-8").splitlines() if line}


def verify(folder, manifest) -> list:
    """Problems found: missing or different files. Files not in the manifest (later runs) are only counted."""
    have = set(listed_files(folder))
    print(f"note: {len(have - set(manifest))} files in {folder} are not in the manifest")
    bad = [f"missing: {f}" for f in manifest if f not in have]
    return bad + [f"different: {f}" for f, h in manifest.items() if f in have and sha256(folder / f) != h]


def add_folder(root, name, backup=None):
    """Append root/name to the manifest and copy it to `backup`. Stops if a listed file changed or name is listed."""
    path, old = root / NAME, read_manifest(root / NAME)
    if any(f.startswith(name + "/") for f in old):
        sys.exit(f"{name} is already in the manifest")
    if backup and (backup / name).exists():
        sys.exit(f"{backup / name} already exists; it is not overwritten")
    for folder in [root] + ([backup] if backup else []):
        bad = verify(folder, old)
        if bad:
            sys.exit("\n".join(bad))
    new = [f for f in listed_files(root) if f.startswith(name + "/")]
    if not new:
        sys.exit(f"nothing to add: no files in {name}, or it is missing from PATTERNS")
    with open(path, "a", encoding="utf-8", newline="\n") as out:
        out.writelines(f"{sha256(root / f)}  {f}\n" for f in new)
    if backup:
        shutil.copytree(root / name, backup / name)
        shutil.copy2(path, backup / NAME)
        bad = verify(backup, read_manifest(path))
        if bad:
            sys.exit("\n".join(bad))
    print(f"added {len(new)} files; {len(old)} earlier entries unchanged; now {len(old) + len(new)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--copy-to", type=Path)
    ap.add_argument("--verify", type=Path)
    ap.add_argument("--add", help="new results folder (e.g. spike_ds or development/Spike) to append to the manifest")
    ap.add_argument("--backup", type=Path, help="with --add: also copy the new files and the manifest there")
    opt = ap.parse_args()
    root = load_paths()["results_root"]
    path = root / NAME
    if opt.add:
        add_folder(root, opt.add, opt.backup)
        return
    target = opt.verify
    if opt.copy_to:
        opt.copy_to.mkdir(parents=True)                       # fails if the backup already exists
        for f in read_manifest(path):
            (opt.copy_to / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / f, opt.copy_to / f)
        shutil.copy2(path, opt.copy_to / NAME)
        target = opt.copy_to
    if target:
        manifest = read_manifest(path)
        bad = verify(target, manifest)
        print("\n".join(bad) or f"OK: {len(manifest)} files in {target} match {NAME}")
        sys.exit(bool(bad))
    if path.exists():
        sys.exit(f"{path} exists; it is not overwritten")
    files = listed_files(root)
    path.write_text("".join(f"{sha256(root / f)}  {f}\n" for f in files), encoding="utf-8", newline="\n")
    print(f"{len(files)} files, {sum((root / f).stat().st_size for f in files) / 1e6:.1f} MB -> {path}")


if __name__ == "__main__":
    main()
