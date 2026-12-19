# neural-decoding-irp

Code for the individual research project (IRP):
**Diagnosing and Reducing Harmful Cross-Session Neural Adaptation Under Incomplete Calibration**

Author: Wasif Asi Mohamed Akram — BSc (Hons) AI & Data Science, IIT / Robert Gordon University
Supervisor: Mr. Fouzul Hassan

## Project in one paragraph

A velocity decoder trained on one day's motor-cortex recording loses accuracy on later days, so it is recalibrated with a few new trials. In practice those calibration trials often cover only some reach directions. This project asks whether such incomplete calibration helps the calibrated directions but silently **harms the omitted ones**. It derives a harm estimate from how strongly calibration excites each part of the neural activity, tests whether that estimate predicts omitted-direction harm on held-out sessions (for a linear adapter and for established linear and deep alignment methods), uses it to restrict harmful updates, and, as an extension, to choose which directions to calibrate.

## Status

| Phase | State |
|---|---|
| **B3 Data** (audit, cleaning, loader) | **Done** (budget grid {1, 2, 4, 6} trials per direction × {2, 4, 8} directions and session split decided 2026-12-15) |
| **Neural analyses (phases 0–2)** | **Done** — trajectories, tuning drift (B), coverage pilot (A); Gate N failed v1 and v2 → decoder-led; see [docs/explained/03_neural_analyses.md](docs/explained/03_neural_analyses.md) |
| **B4 Simulation (Gate A)** | **Done** — harm-formula derivation (`docs/maths_note.md`), `simulate.py`; Gate A failed v1 on rule wording (A2, A3), **passed v2** (tag `gate-A`); see [docs/explained/02_simulation.md](docs/explained/02_simulation.md) |
| B5 Core pipeline (model, adapters, score, restriction) | Not started |
| B6 Experiments (RQ1–RQ4, Mihili replication) | Not started |

**Plan update (2026-12-15):** neural analyses done on development sessions — tuning drift (B) and population coverage (A). Coverage failed its reliability checkpoint (Gate N, rules v1 and v2: 3 of 5 sessions), so the paper is decoder-led again; potent/null drift (C) moves into `drift.py`. B4 is done (Gate A passed); next: B5 (`calib.py` → `model.py` → `adapters.py` → `score.py` → `drift.py` → `restrict.py`). See [docs/plan_update_2026-12-15.md](docs/plan_update_2026-12-15.md).

## Data

Public macaque motor-cortex centre-out reaching recordings (Miller lab; Ma et al. 2023, Dryad):
- Chewie CO 2016, 12 sessions (development + primary)
- Mihili CO 2014, 11 sessions (replication)

The `.mat` files (MATLAB v7.3 / HDF5) are **not** stored in this repo.
Copy `configs/paths.example.yaml` to `configs/paths.local.yaml` and set `data_root` to your local dataset folder.

## Preprocessing pipeline (`irp.data.load_session`)

1. **Read** one session at 1 ms: spikes per electrode, cursor position/velocity, trial times and targets.
2. **Labels:** direction from the trial table's `tgtID` (`dir = (2 − tgtID) mod 8`), not from `tgtDir` (which has shifted and first-of-block errors); drop the few trials whose reach disagrees with the label (> 33.75°), and exclude a session if the reach-vs-label fit has R² ≤ 0.5.
3. **Keep good trials:** rewarded, not a bump trial, with a valid movement onset.
4. **Match electrodes by name** (`unit_names`) and keep those present in every session of the monkey (Chewie 92, Mihili 94).
5. **Find movement onset:** last point before peak speed where speed < 20 % of the peak.
6. **Cut and bin:** window from onset − 300 ms to onset + 700 ms in 50 ms bins (20 bins), plus 3 past-only history bins.
7. **Return a `Session`:** `X` (trials × 23 bins × channels, spike counts), `V` (trials × 20 bins × 2, cursor velocity), `direction` (0–7), onset times and an `is_movement` mask (onset → +500 ms).

Square-root transform, standardisation and low-firing-channel removal are fitted on the source session only, so they belong to `model.py`, not the loader. All rules and the evidence behind them: `CLAUDE.md` (Data-cleaning decisions) and `docs/explained/01_data_preprocessing.md`.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate             # Windows
pip install -r requirements.txt
pip install -r requirements-dev.txt   # ruff (linting)
pip install -e .
```

## How to run

Run `scripts/smoke_test.py` before each phase (PASS/FAIL table, < 5 min, exit code 1 on any failure).

```bash
python scripts/smoke_test.py                  # end-to-end smoke test: Chewie source + 09-28 only
pytest                                        # tests (synthetic data + smoke-test checks)
ruff check .                                  # lint: unused imports/variables, errors
python scripts/run_audit.py                   # audit all sessions -> results/audit/
python scripts/run_tuning.py --r2-min 0.10    # tuning drift, source + development sessions -> results/tuning/
python scripts/run_coverage_pilot.py --rule v2  # coverage pilot / Gate N (development sessions) -> results/coverage_pilot_v2/
python scripts/run_gate_a.py                  # Gate A on simulated data (rule v1, ~20 s) -> results/gate_a/
python scripts/run_gate_a.py --rescore v2     # Gate A rule v2 from the saved outputs -> results/gate_a/gate_a_v2.txt
python scripts/checks/inspect_mat.py [file]   # what is inside one .mat file
python scripts/checks/plot_reaches.py         # reach plots, frame map, label-shift test -> results/reach_check/
python scripts/checks/check_trials_channels.py  # direction units, electrodes, block-of-8 -> results/trial_channel_check/
python scripts/checks/check_onset.py          # movement onset and window -> results/onset_check/
python scripts/checks/check_tgtid.py          # tgtID vs tgtDir vs reached direction -> results/tgtid_check/
python scripts/checks/plot_trajectories.py    # direction-mean trajectories in PC1-PC2 -> results/trajectory_check/
```

The check scripts use the same functions as the loader (`irp.data`), so they always check the rules that are actually applied. Session roles (source / development / final) come from `irp.sessions` only.

## Documentation

- [docs/explained/](docs/explained/) — plain-language explanation of each phase:
  - [01_data_preprocessing.md](docs/explained/01_data_preprocessing.md) — the data, cleaning rules and loader (B3)
  - [02_simulation.md](docs/explained/02_simulation.md) — the harm formula, simulator and Gate A (B4)
  - [03_neural_analyses.md](docs/explained/03_neural_analyses.md) — trajectories, tuning drift and coverage / Gate N (phases 0–2)
- [docs/research_log.md](docs/research_log.md) — dated log: what was done, numbers found, decisions, evidence
- `docs/figures/` — key figures referenced from the log and explanations
- `CLAUDE.md` — working rules, data-cleaning decisions, build order

## Layout

| Folder | What goes there |
|---|---|
| `src/irp/` | Library code. Built: data, sessions, trajectories, tuning, coverage, simulate. Planned: calib, model, adapters, score, restrict, drift, planner, evaluate |
| `configs/` | One YAML per experiment |
| `scripts/` | Entry points that run audits and experiments |
| `scripts/checks/` | Data checks that produced the evidence for the cleaning rules |
| `tests/` | Small checks for each module |
| `notebooks/` | Exploration only — never the source of reported results |
| `docs/` | Research log, plain-language explanations, key figures |
| `results/` | One folder per run (not tracked by git) |

## Rules

1. Make the linear/regression pipeline work fully before any deep learning.
2. Every run saves its config next to its results; never overwrite a run.
3. Frozen hyperparameters and tests are recorded in `FROZEN.md` with a date.
