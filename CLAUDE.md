# CLAUDE.md — project guide for Claude Code

## Who I am and how to work with me
- I am Wasif, final-year BSc (Hons) AI & Data Science student (IIT / Robert Gordon University). This repo is the code for my individual research project (IRP). Supervisor: Mr. Fouzul Hassan.
- I am new to structuring a research codebase. Work **one small step at a time**. Before running or changing anything, say in 1–2 plain sentences what you will do and why. After it runs, explain what the output means.
- I learn visually: when explaining data shapes or pipelines, use small diagrams, tables or printed examples.
- Ask me before: deleting files, large refactors, adding new dependencies, or pushing to GitHub.
- Write simple, readable code with short docstrings. Prefer numpy / scikit-learn over clever abstractions.

## The project
**Title:** Diagnosing and Reducing Harmful Cross-Session Neural Adaptation Under Incomplete Calibration

**Idea in one line:** a velocity decoder trained on one day's motor-cortex recording is adapted to a later day using calibration trials from only a few reach directions. Adaptation can help the calibrated directions but silently *harm* the omitted ones. We derive a harm estimate, use it to predict and restrict that harm, and to choose which directions to calibrate.

**Research questions**
- **RQ1** How do calibration trial count, direction coverage and angular arrangement determine which update components are identifiable, and how well does this predict represented- and omitted-direction decoding?
- **RQ2** How well does the derived harm estimate predict omitted-direction deterioration on held-out sessions, beyond simple predictors, for the proposed adapter and for established linear and deep alignment methods?
- **RQ3** How does the selective restriction compare with tuned uniform shrinkage and ingredient controls, and under which drift conditions does it fail?
- **RQ4** (optional extension) How much omitted-direction harm can be avoided by choosing calibration directions with the estimate, compared with random, adjacent and evenly spread selections at the same budget?

## Data
- Public macaque centre-out reaching (Miller lab): **Chewie CO 2016** (12 sessions; development + primary) and **Mihili CO 2014** (11 sessions; replication).
- Files are **MATLAB v7.3 (HDF5)** — read with `h5py`, not `scipy.io.loadmat`.
- Data lives **outside the repo**: path is in `configs/paths.local.yaml` (`data_root`), read via `irp.paths.load_paths()`. Never copy data into the repo and never commit `.mat`/`.npy`/results.
- Split sessions **chronologically** (earlier = development, later = final test). Final-test sessions are not touched until settings are frozen in `FROZEN.md`.

## Environment
- Windows laptop, VS Code, PowerShell. Python 3.11 in `.venv` (`.venv\Scripts\activate`). Package installed editable: `pip install -e .` so `import irp` works.
- Laptop: Ryzen 7, 16 GB RAM, RTX 3050 Ti 4 GB. Keep memory use modest (load one session at a time).
- Run tests with `pytest`.

## Repo layout
```
src/irp/      library code (one module per job)
scripts/      entry points I run (python scripts/xxx.py)
configs/      YAML settings; paths.local.yaml is private
tests/        pytest checks, one test file per module
notebooks/    exploration only, never the source of reported results
results/      one subfolder per run (git-ignored), config saved alongside
FROZEN.md     dated, frozen hyperparameters and tests (Step 17)
```

## Build order (do not skip ahead)
Rule: **make the simple linear/regression pipeline work completely before any deep learning.**

| Step | Module | Goal | Done when |
|---|---|---|---|
| 3 / plan 7 | `data.py`, `scripts/run_audit.py` | Load a session: binned spikes, hand velocity, target direction, trial times. Audit all sessions. | `results/audit/audit.csv` with date, trials per direction, channels, bin size for every session; budget grid and session split written down |
| plan 9 | `simulate.py` | Synthetic data with controlled excitation and known drift; check the harm formula | **Gate A:** weakly excited components give measurable harm matching the formula |
| plan 11 | `calib.py` | Calibration subsets: budgets 16/32/64 trials × 2/4/8 directions, adjacent/spread, 3 paired seeds | Subsets saved to disk and reused, never regenerated |
| plan 12 | `model.py` | Source preprocessing + PCA + ridge velocity decoder | Within-session R² reasonable; "no adaptation" baseline table across sessions shows cross-session degradation |
| plan 13 | `adapters.py` | Linear residual adapter (composition-matched alignment); FA stabilisation (Degenhart 2020). Common `fit(calibration) -> predict(x)` interface | With full 8-direction coverage both beat no adaptation |
| plan 14 | `score.py` | Derived harm score (linear + method-agnostic) and baselines | Matches simulation |
| plan 15 | `restrict.py` | Selective penalty vs uniform shrinkage, fixed penalties, ingredient controls | |
| plan 16 | `drift.py` | Principal angles between source/target PCA subspaces + no-adaptation error | |
| plan 17 | — | Pilot on development sessions, freeze settings in `FROZEN.md` | **Gate B:** measurable omitted-direction harm on real data |
| plan 18 | `adapters.py` | Cycle-GAN alignment (Ma et al. 2023) wrapped into the same pipeline (PyTorch) | **Gate C:** fits compute |
| plan 19–21 | `evaluate.py`, `planner.py` | Main experiments RQ1–RQ3, planner RQ4, Mihili replication | |

Metrics: omitted- and represented-direction RMSE, deterioration frequency, AUROC with a pre-specified session-level bootstrap test, drift-stratified results.

## Git workflow
- One branch per step (`feat/data-audit`, `feat/simulation`, ...). Small commits with clear messages (`data: add h5py loader for Chewie`). Merge to `main` when the step's "done when" is met and `pytest` passes.
- Tag a release at each gate (`gate-A`, `gate-B`, `gate-C`).
- Remote: https://github.com/WasifAsi/neural-decoding-irp (private).

## Current status
- [x] Repo created, scaffold committed and pushed (commit a0b74a4)
- [x] `.venv` set up, `pip install -e .`, `pytest` passes
- [ ] **Now:** branch `feat/data-audit` — run `scripts/inspect_mat.py` on one Chewie and one Mihili file, then write `src/irp/data.py` + `tests/test_data.py` + `scripts/run_audit.py`
