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
- **RQ4** (optional extension; **future work**, decided 2026-12-20) How much omitted-direction harm can be avoided by choosing calibration directions with the estimate, compared with random, adjacent and evenly spread selections at the same budget?

## Data
- Public macaque centre-out reaching (Miller lab): **Chewie CO 2016** (12 sessions; development + primary) and **Mihili CO 2014** (11 sessions; replication).
- Added later: **Jango ISO 2015** (Study 2; 17 sessions used: 1 source, 4 development, 12 final) and **Spike ISO 2012** (Study 3; 13 used: 1 source, 4 development, 8 final). Roles are in `src/irp/sessions.py`.
- Files are **MATLAB v7.3 (HDF5)** — read with `h5py`, not `scipy.io.loadmat`.
- Data lives **outside the repo**: path is in `configs/paths.local.yaml` (`data_root`), read via `irp.paths.load_paths()`. Never copy data into the repo and never commit `.mat`/`.npy`/results.
- Split sessions **chronologically** (earlier = development, later = final test). Final-test sessions are not touched until settings are frozen in `FROZEN.md`. Drawing calibration-subset indices from trial metadata (labels, trial order, behaviour-based trial selection) is allowed before FROZEN.md; neural data and outcomes of final sessions stay untouched until FROZEN.md. Each study has its own freeze file: `FROZEN.md` (Chewie, Mihili), `FROZEN_v2.md` (Jango), `FROZEN_v3.md` (Spike).

### Data-cleaning decisions (numbering = `docs/research_log.md`, 2026-12-08; decision 7: 2026-12-15)
Evidence: `scripts/checks/plot_reaches.py`, `scripts/checks/check_trials_channels.py`, `scripts/checks/check_onset.py` → `results/reach_check/`, `results/trial_channel_check/`, `results/onset_check/`.
1. **Velocity target:** decode `curs_v` ("cursor velocity") in stored units for both monkeys (Chewie's frame is mirrored/rotated and ~1/25 scale; Mihili is cm; units unknown, not in `meta` or README). Metrics: RMSE normalised by the source session's velocity SD, plus R², over the full window. **Pre-specified sensitivity check:** the same RMSE over the movement period only (onset → onset + 500 ms), using the `is_movement` bin mask stored in each `Session`.
2. **Label source = `tgtID` (since 2026-12-08):** the direction label is the trial table's `tgtID` (row 6), mapped `dir = (2 − tgtID) mod 8` (ID 0 = 90°, clockwise). It needs no label shift. `tgtDir` (`trial_target_dir`) is **not** used: it is shifted by +1 trial in Mihili 0203, 0218, 0228 and wrong for the first trial of each block of 8 in the other 20 sessions (~470 errors), while `tgtID` agrees with the reach in 4,697 / 4,704 trials (`scripts/checks/check_tgtid.py`). The old −2..+2 shift test on `tgtDir` is kept only as historical evidence in `scripts/checks/tgtdir_shift.py`. Result codes are never shifted.
3. **Reach-vs-label safety check:** a trial whose reach, mapped into the target frame with the session's fitted 2×2 map, is > 33.75° from its `tgtID` label is dropped and counted as `dropped_label_mismatch` (expected: the 5 known `tgtID` errors + 2 reaches that fit neither label). A whole session is excluded (`SessionExcluded`) if the reach-vs-label fit has R² ≤ 0.5; `label_r2` is stored in the audit. Superseded rule (tgtDir era): drop "mislabelled" trials — 468 dropped, of which 464/467 in shift-0 sessions were first-of-block; see the research log.
4. **Trials:** keep only rewarded (`'R'`) trials with a valid movement onset; drop bump trials (`bumpTime` not NaN); labels from `tgtID` (decision 2), never `tgtCtr` (can hold garbage, e.g. −1e34 in Mihili 0227). Direction index 0–7 (0 = 0°, counter-clockwise) everywhere. (`tgtDir`, used only by the checks, is in **radians** although the README says degrees: `deg = rad·180/π`, round to the nearest 45°, mod 360.) Detect jumps or gaps in `time_frame` and drop trials that span one; count them in the audit.
5. **Channels:** use **only electrodes present in every session of that monkey** — Chewie 92 (drops elec8, 17, 38, 70), Mihili 94 (drops elec79, 92) — always matched by electrode name (`unit_names`), never by column index (zero-spike electrodes are skipped when files are written, so column positions differ between sessions). Very low-firing channels are dropped later in `model.py` (threshold fitted on the source session).
6. **Bins and window (Methodology v5; approved 2026-12-08):** 50 ms bins (configurable). Onset = last time before peak speed (peak searched in [go, go + 1 s]) where speed < 20% of that peak; valid if peak ≥ 30% of the session median peak and onset − go is 100–700 ms. Window = [onset − 300 ms, onset + 700 ms] = 20 bins, plus ≤ 3 past-only history bins; windows never cross trial boundaries.
7. **Calibration budget grid and session split (decided 2026-12-15 by Wasif; supervisor to be informed):**
   - **Grid:** {1, 2, 4, 6} trials per direction × {2, 4, 8} directions (totals 2–48 trials).
   - **Arrangements:** 2 directions = adjacent (45° apart) or opposite (180°); 4 directions = adjacent (4 neighbours) or spread (every other direction); 8 directions = all. 3 paired seeds. Which rotations of each arrangement to use is decided in the `calib.py` step.
   - **Calibration pool:** calibration trials are drawn only from the first chronological half of each target session (first ⌊n/2⌋ kept trials, as in `scripts/run_audit.py`); the second half is the test block.
   - **Why:** the old 16/32/64 × 2/4/8 grid works for any arrangement in every final session in only 3 of 9 cells for both monkeys together (Chewie 6/9, Mihili 3/9). With `tgtID` labels every final calibration half has ≥ 6 trials per direction (Chewie ≥ 9, Mihili ≥ 6, limited by 02-11), so all 12 cells work for every arrangement in every final session. Counting per direction keeps trials per direction fixed when coverage changes, and gives matched totals (4 = 2×2 = 1×4; 8 = 4×2 = 2×4 = 1×8; 16 = 4×4 = 2×8). 8 per direction is left out because Mihili 02-11 cannot supply it. Evidence: `results/audit/audit.csv` (`min_dir_calib`), research log "Audit re-run with tgtID labels" and "Budget grid and session split decided".
   - **Session split = Methodology v5 Table 4 (confirmed by the audit):** Chewie source 2016-09-27; development 09-28, 09-29, 09-30, 10-06, 10-07; final 10-11, 10-12, 10-13, 11-02, 11-03, 11-04. Mihili source 2014-02-03; final 02-11, 02-17, 02-18, 02-25, 02-27, 02-28, 03-03, 03-04, 03-06, 03-07 (10 sessions). Channels stay Chewie 92, Mihili 94. **In code:** `src/irp/sessions.py` is the only place these roles live (`source`, `development`, `final`, `role`, `days_since_source`, `check_not_final`); scripts import it, never hard-code names or dates.

## Environment
- Windows laptop, VS Code, PowerShell. Python 3.11 in `.venv` (`.venv\Scripts\activate`). Package installed editable: `pip install -e .` so `import irp` works.
- Laptop: Ryzen 7, 16 GB RAM, RTX 3050 Ti 4 GB. Keep memory use modest (load one session at a time).
- Run tests with `pytest`; lint with `ruff check .` (dev tools: `pip install -r requirements-dev.txt`; rules pinned in `pyproject.toml`).

## Repo layout
```
src/irp/         library code (one module per job); the single source of truth for every rule
scripts/         entry points I run (python scripts/xxx.py), e.g. run_audit.py
scripts/checks/  data checks behind the cleaning decisions; import from irp, never copy its functions
configs/         YAML settings; paths.local.yaml is private
tests/           pytest checks, one test file per module
notebooks/       exploration only, never the source of reported results
docs/            research_log.md, explained/ (plain-language per phase), figures/
results/         one subfolder per run (git-ignored), config saved alongside
FROZEN.md        dated, frozen hyperparameters and tests (Step 17; Study 1)
FROZEN_v2.md     the same for Study 2 (Jango)
FROZEN_v3.md     the same for Study 3 (Spike)
requirements-dev.txt  dev tools (ruff)
```

## Plan update (2026-12-15) — Gate N FAILED, fallback in effect
- Phases 0–2 of `docs/plan_update_2026-12-15.md` are done and merged: `trajectories.py`, `tuning.py` (analysis **B**), `coverage.py` (analysis **A**). **Gate N failed** (rule v1: 3 of 5; rule v2 with smoothing: 3 of 5) → phase 3 (coverage on final sessions) is skipped; no `gate-N` tag.
- The paper is **decoder-led again**; A and B are supporting results; **C** (potent/null drift) is part of `drift.py`.
- **Order corrected 2026-12-15:** `score.py` depends on the harm formula, so **B4 (maths + `simulate.py`, Gate A) comes back before `score.py`**. Follow the build-order table below: B4 → `calib.py` → `model.py` → `adapters.py` → `score.py` → `drift.py` (incl. C) → `restrict.py` → pilot/freeze (Gate B) → experiments. **Cycle-GAN (Gate C) moved to future work (decided 2026-12-20, FROZEN.md §11).**
- History, Gate N rules and results: `docs/plan_update_2026-12-15.md` and the research log.

## Build order (do not skip ahead)
Rule: **make the simple linear/regression pipeline work completely before any deep learning.**

| Step | Module | Goal | Done when |
|---|---|---|---|
| 3 / plan 7 | `data.py`, `scripts/run_audit.py` | Load a session: binned spikes, cursor velocity (`curs_v`), target direction, trial times. Audit all sessions. | `results/audit/audit.csv` with date, trials per direction, channels, bin size for every session; budget grid and session split written down |
| plan 9 | `simulate.py` | Synthetic data with controlled excitation and known drift; check the harm formula | **Gate A:** weakly excited components give measurable harm matching the formula |
| plan 11 | `calib.py` | Calibration subsets: {1, 2, 4, 6} trials per direction × {2, 4, 8} directions from the calibration half; 2 dirs adjacent/opposite, 4 dirs adjacent/spread, 8 = all; 3 paired seeds (decision 7) | Subsets saved to disk and reused, never regenerated |
| plan 12 | `model.py` | Source preprocessing + PCA + ridge velocity decoder | Within-session R² reasonable; "no adaptation" baseline table across sessions shows cross-session degradation |
| plan 13 | `adapters.py` | Linear residual adapter (composition-matched alignment); FA stabilisation (Degenhart 2020). Common `fit(calibration) -> predict(x)` interface | With full 8-direction coverage both beat no adaptation; **MMD re-check** (decided 2026-12-15): re-run the B4 simulator with the MMD-fitted adapter and report whether the surrogate's Prop. 3 conclusions hold for $D(A)$ (`docs/maths_note.md`) |
| plan 14 | `score.py` | Derived harm score (linear + method-agnostic) and baselines | Matches simulation |
| plan 16 | `drift.py` | Principal angles between source/target PCA subspaces + no-adaptation error; **potent/null drift (analysis C):** split the day-to-day change in trial-averaged activity into the source decoder's read-out ("potent") and silent ("null") parts, potent share vs chance (Kaufman et al. 2014) | |
| plan 15 | `restrict.py` | Selective penalty vs uniform shrinkage, fixed penalties, ingredient controls | |
| plan 17 | — | Pilot on development sessions, freeze settings in `FROZEN.md` | **Gate B:** measurable omitted-direction harm on real data |
| plan 18 | — | ~~Cycle-GAN alignment (Ma et al. 2023)~~ **Future work (decided 2026-12-20):** not needed for RQ2/RQ3 (answered with the validated mean-matching adapter; MMD and FA already have no validated score); PyTorch training on a 4 GB GPU for 5,796 subsets does not fit the time left | **Gate C:** not run |
| plan 19–21 | `evaluate.py` | Main experiments on the final sessions exactly as frozen in `FROZEN.md` (RQ1–RQ3, drift analyses), Mihili replication; RQ4 planner = future work | All 10 confirmatory tests reported together (FROZEN.md §7) |

Metrics: omitted- and represented-direction RMSE, deterioration frequency, AUROC with a pre-specified session-level bootstrap test, drift-stratified results.

## Research log (every step)
- At the end of every step (and after any finding or decision), append an entry to `docs/research_log.md` using the template at its top: What I did / Why / What I found (numbers) / Decision / Evidence (commit, script, figure/CSV path) / Thesis section affected / Open questions. Newest at the bottom.
- Copy the key figures for that entry from `results/...` into `docs/figures/` (results are git-ignored; `docs/figures/` is committed) and reference them from the log.

## Plain-language explanation (every phase)
- At the end of each phase — **B3 data, neural analyses (phases 0–2), B4 simulation, B5 core pipeline, B6 experiments** — write `docs/explained/NN_<phase>.md` (`01_data_preprocessing.md` is the model to copy). Written: `01_data_preprocessing.md`, `02_simulation.md`, `03_neural_analyses.md` (updated 2026-12-20), `04_core_pipeline.md`, `05_experiments.md`.
- Same style and sections: (1) big picture in one paragraph; (2) what the data/method is; (3) what was done and why, told as a story in order; (4) problems found (table: problem / how found / reported elsewhere? / what I did); (5) the resulting pipeline or method; (6) what changed from Methodology v5; (7) still open; (8) likely viva questions with answers; (9) a draft thesis paragraph; (10) where the proof is (log, figures, code, tests, commits).
- Simple language for Wasif's future self, short sentences, analogies where they help, figures embedded from `docs/figures/`. Numbers must match `docs/research_log.md`; the log stays the detailed record.

## Cleanup pass (end of every phase, before merging)
1. **Duplicates:** scripts and checks import shared logic from `src/irp/`; no copied functions or hard-coded rule values. Re-run the affected scripts and confirm their outputs still match the numbers in `docs/research_log.md`; report and log any difference.
2. **Lint:** `ruff check .` passes; remove unused imports, variables and dead code; show what was removed.
3. **README.md:** update the project status, pipeline/method summary and the run commands.
4. Then `pytest`, a research-log entry, commit, and merge.

## Git workflow
- One branch per step (`feat/data-audit`, `feat/simulation`, ...). Small commits with clear messages (`data: add h5py loader for Chewie`). Merge to `main` when the step's "done when" is met and `pytest` passes.
- Tag a release at each gate (`gate-N`, `gate-A`, `gate-B`; `gate-C` not used: Cycle-GAN is future work).
- Remote: https://github.com/WasifAsi/neural-decoding-irp (private).

## Current status
- [x] Repo created, scaffold committed and pushed (commit a0b74a4)
- [x] `.venv` set up, `pip install -e .`, `pytest` passes
- [x] `feat/data-audit`: file structure inspected (`inspect_mat.py`); cursor/labels checked on all 23 sessions (`plot_reaches.py`)
- [x] Direction units, channel matching, block-of-8 cause and movement onset checked (`check_trials_channels.py`, `check_onset.py`); cleaning decisions 1–6 recorded above
- [x] `src/irp/data.py` + `tests/test_data.py` (13 tests pass); `scripts/run_audit.py` → `results/audit/` (audit, budget feasibility, session roles)
- [x] B3 cleanup pass: checks moved to `scripts/checks/` and import from `irp.data`; ruff added; README updated
- [x] Label source switched to `tgtID` + reach check (decisions 2–3); audit re-run with the new loader (research log, "Audit re-run with tgtID labels")
- [x] Budget grid and session split decided (2026-12-15) and recorded as decision 7 above
- [x] `feat/data-audit` merged into `main` (end of B3, merge commit 3dd7b1e)
- [x] Plan update of 2026-12-15 activated — see "Plan update (2026-12-15)" above
- [x] Phase 0: `src/irp/trajectories.py` (direction means, balanced draws, split halves, chronological halves) + `tests/test_trajectories.py`; `run_audit.py` uses `chronological_halves`; real-data check `scripts/checks/plot_trajectories.py` (merged into `main`, a58807a)
- [x] Phase 1: `src/irp/tuning.py` + `tests/test_tuning.py`; `scripts/run_tuning.py` (well-tuned cut-off R² ≥ 0.10, decided 2026-12-15); PD-shift figures; viewer notebook `notebooks/01_tuning_results.ipynb` (merged into `main`, 0c4fe03)
- [x] Cleanup: session roles moved into `src/irp/sessions.py` (`chore/sessions`); scripts import it; outputs unchanged
- [x] Phase 2: `src/irp/coverage.py` + `scripts/run_coverage_pilot.py`; **Gate N FAILED** (rule v1: 3 of 5; rule v2, smoothing SD 2 bins: 3 of 5) → fallback, no `gate-N` tag
- [x] `feat/coverage` merged into `main` (f3882c4); order corrected: B4 before `score.py` (2026-12-15)
- [x] B4 on `feat/simulation`: `docs/maths_note.md` (Prop. 3 derivation), `src/irp/simulate.py` + tests, `scripts/run_gate_a.py`; **Gate A failed v1 (A2/A3 rule wording), passed v2** (tag `gate-A`); `docs/explained/02_simulation.md`
- [x] `calib.py`: calibration subsets drawn once and frozen (5,796 rows, SHA-256 704f9e79…); merged 30f1770 (2026-12-17)
- [x] Smoke test `scripts/smoke_test.py` (6 checks, all pass; run before each phase); merged a64f234
- [x] ΔPD audit (retrospective): **shared rotation** +7.3° [+1.3, +13.3], 5/5 sessions, reach does not rotate; merged 945deb9
- [x] Calibration geometry of the 23 frozen direction sets (M2 multipliers: spread4 0.75 < adjacent4 4.34 / 8.82; 2-direction sets cannot identify M2); merged 756ff7e
- [x] Drift size vs noise: drift exceeds noise YES; behaviour explains it NO; rotation size timing-sensitive (sign and presence are not); merged de680f9
- [x] Drift models M0–M3: M2 beats M1/M0, M3 adds little, **mostly gain** (shared offset 88–93% of reproducible drift); merged d4e7e44
- [x] `model.py` (plan 12): source decoder frozen (center, PCA 40, ridge 100, 53 channels, lags 0–3; source CV R² 0.715); no-adaptation R² 0.10–0.45 on development test halves; merged 38b1d7b
- [x] `adapters.py` part 1 (plan 13): none / offset / gain_offset / mmd; full-coverage **done-when FAILED, accepted** (λ0 = 1e-3 frozen); merged ae9500c
- [x] Within-day drift: both verdicts NO (2/5, 1/5); 09-30 start-of-day transient; merged 4162287
- [x] `adapters.py` part 2: FA **done-when FAILED** (3/5), recorded as is; MMD re-check: **Prop. 3 does NOT hold for D(A)**; 09-30 sensitivity check pre-registered; merged 6aac5a4
- [x] MMD cause control (3× source sample): **"objective cause"**; decision option A (R for mean-matching, R_MA for MMD/FA); merged 4c166a2
- [x] `score.py` part 1: R, R_MA, `means` adapter; rule v1 → R_MA not usable; **rule v2** (A5 AUROC ≥ 0.7 decides, written after results, d9d8a6a): surrogate R_MA usable (0.753), MMD not (0.474); merged 708b41c
- [x] `score.py` part 2 (real data): R 0.718 [0.632, 0.859] and R_MA 0.771 [0.696, 0.901] **work** for `means` (also without 09-30); merged 4ec1f0c
- [x] `drift.py` (plan 16, incl. analysis C): potent share 0.15–0.22, **no preference** vs covariance-matched chance; merged 064c393
- [x] Noise-corrected potent share: direction-dependent part 0.29–0.42, **no preference** (above chance only in 10-06 / 10-07); merged 4c4d536
- [x] `restrict.py` (plan 15, RQ3 pilot): **pilot FAIL accepted** (selective − shrinkage E_O +0.061 [−0.056, +0.160]); γ → ∞ limits = no adaptation; selective curve never below the exact shrinkage curve; merged 718d5a0
- [x] `docs/explained/04_core_pipeline.md` and the 2026-12-20 update of `03_neural_analyses.md` (`docs/catch-up-2026-12-20`)
- [x] Plan 17: **Gate B PASSED** (rule written after the development results; means harm 88.9% of fits, +0.395 V_S, 5/5 sessions); `FROZEN.md` frozen 2026-12-20, tag `gate-B` (this commit); final-session guard relaxed in the same commit
- [x] Final-session checks (FROZEN.md §13): 16/16 pass, none excluded; §9: none flagged; merged c8dd7e2
- [x] Study 1 Plan A (final sessions): drift findings largely replicate (Chewie PD shift not significant; Mihili rotation opposite sign); merged 31bd028
- [x] Study 1 Plan B: **all 10 confirmatory tests reported, 2 PASS** (Chewie 2a R 0.765, R_MA 0.819); Mihili 2a, all 2b and both RQ3 FAIL; merged 00d60d2
- [x] EXPLORATORY (after final results) E1–E3 (merged 46b934e) and audit, E4, E5 (E5 verdict NO; merged 765cfe3); geometry wording corrected (drift-estimate variance, "NOT decoder harm")
- [x] Study 2 (Jango ISO 2015): audit and roles (merged ae2160e); pipeline, pilot, `FROZEN_v2.md` frozen 2026-12-21, tag `study2-frozen` (merged a181cc6); final run: **all 15 tests PASS** (H1 −0.367 [−0.403, −0.332], 12/12), also without 10-29 / 11-02; none flagged (merged 419cf16)
- [x] Mihili FA re-run with B = 32 (FROZEN.md §14, descriptive only; no confirmatory verdict changed; merged 9d374c6); `docs/explained/05_experiments.md` (merged b1478d6)
- [x] Study 3 (Spike ISO 2012): audit and roles (merged 55a96d9); pilot Gate B NOT met; `FROZEN_v3.md` frozen 2026-12-22, tag `study3-frozen` (merged 9436dca); final run: **all 8 tests PASS** (S1 −0.405 [−0.439, −0.370], 8/8), also without 11-08 (43600ee on `feat/spike-final`, not merged yet)
- [ ] **Now:** thesis writing
