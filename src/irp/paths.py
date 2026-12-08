"""Find local data and results folders from configs/paths.local.yaml."""
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def load_paths() -> dict:
    local = REPO_ROOT / "configs" / "paths.local.yaml"
    if not local.exists():
        raise FileNotFoundError(
            "Missing configs/paths.local.yaml — copy configs/paths.example.yaml and set data_root."
        )
    cfg = yaml.safe_load(local.read_text())
    return {
        "data_root": Path(cfg["data_root"]),
        "results_root": REPO_ROOT / cfg.get("results_root", "results"),
    }
