"""Study 3: behaviour-matched trial pairs per direction on Spike, for the S5.2 "judgeable" rule (research log
2026-12-22, cb2d083). BEHAVIOUR ONLY: trial table and cursor. Opening any spike field stops the script.

Same matching as scripts/run_drift_size.py (irp.drift_size.match_trials: peak speed and duration, scaled by the source
day's SD, caliper 0.5). Judgeable = km >= 2, i.e. at least 4 pairs in every direction. Checked first on the
development sessions against the saved results/development/Spike/drift_size/matching.csv.

    python scripts/checks/count_spike_matches.py [--final]
Outputs (--final): results/spike_match_counts/{pairs.csv, summary.txt}
"""
import argparse
import sys
from pathlib import Path

import h5py
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1]))
from run_drift_size import FEATURES  # noqa: E402

from irp import data, drift_size as ds, sessions, spike  # noqa: E402
from irp.paths import load_paths  # noqa: E402

MONKEY = "Spike"
_get = h5py.Group.__getitem__


def guarded(self, key):
    if isinstance(key, str) and "spike" in key.split("/")[-1].lower():
        raise RuntimeError(f"behaviour only: refused to open '{key}'")
    return _get(self, key)


def behaviour(path):
    """(features (n, 2), direction) of the kept trials."""
    sel = spike.select_trials(path, count_spikes=False)
    b, ids = sel["b"], sel["trial_id"]
    move = data.find_movement(b["t"], b["vel"], b["go"][ids])
    assert np.allclose(move["onset"], sel["onset"])
    return ds.behaviour(b["t"], b["pos"], b["go"][ids], move)[FEATURES].to_numpy(), sel["direction"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    opt = ap.parse_args()
    h5py.Group.__getitem__ = guarded
    paths = load_paths()
    files = {p.stem: p for p in paths["data_root"].rglob(f"{MONKEY}_*.mat")}
    f0, d0 = behaviour(files[sessions.source(MONKEY)])
    scale = f0.std(0, ddof=1)
    rows = []
    for name in sessions.development(MONKEY) + (sessions.final(MONKEY) if opt.final else []):
        f1, d1 = behaviour(files[name])
        ms, md = ds.match_trials(f0, d0, f1, d1, scale)
        pairs = np.bincount(d0[ms], minlength=8)
        km = ds.matched_k(d0[ms], d1[md])
        rows.append(dict(session=name, role=sessions.role(name), kept=len(d1), min_kept=np.bincount(d1, minlength=8).min(),
                         **{f"{45 * k}°": pairs[k] for k in range(8)}, pairs=len(ms), min_pairs=pairs.min(), km=km,
                         judgeable=km >= 2))
    t = pd.DataFrame(rows)

    saved = pd.read_csv(paths["results_root"] / "development" / MONKEY / "drift_size" / "matching.csv")
    m = t.merge(saved, on="session", suffixes=("", "_saved"))
    assert len(m) == 4 and (m.pairs == m.pairs_saved).all() and (m.km == m.km_saved).all() \
        and (m.min_pairs == m.min_pairs_per_dir).all(), "development counts differ from the drift script"
    sel = pd.read_csv(paths["results_root"] / "spike_pilot" / "selection.csv").set_index("session")
    assert (t.kept.to_numpy() == sel.n_kept[t.session].to_numpy()).all(), "kept trials differ from selection.csv"
    L = ["Spike: behaviour-matched pairs per direction with the source day (behaviour only; no spike field opened)",
         "checks: development pairs / km equal the drift script's; kept trials equal selection.csv", "", t.to_string(index=False)]
    if opt.final:
        fin = t[t.role == "final"]
        n = int(fin.judgeable.sum())
        L += ["", f"judgeable final sessions (km >= 2 = at least 4 pairs in every direction): {n} of {len(fin)}",
              "not judgeable: " + (", ".join(fin.session[~fin.judgeable]) or "none")]
        out = paths["results_root"] / "spike_match_counts"
        out.mkdir(exist_ok=True)
        t.to_csv(out / "pairs.csv", index=False)
        (out / "summary.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
