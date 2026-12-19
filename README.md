# neural-decoding-irp

Code for the individual research project (IRP):
**How Motor-Cortex Activity Drifts Across Days, and When It Breaks Neural Decoders Under Incomplete Calibration** (working title, since 2026-12-18)

Author: Wasif Asi Mohamed Akram — BSc (Hons) AI & Data Science, IIT / Robert Gordon University
Mentor: Mr. Fouzul Hassan

## Project in one paragraph

Motor-cortex activity recorded with the same electrodes changes from day to day. This project is **neuroscience-led** (since 2026-12-18): it first describes how that activity drifts across days and how much of the drift remains after matching movement behaviour (RQ1); then asks which parts of the drift (shared, cosine, higher-order) predict the activity of reach directions left out of calibration (RQ2); then relates drift in the dimensions a fixed linear readout uses to errors on omitted directions, beyond the total amount of drift (RQ3); and finally asks how well information available at calibration time predicts harm from relearning a decoder, and how much a restricted update reduces it (RQ4).

## Status

| Phase | State |
|---|---|
| **B3 Data** (audit, cleaning, loader) | **Done** (budget grid {1, 2, 4, 6} trials per direction × {2, 4, 8} directions and session split decided 2026-12-15) |
| **Neural analyses (phases 0–2)** | **Done** — trajectories, tuning drift (B), coverage pilot (A); Gate N failed v1 and v2; see [docs/explained/03_neural_analyses.md](docs/explained/03_neural_analyses.md) |
| **B4 Simulation (Gate A)** | **Done** — harm-formula derivation (`docs/maths_note.md`), `simulate.py`; Gate A failed v1 on rule wording (A2, A3), **passed v2** (tag `gate-A`); see [docs/explained/02_simulation.md](docs/explained/02_simulation.md) |
| **Calibration subsets** (`calib.py`) | **Done** — 5,796 subsets frozen (tag `calib-frozen`) |
| Drift analyses (ΔPD audit, calibration geometry, RQ1, RQ2, Jango/Spike audit) | Next |
| Decoder pipeline (`model.py`, `drift.py`, `adapters.py`, `score.py`, `restrict.py`, Gate B) | Not started |
| Final sessions (after `FROZEN.md`) | Not started |

**Plan update (2026-12-18):** the mentor approved (17 Dec 2026) moving from BCI-led to neuroscience-led, on condition the change is backed by evidence. New research questions and build order: (1) audit of the mean signed ΔPD +6.8°, (2) calibration-geometry check on the 23 frozen sets, (3) RQ1, (4) RQ2 drift models M0–M3, (5) Jango/Spike audit, (6) `model.py`, (7) same-day control feasibility, (8) `drift.py`, (9) controlled simulation, (10) `adapters.py` + `score.py`, (11) `restrict.py`, Gate B, `FROZEN.md`, (12) final sessions. Theory predictions for omitted-direction error are committed before any real-data test. The planner RQ and Cycle-GAN are dropped. See [docs/plan_update_2026-12-18.md](docs/plan_update_2026-12-18.md) (supersedes [docs/plan_update_2026-12-15.md](docs/plan_update_2026-12-15.md)).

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

```bash
pytest                                        # tests (synthetic data, < 2 s)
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
| `src/irp/` | Library code. Built: data, sessions, trajectories, tuning, coverage, simulate, calib. Planned: model, drift, adapters, score, restrict, evaluate |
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
