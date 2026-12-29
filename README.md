# neural-decoding-irp

Code for the individual research project (IRP):
**Diagnosing and Reducing Harmful Cross-Session Neural Adaptation Under Incomplete Calibration**

Author: Wasif Asi Mohamed Akram — BSc (Hons) AI & Data Science, IIT / Robert Gordon University
Supervisor: Mr. Fouzul Hassan

**Use of AI tools:** the code in this repository was written with Claude Code under my direction.

## Project in one paragraph

A velocity decoder trained on one day's motor-cortex recording loses accuracy on later days, so it is recalibrated with a few new trials. In practice those calibration trials often cover only some reach directions. This project asks whether such incomplete calibration helps the calibrated directions but silently **harms the omitted ones**. It derives a harm estimate from how strongly calibration excites each part of the neural activity, tests whether that estimate predicts omitted-direction harm on held-out sessions (for a linear adapter and for established linear and deep alignment methods), uses it to restrict harmful updates, and, as an extension, to choose which directions to calibrate.

## Status

| Phase | State |
|---|---|
| **B3 Data** (audit, cleaning, loader) | **Done** (budget grid {1, 2, 4, 6} trials per direction × {2, 4, 8} directions and session split decided 2026-12-15) |
| **Neural analyses (phases 0–2)** | **Done** — trajectories, tuning drift (B), coverage pilot (A); Gate N failed v1 and v2 → decoder-led; see [docs/explained/03_neural_analyses.md](docs/explained/03_neural_analyses.md) |
| **B4 Simulation (Gate A)** | **Done** — harm-formula derivation (`docs/maths_note.md`), `simulate.py`; Gate A failed v1 on rule wording (A2, A3), **passed v2** (tag `gate-A`); see [docs/explained/02_simulation.md](docs/explained/02_simulation.md) |
| **B5 Core pipeline** (calibration subsets, decoder, adapters, harm score, drift, restriction) | **Done** — see [docs/explained/04_core_pipeline.md](docs/explained/04_core_pipeline.md); Gate B passed, `FROZEN.md` frozen 2026-12-20 (tag `gate-B`) |
| **B6 Experiments, Study 1** (Chewie 6 + Mihili 10 final sessions) | **Done** — 10 confirmatory tests reported, **2 PASS** (harm score on Chewie); exploratory E1–E5 after the results |
| **Study 2** (Jango, isometric wrist, 12 final sessions) | **Done** — `FROZEN_v2.md` frozen 2026-12-21 (tag `study2-frozen`); **all 15 tests PASS**, including the primary layout test H1 (spread-4 less harmful than adjacent-4, 12/12 sessions); same verdicts without 10-29 / 11-02 |
| **Study 3** (Spike, isometric wrist, 8 final sessions) | **Done** — `FROZEN_v3.md` frozen 2026-12-22 (tag `study3-frozen`); **all 8 tests PASS**, including the primary layout test S1 (8/8 sessions) |
| **Exploratory: small neural network decoder** (all 4 monkeys, 36 final days) | **Done** 2026-12-29 — the layout effect also holds when ridge is replaced by a small MLP (4 of 4 monkeys, 36 of 36 days); not confirmation, the days had been used before |
| **Exploratory: GRU decoder** (network with memory; same 36 days) | **Done** 2026-12-29 — the layout effect also holds with a small GRU (4 of 4 monkeys, 36 of 36 days); not confirmation |
| **Exploratory: drift check** (does the drift pattern of earlier days come back?) | **Done** 2026-12-29 — **STOP** by the rule: similar in 2 of 4 monkeys (Chewie, Mihili), not in Jango, not measurable in Spike; choosing directions from past drift is not pursued |
| **Exploratory: Cycle-GAN update** (deep learning alignment, Ma et al. 2023; pilot on 13 development days, then the same 36 final days) | **Done** 2026-12-29 — the layout effect also holds when the update is a Cycle-GAN (4 of 4 monkeys, 36 of 36 days); not confirmation |
| Thesis writing | **Now** |

**Study 1 in brief.** Drift on the final sessions is far above noise, not explained by behaviour and mostly a gain change. The mean-matching adapter harms omitted directions in 82% (Chewie) and 73% (Mihili) of 2- and 4-direction calibrations. The harm score predicts harmful calibrations on Chewie (AUROC 0.77; method-agnostic 0.82) but not on Mihili (0.58 / 0.62); it does not beat a plain prediction-change measure U, and the selective restriction does not beat uniform shrinkage (RQ3). Exploratory analyses suggested that the **layout** of calibrated directions matters.

**Study 2 in brief.** A second, pre-registered study on a different monkey and task (Jango ISO 2015, force decoding) made layout the primary test. Spreading four calibration directions reduced direction-balanced omitted-direction harm in all 12 sessions (D_s −0.367 [−0.403, −0.332] × V_S); the harm score R_MA (AUROC 0.754) and U (median per-session AUROC 0.882) predicted harm; the drift findings replicated. Details: `docs/research_log.md` (2026-12-21) and `FROZEN_v2.md`.

Plan history: [docs/plan_update_2026-12-15.md](docs/plan_update_2026-12-15.md) (Gate N failed → decoder-led). The planned Cycle-GAN gate (Gate C) was not run in the frozen studies; a separate exploratory Cycle-GAN test was done afterwards (table above). The RQ4 planner is future work.

## Data

Public macaque motor-cortex centre-out reaching recordings (Miller lab; Ma et al. 2023, Dryad):
- Chewie CO 2016, 12 sessions (development + primary)
- Mihili CO 2014, 11 sessions (replication)
- **Study 2:** Jango ISO 2015, 20 sessions (isometric wrist task, xds files; 17 pass the audit: source 08-01, 4 development, 12 final). Read by `irp.jango`; target = 2-D force minus the centre-hold baseline; 85 common electrodes.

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

The Cycle-GAN scripts need an NVIDIA GPU and a second environment, `.venv-gpu`, with a CUDA version of PyTorch (used: 2.6.0+cu126). Keep `.venv` as it is: the saved GRU results were made with its CPU version.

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
python scripts/run_final_checks.py            # Study 1: FROZEN.md §13 checks and §9 flag -> results/final_checks/
python scripts/run_drift_size.py --monkey Chewie --role final   # Plan A scripts take --monkey / --role (also run_drift_models, run_drift, ...)
python scripts/run_score_real.py --monkey Mihili --role final --workers 4   # Plan B: adapters, harm, RQ2
python scripts/run_restrict.py --monkey Chewie --role final --workers 4     # RQ3
python scripts/run_confirmatory_table.py      # Study 1: the 10 confirmatory tests -> results/final/
python scripts/run_jango_audit.py             # Study 2: Jango audit and roles -> results/jango_audit/
python scripts/run_jango_final_checks.py      # Study 2: FROZEN_v2 §13 checks -> results/final/Jango/final_checks/
python scripts/run_jango_final_b.py --workers 4   # Study 2 Plan B: harm, H4a, H4b
python scripts/run_jango_ds.py --role final --workers 4   # Study 2 H1-H3 (direction-balanced D_s)
python scripts/run_jango_table.py             # Study 2: all 15 tests + sensitivity -> results/final/Jango/table/
python scripts/run_mlp_decoder.py --stage check --workers 4   # exploratory MLP: then --stage source, then --stage later
python scripts/run_gru_decoder.py --stage check --workers 4   # exploratory GRU (needs the MLP results): same three stages
python scripts/run_drift_pattern.py --stage check   # exploratory drift check: then --stage measure, then --stage compare
.venv-gpu\Scripts\python scripts/run_cycle_gan_pilot.py --stage check   # exploratory Cycle-GAN pilot (GPU): then practice, days, figure
.venv-gpu\Scripts\python scripts/run_cycle_gan.py --stage check         # full Cycle-GAN test (needs the pilot): then practice, final (~3 h), result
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
  - [04_core_pipeline.md](docs/explained/04_core_pipeline.md) — decoder, adapters, harm score and restriction (B5)
  - [05_experiments.md](docs/explained/05_experiments.md) — Study 1 final results, Studies 2 and 3, exploratory analyses (B6)
- `FROZEN.md` (Study 1), `FROZEN_v2.md` (Study 2) and `FROZEN_v3.md` (Study 3) — frozen settings and tests, with their dates
- [docs/research_log.md](docs/research_log.md) — dated log: what was done, numbers found, decisions, evidence
- [docs/commit-map-old-to-new.txt](docs/commit-map-old-to-new.txt) — old and new commit IDs (IDs changed on 2026-12-28; IDs in older documents are the old ones)
- `docs/figures/` — key figures referenced from the log and explanations
- `CLAUDE.md` — working rules, data-cleaning decisions, build order

## Layout

| Folder | What goes there |
|---|---|
| `src/irp/` | Library code: data, jango, sessions, trajectories, tuning, coverage, simulate, calib, geometry, model, adapters, score, drift, drift_size, drift_models, within_day, pd_audit, restrict, layout_test, mlp_decoder, gru_decoder, cycle_gan and others. Not built (future work): planner (RQ4) |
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
3. Frozen hyperparameters and tests are recorded in `FROZEN.md` (Study 1) and `FROZEN_v2.md` (Study 2) with a date.
