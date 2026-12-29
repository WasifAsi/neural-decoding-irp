# Research log

One entry per working session or finished step. Newest at the bottom.
Each entry answers: **What did I do? Why? What did I find? What did I decide? Where is the evidence?**
Use this when writing the thesis (Data, Implementation, Results chapters) and preparing the viva.

Template:
```
## YYYY-MM-DD — short title
**Step:** (from master plan, e.g. B3)
**What I did:**
**Why:**
**What I found:** (numbers!)
**Decision:** (and the reason)
**Evidence:** commit hash, script, figure/CSV path
**Thesis section affected:**
**Open questions:**
```

---

## 2026-12-08 — Project setup
**Step:** B0
**What I did:** Created private GitHub repo `WasifAsi/neural-decoding-irp`, cloned to Desktop, set up Python 3.11 `.venv`, installed requirements, `pip install -e .`, first test passes.
**Why:** Keep code versioned and separate from reports and the 1.4 GB dataset (data stays in `Neural_Movement_Decoding\dataset`, never in git).
**Evidence:** commit `a0b74a4`
**Thesis section affected:** Implementation (environment, reproducibility)

## 2026-12-08 — Look inside the data files
**Step:** B3
**What I did:** Ran `scripts/inspect_mat.py` on Chewie 2016-09-27 and Mihili 2014-02-03.
**What I found:**
- Files are MATLAB v7.3 (HDF5); one struct `xds`; all signals at 1 ms bins.
- Chewie 96 channels, Mihili 95; ~241–245 trials per session; rewarded per direction 20–27 (Chewie), 19–25 (Mihili).
- No hand velocity field — only cursor `curs_p` / `curs_v`.
- Target direction stored in radians.
**Evidence:** commit `33677f4` (`scripts/inspect_mat.py`, `CLAUDE.md`)
**Thesis section affected:** Data (4.1, Table 3)

## 2026-12-08 — Reach sanity check (all 23 sessions)
**Step:** B3
**What I did:** `scripts/plot_reaches.py` — plotted cursor path go cue → +1 s per trial coloured by stored target; fitted scale/rotation/flip; tested label shifts −2..+2.
**Why:** Cursor did not obviously match targets; a wrong velocity signal or wrong labels would invalidate every later result.
**What I found:**
- All 23 sessions make a clean "star" → movement data usable.
- Chewie (all 12): scale 0.032–0.035 of 8 cm, rotated ~131–134°, mirrored, identical across sessions. Units unknown (not in `meta` or dataset README).
- Mihili 0203, 0218, 0228: labels shifted by +1 trial (R² ≈ 0.02 → 0.98 after shift). Others: shift 0.
- ~11% of rewarded trials in the other 20 sessions have a wrong direction label, always the same slot in each block of 8 trials.
- Mihili 0227: corrupt `tgtCtr` value (−1.04×10³⁴); `tgtDir` is clean.
- `curs_v` is exactly the derivative of `curs_p`; no time gaps found; sessions are baseline blocks of VR/FF experiments.
**Evidence:** commit `d298cab`; `results/reach_check/*.png`, `results/reach_check/summary.csv` (copy key figures to `docs/figures/`)
**Thesis section affected:** Data (4.1, 4.2), Preprocessing (5.2), Limitations

## 2026-12-08 — Checked against documentation and literature
**What I did:** Read dataset README (Dryad, Ma et al. 2023), Ma 2023, Perich 2018, FDA, PDA, TCLA, NoMAD, UnSPC data sections; compared with my Methodology v5 §5.
**What I found:**
- README: `curs_*` = screen cursor driven by the manipulandum; handle position from joint encoders; electrodes with zero spikes are skipped in a file (so channel count can be < 96); says target direction is in degrees (data are radians); targets block-randomized (stated for isometric task).
- None of the six papers using these data report the label or unit problems. TCLA (direction-conditioned) used labels as stored.
- Claude Code had suggested 20 ms bins and a go-cue window; my methodology says 50 ms and movement onset.
**Decisions:**
1. Decode `curs_v` ("cursor velocity"), in stored units; report normalised RMSE for cross-animal comparison.
2. Label shift: test −2..+2 per session, apply best only if R² > 0.5, else exclude session.
3. Drop trials whose reach disagrees with their label; count them in the audit.
4. Drop bump trials; use `tgtDir` not `tgtCtr`; convert radians; drop trials spanning time gaps.
5. Match channels across sessions by electrode name (`unit_names`).
6. Follow Methodology v5: 50 ms bins, fixed window around movement onset.
**Thesis section affected:** see `Neural_Movement_Decoding\Thesis_Change_Log.md`
**Open questions:**
- What are Chewie's cursor units? (ask supervisor / dataset author xuan.ma1@northwestern.edu)
- Is the block-of-8 explanation correct? (Claude Code to check)

## 2026-12-08 — Direction units, channels, block-of-8 cause, movement onset
**Step:** B3
**What I did:** `scripts/check_trials_channels.py` (all 23 sessions): direction units, electrode names per session, block-of-8 test using the reach-derived direction of each rewarded trial. `scripts/check_onset.py` (all 23 sessions): movement-onset rule, reaction times, window fit, aligned-trial plots. Added the research-log rule and cleaning decisions 1–6 to `CLAUDE.md`.
**Why:** Decisions 4–6 needed evidence before writing `data.py`; the block-of-8 explanation was an open question.
**What I found:**
- **Units:** `tgtDir` is in radians in every session (range −3.139…3.142; every value within 0.16° of a multiple of 45°; exactly 8 classes after rounding). README's "degrees" is wrong for these files.
- **Channels** (by `unit_names`): Chewie 92 of 96 electrodes in every session; 1007 lacks elec8, 17, 38, 70; 1011, 1013, 1102, 1103 lack elec70. Mihili 94 of 96 in every session; 0203–0218 and 0307 lack elec92; 0307 also lacks elec79. Column count always equals the name count.
- **Block-of-8: confirmed.** The directions actually reached form a permutation of all 8 directions in each block of 8 consecutive trials (100% of blocks in 21/23 sessions; 91% and 96% in Chewie 1013 and Mihili 0303). In the 20 shift-0 sessions, 471 rewarded trials are mislabelled; 468/471 are the **first trial of a block**, and 466/471 reach exactly the direction missing from the other labels in their block (the wrong label repeats another label in the block in 422/471). In the 3 shift +1 sessions, labels after shifting are already full permutations (0–1 mislabelled trials).
- **Onset** (20% of peak speed, peak in [go, go+1 s]): valid in 96.6–100% of trials. Median reaction time ~300 ms (Chewie) and 340–390 ms (Mihili). Onset moves only −19…−28 ms / +15…+21 ms if the threshold is 10% / 30%. A window ending at onset+500 ms cut off 16–69% of reaches; onset+700 ms holds 98–100% of reaches and lies inside the trial in 100% (shortest onset→trial end = 737 ms).
**Decision:** Drop mislabelled trials (decision 3). Match channels by name and keep the intersection (decision 5). Convert radians → degrees (decision 4). 50 ms bins, configurable (decision 6). Propose window [onset − 300 ms, onset + 700 ms] = 20 bins + ≤ 3 history bins (awaiting confirmation).
**Evidence:** commit "data: check direction units, channels, block-of-8 and movement onset"; `results/trial_channel_check/{channels,blocks}.csv`, `results/onset_check/onset_stats.csv`; figures `docs/figures/onset_Chewie_20160927.png`, `docs/figures/onset_Mihili_20140203.png`, `docs/figures/reach_Chewie_20161104_frame.png`, `docs/figures/reach_Mihili_20140203_label_shift.png`
**Thesis section affected:** Data (4.1 channels, labels), Preprocessing (5.2 trials, channels, window), Limitations (label quality)
**Open questions:**
- Confirm the onset rule and window (decision 6).
- Relabelling from the block structure would recover ~11% of trials without using kinematics; not used (decision 3 drops them), but worth a sentence in Limitations.
- Chewie cursor units (still open).

## 2026-12-08 — Session loader `irp.data`
**Step:** B3
**What I did:** Approved decision 6 (onset rule, window [onset − 300, onset + 700] ms, 20 × 50 ms bins, ≤ 3 history bins). Added to `CLAUDE.md`: channels = electrodes present in every session of the monkey, matched by name; movement-period RMSE (onset → +500 ms) as a pre-specified sensitivity check. Wrote `src/irp/data.py` (`load_session` → `Session`) and `tests/test_data.py` (13 tests on synthetic xds-like HDF5 files with planted label shift, mislabelled block-first trials in a mirrored/scaled frame, bump/aborted trials, a time gap, shuffled channel columns).
**Why:** One tested function that applies every cleaning decision, so all later steps use identical data.
**What I found:**
- All tests pass; mutation check: removing channel-name matching, the mislabel filter or the gap check each makes exactly its own test fail.
- Session shapes (n trials, 3 history + 20 window bins, channels): Chewie 0927 `X (167, 23, 92)`, `V (167, 20, 2)`; Mihili 0203 `X (171, 23, 94)`, `V (171, 20, 2)`. `is_movement` = window bins 6–15 (0–500 ms). Load time ~0.6 s, ~1.5 MB per session.
- Chewie 0927: 241 → 167 trials (50 not rewarded, 2 bump, 22 mislabelled). Mihili 0203: 245 → 171 (63 not rewarded, 9 without label because the next trial — where a +1-shifted label is stored — was aborted and holds NaN, 2 without valid onset).
- Fewest trials per direction: Chewie 0927 has 15 at 90°; Mihili 0203 has 16 at 0°.
**Decision:** `X` holds history + window bins, `V` and `is_movement` window bins only, so `model.py` can choose 0–3 history bins without reloading. Low-firing channel removal happens in `model.py` (fitted on source).
**Evidence:** commit "data: add session loader irp.data with tests"; `src/irp/data.py`, `tests/test_data.py`
**Thesis section affected:** Implementation (data pipeline, testing), Preprocessing (5.2)
**Open questions:**
- Budget grid: with 15–16 trials in the smallest direction of the source sessions (and only the first half of each target session as calibration pool), check feasibility of 64-trial × 2-direction cells in the audit.

## 2026-12-08 — Audit of all sessions, budget feasibility, session roles
**Step:** B3 (plan 7)
**What I did:** `scripts/run_audit.py` runs `irp.data.load_session` on all 23 sessions and writes `results/audit/audit.csv` (channels, missing electrodes, label shift + R², trials dropped at each filter, median reaction time, mean firing rate, velocity SD, kept trials per direction for the whole session and each chronological half), `budget_feasibility.csv` + `budget_summary.csv` (16/32/64 trials × 2/4/8 directions, from the calibration half), `session_roles.csv` (proposed roles vs Methodology v5 Table 4), and the heatmap `docs/figures/audit_trials_per_direction.png`.
**Why:** Methodology §5.2.1: the audit fixes eligible sessions, common channels and feasible calibration budgets before any outcome is computed.
**What I found:**
- **No session excluded**; no time gaps; no window outside its trial. Kept trials: Chewie 148–214, Mihili 154–217 per session (Table 3 says "roughly 200").
- Dropped as mislabelled: Chewie 288 (19–27 per session), Mihili 180. Dropped for no label after the +1 shift (next trial aborted): Mihili 27. No valid onset: Chewie 3, Mihili 25.
- Median reaction time: Chewie 295–309 ms, Mihili 338–387 ms. Mean firing rate (common channels, window bins): Chewie 8.1–15.6 Hz, Mihili 4.5–9.0 Hz, so the rate changes a lot between sessions. Velocity SD (stored units): Chewie 0.34–0.36, Mihili 7.6–8.4.
- Smallest direction count: whole session 14–22; **calibration half 6–11**; test half 5–12 (Chewie 1007 has 5 trials at 90° in its test half).
- **Budget cells** (a cell is "any" if every direction has ≥ T/k calibration trials, so every arrangement works; "some" if at least k directions do):

  | Cell (T × k → per direction) | Chewie final (6): any / some | Mihili final (10): any / some |
  |---|---|---|
  | 16×2 → 8 | 5 / 6 | 7 / 10 |
  | 16×4 → 4 | **6 / 6** | **10 / 10** |
  | 16×8 → 2 | **6 / 6** | **10 / 10** |
  | 32×2 → 16 | 0 / 0 | 0 / 0 |
  | 32×4 → 8 | 5 / 6 | 7 / 10 |
  | 32×8 → 4 | **6 / 6** | **10 / 10** |
  | 64×2 → 32 | 0 / 0 | 0 / 0 |
  | 64×4 → 16 | 0 / 0 | 0 / 0 |
  | 64×8 → 8 | 5 / 6 | 7 / 7 |

  Feasible for every direction arrangement in every final session: **16×4, 16×8, 32×8**. All 5 Chewie development sessions: every cell that needs ≤ 8 per direction.
- **Roles:** proposed roles match Table 4 exactly (Chewie: source 09-27, development 09-28 … 10-07 (5), final 10-11 … 11-04 (6); Mihili: source 02-03, final 02-11 … 03-07 (10)). Flags: Mihili source 02-03 needs the +1 label correction; Chewie 10-07 (development) lacks 4 electrodes, which alone reduces Chewie's common channel set from 95 to 92; calibration-half minimum per direction is 6–7 in Chewie 09-27, 11-02 and Mihili 02-03, 02-11, 02-17, 02-25.
**Decision:** none on the budget grid yet. Options for Wasif + supervisor (grid not changed by Claude):
  - **A. Keep the grid and drop infeasible cells:** remove 32×2, 64×2, 64×4 (never feasible); run 16×2, 32×4, 64×8 only in sessions where they are feasible, or only with direction sets that fit. Unequal numbers of sessions per cell, and "spread"/"adjacent" may not always be drawable.
  - **B. Re-define the grid by trials per direction**, capped at what every final calibration half allows (minimum 6): e.g. {2, 4, 6} per direction × {2, 4, 8} directions (totals 4–48). Balanced and fully feasible, but differs from the 16/32/64 stated in the methodology.
  - **C. Keep only the always-feasible cells (16×4, 16×8, 32×8)** plus coverage contrasts at a matched total (e.g. 16 trials as 2×8, 4×4, 8×2 with 16×2 run only where feasible). Fewer cells; the coverage question (RQ1) is mainly answered at T = 16.
  - **D. Change the split** (e.g. calibration pool = first 60–67% of trials instead of 50%) to raise per-direction counts. Test block shrinks (the test half already has as few as 5 in one direction), and it changes Methodology §5.2.3.
**Evidence:** commit "audit: add run_audit.py, budget feasibility and session roles"; `results/audit/{audit,budget_feasibility,budget_summary,session_roles}.csv`; figure `docs/figures/audit_trials_per_direction.png`
**Thesis section affected:** Data (Table 3: trial counts, channels), Preprocessing (5.2.1 audit, 5.2.4 calibration conditions), Data splits (Table 4 confirmed)
**Open questions:**
- Budget grid: choose A / B / C / D (with supervisor).
- Keep 92 Chewie channels (strict rule), or exclude development session 10-07 from the channel intersection (95)? Current rule: 92.
- Chewie firing rate varies 8–16 Hz between sessions; check in `drift.py` whether this is one channel subset or global.

## 2026-12-08 — B3 cleanup pass (one source of truth, ruff, README)
**Step:** B3 (cleanup before merge)
**What I did:**
- **One source of truth:** the check scripts now import every rule from `irp.data` instead of keeping copies. New shared helpers in `data.py`: `base_trials`, `find_movement` (onset, peak time, movement end, peak speed; `find_onsets` wraps it), `valid_onsets`, `frame_angles` (`flag_mislabelled` uses it); the robust `to_str` (handles empty cells / structs) moved into `data.py`. Removed copies: `plot_reaches.py` (`to_str`, `load_reaches`, `select_trials`, `endpoints`, `fit_map`), `check_onset.py` (`read_trials`, `find_onsets`, onset constants, inline validity rule), `check_trials_channels.py` (`read_session`, `actual_directions`, hard-coded `LABEL_SHIFT` table, its own electrode sort). Net −79 lines.
- Moved `inspect_mat.py`, `plot_reaches.py`, `check_trials_channels.py`, `check_onset.py` to `scripts/checks/` (git history kept), each with a header saying what it checks and which log entry it supports. `plot_reaches.py` now defaults to all 23 sessions.
- Added `requirements-dev.txt` (`ruff==0.17.6`) and pinned the lint rules in `pyproject.toml` (`F`, `E4/E7/E9`, `B023`), because ruff 0.17's own default enables ~40 rule families and would change between versions.
- README: project summary, status, 7-step pipeline, how to run tests / audit / checks, links to `docs/`. CLAUDE.md: cleanup-pass rule for the end of every phase; layout updated.
**Why:** The checks are the thesis evidence for the cleaning rules; they must test the rules the loader actually applies.
**What I found:**
- Re-ran all four scripts and compared every CSV cell-by-cell with the previous outputs: `reach_check/summary.csv`, `onset_check/onset_stats.csv`, `trial_channel_check/channels.csv` and all four `audit/*.csv` are **identical** (so the `data.py` refactor did not change the loader's output).
- **One difference — `blocks.csv`:** the old block check used its own rules (rewarded trials *including* bump trials; "mislabelled" = rounded direction ≠ label, i.e. > 22.5°), not the loader's (bump trials excluded; > 33.75°). With the loader's rules: mislabelled trials **467** in the 20 shift-0 sessions (was 471), **464** first-of-block (was 468), **462** reach the block's missing direction (was 466), 419 labels duplicate another in the block (was 422); total with the shift +1 sessions **468**, now equal to the audit's `dropped_mislabelled` (Chewie 288 + Mihili 180). The 4 trials: Chewie 10-07 #169 is a bump trial (correctly excluded); Chewie 09-29 #247, 10-07 #81 and #137 are 25–32° from their label.
- Those 3 trials sat in slot 0 of their block and reached toward the block's missing direction, so they are probably **mislabelled trials with a short/curved reach that the 33.75° rule keeps** (3 of ~4,200 kept trials).
- Ruff on the pre-cleanup code: 2 findings, both `check_onset.py:94` (`E731` lambda assigned to a name; `B023` it captured the loop variable `valid`), now fixed. No unused imports or variables anywhere; a usage count of every function and constant found no dead code.
- `pytest`: 13 passed.
**Decision:** The block-of-8 numbers in `CLAUDE.md` decision 3 now use the loader's rules (464/467 first-of-block, 462/467 fill the gap). Earlier entries above are left as written (historical record).
**Evidence:** commits "refactor: checks import shared rules from irp.data; move to scripts/checks" and "chore: add ruff, README, cleanup rule"; `results/*/` CSVs; comparison against the previous CSVs (all identical except `blocks.csv`).
**Thesis section affected:** Implementation (code structure, testing, linting); Data 4.2 (block-of-8 numbers: use 467 / 464 / 462)
**Open questions:**
- `docs/explained/01_data_preprocessing.md` still quotes 471 / 468 / 466 — update to 467 / 464 / 462 (Wasif's file, not edited by Claude).
- Should the mislabel threshold drop from 33.75° to 22.5°, or should first-of-block trials 25–33.75° off their label also be dropped? Affects 3 trials; current rule kept.

## 2026-12-08 — Do TCLA's labels contain the first-of-block errors?
**Step:** B3 (side check, branch `check/tcla-labels`)
**What I did:** Cloned TCLA (github.com/FAMD-CASIA/TCLA, commit `8191530`) to `Desktop\external\TCLA`, extracted `data/example_data.zip` to `Desktop\external\TCLA_data` (outside the repo; nothing copied in). Loaded the three example pickles with a restricted unpickler that only allows numpy array/dtype objects (pickles can run code; none was needed or attempted). TCLA's own code was not run. Matched every TCLA trial to one of our trials by its movement trace, then compared TCLA's `label` with (a) the stored `tgtDir` labels, (b) the loader's kept/dropped trials and (c) the direction actually reached. Follow-up: checked the field TCLA's labels come from in all 23 sessions.
**Why:** TCLA groups trials by direction (task-conditioned alignment). Open question from the literature check: did they inherit the label errors?
**What I found:**
- **Pickle format:** `spike` (trials × 210 × channels), `behavior` (trials × 210 × 2), `label` (trials, 0–7). `behavior` is **cursor position** (`curs_p`) in **5 ms bins from go cue − 50 ms** (1.05 s); every trial matches ours with correlation 1.0000, one-to-one, in order.
- **Which sessions:** Chewie `session_0` = **Chewie 2016-09-27** (all 191 rewarded trials, including the 2 bump trials); Chewie `session_1` = **Chewie 2016-09-28** (all 207); Mihili `session_0` = **Mihili 2014-02-03** (181 of 182 rewarded; our trial 9 is missing).
- **TCLA's label is `tgtID`** (trial_info_table row 6, "tgtID"), exactly, in all three sessions, not `tgtDir`. It is a different numbering: reached direction index = (2 − tgtID) mod 8 (ID 0 = 90°, then clockwise).
- **TCLA's labels do NOT contain the first-of-block errors, nor the +1 shift.** TCLA label vs reached direction: 189/189, 207/207 and 172/172 agree (zero exceptions). TCLA label vs stored `tgtDir`: disagree on exactly the trials our loader drops as mislabelled (Chewie 0927: 22, Chewie 0928: 25). In Mihili 0203, TCLA's label matches the reach of the same trial (no shift needed), while `tgtDir` only matches after our +1 shift.
- **`tgtID` in all 23 sessions:** agrees with the reached direction in **4,697 / 4,704** rewarded, non-bump trials (99.85%; the 7 exceptions are single odd reaches, not first-of-block); never NaN for these trials. It carries correct labels for all **468** trials our loader drops as mislabelled and the **27** it drops for "no label" in the +1 sessions (495 trials, ~10% of usable trials). The 3 borderline trials from the cleanup entry (Chewie 0929 #247, 1007 #81, #137) are mislabelled in `tgtDir`: `tgtID` points 13–19° from their reach.
- So the errors live only in `trial_target_dir` (`tgtDir`); the trial table's `tgtID` is correct. TCLA's direction-conditioned results are therefore not affected by these label errors (only its use of bump trials differs from our rules).
**Decision:** none yet; loader unchanged. Option for Wasif: switch the label source in `irp.data` from `tgtDir` to `tgtID` (mapping `dir = (2 − tgtID) mod 8`), keeping the reach-vs-label check as a safety net (it would then flag only the 7 odd reaches). Effect: +495 trials, no label-shift heuristic needed, and the 3 borderline errors are caught. It would change decisions 2 and 3 and the audit counts.
**Evidence:** analysis scripts (temporary, not in the repo): scratchpad `tcla_load.py`, `tcla_match.py`, `tcla_compare.py`, `tcla_confusion.py`, `tgtid_all.py`; TCLA data at `Desktop\external\TCLA_data` (TCLA commit `8191530`).
**Thesis section affected:** Data 4.2 (label errors: cause is `tgtDir`, `tgtID` is correct), Related work (TCLA used correct labels), Limitations.
**Open questions:**
- Switch the loader to `tgtID`? (decision for Wasif / supervisor; affects decisions 2–3, audit counts and the budget feasibility, likely raising per-direction counts by ~2–3 per session half.)
- If yes, turn the comparison into a committed check (`scripts/checks/check_tgtid.py`) so the evidence is reproducible.

## 2026-12-08 — Committed tgtID check (supersedes parts of the TCLA entry)
**Step:** B3 (side check, merged into `feat/data-audit`)
**What I did:** Merged `check/tcla-labels` into `feat/data-audit` and deleted it (local only). Turned the scratchpad comparison into `scripts/checks/check_tgtid.py`: for every rewarded, non-bump trial in all 23 sessions it compares `tgtID` (mapped `dir = (2 − tgtID) mod 8`), `tgtDir` (with the loader's label shift) and the reached direction, using `irp.data` for every rule; writes `results/tgtid_check/tgtid_check.csv` (one row per session + TOTAL, with the IDs of disagreeing trials). Inspected every trial where `tgtID` and `tgtDir` disagree but the loader keeps the trial.
**Why:** Make the TCLA finding reproducible from the repo before deciding whether to switch the loader's label source.
**What I found:**
- **Reproduced:** `tgtID` agrees with the reach in **4,697 / 4,704** trials; `tgtID` is never NaN; the loader drops **468** trials as mislabelled and **27** for no label.
- **Supersedes** "carries correct labels for all 468": `tgtID` gives a reach-consistent label to **466 of the 468** mislabelled trials plus all **27** no-label trials (**493** recoverable). The other 2 (one each in Chewie 09-30 and Mihili 03-03) fit neither label and stay dropped either way.
- **Supersedes** "the 7 exceptions are single odd reaches": of the 7 trials where `tgtID` disagrees with the reach, **5 are `tgtID` errors** where `tgtDir` is right — Chewie 10-11 #34 (`tgtID` 61.5° off, `tgtDir` 16.5°), Chewie 11-04 #122 (53.5° vs 8.5°), Mihili 03-06 #24 (134.8° vs 0.2°), #172 (129.3° vs 5.7°), #252 (44.5° vs 0.5°) — and **2** fit neither label.
- `tgtDir` wrong but kept by the loader: **8** trials = the 5 above (here `tgtDir` is actually right) + the 3 borderline first-of-block trials (Chewie 09-29 #247, 10-07 #81, #137), where `tgtID` is right (13–19° from the reach) and `tgtDir` is 26–32° off.
- So: `tgtDir` has ~470 errors (first-of-block + shift); `tgtID` has 5. Neither field is perfect, so the reach-vs-label check must stay as a safety net whichever field is used.
**Decision:** none; loader unchanged (Step 1 only). If the loader switches to `tgtID`, keeping the reach check would drop 7 trials instead of 468 + 27 (5 `tgtID` errors + 2 odd reaches).
**Evidence:** commit "checks: add check_tgtid.py (tgtID vs tgtDir vs reach)"; `scripts/checks/check_tgtid.py`; `results/tgtid_check/tgtid_check.csv`
**Thesis section affected:** Data 4.2 (label sources and their error rates), Limitations
**Open questions:**
- Switch the loader's label source to `tgtID` + reach check? (Wasif / supervisor; affects decisions 2–3, audit counts, budget feasibility.)

## 2026-12-08 — Loader switched to tgtID labels
**Step:** B3 (Step 2 of the tgtID change; audit not re-run yet)
**What I did:**
- `irp.data`: new `ROW_TGT_ID = 6`, `read_behaviour` returns `tgt_id`, new `tgtid_direction()` (`dir = (2 − tgtID) mod 8`). `load_session` takes labels from `tgtID`; the label-shift step is removed. The reach-vs-label check stays (same 33.75° rule): mismatching trials are dropped as `dropped_label_mismatch`; a session is excluded if the reach-vs-label fit has R² ≤ 0.5 (`label_r2` stored; this keeps the old whole-session guard). Info keys `label_shift*` and `dropped_mislabelled` are gone.
- The `tgtDir` shift test (`shifted_labels`, `estimate_label_shift`) moved from `irp.data` to `scripts/checks/tgtdir_shift.py`, used only by the historical checks (`plot_reaches.py`, `check_trials_channels.py`, `check_tgtid.py`); `check_tgtid.py` now uses `data.tgtid_direction`.
- Tests: the fake files now also write `tgtID`. New/changed tests: `tgtID` mapping; `tgtDir` errors (+1 shift and wrong first-of-block, in a mirrored frame) change nothing; planted `tgtID` errors are caught by the reach check; random `tgtID` excludes the session. The old shift test was removed. Mutation check: using `tgtDir` again, removing the reach check, or removing the session guard each makes its own test fail.
- `run_audit.py` uses the new info keys (`label_r2`, `drop_label_mismatch`); smoke-tested on one session, not re-run.
- `CLAUDE.md` decisions 2–3 (and the `tgtDir` sentence in 4) describe the new rule; README pipeline step 2 and run commands updated.
**Why:** `tgtDir` has ~470 label errors; `tgtID` has 5, and the reach check catches those.
**What I found** (old loader = `results/audit/audit.csv`, new = `load_session` now):

| | Chewie 2016-09-27 before → after | Mihili 2014-02-03 before → after |
|---|---|---|
| Trials in file | 241 → 241 | 245 → 245 |
| Not rewarded / bump | 50 / 2 → 50 / 2 | 63 / 0 → 63 / 0 |
| No label | 0 → 0 | **9 → 0** |
| Label wrong (old: `tgtDir` mislabelled; new: reach ≠ `tgtID`) | **22 → 0** | 0 → 0 |
| No valid onset | 0 → 0 | 2 → 2 |
| **Kept** | **167 → 189** | **171 → 180** |
| Trials per direction | [21, 23, 15, 24, 20, 24, 21, 19] → [23, 25, 22, 26, 21, 26, 23, 23] | [16, 24, 19, 25, 22, 19, 23, 23] → [17, 24, 22, 25, 22, 20, 24, 26] |
| Min per direction: whole / calibration half | 15 / 7 → **21 / 10** | 16 / 7 → 17 / 8 |
| Label fit R² | 0.70 (`tgtDir`) → **0.97** (`tgtID`) | 0.99 (`tgtDir` +1) → 0.99 (`tgtID`) |

- `pytest`: 14 passed; `ruff check .`: clean.
**Decision:** Label source = `tgtID` with the reach check (decisions 2–3 rewritten; the old wording is in this log). Supersedes the label-shift rule (2026-12-08 "Checked against documentation and literature", decision 2) and the mislabelled-trial rule (decision 3).
**Evidence:** commit "data: take direction labels from tgtID; keep reach check"; `src/irp/data.py`, `tests/test_data.py`, `scripts/checks/tgtdir_shift.py`
**Thesis section affected:** Data 4.2 (label source), Preprocessing 5.2 (trial filters), Implementation (tests)
**Open questions:**
- Re-run `scripts/run_audit.py`: all audit counts, the budget feasibility and the heatmap are still from the `tgtDir` loader (expect ~+20 trials per session; the calibration-half minimum rose 7 → 10 for Chewie 0927).
- `docs/explained/01_data_preprocessing.md` still describes the `tgtDir` rules (Wasif's file).

## 2026-12-08 — Audit re-run with tgtID labels
**Step:** B3 (Step 3 of the tgtID change)
**What I did:** Re-ran `scripts/run_audit.py` (new loader: `tgtID` labels + reach check) on all 23 sessions; regenerated `results/audit/*.csv` and `docs/figures/audit_trials_per_direction.png`. Compared with the previous audit (`tgtDir` loader). Computed budget feasibility for the final sessions on the original grid and on a per-direction grid. Grid not changed.
**Why:** The previous audit, budget tables and heatmap came from the `tgtDir` loader. This entry supersedes the numbers in "Audit of all sessions, budget feasibility, session roles" where they differ.
**What I found:**
- **No session excluded**; reach-vs-`tgtID` fit R² 0.94–0.99 in every session. Session roles still match Methodology Table 4 exactly.
- **Kept trials per session:** Chewie 148–214 → **167–239** (total 2,198 → 2,483; +19 to +27 per session); Mihili 154–217 → **173–224** (total 1,983 → 2,185; +7 to +25).
- **Dropped by reason (old → new):** Chewie — not rewarded 493 → 493, bump 5 → 5, no label 0 → 0, wrong label (old: `tgtDir` mislabelled; new: reach ≠ `tgtID`) **288 → 3**, no valid onset 3 → 3. Mihili — not rewarded 503 → 503, bump 0 → 0, no label **27 → 0**, wrong label **180 → 4**, no valid onset 25 → 26 (one recovered trial has no valid onset). No window outside a trial, no time gaps. The 7 label mismatches are the expected ones: Chewie 09-30, 10-11, 11-04 (1 each), Mihili 03-03 (1), 03-06 (3).
- **Smallest direction count** (range over sessions): calibration half Chewie 7–11 → **9–13**, Mihili 6–10 → **6–11**; test half Chewie 5–10 → **7–12**, Mihili 8–12 → **9–12**. Final sessions only, calibration-half minimum: Chewie 7 → **9** (per session 12, 12, 13, 9, 11, 11); Mihili 6 → **6** (02-11 has 6 at 45°; every other Mihili final session has ≥ 8).
- **(a) Original grid, final sessions** — sessions where a cell works for *any* direction arrangement (every direction has ≥ T/k calibration trials), old → new:

  | Cell (T × k → per dir) | Chewie (6) | Mihili (10) |
  |---|---|---|
  | 16×2 → 8 | 5 → **6** | 7 → 9 |
  | 16×4 → 4 | 6 → **6** | 10 → **10** |
  | 16×8 → 2 | 6 → **6** | 10 → **10** |
  | 32×2 → 16 | 0 → 0 (some arrangement: 3) | 0 → 0 (some: 1) |
  | 32×4 → 8 | 5 → **6** | 7 → 9 |
  | 32×8 → 4 | 6 → **6** | 10 → **10** |
  | 64×2 → 32 | 0 → 0 | 0 → 0 |
  | 64×4 → 16 | 0 → 0 (some: 1) | 0 → 0 |
  | 64×8 → 8 | 5 → **6** | 7 → 9 |

  Cells feasible in **every** final session (any arrangement): Chewie **3 → 6 of 9** (16×2, 16×4, 16×8, 32×4, 32×8, 64×8); Mihili **3 → 3 of 9** (16×4, 16×8, 32×8). Mihili's three 8-per-direction cells (16×2, 32×4, 64×8) fail only because of 02-11 (9/10 final sessions pass each).
- **(b) Per-direction grid {1, 2, 4, 6, 8} per direction × {2, 4, 8} directions, feasible in every final session:**

  | Per direction | Chewie: 2 / 4 / 8 directions | Mihili: 2 / 4 / 8 directions |
  |---|---|---|
  | 1 (totals 2 / 4 / 8) | any / any / any | any / any / any |
  | 2 (4 / 8 / 16) | any / any / any | any / any / any |
  | 4 (8 / 16 / 32) | any / any / any | any / any / any |
  | 6 (12 / 24 / 48) | any / any / any | any / any / any |
  | 8 (16 / 32 / 64) | any / any / any | some / some / **no** |

  ("any" = every direction arrangement works in every final session; "some" = only arrangements avoiding Mihili 02-11's 45° direction.)
- **Largest trials per direction that every final calibration half can supply** (any arrangement): **Chewie 9, Mihili 6** (both monkeys together: **6**). For some arrangement, with k = 2 / 4 / 8 directions: Chewie 13 / 12 / 9, Mihili 12 / 11 / 6.
**Decision:** none on the grid (Wasif + supervisor). With `tgtID` labels, the full per-direction grid {1, 2, 4, 6} × {2, 4, 8} is feasible for any arrangement in every final session of both monkeys; 8 per direction is feasible for Chewie but not for Mihili 02-11.
**Evidence:** commit "audit: re-run with tgtID labels"; `results/audit/{audit,budget_feasibility,budget_summary,session_roles}.csv`; figure `docs/figures/audit_trials_per_direction.png`; previous (`tgtDir`) audit CSVs compared from a temporary copy.
**Thesis section affected:** Data (Table 3: trials per session), Preprocessing 5.2.1 (audit), 5.2.4 (calibration conditions)
**Open questions:**
- Budget grid choice (options A–D in the earlier audit entry still apply; the per-direction grid up to 6 per direction is now fully feasible).
- Mihili 02-11 alone limits 8-per-direction cells for Mihili: keep it, or allow cells that fail in one session?

## 2026-12-15 — Proposed plan update: neural analyses before the decoder (pending approval)
**Step:** planning (between B3 and B4)
**What I did:** Wrote a proposed update to the build order and a document for my mentor explaining it (`Neural_Movement_Decoding\Claude outputs\IRP_Plan_Update_for_Mentor.pdf`, outside the repo). The repo copy of the plan is `docs/plan_update_2026-12-15.md`.
**Why:** The current plan can show *that* adaptation harms omitted directions. Analysing the neural activity itself (population coverage, tuning drift, potent/null drift) could also show *why*, which would make the NER 2027 paper stronger. The thesis title, RQ1–RQ4 and cleaning rules stay the same.
**What I found:** no new results (planning only). The design reuses the B3 loader; all three analyses need only trial-averaged trajectories per direction, so one shared helper (`trajectories.py`) is proposed.
**Decision:** none yet. The proposal is pending the mentor's and supervisor's answer. Until then the build order in `CLAUDE.md` stays active. If approved: phases 0–8 in `docs/plan_update_2026-12-15.md`; checkpoint Gate N (split-half reliability of the coverage score on one development day); fallback to the previous order if Gate N fails.
**Evidence:** `docs/plan_update_2026-12-15.md`; mentor PDF (outside repo)
**Thesis section affected:** none yet (possibly a short neural-analysis section in Results/Discussion, to be agreed with the supervisor)
**Open questions:**
- Budget grid (proposal {1, 2, 4, 6} per direction × {2, 4, 8} directions).
- Is it OK for the paper to lead with the neural question while the thesis stays unchanged?
- NER co-author rule: who qualifies as the reviewing co-author?
- B4 (Gate A) after the paper, or before the decoder work?

## 2026-12-15 — Budget grid and session split decided
**Step:** B3
**What I did:** Chose the calibration budget grid and confirmed the session split; recorded both as decision 7 in `CLAUDE.md`. Re-checked every number against `results/audit/*.csv` and the entry "Audit re-run with tgtID labels" (no disagreements).
**Why:** The B3 "done when" needs the budget grid and session split written down before `calib.py` (plan 11) is built. The 16/32/64 grid in Methodology v5 is not feasible on the cleaned data.
**What I found:** (numbers from the `tgtID` audit, unchanged)
- Old grid 16/32/64 × 2/4/8, cells that work for any arrangement in every final session: Chewie 6 of 9, Mihili 3 of 9, both monkeys together **3 of 9** (16×4, 16×8, 32×8).
- Smallest calibration-half count per direction, final sessions: Chewie 12, 12, 13, 9, 11, 11 (≥ **9**); Mihili ≥ **6** (02-11 has 6 at 45°; every other Mihili final session has ≥ 8). Chewie development sessions: ≥ 9.
- So the per-direction grid {1, 2, 4, 6} × {2, 4, 8} (12 cells, totals 2–48) works for every arrangement in every final session of both monkeys; 8 per direction fails only in Mihili 02-11.
- Session roles match Methodology v5 Table 4 exactly (`session_roles.csv`).
**Decision:** (made by Wasif on 2026-12-15; supervisor to be informed)
- **Grid:** {1, 2, 4, 6} trials per direction × {2, 4, 8} directions (totals 2–48). This **replaces the 16/32/64-trial grid of Methodology v5**.
- **Arrangements:** 2 directions = adjacent (45°) or opposite (180°); 4 directions = adjacent (4 neighbours) or spread (every other direction); 8 = all. 3 paired seeds. Rotations to use are decided in the `calib.py` step.
- **Calibration pool:** first chronological half of each target session (first ⌊n/2⌋ kept trials); second half = test block.
- **Reason:** counting per direction keeps trials per direction fixed when coverage changes and gives matched totals (4 = 2×2 = 1×4; 8 = 4×2 = 2×4 = 1×8; 16 = 4×4 = 2×8); every cell is feasible everywhere, so all cells have the same sessions. 8 per direction is left out because Mihili 02-11 cannot supply it (this also settles the earlier open question about 02-11: keep the session, cap the grid at 6).
- **Session split = Table 4:** Chewie source 2016-09-27; development 09-28, 09-29, 09-30, 10-06, 10-07; final 10-11, 10-12, 10-13, 11-02, 11-03, 11-04. Mihili source 2014-02-03; final 02-11 … 03-07 (10 sessions). Channels: Chewie 92, Mihili 94.
**Evidence:** `results/audit/{audit,budget_feasibility,budget_summary,session_roles}.csv` (from commit f912cd2 "audit: re-run with tgtID labels"); `CLAUDE.md` decision 7; commit "docs: fix budget grid and session split (end of B3)"
**Thesis section affected:** Methodology §5.2.4 (calibration conditions: grid changes from 16/32/64 trials to trials per direction) and Table 4 (session split, confirmed unchanged)
**Open questions:**
- Which rotations of each arrangement to use (all 8 rotations, or a fixed subset) — decide in the `calib.py` step.
- Inform the supervisor of this decision and of the change to Methodology v5.

## 2026-12-15 — Plan update activated
**Step:** planning (after B3 merge)
**What I did:** Activated the plan update of 2026-12-15 (`docs/plan_update_2026-12-15.md`, status now ACTIVE); updated `CLAUDE.md` and `README.md`; created branch `feat/trajectories` from `main`.
**Why:** B3 is merged (3dd7b1e), so phase 0 can start. The neural analyses (coverage, tuning drift, potent/null drift) are needed early for the NER 2027 paper (deadline 15 March 2027).
**What I found:** no new results (planning only).
**Decision:** start phases 0–3 now: `trajectories.py` → `tuning.py` → `coverage.py` pilot → **Gate N** (split-half reliability of the coverage score on one development day; tag `gate-N`) → phase 3. Then the build order from `calib.py`; `simulate.py` (Gate A) after the paper. Fallback: if Gate N fails, skip phase 3 and continue with `calib.py`. Decided by Wasif; mentor to be informed with the first results.
**Evidence:** `docs/plan_update_2026-12-15.md`; `CLAUDE.md` "Plan update (2026-12-15) — ACTIVE"; commit "docs: activate plan update (neural analyses first)"
**Thesis section affected:** none yet
**Open questions:**
- Remaining open questions 2–4 in `docs/plan_update_2026-12-15.md` (paper led by the neural question; NER co-author; B4 timing) — for mentor/supervisor.

## 2026-12-15 — Shared helper `irp.trajectories` (phase 0)
**Step:** plan update phase 0 (`feat/trajectories`)
**What I did:**
- New module `src/irp/trajectories.py`: `chronological_halves(n)` (calibration = first ⌊n/2⌋ kept trials, test = rest), `window_rates` (history bins dropped, √counts → (n, 20, C)), `direction_means` (mean per direction → (8, 20, C), optional trial subset and seeded balanced draw of `n_per_dir` per direction), `split_half_means` (two disjoint random equal halves per direction, for Gate N). No fitted steps (standardising stays in `model.py`).
- `scripts/run_audit.py` now imports `chronological_halves` (one source of truth for the split, decision 7); re-ran it.
- `tests/test_trajectories.py`: 14 tests on a synthetic Session (shapes, history dropped, manual averages, balanced and reproducible draws, disjoint equal halves, errors when too few trials, odd/even halves).
- Real-data check `scripts/checks/plot_trajectories.py` on the development session Chewie 2016-09-28: direction means on all kept trials, PCA (numpy SVD, centred) on the (160, 92) matrix, PC1–PC2 plot.
**Why:** Analyses A (coverage), B (tuning) and C (potent/null) all start from trial-averaged trajectories per direction; one tested helper avoids three copies. Balanced counts keep directions comparable; split halves are what Gate N needs.
**What I found:**
- Audit re-run after the refactor: all four `results/audit/*.csv` **byte-identical** to before.
- Chewie 09-28: 207 trials, 92 channels, M shape (8, 20, 92); trials per direction 26, 23, 27, 28, 27, 25, 29, 22 (matches `audit.csv`).
- Variance explained by PC1–5 of the direction means: **21.2%, 20.2%, 11.3%, 8.6%, 6.8%** (cumulative 68.1%).
- Figure: at movement onset the 8 directions are well separated in PC1–PC2 and mostly in angular order (315° → 0° → 45° → 90° → 135° → 180° → 225°), with 270° near the centre; already 300 ms before onset the directions differ (preparatory activity); after the movement all trajectories return to a common region. Trajectories are jagged (single 50 ms bins, no smoothing).
**Decision:** helper accepted as the base for phases 1–2; no smoothing added (can be revisited if coverage scores are noisy at Gate N).
**Evidence:** commit "trajectories: add direction means, split halves and chronological halves"; `src/irp/trajectories.py`; `tests/test_trajectories.py`; `scripts/checks/plot_trajectories.py` → `results/trajectory_check/`; figure `docs/figures/trajectories_Chewie_20160928_001_pc12.png`

![Direction trajectories, Chewie 09-28](figures/trajectories_Chewie_20160928_001_pc12.png)

**Thesis section affected:** Methodology (neural analyses: trajectory averaging, √ transform); Results (population structure figure, possibly)
**Open questions:**
- 270° sits near the centre in PC1–PC2: check whether it separates in PC3 (2-D shows only 41% of the variance).
- Temporal smoothing of the means (e.g. a short Gaussian) — only if Gate N reliability needs it; decide before looking at final sessions.

## 2026-12-15 — Tuning drift (phase 1, analysis B)
**Step:** plan update phase 1 (`feat/tuning`)
**What I did:**
- `src/irp/tuning.py`: per trial, mean √spike count over the movement bins (onset → +500 ms, via `irp.trajectories.window_rates`); least-squares cosine fit per electrode (rate = b0 + b1·cos θ + b2·sin θ, θ = direction × 45°) → PD = atan2(b2, b1), depth = √(b1² + b2²), R² over single trials; shuffled-label null R²; circular PD difference wrapped to [−180, +180). `tests/test_tuning.py`: 12 tests (cosine neurons recovered with and without noise, noise gives chance-level R², silent channel → NaN, wrap-around, 360° edge case, movement bins only).
- `scripts/run_tuning.py` on Chewie source 09-27 + 5 development sessions (no final sessions; Mihili has no development sessions). Stage A: fits + 1000 label shuffles per session + within-day split-half PD difference → `results/tuning/tuning_fits.csv`, R² histogram. Stage B (`--r2-min 0.10`): `pd_change.csv` and figures.
- Dev tools: `ipykernel==7.4.0`, `nbclient==0.11.0` added to `requirements-dev.txt` (approved). Viewer notebook `notebooks/01_tuning_results.ipynb` (loads saved results, explanations; executed, outputs saved).
**Why:** Analysis B asks whether single electrodes change their direction preference between days, and whether that change is larger than measurement noise and grows with time. This is the neural-level view of the drift the adapters must handle.
**What I found:**
- Bug caught by a test: a PD of 0° could be stored as exactly 360.0 (`-1e-15 % 360`); fixed with `wrap360`.
- **R² (single trials, 92 electrodes × 6 sessions):** median per session 0.010–0.072, 90th percentile 0.39–0.59, max 0.72–0.85. Chance (shuffled labels): median 0.007, 95th pct 0.030, 99th pct 0.045. Electrodes with shuffle p < 0.01: 34–51 per session.
- **Within-day PD noise by R² band** (median split-half |ΔPD|): ≤ 0.03 → 92°, 0.03–0.05 → 28°, 0.05–0.10 → 18°, 0.10–0.15 → 16°, 0.15–0.20 → 10°, 0.20–0.30 → 11°, 0.30–0.50 → 6°, > 0.50 → 4°.
- **Cut-off (decided by Wasif before stage B): well-tuned = R² ≥ 0.10 in both sessions.** Well-tuned per session: 26–40; pairs with source: 18–33 per development session, 134 in total.
- **PD change vs source (well-tuned pairs), median |ΔPD| [25–75%]:** 09-28 (+1 d) 11.6° [7.8–25.8], n = 31; 09-29 (+2 d) 11.7° [4.3–14.8], n = 33; 09-30 (+3 d) 13.3° [6.4–24.4], n = 26; 10-06 (+9 d) 20.2° [6.4–30.5], n = 18; 10-07 (+10 d) 22.5° [11.8–46.0], n = 26. Pooled 13.2°, mean signed ΔPD **+6.8°**. A few electrodes change by ~90–120°.
- **Within-day split-half |ΔPD|** (well-tuned): median 7.2° pooled, 5.1–8.8° per session — all development sessions are above it (conservative reference: each half has half the trials).
- Example electrode elec42 (highest minimum R² over 6 sessions, R² 0.52–0.68): PD 292°, 281°, 296°, 318°, 293°, 318° — stable shape, PD wobble up to 26°, firing level higher on 09-30.
- **270° check (open question from phase 0), Chewie 09-28:** subtracting the mean over the 8 directions at each time bin before PCA raises the share of 270°'s distance-from-centre (at onset) visible in PC1–PC2 from 0.52 to 0.77 (90°: 0.12 → 0.69). Full-space distances are unchanged, so 270° is not special; raw PCA spent its axes partly on the shared time course.
**Decision:** cut-off R² ≥ 0.10 (fixed before the drift results; reason: 2× the chance 99th percentile and within-day PD noise ≤ ~16°, well under the 45° target spacing). PD drift is real and grows with days (≈ 12° at 1–3 days, ≈ 21° at 9–10 days); report as a trend (5 sessions only). Coverage (phase 2) will subtract the calibration set's mean before PCA, as planned (supported by the 270° check).
**Evidence:** commit "tuning: add cosine tuning fit and PD drift"; `src/irp/tuning.py`; `tests/test_tuning.py`; `scripts/run_tuning.py` → `results/tuning/{tuning_fits,pd_change}.csv`; figures `docs/figures/tuning_r2_distribution.png`, `tuning_curves_example.png`, `tuning_pd_change_hist.png`, `tuning_pd_change_vs_days.png`; notebook `notebooks/01_tuning_results.ipynb` (viewer only)

![R² distribution](figures/tuning_r2_distribution.png)
![Example electrode](figures/tuning_curves_example.png)
![PD change histogram](figures/tuning_pd_change_hist.png)
![PD change vs days](figures/tuning_pd_change_vs_days.png)

**Thesis section affected:** Methodology (neural analyses: cosine tuning, cut-off rule); Results (tuning drift, development sessions); Discussion (drift grows with time)
**Open questions:**
- Mean signed ΔPD +6.8°: is there a shared rotation across electrodes (population-level) rather than independent drift? Check per session in phase 2/5 (potent/null).
- Phase-1 "done when" (PD-shift plot) is met on development data; the same analysis on final sessions waits until settings are frozen in `FROZEN.md`.
- Session lists are hard-coded in `run_tuning.py` (and Table 4 in `run_audit.py`); consider one `irp` module for session roles (decision 7) at the next cleanup pass.

## 2026-12-15 — Session roles in one module (`irp.sessions`)
**Step:** cleanup after phase 1 (`chore/sessions`)
**What I did:** Merged `feat/tuning` into `main` (0c4fe03). Then moved the session roles of decision 7 (source / development / final per monkey = Methodology v5 Table 4) into `src/irp/sessions.py` with helpers `source`, `development`, `final`, `role`, `date_of`, `monkey_of`, `days_since_source` and `check_not_final` (raises before a final session is loaded). Replaced the hard-coded lists and dates in `scripts/run_audit.py` (`TABLE4`, `table4_role`), `scripts/run_tuning.py` (`SOURCE`, `DEVELOPMENT`, `SOURCE_DATE`, `days_between`, date guard), `scripts/checks/plot_trajectories.py` (session name; now also guarded) and `scripts/checks/check_onset.py` (the two source sessions). `tests/test_sessions.py`: 15 tests (counts, chronological and disjoint roles, role lookup, days since source, guard, lists returned as copies). README run commands and module list updated.
**Why:** Open question from the phase-1 entry: the split was written in three places; one source of truth (CLAUDE.md "Cleanup pass", rule 1) means a change to the split can never leave a script behind, and the final-session guard is now the same everywhere.
**What I found:** Re-ran `run_tuning.py --r2-min 0.10`, `run_audit.py` and `checks/plot_trajectories.py`: all 12 outputs (`results/tuning/` 6 files, `results/audit/` 5 files, `results/trajectory_check/` 1 figure) **byte-identical** to before; `docs/figures/` copies unchanged. `check_onset.py` examples are the same two names (checked directly, not re-run). Tests: 55 pass; ruff clean. While refactoring, a local variable named `sessions` in `run_tuning.py` would have shadowed the new module; renamed to `loaded`.
**Decision:** `irp.sessions` is the only place session roles live; scripts import it (recorded in CLAUDE.md decision 7). The notebook keeps its one literal session name (viewer only).
**Evidence:** commit "sessions: one module for session roles (decision 7)"; `src/irp/sessions.py`; `tests/test_sessions.py`
**Thesis section affected:** none (implementation only)
**Open questions:** none.

## 2026-12-15 — Gate N rule v1 (written before any reliability was computed) — APPROVED
**Step:** plan update phase 2 (`feat/coverage`)
**What I did:** Wrote `src/irp/coverage.py` (`matched_sets`, `calib_subspace`, `coverage`, `coverage_difference`) + `tests/test_coverage.py`; added balanced `n_per_dir` to `irp.trajectories.split_half_indices/split_half_means`. Before computing any coverage difference or reliability, fixed the rule below. The only real-data number computed so far is the variance captured by the calibration PCA (for choosing k), from full-session means — no split halves, no D values.
**Why:** Gate N decides whether the paper leads with the neural question. Fixing the rule (including k) before looking at reliability prevents choosing settings that make the gate pass.
**Rule (Gate N):**
1. **Data:** Chewie development sessions 09-28, 09-29, 09-30, 10-06, 10-07 (`irp.sessions`), all kept trials (no calibration/test split: this is a neural analysis), √counts, window −300…+700 ms (20 bins), 92 channels.
2. **Balanced halves:** per session n = ⌊(smallest trials per direction) / 2⌋ per direction per half → 11, 11, 11, 11, 8; `split_half_means(n_per_dir=n)` with seeds 0–99 (100 random split-halves).
3. **k (fixed now):** smallest k ∈ {2, 4, 6, 8} whose calibration PCA captures ≥ 70% of the centred calibration-trajectory variance (median over 8 omitted directions × 2 sets × 5 sessions, full-session balanced means). Found: k = 2 → 50%, 4 → 66%, **6 → 75%**, 8 → 79% (per session at k = 6: 75, 74, 75, 78, 72%). **k = 6.** Other k are reported as sensitivity only, never used for the decision.
4. **Per split:** in each half h, D_h(d) = coverage(A) − coverage(B) for d = 0…7 (`coverage_difference`). ρ = Spearman correlation of D_1 and D_2 over the 8 directions; a = share of directions where sign(D_1) = sign(D_2) (D = 0 counts as disagreement). A NaN coverage drops that direction from both halves and is reported.
5. **Session passes** if median ρ over the 100 splits ≥ **0.5** AND median a ≥ **0.75** (≥ 6 of 8 directions).
6. **Gate N PASSES** if at least **4 of 5** development sessions pass. Otherwise FAIL → fallback: skip phase 3, continue with `calib.py`; the paper stays decoder-led.
7. Order: Chewie 09-28 first (as a pilot of the code), then all 5; the 09-28 result does not change the rule. A chance reference (D of half 2 shuffled across directions) is reported but is not part of the rule.
8. Results for other k (2, 4, 8) are a sensitivity check only and **cannot change a FAIL into a PASS**.
9. If Gate N fails, **one** diagnostic check is allowed (e.g. trial counts or smoothing); any change to the rule is logged as a new dated version (v2, …) and **both** results are reported.
**Decision:** approved by Wasif on 2026-12-15 as written (k = 6; median ρ ≥ 0.5, not raised to 0.6; median sign agreement ≥ 0.75; ≥ 4 of 5 sessions; points 8–9 added at approval). Committed before any split-half coverage or reliability was computed.
**Evidence:** `src/irp/coverage.py`; `tests/test_coverage.py`; this entry
**Thesis section affected:** Methodology (neural analysis A, Gate N)
**Open questions:** Spearman over only 8 directions is coarse (one swap changes ρ a lot); the 100 splits and the 4-of-5 rule are meant to absorb this.

## 2026-12-15 — Coverage pilot and Gate N (rule v1): **FAIL** (3 of 5 sessions)
**Step:** plan update phase 2 (`feat/coverage`)
**What I did:** `scripts/run_coverage_pilot.py` applies Gate N rule v1 (committed c1803f1 before any reliability; constants in `irp.coverage.GATE_N`, reliability per split in `coverage.split_half_reliability`, session test in `coverage.gate_n_session_passes`, + tests). Ran Chewie 09-28 first (code pilot, nothing written), then all 5 development sessions: 100 balanced split-halves each (11 trials per direction per half; 10-07: 8), D(d) = coverage(A) − coverage(B) for the 8 omitted directions in each half, k = 6 decides; k = 2, 4, 8 sensitivity; chance = half-2 D shuffled across directions.
**Why:** Gate N checks whether the coverage comparison between two matched calibration sets is reproducible within a day before it is used on final sessions and in the paper.
**What I found:**
- No flagged (NaN) coverages in any session or split. Chance reference behaves as expected (median ρ −0.10 to +0.05, sign agreement 0.50).
- **Decision setting k = 6** (median ρ [25–75%], median sign agreement, pass):

  | Session | trials/dir/half | ρ | sign agreement | passes |
  |---|---|---|---|---|
  | 09-28 | 11 | 0.50 [0.26–0.65] | 0.625 | no (sign) |
  | 09-29 | 11 | 0.81 [0.74–0.88] | 0.750 | yes |
  | 09-30 | 11 | 0.69 [0.57–0.81] | 0.750 | yes |
  | 10-06 | 11 | 0.57 [0.40–0.71] | 0.625 | no (sign) |
  | 10-07 | 8 | 0.83 [0.78–0.91] | 0.875 | yes |

  **3 of 5 sessions pass (need 4) → Gate N FAIL.** Both failures miss the sign criterion by one direction (5/8 instead of 6/8); all five ρ medians are ≥ 0.5 and far above chance.
- **Sensitivity (cannot change the FAIL, rule point 8):** k = 2: 5 of 5 pass (ρ 0.71–0.86, sign 0.75–0.875); k = 4: 2 of 5 (09-30, 10-07); k = 8: 3 of 5 (09-28, 09-29, 10-07; 09-30 and 10-06 fail on sign 0.625).
- **Why it fails (figure):** directions with a clear D lie on the diagonal in both halves (the ranking replicates), but in 09-28 and 10-06 several omitted directions have D ≈ 0 (sets A and B cover them about equally), so their sign flips from split to split. The sign criterion counts these near-ties as failures.
**Decision:** Gate N v1 = **FAIL**; no `gate-N` tag. Per rule point 9, Wasif may allow **one** diagnostic check (logged as rule v2, both results reported); otherwise the fallback applies: skip phase 3 and continue with `calib.py` (paper decoder-led; A, B, C as supporting results). Decision pending (Wasif).
**Evidence:** commit "coverage: add Gate N pilot (rule v1: FAIL, 3 of 5)"; `scripts/run_coverage_pilot.py` → `results/coverage_pilot/{D_values,D_full,splits,session_summary}.csv`, `gate_n.txt`; figures `docs/figures/coverage_D_half1_vs_half2.png`, `docs/figures/coverage_reliability_per_session.png`

![D half 1 vs half 2](figures/coverage_D_half1_vs_half2.png)
![Reliability per session](figures/coverage_reliability_per_session.png)

**Thesis section affected:** Methodology (analysis A, Gate N); Results (Gate N outcome, reported as fail under v1 whatever follows)
**Open questions:**
- Fallback now, or one diagnostic check (rule point 9)? A natural candidate, given the figure: judge sign agreement only on directions whose full-session |D| is clearly non-zero (near-ties have no meaningful sign). This would be rule v2 and reported alongside v1.
- D pattern per direction differs between sessions (e.g. 90° near 0 on 09-28/09-29 but positive later); relevant for phase 3 only if continued.

## 2026-12-15 — Gate N rule v2 (the one diagnostic check allowed by v1 point 9) — APPROVED, written before running
**Step:** plan update phase 2 (`feat/coverage`)
**What I did:** Wrote rule v2 after the v1 FAIL (entry above, unchanged) and before computing anything under v2. Code: optional `smooth_sd_bins` in `irp.trajectories.window_rates` (also passed through `direction_means` and `split_half_means`; default `None` = no smoothing, unchanged behaviour); `irp.coverage.GATE_N_V2`; `scripts/run_coverage_pilot.py --rule v2` → `results/coverage_pilot_v2/`. Re-ran v1 with the new code: all v1 CSVs and `gate_n.txt` byte-identical (figures differ only in the new "v1" label in the title).
**Why:** Wasif chose the one diagnostic check allowed by v1 point 9. Smoothing was chosen, **not** excluding near-tie directions: that exclusion would change the test after seeing which directions failed. Smoothing is a standard preprocessing step for trajectory analyses (Ma et al. 2023 / dataset README use a Gaussian with SD 100 ms) and does not depend on which directions or sessions failed.
**Rule v2 = rule v1 with one change:**
- **Smoothing:** Gaussian smoothing along time, SD **100 ms = 2 bins** (`scipy.ndimage.gaussian_filter1d`, mode "reflect", truncate 4 SD), applied to the binned **√counts over all 23 bins including the 3 history bins**, then the history bins are dropped (20 window bins remain). Coverage analysis only; the decoder is not affected.
- **Unchanged from v1:** Chewie development sessions 09-28, 09-29, 09-30, 10-06, 10-07; all kept trials; balanced halves with 11, 11, 11, 11, 8 trials per direction per half; split seeds 0–99; chance reference with the same seed; **k = 6** (not re-chosen); session passes if median ρ ≥ **0.5** AND median sign agreement ≥ **0.75**; Gate N passes if ≥ **4 of 5** sessions pass; other k (2, 4, 8) are sensitivity only and cannot turn a FAIL into a PASS; NaN handling as in v1.
- **If v2 fails, the fallback is taken with no further checks:** skip phase 3, continue with `calib.py`; the paper stays decoder-led.
- **Reporting:** v1 (FAIL, 3 of 5) and v2 are both reported, whatever v2 gives.
**Decision:** approved by Wasif on 2026-12-15; committed before running v2.
**Evidence:** `src/irp/trajectories.py` (`smooth_sd_bins`), `src/irp/coverage.py` (`GATE_N_V2`), tests; this entry
**Thesis section affected:** Methodology (analysis A, Gate N v1 → v2)
**Open questions:** none until v2 has run.

## 2026-12-15 — Gate N rule v2 result: **FAIL** (3 of 5) → fallback
**Step:** plan update phase 2 (`feat/coverage`)
**What I did:** Ran `scripts/run_coverage_pilot.py --rule v2` (rule v2 committed 573db5d before running) on the 5 Chewie development sessions → `results/coverage_pilot_v2/`.
**Why:** The one diagnostic check allowed after the v1 FAIL (v1 point 9).
**What I found:** No flagged (NaN) coverages; chance reference as before (median ρ −0.08 to +0.02, sign agreement 0.50).

| Session | v1 ρ | v1 sign | v1 | v2 ρ [25–75%] | v2 sign | v2 |
|---|---|---|---|---|---|---|
| 09-28 | 0.50 | 0.625 | fail | 0.43 [0.21–0.62] | 0.625 | fail (ρ and sign) |
| 09-29 | 0.81 | 0.750 | pass | 0.83 [0.76–0.88] | 0.875 | pass |
| 09-30 | 0.69 | 0.750 | pass | 0.58 [0.45–0.74] | 0.750 | pass |
| 10-06 | 0.57 | 0.625 | fail | 0.55 [0.40–0.71] | 0.625 | fail (sign) |
| 10-07 | 0.83 | 0.875 | pass | 0.83 [0.73–0.90] | 0.750 | pass |
| **Gate N** | | | **FAIL 3/5** | | | **FAIL 3/5** |

- Smoothing did not change which sessions pass; it lowered ρ in 09-28 (0.50 → 0.43) and 09-30 (0.69 → 0.58), raised it slightly in 09-29.
- Sensitivity (cannot change the FAIL): v2 k = 2: 3 of 5; k = 4: 3 of 5; k = 8: 3 of 5 (09-29, 10-06, 10-07). Note: under v1, k = 2 passed 5 of 5; under v2 it does not — so the v1 k = 2 result was not robust either.
- Summary: the coverage comparison is clearly above chance in every session (ρ 0.43–0.83 vs ≈ 0), but not reliable enough within a day, by the pre-set standard, in 2 of 5 sessions.
**Decision:** Gate N **FAILS** under v1 and v2. As fixed in rule v2 before running: **fallback, no further checks.** Phase 3 (coverage on final sessions) is skipped; next step is `calib.py` (build order plan 11); the paper stays decoder-led, with tuning drift (B) and coverage (A, reported with both gate results) as supporting results; potent/null (C) stays in `drift.py` as planned. No `gate-N` tag.
**Evidence:** commit "coverage: Gate N rule v2 result (FAIL, 3 of 5) -> fallback"; `results/coverage_pilot_v2/{D_values,D_full,splits,session_summary}.csv`, `gate_n.txt`; figures `docs/figures/coverage_D_half1_vs_half2_v2.png`, `docs/figures/coverage_reliability_per_session_v2.png`

![Reliability per session, v2](figures/coverage_reliability_per_session_v2.png)
![D half 1 vs half 2, v2](figures/coverage_D_half1_vs_half2_v2.png)

**Thesis section affected:** Methodology (Gate N v1 and v2, fallback); Results (negative result for analysis A, reported honestly); Discussion (why within-day coverage differences are fragile: several near-tie directions)
**Open questions:**
- Inform the mentor: Gate N failed (v1 and v2) → fallback to the decoder-led paper.
- Merge `feat/coverage` into `main` (code and negative result are kept).

## 2026-12-15 — Order corrected after the Gate N fallback: B4 before `score.py`
**Step:** planning (after phase 2)
**What I did:** Merged `feat/coverage` into `main` (f3882c4) and pushed. Corrected the build order in `CLAUDE.md` (plan section + build-order table + current status), `docs/plan_update_2026-12-15.md` (new "Current order" table; old phase table kept and marked superseded; open question 4 closed) and the README status line.
**Why:** With Gate N failed, the paper is decoder-led again, and `score.py` ("matches simulation") depends on the harm formula from B4. Doing B4 after the paper (the plan-update order) would leave the score without its derivation and check.
**What I found:** no new results (planning only).
**Decision:** New order: **B4 (maths + `simulate.py`, Gate A) → `calib.py` → `model.py` → `adapters.py` → `score.py` → `drift.py` (incl. potent/null, analysis C) → `restrict.py`**, then pilot/freeze (Gate B), Cycle-GAN (Gate C), experiments. `drift.py` moves before `restrict.py`. **Now = B4** on `feat/simulation`.
**Evidence:** commit "docs: B4 before score.py after Gate N fallback; Now = B4"; `CLAUDE.md`; `docs/plan_update_2026-12-15.md`
**Thesis section affected:** Implementation plan / timeline (Methodology v5 order restored, with C added to `drift.py`)
**Open questions:**
- Inform the mentor (Gate N failed; paper decoder-led; B4 first) and the supervisor (decision 7 grid change).
- NER 2027 timeline (15 March) with B4 first: check after Gate A.

## 2026-12-15 — Maths note v2: Gate A decisions and Proposition 3 derivation
**Step:** B4.1 (`feat/simulation`; explanation and derivation, no code)
**What I did:** Read the harm estimate and Propositions 1–4 in Methodology v5 and wrote `docs/maths_note.md` (v1: plain-words formula, symbols, `simulate.py` spec, Gate A proposal, issues). After my decisions on v1, rewrote it as v2: decisions applied, and Proposition 3 derived for the trajectory-means surrogate in the diagonal case (§5), giving the **fixed formula that check A4 compares against** (§5.4). Committed before any simulation code.
**Why:** Gate A must test a formula written down *before* the simulation runs, otherwise the check could be bent to fit the result. v5's $v_j$ had no ridge factor and $n$ in $H_C$ was ambiguous.
**What I found:**
- Fitted update (surrogate, ridge $\lambda_0'$): mean $\mu_j=\rho_j b_j-\kappa_j$ with $D_j=\bar\lambda_j+s_j+\lambda_0'$, $\rho_j=\bar\lambda_j/D_j$, $\kappa_j=s_j/D_j$, $s_j=\sigma_j^2/r$.
- **New:** the fit is **not** zero-mean noise around $\rho_j b_j$ (v5): noisy calibration means cause a systematic shrink $\kappa_j$ (errors-in-variables), which depends on trials **per direction** $r$ only.
- $v_j$ carries the ridge factor $\bar\lambda_j/D_j^2$ plus a noise-on-noise term $\propto s_j^2/D_j^2$; leading part → 0 as $\bar\lambda_j\to0$.
- Fixed formula: $\mathbb E\,\Delta^{(2)}_O\approx\sum_j c_j[v_j-\rho_j(2-\rho_j)b_j^2+2(1-\rho_j)b_j\kappa_j+\kappa_j^2]$, $c_j=w_jq_j$. With $\kappa_j=0$ it is v5's eq:decomp.
- **$n$ in $H_C$:** precision along $\bar u_j$ ≈ $T\cdot r|C|\cdot\bar\lambda_j/\sigma_j^2$ → **total** trials is right (my v1 suggestion "per direction" was wrong). Caveats: $\kappa_j$ depends on $r$ only; one $\tau$ for all components; empirical $\hat\lambda_j$ inflated by $s_j$.
- **New:** a pattern present only as calibration noise ($\bar\lambda_j=0$, $s_j>0$) is still fitted and can harm; "no contribution" needs $\bar\lambda_j=s_j=0$.
**Decision (Wasif, 2026-12-15):**
1. Gate A A1–A6 approved with changes: A3 by 95% CIs over seeds (harm: CI excludes 0 in weak-excitation/high-decoder-use cells; ≈ 0: CI includes 0 in zero-excitation or zero-decoder-use cells); A4 pass/fail only on diagonal cases (Spearman ≥ 0.9, slope 0.8–1.25) against the fixed §5.4 formula, non-diagonal descriptive; A5 AUROC ≥ 0.7; A6 descriptive.
2. $n$ in $H_C$ = total calibration trials $r|C|$ (confirmed by derivation).
3. $Q_O$ = uncentred second moment of source patterns over all trials and bins of the omitted directions.
4. MMD re-check moves to the `adapters.py` step (noted in `CLAUDE.md`).
**Evidence:** commit "docs: maths note v2 — Gate A decisions, Prop. 3 derivation (fixed A4 formula)"; `docs/maths_note.md`
**Thesis section affected:** Methodology (harm estimate, Propositions 2–3, simulation study, Gate A); Appendix (derivation)
**Open questions:**
- A3 "zero excitation": (a) $\bar\lambda_j=s_j=0$ for A3, with noise-only cells judged under A4? (proposed: yes)
- Values of $\epsilon$, $\epsilon_w$ (proposal $10^{-8}V_S$).
- Component-specific $\tau_j$ (caveat 2) — revisit in `score.py`.

## 2026-12-15 — Gate A design fixed before running (R as on real data)
**Step:** B4.2 (`feat/simulation`)
**What I did:** Recorded the decisions on maths note v2 and wrote the exact Gate A design into `docs/maths_note.md` §3 (cells, seeds, CI and slope definitions, parameter ranges), committed **before** writing `simulate.py`.
**Why:** The test must be fixed before its result is seen (as for Gate N).
**What I found:** Design point from the derivation: in A3, "zero decoder use" gives ≈ 0 only if the patterns the decoder *does* read are noise-free (term $q_j\sum_i w_i\mathcal V_{ij}$); so A3's read background is noise-free, and "zero use with noisy read patterns" is reported descriptively.
**Decision (Wasif, 2026-12-15):**
1. A3 zero-excitation = fully absent ($\bar\lambda=0$, $s=0$); noise-only ($\bar\lambda=0$, $s>0$) is its own cell, judged under A4 / descriptively.
2. $\epsilon=\epsilon_w=10^{-8}V_S$ (note: $\epsilon_w$ sits in $R_{\mathrm{MA}}$ next to a pattern-space norm — revisit units in `score.py`).
3. $R$ is always computed as on real data: $H_C$ from measured noisy calibration means ($\hat\lambda_j$); $Q_O$, $V_S$ from simulated source trials; one fixed $\tau$. Noise-corrected $R$ ($\hat\lambda_j-\hat s_j$) descriptive only; adoption in `score.py` decided later.
**Evidence:** commit "docs: fix Gate A design before running (R from noisy calibration means)"; `docs/maths_note.md` §3, §6
**Thesis section affected:** Methodology (simulation study, Gate A)
**Open questions:** none before running.

## 2026-12-15 — Gate A run (rule as fixed in ea2fc52): **FAIL** on A2 and A3 wording; A1, A4, A5 pass
**Step:** B4.3 (`feat/simulation`)
**What I did:** Wrote `src/irp/simulate.py` (pattern-space simulator, closed-form surrogate fit, harm $\Delta^{(2)}_O$, real-data $R$, fixed formula of maths note §5.4) with `tests/test_simulate.py` (16 tests), and `scripts/run_gate_a.py`; committed the code (98def8f) before running; ran Gate A once (≈ 18 s). A re-run after cosmetic figure fixes gave byte-identical CSVs.
**Why:** Gate A: does the harm formula hold where theory says it should, and does $R$ (computed as on real data) flag harmful fits?
**What I found:**

| Check | Result | Numbers |
|---|---|---|
| A1 Prop. 1 | **PASS** | null-space dim 4 (expected 4); data term unchanged (max rel. change 0.0); $WBP_{\mathcal N}z$ exact (4e-16); omitted change not zero (median 93.5) |
| A2 Prop. 2 | **FAIL** (monotone clause) | rel. gap 0.40, 0.055, 0.0053, 3.6e-4, 1.7e-5, **1.9e-5**, 7.2e-6 (ratio 1 → 1e-6). Final gap ≪ 1e-3, but not strictly decreasing: the gap is a signed cross-term ∝ $\sqrt{\text{ratio}}$ (from $H_C^{1/2}$ and the sampled $Q_O$'s off-diagonals) that changes sign near 1e-5 |
| A3 harm where predicted | **FAIL** (2 of 24 "≈ 0" cells) | weak + read: Δ²_O 0.115–0.668, all 8 CIs exclude 0 ✓. 22 of 24 absent / not-read cells exactly 0; "weak, not read" at r = 6 (|C| = 2 and 4): mean **4e-32** (floating-point rounding), CI a sliver above 0 |
| A4 formula | **PASS** | 80 diagonal cells: Spearman **0.993**, slope **0.955** (|C|=2: 0.99 / 0.97; |C|=4: 1.00 / 0.95). Descriptive: general W 0.99 / 0.97; AR(1) noise 0.98 / 0.95; tuned non-diagonal 0.86 / 1.06 |
| A5 score | **PASS** | AUROC(R) **0.804** (1000 fits, 88% harmful). Descriptive: noise-corrected R 0.800; τ×0.1 0.803; τ×10 0.811; update size 0.695; omitted change without support weighting 0.704. By arrangement: adjacent2 0.75, adjacent4 0.67, opposite2 0.78, spread4 0.79 |
| A6 Prop. 4 | descriptive | AUROC between b = ±0.3 falls from 1.00 (power 1) to 0.58 (power 1e-4); at power 1e-4 accepting $A_0$ gives Δ²_O +0.455 (b = +0.3) vs −0.016 (b = −0.3) — same evidence, opposite consequences |

- Further observations: in A3 the formula **over-predicts** weak-pattern harm, most at |C| = 2 and large r (r = 6: 0.20 predicted vs 0.11 simulated); noise-only patterns cause large harm (0.25–0.84; the fit deletes the pattern), as derived; the "zero use with noisy read patterns" cells match the formula (e.g. 0.071 vs 0.055).
**Decision:** Under the rule as written, **Gate A FAILS** (A2, A3). Both failures come from the wording of the pass criteria (strict monotonicity of an absolute signed gap; "CI includes 0" applied to exact zeros with rounding residue), not from the maths — but the rule is not changed here. Waiting for Wasif's decision on a dated rule v2 (both results to be reported). No `gate-A` tag.
**Evidence:** commits ea2fc52 (design), 98def8f (code, before running); `results/gate_a/{a1,a2,a3,a4_cells,a4_extras,a5_fits,a6}.csv`, `gate_a.txt`; figures below.

![A2](figures/gate_a_A2_convergence.png)
![A3](figures/gate_a_A3_cells.png)
![A4](figures/gate_a_A4_formula.png)
![A5](figures/gate_a_A5_roc.png)
![A6](figures/gate_a_A6_identifiability.png)

**Thesis section affected:** Methodology (simulation study); Results (Gate A); Appendix (Prop. 3 check)
**Open questions:**
- Rule v2 for A2 / A3 (see proposal to Wasif).
- A3 over-prediction at small N: second-order ($d/N$) terms? Worth a note before `score.py`.
- A5 population is 88% harmful: AUROC holds, but report class balance.

## 2026-12-15 — Gate A rule v2 (specification fix; v1 and its FAIL unchanged)
**Step:** B4.4 (`feat/simulation`)
**What I did:** Wrote rule v2 for A2 and A3 before re-scoring. Rule v1 (maths note §3, commit ea2fc52) and its FAIL (3e8c1c0) stay as recorded.
**Why:** v2 corrects a **specification oversight**, not what is tested: v1 had (1) no tolerance for floating-point zeros in A3's "CI includes 0" test (exact-zero cells end up at ~1e-32), and (2) a strict-monotonicity clause in A2 that cannot hold for a gap that is a signed cross-term crossing zero near the limit. The simulations, code and CSVs stay the same; only the scoring of A2 and A3 changes.
**Decision (Wasif, 2026-12-15) — rule v2:**
- **A2 v2:** pass if the absolute relative gap $|R-R_{\lim}|/R_{\lim}$ at the smallest ratio (1e-6) is < 1e-3 **and** at least 100× smaller than at ratio 1.
- **A3 v2:** harm cells unchanged (mean > 0, CI excludes 0). An "≈ 0" cell passes if its 95% CI includes 0 **or** $|\text{mean}| < 10^{-12}\times$ the smallest harm-cell mean.
- A1, A4, A5 unchanged; A6 descriptive. Gate A passes if A1–A5 pass. Both v1 and v2 results are reported.
**Evidence:** this entry (committed before re-scoring); scoring in `scripts/run_gate_a.py --rescore v2` (reads the v1 CSVs, no new simulation)
**Thesis section affected:** Methodology (Gate A, rule versions)
**Open questions:** none.

## 2026-12-15 — Gate A rule v2 result: **PASS** → tag `gate-A`
**Step:** B4.5 (`feat/simulation`)
**What I did:** Ran `scripts/run_gate_a.py --rescore v2` on the saved v1 outputs (no new simulation) → `results/gate_a/gate_a_v2.txt`.
**What I found:**

| Check | v1 | v2 | Numbers |
|---|---|---|---|
| A1 | PASS | PASS (unchanged) | data term unchanged (0.0), $WBP_{\mathcal N}z$ exact (4e-16) |
| A2 | FAIL | **PASS** | abs. gap at 1e-6 = 7.2e-6 (< 1e-3); drop from ratio 1 = 5.6e4× (≥ 100×) |
| A3 | FAIL | **PASS** | harm cells 8 of 8 CIs exclude 0; ≈ 0 cells 24 of 24 (tolerance 1.1e-13; largest |mean| 5.3e-32) |
| A4 | PASS | PASS (unchanged) | Spearman 0.993, slope 0.955 |
| A5 | PASS | PASS (unchanged) | AUROC 0.804 |
| **Gate A** | **FAIL** | **PASS** | |

**For the thesis (limitations and findings to report with Gate A):**
- A4 is looser in the **realistic (non-diagonal) system**: Spearman 0.86, slope 1.06 (descriptive; the formula is derived for the diagonal case).
- The formula **over-predicts** harm by up to **~1.8×** for very weak patterns with **2 calibrated directions** (A3, r = 6: 0.20 predicted vs 0.11 simulated) — likely second-order ($d/N$) terms the first-order derivation drops.
- A5's AUROC 0.80 is on a population with **88% harmful fits**; report the class balance with it.
- **Noise-only patterns** (present in calibration only as noise) cause **large harm** (Δ²_O 0.25–0.84): the fit deletes them.
**Decision:** Gate A **PASSES under rule v2** (FAILS under v1; both reported). Tag `gate-A`. B4 finishes with `docs/explained/02_simulation.md` and the cleanup pass.
**Evidence:** commit "simulate: Gate A rule v2 re-score -> PASS"; `results/gate_a/gate_a.txt` (v1), `gate_a_v2.txt` (v2); figures as in the v1 entry
**Thesis section affected:** Methodology (Gate A v1/v2); Results (simulation); Discussion (limits of the first-order formula)
**Open questions:** second-order correction for small N — revisit if `score.py` needs calibrated magnitudes, not just ranking.

## 2026-12-15 — End of B4: explainer, cleanup, merge
**Step:** B4 close (`feat/simulation` → `main`)
**What I did:** Wrote `docs/explained/02_simulation.md`. Cleanup pass: no duplicated logic (the Gate A script imports everything from `irp.simulate`; only plotting/statistics helpers `slope0`, `ci` live in the script); the Gate A re-run after figure fixes gave byte-identical CSVs and `gate_a.txt`; `ruff check .` clean; README (status B4 done, run commands for `run_coverage_pilot.py` and `run_gate_a.py`, module list) and `CLAUDE.md` status updated; `pytest` 92 passed.
**Why:** End-of-phase routine (CLAUDE.md cleanup pass).
**What I found:** no differences from the logged numbers.
**Decision:** Merge `feat/simulation` into `main`; push `main`, `feat/simulation` and tag `gate-A`. Next: `calib.py`.
**Evidence:** merge commit on `main`; `docs/explained/02_simulation.md`
**Thesis section affected:** —
**Open questions:**
- `simulate.arrangement` (decision-7 arrangements) should be replaced by, or import from, `calib.py` when that exists, so the arrangements live in one place.
- `auroc` lives in `irp.simulate` for now; move it to `score.py` when that is built.

## 2026-12-15 — Docs brought up to date: explainer for the neural analyses
**Step:** docs (`docs/neural-explained`), before `calib.py`
**What I did:** Wrote `docs/explained/03_neural_analyses.md` (10-section style of 01/02) covering phases 0–2: trajectories (PC1–PC2 figure; the 270° viewing-angle point, 0.52 → 0.77), tuning drift B (cut-off R² ≥ 0.10; median |ΔPD| ≈ 12° at 1–3 days → ≈ 21° at 9–10 days vs 7.2° within-day noise; 134 pairs; "electrode-level", not "neuron"), and coverage A with Gate N (v1 and v2 both FAIL 3 of 5; fallback; why the near-tie exclusion was rejected). `CLAUDE.md`: explainer list now 01–03, next 04_core_pipeline / 05_experiments; removed the outdated "(on feat/coverage, not merged yet)". `README.md`: status row "Neural analyses (phases 0–2)" = Done; Documentation lists all three explainers.
**Why:** The neural analyses (phases 0–2) had no plain-language explainer; docs should be complete before B5 starts.
**What I found:** no new results; numbers copied from the entries "Shared helper `irp.trajectories`", "Tuning drift", "Coverage pilot and Gate N (rule v1)" and "Gate N rule v2 result"; cited commits checked to exist.
**Decision:** —
**Evidence:** commit "docs: explainer 03 for the neural analyses; README/CLAUDE.md doc lists"; `docs/explained/03_neural_analyses.md`
**Thesis section affected:** Methodology / Results (neural analyses) — draft paragraph in the explainer
**Open questions:** none new.

## 2026-12-17 — Calibration subsets drawn and frozen (`calib.py`)
**Step:** plan 11 (`feat/calib`)
**What I did:**
- Rule first (own commit a9bc258): CLAUDE.md now allows drawing calibration-subset indices from trial metadata (labels, trial order, behaviour-based trial selection) before `FROZEN.md`; neural data and outcomes of final sessions stay untouched until then.
- `irp.data.select_trials`: steps 1–5 of `load_session` (behaviour only: trial table, `tgtID`, go cue, cursor, timing); `load_session` calls it and only then reads `spike_counts`. Test: with `xds/spike_counts` deleted from a fake file, `select_trials` still works and `load_session` fails.
- `src/irp/calib.py` (arrangements moved here from `simulate.py`, which imports them), `scripts/make_calib_subsets.py`, `tests/test_calib.py` (16 tests). Code committed (eef596f) before the one-time draw.
**Why:** Decision 7 grid; subsets fixed once and reused, so every method is compared on the same trials and the subsets cannot be chosen after seeing results.
**What I found / design (approved by Wasif 2026-12-17):**
- **Rotations:** all distinct direction sets: adjacent2 8, opposite2 4, adjacent4 8, spread4 2, all8 1 = **23 sets** (every direction calibrated equally often within each arrangement).
- **Seed scheme:** per (session, seed k ∈ {0, 1, 2}) one shuffle of each direction's calibration-pool trials with `default_rng(SeedSequence([crc32(key), k]))`, key = session name if it contains the monkey, else "monkey/session"; first r trials taken → nested 1 ⊂ 2 ⊂ 4 ⊂ 6 and **paired across arrangements and rotations** (with seed k a direction has the same trials whenever it is calibrated).
- **Counts:** 276 per session (per budget r: 2 directions 36, 4 directions 30, 8 directions 3); **5,796 rows** = Chewie 3,036 (development 1,380, final 1,656) + Mihili 2,760 (final). Per cell: 756 (×2), 630 (×4), 63 (×8) for each r.
- **Pool check:** every direction of every target session has ≥ 6 calibration-pool trials (audit: Chewie min 9–13, Mihili 6–11). **Mihili 02-11 at 45° has exactly 6**, so at r = 6 all three seeds use the same 6 trials for that direction (positions 15, 22, 30, 32, 47, 57); smaller r still differ in order (at r = 1, seeds 0 and 1 happen to share trial 30, a 1-in-6 chance).
- **Checks on the frozen file:** loads with the SHA-256 check; 0 subsets use a trial outside the calibration pool; sizes = r × n_dirs everywhere; re-running the script raises `FileExistsError`.
- **Loader split unchanged behaviour (without reading final-session spikes):** `select_trials` reproduces all 40 trial/drop/label columns of `results/audit/audit.csv` in all 23 sessions (0 mismatches); old vs new `load_session` give identical arrays, info and channels on the 7 non-final sessions. The full `run_audit.py` was **not** re-run, because it computes `mean_rate_hz` from spikes of the final sessions (now off-limits until `FROZEN.md`).
- Gate A outputs (v1 and v2) byte-identical after moving the arrangements; `simulate.py` tests pass.
**Freeze record** (results/ is git-ignored):
- `results/calib_subsets/subsets.csv` SHA-256 **`704f9e7987e77239b29a155e8af79a5be0de5be58a54132a8b42d1b0cbf3cae0`**, 5,796 rows; columns monkey, session, role, cell, r, n_dirs, arrangement, rotation, seed, calibrated, omitted, trial_pos (position in the loaded Session), trial_id (original file trial index); lists space-separated; directions 0–7 (0 = 0°, CCW).
- `config.json`: code_commit eef596f (clean), trials_per_dir [1, 2, 4, 6], arrangements + distinct rotations, seeds [0, 1, 2], seed scheme, pool = first ⌊n_kept/2⌋ kept trials, trial selection = `select_trials`, 21 sessions × 276.
- Read back only with `irp.calib.load_subsets` (verifies the SHA-256).
**Evidence:** commits a9bc258 (rule), eef596f (code), this entry's commit; `scripts/make_calib_subsets.py`; `results/calib_subsets/`
**Thesis section affected:** Methodology (calibration conditions: grid, arrangements, rotations, paired seeds; final-session rule)
**Open questions:**
- Audit `mean_rate_hz` for final sessions can only be re-checked after `FROZEN.md` (values from B3 stand).
- Cycle-GAN (Gate C) may need a pre-specified sub-sample of the 5,796 subsets if fits are slow; decide then, from this file.

## 2026-12-19 — ΔPD audit: decision rule (written before computing)
**Step:** extra analysis, retrospective check (`feat/pd-shift-audit`), rule only
**What I did:** Wrote down the decision rule for the audit of the mean signed ΔPD = +6.8° (entry "Tuning drift": Chewie, 5 development sessions vs source, well-tuned pairs R² ≥ 0.10 in both sessions, 134 pairs). Committed before any new number is computed.
**Why:** +6.8° has already been seen, so this is a **retrospective check**, not a blind test. Fixing the rule first stops it from being bent to fit the result.
**Data:** Chewie source 2016-09-27 + the 5 development sessions only (`irp.sessions`); no final or Mihili session is read.
**Rule (no changes after seeing results).** Verdicts:
- **"Shared rotation (real)"** if all of: (S1) the pooled mean signed ΔPD 95% CI excludes 0; (S2) at least 4 of 5 sessions have a mean signed ΔPD of the same sign as the pooled mean; (S3) the within-day controls (step 3) have CIs that include 0; (S4) reach angles (step 4) do **not** rotate by a similar amount.
- **"Behavioural"** if reach angles rotate in the same direction as ΔPD by a similar amount.
- **"Not different from noise"** if the pooled CI includes 0, **or** the within-day controls show a similar shift.
- Order: "Behavioural" is checked first, then "Not different from noise", then "Shared rotation (real)". If none applies (e.g. CI excludes 0 but only 3 of 5 signs agree), the verdict is **"Inconclusive"**, and the failed criteria are named.
**Operational definitions (fixed now, needed to apply the words above):**
- Angles: ΔPD = PD(dev) − PD(source), wrapped to [−180°, 180°), positive = counter-clockwise in the target frame (`irp.tuning.pd_difference`).
- Per-session CI: percentile bootstrap, resample electrodes within the session, B = 10,000, seed 0.
- Pooled estimate = **mean of the 5 session means** (the session is the unit); the electrode-pooled mean is reported too. Pooled CI: two-stage bootstrap (resample sessions with replacement, then electrodes within each drawn session), B = 10,000, seed 0.
- "Similar amount / similar shift": same sign as the pooled ΔPD **and** magnitude ≥ 50% of |pooled ΔPD|.
- Within-day controls (S3): each of the 6 days (source + 5 development), two splits: chronological halves (`irp.trajectories.chronological_halves`) and one random direction-balanced split (`split_half_indices`, seed 0); PDs fitted with `irp.tuning.fit_cosine` on `movement_rates`; electrodes with R² ≥ 0.10 in both halves; ΔPD = second − first half. For each split type, a pooled CI over the 6 days (same two-stage bootstrap). S3 passes if both pooled CIs include 0. Within-day "similar shift" = either split type's pooled mean meets the "similar" definition. Per-day CIs are reported, not used in the verdict.
- Reach angle (step 4): cursor displacement from movement onset to onset + 500 ms (end of the movement window, `MOVE_MS`), mapped into the target frame with the **source day's** 2×2 frame map (`irp.data.fit_frame_map` on the source day's trials), so a rotation across days is not absorbed. Per session and direction: circular mean angle; change = dev − source per direction; per-session reach rotation = mean of the 8 per-direction changes. Pooled reach rotation = mean of the 5 session values. S4 fails (and "Behavioural" applies) if the pooled reach rotation is "similar" to the pooled ΔPD.
- Robustness (step 5, reported, does not change the verdict): (a) fixed channel set = electrodes with source R² ≥ 0.10, no condition on the development day; (b) R² ≥ 0.20 in both; (c) weighted by tuning depth, weight = √(depth_source · depth_dev).
**Evidence:** this entry's commit (before the audit code)
**Thesis section affected:** Results (tuning drift), Methods (statistics)
**Open questions:** —

## 2026-12-19 — ΔPD audit result: shared rotation (retrospective)
**Step:** extra analysis, retrospective check (`feat/pd-shift-audit`)
**What I did:** Applied the rule committed in e5026cb (entry above) with the new `src/irp/pd_audit.py` (bootstrap CIs, within-day split ΔPD, reach angles in a fixed frame, verdict) and `scripts/run_pd_shift_audit.py`. Chewie source + 5 development sessions only; no final or Mihili session read. Step 2 and step 5 from `results/tuning/pd_change.csv`; steps 3 and 4 reload the 6 sessions.
**Why:** The +6.8° was noticed after the tuning analysis; before building drift models on it, check that it is not noise, a within-day trend or a change in the reach itself. **Retrospective check** (the number was seen first).
**What I found:**
- Input check: 134 well-tuned pairs, electrode-pooled mean +6.83° (= log).
- **Step 2, per session** (mean signed ΔPD [95% CI], n): 09-28 +1.9° [−5.2, +9.1] 31; 09-29 +5.8° [−1.2, +11.8] 33; 09-30 +10.9° [+4.4, +17.8] 26; 10-06 +10.9° [−5.5, +24.8] 18; 10-07 +7.1° [−12.5, +24.4] 26. Medians 1.8 / 7.6 / 10.9 / 11.9 / 12.4°; circular means 1.9 / 6.4 / 10.7 / 13.1 / 13.3°. **Pooled (mean of session means) +7.33° [+1.28, +13.29]**; signs **5 of 5 positive**. Only one session CI (09-30) excludes 0 alone.
- **Step 3, within-day** (half 2 − half 1, R² ≥ 0.10 in both halves): pooled over 6 days, chronological **−1.60° [−5.78, +1.68]** (n = 204), random **−0.18° [−2.35, +1.86]** (n = 202). Both include 0; neither is a similar shift (the chronological one has the opposite sign). Largest single day: 09-28 chronological −7.2° [−17.5, +0.5].
- **Step 4, behaviour:** source frame map R² 0.973. Reach rotation vs source (mean over 8 directions): +0.5, +0.3, +1.0, +0.0, +1.3° (per direction within about ±5°); **pooled +0.63°**, i.e. 9% of the ΔPD. The reach does not rotate.
- **Step 5, robustness** (pooled mean [CI], signs +/−): (b) R² ≥ 0.20 both, n = 82: **+9.53° [+1.71, +17.63]**, 5/0; (c) depth-weighted: **+8.20° [+1.94, +14.18]**, 5/0; (a) source-day channel set (R² ≥ 0.10 on the source day only), n = 200: **+2.67° [−5.65, +12.72]**, 2/3. In (a), 66 of 200 electrodes have development-day R² < 0.10; their PDs are noisy (median |ΔPD| 35.7°, mean −5.8°) and dilute the shift.
- Criteria: S1 ✓, S2 ✓ (5/5), S3 ✓, S4 ✓ (reach not similar).
**Decision:** **Verdict = "Shared rotation (real)"** under the pre-written rule. Wasif agreed (2026-12-19, after the results) with the four operational clarifications written with the rule: "similar" = same sign and ≥ 50% of the size; two-stage bootstrap with 10,000 draws; source-day reach frame; "Inconclusive" fallback. Reported as retrospective. Caveat for the thesis: the shift is seen only among electrodes tuned on both days. With a channel set fixed on the source day alone it is not significant (robustness (a)); the rule does not use robustness for the verdict, so the verdict stands. The effect is small (≈ 7°) and grows from +2° at 1 day to ≈ +11° at 3–9 days.
**Evidence:** rule commit e5026cb; this entry's commit; `scripts/run_pd_shift_audit.py`; `results/pd_shift_audit/` (session_dpd.csv, within_day.csv, reach_angles.csv, robustness.csv, verdict.txt, config.json); figure `docs/figures/pd_shift_audit.png`
![ΔPD audit](figures/pd_shift_audit.png)
**Thesis section affected:** Results (tuning drift), Methods (statistics)
**Open questions:**
- Is the shared rotation a rotation of PDs or gain-aligned drift?
- Robustness (a) disagrees: report it next to the main result; decide with the mentor whether "tuned on both days" is the right population for the tuning-drift results.

## 2026-12-19 — Smoke test passed; skeleton numbers are not results
**Step:** chore (`chore/smoke-test`), before any further analysis
**What I did:** Wrote `scripts/smoke_test.py` (PASS/FAIL table, exit code 1 on failure) and `tests/test_smoke_test.py` (runner turns exceptions into FAIL; environment + simulation checks; all checks on local data, skipped without `paths.local.yaml`). Data: Chewie source 2016-09-27 + development 2016-09-28 only; no final or Mihili session read (the calib check reads subset **metadata** only, allowed before `FROZEN.md`).
**Why:** Confirm the environment, loader, existing pipeline, frozen subsets and simulator still work end to end before new analyses and before `model.py`.
**What I found:** **all 6 checks PASS, 8 s.**
1. Environment: Python 3.11.4; numpy 2.4.6, scipy 1.17.1, h5py 3.16.0, pandas 3.1.2, scikit-learn 1.9.1, matplotlib 3.11.2, pyyaml 6.0.4; `pip check`: no broken requirements.
2. Data: 189 and 207 kept trials, 92 matched channels, per-direction counts and `label_r2` = `results/audit/audit.csv`.
3. Pipeline: direction means (8, 20, 92); chronological halves 103/104; ΔPD for 09-28 equals `results/tuning/pd_change.csv` on all 92 electrodes (max |diff| 0°).
4. Calibration subsets: SHA-256 704f9e79… matches; 5,796 rows; 276 subsets for 09-28; one per cell (12) checked: size r × n_dirs, inside the calibration half, `trial_id` consistent with the loaded session.
5. Simulation: one `simulate_fit` on a `tuned_system` (d = 8, spread4, r = 2) completes with finite values.
6. Walking skeleton (standardise + PCA(10) on the source day, ridge α = 1; refit = ridge readout only, on the frozen subset 4x4 spread4 rotation 0 seed 0): runs end to end. **The numbers are not results and are not interpreted** (shown only in the script output).
**Decision:** run `python scripts/smoke_test.py` before each phase (README).
**Evidence:** this entry's commit; `scripts/smoke_test.py`; `tests/test_smoke_test.py`
**Thesis section affected:** Implementation (reproducibility checks)
**Open questions:** —

## 2026-12-19 — Calibration geometry: prediction (written before computing)
**Step:** extra analysis, angles only (`feat/calib-geometry`), prediction only
**What I did:** Wrote down the prediction before computing any multiplier.
**Prediction:** "Under drift model M2 (Δr(θ) = b + u cos θ + v sin θ, independent equal-variance direction means), the error of the estimated drift at an omitted direction is σ²/r · x0ᵀ(XᵀX)⁻¹x0 (x = [1, cos θ, sin θ], r = trials per direction). Prediction for later harm analyses: omitted-direction error ordered spread-4 < adjacent-4 (next to the block) < adjacent-4 (far side); 2-direction sets cannot identify M2 (an opposite pair identifies only b). This is the variance of a drift estimate, NOT decoder harm."
**Why:** Fix the expected ordering before the numbers are computed and before any harm analysis uses them.
**Evidence:** this entry's commit (before `src/irp/geometry.py`)
**Thesis section affected:** Methods (calibration conditions), Results (later harm analyses)
**Open questions:** —

## 2026-12-19 — Calibration geometry of the 23 frozen direction sets
**Step:** extra analysis, angles only (`feat/calib-geometry`)
**What I did:** `src/irp/geometry.py` (pure numpy: design rows [1, cos θ, sin θ] (+ cos 2θ, sin 2θ for M3), rank, identifiability, exact multiplier x0ᵀ(XᵀX)⁻¹x0, min-norm `lstsq` check, estimability, angular distance), `tests/test_geometry.py` (16 tests), `scripts/run_calib_geometry.py`. The 23 sets were built from `irp.calib.arrangement` / `distinct_rotations` (not from subsets.csv). No spikes, no session files read.
**Why:** Check the prediction committed just before this entry (eae0156), and list the matched comparisons the frozen sets allow, before any harm analysis uses them.
**What I found:**
- 23 sets, 112 (set, omitted direction) rows. Closed form = min-norm `lstsq` on all identifiable rows (max |diff| 3.2e-14).
- **M2 multiplier** (variance of the estimated drift = σ² · m / r):
  - **spread4: 0.75** at every omitted direction (all 45° from the nearest calibrated one).
  - **adjacent4: 4.341** next to the block (45°) and **8.816** on the far side (90° from the nearest calibrated direction; the 4 omitted directions form their own block).
  - adjacent2 and opposite2: **not identifiable** (rank 2 < 3). The opposite pair estimates b only.
  - all8: no omitted direction.
- M1 multiplier = 1/n: 0.25 for both 4-direction arrangements, 0.5 for both 2-direction ones. M1 cannot tell spread from adjacent sets. M3 (5 parameters) is identifiable in none of the frozen sets that have an omitted direction.
- M2 multiplier / r (r = 1, 2, 4, 6): spread4 0.750, 0.375, 0.188, 0.125; adjacent4 next to block 4.341, 2.171, 1.085, 0.724; adjacent4 far side 8.816, 4.408, 2.204, 1.469. Even at r = 6, adjacent4 is close to (next to block, 0.72) or above (far side, 1.47) spread4 at r = 1 (0.75).
- **Prediction holds:** spread-4 (0.75) < adjacent-4 next to the block (4.34) < adjacent-4 far side (8.82); 2-direction sets cannot identify M2.
- **Matched comparisons** (same omitted direction, same number of directions, so the same total trials r · n at every r): 4 directions, 80 pairs. Of these: 32 adjacent4–spread4 pairs (16 at the same distance, 45°, with M2 0.75 vs 4.34; 16 at different distances); 48 adjacent4–adjacent4 pairs (16 same distance, same M2; 32 at 45° vs 90°, M2 4.34 vs 8.82). 2 directions: 288 pairs (144 adjacent2–opposite2, 144 within an arrangement), all with M2 not identifiable. The **16 equal-distance spread4 vs adjacent4 pairs** separate the M2 geometry from distance to the nearest calibrated direction.
**Decision:** none (descriptive). These multipliers are the variance of a drift estimate, **not decoder harm**.
**Evidence:** prediction commit eae0156; this entry's commit; `scripts/run_calib_geometry.py`; `results/calib_geometry/` (geometry.csv, per_r.csv, summary.csv, matched.csv, config.json); figure `docs/figures/calib_geometry.png`
![Calibration geometry](figures/calib_geometry.png)
**Thesis section affected:** Methods (calibration conditions), Results (later harm analyses)
**Open questions:**
- Real drift is not exactly M2 with equal noise per direction mean; whether real omitted-direction errors follow this ordering is for the later harm analyses.

## 2026-12-19 — Drift size vs noise, behaviour and timing: decision rule (written before computing)
**Step:** extra analysis (`feat/drift-size`), rule only
**Data:** Chewie source 2016-09-27 + the 5 development sessions only (`irp.sessions`); no final or Mihili session is read.
**Measures** (each development session vs source; per trial, mean sqrt spike count over a window, as in `irp.tuning.movement_rates`; main window = onset → onset + 500 ms; 92 channels):
- (a) **population drift** = RMS over the 8 × 92 entries of (M_dev − M_src), M = direction-mean matrix (8 directions × channels).
- (b) **per-electrode drift** = for each electrode, RMS over the 8 directions of the change in its direction mean; summary = median over electrodes.
- (c) **ΔPD**: signed mean and median |ΔPD|, cosine fits with `irp.tuning.fit_cosine`, on the electrodes with R² ≥ 0.10 in both full days (fixed set per session, as in the tuning analysis).
**Noise floor and ratio:**
- Trial counts are matched: k = ⌊min over the 8 directions and both days of (trials per direction) / 2⌋, the same k for the cross-day and within-day comparisons of a session.
- One repeat: per day and direction, shuffle the trials and take two disjoint halves A and B of k trials. Cross-day value = measure(source A, dev A). Within-day value = mean of measure(source A, source B) and measure(dev A, dev B). Ratio = cross / within. Excess = cross − within.
- 1,000 repeats per session (seeded). The **ratio interval** = 2.5th–97.5th percentile of the ratio over the repeats (it reflects the random split, not full resampling). Point value = median.
- Ratios are computed for (a), (b) and |ΔPD|. Signed ΔPD is reported only (its within-day value is ≈ 0, so a ratio is meaningless).
**Verdicts (no rule changes after seeing results):**
1. **"Drift exceeds noise"** (per measure a, b, |ΔPD|): ratio interval lower bound > 1 in **at least 4 of 5** sessions.
2. **"Behaviour explains drift"** (per measure a, b, |ΔPD|): after behaviour matching (below), in **at least 4 of 5** sessions either the matched excess ≤ 50% of the unmatched excess (both at the matched session's k), or the matched ratio interval includes 1 (lower bound ≤ 1).
3. **"Rotation is timing-sensitive"**: compared with the main window (onset → +500 ms), the pooled signed ΔPD (mean of session means, as in the ΔPD audit) changes sign or changes by more than 50% of the main value in any window variant (−100 → +400, 0 → +300, +100 → +600 ms around onset), **or** disappears with peak-speed alignment (two-stage bootstrap 95% CI of the pooled value includes 0, B = 10,000, `irp.pd_audit.hierarchical_mean_ci`).
4. **Growth with days**: exploratory only (5 lags from one source day); Spearman ρ of excess vs days reported, no verdict.
**Behaviour (step 2)**, per kept trial from the cursor (`irp.data.find_movement`): reaction time = onset − go cue; duration = movement end − onset (end = first time after the peak with speed < 20% of peak); peak speed; path deviation = maximum perpendicular distance of the cursor path (onset → end) from the straight line between its end points, divided by that line's length (unitless). Per session × direction: medians and change from the source day.
**Behaviour matching (step 3):** within each direction, source and development trials are matched on peak speed and duration, each standardised by the source day's SD over all its trials. Greedy global nearest neighbour without reuse (closest pair first), with a **caliper of 0.5 SD** (Euclidean, standardised units); pairs above the caliper are dropped. Measures (a)–(c) are recomputed on the matched trials (ratio and excess as above, with k from the matched counts; ΔPD on the same fixed electrode set). Balance before/after matching is reported.
**Timing (step 4):** the same full-day ΔPD as (c) with rates over the three window variants (50 ms bins fully inside the window), and with alignment to peak speed: window peak − 250 → peak + 250 ms, the peak time rounded to the nearest 50 ms bin; trials whose shifted window leaves the stored window (onset − 300 → + 700 ms) are dropped. Electrodes: R² ≥ 0.10 in both days for that variant.
**Evidence:** this entry's commit (before the code)
**Thesis section affected:** Results (drift size, behaviour), Methods (statistics)
**Open questions:** —

## 2026-12-19 — Drift size vs noise, behaviour and timing: results
**Step:** extra analysis (`feat/drift-size`)
**What I did:** Applied the rule committed in 82c6145 (entry above) with `src/irp/drift_size.py` (measures a–c, matched-count split noise floor, behaviour per trial, greedy caliper matching, window / peak-aligned rates, verdict helpers; 7 tests) and `scripts/run_drift_size.py`. Chewie source + 5 development sessions only; no final or Mihili session read. Run time 75 s.
**Why:** Before modelling drift, check that day-to-day change is larger than within-day noise, is not explained by changed movements, and that the +7° rotation is not an artefact of the analysis window.
**What I found:**
- **Step 1: cross-day / within-day ratio** (median [2.5–97.5 % over 1,000 splits], k = 10, 10, 10, 10, 8 trials per direction per half), sessions 09-28 / 09-29 / 09-30 / 10-06 / 10-07:
  - (a) population: 4.45 [3.87, 4.96], 6.78 [6.36, 7.24], 7.97 [7.29, 8.61], 5.64 [4.83, 6.47], 7.63 [7.13, 8.10].
  - (b) per-electrode: 2.64 [2.30, 3.06], 2.92 [2.51, 3.41], 4.34 [3.84, 4.88], 2.66 [2.21, 3.32], 4.37 [3.88, 4.93].
  - (c) |ΔPD|: 1.97 [1.27, 2.98], 1.78 [1.15, 2.68], 2.27 [1.40, 3.51], 3.08 [1.80, 5.06], 3.30 [2.25, 4.91].
  - Signed ΔPD at matched counts (cross / within): +2.1 / −0.05, +5.6 / +0.05, +10.8 / −0.01, +12.0 / −0.02, +7.1 / +0.03°.
- **Step 2: behaviour** (session medians, source → development days): reaction time 299 → 296–305 ms; duration 452 → 443–479 ms; peak speed 0.98 → 1.00–1.05 (+1 to +7 %); path deviation 0.050 → 0.051–0.063 (up to +27 %, on 09-30 and 10-07).
- **Step 3: behaviour matching** (caliper 0.5 source-SD): 94–122 pairs per session, ≥ 9 per direction, km = 6, 6, 5, 5, 4. Balance (median over directions of |median difference| / source SD): before 0.21–0.47 (peak speed) and 0.14–0.44 (duration); after 0.04–0.10 and 0.06–0.10. Matched ratios stay well above 1 for (a) 3.44–5.66 and (b) 2.17–3.23. Matched excess as a fraction of unmatched excess (same km): (a) 98–101 %, (b) 97–104 %, (c) 68–104 %. Signed ΔPD on all matched pairs: +2.2, +4.6, +9.8, +9.1, +9.0°.
- **Step 4: timing** (pooled signed ΔPD, mean of session means [two-stage 95 % CI]): main 0→+500 **+7.33 [+1.28, +13.29]**; −100→+400 +6.20 [+0.21, +11.40]; 0→+300 **+11.59 [+3.43, +20.43]**; +100→+600 +7.14 [+0.66, +14.49]; peak ± 250 ms +6.94 [+0.70, +12.57] (no trial dropped). Positive in every variant; no CI includes 0.
- Growth with days (**exploratory**, 5 lags from one source day): Spearman ρ of excess vs days: (a) 0.7 (p = 0.19), (b) 0.9 (p = 0.037), |ΔPD| 0.9 (p = 0.037), signed ΔPD 0.7 (p = 0.19).
**Decision (verdicts under the pre-written rule):**
1. **"Drift exceeds noise": YES** for (a) population (5/5), (b) per-electrode (5/5) and (c) |ΔPD| (5/5).
2. **"Behaviour explains drift": NO** for (a) (0/5), (b) (0/5) and (c) (3/5). The 3 |ΔPD| hits all come from the matched ratio's lower bound touching 1 (0.92–1.00) at km = 5–6. The unmatched ratio at the same km is also at the edge (0.99–1.07), and the matched excess is 68–91 % of the unmatched one (never ≤ 50 %). So these hits reflect low power at small k, not behaviour.
3. **"Rotation is timing-sensitive": YES**, by the > 50 % clause only: the 0→+300 ms window gives +11.6° vs +7.3° (+58 %). The sign never changes and the rotation does not disappear with peak-speed alignment (+6.9°, CI excludes 0). So the rotation's **size** depends on the window (larger early in the movement); its **sign and presence** do not.
**Evidence:** rule commit 82c6145; this entry's commit; `scripts/run_drift_size.py`; `results/drift_size/` (ratios.csv, behaviour_trials.csv, behaviour_summary.csv, matching.csv, timing.csv, growth.csv, verdict.txt, config.json); figure `docs/figures/drift_size.png`
![Drift size](figures/drift_size.png)
**Thesis section affected:** Results (drift size, behaviour, tuning drift), Methods (statistics)
**Open questions:**
- The ratio interval reflects only the random split, not full resampling of sessions or trials (as stated in the rule).
- Is the larger early-window rotation (0→+300 ms) a real time-dependence of tuning, or noise from fewer bins? Not tested here.

## 2026-12-19 — Drift models M0–M3, variance shares, gain vs rotation: decision rule (written before computing)
**Step:** extra analysis (`feat/drift-models`), rule only
**Data:** Chewie source 2016-09-27 + the 5 development sessions only; no final or Mihili session is read. All 92 matched electrodes (model comparison, variance shares); well-tuned subset for gain vs rotation.
**Drift:** per electrode, Δr(θ_k) = development-day direction mean − source-day direction mean of the per-trial mean sqrt count, θ_k = k · 45°. Main window onset → +500 ms; sensitivity window 0 → +300 ms (reported; verdicts use the main window only).
**Independent halves:** each day's trials are split per direction into two random halves (`irp.trajectories.split_half_indices`; one trial dropped if odd). Δr^A = dev A − source A, Δr^B = dev B − source B, so their noise is independent. **20 random splits** (seeds 0–19); every score below is averaged over the splits.
**Models** (fit by least squares on direction values): M0 = 0; M1 = b; M2 = b + u cos θ + v sin θ; M3 = M2 + p cos 2θ + q sin 2θ.
**Leave-one-direction-out:** for each held-out direction k, fit on the other 7 directions of Δr^A and predict Δr^B(θ_k); then swap A and B. Score per electrode = mean squared prediction error over the 8 directions × 2 assignments × 20 splits.
**Verdicts (no rule changes after seeing results):**
1. **"M2 beats M1 and M0"**: a session counts if the mean (over electrodes) error of M2 is lower than both M1 and M0 **and** the electrode-bootstrap 95% CI (percentile, B = 10,000, seed 0) of the paired differences M1 − M2 and M0 − M2 both lie above 0. YES if at least 4 of 5 sessions count.
2. **"M3 adds little"**: YES if M3 is **not better** than M2 in at least 4 of 5 sessions (better = electrode-bootstrap CI of M2 − M3 above 0), **or** the improvement is under 5% (improvement = mean over the 5 sessions of (error M2 − error M3) / error M2, on the total error as defined above). Note: the total error includes the held-out half's noise, which is the same for all models; the noise-corrected improvement ((M2 − M3) / (M2 − noise floor), noise floor = mean of (Δr^A − Δr^B)²/2) is reported but not used.
3. **Gain vs rotation** (electrodes with source-day R² ≥ 0.10 from a full-day cosine fit; source PD φ and depth d from that fit): first-harmonic drift w = (u, v) with u = (2/8) Σ_k Δr(θ_k) cos θ_k, v = (2/8) Σ_k Δr(θ_k) sin θ_k. In-phase g = w · (cos φ, sin φ) (gain / amplitude change); quadrature q = w · (−sin φ, cos φ) (PD rotation; positive = CCW). Noise-free energies per session: in-phase E_g = Σ_electrodes g^A g^B, quadrature E_q = Σ q^A q^B (mean over splits). **"Mostly rotation"** if E_q > E_g in at least 4 of 5 sessions; **"mostly gain"** if E_g > E_q in at least 4 of 5; otherwise **"mixed"**. Known limitation: φ uses all source trials, which also enter Δr (small bias for well-tuned electrodes).
4. **Pure-gain check** (same electrodes): a pure gain model r_dev = α · r_src predicts the relative baseline change equals the relative depth change, b / b0 = g / d (b0 = source baseline). Slope of y = b/b0 on x = g/d through the origin, estimated noise-free from independent halves: slope = Σ (y^A x^B + y^B x^A) / Σ 2 x^A x^B, pooled over sessions (and per session), electrode-bootstrap 95% CI. "Consistent with pure gain" if the pooled CI includes 1 and excludes 0. Reported, secondary.
**Also reported (no verdict):** reproducible variance shares of Δr per session, from cross-products of independent halves: project Δr^A and Δr^B on the orthonormal Fourier basis of 8 directions; component energy = Σ_electrodes Σ_basis (proj^A · proj^B); components: shared (constant), 1st harmonic (cos θ, sin θ), 2nd harmonic (cos 2θ, sin 2θ), rest (cos 3θ, sin 3θ, cos 4θ); share = component / sum of the four. (Shares can be slightly negative when a component is pure noise.)
**Evidence:** this entry's commit (before the code)
**Thesis section affected:** Results (structure of drift), Methods (statistics)
**Open questions:** —

## 2026-12-19 — Drift models M0–M3, variance shares, gain vs rotation: results
**Step:** extra analysis (`feat/drift-models`)
**What I did:** Applied the rule committed in b4a58dc (entry above) with `src/irp/drift_models.py` (LODO model errors with M1–M3 regressors from `irp.geometry.design`, noise floor, Fourier variance shares from independent halves, in-phase / quadrature split, noise-free gain slope; 7 tests) and `scripts/run_drift_models.py` (20 random splits, run time 16 s). Chewie source + 5 development sessions; no final or Mihili session read. 92 electrodes; 40 well-tuned on the source day (38 in the 0→+300 window).
**Why:** Describe the structure of day-to-day drift per electrode before using it: which simple model predicts left-out directions, and whether tuning changes by gain or by rotation.
**What I found** (main window 0→+500 ms; sessions 09-28 / 09-29 / 09-30 / 10-06 / 10-07):
- **LODO error** (mean over electrodes, sqrt-count²; noise floor 0.0025–0.0037): M0 0.084 / 0.134 / 0.207 / 0.127 / 0.220; M1 0.016 / 0.017 / 0.021 / 0.022 / 0.033; **M2 0.0093 / 0.0095 / 0.0111 / 0.0143 / 0.0158**; M3 0.0090 / 0.0094 / 0.0105 / 0.0151 / 0.0143.
- **Paired differences** (electrode bootstrap 95% CI): M1 − M2 all above 0 (lower bounds 0.0021–0.0095; M1's error is 54–111% higher than M2's). M0 − M2 all above 0. M2 − M3: every CI includes 0 (−0.0035 to +0.0041); relative improvement +3.0, +1.1, +5.5, −5.5, +9.8% (mean **2.8%**; noise-corrected 4.9, 1.4, 7.2, −7.3, 12.0%).
- **Reproducible variance shares of Δr:** shared **88–93%**, 1st harmonic 5.5–10.0%, 2nd harmonic 1.1–2.1%, rest −0.1 to 0.7%.
- **Gain vs rotation** (40 electrodes): in-phase energy 1.06 / 1.33 / 1.34 / 1.16 / 1.64; quadrature 0.08 / 0.07 / 0.15 / 0.38 / 0.45. Quadrature share 0.07 / 0.05 / 0.10 / 0.24 / 0.21 (larger at 9–10 days).
- **Pure-gain slope** (b/b0 on g/d, noise-free): per session 1.05, 0.86, 1.12, 0.96, 0.90 (all CIs include 1); **pooled 0.96 [0.79, 1.21]**.
- **Sensitivity, 0→+300 ms:** same ordering of models (M2 < M1 < M0 in all 5; M2 − M3 CIs include 0; M3 relative improvement 3.5–16.1%, mean 9.6%). Shares: shared 85–91%, 1st harmonic 7.2–12.9%. In-phase energy > quadrature in 5/5 (quadrature share 0.06–0.34). **Pooled gain slope 1.46 [1.16, 1.78]**: excludes 1 in this window.
**Decision (verdicts, main window, pre-written rule):**
1. **"M2 beats M1 and M0": YES** (5/5).
2. **"M3 adds little": YES** (M3 better in 0/5; mean improvement 2.8% < 5%).
3. **Gain vs rotation: "mostly gain"** (in-phase > quadrature in 5/5).
4. **Pure-gain check: consistent with pure gain** (pooled slope CI includes 1, excludes 0), in the main window only. In the early 0→+300 window the baseline changes more than the depth (slope 1.46).
- Reading: most reproducible drift is a per-electrode shared offset that moves with that electrode's tuning depth, as a multiplicative gain change would. A smaller rotation part (quadrature) is present and grows with days. That fits the +7° shared rotation found in the ΔPD audit, but it carries little of the drift energy.
**Evidence:** rule commit b4a58dc; this entry's commit; `scripts/run_drift_models.py`; `results/drift_models/` (model_errors.csv, model_diffs.csv, variance_shares.csv, gain_rotation.csv, electrodes.csv, verdict.txt, config.json); figure `docs/figures/drift_models.png`
![Drift models](figures/drift_models.png)
**Thesis section affected:** Results (structure of drift), Methods (statistics)
**Open questions:**
- The source PD uses all source trials, which also enter Δr (small bias, stated in the rule).
- The gain slope differs between windows (0.96 vs 1.46): is the early-movement baseline change partly a timing shift rather than gain?

## 2026-12-19 — model.py: how the decoder settings are chosen (written before fitting)
**Step:** plan 12 (`feat/model`), rule only
**Data:** settings are chosen on the **source day only** (Chewie 2016-09-27). The frozen decoder is then applied unchanged to the 5 development sessions. No final or Mihili session is read.
**Fixed (not tuned), from CLAUDE.md:** 50 ms bins; window onset − 300 → + 700 ms (20 bins); **3 past-only history bins**: the features for window bin t are the PCA scores of bins t, t−1, t−2, t−3 (lags 0–3; history never crosses trials); target = 2-D `curs_v` in stored units at bin t; 92 matched channels; sqrt of spike counts.
**Low-firing channels:** dropped if their mean rate over the 20 window bins on the source day is **< 1.0 Hz**. The threshold is fixed; the set of dropped channels is fitted on the source day (inside each CV training fold during CV) and then frozen.
**Pipeline fitted on source (then frozen):** sqrt counts → drop low-firing channels → standardise (per channel, source statistics) → PCA on single bins (channel space) → stack lags 0–3 of the PCA scores → ridge regression (with intercept) to the 2-D velocity.
**Candidate grid** (2 × 8 × 7 = 112 settings):
- standardisation: `center` (subtract the source mean) or `zscore` (subtract the mean, divide by the SD);
- PCA dimension k: 5, 10, 15, 20, 30, 40, 60, all kept channels;
- ridge α: 0.01, 0.1, 1, 10, 100, 1,000, 10,000.
**Cross-validation:** 5 chronological folds of the source day's kept trials (contiguous blocks in time order, sizes as equal as possible); for each fold, everything (channel drop, standardisation, PCA, ridge) is fitted on the other 4 folds and scored on the held-out fold. Score = R² of the 2-D velocity over all window bins of the held-out trials, pooled over both components (1 − SSE / SST, SST around the held-out fold's mean).
**Selection rule:** for each setting, the mean and standard error (SD / √5) of the fold R². Best = highest mean. Chosen = the **smallest PCA dimension** among settings whose mean is within 1 SE of the best; ties are broken by the highest mean CV R². The chosen settings are then fitted once on the whole source day and frozen (they are never refitted on another session).
**Metrics reported:** R² (as above) and RMSE normalised by the source day's velocity SD (√ of the mean over the 2 components of the per-component variance over all source window bins); full window, plus the movement period (onset → +500 ms, `is_movement`) as the pre-specified sensitivity check.
**No-adaptation baseline:** the frozen source decoder on the **test half** (second chronological half, `irp.trajectories.chronological_halves`) of each development session; R² and normalised RMSE overall and per direction, against days since source.
**Evidence:** this entry's commit (before `src/irp/model.py`)
**Thesis section affected:** Methods (decoder), Results (baseline)
**Open questions:** —

## 2026-12-19 — model.py: source decoder chosen and frozen; no-adaptation baseline
**Step:** plan 12 (`feat/model`)
**What I did:** Applied the settings rule committed in 427db50 (entry above). `src/irp/model.py`: `Decoder` (sqrt → drop channels < 1 Hz on source → standardise → PCA on single bins → lags 0–3 of the PCA scores → ridge with intercept); `fit` once, then frozen (`RuntimeError` on a second fit); `predict_session` / `features_session` match channels by name; exposes `pca_basis` (k × kept channels), `readout` (4 lags × k × 2) and `kept_channels`; `load()` refuses final sessions; `cv_grid`, `summarize_cv`, `select`. `tests/test_model.py` (8 tests: known linear map recovered, R² > 0.9999; shapes; frozen and never refitted by predict; past-only features; channels matched by name; folds and selection rule; metrics; final sessions refused). `scripts/run_model.py` (45 s). Smoke-test skeleton now uses `irp.model` (fixed PCA 10, α = 1, not the chosen settings).
**Why:** Plan 12: a source decoder with settings fixed on the source day only, and the cross-session degradation without adaptation.
**What I found:**
- **Channels:** source-day rates are bimodal: 37 of 92 channels < 0.5 Hz (median rate 2.3 Hz; quartiles 0.21 and 9.1 Hz). **39 dropped (< 1 Hz), 53 kept.**
- **CV (source, 5 chronological folds, 112 settings):** best = centre, all 53 dims, α = 100: R² **0.721 ± 0.006** (SE). Chosen by the 1-SE rule: **centre, k = 40, α = 100**, R² 0.715 ± 0.008. α between 0.01 and 100 gives nearly the same R²; α = 1,000 and 10,000 are worse. z-scoring gives no gain (0.718 at best).
- **Source within-day CV (chosen settings, per fold):** R² 0.695–0.734, **mean 0.715**; RMSE / velocity SD **0.53**; movement period R² 0.80, RMSE 0.62.
- **No-adaptation baseline** (frozen decoder, development test halves, 84–104 trials): R² **0.10 / 0.45 / 0.33 / 0.34 / 0.27** at +1 / +2 / +3 / +9 / +10 days; RMSE / SD 0.99 / 0.79 / 0.84 / 0.89 / 0.91. Movement period R² 0.44 / 0.53 / 0.45 / 0.45 / 0.37. Every session is far below the within-day 0.72 → **clear cross-session degradation**, not monotone in days.
- Per direction RMSE / SD ranges 0.58–1.25; the worst directions differ by session (09-28: 270° 1.25; 10-06: 45° 1.17).
- Diagnostic (not part of the rule): on 09-28 the frozen decoder has a constant velocity offset of (+0.32, −0.13) (velocity SD ≈ 0.35); without that offset R² would be 0.57. This fits the drift-models result that most drift is a shared offset per electrode.
**Decision:** settings frozen: `center`, k = 40, α = 100, 1 Hz channel threshold (39 channels dropped), 4 lags. Saved in `results/model/chosen.json` and `decoder.npz`. Plan-12 "done when" is met: the within-day R² is reasonable (0.72), and the baseline table shows the degradation.
**Evidence:** rule commit 427db50; this entry's commit; `scripts/run_model.py`; `results/model/` (cv_grid.csv, cv_summary.csv, chosen.json, source_cv.csv, baseline.csv, baseline_per_direction.csv, decoder.npz); figure `docs/figures/model_baseline.png`
![Model and baseline](figures/model_baseline.png)
**Thesis section affected:** Methods (decoder, settings selection), Results (no-adaptation baseline)
**Open questions:**
- The source within-day CV (5 folds, 80% training) and the development test halves differ in trial count; the CV value is a reference, not a matched comparison.
- The 1-SE choice (k = 40) sits only just inside the band (0.715 vs threshold 0.715).

## 2026-12-19 — adapters.py part 1: design rule (written before fitting)
**Step:** plan 13 part 1 (`feat/adapters`), rule only
**Data:** Chewie source + the 5 development sessions; frozen 8-direction calibration subsets (cell 1x8 … 6x8, seeds 0–2) from `results/calib_subsets/` (SHA-256 704f9e79…). The 2- and 4-direction cells are **not** run in this step. No final or Mihili session is read.
**Frozen decoder** (plan 12): center, k = 40, α = 100, 53 channels, lags 0–3. Patterns z = per-bin PCA scores.
**Adapter space:** the top **16** PCA components (as the 16 × 16 adapter in `docs/maths_note.md` and Gate A); components 17–40 pass through unchanged. These 16 cover **59.5%** of the source variance (standardised window bins; all 40 cover 91.2%; checked on the frozen source PCA, above the 50% stop line).
**Interface:** every adapter is fitted only on calibration trials (plus source-day statistics), never on test-half trials, and returns velocity predictions through the frozen decoder.
**Adapters:**
- **none**: the frozen decoder.
- **offset** (added 2026-12-19, motivated by the drift-models result that 88–93% of drift is a per-electrode shared offset): per kept channel, in sqrt-count space, shift = mean over the calibration trials and window bins − the source mean over the **same directions** with equal weight per direction (composition-matched). The shift is subtracted from every bin (history bins included) before the frozen decoder.
- **gain_offset** (added 2026-12-19, same motivation, mostly gain-like drift): per kept channel, the direction means (mean over trials and window bins) of the calibrated directions: calibration ≈ g · source + o, least squares over the calibrated directions (needs ≥ 2). Adapted activity = (x − o) / g. g is clipped to [0.25, 4]; a channel whose source direction means are flat (SD < 1e-6) gets g = 1 and the offset only.
- **A0 (linear residual, MMD)**: z_16 ↦ (I + A) z_16 per bin, A = argmin D(A) + λ0 ‖A‖_F², where D = MMD² between the adapted calibration patterns (all window bins of the calibration trials) and source patterns with the **same direction mix**: per calibrated direction, 100 window-bin points drawn once (seed 0) from all source trials of that direction, equal weight per direction. Kernel: sum of Gaussian RBF kernels with bandwidths {0.5, 1, 2} × h, h = median pairwise distance of the source points (fixed per fit, computed on the source points only). Biased (V-statistic) MMD². Optimiser: L-BFGS-B from A = 0, analytic gradient (checked against finite differences in the tests), at most 200 iterations.
- **λ0 grid:** {1e-5, 1e-4, 1e-3, 1e-2, 1e-1}. **Tuned on the development sessions with full 8-direction calibration only**: score = R² of the adapted decoder on the calibration-half trials **not used by that subset** (never the test half); chosen λ0 = highest mean score over 5 sessions × 3 seeds × r ∈ {1, 2, 4, 6}; then fixed for all later work.
**Report:** per development session, r ∈ {1, 2, 4, 6} and seed: test-half (second chronological half) R² and RMSE / source velocity SD, full window and movement period, for none, offset, gain_offset and A0 (chosen λ0).
**"Done when" (CLAUDE.md, plan 13), operational:** with full 8-direction coverage, an adapter "beats no adaptation" if its mean test-half R² over the 3 seeds is higher than none in at least 4 of 5 sessions, at every r. Reported per adapter.
**Same-day control table:** per development session and direction, the calibration-half trials not used by any frozen subset (any arrangement, rotation, r or seed).
**Deferred to part 2:** FA stabilisation (Degenhart 2020) and the MMD re-check of the B4 simulator.
**Evidence:** this entry's commit (before `src/irp/adapters.py`)
**Thesis section affected:** Methods (adapters), Results (full-coverage adaptation)
**Open questions:** —

## 2026-12-19 — adapters.py part 1: results — full-coverage "done when" NOT met
**Step:** plan 13 part 1 (`feat/adapters`)
**What I did:** Applied the rule in 9ece71a. `src/irp/adapters.py`: one interface `make(kind, decoder).fit(X_cal, dir_cal, n_hist, source).predict(X, n_hist)` for none / offset / gain_offset / mmd (A0: 16 × 16 on the top 16 PCs, composition-matched MMD², 3 RBF bandwidths × median distance, L-BFGS-B with analytic gradient); `calibration_trials` refuses test-half trials; `unused_calibration_trials`. `model.py` gains public `session_X`. `tests/test_adapters.py` (8 tests: near-identity under no drift; exact per-channel offset and gain+offset recovery; composition matching ignores uncalibrated directions; MMD gradient = finite differences; MMD reduces a known shift; test-half trials refused; none = frozen decoder; unused-trial table). `scripts/run_adapters.py`: 8-direction cells only (5 sessions × r ∈ {1,2,4,6} × 3 seeds = 60 subsets; 480 fits, about 10 min).
**What I found:**
- **λ0** (score on unused calibration-half trials, never the test half): 1e-5 0.385, 1e-4 0.439, **1e-3 0.451 (chosen)**, 1e-2 0.426, 1e-1 0.411. At 1e-5 / 1e-4 the optimiser hit 200 iterations in 100% / 83% of fits; at 1e-3 all converged (mean ‖A‖_F 1.96).
- **Test-half R², seed means, r = 6** (other r within ±0.05 except gain_offset; r barely matters for none/offset/mmd):

| session | none | offset | gain_offset | mmd |
|---|---|---|---|---|
| 09-28 (+1 d) | 0.096 | **0.540** | 0.307 | 0.414 |
| 09-29 (+2 d) | **0.451** | 0.479 | 0.408 | 0.295 |
| 09-30 (+3 d) | **0.334** | 0.134 | −0.240 | 0.065 |
| 10-06 (+9 d) | 0.337 | 0.438 | −0.019 | **0.452** |
| 10-07 (+10 d) | 0.267 | 0.256 | −0.279 | **0.352** |

- **Done when (rule: beats none in ≥ 4/5 sessions at every r): NOT met by any adapter.** offset 3/5 at every r; mmd 3/5 at every r; gain_offset 1/5 at every r. Mean over sessions (r = 6): none 0.297, offset 0.369, mmd 0.316, gain_offset 0.035.
- **Diagnostics (not part of the rule; run after the verdict to tell a bug from a real limit):**
  - *Oracle offset* (fitted on the test half itself): R² 0.571 / 0.486 / 0.445 / 0.455 / 0.272, so above none in 5/5 → the offset code is correct.
  - *09-30*: the offset fitted on the calibration (first) half over-corrects the second half (mean x-velocity error +0.12 with none, +0.28 with offset; oracle 0.445) → **the offset changes within the session**; a first-half calibration does not transfer to the second half.
  - *10-07*: even the oracle gains nothing (0.267 → 0.272) → the drift there is not a per-channel offset.
  - *gain_offset*: 21–47% of channel gains hit the [0.25, 4] clip, median |g − 1| 0.47–0.75 → slopes from 8 direction means are noise-dominated; dividing by noisy gains destroys the decoder. The drift-models "mostly gain" result (pooled population fit) does not carry over to per-channel slopes.
- **Same-day control table** (`unused_calibration_trials.csv`): unused calibration-half trials per session × direction range 0–5; **9 of 40 cells have 0** (e.g. 09-28 0°, 09-29 135° and 315°, 10-07 90°, 225°, 315°). A per-direction same-day control on these trials alone is not possible for every direction.
**Decision:** the pre-registered "done when" for plan 13 is **not met**; the rule is not changed after seeing the results. Frozen choices from this step: λ0 = 1e-3. Branch not merged; next step (rule v2, within-session drift handling, or accept and continue to part 2) is Wasif's decision.
**Evidence:** rule 9ece71a; this entry's commit; `scripts/run_adapters.py`; `results/adapters/` (fits.csv, lambda0.csv, test_summary.csv, done_when.csv, unused_calibration_trials.csv, verdict.txt, config.json); figure `docs/figures/adapters_full_coverage.png`
![Adapters, full coverage](figures/adapters_full_coverage.png)
**Thesis section affected:** Methods (adapters), Results (full-coverage adaptation), Limitations (within-session non-stationarity)
**Open questions:**
- Does within-session drift (09-30) also hurt the later harm analysis, since every calibration subset comes from the first half?
- Should the "done when" compare against none per session or on the mean (offset beats none on the mean: 0.369 vs 0.297)? Changing it now would be a post-hoc rule change and must be logged as v2.
- gain_offset: shrink gains towards 1 (or fit one population gain) instead of per-channel slopes?
- The same-day control needs another source of held-out trials (e.g. leave-one-subset-out) because of the empty cells.

## 2026-12-19 — Plan 13 part 1 decision: FAIL accepted
**Decision (Wasif, 2026-12-19):** the pre-registered "done when" FAIL of plan 13 part 1 is accepted as it is; no rule v2. λ0 = 1e-3 stays frozen. `feat/adapters` merged into `main` (ae9500c).

## 2026-12-19 — Within-day drift: decision rule (written before computing)
**Step:** extra analysis before any harm analysis (`feat/within-day-drift`); CLAUDE.md, the build order and the frozen subsets are not changed.
**Why:** in plan 13 part 1 an offset fitted on the first half of 09-30 over-corrected the second half (oracle offset helped, first-half offset hurt). Every calibration subset comes from the first half, so drift inside a day may make calibration stale.
**Data:** Chewie source day + the 5 development sessions; no final or Mihili session. The frozen decoder of plan 12 (center, k = 40, α = 100), its **53 kept channels**, sqrt counts.
**Blocks:** each day's kept trials in trial order split into **4 contiguous blocks** (`np.array_split`, sizes differ by ≤ 1).
**Offset vector of a block:** per channel, mean sqrt count over the **movement bins** (`is_movement`, onset → +500 ms), averaged over trials within each direction, then over directions with equal weight (direction-balanced). Directions used = those present in every block of that day (and on the source day); the count is reported. Source reference = the whole source day, same directions.
**Verdict 1 — "Within-day drift is important"** if in **≥ 3 of 5** development days
‖m_block4 − m_block1‖ ≥ 0.5 · ‖m_block1 − m_source‖ (Euclidean norm over the 53 channels). Reported per day with the ratio. Descriptive noise floor (not part of the verdict): ‖mean(odd trials of block 1) − mean(even trials of block 1)‖ / √2, the norm expected from sampling noise alone for a difference of two block means.
**Verdict 2 — "Calibration goes stale"**: offset correction = `irp.adapters` offset adapter (same as plan 13: full 20-bin window, composition-matched to the source), applied before the frozen decoder. For block b of a day:
gain_fixed(b) = R²(offset fitted on block 1, on block b) − R²(none, block b); oracle(b) = R²(offset fitted on block b itself, on block b) − R²(none, block b). Kept fraction at block 4 = gain_fixed(4) / oracle(4). "Stale" in a day if kept fraction < 0.5. If oracle(4) < 0.02 (no offset worth correcting at block 4) the day is marked **"no offset to correct"** and does **not** count as stale. Verdict YES if stale in **≥ 3 of 5** days. R² pooled over both velocity components and all window bins of the block's trials.
**Otherwise** each part is reported descriptively.
**Also measured per block (descriptive):** frozen source decoder R² and RMSE / source velocity SD; behaviour: trial rate (kept trials per minute, (n − 1) / (last go − first go)), reaction time (onset − go, ms), peak speed (max ‖curs_v‖ in the window, stored units), duration (onset → first bin after the peak where speed < 20% of that trial's peak, clipped at the window end, ms). Medians per block.
**Source day:** decoder with the frozen settings trained on the first chronological half, tested on the second half (R² and RMSE / SD), compared with the 5-fold chronological CV R² 0.715.
**Continuation of across-day drift?** Per day, Pearson r across the 53 channels between within-day change (m_block4 − m_block1) and across-day change (m_block1 − m_source), 95% CI by Fisher z. Because m_block1 appears in both with opposite sign, sampling noise in block 1 biases r **negative**; a pre-specified control without a shared block: r(m_block4 − m_block2, m_block1 − m_source). Read as "continuation" only if the control r is positive with CI above 0.
**Staleness curve:** gain_fixed(b) and oracle(b) for b = 1..4 per day (b = 1: fixed = oracle).
**Evidence:** this entry's commit (before any within-day code)
**Thesis section affected:** Results (drift), Limitations (calibration timing)
**Open questions:** —

## 2026-12-19 — Within-day drift: results
**Step:** extra analysis (`feat/within-day-drift`), rule in bc7a9c7
**What I did:** `src/irp/within_day.py` (blocks, direction-balanced movement-bin offsets, drift norms, noise floor, Fisher-z correlation, offset staleness with the plan-13 offset adapter, behaviour); `tests/test_within_day.py` (6 tests on synthetic data: constant offset → block-1 offset keeps > 90% of the oracle gain in every block, "not stale"; linear trend → oracle − fixed grows with block distance and block 4 is "stale"; constant offset gives ratio < 0.5 and within-day change < 3 × noise floor, trend gives ≥ 0.5; helpers and behaviour). `scripts/run_within_day_drift.py`. One implementation detail fixed while testing, before any real-data run: the noise-floor halves alternate trials **within each direction** (alternating by trial position put all even directions in one half, because directions cycle in blocks of 8).
**What I found:**
- **Blocks:** 51–52 trials (10-07: 41–42); all 8 directions in every block.
- **Verdict 1 "Within-day drift is important": NO (2/5)**. Ratio ‖b4 − b1‖ / ‖b1 − source‖: 09-28 **0.77**, 09-29 0.24, 09-30 0.40, 10-06 **0.57**, 10-07 0.20. The within-day change is still real: 3.3–9.6 × the noise floor (floor 0.20–0.25) in every day; it is just smaller than the overnight change (across-day norm 2.95–4.10).
- **Verdict 2 "Calibration goes stale": NO (1/5)**. Kept fraction at block 4: 09-28 0.82, 09-29 0.74, 09-30 **−3.34 (stale)**, 10-06 0.71, 10-07 "no offset to correct" (oracle gain 0.015).
- **09-30 is a start-of-day transient, not a trend:** frozen-decoder R² by block 0.20 / 0.45 / 0.39 / 0.28; the block-1 offset gains +0.31 on block 1 but −0.03 / −0.37 / −0.52 on blocks 2–4, while the oracle gain is only 0.07–0.16 there. This explains the plan-13 part-1 failure on 09-30 (the calibration half = blocks 1–2).
- **09-28 drifts further during the day** (frozen R² 0.39 → 0.18 → 0.11 → 0.09) but a block-1 offset still keeps 82% of the oracle gain (+0.39 vs +0.48 at block 4).
- **Continuation of the across-day drift? No.** Primary r(b4 − b1, b1 − source) −0.61 / −0.57 / −0.20 / −0.25 / −0.28 (biased negative by the shared block 1). Control without a shared block r(b4 − b2, b1 − source): −0.48 [−0.66, −0.24], −0.30 [−0.53, −0.03], −0.20 [−0.45, 0.08], −0.11 [−0.37, 0.16], −0.40 [−0.61, −0.15]; CI above 0 in 0/5, **below 0 in 3/5**. Channels that changed overnight tend to move partly back towards the source during the day; this is descriptive, not a tested claim.
- **Source day:** frozen settings trained on the first half, tested on the second half: R² **0.681** (RMSE / SD 0.58; movement period 0.75), vs chronological 5-fold CV 0.715. Source blocks (in-sample) 0.74–0.77.
- **Behaviour is stable within days:** median reaction time 291–307 ms, peak speed within about ±6% of block 1, trial rate 12.2–15.2 per minute, duration 400–500 ms (50-ms bin resolution); no systematic trend across blocks (panel D).
**Decision:** both pre-registered verdicts are NO; reported descriptively. Calibration does not generally go stale within a day; 09-30's first quarter is an outlier. No change to CLAUDE.md, the build order, the frozen subsets or λ0.
**Evidence:** rule bc7a9c7; this entry's commit; `scripts/run_within_day_drift.py`; `results/within_day_drift/` (blocks.csv, drift.csv, offsets.csv, source_halves.csv, verdict.txt, config.json); figure `docs/figures/within_day_drift.png`
![Within-day drift](figures/within_day_drift.png)
**Thesis section affected:** Results (drift), Limitations (calibration timing; 09-30 transient)
**Open questions:**
- 09-30's first-quarter transient sits inside every 09-30 calibration subset: should 09-30 be flagged in the harm analysis (sensitivity check without it)?
- Is the partial reversion towards the source in the decoder's potent or null space (analysis C in `drift.py`)?

## 2026-12-19 — adapters.py part 2: rules (written before fitting or simulating)
**Step:** plan 13 part 2 (`feat/adapters-fa`). Source + 5 development sessions only. Code change before this entry: the MMD optimisation moved into a shared `adapters.fit_mmd(P, Y, λ0)` (used by the real-data adapter and the simulator); it reproduces a saved part-1 fit exactly (10-06, 2x8, seed 1: R² 0.44266 both).

### a) FA stabilisation (after Degenhart et al. 2020)
- **Space:** sqrt counts of the frozen decoder's 53 kept channels; points = the 20 window bins of each trial.
- **Source FA:** `sklearn` `FactorAnalysis` (`svd_method="lapack"`, deterministic). Number of factors k chosen **on the source day only**: 5 contiguous chronological folds (as `model.py`), grid k ∈ {2, 4, 6, 8, 10, 12, 16, 20}, score = held-out mean log-likelihood per bin; choose the **smallest k within 1 SE of the best mean**. Then fitted once on the whole source day and frozen (loadings L_src, noise Ψ_src).
- **New day, calibration trials only:** FA with the same k on the calibration trials' window bins (L_new, Ψ_new); Ψ_new floored at 0.01 × that channel's source-day variance (guards channels silent in calibration).
- **Alignment:** orthogonal Procrustes O = argmin ‖L_new[S] O − L_src[S]‖_F over the stable set S.
- **Stable-channel rule:** start with S = all 53 channels; repeat: fit O on S; per channel d_i = ‖(L_new O)_i − L_src,i‖; S = the **B = 32** channels (60% of 53, rounded) with the smallest d_i; stop when S does not change or after 20 iterations. B is fixed here, not tuned.
- **Means (composition-matched, as the offset adapter):** μ_src = source mean over the calibrated directions (equal weight per direction, window bins); μ_new = calibration mean computed the same way.
- **Mapping:** ẑ_new = (I + L_newᵀΨ_new⁻¹L_new)⁻¹ L_newᵀΨ_new⁻¹ (x − μ_new); x̂ = x − μ_new + μ_src + (L_src Oᵀ − L_new) ẑ_new, on every bin (history bins included), then the frozen decoder. If the new loadings equal the source loadings up to the rotation, the mapping is exactly the offset adapter.
- **Run:** the frozen 8-direction subsets (r ∈ {1, 2, 4, 6}, seeds 0–2, 5 development sessions); test-half R² and RMSE / source velocity SD (full window and movement period) for none, offset, mmd (λ0 = 1e-3) and fa side by side. 2- and 4-direction cells are not run.
- **Done when (same rule as part 1):** fa's seed-mean test-half R² > none in **≥ 4 of 5** development sessions at **every** r. If it fails it is logged as a fail; no rule change after seeing results.

### b) MMD re-check of the B4 simulator (CLAUDE.md plan 13)
- **What changes:** the closed-form surrogate fit is replaced by the MMD fit A0_MMD = `fit_mmd(P, Y, λ0 = 1e-3)` (frozen λ0; kernel, bandwidths and optimiser as on real data). P = all calibration points (|C| · r · 20 bins). Y = composition-matched source sample: 30 simulated source trials per calibrated direction (`N_SOURCE_PER_DIR`), 100 points per direction drawn without replacement (as the real adapter).
- **What stays:** systems, cells, budgets and seed counts of Gate A: **A3** (6 cells × 8 budgets × 200 seeds), **A4** (the 80 diagonal cells, generator seed 2026, 300 seeds each), **A5** (1000 tuned-system fits). The fixed §5.4 formula is evaluated exactly as in Gate A, with the cell's surrogate penalty λ0′ (no MMD-specific formula exists; the question is whether the surrogate's formula still predicts MMD harm). R(A) computed as in Gate A (support weights from measured calibration means, τ = TAU_REF). Not re-run: A1/A2 (properties of R and of the null space, not of how A is fitted) and the descriptive A4 extras.
- **Randomness:** each fit has its own generator seeded by (check, cell, seed) so it can run in parallel; draws therefore differ from Gate A's. **Matched reference:** the surrogate refitted on the same calibration draw, scored with the same thresholds.
- **Thresholds = Gate A v2 (copied, no new ones):** A3: every "harm" cell (weak, read) has mean > 0 and a 95% CI (mean ± 1.96 SE) excluding 0; every "≈ 0" cell (weak/not read, absent/read, absent/not read) has a CI including 0 **or** |mean| < 1e-12 × the smallest harm-cell mean. A4: Spearman ≥ 0.9 **and** least-squares slope through the origin of simulated on predicted in [0.8, 1.25], over the 80 diagonal cells. A5: AUROC of R(A0) ≥ 0.7, harmful = Δ²_O > 0.
- **Verdict:** "the surrogate's Prop. 3 conclusions hold for D(A)" if A3, A4 and A5 all pass; each check is reported next to the Gate A v2 value (A3 PASS; A4 Spearman 0.993, slope 0.955; A5 AUROC 0.804) and the matched surrogate.

### c) Decided now for the harm analysis (after the within-day drift result)
Every harm result on the development sessions (score, restriction and experiment steps) is reported **with and without 09-30** as a pre-registered sensitivity check, because 09-30's first quarter (inside every 09-30 calibration subset) is unusual (within-day drift entry, 2026-12-19).

**Evidence:** this entry's commit (before `fa` and the re-check script)
**Thesis section affected:** Methods (FA stabilisation; simulation re-check; sensitivity analyses)
**Open questions:** —

## 2026-12-19 — adapters.py part 2: results — FA done-when NOT met; MMD re-check: Prop. 3 conclusions do NOT hold for D(A)
**Step:** plan 13 part 2 (`feat/adapters-fa`), rules in fd901fa
**What I did:** `fa` adapter in `src/irp/adapters.py` (source FA, stable-channel Procrustes alignment, `fit_trials` refuses test-half positions) + 4 tests (identical data → identity; known loading rotation recovered with 3 perturbed channels excluded; only calibration trials used; test half refused; k rule). `scripts/run_adapters_fa.py`, `scripts/run_mmd_recheck.py`. Code commit 2329994.
**What I found — a) FA stabilisation:**
- Source-day FA factors: held-out log-likelihood per bin −31.98 (k = 2), −31.38 (4), −31.08 (6) … −30.88 (12, best); fold SE ≈ 0.64 (chronological folds differ a lot), so the 1-SE rule chooses **k = 4**.
- none / offset / mmd reproduced part 1 exactly (max |ΔR²| = 0 over 180 fits).
- **Test-half R², seed means, r = 6:** 09-28 none 0.096 / fa **0.587**; 09-29 0.451 / 0.439; 09-30 0.334 / 0.151; 10-06 0.337 / 0.448; 10-07 0.267 / 0.366. Mean over sessions (r = 1, 2, 4, 6): fa 0.355, 0.374, 0.390, **0.398** (offset 0.363–0.369; mmd 0.308–0.317; none 0.297). FA is the only adapter that improves with r.
- **Done when: NOT met** — fa beats none in **3/5** sessions at every r (loses on 09-29 and 09-30). Without 09-30 it would be 3/4 (descriptive only; the rule is as written).
- Diagnostics: stable-set iterations median 2 (max 5); channels unstable in ≥ 59/60 fits: elec50, elec55, elec56, elec64, elec91. ‖O − I‖_F median 2.76 is not a drift measure (FA loadings are identified only up to rotation in each fit).
**What I found — b) MMD re-check (Gate A v2 thresholds; A3 200 seeds, A4 80 cells × 300 seeds, A5 1000 fits; optimiser converged in 100% of fits):**

| check | Gate A v2 (surrogate) | surrogate, same draws | **MMD (λ0 = 1e-3)** |
|---|---|---|---|
| A3 | PASS | PASS (harm 8/8, ≈0 24/24) | **FAIL** (harm 8/8, ≈0 16/24) |
| A4 | ρ 0.993, slope 0.955 | PASS (ρ 0.993, slope 0.951) | **FAIL** (ρ 0.547, slope 0.090) |
| A5 | AUROC 0.804 | PASS (AUROC 0.801) | **FAIL** (AUROC 0.552) |

- The matched surrogate reproduces Gate A, so the re-check setup is right; the failure is specific to the MMD fit.
- **A3:** absent cells stay exactly 0, but "weak, not read" shows harm 0.054–0.12 at every budget (CI excludes 0): the MMD fit couples the weak pattern into the **read** patterns (the surrogate's exact source means make that coupling exactly 0). "Weak, read" harm is smaller with MMD (0.059–0.130) than with the surrogate.
- **A4:** MMD harm is far smaller than the formula predicts (slope 0.09; |C| = 2: ρ 0.63 / slope 0.21; |C| = 4: ρ 0.51 / −0.01). The MMD fit moves much less (A5 median ‖A0‖_F 1.02 vs 3.13 for the surrogate) and its harm does not follow the surrogate's weak-support formula.
- **A5:** R flags harmful MMD fits barely above chance (AUROC 0.552); only 54% of MMD fits are harmful (surrogate 91%).
- **Verdict (rule fd901fa): the surrogate's Prop. 3 conclusions do NOT hold for D(A).**
**Run note (memory):** the first full re-check died when Windows ran out of memory (no outputs; 2-seed dry-run files deleted). Likely cause: every worker started a 16-thread BLAS pool; the main process, which loaded numpy before thread limits, committed 1,109 MB, against 223 MB for a 1-thread worker. Fix (no result change): OMP/MKL/OPENBLAS_NUM_THREADS = 1 in every worker (checked with threadpoolctl: 1 thread), workers rebuild their data from small indices, `--workers`, batches saved and skipped on re-run. A tiny run with 1 and 4 workers gave **byte-identical** outputs (all 7 files), and a re-run skipping saved batches gave an identical `recheck.txt`. Worker count: one worker peak 223 MB committed (192 MB working set), main 180 MB, free RAM 4,860 MB → 70% = 3,402 MB → **14 workers**. Full run: 18 min, worker peak 205 MB (commit 244 MB), all workers 1 BLAS thread.
**Decision:** both pre-registered outcomes are recorded as they are: FA done-when **not met**; MMD re-check **does not hold**. No rule change. Plan 13 is finished (parts 1 and 2). What this means for `score.py` (the linear harm estimate R is validated for the surrogate fit, not for the MMD adapter) is Wasif's decision.
**Evidence:** rules fd901fa; code 2329994; this entry's commit; `results/adapters_fa/` (fa_k_cv.csv, fits.csv, test_summary.csv, done_when.csv, verdict.txt, config.json); `results/mmd_recheck/` (batches/, a3.csv, a4_cells.csv, a5_fits.csv, recheck.txt, config.json, memory.json); figures `docs/figures/adapters_fa.png`, `docs/figures/mmd_recheck.png`
![FA](figures/adapters_fa.png)
![MMD re-check](figures/mmd_recheck.png)
**Thesis section affected:** Methods (FA stabilisation; simulation re-check), Results (full-coverage adaptation; simulation), Discussion (scope of the harm formula), Limitations
**Open questions:**
- Is the "weak, not read" harm caused by the MMD objective itself or by the finite source sample it matches (the surrogate uses exact source means)? A control would be the surrogate fitted to sampled source means.
- `score.py`: keep R for the surrogate-type update only, derive or calibrate a score for the MMD adapter, or rely on the method-agnostic score R_MA? (Decision for Wasif, before `score.py`.)
- MMD with λ0 = 1e-3 barely moves weakly excited patterns; is the low harm share (54%) a property of MMD, or of the median-distance bandwidth in 16 dimensions?

## 2026-12-19 — MMD cause control: rule (written before running)
**Step:** control before `score.py` (`feat/mmd-cause`); simulator only, no real data.
**Question:** does Prop. 3 fail for the MMD adapter because of the **MMD objective itself**, or because MMD matches a **finite source sample** (100 points per calibrated direction from 30 simulated source trials), while the surrogate uses exact source means?
**Design:** A4 (the 80 diagonal cells, generator seed 2026, 300 seeds each) and A5 (1000 tuned-system fits) exactly as in the re-check (rule fd901fa; λ0 = 1e-3; kernel, bandwidth rule and optimiser unchanged), with a **larger MMD source sample**:
- **Multiple 3×**: 90 source trials and 300 points per calibrated direction. The first 100 points per direction are exactly the re-check's sample (same generator, same draws); the extra 2 × 100 points come from 2 × 30 extra source trials drawn from an independent per-fit generator (seed tag 99), so the calibration draws, the surrogate fit and R's inputs (Q_O, V_S, support weights) are identical to the re-check. Checked before this entry: at 1× the new code reproduces saved re-check rows exactly (max |diff| 0 for 8 A5 and 6 A4 fits); at 3× the surrogate and R inputs are unchanged and only the MMD fit changes.
- **Why 3×:** timing on a representative sample (80 A4 cells × 1 seed + 20 A5 fits, 1 thread): CPU ratio vs 1× = 1.41 (2×), 2.04 (3×), 3.46 (5×), 7.72 (10×). Scaled by the re-check's measured A4 + A5 time (902 s with 14 workers), the full run takes ≈ 21 / 31 / 52 / 116 min with 14 workers. With the worker count the RAM budget allows now (13: free RAM 4,874 MB, 70% = 3,412 MB, main 180 MB, worker peak 234 MB committed at 3×), 3× ≈ 33 min, the largest multiple near 30 minutes.
- **Reference (1×):** the saved re-check fits (`results/mmd_recheck/batches/`), same draws.
- **Runner:** the re-check's memory-safe runner (1 BLAS thread per worker, batches saved and skipped on re-run, 13 workers).
**Thresholds (Gate A v2, unchanged):** A4: Spearman ≥ 0.9 and slope through the origin of simulated on predicted in [0.8, 1.25]; A5: AUROC of R(A0_MMD) ≥ 0.7 (harmful = Δ²_O > 0).
**Verdict:** A4 and A5 both pass at 3× → **"finite-sample cause"**; both still fail → **"objective cause"**; one passes, one fails → reported descriptively. Also reported at 1× and 3×: median ‖A0_MMD‖_F (A5), A4 Spearman and slope (overall and by |C|), A5 share harmful.
**Caveat written in advance:** 3× is a modest increase; "objective cause" at 3× means "not fixed by tripling the source sample", and the 1× → 3× trend (direction and size of the change in slope and ‖A0‖) is reported with it.
**Evidence:** this entry's commit (before the run)
**Thesis section affected:** Results (simulation), Discussion (scope of the harm formula)
**Open questions:** —

## 2026-12-19 — MMD cause control: results — "objective cause"
**Step:** control before `score.py` (`feat/mmd-cause`), rule in ba2954d
**What I did:** `scripts/run_mmd_cause.py` (A4 80 cells × 300 seeds, A5 1000 fits, 3× MMD source sample, 13 workers, the re-check's memory-safe runner). The re-check script gained the `src_mult` option (1× reproduces saved rows exactly) and shared A4 scoring functions (`a4_table`, `rho_slope`, `a4_passes`); re-scoring the saved re-check batches with them gave byte-identical `recheck.txt`, `a3.csv`, `a4_cells.csv`, `a5_fits.csv` and figure. Run: 34 min; worker peak 202 MB working set / 253 MB committed; every worker 1 BLAS thread.
**What I found:** same draws confirmed (surrogate results identical to the re-check for all A4 and A5 fits).

| | surrogate | MMD 1× | **MMD 3×** |
|---|---|---|---|
| A4 Spearman (pass ≥ 0.9) | 0.993 | 0.547 | **0.586** |
| A4 slope (pass 0.8–1.25) | 0.951 | 0.090 | **0.063** |
| A4 \|C\| = 2: ρ / slope | | 0.63 / 0.21 | 0.67 / 0.17 |
| A4 \|C\| = 4: ρ / slope | | 0.51 / −0.01 | 0.51 / −0.02 |
| A5 AUROC (pass ≥ 0.7) | 0.801 | 0.552 | **0.532** |
| A5 share harmful | 91% | 54% | 43% |
| median ‖A0‖_F (A5) | 3.135 | 1.022 | **0.942** |

- Both A4 and A5 still fail at 3× → **VERDICT: "objective cause"** (not fixed by tripling the source sample).
- **Trend 1× → 3×:** the MMD update gets *smaller* (per-fit median change of ‖A0‖ −0.080; 3× below 1× in almost every A5 fit, panel C), the A4 slope moves *further* from 1 (0.090 → 0.063), the harmful share falls (54% → 43%) and AUROC falls (0.552 → 0.532); only Spearman rises slightly (0.547 → 0.586). More source data moves MMD *away* from the surrogate's behaviour, not towards it, so the gap is not a finite-sample artefact: the MMD objective (with the frozen λ0 and median-distance bandwidth) makes small, differently shaped updates that the surrogate's weak-support formula does not describe.
**Decision:** recorded as "objective cause". The A3 "weak, not read" coupling was not part of this control (A4 and A5 only, as specified). Next: `score.py`, with Wasif's decision on how to treat the MMD adapter.
**Evidence:** rule ba2954d; this entry's commit; `scripts/run_mmd_cause.py`; `results/mmd_cause/` (batches/, a4_cells.csv, a5_fits.csv, cause.txt, config.json, memory.json); figure `docs/figures/mmd_cause.png`
![MMD cause](figures/mmd_cause.png)
**Thesis section affected:** Results (simulation), Discussion (scope of the harm formula: it describes moment-matching updates, not kernel MMD)
**Open questions:**
- `score.py`: the linear R describes the surrogate (moment-matching) update; for MMD use the method-agnostic score, or a score derived for MMD? (Wasif)
- Would a larger bandwidth (closer to moment matching) bring MMD back under the formula? Not tested; it would be a new rule.

## 2026-12-19 — Decision: harm scores per adapter (option A)
**Decision (Wasif, 2026-12-19):** option A for `score.py`. The linear harm score **R** (eq:risk) is used only with a **mean-matching adapter**, where Gate A validated it. The method-agnostic score **R_MA** (eq:ma) is used for **MMD and FA**, and must first be validated in the simulator. A wider MMD bandwidth is left as future work. `feat/mmd-cause` merged into `main` (4c166a2).

## 2026-12-19 — score.py part 1: rule (written before computing)
**Step:** plan 14 part 1 (`feat/score`). Simulator + code; one descriptive real-data run (item a, development 8-direction cells only).
**eq:ma** copied verbatim from Methodology v5 (`main.tex` lines 388–394) into `docs/maths_note.md` §7:
R_MA = 1 / (|P_O| (V_S + ε)) · Σ_{x ∈ P_O} [ f(x)ᵀ H_C f(x) / (‖f(x)‖² + ε_w) ] · ‖ŷ_new(x) − ŷ_old(x)‖².
f(x) = the adapter's top 16 PCA patterns; P_O = individual source time bins of the omitted directions; V_S = mean squared source velocity; ŷ_old = no adaptation, ŷ_new = after the adapter.
**H_C (Wasif, 2026-12-19):** exactly Gate A's H_C, the same for R and R_MA: Û diag(τ / (n λ̂_j + τ)) Ûᵀ from the measured calibration direction means, n = r·|C| total calibration trials, τ = 0.08 / 20 (`simulate.support_weights`). No κ term (κ is only in the §5.4 expected-harm formula; maths note §5.6 point 1).
**a) New adapter `means`:** the closed-form trajectory-means fit of maths note §5.1, A0 = (Ĉ − Ŝ)(Ŝ + λ0′ I)⁻¹ (`simulate.fit_surrogate`), in the top 16 PCs (others pass through), with calibration direction × bin means (window bins) and the **source day's** direction × bin means for the calibrated directions. Ridge as Gate A's realistic (A5) systems: λ0′ = 0.01 × mean signal power, signal power = trace of the second moment of the source direction × bin means over all 8 directions / 16. Same `fit → predict` interface. Reported **descriptively** on the frozen 8-direction subsets (development test halves, R² and RMSE / SD) next to none / offset / mmd / fa (read from `results/adapters_fa/fits.csv`); no new done-when.
**b) `score.py`:** `R` (eq:risk; same code as Gate A's `simulate.harm_score`) for the means adapter; `r_ma` (eq:ma) for any adapter (needs only predictions). **ε_w units fix** (maths note decision 6): ε = 1e-8 V_S (velocity units, unchanged), ε_w = 1e-8 × mean_{x∈P_O} ‖f(x)‖² (pattern units).
**c) R_MA validation (simulator):** A4 (80 diagonal cells × 300 seeds) and A5 (1000 fits) with the **same draws as the MMD re-check** (both fits per draw: surrogate and MMD, λ0 = 1e-3). P_O, Q_O and V_S come from one source draw: in A5 it is the re-check's own `source_stats` draw (so R is identical to the re-check); in A4 (no R there before) it is drawn after the fits, leaving all earlier draws unchanged. Same draws checked against the saved re-check batches (Δ²_O for both fits; R in A5).
- **"R_MA usable" for an adapter** (Gate A v2 thresholds): A4 Spearman ≥ 0.9 between the per-cell mean R_MA and the per-cell mean simulated Δ²_O (80 cells, 300 seeds each), **and** A5 AUROC(R_MA) ≥ 0.7 with harmful = Δ²_O > 0. Slope through the origin of simulated Δ²_O on mean R_MA reported descriptively (R_MA may be on another scale). Judged separately for the surrogate and for MMD. No threshold changes after seeing results.
- Reported next to it (descriptive): the same statistics for R.
**d) Baselines to beat later (listed now):** update size ‖A‖_F; number of calibrated directions |C|; no-adaptation error (omitted-direction error of the frozen decoder). In the simulator A5 their AUROCs are reported descriptively (no-adaptation error = tr(W A* Q_O^tgt A*ᵀ Wᵀ)).
**Tests:** R reproduces the saved Gate A A5 R values for the surrogate (first fits regenerated with Gate A's generator); R_MA depends only on predictions (a change in A that leaves the predictions on P_O unchanged leaves R_MA unchanged); Prop. 1: a change in the null space of the calibration excitation leaves the calibration data term unchanged while R_MA rises by exactly the H_C-weighted prediction change; the means adapter recovers a known pattern-space shift.
**Runner:** the re-check's memory-safe runner (1 BLAS thread per worker, batches saved and skipped on re-run; workers chosen to keep total memory under 70% of free RAM).
**Evidence:** this entry's commit (before `score.py`)
**Thesis section affected:** Methods (harm scores; means adapter), Results (simulation: R_MA validation)
**Open questions:** —

## 2026-12-20 — score.py part 1: results — R_MA not usable (surrogate or MMD); means adapter descriptive
**Step:** plan 14 part 1 (`feat/score`), rule in 1a28b06
**What I did:**
- `src/irp/score.py`: `harm_score` (R, eq:risk; Gate A's code), `r_ma` (eq:ma), `ma_weights`, `support_weights` (Gate A's H_C, re-exported), baselines `update_size`, `no_adaptation_error`. ε_w = 1e-8 × mean ‖f(x)‖² (units fix, maths note decision 6).
- `adapters.make("means", ...)`: closed-form trajectory-means fit (§5.1) in the top 16 PCs, λ0′ = 0.01 × mean source signal power; keeps m_hat_ and n_ for H_C.
- `simulate.source_stats(..., return_points=True)` and `run_mmd_recheck.both_fits(..., with_ma=True)` (defaults unchanged; re-check re-scored from its saved batches: same verdict, figure unchanged).
- Tests (`tests/test_score.py`, 8): R equals Gate A's R on the same draws, bit for bit; R reproduces the maths-note worked example (0.082 / 0.0016); R_MA is unchanged by changes in A that leave predictions unchanged (W B = 0); Prop. 1: A + B P_N keeps the calibration data term (rel. < 1e-10) and R_MA(B P_N) equals the share-in-N-weighted mean of the omitted prediction change (τ → 0), weights 1 on N and 0 on well-supported patterns; ε_w scale-free; means adapter recovers a known pattern-space map (A = B to 1e-6, predictions = source) and uses only calibrated directions.
- `scripts/run_score_sim.py`: A4 80 × 300, A5 1000, 11 workers (free RAM 4,071 MB → 70% = 2,850 MB), 912 s, worker peak 241 MB committed, 1 BLAS thread. Same draws as the re-check confirmed (Δ²_O of both fits in A4 and A5, and R in A5, identical).
- `scripts/run_means_adapter.py`: means on the 60 development 8-direction subsets (none refitted as a check: max |ΔR²| 2e-16 vs `results/adapters_fa`).

**What I found — (c) R_MA validation (pass: A4 Spearman ≥ 0.9 and A5 AUROC ≥ 0.7):**

| | A4 Spearman | A4 slope (descr.) | A5 AUROC | Verdict |
|---|---|---|---|---|
| surrogate, **R_MA** | 0.696 | 12.27 | 0.753 | **NOT usable** (A4 fails) |
| surrogate, R (descr.) | 0.736 | 9.01 | 0.801 | — |
| MMD, **R_MA** | 0.402 | 5.78 | 0.474 | **NOT usable** (both fail) |
| MMD, R (descr.) | 0.515 | 11.15 | 0.552 | — |

Baselines, A5 AUROC (descriptive): surrogate — ‖A‖_F 0.685, fewer calibrated directions 0.682, no-adaptation error 0.148; MMD — ‖A‖_F 0.355, fewer directions 0.574, no-adaptation error 0.143. (No-adaptation error is *inversely* related to harm: large drift → adaptation helps.)

- For the surrogate R_MA ranks harmful fits nearly as well as R (0.753 vs 0.801) and better than the baselines, but per A4 cell it tracks the simulated Δ²_O with ρ 0.70 only.
- **Important for reading A4:** R itself gets ρ 0.736 on this criterion. Gate A's A4 compared the fixed §5.4 *formula* with simulated Δ²_O, never R; R measures the unchecked part of the update, not the net harm (gain − cost), so cells where a large unchecked change is also a needed correction score high but harm little (panel A). The rule's A4 criterion for R_MA is therefore one that Gate A's R would also fail. Recorded, not changed.
- For MMD neither score separates harmful fits (AUROC ≈ 0.5), consistent with the MMD re-check and cause control.

**(a) means adapter, development test halves, seed-mean R², mean over 5 sessions** (r = 1 / 2 / 4 / 6): means 0.290 / 0.332 / 0.363 / 0.364; none 0.297; offset 0.363–0.369; mmd 0.308–0.317; fa 0.355–0.398. Without 09-30: means 0.282 / 0.348 / 0.391 / 0.396 (none 0.288). Beats none in 1 / 3 / 3 / 3 of 5 sessions (loses on 09-29 and 09-30; on 09-30 it still does clearly better than offset / mmd / fa, e.g. 0.253 at r = 4 vs fa 0.182, offset 0.128). At r = 1 it is below none (ridge-dominated, noisy means). Descriptive; no done-when.
**Decision:** none here. R_MA as defined fails its pre-registered usability test for both fits. Open for Wasif before score.py part 2 (see questions).
**Evidence:** rule 1a28b06; this entry's commit; `src/irp/score.py`, `tests/test_score.py`, `scripts/run_score_sim.py`, `scripts/run_means_adapter.py`; `results/score_sim/` (batches/, a4_cells.csv, a5_fits.csv, score_sim.txt, config.json, memory.json), `results/means_adapter/` (fits.csv, test_summary.csv, summary.txt); figures `docs/figures/score_sim.png`, `docs/figures/means_adapter.png`
![score sim](figures/score_sim.png)
*Figure (score_sim.png): A, B — per-cell mean R_MA against simulated mean Δ²_O over the 80 A4 cells (surrogate, MMD); C — A5 ROC curves of R_MA (solid) and R (dotted). The "pass ≥ 0.9" in panels A and B is rule v1; under rule v2 (2026-12-20, below) A4 is descriptive and only panel C (AUROC ≥ 0.7) decides usability: surrogate R_MA usable, MMD R_MA not usable.*
![means adapter](figures/means_adapter.png)
**Thesis section affected:** Methods (harm scores, means adapter), Results (simulation: score validation; adapters table)
**Open questions:**
- R_MA fails A4 (ρ 0.70) for the surrogate while passing A5 (0.753); R also fails the same A4 criterion. Was the A4 criterion for a *risk* score meant to be against net Δ²_O (as written), or should a future rule test scores against the harmful/cost part only? Any change needs a new, dated rule (v2), not a re-read of this one.
- MMD: neither R nor R_MA works (AUROC ≈ 0.5). For RQ2 the MMD adapter may need to be reported as "no validated harm score" unless a new score is derived.
- Real-data wiring of R for the means adapter (lagged readout → W in 16-PC space, τ on real data) is part 2.

## 2026-12-20 — score.py part 1: rule v2 (specification fix, written AFTER seeing the results)
**Step:** plan 14 part 1 (`feat/score`); decided by Wasif 2026-12-20. Same pattern as Gate A v1 → v2.
**Why a fix:** rule v1 (1a28b06) required A4 Spearman ≥ 0.9 for R_MA. But A4 tests the **expected-harm formula** (§5.4) against simulated net harm Δ²_O; it was never a test of a score. A score measures the support-weighted size of the update's effect on omitted movements, not net harm (gain − cost), so it is not expected to rank A4 cells by net harm. Evidence: Gate A's own R, validated at Gate A, scores ρ 0.736 on the v1 A4 criterion. v1 therefore asked R_MA to pass a test R itself would fail — a specification error, not a property of R_MA.
**Written after seeing the results:** yes. v2 was written on 2026-12-20, after the v1 results (2cb6a64) were known. The v1 verdict stays in the log unchanged ("not usable" for both); v2 is reported next to it, never in place of it.
**Rule v2:** a harm score is **"usable"** for an adapter if it passes **A5: AUROC ≥ 0.7** (harmful = Δ²_O > 0) — the test R itself passed at Gate A (0.804; 0.801 on the re-check draws). A4 (Spearman, slope) is reported **descriptively**. Thresholds unchanged (Gate A v2); no new computing — v2 is applied to the saved results (`results/score_sim/`).
**Applied (no recomputation):**

| Adapter | R_MA A5 AUROC | v1 verdict | **v2 verdict** | A4 ρ / slope (descriptive) |
|---|---|---|---|---|
| surrogate (mean-matching) | 0.753 | not usable | **usable** | 0.696 / 12.27 |
| MMD | 0.474 | not usable | **not usable** | 0.402 / 5.78 |

For comparison (descriptive): R 0.801 (surrogate), 0.552 (MMD); best baseline for the surrogate ‖A‖_F 0.685.
**Decision:** for `score.py` part 2, R_MA is a validated score for mean-matching updates (next to R); for MMD there is still **no validated harm score**. FA has not been tested in the simulator (no simulated FA adapter); R_MA's use for FA rests on this v2 result for the surrogate only and must be stated as unvalidated for FA.
**Evidence:** v1 rule 1a28b06; v1 results 2cb6a64; this entry's commit; `results/score_sim/score_sim.txt`, `config.json`; figure `docs/figures/score_sim.png` (unchanged; caption above)
**Thesis section affected:** Methods (score validation rule, with the v1 → v2 history), Results (simulation)
**Open questions:** whether to validate R_MA for FA in the simulator (needs a simulated FA-type update) before RQ2.

## 2026-12-20 — score.py part 2: rule (real data, development sessions; written before running)
**Step:** plan 14 part 2 (`feat/score-real`). `feat/score` merged into `main` (708b41c).
**Data:** Chewie source 2016-09-27 + the 5 development sessions (09-28, 09-29, 09-30, 10-06, 10-07). Final sessions and Mihili are never read (`model.load` refuses final sessions; Mihili is not loaded). Frozen decoder (`results/model/chosen.json`: 53 kept channels, PCA 40, lags 0–3, ridge 100); frozen calibration subsets; test half = second chronological half of each session.

**a) W for real data (exact lagged reduction).** The decoder predicts ŷ_t = Σ_{l=0..3} W_l z_{t−l} + b, with W_l the (2 × 40) block of `coef_` for lag l. An adapter z ↦ (I + A) z on the top 16 PCs (every bin) changes the prediction by Σ_l W_l[:, :16] A z_{t−l,16}. So R uses the lagged points x̃_t = [z_t; …; z_{t−3}] (16 each) and W̃ = [W_0 … W_3] (2 × 64):
R(A) = tr(M̃ Q̃ M̃ᵀ) / (V_S + ε), M̃_l = W_l[:, :16] A H_C^½, Q̃ = second moment of the lagged omitted source points (64 × 64).
With H_C = I this is exactly the mean squared change of the omitted source predictions. Test `test_lagged_r_equals_exact_prediction_change` (constructed case, means adapter with a random pure linear A): R(1 + ε) equals the directly computed prediction change, rel. tolerance 1e-10; passes. Code: `score.lag_weights`, `score.lagged_moment`, `score.harm_score_lagged`.

**b) τ on real data (source day only).** Gate A: τ = σ²_ref / T (maths note §5.6: τ plays the role of σ_j²/T, one value for all components), with σ²_ref = 0.08 the middle of the simulated noise range, T = 20. Real data: σ²_ref → **σ̂²_src = 0.306**, the source day's single-trial noise variance of the 16 adapter PCs (residuals from the direction × window-bin means, pooled over 8 directions and 20 window bins, df-corrected, averaged over the 16 PCs; per PC 0.24–0.55). **τ = 0.306 / 20 = 0.0153**, fixed for all fits. No development-session data used. (For scale only: source 8-direction excitation eigenvalues 0.78 … 0.011.)

**Per-fit ingredients.** H_C = `support_weights(m̂, n, τ)`: m̂ = calibration direction × window-bin means of the 16-PC scores (measured, noisy), n = r·|C| total calibration trials, no κ term (as Gate A). P_O = all source-day trials of the omitted directions, window bins. V_S = mean ‖v‖² over all source window bins = 0.2249. ε = 1e-8 V_S, ε_w = 1e-8 × mean ‖f(x)‖² (part 1).
- **R** (eq:risk, lagged as in a) for `means` (validated) and `mmd` (descriptive, labelled unvalidated).
- **R_MA** (eq:ma): f(x) = 16-PC scores of the source bin x ∈ P_O; ŷ_new(x) = adapter applied to the source trial, ŷ_old(x) = frozen decoder; for every adapter.

**c) Harm (per fit).** On the test half, window bins: MSE = mean over bins of ‖v − v̂‖².
- **harm = (MSE_O(adapter) − MSE_O(none)) / V_S** over trials of the **omitted** directions; **harmful = harm > 0**.
- Also: represented-direction change (MSE_R(adapter) − MSE_R(none)) / V_S over trials of the calibrated directions; **deterioration frequency** = share of fits with harm > 0 (per adapter, per arrangement and r).

**d) Cells.** All frozen 2- and 4-direction subsets of the 5 development sessions: adjacent2 480, opposite2 240, adjacent4 480, spread4 120 = **1,320 fits per adapter** (264 per session; r ∈ {1, 2, 4, 6}, all rotations, seeds 0–2). The 60 8-direction subsets are reported for comparison only (represented change; no omitted directions, no harm, no scores).

**e) Adapters.** `means` is **primary** (R and R_MA validated in simulation: Gate A; part 1 rule v2). `offset`, `mmd` (λ0 = 1e-3 frozen), `fa` (k = 4, source day, part 2a settings): harm reported **descriptively**; their R_MA (and mmd's R) labelled **unvalidated** (MMD failed in simulation, FA never tested). `none` is the reference.

**f) Pre-registered test (primary = `means`).** A score "works on real data" if **pooled AUROC ≥ 0.7** (1,320 means fits, harmful = harm > 0) **and** the **lower end of a session-level bootstrap 95% CI > 0.5** (2,000 resamples of the sessions with replacement, all fits of each drawn session pooled, percentile interval, bootstrap seed 2026). Applied to R and R_MA separately.
- **Baselines, same test** (on the means fits): ‖A‖_F; number of calibrated directions (score = −|C|, fewer = riskier); no-adaptation error = MSE of the frozen decoder on the fit's own **calibration trials** / V_S (known at calibration time; higher = riskier). Pre-registered directions as stated; an AUROC < 0.5 is reported as it is.
- **Sensitivity (pre-registered):** every result is reported with all 5 sessions (primary verdict) and without 09-30 (4 sessions, same test). If the two verdicts differ, both are reported and the difference is stated; the primary verdict is not replaced.
- Descriptive, same statistics: R_MA for offset / mmd / fa; R for mmd; AUROC by arrangement and by r.
- **Added 2026-12-20 (Wasif, after approving the rule, before running; descriptive only, not part of the pass/fail test):** AUROC **within each session separately** (264 means fits per session) for R, R_MA and the baselines, to show whether the pooled AUROC is driven by differences between sessions.
- Caveats written now: with 5 (4) sessions the session bootstrap has few distinct resamples (126 for 5 sessions), so the CI is coarse. If a fit set has only harmful or only harmless fits, AUROC is undefined and reported as such. No threshold changes after seeing results.

**g) Run time and memory (timing test, 16 subsets of 09-28, outcomes not computed).** Per subset, fit + predicting the test session and the source day: none 0.01 s, offset 0.01 s, means 0.01 s, mmd 0.21 s, fa 0.03 s (≈ 0.27 s for all five; scores add little). Setup (source + decoder + source FA + one session) 1.3 s. 1,380 subsets ≈ 6–10 min on 1 worker; **one job per session (5 jobs) → ≈ 2–3 min with 5 workers**. Peak memory of one worker 236 MB working set / 265 MB committed; 5 workers + main ≈ 1.6 GB, under 70% of the current free RAM (7,139 MB → 4,997 MB). Runner: the memory-safe pattern of the re-check (1 BLAS thread per worker, one saved batch per session in `results/score_real/batches/`, skipped on re-run, progress printed); workers = min(5, what fits under 70% of free RAM at start).
**Outputs (planned):** `results/score_real/` (batches/, fits.csv, test.csv, summary.txt, config.json, memory.json), figures (ROC + bootstrap CI; harm by arrangement and r per adapter) copied to `docs/figures/`.
**Evidence:** this entry's commit (rule + `score.py` lagged R + its test), before any real-data harm or score is computed
**Thesis section affected:** Methods (harm scores on real data), Results (RQ2)
**Open questions:** —

## 2026-12-20 — score.py part 2: results — R and R_MA work on real data for the means adapter
**Step:** plan 14 part 2 (`feat/score-real`); rule aa18cec + per-session addition fe1f15d (both before running)
**What I did:** `scripts/run_score_real.py` (5 workers, one job per development session; 248 s; worker peak 273 MB working set / 301 MB committed; 1 BLAS thread). Source constants recomputed by code and matched the rule (σ̂² 0.3060, τ 0.01530, V_S 0.2249). 1,320 fits with omitted directions per adapter (264 per session) + 60 8-direction fits. MMD converged in 98.0% of fits. New: `score.source_noise_tau` (+ test). Final sessions and Mihili not read.
**What I found:**

*Harm (omitted test MSE change / V_S; > 0 = harmful):*

| | offset | **means** | mmd | fa |
|---|---|---|---|---|
| mean harm, all 5 | +0.040 | **+0.395** | +0.059 | +0.061 |
| deterioration frequency, all 5 | 62% | **89%** | 55% | 63% |
| mean represented change, all 5 | −0.143 | −0.152 | −0.092 | −0.059 |
| mean harm, without 09-30 | −0.027 | +0.389 | +0.002 | +0.003 |
| deterioration frequency, without 09-30 | 53% | 86% | 44% | 55% |

The means adapter helps the calibrated directions as much as offset (−0.15 V_S) but harms the omitted ones in 89% of fits (mean +0.40 V_S; 2-dir +0.45, 4-dir +0.33). Opposite2 and spread4 deteriorate less than adjacent arrangements for every adapter except means (figure, panel C). 8-direction fits (comparison): represented change offset −0.078, means −0.044, mmd −0.019, fa −0.091.

*Pre-registered test (means; works = pooled AUROC ≥ 0.7 and session-bootstrap CI lower end > 0.5):*

| Score | all 5: AUROC [95% CI] | without 09-30 |
|---|---|---|
| **R (means)** | **0.718 [0.632, 0.859] → WORKS** | 0.722 [0.635, 0.868] → WORKS |
| **R_MA (means)** | **0.771 [0.696, 0.901] → WORKS** | 0.777 [0.690, 0.914] → WORKS |
| ‖A‖_F | 0.698 [0.438, 0.752] | 0.692 [0.396, 0.756] |
| fewer directions (−\|C\|) | 0.613 [0.543, 0.774] | 0.612 [0.531, 0.775] |
| no-adaptation error (calibration) | 0.388 [0.212, 0.566] | 0.393 [0.183, 0.598] |

- **VERDICT:** R and R_MA both **work on real data** for the means adapter, in both the primary (5 sessions) and the sensitivity (without 09-30) analysis. R_MA is the best score; ‖A‖_F comes close in pooled AUROC (0.698) but its CI includes 0.5. Higher no-adaptation error goes with *less* harm (AUROC < 0.5), as in the simulator.
- **Per session (descriptive):** R 0.65 / 0.61 / 0.65 / 0.89 / 0.76 and R_MA 0.71 / 0.67 / 0.68 / 0.93 / 0.88 (09-28, 09-29, 09-30, 10-06, 10-07): above 0.5 in every session, so the pooled AUROC is not only a between-session effect. **Caveat:** 09-29 and 09-30 have only 1 and 3 harmless means fits of 264, so their per-session AUROCs rest on very few negatives (e.g. ‖A‖_F 0.08 in 09-29 is one fit).
- The bootstrap CIs are skewed (point estimate near the lower end) and coarse, as expected with 5 (4) sessions.
- *Unvalidated, descriptive:* R_MA for offset 0.505, fa 0.567; for mmd R_MA 0.718 [0.490, 0.794] and R 0.732 [0.519, 0.840] — near the bar on real data although both failed in simulation; not a validated result.
**Decision:** R and R_MA (means) pass the pre-registered real-data test on the development sessions. These settings (τ rule, lagged R, harm definition) are candidates for FROZEN.md (plan 17); nothing frozen here.
**Evidence:** rule aa18cec, fe1f15d; this entry's commit; `scripts/run_score_real.py`, `src/irp/score.py`; `results/score_real/` (batches/, fits.csv, test.csv, per_session_auroc.csv, deterioration.csv, summary.txt, config.json, memory.json); figure `docs/figures/score_real.png`
![score real](figures/score_real.png)
*Figure: A — ROC of the scores and baselines on the 1,320 means fits; B — pooled AUROC with session-bootstrap 95% CI (circle: 5 sessions, square: without 09-30), grey dots per session, dotted line 0.7; C — deterioration frequency by arrangement (mean over r), all adapters.*
**Thesis section affected:** Results (RQ2: harm score on real data; adapter harm), Discussion (means adapter trades omitted for represented accuracy)
**Open questions:**
- The means adapter is the most harmful adapter on omitted directions (89%); the score flags it well, which is the RQ3 starting point (`restrict.py`).
- mmd scores look usable on real data despite failing in simulation: worth a pre-registered test later, or leave as descriptive?

## 2026-12-20 — drift.py (plan 16, incl. analysis C): rule (written before computing)
**Step:** plan 16 (`feat/drift`). `feat/score-real` merged into `main` (4ec1f0c).
**Data:** Chewie source 2016-09-27 + the 5 development sessions; final sessions and Mihili are never read. Channel space = sqrt counts of the frozen decoder's **53 kept channels**.

**a) Drift.** Per session, M = trial-averaged sqrt counts per **direction × movement-period bin** (`is_movement`: onset → +500 ms, 10 bins) → (8, 10, 53). **Δ = M_dev − M_src.** Parts as in the drift-models step: **shared offset** = mean of Δ over the 8 directions (per bin, the same for every direction); **direction-dependent** = Δ − shared. Shares use the uncentred energy ‖·‖²_F over the 80 direction × bin points.

**b) Potent / null subspace (lags handled exactly).** The frozen decoder (center, PCA 40, lags 0–3, ridge 100) predicts ŷ_t = Σ_{l=0..3} G_l (x_{t−l} − μ) + b with **G_l = W_lᵀ C** (2 × 53), C = PCA components (40 × 53, scale 1 for "center"), W_l = lag-l block (40 × 2) of the ridge coefficients. A change Δ added to the activity changes the prediction at bin t by Σ_l G_l Δ_{t−l}.
- **Potent subspace** = row space of the stacked read-outs [G_0; G_1; G_2; G_3] (8 × 53): **dimension p = 8** (checked on the frozen decoder; only the decoder is read). **Null** = its orthogonal complement (45 dimensions). A pattern is null only if **no lag** can read it, so for **any** trajectory the potent part reproduces the decoder's prediction change exactly and the null part changes no prediction at any bin. Code: `irp.drift.lag_readouts`, `potent_basis`, `project`.
- **Test** (`tests/test_drift.py`, passes): random changes on every bin and trial of a synthetic day; decoder predictions with S + P_pot Δ equal those with S + Δ, and with S + P_null Δ equal those with S (atol 1e-9).
- Descriptive extra: the 2-dimensional **lag-summed** read-out span(Σ_l G_lᵀ), exact for changes that are constant over 4 consecutive bins (e.g. a slow offset).

**c) Potent share and chance levels.** Potent share = ‖P_pot Δ‖²_F / ‖Δ‖²_F.
- (i) **Uniform** chance: 1,000 random 8-dimensional subspaces, Haar-uniform in the 53-dim channel space (Gaussian 53 × 8, QR).
- (ii) **PRIMARY, covariance-matched** chance (alignment-index style, Elsayed et al. 2016): 1,000 random 8-dim subspaces spanned by columns U Λ^½ g, g ~ N(0, I), orthonormalised by QR, where U Λ Uᵀ = covariance of the **source day's single-trial movement-period bins** (all trials and directions, 53 channels, centred). Seed 2026, the same draws for every session and part.
- **Noise floor:** the same share for within-day split-half differences on the source day: M_src(A) − M_src(B), direction-balanced random halves (`trajectories.split_half_indices`), 20 splits (seeds 0–19), mean share reported (also ‖·‖_F of the floor vs ‖Δ‖_F).

**d) Verdict (primary chance, total Δ, no rule change after seeing results):** "**drift avoids the read-out**" if the potent share is below the 2.5th percentile of the covariance-matched chance in **≥ 4 of 5** sessions; "**drift is concentrated in the read-out**" if above the 97.5th percentile in ≥ 4 of 5; otherwise "**no preference**". The shared-offset and direction-dependent parts get the same comparison, **descriptive** only; uniform chance and the lag-summed read-out also descriptive.

**e) Principal angles (descriptive).** Source subspace = the decoder's top-16 and top-40 PCs; each development day: PCA (center) of its own sqrt counts over all 20 window bins, top-16 / top-40. Angles via `scipy.linalg.subspace_angles` (degrees); summary = mean and largest angle. Against within-day split-half angles: per day (source and each development day) PCA on each half of a direction-balanced random split (20 splits, seeds 0–19), mean over splits.

**f) Link to harm (descriptive, n = 5 sessions):** per session, potent share vs (1) the frozen decoder's test-half R² without adaptation (`results/adapters_fa/test_summary.csv`, adapter none) and (2) the mean harm of the means adapter over its 264 fits (`results/score_real/fits.csv`). Spearman ρ reported, no test.

**g) Within-day reversion (descriptive):** with the within-day step's blocks (4 contiguous blocks, `within_day.blocks`) and direction-balanced movement-bin offsets (`within_day.balanced_mean`), earlier = m_b1 − m_src, change = m_b4 − m_b2 (the control without a shared block). Reversion fraction in subspace X = −⟨P_X change, P_X earlier⟩ / ‖P_X earlier‖² (1 = full return to the source), for X = potent and null, per session; also the potent share of the change.

**h) Added 2026-12-20 (Wasif, after approving the rule, before running; descriptive only, not part of the verdict):** potent share of the **source day's own activity variance**, to compare the drift's potent share with how much of normal activity the decoder reads: (1) **trial means**: the 80 direction × movement-bin means M_src, centred over the 80 points; (2) **single trials**: all single-trial movement-period bins, centred (= tr(Bᵀ Σ B) / tr Σ with Σ the covariance used for the primary chance). Also reported against the same two chance levels.

**Run time / memory:** one pass over 6 sessions, 1,000 random subspaces × 3 parts × 5 sessions; expected < 2 min, one process (< 1 GB). Outputs: `results/drift/` (shares.csv, chance.csv, angles.csv, link.csv, reversion.csv, summary.txt, config.json), figure `docs/figures/drift.png`.
**Evidence:** this entry's commit (rule + `src/irp/drift.py` + `tests/test_drift.py`), before any drift is computed
**Thesis section affected:** Results (analysis C: potent/null drift; drift description), Discussion
**Open questions:** —

## 2026-12-20 — drift.py: results — "no preference" (drift is neither kept out of nor concentrated in the read-out)
**Step:** plan 16 incl. analysis C (`feat/drift`); rule 8457415 + addition h 8d0f5d4 (both before computing)
**What I did:** `src/irp/drift.py` (potent basis from all 4 lag read-outs, shares, split into parts, uniform and covariance-matched random subspaces, principal angles, verdict, reversion; 3 tests) and `scripts/run_drift.py` (one process, seconds). Chewie source + 5 development sessions; final and Mihili not read. Potent subspace p = 8 of 53 channels.
**What I found** (sessions 09-28 / 09-29 / 09-30 / 10-06 / 10-07):
- **Potent share of total drift:** 0.216 / 0.203 / 0.156 / 0.145 / 0.169. Covariance-matched chance (primary) median 0.14–0.22, 95% range e.g. 0.090–0.285 (09-28); observed percentiles **80.5 / 64.9 / 59.5 / 10.9 / 41.5**. Below 2.5th: 0/5; above 97.5th: 0/5 → **VERDICT: "no preference"**.
- *Descriptive:* uniform chance median ≈ 0.145 (p/53 = 0.151); total drift is at the 51st–90th percentile of uniform chance. **Shared offset:** 0.210 / 0.194 / 0.139 / 0.099 / 0.130 (cov. percentiles 79 / 64 / 57 / 6 / 32). **Direction-dependent part:** 0.235 / 0.249 / 0.272 / 0.310 / 0.349 (cov. percentiles 63 / 66 / 88 / **98 / 99**: above the 97.5th in 10-06 and 10-07; at the 100th percentile of uniform chance in every session). Lag-summed (2-dim) read-out holds only 0.02–0.05 of total drift.
- **Noise floor** (source split halves): potent share 0.166 (total), norm 11.9 vs drift norms 24.3–38.1. The direction-dependent part is close to the noise level (norm 11.7–14.7 vs floor 11.1; the split-half floor overstates the cross-day noise by about √2, so expected noise ≈ 7.9), so its higher potent share should be read with care. The shared offset (norm 21–36 vs floor 4.2) is clearly above noise.
- **Source activity in the potent subspace (h):** trial-mean variance **0.445** (cov-matched chance 0.271–0.459; uniform 0.108–0.206); single-trial variance 0.233 (cov-matched 0.210–0.267). The decoder reads about 45% of normal direction-related activity, but only **15–22% of the drift**: drift is much less "readable" than tuned activity, yet no less than activity-shaped random directions.
- **Principal angles** (mean): top-16 source vs day 42–50° vs within-day halves 14–18°; top-40 16–18° vs 1.5–5.4°. Largest angles ≈ 88–90° in every session (at least one source direction almost absent on the new day). The PCA subspace changes far more than its split-half noise.
- **Link to harm (n = 5):** Spearman potent share vs none R² −0.40; vs mean harm of the means adapter 0.00. 09-28 has the largest potent share and the lowest R² (0.096) but the lowest means harm (0.11). No pattern claimed.
- **Within-day reversion** (b4 − b2 vs b1 − source): total 0.18 / 0.06 / 0.07 / 0.03 / 0.05 — small. Null 0.19 / 0.08 / 0.08 / 0.03 / 0.06; potent 0.12 / −0.03 / 0.04 / 0.06 / 0.01. The partial return happens **slightly more in the null part** (4/5 sessions), i.e. mostly in activity the decoder does not read.
**Decision:** analysis C verdict "no preference" (pre-registered). Day-to-day drift is mostly a shared offset, and the share of it that the decoder reads is what chance predicts: it is neither hidden from the decoder nor concentrated in its read-out. No change to CLAUDE.md, build order or frozen settings.
**Evidence:** rule 8457415, 8d0f5d4; this entry's commit; `scripts/run_drift.py`, `src/irp/drift.py`, `tests/test_drift.py`; `results/drift/` (shares.csv, chance.csv, noise_floor.csv, source_variance.csv, angles.csv, link.csv, reversion.csv, summary.txt, config.json); figure `docs/figures/drift.png`
![drift](figures/drift.png)
*Figure: A — potent share of drift per session (black total, blue shared offset, orange direction-dependent) with the covariance-matched 95% chance range (bars) and uniform-chance median (dash); lines: noise floor and source variance shares. B — mean principal angles, source vs day and within-day halves. C — potent share vs mean harm (means) and no-adaptation R². D — within-day reversion in potent vs null parts.*
**Thesis section affected:** Results (analysis C, drift description), Discussion (why adaptation is needed; why omitted-direction harm is possible)
**Open questions:** the direction-dependent drift sits high in the potent subspace in 10-06 and 10-07 (descriptive, near noise level). Worth a noise-corrected (independent-halves cross-product) share before the thesis?

## 2026-12-20 — Noise-corrected potent share: rule (written before computing)
**Step:** follow-up to drift.py (`feat/drift-nc`). `feat/drift` merged into `main` (064c393). Chewie source + 5 development sessions; final and Mihili never read.
**Why:** drift.py's direction-dependent part is close to the noise level, and noise pulls an uncorrected share towards chance; its high potent share in 10-06 / 10-07 needs a noise-free estimate.
**Data per session:** per-trial movement-period activity T (trials × 10 movement bins × 53 channels, sqrt counts of the frozen decoder's kept channels), as in drift.py.
**Independent halves:** on both the source day and the session, trials are split randomly into two halves within each direction (`trajectories.split_half_indices`, one trial dropped if odd); **100 splits**, split i uses seed 2026 + i on both days. D_A = M_dev(A) − M_src(A), D_B = M_dev(B) − M_src(B), each (8 directions × 10 bins × 53).
**Corrected energy / share:** K = mean over the 100 splits of the symmetrised cross-moment (D_Aᵀ D_B + D_Bᵀ D_A)/2 (53 × 53, summed over the 80 direction × bin points). Noise-corrected energy in a subspace with basis B: E(B) = tr(Bᵀ K B) = mean ⟨D_A, P D_B⟩; total E = tr(K) = mean ⟨D_A, D_B⟩. **Corrected potent share = E(B_pot) / E**: numerator and denominator are each averaged over the splits before dividing (stated now: the per-split ratio is unstable when ⟨D_A, D_B⟩ is near 0, which is the case to be tested; the mean of per-split ratios is reported descriptively). B_pot = drift.py's 8-dimensional potent subspace (all 4 lags).
**Parts:** the same for the shared offset (D averaged over directions, per bin) and the direction-dependent part (D − shared), with the same B_pot.
**Bootstrap 95% CI over trials:** 1,000 resamples (seed 2026); in each, the same 100 splits, and the trials of every half are resampled with replacement inside that half (halves stay independent, no trial in both); K recomputed; percentile interval of the share and of E.
**Chance:** the same corrected share for the 1,000 covariance-matched random 8-dim subspaces of drift.py (`drift.random_bases(53, 8, 1000, seed 2026, cov = source single-trial movement-bin covariance)`, identical draws).
**Verdict (primary = direction-dependent part; same rule as drift.py; no change after seeing results):** "**concentrated in the read-out**" if the corrected share is above the 97.5th percentile of the chance shares in **≥ 4 of 5** sessions; "**avoids the read-out**" if below the 2.5th in ≥ 4 of 5; otherwise "**no preference**". Total drift and shared offset reported with the same comparison (descriptive). 10-06 and 10-07 are reported individually; they count like the other sessions in the 4/5 rule and get no extra weight.
**Signal check:** corrected energy E of the direction-dependent part with its bootstrap CI; "**signal present**" in a session if the CI lower end > 0. Ratio E / uncorrected energy (mean ‖D_A‖²) reported (share of the direction part that is signal). If the signal is not present in a session, its share is reported but flagged as not interpretable.
**Tests** (`tests/test_drift.py`, synthetic, pass before this entry): pure noise → corrected energy < 5% of the uncorrected energy; a known signal with a known share in a known 3-dim subspace → corrected share within 0.05 of the truth, while the uncorrected share is pulled towards p / n.
**Run time / memory:** one split 1.4 ms; 100 splits × (1 + 1,000 bootstrap) × 5 sessions ≈ 12 min in one process; run with the memory-safe pattern (1 BLAS thread per worker, one worker per session, ≤ 5 workers within 70% of free RAM, one saved batch per session, skipped on re-run) ≈ 3 min.
**Outputs:** `results/drift_nc/` (batches/, shares.csv, boot.csv, chance.csv, summary.txt, config.json, memory.json), figure `docs/figures/drift_nc.png`.
**Evidence:** this entry's commit (rule + functions + tests), before any computation on real data
**Thesis section affected:** Results (analysis C), Methods (noise correction)
**Open questions:** —

## 2026-12-20 — Noise-corrected potent share: results — "no preference" (direction part high only in 10-06 / 10-07)
**Step:** follow-up to drift.py (`feat/drift-nc`), rule bd4e2ea
**What I did:** `scripts/run_drift_nc.py` (5 workers, one per session, 1 BLAS thread, worker peak ≈ 240 MB committed, ≈ 3 min); `irp.drift`: `cross_moment`, `corrected_energy`, `corrected_share`, `half_drifts`, `bootstrap_weights` (4 tests on synthetic data).
**Implementation fix of the bootstrap (after the first run; affects only the CIs and the "signal present" check):** the first run resampled each half independently **inside every one of the 100 splits**, so averaging over the splits averaged the resampling noise away and the CIs measured the uncertainty of an average of 100 independent resamples, not of the finite trial set: direction-part CI widths 0.006–0.009 (implausibly narrow). Fixed: one bootstrap resample of the trials per repetition (per-trial multiplicities within each direction on each day, `drift.bootstrap_weights`), reused in all 100 splits; each trial stays in one half, so halves stay independent. Re-run: point shares identical (as they must be; they do not use the bootstrap), CIs ≈ 10× wider. The first run's outputs are kept in `results/drift_nc_v1_invalid_ci/` and are not reported. The verdict and the point estimates did not depend on this fix; "signal present" is 5/5 under both.
**What I found** (09-28 / 09-29 / 09-30 / 10-06 / 10-07; corrected share [trial-bootstrap 95% CI], percentile of covariance-matched chance):
- **Direction-dependent part (primary):** 0.291 [0.253, 0.329] pct 74.2; 0.291 [0.266, 0.318] pct 72.8; 0.318 [0.291, 0.346] pct 91.1; **0.366 [0.338, 0.396] pct 98.8**; **0.417 [0.390, 0.442] pct 99.3**. Above the 97.5th percentile in 2/5, below the 2.5th in 0/5 → **VERDICT: "no preference"**. All 5 are above the chance median (72.8–99.3th percentile), and the noise correction raised every share (uncorrected 0.235–0.349): the direction-dependent drift leans towards the read-out, clearly so only at 9–10 days.
- **Signal present** in the direction-dependent part in 5/5 sessions (corrected energy 78 / 109 / 129 / 128 / 156, CI lower ends 70–146 > 0); signal = 39 / 48 / 53 / 54 / 56% of the uncorrected energy (rest is noise), growing with days since source.
- **Total drift:** 0.223 / 0.206 / 0.155 / 0.142 / 0.169 (pct 82 / 66 / 60 / 11 / 42) — no preference (as drift.py). **Shared offset:** 0.211 / 0.194 / 0.138 / 0.099 / 0.129 (pct 80 / 64 / 57 / 5.7 / 32) — no preference; 96–99% of its energy is signal.
- Mean of per-split ratios equals the ratio of means to 3 decimals in every cell.
**Decision:** pre-registered verdict "no preference" stands for the direction-dependent part. Descriptively: at 9–10 days the direction-dependent drift (a small part of the total, 13–14% of corrected energy) is concentrated in the read-out beyond chance; the dominant shared offset is not.
**Evidence:** rule bd4e2ea; this entry's commit; `scripts/run_drift_nc.py`; `results/drift_nc/` (batches/, shares.csv, boot.csv, chance.csv, summary.txt, config.json, memory.json); first-run outputs `results/drift_nc_v1_invalid_ci/` (not reported); figure `docs/figures/drift_nc.png`
![drift nc](figures/drift_nc.png)
*Figure: A — noise-corrected potent share per session and part with trial-bootstrap 95% CI, against the covariance-matched 95% chance range (bars). B — corrected energy of the direction-dependent part [CI] vs its uncorrected energy.*
**Thesis section affected:** Results (analysis C), Methods (noise correction, bootstrap)
**Open questions:** does the direction-dependent drift's lean towards the read-out keep growing with days? Only testable on the final sessions (after FROZEN.md) or on Mihili.

## 2026-12-20 — restrict.py (plan 15, RQ3): rule (written before running)
**Step:** plan 15 (`feat/restrict`). `feat/drift-nc` merged into `main` (4c4d536). Chewie source + 5 development sessions; final and Mihili never read. Adapter: **means only** (the one R is validated for); MMD and FA are not penalised in this step. Follows Methodology v5 (eq:fitg; Table "Baselines and controls"; Table "Settings and tuning"; success criterion "Penalty (RQ3)").

**a) Selective penalty.** A_γ = argmin_A [D(A) + λ0′ ‖A‖_F² + γ R(A)] (eq:fitg). D(A) = the means adapter's data term (mean over calibration direction × window-bin points, top 16 PCs, of ‖(I + A) m̂ − m_src‖²); λ0′ = the means adapter's ridge = **0.0018** (0.01 × mean source signal power; source day only, the same for every fit); R = the lagged real-data R of `score.harm_score_lagged` (τ = 0.0153, H_C from the measured calibration means, n = r·|C|, Q̃ from the omitted directions' source trials, V_S = 0.2249) — exactly as in score.py part 2.
- **Solver (closed form):** every penalty is quadratic, P(A) = aᵀGa with a = vec(A) (column-major); R: G = Jᵀ(Q̃ ⊗ I₂)J/(V_S + ε), J = [H^½ ⊗ W_0; …; H^½ ⊗ W_3]. Then **(S ⊗ I + λ0′ I + γG) a = vec(C − S)**, S = m̂ᵀm̂/N, C = m_srcᵀm̂/N (256 × 256 linear system). Code: `irp.restrict.fit_penalized`, `quad_r`, `quad_support`.
- **Tests** (`tests/test_restrict.py`, pass): the quadratic forms equal R (lagged) and ‖A H^½‖² (rel. 1e-10); **γ = 0 gives exactly A0** (= `simulate.fit_surrogate`, atol 1e-12); along a γ grid (0, 1e-6 … 1e2), **R(A_γ) never increases** and falls below 1% of R(A0); the fast prediction change Σ_l W_l A z_{t−l} equals the adapter's own prediction change (atol 1e-10).
- 8-direction subsets: no omitted directions, so R is undefined and A_γ = A0 (v5); they are not part of RQ3.

**b) Methods compared** (each a closed-form fit on the same calibration data):
1. **none** (A = 0); 2. **A0** (means adapter, λ0′); 3. **fixed regularisation**: λ0 ∈ grid (γ = 0); 4. **uniform shrinkage** ρA0; 5. **selective** A_γ (penalty R); 6. **support-only**: penalty ‖A H_C^½‖_F² (H_C without W and Q_O); 7. **sensitivity-only**: penalty R with H_C = I (W and Q_O without H_C).

**c) Grids (log, 13 values each, equal budget) and tuning.**
- **Penalty grids** are scaled by each penalty's typical curvature so that all three cover the same range relative to the ridge: γ_P ∈ {0} ∪ {λ0′ / Ĝ_P × 10^c : c = −2, −1.5, …, 3.5}, with Ĝ_P = median largest eigenvalue of G_P measured in the timing test (calibration-side quantities only, no outcomes): **Ĝ_R = 0.030, Ĝ_support = 0.145, Ĝ_sensitivity = 0.918**. (Data-term curvature for reference: largest eigenvalue of S ≈ 2.5.)
- **Fixed regularisation:** λ0 ∈ λ0′ × {10^0, 10^0.5, …, 10^6} (10^0 = A0).
- **Shrinkage:** ρ ∈ {0} ∪ {10^−2.75, 10^−2.5, …, 10^0} (ρ = 1 = A0, ρ = 0 = none).
- **Tuning = leave-one-session-out over the 5 development sessions**, the same for every method: for held-out session s, each method's grid value is the one with the lowest **mean E_O over all 2- and 4-direction fits of the other 4 sessions** (their test halves). That value is then applied to every fit of session s. **What each choice may see:** the other 4 sessions' calibration fits and test-half errors; of session s, only its own calibration trials (to fit A). Session s's test half is used only for its reported outcome, never for any choice. τ, λ0′ and the decoder are fixed (no tuning here).

**d) Outcomes and pilot criterion.** Fits: the frozen 2- and 4-direction subsets of the 5 development sessions (adjacent2 480, opposite2 240, adjacent4 480, spread4 120 = 1,320 fits). On the test half (window bins), with the source velocity SD (`dec.vel_sd_`):
- **E_O** = mean over the omitted directions (equal weight) of each direction's RMSE / vel_sd (v5: RMSE, directions weighted equally); **E_C** (represented, the plan's E_R) = the same over the calibrated directions. Predictions = frozen decoder + Σ_l W_l A z_{t−l} (exact).
- **Per held-out session:** Δ_s = mean over its 264 fits of E_O(A_γ) − E_O(ρA0), each with its LOSO-tuned value.
- **Pilot criterion (development data; the real test is on the final sessions after FROZEN.md):** PASS if (1) the mean of Δ_s over sessions < 0 **and** its session-level bootstrap 95% CI (10,000 resamples of the sessions with replacement, percentile, seed 2026) excludes 0, **and** (2) mean E_C(A_γ) ≤ 1.05 × mean E_C(ρA0) (means over sessions of per-session means).
- **Do the single-ingredient controls do as well?** (descriptive): the same Δ and CI for support-only − A_γ, sensitivity-only − A_γ and fixed-λ0 − A_γ ("as well" = CI includes 0 or favours the control). Also reported: none, A0, every method's E_O and E_C per session, by arrangement and r, and deterioration frequency (E_O above none's).
- **Sensitivity (pre-registered):** everything repeated **without 09-30**, i.e. LOSO over 4 sessions with 09-30 removed from tuning and evaluation, 4-session bootstrap. The 5-session result is the primary verdict; the two are reported together.
- Tuned values are reported per held-out session; a value at the edge of its grid is flagged (grids are not extended after seeing results). With 5 (4) sessions the session bootstrap is coarse.

**Added 2026-12-20 (Wasif, after approving the rule, before running; descriptive only, not part of pass/fail):** (1) **all outcomes** (E_O, E_C, Δ vs shrinkage, every method) are also reported **split by calibration layout** (adjacent2, opposite2, adjacent4, spread4) and **by r**, to compare with the calibration-geometry prediction; (2) the **tuned γ / ρ / λ0** (and support-only / sensitivity-only γ) chosen for each held-out session are reported, and **flagged if they differ across held-out sessions by more than one grid step** (max − min grid index > 1).

**e) Run time / memory (timing test, 16 subsets of 09-28, no outcomes):** one closed-form solve 0.67 ms; per fit ≈ 13 × 5 grid fits + 1 + errors ≈ 0.1–0.2 s → 1,320 fits ≈ 3–4 min in one process; run with the memory-safe pattern (one worker per session, ≤ 5 workers within 70% of free RAM (5,665 MB now), 1 BLAS thread, one saved batch per session, skipped on re-run) ≈ 1 min; worker ≈ 300 MB. Outputs: `results/restrict/` (batches/, fits.csv, tuning.csv, outcomes.csv, criterion.csv, summary.txt, config.json, memory.json), figure `docs/figures/restrict.png`.
**Evidence:** this entry's commit (rule + `src/irp/restrict.py` + tests), before any restricted fit is evaluated
**Thesis section affected:** Methods (selective penalty, controls, tuning), Results (RQ3 pilot)
**Open questions:** —

## 2026-12-20 — restrict.py (plan 15, RQ3): results — pilot criterion FAIL
**What I did:** ran `scripts/run_restrict.py --workers 5` under the rule above (and its two descriptive additions): 1,320 development fits (2- and 4-direction) × 2,211 configurations (7 methods and their grids), all closed-form; leave-one-session-out tuning; criterion, controls, outcomes by layout and r, tuned values. Chewie source + 5 development sessions only; final and Mihili never read.
**Why:** RQ3 pilot (Methodology v5 "Penalty (RQ3)").
**Implementation fix (after the first run, logged openly):** the first analysis pivoted fits on (session, cell) only, so fits with the same cell but different arrangement / rotation / seed were averaged together before the session means were taken. Fixed by keying each fit on (session, cell, arrangement, rotation, seed), with an assert that there is one row per fit (1,320). The per-fit grid results were unaffected; Δ went from +0.0617 [−0.0556, +0.1603] to **+0.0612 [−0.0560, +0.1599]** and the verdict did not change. Panel D labels were moved apart (cosmetic).
**What I found (E = omitted/represented RMSE / source velocity SD; means over held-out sessions):**

| method | E_O | E_C | deterioration (E_O > none) |
|---|---|---|---|
| none | 1.227 | 1.227 | — |
| A0 | 1.506 | 1.106 | 89% |
| fixed λ0 | 1.239 | 1.229 | 49% |
| shrinkage ρA0 | 1.234 | 1.218 | 52% |
| **selective A_γ** | 1.295 | 1.134 | 64% |
| support-only | 1.296 | 1.126 | 62% |
| sensitivity-only | 1.276 | 1.159 | 61% |

- **Criterion (5 sessions):** Δ = E_O(selective) − E_O(shrinkage) = **+0.061 [−0.056, +0.160]**, so part 1 is **not met** (the sign is the wrong way and the CI includes 0). E_C ratio selective/shrinkage = 0.931, so part 2 is met. **FAIL.**
- **Without 09-30:** Δ = +0.029 [−0.098, +0.136]; E_C ratio 0.907. **FAIL.**
- **Per session:** the selective penalty beats shrinkage only in **09-28** (1.224 vs 1.379, where no adaptation is itself worst); it loses in 09-29, 09-30 and 10-07 (by 0.08–0.19) and ties in 10-06.
- **Ingredients:** support-only ≈ selective (+0.001 [−0.002, +0.005]). Sensitivity-only is slightly *better* than selective (−0.019 [−0.034, −0.005]; without 09-30, −0.023 [−0.038, −0.005]). So the support weighting H_C adds nothing here.
- **Every penalised method is far better than A0** (A0 − selective = +0.211 [+0.173, +0.247]). The penalty does what it is built for, cutting R(A_γ) to a median 1.5% of R(A0) at the largest γ, but on these sessions that is not enough to beat simply not adapting (none − selective = −0.068 [−0.173, +0.055]).
- **Tuned values (addition 2):** all three penalties pick the **top grid edge (index 12) in every held-out session** (spread 0, no >1-step flag, but at the edge). Pooled E_O still falls at the edge (selective 1.315 → 1.295 over the last two steps). Fixed λ0 picks 8/8/12/12/12 (spread 4 → **flag**); shrinkage ρ picks 0/8/7/0/7 (spread 8 → **flag**; ρ = 0, i.e. no adaptation, for 09-28 and 10-06). As the rule says, grids are not extended after seeing results.
- **By layout (addition 1, E_O):**
  - adjacent2: selective 1.312, shrinkage 1.235, A0 1.585;
  - opposite2: selective 1.245, shrinkage 1.231;
  - adjacent4: selective 1.324, shrinkage 1.236, A0 1.527;
  - **spread4**: selective **1.210**, shrinkage 1.225, A0 1.224, none 1.227. This is the only layout where the penalty beats shrinkage and none (support-only 1.203).
  - This matches the calibration-geometry prediction: adjacent layouts (one-sided coverage) give the most A0 harm and the hardest restriction problem; spread coverage gives the least.
- **By r:** E_O(selective) falls slowly with trials per direction (1.302 at r = 1 → 1.288 at r = 6); A0 falls more (1.560 → 1.456). Shrinkage stays ≈ 1.233 at every r.
- **E_C:** the penalised methods keep most of the represented-direction gain (selective 1.134 vs A0 1.106, none 1.227); shrinkage and fixed λ0 give most of it up (1.218, 1.229).
- Run time 23 s with 5 workers; worker peak ≈ 230 MB; 1 BLAS thread.

**Decision:** none yet. The pre-registered RQ3 pilot criterion fails on development data (all 5 sessions and without 09-30). Reported as a null result; the rule is not changed. Possible next steps, for Wasif and the supervisor to decide (none taken):
- report it as is;
- a v2 rule with a wider penalty grid, which must be logged as written after these results;
- move on to Gate B with the selective penalty as a negative finding.

**Evidence:** `scripts/run_restrict.py`, `src/irp/restrict.py`, `tests/test_restrict.py`; `results/restrict/` (summary.txt, criterion.csv, controls.csv, outcomes.csv, by_layout.csv, tuning.csv, fits.csv, memory.json); `docs/figures/restrict.png`.
![restrict](figures/restrict.png)
*A: E_O per held-out session (LOSO-tuned). B: E_O(control) − E_O(selective), session bootstrap 95% CI (filled: 5 sessions; open: without 09-30); > 0 favours selective. C: E_O by layout. D: E_C vs E_O.*
**Thesis section affected:** Results (RQ3 pilot), Discussion (when the penalty fails; ingredient controls)
**Open questions:** Does the penalty need a larger γ (an edge choice everywhere)? Why does support weighting add nothing over sensitivity alone? Is spread4 the only regime where restriction is worthwhile?

## 2026-12-20 — restrict.py: γ → ∞ limits and trade-off curves (descriptive, added after the results)
**Decision (Wasif, 2026-12-20):** the pre-registered RQ3 pilot **FAIL is accepted as it is**: no rule v2, no wider grid. The two analyses below were **added after the results**. They are descriptive only, with no pass/fail, and change no verdict.
**What I did:** `scripts/run_restrict_tradeoff.py --workers 5` (Chewie source + 5 development sessions; final and Mihili never read).
1. **γ → ∞ limits.** For every fit and each penalty I computed the limit directly (`restrict.fit_limit`): the minimiser of D(A) + λ0′‖A‖² on the null space of the penalty matrix G (eigenvalues ≤ 1e-9 × the largest). New test: the fit at finite γ converges to this limit, and the limit's read-out change W_l A_∞ is 0; for R with full-rank H_C and Q̃ the limit equals P·A0, where P projects onto the null space of the stacked read-out [W_0; …; W_3].
2. **Trade-off curves.** E_C against E_O across each method's whole grid (from `results/restrict/fits.csv`), pooled over the 5 sessions (all 1,320 fits) and per layout, with the γ → ∞ limits added.
   - **"Below the shrinkage curve"** is judged against the **exact** shrinkage curve, 101 values of ρ in [0, 1]. This is cheap because the prediction change is linear in ρ.
   - A point counts as below if **no** shrinkage point has both E_C ≤ its E_C and E_O ≤ its E_O (tolerance 1e-6). No interpolation is used.
   - *Two comparisons were tried and discarded before this one, logged openly.* (a) Interpolating along the 13-point ρ grid sorted by E_C. This is wrong because the shrinkage curve doubles back in E_C (its minimum is at ρ ≈ 0.56, not at A0), so the line zig-zags through A0 and made selective look "below" (pooled min −0.086). (b) Linear interpolation along the coarse-grid Pareto frontier. This was still wrong: in spread4 the frontier is a single point, and in adjacent2 a chord between ρ ≈ 0.56 and 1 lies above the true curve. Neither is reported.
- Also an implementation change: `run_restrict.py`'s per-session setup was moved into `session_context` / `fit_inputs` / `errors` so both scripts share it. Output check: the re-run 09-28 batch differs by ≤ 3e-15, and `summary.txt` is byte-identical.

**What I found:**
1. **The limits are exactly no adaptation for all three penalties.**
   - Selective and sensitivity-only: the null space has dimension 128 of 256 in every fit, and the limit is A_∞ = P·A0 (median ‖A_∞‖/‖A0‖ = 0.69). The update survives only in directions the decoder does not read, so the prediction change is 0 (largest |W_l A_∞| entry 1e-12).
   - Support-only: G is full rank (every h_j > 0), so A_∞ = 0.
   - So E_O and E_C of every limit equal no adaptation in every fit (largest difference 1e-12). Per session E_O = E_C: 09-28 1.379, 09-29 1.111, 09-30 1.159, 10-06 1.212, 10-07 1.271.
   - Why: in the limit the R penalty forbids any change in predictions, whatever H_C is. This is because H_C is invertible and Q̃ is full rank, so null(G) = {A : W_l A = 0 for every l} is the same for R and sensitivity-only. The support weights shape only the *path* to the limit, not the limit itself.
2. **Trade-off curves:**
   - **The selective curve does not lie below the shrinkage curve anywhere**: pooled, adjacent2, opposite2, adjacent4 and spread4 all have 0 points below. Its closest approach is its own γ → ∞ end (= none), which ties shrinkage at ρ = 0 (or is beaten by it: opposite2 by +0.004).
   - At matched E_C the selective curve sits above shrinkage. Pooled, at its last grid point (E_C 1.134) it has E_O 1.295, while the best shrinkage E_O at E_C ≤ 1.134 is 1.261 (exact curve)
   - In spread4, shrinkage at ρ ≈ 0.56 (E_C 1.171, E_O 1.178) beats every penalty point on both errors (selective's best: 1.202 / 1.210; min gap +0.032).
   - Sensitivity-only is never below shrinkage either.
   - **Support-only is slightly below** in adjacent2 only (4 points, by up to 0.011, near E_C 1.07). **Fixed λ0** is below in adjacent2 (5 points, up to 0.055; one point is left of anything shrinkage reaches), opposite2 (3 points, up to 0.003) and adjacent4 (2 points, 0.0003); pooled it is not below.
   - Interpretation (descriptive): on these sessions a smaller A0 (shrinkage) is a better use of the represented-direction gain than removing its read-out-visible part selectively.

**Decision:** none further. The RQ3 pilot result stands as a pre-registered null result; these analyses explain it and do not change it.
**Evidence:** `scripts/run_restrict_tradeoff.py`, `src/irp/restrict.py` (`fit_limit`), `tests/test_restrict.py` (limit test); `results/restrict/tradeoff/` (limits.csv, curves.csv, below.csv, summary.txt, memory.json); `docs/figures/restrict_tradeoff.png`.
![restrict trade-off](figures/restrict_tradeoff.png)
*A–E: E_C vs E_O over each method's grid (dots), pooled and per layout. Dotted blue = exact shrinkage curve (101 ρ). Square = none, diamond = A0. The γ → ∞ limits (×) lie exactly on the none square. F: E_O per session for none and the three limits (identical).*
**Thesis section affected:** Results (RQ3), Discussion (why the penalty fails: its limit is no adaptation; shrinkage dominates the trade-off)
**Open questions:** would a penalty that keeps part of the read-out change (e.g. R measured against a target rather than zero change) behave differently? Not planned.

## 2026-12-20 — Docs catch-up: status checklist, explainer 03 update, explainer 04
**Step:** docs only (`docs/catch-up-2026-12-20`). `feat/restrict` merged into `main` (718d5a0). No new computing; no rule, build order or frozen choice changed.
**What I did:**
- `CLAUDE.md` "Current status": ticked everything done since 17 Dec with merge commits: calib 30f1770, smoke test a64f234, ΔPD audit 945deb9, geometry 756ff7e, drift size de680f9, drift models d4e7e44, model.py 38b1d7b, adapters part 1 ae9500c (FAIL accepted), within-day drift 4162287, adapters part 2 6aac5a4 (FA FAIL; MMD re-check does not hold), MMD cause 4c166a2, score.py part 1 708b41c (rule v2 d9d8a6a), part 2 4ec1f0c, drift.py 064c393, noise-corrected share 4c4d536, restrict.py 718d5a0 (pilot FAIL accepted). "Now:" set to the Gate B / FROZEN.md planning step (plan 17). The explainer list in the plain-language section was updated (04 written, 03 updated); nothing else in CLAUDE.md changed.
- `docs/explained/03_neural_analyses.md`: new section "Update 2026-12-20" (U1 ΔPD audit, U2 calibration geometry, U3 drift size, U4 drift models, U5 within-day drift, U6 drift.py, U7 noise-corrected share), figures embedded, new viva questions; the earlier sections are unchanged.
- `docs/explained/04_core_pipeline.md` (new, same 10-part style): calibration subsets, decoder, adapters parts 1–2, MMD re-check and cause control, score.py parts 1–2, restrict.py with limits and trade-off curves; 10 existing figures embedded.
**Why:** CLAUDE.md requires an explainer at the end of each phase; B5 (plans 11–16) is finished up to the Gate B planning step.
**What I found:** all numbers were copied from the research-log entries above; no new numbers.
**Decision:** none.
**Evidence:** this entry's commit; `CLAUDE.md`, `docs/explained/03_neural_analyses.md`, `docs/explained/04_core_pipeline.md`
**Thesis section affected:** all B5 chapters (source text for Methods/Results drafts)
**Open questions:** Gate B / FROZEN.md: what to freeze given the accepted FAILs (adapter done-whens, RQ3 pilot) — to decide with the supervisor.

## 2026-12-20 — Plan 17: Gate B rule (written after the development results) and FROZEN.md draft
**Step:** plan 17 (`feat/frozen`), draft only. `docs/catch-up-2026-12-20` merged into `main` (9fd03a4). No final-session or Mihili data read; nothing computed except reading saved development results.
**What I did:**
- **Gate B rule, written AFTER the development results** (score.py part 2, merged 4ec1f0c, had already shown the harm): Gate B passes if omitted-direction harm of the primary `means` adapter is measurable on the 1,320 development fits: (1) deterioration frequency > 50%, (2) mean harm > 0 in ≥ 4 of 5 sessions, (3) session-bootstrap 95% interval of the session-level mean harm excludes 0.
- Applied (from `results/score_real/fits.csv`): deterioration **88.9%**, mean harm **+0.395 V_S**; per session mean harm 09-28 +0.110 / 09-29 +0.553 / 09-30 +0.419 / 10-06 +0.396 / 10-07 +0.498 (share harmful 61.7 / 99.6 / 98.9 / 89.8 / 93.9%) → 5 of 5 > 0; every session mean > 0, so every session resample has mean ≥ 0.110 and the interval is above 0. **Gate B PASSES** (tag `gate-B` only when FROZEN.md is approved and set to FROZEN).
- `FROZEN.md` **draft** (status DRAFT; replaces the two-line placeholder): data decisions and session roles, calibration subsets (SHA-256 704f9e79…), decoder hyperparameters, adapters (means primary; offset; mmd λ0 1e-3; fa k = 4; gain_offset not carried forward), harm definition, V_S and τ rules, R and R_MA, final pass rules (RQ2 copied from aa18cec; RQ3 from f8af39e), restriction values, the sensitivity ("09-30") rule, the final analysis plans A (drift) and B (harm, score, restriction), Mihili handling, Cycle-GAN moved to future work, and 7 open points.
- **Restriction values tuned on all 5 development sessions together** (read from `results/restrict/fits.csv`, lowest mean E_O): selective γ 189.7, support-only 39.26, sensitivity-only 6.201 (all at the top grid edge), fixed λ0 1,800 (edge, = 10⁶ λ0′), shrinkage ρ 0.0178 (index 5). Without 09-30: λ0 18, ρ 0.0562; penalties unchanged. Tuned shrinkage and fixed λ0 are practically no adaptation (E_O 1.2264 / 1.2266 vs none 1.2266).
**Why:** plan 17 requires a pilot gate and frozen settings before any final session is touched.
**Open points (in FROZEN.md §12, for Wasif):** (1) Methodology v5 names a different primary RQ2 test (AUROC difference vs unweighted prediction change) from the development rule; (2) scaling the "≥ 4 of 5" verdict counts to 6 and 10 sessions (proposed ≥ 5/6, ≥ 8/10); (3) transferring restriction values to Mihili as relative values; (4) Mihili PCA size if < 40 channels survive; (5) whether RQ3 stays in the final experiments given the near-no-adaptation control; (6) RQ1/RQ4 scope; (7) the guard on final sessions.
**Decision:** none yet; draft for review. CLAUDE.md not changed.
**Evidence:** this entry's commit; `FROZEN.md` (draft)
**Thesis section affected:** Methods (frozen settings, pre-registration), Results (Gate B)

## 2026-12-20 — Plan 17: decisions on the FROZEN.md open points
**Decision (Wasif, 2026-12-20; before any final-session or Mihili data is read):** the 7 open points of the FROZEN.md draft (a810c74, §12) are decided and written into the draft (§7, §8, §10, §12). FROZEN.md stays **DRAFT**: not marked FROZEN, no `gate-B` tag, final-session guard unchanged.
1. **RQ2, two separate claims:** (a) the score predicts harm: pooled AUROC ≥ 0.7 with session-level bootstrap CI lower end > 0.5 (the development rule aa18cec); (b) the Methodology v5 test: AUROC(score) − AUROC(unweighted prediction change), session-level bootstrap 95% CI above 0. **(b) was never piloted on development data.** For MMD and FA, R / R_MA are descriptive only (not validated); deep methods are future work.
2. **Session-count verdicts:** ≥ 5 of 6 (Chewie final), ≥ 8 of 10 (Mihili), replacing "≥ 4 of 5".
3. **Restriction values for Mihili:** relative to Mihili's own ridge λ0′ (λ0 = λ0′ × 10⁶; γ_P = λ0′/Ĝ_P × 10^3.5 with Chewie's Ĝ; ρ = 0.0178). On Chewie these give exactly the frozen values (189.7, 39.26, 6.201, 1,800).
4. **Mihili PCA size:** if fewer than 40 channels survive the 1 Hz drop, k = all kept channels.
5. **RQ3** stays the confirmatory test with the frozen values. Also frozen as descriptive analyses: trade-off curves against the exact shrinkage curve, γ → ∞ limits, results by layout and r.
6. **RQ1** = harm by layout and r + the calibration-geometry analysis; the layout comparison at equal budget is reported under RQ1. **RQ4** = future work.
7. The final-session guard is relaxed only in the commit that marks FROZEN.md frozen.
**Operational details I filled in for claim (b)** (not in Methodology v5; for Wasif to confirm when approving the freeze): unweighted prediction change U = mean over the omitted directions' source bins of ‖ŷ_new − ŷ_old‖² / (V_S + ε), i.e. R with H_C = I; the bootstrap reuses claim (a)'s 2,000 session resamples (seed 2026), paired across the two AUROCs, percentile interval.
**Evidence:** this entry's commit; `FROZEN.md` (draft, §12)
**Thesis section affected:** Methods (pre-registered final tests), Results (RQ1–RQ3 scope)
**Open questions:** final approval of FROZEN.md (then: status FROZEN, tag `gate-B`, guard relaxed in that same commit); CLAUDE.md build order (Gate C → future work) still to update.

## 2026-12-20 — Plan 17: FROZEN.md draft additions (exclusion rule, bug-fix policy, multiple tests) and CLAUDE.md draft
**Decision (Wasif, 2026-12-20; before any final-session or Mihili data is read).** FROZEN.md stays **DRAFT**: no tag, guard unchanged.
1. **Session exclusion rule** (FROZEN.md §13): a final session is excluded only if a data check fails **before any outcome is computed**: the loader's checks fail, fewer than the matched channels are present (Chewie 92, Mihili 94), or a direction has fewer calibration-pool trials than the largest budget needs (6). Exclusions are logged with the reason; no exclusion based on results. The final `mean_rate_hz` re-check (open item from `calib.py`) is part of this check, but a difference is not an exclusion criterion by itself.
2. **Bug-fix policy** (§14): after the final run only implementation errors (code not doing what the frozen rule says) may be fixed. Each fix is logged with its reason, outputs before and after are both kept, no rule / threshold / grid / setting / session list may change, and the corrected results are reported with the difference stated.
3. **Multiple tests** (§7): RQ2 = 2 claims × 2 scores × 2 monkeys = 8 tests; RQ3 = 2 tests (one per monkey). Each is judged separately at its stated threshold, with no multiplicity correction, and all 10 are reported together whatever the outcome.
**Added by me while writing, for Wasif to confirm (not in the instruction):** (a) exclusion check 4: every frozen subset's `trial_pos` / `trial_id` must match the loaded final session (the smoke-test check, on all subsets); (b) if a session is excluded, the session-count verdicts use the sessions actually analysed with the same proportion (≥ 80%, rounded up), so ≥ 5 of 6 and ≥ 8 of 10 stay as decided when none is excluded.
**CLAUDE.md draft** (not applied): `docs/drafts/claude_md_freeze_change.md` lists the before/after lines (plan-update order, build-order rows plan 18 and 19–21, RQ4 label, gate tags, status) to apply in the freeze commit; the draft file is deleted in that commit.
**Evidence:** this entry's commit; `FROZEN.md` (draft §7, §13, §14); `docs/drafts/claude_md_freeze_change.md`
**Thesis section affected:** Methods (pre-registration: exclusions, corrections, multiplicity)
**Open questions:** approval of the full draft, then the freeze commit.

## 2026-12-20 — FROZEN.md frozen; Gate B tagged; final-session guard relaxed
**Decision (Wasif, 2026-12-20):** FROZEN.md approved and frozen as drafted (including §13 check 4 and the proportional session-count rule after an exclusion). Claim 2b details confirmed: U = R with H_C = I; the same 2,000 paired session resamples, seed 2026.
**What I did (one commit, tagged `gate-B`):**
- FROZEN.md status line → **FROZEN (2026-12-20)**; §12 claim-2b note → confirmed.
- CLAUDE.md: the drafted change applied (Cycle-GAN / Gate C → future work in the plan-update order and build-order table; plan 19–21 row = experiments exactly as frozen, RQ4 planner = future work; RQ4 labelled future work; no `gate-C` tag; status: Gate B passed, Now = final-session checks); `docs/drafts/claude_md_freeze_change.md` deleted.
- **Guard relaxed:** `irp.sessions.frozen()` reads FROZEN.md's status line; `check_not_final` (used by `model.load`) now refuses final sessions only while FROZEN.md is not frozen. Tests: the guard still refuses when not frozen (monkeypatched) and allows when frozen; `frozen()` parses DRAFT / FROZEN / missing file.
- No final-session or Mihili data was read before this commit.
**Evidence:** this commit (tag `gate-B`); `FROZEN.md`; `src/irp/sessions.py`; `tests/test_sessions.py`, `tests/test_model.py`
**Thesis section affected:** Methods (pre-registration; freeze date)
**Open questions:** —

## 2026-12-20 — Final-session checks before any outcome (FROZEN.md §13) and the §9 staleness flag
**Step:** `feat/final-checks`, first use of final-session data after the freeze (tag `gate-B`, 2968929). Only the §13 exclusion checks and the §9 flag were computed: **no decoder outcome, harm, score or restriction result**. The §9 flag needs the offset adapter's R² gain at block 4 (fixed vs oracle), as the frozen rule says; only those two gains, the kept fraction and the status are saved.
**What I did:** `scripts/run_final_checks.py` (one process, one session at a time). It reuses `run_audit.audit_session` (B3 audit row), `within_day.staleness` / `stale_status` and the frozen hyperparameters. New helper `adapters.means_ridge` (λ0′ formula, now also used by `MeansAdapter`; test: equal to the adapter's λ0′). Chewie's source decoder reproduces `results/model/decoder.npz`, and its constants reproduce the frozen values (λ0′ 0.0018, τ 0.0153, V_S 0.2249).
**What I found:**
- **Source-day constants (frozen rules):**

| | channels matched | kept (≥ 1 Hz) | k | λ0′ | σ̂²_src | τ | V_S | velocity SD |
|---|---|---|---|---|---|---|---|---|
| Chewie (2016-09-27) | 92 | 53 | 40 | 0.001805 | 0.3060 | 0.01530 | 0.2249 | 0.3347 |
| Mihili (2014-02-03) | 94 | **38** | **38** | 0.001408 | 0.2660 | 0.01330 | 122.40 | 7.822 |

  - **Mihili keeps only 38 channels**, so FROZEN.md §12 (4) applies: k = all 38 kept channels (the decoder takes min(40, channels)); the adapters keep the top 16 PCs. Mihili V_S and velocity SD are in cm units (decision 1), so they are not comparable with Chewie's.
  - **Mihili restriction values** (FROZEN.md §8, relative to its own λ0′): fixed λ0 = 1,408.2; selective γ = 148.44; support-only γ = 30.71; sensitivity-only γ = 4.851; ρ = 0.0178. Note: Chewie's frozen values (189.7, 39.26, 6.201, 1,800) used λ0′ rounded to 0.0018, as written in FROZEN.md §8 (the exact 0.001805 would give 190.2). Chewie keeps its frozen numbers; Mihili uses the formula with its exact λ0′.
- **§13 checks: all 16 final sessions pass; no exclusion.**
  - c1 loader: no `SessionExcluded` and no missing channels in any session.
  - c2: all matched channels present (Chewie 92, Mihili 94).
  - c3 calibration pool, minimum per direction: Chewie 9–13; Mihili 6–11 (02-11 has 6, exactly the largest budget).
  - c4: all 276 frozen subsets per session lie in the calibration half and match the loaded trial IDs (0 bad).
- **Audit re-check (open item from `calib.py`):** the recomputed B3 audit row equals `results/audit/audit.csv` in all 54 columns for all 16 sessions (0 differences), including `mean_rate_hz` (Chewie 8.93–15.63 Hz, Mihili 5.22–8.96 Hz). The item is closed.
- **§9 staleness flag: no session is flagged.** Kept fraction at block 4: Chewie 0.68–0.92 (11-02 "no offset to correct", oracle gain 0.019); Mihili 0.69–0.99 (03-07 "no offset to correct", oracle gain 0.006). So the frozen sensitivity analysis is "none flagged", and every frozen result uses all 16 final sessions.
**Decision:** none. By the frozen rules: 6 Chewie and 10 Mihili final sessions enter plans A and B; the session-count verdicts are ≥ 5 of 6 and ≥ 8 of 10.
**Evidence:** this entry's commit; `scripts/run_final_checks.py`; `results/final_checks/` (checks.csv, audit_compare.csv, flags.csv, constants.csv, summary.txt, config.json)
**Thesis section affected:** Methods (final sessions, exclusions, sensitivity), Results (Mihili source decoder)
**Open questions:** —

## 2026-12-20 — Final runs, Plan A (FROZEN.md §10): drift analyses on Chewie and Mihili final sessions
**Step:** `feat/final-A`. Plan A exactly as frozen. Each final session is compared with its own monkey's source day; Chewie (6 sessions) and Mihili (10) are reported separately. No Plan B (no adapters, harm, scores or restriction).
**What I did:**
- **Scripts unchanged except the session list (FROZEN.md §10).** `irp.sessions.run_plan` (`--monkey`, `--role`), `min_sessions(n)` = ⌈0.8 n⌉ (5 → 4, 6 → 5, 10 → 8), `out_dir` / `figure_name`. The library verdicts (`drift_size.exceeds_noise` / `behaviour_explains`, `drift_models.gain_or_rotation`, `pd_audit.verdict`) take `n_min` (default 4 = the development rule). `drift.verdict` already had `n_min`.
- Scripts: run_tuning (cut-off R² ≥ 0.10), run_pd_shift_audit, run_drift_size, run_drift_models, run_drift (principal angles included), run_drift_nc (workers now receive the source and seed index explicitly), run_within_day_drift.
- Final outputs go to `results/final/<monkey>/<analysis>/`; figures to `docs/figures/final_<monkey>_*.png`. Mihili uses its own source decoder with the frozen hyperparameters (38 kept channels → k = 38).
- **Development outputs unchanged (checked before any final run):** all 7 scripts re-run in development mode (noise-corrected batches recomputed, not taken from the cache). Every CSV is identical to the backup: 2 files were flagged only because of empty POOLED dates and are byte-identical. Every VERDICT line is identical. The development figures were restored from git (only title wording would change).
- **Two departures from "unchanged", both decided before running:**
  - (1) `run_drift`'s "link" panel (potent share vs no-adaptation R² and harm) reads Plan B outcomes, so it is not computed on the final sessions until Plan B.
  - (2) Within-day verdicts: the development rule was **≥ 3 of 5** (`within_day.MIN_DAYS`), but FROZEN.md §7 lists within-day among the "≥ 4 of 5" rules → **applied as written (≥ 5/6, ≥ 8/10)**. Both verdicts are 0/n, so the ⌈0.6 n⌉ reading (4/6, 6/10) gives the same answer.
- Memory-safe: one script at a time; noise-corrected share with 5 spawn workers, 1 BLAS thread each, peak worker 241 MB (Chewie) and 288 MB (Mihili); 384 s and 319 s.
- New descriptive `scripts/run_pc_share.py` → `results/final/pc_share.csv`.
**What I found (verdict tables; development = Chewie 5 development days, same rules):**

| Analysis / verdict | Development (≥ 4/5) | Chewie final (≥ 5/6) | Mihili final (≥ 8/10) |
|---|---|---|---|
| Drift size V1: drift exceeds noise (pop / elec / \|ΔPD\|) | YES 5/5, 5/5, 5/5 | **YES** 6/6, 6/6, 6/6 | **YES** 10/10, 10/10; \|ΔPD\| **NO** 4/10 |
| Drift size V2: behaviour explains drift | NO 0/5, 0/5, 3/5 | **NO** 0/6, 0/6, 0/6 | **NO** 0/10, 0/10; \|ΔPD\| **YES** 9/10 |
| Drift size V3: rotation timing-sensitive | YES (0→+300 window) | **YES** (+100→+600; peak CI includes 0) | **YES** (−100→+400) |
| Drift models V1: M2 beats M1 and M0 | YES 5/5 | **YES** 6/6 | **YES** 10/10 |
| Drift models V2: M3 adds little | YES (0/5; +2.8%) | **NO** (M3 better in 3/6; +16.8%) | **YES** (0/10; −19.9%) |
| Drift models V3: gain vs rotation | mostly gain (0/5) | **mostly gain** (0/6) | **mostly gain** (0/10) |
| Drift models check 4: pure gain (pooled slope) | consistent, 0.962 [0.787, 1.207] | consistent, 0.730 [0.284, 1.137] | **NOT** consistent, 2.110 [1.472, 2.298] |
| Potent share, total drift (cov-matched chance) | no preference (0/5 below, 0/5 above) | **no preference** (0/6, 0/6) | **no preference** (1/10 below, 0/10 above) |
| Noise-corrected share, direction-dependent part | no preference (above 2/5) | **no preference** (above 2/6) | **no preference** (0/10, 0/10) |
| PD shift (pre-registered test, rule e5026cb) | Shared rotation (real), +7.33° [+1.28, +13.29], 5+/0− | **Not different from noise**, +11.82° [−1.80, +25.48], 4+/2− (S1 no, S2 no) | **Shared rotation (real)**, **−6.40°** [−10.54, −2.70], 0+/10− (S1–S4 met); reach +0.59° |
| Within-day V1: drift important | NO 2/5 (≥ 3/5) | **NO** 0/6 | **NO** 0/10 |
| Within-day V2: calibration goes stale | NO 1/5 (09-30) | **NO** 0/6 (11-02 no offset) | **NO** 0/10 (03-07 no offset) |

**Descriptive (no verdict), ranges over sessions:**

| | Development | Chewie final | Mihili final |
|---|---|---|---|
| Population drift / noise ratio | 4.45–7.97 | 9.16–10.05 | 4.06–6.83 |
| Shared-offset share of reproducible drift | 0.88–0.93 | 0.90–0.93 | 0.87–0.94 |
| Potent share, total (chance median) | 0.14–0.22 (0.14–0.22) | 0.09–0.14 (0.15–0.18) | 0.08–0.24 (0.22–0.26) |
| Noise-corrected direction share | 0.29–0.42 | 0.22–0.36 | 0.18–0.41 |
| Principal angles top-16, source vs day (within-day halves) | 42–50° (14–18°) | 43–58° (12–17°) | 30–43° (6–18°) |
| Principal angles top-40, source vs day | 16–18° | 15–23° | 0° (not informative: k = all 38 kept channels, so "top 40" is the whole space) |
| Within-day ratio ‖b4 − b1‖ / ‖b1 − source‖ | 0.20–0.77 | 0.16–0.30 | 0.13–0.29 |
| Top-16 PC variance share, source day | Chewie 0.595 (top 40: 0.912) | — | **Mihili 0.724** (top 38 = all: 1.000) |

- **Reading:**
  - The development picture largely replicates: drift is far above noise, is not explained by behaviour, is mostly a gain change (shared offset ~90%), and shows no potent/null preference.
  - Two pre-registered results differ from development. (i) Chewie's PD shift is **not** significant on the final days (wide CI, 4 of 6 positive). (ii) Mihili shows a significant shared rotation in the **opposite** sign (−6.4°, all 10 sessions negative, reach not rotating).
  - Drift models V2 fails for Chewie final (M3 better in 3/6).
  - Mihili's gain slope is not consistent with pure gain.
  - Within-day drift is small in every final session.
- §14: nothing changed after the results; no bug found. The top-40 angle of 0° for Mihili follows from k = 38 (FROZEN.md §12 (4)); it is reported as not informative, not as an error.
**Decision:** none. Results reported as is; Plan B not started.
**Evidence:** this entry's commit; `results/final/{Chewie,Mihili}/<analysis>/` (verdict.txt / summary.txt, CSVs, config.json), `results/final/pc_share.csv`, run logs `results/plan_a_final_{chewie,mihili}.log`, development re-check `results/plan_a_dev_check_done.log`; figures `docs/figures/final_{chewie,mihili}_*.png` (drift_size, drift_models, drift, drift_nc, pd_shift_audit, within_day_drift, tuning_*).
**Thesis section affected:** Results (drift on final sessions, replication in Mihili), Methods (session counts)
**Open questions:** how to interpret the opposite-sign Mihili PD rotation (a monkey-specific direction of change?), to be discussed with the supervisor; not a reason to change any rule.

![Chewie final drift size](figures/final_chewie_drift_size.png)
![Mihili final drift size](figures/final_mihili_drift_size.png)
![Chewie final PD shift](figures/final_chewie_pd_shift_audit.png)
![Mihili final PD shift](figures/final_mihili_pd_shift_audit.png)

## 2026-12-20 — Final runs, Plan B (FROZEN.md §10): adapters, harm, RQ2, RQ3, link to harm; all 10 confirmatory tests
**Step:** `feat/final-B`. Plan B exactly as frozen. Chewie (6 final sessions) and Mihili (10) are each compared with their own source day and reported separately. Restriction values are the frozen ones (§8): Chewie fixed λ0 1,800, ρ 0.0178, γ selective 189.7 / support 39.26 / sensitivity 6.201; Mihili, relative to its λ0′ 0.001408: λ0 1,408, ρ 0.0178, γ 148.4 / 30.71 / 4.851. No tuning. No session flagged (§9), so "without flagged sessions" equals "all sessions" and is not repeated.
**What I did:**
- **Scripts parametrised like Plan A** (`--monkey`, `--role`; workers receive monkey, λ0′ and τ explicitly): `run_score_real`, `run_restrict`, `run_restrict_tradeoff`, `run_drift` (link panel).
  - In the final run, `run_restrict` uses `frozen_choice` (the frozen grid points `FROZEN_IDX`) instead of leave-one-session-out tuning. It asserts that Chewie's frozen points equal the §8 numbers.
  - Grids for Mihili are built from its own λ0′ (`make_grids`); τ and V_S are read from `results/final_checks/constants.csv` (computed before any outcome).
- **Additions, decided before the final run:**
  - Test-half R² per adapter (`r2_*`, descriptive, FROZEN §10 B1), computed in all runs. The development re-run shows `r2_none` equals the earlier none R² exactly.
  - Claim 2b, final run only (never piloted): U = R with H_C = I (`U_means` = `harm_score_lagged(A, W, I, 1, Q, V_S)`); `boot_auroc_diff` uses the same 2,000 session resamples (seed 2026) as claim 2a. U was also added to the baselines table.
  - The link panel now reads none R² and harm from the final `score_real` fits.
  - `scripts/run_confirmatory_table.py` produces the 10-test table.
- **Development outputs unchanged (checked first):** all 4 scripts re-run in development mode with the batch caches recomputed. Every existing CSV column is identical and every VERDICT / Criterion / Link line is the same; the only differences are the new `r2_*` columns. The development figures were restored from git.
- **Timing and memory:** measured on the development re-run, then the final run. Memory-safe runner, 5 spawn workers, 1 BLAS thread each, about 5.9 GB free RAM.

| Part | Chewie | Mihili | Peak per worker |
|---|---|---|---|
| score_real (MMD is the bulk) | 427 s | 538 s | 273 / 289 MB |
| restrict | 40 s | 43 s | — |
| trade-off and limits | 33 s | 36 s | — |
| link panel | 12 s | 14 s | — |

**What I found:**

**1. All 10 confirmatory tests (FROZEN.md §7; each at its own threshold, no multiplicity correction): 2 of 10 PASS.**

| Monkey | Test | Estimate [95% CI] | Rule | Verdict |
|---|---|---|---|---|
| Chewie | 2a R predicts harm (AUROC) | 0.765 [0.700, 0.831] | ≥ 0.7, CI low > 0.5 | **PASS** |
| Chewie | 2a R_MA predicts harm | 0.819 [0.761, 0.890] | ≥ 0.7, CI low > 0.5 | **PASS** |
| Chewie | 2b R − U (AUROC difference) | −0.019 [−0.103, +0.113] | CI above 0 | FAIL |
| Chewie | 2b R_MA − U | +0.035 [−0.040, +0.168] | CI above 0 | FAIL |
| Chewie | RQ3 Δ = E_O(selective) − E_O(shrinkage) | +0.065 [−0.085, +0.201]; E_C ratio 0.910 | Δ < 0, CI excl. 0, ratio ≤ 1.05 | FAIL |
| Mihili | 2a R predicts harm | 0.578 [0.501, 0.681] | ≥ 0.7, CI low > 0.5 | FAIL |
| Mihili | 2a R_MA predicts harm | 0.621 [0.534, 0.728] | ≥ 0.7, CI low > 0.5 | FAIL |
| Mihili | 2b R − U | −0.071 [−0.173, +0.043] | CI above 0 | FAIL |
| Mihili | 2b R_MA − U | −0.027 [−0.109, +0.071] | CI above 0 | FAIL |
| Mihili | RQ3 Δ | −0.011 [−0.098, +0.073]; E_C ratio 0.870 | Δ < 0, CI excl. 0, ratio ≤ 1.05 | FAIL |

**2. Harm and deterioration (2- and 4-direction fits; harm = Δ omitted test MSE / V_S):**

| Adapter | Chewie mean harm | Chewie deterioration | Mihili mean harm | Mihili deterioration |
|---|---|---|---|---|
| offset | −0.043 | 37.8% | −0.200 | 20.1% |
| means | **+0.374** | **82.0%** | **+0.260** | **72.5%** |
| mmd | +0.125 | 61.7% | −0.025 | 47.4% |
| fa | +0.005 | 49.5% | −0.116 | 35.5% |

- The means adapter harms omitted directions in most fits in both monkeys, as on development (88.9%, Gate B).

**3. Test-half R² (descriptive), mean over fits:**

| | none | offset | means | mmd | fa |
|---|---|---|---|---|---|
| Chewie, 2 / 4 / 8 directions | 0.161 | 0.260 / 0.292 / 0.335 | −0.098 / 0.111 / 0.257 | 0.112 / 0.137 / 0.153 | 0.177 / 0.241 / 0.313 |
| Mihili, 2 / 4 / 8 directions | 0.314 | 0.520 / 0.535 / 0.547 | 0.128 / 0.301 / 0.430 | 0.367 / 0.394 / 0.423 | 0.403 / 0.492 / 0.555 |

**4. RQ2 baselines (pooled AUROC [session CI]):**

| | ‖A‖_F | −\|C\| | no-adaptation error (cal) | U |
|---|---|---|---|---|
| Chewie | 0.724 [0.629, 0.736] | 0.672 [0.587, 0.787] | 0.507 [0.420, 0.709] | 0.785 [0.664, 0.832] |
| Mihili | 0.578 [0.474, 0.696] | 0.596 [0.563, 0.649] | 0.459 [0.301, 0.670] | 0.649 [0.562, 0.748] |

- Per-session AUROC of R_MA: Chewie 0.68–0.90; Mihili 0.59–0.95.
- One session per monkey has 100% harmful fits (Chewie 11-02, Mihili 03-06), so its per-session AUROC is undefined.
- **Unvalidated (descriptive):**
  - R_MA: offset 0.641 (Chewie) / 0.285 (Mihili); mmd 0.745 / 0.560; fa 0.548 / 0.533.
  - R (mmd): 0.701 / 0.593.

**5. RQ3 outcomes (mean over sessions; E = RMSE / source velocity SD):**

| | Chewie E_O | Chewie E_C | Mihili E_O | Mihili E_C |
|---|---|---|---|---|
| none | 1.348 | 1.348 | 1.176 | 1.176 |
| A0 | 1.587 | 1.208 | 1.365 | 1.026 |
| fixed λ0 | 1.347 | 1.346 | 1.175 | 1.174 |
| shrinkage ρA0 | 1.344 | 1.339 | 1.167 | 1.164 |
| selective A_γ | 1.409 | 1.218 | 1.156 | 1.013 |
| support-only | 1.422 | 1.223 | 1.157 | 1.008 |
| sensitivity-only | **1.353** | 1.215 | **1.078** | **0.998** |

- **Ingredient controls (control − selective, E_O):** sensitivity-only is better than selective in both monkeys: Chewie −0.055 [−0.083, −0.029], Mihili −0.078 [−0.094, −0.062]. Support-only is slightly worse (Chewie +0.014 [+0.010, +0.017]) or equal (Mihili +0.001 [−0.003, +0.004]).
- By layout: spread4 again gives the lowest E_O for the penalised methods (Chewie selective 1.294, Mihili 1.076). By r, E_O falls slightly as r grows.
- **γ → ∞ limits** equal no adaptation exactly in both monkeys (largest |E(limit) − E(none)| ≤ 8e-13). Null dimension is 128 for selective and sensitivity-only, 0 for support-only; ‖A_∞‖/‖A0‖ median 0.683 (Chewie), 0.689 (Mihili).
- **Trade-off curves:** the selective curve is **never below the exact shrinkage curve**, pooled or in any layout, in either monkey (Chewie min +0.013, Mihili min +0.039).

**6. Plan A link to harm (descriptive, n = sessions):** Spearman, potent share vs none R² / mean harm (means): Chewie −0.43 / +0.03 (n = 6); Mihili −0.42 / −0.49 (n = 10). Development: −0.40 / +0.00 (n = 5, `results/drift/summary.txt`).

- **Reading:**
  - The harm estimate (claim 2a) replicates on Chewie's final sessions (R 0.765, R_MA 0.819, as on development) but **not on Mihili** (0.578, 0.621).
  - The v5 claim 2b fails everywhere: the support-weighted scores do not beat the unweighted prediction change U, which itself has AUROC 0.785 (Chewie) and 0.649 (Mihili).
  - The selective restriction fails RQ3 in both monkeys, as in the development pilot. Its sensitivity part alone does better than the full selective penalty, in both monkeys.
- §14: nothing changed after the results; no bug found.

**Decision:** none. All 10 tests reported together as frozen.
**Evidence:**
- This entry's commit.
- `results/final/{Chewie,Mihili}/score_real/` (fits.csv, test.csv, claim2b.csv, per_session_auroc.csv, deterioration.csv, summary.txt), `.../restrict/` (criterion.csv, controls.csv, outcomes.csv, by_layout.csv, summary.txt), `.../restrict/tradeoff/`, `.../drift/link.csv`.
- `results/final/confirmatory_tests.{csv,txt}`; run logs `results/plan_b_final_{chewie,mihili}.log`; development re-check `results/plan_b_dev_check_done.log`.
- Figures `docs/figures/final_{chewie,mihili}_{score_real,restrict,restrict_tradeoff,drift}.png`.

**Thesis section affected:** Results (RQ1–RQ3 on final sessions, Mihili replication), Discussion (Chewie-only replication of 2a; 2b failure; sensitivity-only control)
**Open questions:** why the harm estimate transfers to Chewie's later days but not to Mihili (Mihili: fewer channels (38), larger top-16 variance share (0.72), opposite PD rotation, lower harm rate) — for the discussion with the supervisor, not a reason to change any rule.

![Chewie final scores](figures/final_chewie_score_real.png)
![Mihili final scores](figures/final_mihili_score_real.png)
![Chewie final restriction](figures/final_chewie_restrict.png)
![Mihili final restriction](figures/final_mihili_restrict.png)

## 2026-12-20 — EXPLORATORY (after final results): E1 Mihili vs Chewie, E2 warning measure U, E3 calibration layout
**Step:** `feat/exploratory`. **EXPLORATORY, after the final results.** Nothing here changes or re-tests a confirmatory verdict (the 10-test table above stands as it is). FROZEN.md, CLAUDE.md and `results/final/` were only read. No tuning, no new settings.
**What I did:**
- `scripts/run_exploratory_compute.py` computes only the numbers that did not exist yet (25–72 s per session, 5 workers):
  - Source CV R² of the frozen setting on Mihili's source day (Chewie reproduces `chosen.json` exactly, 0.7154).
  - E_O / E_C for none, offset, means and fa on every 2- and 4-direction frozen subset of the final sessions. Check: means = A0 and none = none in the final restrict run, max difference 7e-15.
- `scripts/run_exploratory.py` builds E1–E3 from the saved outputs → `results/exploratory/exploratory_*.csv`, `exploratory_summary.txt`; 3 figures.
**What I found:**

**E1. Why does Mihili differ from Chewie?** (means adapter, 2- and 4-direction fits; mean [min, max] over sessions)

| | Chewie dev (5) | Chewie final (6) | Mihili final (10) |
|---|---|---|---|
| channels kept | 53 | 53 | 38 |
| source CV R² | 0.715 | 0.715 | 0.647 |
| no-adaptation R² (test half) | 0.297 [0.096, 0.451] | 0.161 [−0.047, 0.250] | 0.313 [0.012, 0.556] |
| drift / noise (population) | 6.49 [4.45, 7.97] | 9.50 [9.16, 10.05] | 5.74 [4.06, 6.83] |
| offset share of drift | 0.903 | 0.914 | 0.915 |
| top-16 PC share | 0.595 | 0.595 | 0.724 |
| harm frequency (> 0) | 0.888 | 0.820 | 0.725 |
| mean harm (V_S) | +0.395 | +0.374 | +0.260 |
| harm SD / IQR | 0.326 / 0.445 | 0.422 / 0.543 | 0.423 / 0.568 |
| pooled AUROC R / R_MA | 0.718 / 0.771 | 0.765 / 0.819 | 0.578 / 0.621 |
| per-session AUROC R | 0.712 [0.605, 0.894] | 0.731 [0.611, 0.814] | 0.689 [0.541, 0.957] |
| per-session AUROC R_MA | 0.775 [0.673, 0.933] | 0.803 [0.683, 0.895] | 0.747 [0.585, 0.954] |

- Within single Mihili sessions R_MA still ranks harm fairly well (median 0.75, like Chewie). The pooled AUROC is lower mainly because **Mihili's sessions differ a lot in how harmful they are** (harmful share 0.36–1.00 per session; no-adaptation R² 0.01–0.56). Pooling across sessions with very different harm levels lowers the pooled ranking.
- Mihili has fewer channels (38), a lower source CV R², more variance in its top 16 PCs, and smaller drift relative to noise. The offset share of drift is the same in both monkeys (about 0.91).
- **Sensitivity view, threshold CHOSEN AFTER SEEING THE RESULTS (not a test):** with "harmful" = harm > 0.1 V_S, the AUROCs barely move:
  - Chewie final: R 0.708, R_MA 0.765, U 0.743.
  - Mihili final: R 0.569, R_MA 0.620, U 0.655.
  - The Mihili gap is not caused by many near-zero harms.

**E2. The simple warning measure U** (final sessions; U was a frozen claim-2a baseline, never computed on development data):

| | R | R_MA | U |
|---|---|---|---|
| Chewie pooled AUROC [session CI] | 0.765 [0.700, 0.831] | 0.819 [0.761, 0.890] | 0.785 [0.664, 0.832] |
| Chewie per session, median [min, max] | 0.782 [0.611, 0.814] | 0.858 [0.683, 0.895] | 0.760 [0.382, 0.861] |
| Mihili pooled | 0.578 [0.501, 0.681] | 0.621 [0.534, 0.728] | 0.649 [0.562, 0.748] |
| Mihili per session | 0.660 [0.541, 0.957] | 0.752 [0.585, 0.954] | 0.810 [0.683, 0.967] |

- U is as good as R_MA on Chewie and better on Mihili (per-session median 0.81 vs 0.75). U is simpler: it needs no support weighting and no noise model.
- U fails badly in one session (Chewie 10-11, 0.38), where R_MA gives 0.68.

**E3. Calibration layout** (final sessions; harm frequency / mean harm in V_S / E_O; none E_O = Chewie 1.347, Mihili 1.176):

| Layout | Geometry (756ff7e) | Chewie means | Chewie offset | Chewie fa | Mihili means | Mihili offset | Mihili fa |
|---|---|---|---|---|---|---|---|
| adjacent2 | not identifiable | 0.94 / +0.52 / 1.67 | 0.52 / +0.02 / 1.37 | 0.64 / +0.10 / 1.42 | 0.80 / +0.37 / 1.44 | 0.24 / −0.18 / 1.03 | 0.47 / −0.03 / 1.15 |
| opposite2 | offset only | 0.86 / +0.32 / 1.56 | 0.04 / −0.18 / 1.22 | 0.30 / −0.11 / 1.28 | 0.78 / +0.23 / 1.35 | 0.04 / −0.23 / 0.98 | 0.26 / −0.16 / 1.04 |
| adjacent4 | 4.34–8.82 | 0.80 / +0.37 / 1.59 | 0.50 / +0.00 / 1.36 | 0.51 / +0.01 / 1.36 | 0.68 / +0.25 / 1.36 | 0.28 / −0.19 / 1.02 | 0.36 / −0.14 / 1.06 |
| spread4 | 0.75 | **0.36 / −0.07 / 1.30** | **0.00 / −0.19 / 1.22** | **0.24 / −0.16 / 1.23** | **0.48 / −0.10 / 1.11** | **0.01 / −0.24 / 0.97** | **0.08 / −0.24 / 0.97** |

- **The geometry prediction holds for harm:** spread4 (multiplier 0.75) is safer than adjacent4 (4.34–8.82) for every adapter in both monkeys.
  - At the same total trials, spread4 has lower harm frequency at every r. For example, means at r = 6: Chewie 0.19 vs 0.72, Mihili 0.47 vs 0.63.
- **opposite2 is safe for offset** (harm frequency 0.04 in both monkeys), consistent with the geometry: an opposite pair identifies the offset b, which is what the offset adapter estimates.
- **adjacent2 is the riskiest** layout for nearly every adapter.
- More trials per direction (r) helps slowly: means harm frequency goes from 0.87 to 0.77 (Chewie) and from 0.78 to 0.67 (Mihili) for r = 1 → 6. Layout matters more than r.

**Recommendation (descriptive, from the final sessions only):**

| Calibration budget | Safest layout | Avoid |
|---|---|---|
| 4 directions | spread4 (every other direction): lowest harm for all adapters, the only layout where means beats no adaptation on E_O | adjacent4 |
| 2 directions | opposite2, with the offset adapter (harm 4%) | adjacent2 (means harms 80–94% of fits) |
| adapter choice under incomplete coverage | offset (or fa) rather than means | means with any adjacent layout |

**Decision:** none (exploratory). These analyses suggest thesis Discussion points; they are not confirmatory results.
**Evidence:**
- This entry's commit; `scripts/run_exploratory_compute.py`, `scripts/run_exploratory.py`.
- `results/exploratory/` (exploratory_source_cv.csv, exploratory_eo.csv, exploratory_e1_*.csv, exploratory_e2_*.csv, exploratory_e3_*.csv, exploratory_summary.txt), log `results/exploratory_compute.log`.
- Figures `docs/figures/exploratory_e1_mihili_vs_chewie.png`, `exploratory_e2_warning_U.png`, `exploratory_e3_layout.png`.

**Thesis section affected:** Discussion (why Mihili differs; U as a simple warning; practical calibration advice), labelled exploratory.
**Open questions:** whether a within-session (per-session) AUROC should be the primary measure in future work, since harm levels differ so much between sessions — future work, not a change to the frozen test.

![EXPLORATORY E1](figures/exploratory_e1_mihili_vs_chewie.png)
![EXPLORATORY E2](figures/exploratory_e2_warning_U.png)
![EXPLORATORY E3](figures/exploratory_e3_layout.png)

## 2026-12-20 — EXPLORATORY (after final results): read-only audit of the spread-4 vs adjacent-4 comparison (Part 1)
**Step:** `feat/exploratory-2`, Part 1. Nothing computed. This entry only reads code and logs.
**What I found** (full evidence table in `docs/reports/2026-12-20_batch_report.md`):
- **Scope:**
  - The 19 Dec prediction (this log, line 693) covers the **variance of a drift estimate under M2, "NOT decoder harm"**.
  - There was **no predeclared test of omitted-direction harm by layout**. Gate B (FROZEN.md lines 21–26) tests harm pooled over all layouts. RQ1 by layout is descriptive (FROZEN.md lines 147–149, 246–247).
  - E3's "geometry prediction holds for harm" is therefore an exploratory reading, not a test.
- **Layouts** (`src/irp/calib.py` lines 4–7, 40–46, 53–70; direction k = 45k°, counter-clockwise, CLAUDE.md decision 4):
  - adjacent4 = {45r, 45r+45, 45r+90, 45r+135}°, 8 rotations.
  - spread4 = {0, 90, 180, 270}° or {45, 135, 225, 315}°, 2 rotations.
  - Every direction is omitted equally often within each family (adjacent4: 4 of 8 sets; spread4: 1 of 2).
  - Each set has the same fits (4 r × 3 seeds). Families differ in number of sets (8 vs 2), which only matters when the two are pooled.
  - Test trials are identical for the same session and omitted direction: fixed second chronological half (`run_score_real.py` lines 85, 102).
  - Harm per fit, however, pools the omitted test trials (trial-weighted, line 122), so the two families pool **different sets of omitted directions**.
- **Adapters** (`src/irp/adapters.py`):
  - offset (lines 109–118): shift = equal-weight mean over the calibrated directions of (calibration mean − source mean of the same directions), sqrt-count space.
  - means (lines 219–243): A0 = (C − S)(S + λ0′I)⁻¹ in the top 16 PCs, with **no offset term**.
  - The opposite-pair cancellation argument therefore applies to offset, not directly to means.
  - The 82% / 73% figures are the **means** adapter.
- **Aggregation:**
  - Harm = (trial-weighted omitted test MSE − none's) / V_S per fit. Only 2- and 4-direction fits enter the omitted rates (8-direction fits have no omitted directions; `n_dirs < 8`).
  - E3's ordering used averages over all fits, not each session.
  - There is **no same-day matched update control**: only the within-day drift check, and the same-day control table at line 889 has 9 of 40 empty cells.
- **Saved outputs:**
  - Per-fit pooled harm / represented change with session, layout, r, seed: `results/**/score_real/fits.csv`.
  - Direction-averaged E_O / E_C (means = A0): `results/final/*/restrict/fits.csv`, `results/exploratory/exploratory_eo.csv`.
  - **Per-direction errors are not saved anywhere.**
- **U** uses only the fitted A, the decoder and the source day's omitted-direction examples (`run_score_real.py` lines 96–99, 126–127). It needs **no new-day omitted data or labels**, only which directions were calibrated.

**Decision:** the comparison is balanced by direction at the set level, but pooled harm is trial-weighted and the families omit different direction sets. So E4 adds a direction-balanced version from per-direction errors, which must be computed.
**Evidence:** this entry; report `docs/reports/2026-12-20_batch_report.md`.

## 2026-12-20 — EXPLORATORY (after final results): E5 mechanism — rule (written BEFORE computing)
**Question:** does calibration layout cause harm by biasing the estimate of the shared offset? Opposite and spread layouts cancel parts of the direction-dependent drift. Adapter: **offset only**; means has no offset term (audit above).
**Sessions:** Chewie development (5), Chewie final (6), Mihili final (10), each against its own source day. Frozen decoder and offset adapter; all frozen 2- and 4-direction subsets.
**Definitions:**
- Drift per direction: Δ(θ_k) = calibration-half mean (all pool trials of direction k, window bins) − source mean of direction k, in the offset adapter's own space (sqrt counts of the decoder's kept channels).
- Reference offset: b8 = mean over the 8 directions of Δ(θ_k), equal weight. This is what the offset adapter would estimate from every calibration-half trial of all 8 directions.
- Static gain: G = Σ_lags readout_lagᵀ · components. A constant sqrt-count shift e moves every predicted velocity by G e.

**Measures:**
- **(a) Observed offset error per fit:** e = shift_fit − b8, where shift_fit is exactly the adapter's `shift_`.
  - Primary: B_obs = ‖G e‖² / V_S (velocity-space bias power, same units as harm).
  - Secondary: ‖e‖² (channel space).
- **(b) Predicted bias per direction set S:**
  - Fit Δ per channel with [1, cos θ, sin θ, cos 2θ, sin 2θ] (`irp.geometry.design(…, "M3")`) by least squares on the 8 directions.
  - ê_S = mean over k ∈ S of the fitted first + second harmonic part (the shared term cancels).
  - B_pred = ‖G ê_S‖² / V_S. No trial noise.
- **(c) Does the prediction match?** Per group: Spearman between B_pred and the mean B_obs (over r and seed), units = (session, direction set) with the 20 two- and four-direction sets.
  - **"Matches"** if ρ ≥ 0.5 and the session-bootstrap 95% CI lower end > 0 (2,000 resamples, seed 2026).
  - Also reported: mean B_pred and B_obs by layout.
- **(d) Does the error explain harm?** Per session: Spearman between B_obs and harm_offset over its 2- and 4-direction fits.
  - **"Explains"** if ρ ≥ 0.5 in at least 80% of sessions (≥ 4 of 5, ≥ 5 of 6, ≥ 8 of 10).
  - Descriptive: the same within each layout.
- **Verdict:**
  - **YES** if (c) matches and (d) explains in all three groups.
  - **PARTIAL** if both hold in at least one group but not all.
  - **NO** otherwise.
  - Thresholds chosen now, before computing, mirroring the earlier rules (ρ cut-off 0.5 like the AUROC-style "clear" cut-offs; 80% session count as in FROZEN.md §12 (2)). They are exploratory and not confirmatory.
- **Analytic cancellation table:** for each layout and every rotation, mean over the set of cos θ, sin θ (1st harmonic) and cos 2θ, sin 2θ (2nd). A harmonic "cancels" if every mean is < 1e-12 for every rotation.

**Checks:**
- The recomputed offset shift reproduces the saved harm_offset.
- Per-direction MSEs, trial-weighted, reproduce the saved harm_k: tolerance 1e-9 for none / offset / means / fa, 1e-6 for mmd (optimiser).

## 2026-12-20 — EXPLORATORY (after final results): E4 harm severity and E5 offset-bias mechanism — results
**Step:** `feat/exploratory-2`, Parts 2–3. The E5 rule is the entry above (committed 9ecef6d before computing).
**What I did:**
- `scripts/run_exploratory2_compute.py`: frozen pipeline; 21 sessions × 276 subsets; 1,039 s, 5 workers, ≤ 293 MB per worker.
  - Per-direction test MSE for none, offset, means, mmd and fa, plus the offset-shift error, for every frozen subset.
  - Pooled like the frozen run, these reproduce every saved harm and represented change (max difference 7e-16).
- `scripts/run_exploratory2.py` → `results/exploratory2/`; figures `exploratory_e4_severity.png`, `exploratory_e5_mechanism.png`.

**What I found (details and tables: `docs/reports/2026-12-20_batch_report.md`):**
- **E4, means:**
  - Median harm with adjacent / opposite layouts is 0.18–0.54 V_S; the 90th percentile reaches 0.55–1.10 V_S.
  - Spread4 median is −0.07 to 0.00.
  - The **all-8-direction** error gets worse than none in 59–91% of adjacent / opposite fits, 32–49% with spread4, and 29–45% with all 8 directions.
- **E4, offset:**
  - Overall error worse in ≤ 33% (Chewie final) and ≤ 17% (Mihili) of fits, 0–5% with spread4 or opposite2.
  - On development it is worse in 50–61% of adjacent fits.
- **E4, mmd:** overall error worse in about half of all fits in every layout, including all8 on Chewie final (51%).
- **E4, per session:** spread4 has lower mean harm than adjacent4 in 5/5, 6/6, 10/10 sessions (means, offset, fa) and 4/5, 6/6, 9/10 (mmd). The direction-balanced version keeps the same ordering. r helps slowly.
- **E5, analytic cancellation:**

| Layout | 1st harmonic | 2nd harmonic |
|---|---|---|
| opposite2 | cancels | does not |
| adjacent4 | does not | cancels |
| spread4 | cancels | cancels |
| adjacent2 | does not | does not |

- **E5 (c):** predicted vs observed offset bias, Spearman 0.961 / 0.977 / 0.897; all CIs above 0 → **matches** in all three groups.
- **E5 (d):** offset error vs harm per session, ρ ≥ 0.5 in 3/5, 3/6, 4/10 (median 0.70 / 0.53 / 0.32) → **does not explain** in any group.
- **E5 VERDICT (rule): NO.**
  - Layout sets the offset bias almost exactly as predicted, and the layout ordering of bias matches the ordering of offset harm.
  - But across single fits within a session, the bias does not explain harm well enough to pass the rule.
  - This concerns offset only; means has no offset term.

**Decision:** none. Exploratory; no confirmatory verdict changed. Decisions made without Wasif are listed in the batch report.
**Evidence:**
- Commits 9ecef6d (rule) and this entry's commit.
- Scripts `scripts/run_exploratory2_compute.py`, `scripts/run_exploratory2.py`.
- `results/exploratory2/` (summary, CSVs, checks, batches), `results/exploratory2_compute.log`.
- Figures `docs/figures/exploratory_e4_severity.png`, `exploratory_e5_mechanism.png`; report `docs/reports/2026-12-20_batch_report.md`.

**Thesis section affected:** Discussion (severity of harm; layout advice; offset-bias mechanism, exploratory). Correct the E3 wording ("geometry prediction holds for harm" was not a predeclared test).
**Open questions:**
- A same-day matched update control does not exist.
- The means adapter's layout effect has no tested mechanism.

![EXPLORATORY E4](figures/exploratory_e4_severity.png)
![EXPLORATORY E5](figures/exploratory_e5_mechanism.png)

## 2026-12-21 — Study 2, phase 1: Jango session-role rule (written before any Jango file is loaded)
**Step:** Study 2, phase 1 (Jango ISO 2015 data audit)
**What I did:** Wrote down the data checks and the session-role rule for Jango **before** opening any Jango file. Data: `Neural_Movement_Decoding/dataset/Jango_ISO_2015` (20 sessions, xds `.mat`, isometric wrist task). No decoder, drift, harm, score or anything outcome-like is computed on Jango in this phase.
**Why:** Same discipline as Study 1: roles are fixed by a rule set in advance, never by looking at results.

**Data checks per session (same spirit as FROZEN.md §13):**
1. The file loads.
2. Trials and target labels are readable.
3. All 8 outer target directions are present (target angle rounded to the nearest 45°; the centre target is not a direction).
4. Channels are present (at least one neural channel).
5. Successful trials = trials with the reward result code. Each session's successful trials are split chronologically into halves (first ⌊n/2⌋ = calibration half, rest = test half, as in Study 1). **Every one of the 8 directions has at least 12 successful trials in each half** (enough for the largest budget of 6 per direction plus test trials).

A session passes only if all five checks pass. A failing session is listed with the check it failed and is not used.

**Roles, among the passing sessions, by recording date only:**
- **source** = the earliest passing session;
- **development** = the next 4 passing sessions in date order;
- **final** = all remaining passing sessions.
- If two files share a date, they are ordered by file name and treated as separate sessions (reported if it happens).
- If fewer than 6 sessions pass (source + 4 development + at least 1 final), no roles are assigned and this is reported to Wasif.

**Lock:** Jango final sessions stay locked (a guard like `model.load` / `sessions.check_not_final`) until a `FROZEN_v2.md` is frozen (status line `> **STATUS: FROZEN`). Metadata reads for this audit (trial table, labels, channel names, firing-rate summary) are the only use of final sessions before then, as allowed by CLAUDE.md's rule for Study 1.

**What I found:** — (rule only)
**Decision:** The rule above, fixed before loading.
**Evidence:** this commit.
**Thesis section affected:** Methods (Study 2 data and session split).
**Open questions:** none yet.

## 2026-12-21 — Study 2, phase 1: Jango data audit and session roles (results)
**Step:** Study 2, phase 1
**What I did:**
- Wrote `src/irp/jango.py`, a metadata and data-quality reader for Jango xds files. It does not bin spikes or decode. Tests are in `tests/test_jango.py`.
- Wrote `scripts/run_jango_audit.py`, which takes 17 s and writes `results/jango_audit/`.
- Applied the rule committed in 0bee8e0 (written before loading) and put the roles in `src/irp/sessions.py`. That is the only place they live.
- Added the Jango final-session guard: `sessions.check_not_final` → `FROZEN_v2.md`. Tests are in `tests/test_sessions.py`.
- No decoder, drift, harm or score was computed. Spike data were used only for spike count / duration per channel; `spike_counts` was never read.

**Why:** Study 2 needs a clean, pre-registered session split and a list of what the isometric task changes.

**What I found:**
- **Files and fields:**
  - All 20 files load, with the same xds layout as Chewie (MATLAB v7.3, h5py).
  - Jango-only fields: `force` (2 × T), `EMG` (7 channels), `EMG_names`, `spike_waveforms`.
  - The trial table has 11 rows: number, startTime, endTime, result, tgtOnTime, goCueTime, tgtCorners, tgtCtr, tgtDir, isCatch, adapt.
  - There is **no tgtID** and no bump rows. `tgtDir` is in **degrees** (Chewie: radians). `tgtCtr` agrees with `tgtDir` exactly (max difference 0.000°).
  - Rows are read by header name.
- **Timing fields:**
  - Available: trial start, tgtOnTime, goCueTime (median 1.0 ms after tgtOn), trial end. Go → end median 1.18–1.30 s.
  - There is **no movement or force onset** field.
  - 1 ms samples, no time gaps, 900–906 s per session.
- **Trials and targets:**
  - 163–227 rewarded (`R`) trials per session. Many sessions have no aborts or fails.
  - 8 targets at −135…180° in 45° steps, radius 10.
  - One rewarded trial in 08-20 has a target at −19.7° (tgtCtr (7.07, −2.54)). It is not an outer target; it is dropped and counted.
  - The go cue is missing in 4 rewarded trials (07-30, 08-08, 08-27, 08-31).
- **Behaviour:**
  - The cursor is a linear read-out of force (x correlation 0.99999 in 08-20).
  - Units are unknown (not in `meta`). Force is in JR3 units with a large per-session offset (session medians x −365…−197, y −190…−108). The cursor endpoint is 3.2–3.4 cursor units for targets at radius 10.
  - Endpoint-vs-label check (hold-period mean, decision-3 method): 2×2 map R² 0.955–0.990, 4 trials > 33.75° off (08-01, 08-25, 08-28, 09-05).
- **Channels:**
  - 86–96 per session; 85 electrodes are common to the 17 passing sessions (matched by name).
  - Median rate 2.1–13.9 Hz per session (09-08 highest; 11-02 lowest, also only 86 channels); 14–37 channels < 1 Hz.
- **Rule outcome** (min successful trials per direction per half; needs ≥ 12):

| Session | Passes | Min per dir/half | Role |
|---|---|---|---|
| 07-30 | no | 8 | excluded |
| 07-31 | no | 11 | excluded |
| 08-01 | yes | 12 | **source** |
| 08-05, 08-06, 08-07, 08-08 | yes | 13–14 | **development** |
| 08-09, 08-20, 08-24, 08-25, 08-26, 08-27, 08-28 | yes | 12–13 | **final** |
| 08-31 | no | 10 | excluded |
| 09-05, 09-06, 09-08, 10-29, 11-02 | yes | 12–13 | **final** |

  17 of 20 pass: source 1, development 4, final 12.

- **Implementation problem found and fixed (before roles were written down):**
  - The first audit run excluded 08-20 for "labels not readable" because of the one −19.7° trial. My code was stricter than the written rule, which asks only that labels be readable. A readable but off-grid label is not an outer direction, so it should not be counted, not fail the session.
  - Fix: labels readable = finite `tgtDir` for successful trials; off-grid trials are dropped and counted. 08-20 then passes (13 per direction per half), and the final list gains 08-20.
  - The rule text is unchanged, and no outcome was seen.

**Decision:**
- Roles as in the table, in `sessions.py`.
- Jango final sessions are locked until `FROZEN_v2.md` is frozen (`sessions.lock_file`). Tests check that all 12 are refused now and that Chewie / Mihili are unaffected.
- `run_plan` is limited to Chewie / Mihili, so Study 1 scripts cannot run on Jango.

**Evidence:**
- Rule commit 0bee8e0 and this entry's commit.
- `src/irp/jango.py`, `scripts/run_jango_audit.py`.
- `results/jango_audit/` (audit.csv, direction_counts.csv, channel_rates.csv, field_diff.csv, session_roles.csv, summary.txt).
- `docs/figures/jango_audit_counts.png`.

**Thesis section affected:** Methods (Study 2 data, cleaning, session split).
**Open questions (for Wasif, phase 2; none decided here):**
1. **Decoder target:**
   - force (centred how? the offset changes by day);
   - its time derivative dF/dt (closest to Study 1's velocity);
   - or `curs_v` (≈ scaled dF/dt, since the cursor is linear in force).
2. **Window:** there is no onset field.
   - Option (a): compute force onset with the Study 1 onset rule on force-rate (dF/dt) magnitude (20% of peak, peak ≥ 30% of the median, 100–700 ms after go).
   - Option (b): align on go cue.
   - Option (c): trial start → end, as in the eLife paper.
   - Also: keep [onset − 300, onset + 700 ms]? Go → end is only ~1.2 s and includes the 0.8 s hold.
3. **Label check:** drop the 4 trials whose endpoint is > 33.75° from the label (as decision 3)? Drop the 4 rewarded trials without a go cue?
4. **Channels:** use the 85 electrodes common to all 17 passing sessions? (11-02 has only 86.) Keep the Study 1 1 Hz drop fitted on the source?
5. **Firing-rate level** differs a lot between days (median 2.1–13.9 Hz). Accept it as drift, or check thresholds and recording settings first?
6. **Budget grid and layouts:** reuse {1, 2, 4, 6} × {2, 4, 8} and the 23 direction sets? The calibration halves have ≥ 12 per direction, so all cells are feasible.
7. **EMG:** ignore it (my assumption), or keep it for later?
8. **Gaps in dates:** the final block spans 08-09 → 11-02 (up to 93 days after the source). Stratify by days since source?

![Jango audit counts](figures/jango_audit_counts.png)

## 2026-12-21 — Study 2, phase 2: Jango pipeline decisions (Wasif, written before building)
**Step:** Study 2, phase 2 (setup on source + 4 development sessions; final Jango sessions stay locked)
**What I did:** Recorded Wasif's decisions for the Jango pipeline **before** any Jango neural data are binned or any decoder is fitted.

**Decisions (Wasif, 2026-12-21):**
1. **Decoder target:** 2-D force relative to each trial's centre-hold baseline. Baseline = the mean force in the hold before the go cue.
2. **Window:** Study 1's onset rule applied to **cursor speed**; window = onset −300 to +700 ms. If a window does not fit inside the trial, report how many and drop them.
3. **Trial rules:** drop the 4 trials whose endpoint is > 33.75° from their label, and the 4 rewarded trials with no go cue.
4. **Channels:** the 85 electrodes common to all 17 passing sessions; 1 Hz drop fitted on the source day.
5. **Decoder and adapter settings:** Study 1's frozen hyperparameters (FROZEN.md §4–6), no re-tuning. Rule-based constants are recomputed on Jango's source day, as for Mihili.
6. **Calibration subsets:** the same grid and 23 layouts as Study 1, drawn for all Jango sessions from metadata only. Saved with a SHA-256 and never regenerated.
7. **Firing-rate swings:** check the xds `meta` for recording settings (thresholds etc.) and report; no pipeline change.
8. **EMG** is ignored.
9. **Days since source:** results by days since source are descriptive only.

**Pilot (development only, 4 sessions):**
- no-adaptation R²;
- harm per adapter;
- spread4 vs adjacent4 (descriptive);
- whether harm is measurable (like Gate B).

Then stop: FROZEN_v2 is not drafted in this step.

**Evidence:** this commit.
**Thesis section affected:** Methods (Study 2 pipeline).
**Open questions:** —

## 2026-12-21 — Study 2, phase 2: Jango pipeline built and development pilot (results)
**Step:** Study 2, phase 2 (source 08-01 + development 08-05, 08-06, 08-07, 08-08; final Jango sessions locked)
**What I did:**
- **Loader:** `jango.select_trials` (behaviour only) and `jango.load_session`.
  - Target = 2-D force minus the trial's centre-hold baseline, where the baseline is the mean force in [go − 200 ms, go). 200 ms is the shortest centre hold in this task (README: 0.2–1.0 s), so the baseline always lies in the hold.
  - Onset = Study 1 rule on cursor speed; window onset −300 → +700 ms plus 3 history bins.
  - Channels: the 85 electrodes common to the 17 passing sessions.
  - `model.load` sends Jango names to this loader after the final-session guard.
- **Refactor:** the window and binning code in `data.py` was moved into shared helpers (`window_bounds`, `cut_and_bin`, `bin_layout`). Study 1 output is byte-identical: Chewie 09-28 X/V/trial-id hash 8b2ff7e7… before and after. The smoke test passes.
- **Subsets:** `scripts/make_calib_subsets.py --monkey Jango` drew 4,416 subsets (16 sessions × 276), the same grid and 23 layouts. Stored in `results/jango_calib_subsets/`, SHA-256 **dfaa6dd03d213ed5…**, never regenerated. The code commit is recorded in its config.
- **Pilot:** `scripts/run_jango_pilot.py` (committed b619669 before running).
  - The development fits use `run_score_real.session_job` unchanged; it now accepts a subsets folder, and its default is unchanged.
  - The "harm measurable" check copies the Gate B criteria (FROZEN.md §1) unchanged, with ⌈0.8 × 4⌉ = 4 of 4 sessions.
  - 207 s, 4 workers.

**Why:** Decisions of 051b655; check that Study 1's question can be asked on Jango before freezing anything.

**What I found:**
- **Trial selection** (all 17 sessions, behaviour only):
  - 204–226 trials kept; ≥ 25 per direction.
  - Dropped:
    - 2 with no go cue (08-08, 08-27);
    - 1 off-grid trial (08-20);
    - 4 label mismatches (08-01, 08-25, 08-28, 09-05), the same 4 as the audit;
    - 10 with no valid onset (0–2 per session);
    - **2 windows outside the trial** (08-07, 08-27; 1 each).
- **Source decoder** (frozen settings, no re-tuning):
  - 85 → **67 channels** kept by the 1 Hz drop; k = 40.
  - **Source CV R² 0.808 ± 0.005** (Chewie 0.715), as a check only.
  - Constants recomputed on 08-01: V_S 220,514 (force units²), target SD 329.3, σ̂² 0.2941, **τ 0.01470**, **λ0′ 0.00480**. FA k = 4 stays fixed.
- **Development pilot** (2- and 4-direction fits; harm in V_S):

| Session | Days | No-adapt test R² | offset | **means** | mmd | fa |
|---|---|---|---|---|---|---|
| 08-05 | 4 | 0.643 | +0.055 (67%) | **+0.400 (95%)** | +0.031 (66%) | +0.026 (62%) |
| 08-06 | 5 | 0.295 | −0.314 (4%) | **+0.038 (57%)** | −0.278 (0%) | −0.312 (1%) |
| 08-07 | 6 | 0.344 | −0.305 (0%) | **+0.172 (73%)** | −0.166 (8%) | −0.331 (1%) |
| 08-08 | 7 | 0.664 | −0.008 (40%) | **+0.373 (99%)** | +0.031 (72%) | +0.011 (50%) |
| pooled | | | −0.143 (28%) | **+0.246 (81%)** | −0.095 (37%) | −0.151 (28%) |

  Each cell is the mean harm (share of fits that are harmful).

- **Harm measurable** (Gate B criteria, means):
  1. 81.2% harmful > 50% ✓
  2. 4/4 sessions > 0 ✓
  3. session-level mean +0.246, bootstrap 95% CI [+0.105, +0.387] ✓

  → **YES**.
- **spread4 vs adjacent4** (descriptive): spread4 has lower mean harm in **4/4 sessions for every adapter**. For means: spread4 −0.125 vs adjacent4 +0.218.
- **Scores** (descriptive, 4 sessions): R (means) AUROC 0.735 [0.692, 0.947]; R_MA 0.736 [0.682, 0.971].
- **08-06 and 08-07** have low no-adaptation R² (0.30, 0.34). There, offset, mmd and fa *improve* the omitted directions (harm about −0.3). means does not, because it has no offset term, the same pattern as Study 1.
- **Recording settings** (xds `meta`, all 20 files):
  - There are no threshold or gain fields.
  - `knownProblems` is identical in every file: encoder timestamps interpolated; no electrode map file.
  - The raw file name changes from `IsoBoxCO` (07-30 … 09-08) to **`IsoCO` (10-29, 11-02)**, which may mean a changed setup. Both are final sessions.
  - The firing-rate swings cannot be explained from `meta`. No pipeline change (decision 7).

**Decision:** none beyond 051b655. FROZEN_v2 is not drafted. The open items are below.
**Evidence:**
- Commits 051b655 (decisions), e8b0888 (loader), b619669 (pilot script, before running), and this commit.
- `src/irp/jango.py`, `src/irp/data.py` (helpers), `src/irp/model.py` (dispatch).
- `scripts/make_calib_subsets.py`, `scripts/run_jango_pilot.py`.
- `results/jango_calib_subsets/`, `results/jango_pilot/` (selection.csv, source.json, fits.csv, per_session.csv, layout.csv, summary.txt, memory.json), `results/jango_pilot.log`.
- `docs/figures/jango_pilot_harm.png`.

**Thesis section affected:** Methods (Study 2 pipeline); Results (Study 2 pilot, descriptive).
**Open questions (for Wasif):**
1. Accept the baseline window [go − 200 ms, go)? This is my implementation of "the hold before the go cue".
2. 10-29 and 11-02 come from an `IsoCO` file, not `IsoBoxCO`. Keep them as final (the rule is by date only), with a pre-registered sensitivity check without them?
3. Which Study 1 claims does Study 2 test (RQ2 R/R_MA for means; RQ3 restriction with Study 1's frozen §8 values; layout)? With what pass rules and session thresholds (12 final → ⌈0.8 × 12⌉ = 10)?
4. A 09-30-style sensitivity rule for 08-06 / 08-07 (low no-adaptation R²)? I suggest none, since these are development sessions only.

![Jango pilot](figures/jango_pilot_harm.png)

## 2026-12-21 — Study 2: decisions on the phase-2 open points and the confirmatory tests (Wasif)
**Step:** Study 2, FROZEN_v2 draft (before any final Jango neural data is read)
**Decisions (Wasif, 2026-12-21):**
1. **Baseline** = mean force in the 200 ms before the go cue: accepted.
2. **10-29 and 11-02** (`IsoCO` files) stay final sessions. A **pre-registered sensitivity analysis without them** is added.
3. **Tests:**
   - **Primary H1:** means, spread4 vs adjacent4, direction-balanced D_s; ≥ 10 of 12 sessions **and** session-bootstrap CI (10,000 resamples, seed 2026) below 0.
   - **Secondary** (each judged alone):
     - H2: the same test for offset and fa;
     - H3: offset, opposite2 vs adjacent2;
     - H4: R_MA for means (pooled AUROC ≥ 0.7, session CI lower end > 0.5), plus U per-session median AUROC ≥ 0.7;
     - H5: Plan A replication (drift size and drift models rules, ≥ 10 of 12).
   - **RQ3 restriction:** descriptive only.
   - **Sensitivity analyses:** without 10-29 / 11-02, and without flagged sessions.
4. **No low-R² rule** for development days. For final sessions, Study 1's within-day staleness flag (FROZEN.md §9) applies, as a sensitivity analysis only.

**Evidence:** this commit; written into `FROZEN_v2.md` (DRAFT) in the next commit.
**Thesis section affected:** Methods (Study 2 tests).
**Open questions:** the operational details I filled in are listed in FROZEN_v2.md §12 for confirmation.

## 2026-12-21 — Study 2: answers on the FROZEN_v2 open points; Study 1 FA "B = 32" logged under FROZEN.md §14
**Step:** Study 2, FROZEN_v2 draft (still DRAFT; Jango final sessions locked)
**Decisions (Wasif, 2026-12-21), written into FROZEN_v2.md §5, §7, §8, §12:**
1. H4a (R_MA) and H4b (U) stay two separate tests.
2. H5 is defined as drafted: the same verdict as Study 1's development data under ≥ 10 of 12, for 9 items, with no overall verdict.
3. Jango FA stable set **B = round(0.6 × kept) = 40**, frozen.
4. Sessions with no AUROC (one class only) are left out of the H4b median and reported. If fewer than 6 sessions have an AUROC, H4b is **"not testable"**.
5. Dry-run the D_s code (H1–H3 form) on the 4 development sessions, to check that it works. Report the numbers; change no rule afterwards unless the code itself is wrong.

**Study 1 implementation error (FROZEN.md §14 record):**
- **What the code did:** `FAAdapter` uses `n_stable = round(STABLE_FRAC × kept channels)` (`src/irp/adapters.py` line 313; `scripts/run_adapters_fa.py` line 141). That is 32 for Chewie (53 kept) but **23 for Mihili** (38 kept).
- **What the frozen rule says:** FROZEN.md §10 lists "B = 32" among the fixed numbers that stay fixed for Mihili.
- **How it was found:** while writing FROZEN_v2.md §5 (2026-12-21), by checking which B the code would use for Jango (67 kept → 40). A search of `scripts/` and `src/` showed that no script sets B = 32 explicitly.
- **Effect:** Mihili's FA results (Plan B, exploratory E1–E4) are descriptive only. FA is in none of Study 1's 10 confirmatory tests, so **no Study 1 verdict changes**.
- **Fix (decided, not yet done):** re-run Mihili's FA with B = 32 on a separate branch later. Keep both outputs, with the earlier run in a `*_v1_invalid` folder (§14), and state the differences.

**Evidence:** this commit (FROZEN_v2.md draft updated in the same commit).
**Thesis section affected:** Methods (Study 2 tests); Study 1 Results (FA, Mihili; descriptive).
**Open questions:** the Mihili FA re-run is pending.

## 2026-12-21 — Study 2: D_s code dry run on the 4 development sessions (code check, not a test)
**Step:** Study 2, before freezing FROZEN_v2.md (§12 (5))
**What I did:**
- Wrote `src/irp/layout_test.py`: per-direction MSE rows, direction-balanced family harm H_F, D_s, and the H1–H3 verdict (10,000 session resamples, seed 2026). Tests are in `tests/test_layout_test.py`.
- Wrote `scripts/run_jango_ds.py` (none, offset, means and fa on all 2- and 4-direction frozen subsets, with the Study 1 setup code). Committed in 0544490 **before** the run.
- Ran it on the 4 development sessions: 104 s, 4 workers.

**Why:** Check that the H1–H3 code works before freezing. This is not a test, and no rule depends on these numbers.

**What I found:**
- **Code check:** the trial-weighted omitted harm rebuilt from the per-direction rows equals the pilot's `fits.csv` on all 1,056 fits for offset, means and fa (max |difference| 4.4e-16). The code is correct, so nothing was changed.
- **Dry-run numbers** (× V_S; n_min = 4 of 4 for 4 sessions):

| Test | D_s 08-05 / 08-06 / 08-07 / 08-08 | Mean [bootstrap 95% CI] | Would pass? |
|---|---|---|---|
| H1 means, spread4 − adjacent4 | −0.353 / −0.343 / −0.361 / −0.309 | −0.341 [−0.357, −0.320] | yes |
| H2 offset, spread4 − adjacent4 | −0.084 / −0.063 / −0.057 / −0.045 | −0.062 [−0.077, −0.050] | yes |
| H2 fa, spread4 − adjacent4 | −0.050 / −0.048 / −0.049 / −0.043 | −0.047 [−0.049, −0.044] | yes |
| H3 offset, opposite2 − adjacent2 | −0.096 / −0.058 / −0.052 / −0.043 | −0.062 [−0.085, −0.047] | yes |

- With only 4 sessions, the bootstrap interval is narrow and of little meaning. These are development data, already used to form the hypotheses.

**Decision:** none. No rule is changed; FROZEN_v2.md stays DRAFT and Jango final sessions stay locked.
**Evidence:**
- Commit 0544490 (code, before the run) and this commit.
- `results/jango_ds/development/` (dirs.csv, ds.csv, verdicts.csv, check.txt, summary.txt, memory.json), `results/jango_ds_dev.log`.

**Thesis section affected:** Methods (Study 2 tests).
**Open questions:** none.

## 2026-12-21 — Study 2 final run (FROZEN_v2.md §8): Jango final sessions, all 16 tests
**Step:** `feat/jango-final`. FROZEN_v2.md frozen in 06241c9 (tag `study2-frozen`, approved by Wasif); merged a181cc6 and pushed. Run exactly as frozen, in order: §13 checks → §9 flag → Plan A (H5) → Plan B (H1–H4, RQ3 descriptive) → sensitivity (§9).
**What I did:**
- **Plumbing before any final run** (committed first; no rule, setting or session list changed):
  - **Loading (0345f8d):** `run_drift_size.py` and `run_drift_models.py` now load through `model.load` / the new `model.select_trials`. FROZEN_v2 §2 says Jango is read only through `model.load`. Study 1's development outputs were **byte-identical** (13 CSV/verdict files re-run and compared).
  - **Script options:** `sessions.run_plan` accepts Jango.
  - **RQ3 (0d7e4fd):** `run_restrict.py` gained a subsets-folder parameter and Jango's λ0′ / τ from `jango_pilot/source.json`. It asserts that the frozen values match the FROZEN_v2 §7 table and labels the criterion as descriptive for Jango. Study 1 defaults are unchanged.
  - **Pre-check:** both Plan A scripts were run once on the 4 Jango **development** sessions (descriptive, `results/development/Jango/`) to confirm they work.
- **New scripts** (committed before running):
  - `run_jango_final_checks.py` (§13);
  - `run_jango_final_b.py` (Plan B fits with `run_score_real.session_job`, unchanged, `final=True`; H4a, H4b);
  - `run_jango_table.py` (16-test table, sensitivity sets).

  Existing scripts used unchanged: `run_within_day_drift.py` (§9), `run_drift_size.py` / `run_drift_models.py` (H5), `run_jango_ds.py --role final` (H1–H3), `run_restrict.py --monkey Jango --role final` (RQ3).
- **Memory-safe:** 4 spawn workers, 1 BLAS thread each, peak worker 283 MB.
- **Run times:** checks 23 s, flag 11 s, Plan A 57 s + 13 s, Plan B 562 s, D_s 77 s, RQ3 67 s.

**What I found:**
- **§13 exclusion checks:**
  - **12/12 sessions pass**; none excluded. Label R² 0.970–0.990; 204–226 kept trials; calibration pool ≥ 12 per direction; all 276 subsets per session match.
  - **Rate re-check:** max difference 0.16 Hz. Investigated: the `spikes` cells also hold spikes before the binned frame starts (0.3 s). For example, 09-08 elec71 has 417,491 spikes vs 417,349 in `spike_counts`. Not a loader error.
  - Noted: that channel fires at ~464 Hz.
- **§9 flag:** **no session flagged** (0/12 stale; 11-02 has "no offset to correct"), so "without flagged sessions" = the primary set.
- **All 16 tests** (12 sessions, need 10/12):

| Test | Estimate [95% CI] | Verdict |
|---|---|---|
| **H1 (primary)** means, spread4 − adjacent4, D_s | **−0.367 [−0.403, −0.332]**, D_s < 0 in 12/12 | **PASS** |
| H2-offset, spread4 − adjacent4 | −0.147 [−0.178, −0.118], 12/12 | PASS |
| H2-fa, spread4 − adjacent4 | −0.113 [−0.140, −0.092], 12/12 | PASS |
| H3 offset, opposite2 − adjacent2 | −0.150 [−0.182, −0.122], 12/12 | PASS |
| H4a R_MA (means), pooled AUROC | 0.754 [0.706, 0.843] | PASS |
| H4b U (means), median per-session AUROC | 0.882 (12 sessions; range 0.686–0.957) | PASS |
| H5.1–3 drift exceeds noise (pop / elec / \|ΔPD\|) | YES 12/12, 12/12, 12/12 | PASS ×3 |
| H5.4–6 behaviour explains drift | NO 0/12, 0/12, 0/12 | PASS ×3 |
| H5.7 M2 beats M1 and M0 | YES 12/12 | PASS |
| H5.8 M3 adds little | YES (M3 better 0/12) | PASS |
| H5.9 gain vs rotation | mostly gain (12/12) | PASS |

- **Sensitivity, without 10-29 and 11-02** (10 sessions, need 8): all 16 pass. H1 −0.358 [−0.399, −0.320], 10/10; H4a 0.723 [0.681, 0.822]; H4b 0.899.
- **Checks:**
  - The per-direction rows rebuild Plan B's trial-weighted harm on all 3,168 fits (max difference 5.6e-16).
  - The H5 verdicts recomputed by the table script reproduce the Plan A verdict files.
  - Trial-weighted view: means spread4 < adjacent4 in 12/12 sessions (−0.218 vs +0.149).
- **Descriptive (no verdict):**
  - **Pooled harm** (2- and 4-direction): means **+0.170 (68.5% harmful)**; offset −0.150 (32.8%); mmd −0.142 (29.0%); fa −0.208 (25.6%). mmd converged in 99.9% of fits.
  - **08-25, 08-26, 08-27** have **negative no-adaptation R²** (−0.04, −0.10, −0.03), meaning very large drift. There every adapter, means included, improves the omitted directions on average (means −0.09 to −0.18). These days were not flagged, because the within-day rule concerns staleness, not drift size.
  - **RQ3 (descriptive only):** frozen values λ0 4,801, ρ 0.0178, γ 506 / 104.7 / 16.54. The criterion as computed is met: Δ = E_O(selective) − E_O(shrinkage) = −0.085 [−0.160, −0.017], E_C ratio 0.782. E_O: none 1.131, A0 1.273, selective 1.041, shrinkage 1.126. This is **not a test** in Study 2.
  - **Plan A descriptive:**
    - drift size V3 (timing-sensitive): YES;
    - pure-gain check: NOT consistent (pooled slope 1.852 [1.342, 2.340]);
    - within-day V1 / V2: NO (0/12).
- **§14:** no implementation error found in this run.

**Decision:** none. Results reported as is; not merged.
**Evidence:**
- Commits 06241c9 (freeze), 0345f8d, 0d7e4fd (plumbing and scripts, before the runs), and this commit.
- `results/final/Jango/` (final_checks, within_day_drift, drift_size, drift_models, score_real, restrict, table), `results/jango_ds/final/`.
- Logs `results/jango_final_{drift_size,drift_models,b,ds,restrict}.log`.
- Figures `docs/figures/final_jango_{ds,restrict,drift_size,drift_models,within_day_drift}.png`.

**Thesis section affected:** Results (Study 2: H1–H5, RQ3 descriptive); Discussion (layout advice; harm prediction in a second monkey and task).
**Open questions:**
- How should H4 passing on Jango be read, given that Study 1's 2a failed for Mihili? A different task, target and monkey: to be discussed with the supervisor.
- The three negative-R² days (08-25 to 08-27).

![Jango final D_s](figures/final_jango_ds.png)

## 2026-12-21 — Docs: explainer 05 (experiments: Study 1 final, exploratory, Study 2)
**Step:** docs only (`docs/explained-05`). `feat/jango-final` merged into `main` (419cf16). No new computing; no rule or frozen file changed.
**What I did:** wrote `docs/explained/05_experiments.md` in the same 10-part style as 01–04. It covers:
- Study 1 final results: checks, Plan A, and the 10 confirmatory tests.
- The exploratory analyses E1–E5 and the read-only audit, all labelled exploratory. It includes the corrected geometry wording: the 19 Dec prediction was about drift-estimate variance, "NOT decoder harm".
- Study 2 (Jango): audit, setup, pilot, FROZEN_v2, all 16 tests, sensitivity and limits.

19 existing figures are embedded.
**Why:** CLAUDE.md requires an explainer at the end of each phase; B6 (experiments) and Study 2 are finished.
**What I found:** all numbers were copied from the research-log entries; there are no new numbers. Mihili **FA** numbers are the B = 23 values as first logged; the explainer points to `fix/mihili-fa-b32` for the B = 32 re-run.
**Decision:** none.
**Evidence:** this entry's commit; `docs/explained/05_experiments.md`.
**Thesis section affected:** Results and Discussion (source text).
**Open questions:** when `fix/mihili-fa-b32` is merged, update the Mihili FA numbers in 05 if they change.

## 2026-12-21 — Docs: status checklist and README (Study 1 final, exploratory, Study 2)
**Step:** docs only (`docs/status-2026-12-21`). No rule, build order or frozen file changed.
**What I did:**
- **`CLAUDE.md`, "Current status":** ticked the final-session checks, Study 1 Plan A and Plan B (10 tests, 2 PASS), the exploratory analyses E1–E5 and Study 2 (16/16 PASS), each with its merge commit. Listed the two open docs/fix branches (`fix/mihili-fa-b32`, `docs/explained-05`). Set "Now:" to thesis writing. In the plain-language section, the "Written:" list now names 05 (on its branch).
- **`README.md`:** status table (B5, B6 Study 1, Study 2, thesis writing), a short summary of each study, the Jango data, the final-run and Study 2 commands, links to explainers 04 and 05 and to FROZEN_v2.md, and the list of built modules.

**Why:** the user asked for it; the checklist and README were out of date (README still said B5 / B6 "Not started").
**What I found:** all numbers were copied from the research log.
**Decision:** none.
**Evidence:** this entry's commit; `CLAUDE.md`, `README.md`.
**Thesis section affected:** none.
**Open questions:** —

## 2026-12-21 — FROZEN.md §14 fix: Mihili FA re-run with the frozen B = 32 (descriptive only)
**Step:** `fix/mihili-fa-b32`. The implementation error was logged on 2026-12-21 ("Study 2: answers on the FROZEN_v2 open points"). `feat/jango-final` merged into `main` (419cf16) before this branch.
**What I did:**
- **Fix:** `run_score_real.fa_options(sfa, monkey)` passes `n_stable = FA_B_STUDY1 = 32` (FROZEN.md §10) for Study 1 monkeys and leaves Jango at round(0.6 × 67) = 40 (FROZEN_v2 §5). `run_score_real`, `run_exploratory_compute` and `run_exploratory2_compute` use it. Chewie already had 32 (= round(0.6 × 53)), so only Mihili changes. No rule, setting, session list or library default changed.
- **Old outputs kept (§14):** `results/final/Mihili/score_real_v1_invalid/`, `results/exploratory_v1_invalid/`, `results/exploratory2_v1_invalid/` (B = 23).
- **Re-runs:** only Mihili's batches were removed and recomputed; Chewie batches were reused. Then `run_score_real.py --monkey Mihili --role final`, both exploratory compute scripts and `run_exploratory.py` / `run_exploratory2.py` were re-run (4 workers, memory-safe; log `results/mihili_fa_b32.log`).
- **Comparison:** `scripts/compare_mihili_fa_b32.py` → `results/final/Mihili/fa_b32_compare.txt`.

**What I found:**
- **No confirmatory verdict is affected:**
  - All 27 non-FA columns of Mihili's 2,760 Plan B fits are identical (max |difference| 0), and so are `claim2b.csv` and `per_session_auroc.csv`.
  - In `test.csv` only the descriptive row "R_MA (fa, unvalidated)" changed. All primary rows are identical.
  - `run_confirmatory_table.py` rebuilt from the new outputs gives a **byte-identical** 10-test table (2 PASS, 8 FAIL).
  - Restriction (means only) was not re-run.
  - In the exploratory outputs, all Chewie rows and all Mihili non-FA columns are identical.
- **How Mihili FA changed** (2- and 4-direction fits; harm in V_S):

| | B = 23 (invalid) | B = 32 (frozen) |
|---|---|---|
| mean harm | −0.116 | −0.142 |
| share harmful | 35.5% | 31.9% |
| test-half R², 2 / 4 / 8 directions | 0.403 / 0.492 / 0.555 | 0.429 / 0.507 / 0.560 |
| R_MA (fa) AUROC, unvalidated | 0.533 [0.403, 0.687] | 0.486 [0.347, 0.644] |
| harm / share harmful: adjacent2 | −0.034 / 0.47 | −0.070 / 0.43 |
| adjacent4 | −0.143 / 0.36 | −0.167 / 0.33 |
| opposite2 | −0.164 / 0.26 | −0.184 / 0.21 |
| spread4 | −0.241 / 0.07 | −0.247 / 0.05 |
| spread4 < adjacent4 (sessions) | 10/10 | 10/10 |

- **Per session:** mean harm falls (FA becomes slightly safer) in all 10 sessions, by 0.006 (02-25) to 0.059 (02-17). The 4 sessions with positive mean harm stay positive (02-28 +0.076, 03-03 +0.031, 03-06 +0.084, 03-07 +0.111).
- **Exploratory E3 (Mihili FA E_O):**

| Layout | E_O, B = 23 | E_O, B = 32 |
|---|---|---|
| adjacent2 | 1.152 | 1.125 |
| adjacent4 | 1.061 | 1.041 |
| opposite2 | 1.043 | 1.026 |
| spread4 | 0.973 | 0.968 |

  The E3 table's Mihili FA cells change accordingly (e.g. adjacent2 0.47 / −0.03 / 1.15 → 0.43 / −0.07 / 1.125). In E4 and E5, only the Mihili FA lines change (13 and 14 summary lines). **No exploratory reading changes:** spread4 is still the safest layout for FA, and FA still harms less than means.
- **Figures updated** (Mihili FA panels): `final_mihili_score_real.png`, `exploratory_e3_layout.png`, `exploratory_e4_severity.png`. The B = 23 versions remain in git history (`main`).

**Decision:** none. The B = 32 numbers replace the B = 23 numbers for Mihili FA wherever FA is reported (all descriptive); both are kept.
**Evidence:** this entry's commit; `scripts/run_score_real.py` (`fa_options`), `scripts/compare_mihili_fa_b32.py`; `results/final/Mihili/fa_b32_compare.txt`, `results/*_v1_invalid/`, `results/mihili_fa_b32.log`.
**Thesis section affected:** Study 1 Results (FA, Mihili; descriptive); Methods (bug-fix record under FROZEN.md §14).
**Open questions:** update the Mihili FA numbers in `docs/explained/05_experiments.md` (`docs/explained-05`) after both branches are merged.

## 2026-12-21 — Docs: branches merged; explainer 05 uses the Mihili FA B = 32 numbers
**Step:** docs only, on `main`. Merged `fix/mihili-fa-b32` (9d374c6), `docs/explained-05` (b1478d6) and `docs/status-2026-12-21` (3fa3dd4), in that order. The research-log conflicts were resolved by keeping all entries; the three 2026-12-21 entries are in commit order (explainer 05, status, FA fix), and no line from any branch was lost (checked line by line).
**What I did:**
- `docs/explained/05_experiments.md`: Mihili FA now uses the B = 32 values (mean harm −0.142, 31.9% harmful; was −0.116, 35.5%). The pointer note was removed and replaced with a one-line mention of the §14 fix under the harm table. The problems-table row and the "where the proof is" list were updated.
- The other FA statements in 05 still hold with B = 32 (spread4 < adjacent4 in 10/10 Mihili sessions).
- `CLAUDE.md` checklist: the FA re-run and explainer 05 are ticked with their merge commits. `README.md` now links 05 directly.
**Why:** open question of the FA-fix entry above.
**What I found:** no new numbers; all values come from the FA-fix entry.
**Decision:** none.
**Evidence:** this entry's commit; `docs/explained/05_experiments.md`, `CLAUDE.md`, `README.md`.
**Thesis section affected:** none (docs).
**Open questions:** —

## 2026-12-22 — Correction: Study 2 has 15 tests, not 16
**Step:** docs only (`docs/fix-test-count`), after a read-only audit of the frozen protocol and the saved outputs. No analysis was run.
**What I did:** matched every test ID in FROZEN_v2.md §7 (tag `study2-frozen`, 06241c9) to its row in `results/final/Jango/table/tests.csv` (output commit 71446fb).
**What I found:**
- **15 tests:** H1 (1), H2-offset and H2-fa (2), H3 (1), H4a and H4b (2), H5.1–H5.9 (9). `tests.csv` has exactly 15 rows for the 12-session set and 15 for the set without 10-29 / 11-02. No row is missing or extra.
- **Cause:** an addition error in FROZEN_v2.md §7 ("15 secondary tests and 16 tests in total"). The IDs listed there are 14 secondary tests plus H1. The wrong total was then copied into other documents.
- **All 15 pass.** No test, rule, estimate or verdict changes.

**Corrects these earlier log entries (their text is left as written; read "16" as "15"):**
- 2026-12-21 "Study 2 final run": the title, `run_jango_table.py` "(16-test table)", "All 16 tests", and "all 16 pass" (sensitivity).
- 2026-12-21 "Docs: explainer 05": "all 16 tests".
- 2026-12-21 "Docs: status checklist and README": "Study 2 (16/16 PASS)" → 15/15.

**Decision (Wasif, 2026-12-22):** correct the count in `docs/explained/05_experiments.md`, `README.md` and `CLAUDE.md`; FROZEN_v2.md only gets a dated note at the end.
**Evidence:** this entry's commit; `FROZEN_v2.md` §7; `results/final/Jango/table/tests.csv`.
**Thesis section affected:** Methods and Results (Study 2: number of tests).
**Open questions:** `scripts/run_jango_table.py` (docstring and printed title) and its saved `summary.txt` still say 16. They are code and output, not documents, so they were not changed. Earlier commit messages also say 16.

## 2026-12-22 — Correction: test count in `scripts/run_jango_table.py`
**Step:** wording only, on `main`. `docs/fix-test-count` merged first.
**What I did:** changed "16 tests" to "15 tests" in the script's description and printed title. Nothing was re-run and no computation changed.
**Note:** the saved `results/final/Jango/table/summary.txt` keeps its old title ("all 16 tests"). It is the original output and is left as written; its rows list the correct 15 tests.
**Decision (Wasif, 2026-12-22):** correct the script, do not re-run it. This closes the open question of the entry above.
**Evidence:** this entry's commit.
**Thesis section affected:** none.
**Open questions:** —

## 2026-12-22 — Results provenance: SHA-256 manifest and backup
**Step:** `chore/results-manifest`. No analysis was run and no result was changed.
**What I did:**
- `scripts/make_results_manifest.py` wrote `results/MANIFEST.sha256`: one SHA-256 per file under `results/final`, `results/jango_ds`, `results/exploratory*` (including the `*_v1_invalid` folders and two run logs), `results/calib_subsets` and `results/jango_calib_subsets`.
- Only the manifest is committed (one exception line in `.gitignore`); the results stay git-ignored.
- Copied those files to `Neural_Movement_Decoding/backups/results_2026-12-22/`, together with the manifest. The script refuses to overwrite an existing manifest or backup.

**Why:** results are git-ignored, so commit hashes in this log prove the code but not the output files. The manifest fixes what the outputs were on 2026-12-22.
**What I found:**
- **572 files, 295.9 MB.** The copy matches the manifest for all 572 files, checked by the script and independently with `sha256sum -c`.
- SHA-256 of the manifest itself: `6a7d8cbed531e8b9daf36b95a4831b8297747c8740459c93d628d4f1ef51311f`.

**Limits:** the manifest shows that files have not changed **since 2026-12-22**. It does not prove which code commit made them, or that they were unchanged between the run (e.g. 2026-12-21 for Jango) and that date. The backup is on the same disk as the originals, so it does not protect against a disk failure.
**Decision:** none.
**Evidence:** this entry's commit; `results/MANIFEST.sha256`, `scripts/make_results_manifest.py`, `tests/test_results_manifest.py`.
**Thesis section affected:** Methods (reproducibility).
**Open questions:** a second copy on another disk or cloud storage.

## 2026-12-22 — EXPLORATORY E6 "why spread works": rule (written BEFORE computing)
**Status:** EXPLORATORY, after all final results. The layout effect (D_s < 0) is already known; E6 only describes how it arises. No frozen output, rule or verdict changes.
**Question:** does spread4 harm less than adjacent4 because it makes smaller changes to the predictions, better-aimed changes, or both?
**Data:** all frozen 4-direction fits (24 spread4 + 96 adjacent4 per session) of the **means** and **offset** adapters. Groups: Jango final (12), Chewie final (6), Mihili final (10). Frozen pipeline, no tuning.

**Definitions** (test half, window bins; y = measured output, p = prediction without update, q = updated prediction):
- r = y − p (error to be corrected), c = q − p (change made by the update).
- Exact split of the error change: ‖y−q‖² − ‖y−p‖² = ‖c‖² − 2 r·c.
- Per fit and omitted direction k, averaged over test trials and bins and divided by V_S:
  - **size_k** = mean ‖c‖² (always ≥ 0: the cost of changing anything);
  - **direction_k** = −2 mean(r·c) (negative when the change points towards the true correction);
  - size_k + direction_k = h_k, the per-direction harm of H1.
- Direction-balanced per layout as in H1: mean over the fits that omit k, then equal weight over the 8 directions. Then D_s = D_size + D_direction (spread4 − adjacent4).

**Checks, in this order:**
1. **First, before any split is computed or saved:** the recomputed trial-weighted omitted harm equals `harm_means` / `harm_offset` in `results/final/<monkey>/score_real/fits.csv` for every fit, tolerance 1e-9. If any session fails: stop and report.
2. size_k + direction_k equals the directly computed error change (1e-9).
3. D_size + D_direction equals the saved D_s (1e-9). Jango: `results/jango_ds/final/ds.csv` (H1, H2-offset). Chewie and Mihili have no saved D_s table, so D_s is built from the saved per-direction errors in `results/exploratory2/batches/*_dir.csv`.

**Reading rule, per monkey and adapter** (a part "contributes" if its difference is < 0 in ≥ ⌈0.8 n⌉ sessions **and** its session-bootstrap 95% CI is below 0; 10,000 resamples, seed 2026):
- only D_size contributes → "smaller changes"; only D_direction → "better-aimed changes"; both → "both"; none → "unclear".
- The share of D_s from each part is reported from the session means.
- **Caveat fixed now:** the direction part also grows with the size of the change, so a more negative direction part can mean a larger useful push instead of a better aim. A scale-free **aim** measure is therefore reported next to it: aim = mean(r·c) / √(mean‖r‖² · mean‖c‖²), from direction-balanced means per session and layout (1 = perfect aim, 0 = unrelated, < 0 = wrong way). If D_direction contributes but aim is not higher for spread4 by the same criterion, the text says "larger useful push", not "better aimed".

**Also reported, from saved outputs only:** per session, whether spread4's direction-balanced harm H_spread4 is below 0 (better than no update), with the number of sessions per monkey and adapter. The trial-weighted mean harm is given next to it.
**Limits known in advance:** descriptive; the thresholds are mine and exploratory; the split says how errors change, not what causes the layout effect in the brain.
**Evidence:** this commit (rule only; no E6 code or number exists yet).
**Thesis section affected:** Discussion (exploratory).

## 2026-12-22 — EXPLORATORY E6 "why spread works": results
**Status:** EXPLORATORY, after all final results. No frozen output, rule or verdict changed: all 572 files of the 2026-12-22 manifest still have the same SHA-256 after the run.
**Step:** `feat/exploratory-3`. Rule: the entry above (8d13176, before any E6 code). Code: 60702ba, committed before running.
**What I did:** recomputed p and q with the frozen pipeline for all 4-direction means and offset fits (28 sessions × 120 fits × 2 adapters = 6,720; 88 s, 4 workers, ≤ 297 MB each) and split the error change into size and direction parts.

**Checks (all passed):**
1. Recomputed vs saved harm: maximum difference 0 (1e-9 allowed) in every session, checked before any split.
   - Gap found in my own check: it used Python's `max()`, which ignores NaN, so a missing saved value would have passed. I fixed the code and repeated the check independently from the saved split rows: 6,720 of 6,720 fits compared, 0 missing, maximum difference 6.7e-16. The compute step was not re-run.
2. size + direction = error change: 1.6e-15.
3. The parts add up to the saved D_s: 3.9e-16.

**What I found** (spread4 − adjacent4, × V_S; mean [95% session bootstrap], sessions with the expected sign):

| Monkey | Adapter | D_s | Size part | Direction part | Share of D_s, size / direction | Aim, spread4 vs adjacent4 | Aim difference |
|---|---|---|---|---|---|---|---|
| Jango | means | −0.367 | −0.135 [−0.151, −0.116], 12/12 | −0.232 [−0.278, −0.190], 12/12 | 37% / 63% | 0.54 vs 0.24 | +0.301 [+0.248, +0.366], 12/12 |
| Jango | offset | −0.147 | −0.042 [−0.051, −0.033], 12/12 | −0.105 [−0.127, −0.085], 12/12 | 28% / 72% | 0.54 vs 0.37 | +0.170 [+0.121, +0.231], 12/12 |
| Chewie | means | −0.447 | −0.121 [−0.176, −0.065], 5/6 | −0.327 [−0.382, −0.274], 6/6 | 27% / 73% | 0.40 vs 0.15 | +0.258 [+0.240, +0.279], 6/6 |
| Chewie | offset | −0.194 | −0.057 [−0.072, −0.043], 6/6 | −0.137 [−0.171, −0.105], 6/6 | 29% / 71% | 0.42 vs 0.24 | +0.185 [+0.122, +0.252], 6/6 |
| Mihili | means | −0.347 | −0.233 [−0.277, −0.191], 10/10 | −0.114 [−0.149, −0.082], 10/10 | 67% / 33% | 0.49 vs 0.33 | +0.163 [+0.129, +0.207], 10/10 |
| Mihili | offset | −0.049 | −0.013 [−0.016, −0.009], 10/10 | −0.036 [−0.046, −0.028], 10/10 | 26% / 74% | 0.50 vs 0.42 | +0.088 [+0.041, +0.154], 10/10 |

- **Reading by the rule: "both" in all 6 cases.** Spread4 makes smaller changes **and** better-aimed changes. The aim measure, which does not depend on the size of the change, is higher for spread4 in every session.
- **The direction part is the larger one** in 5 of 6 cases (63–74% of D_s). The exception is the means adapter on Mihili, where smaller changes give 67%.
- One session goes against the size part (Chewie means: 5/6).

**Plain language:** an update is like a push on the decoder's output. Pushing costs something, and it pays off only if the push goes towards the true correction. After calibrating every other direction, the push in the uncalibrated directions is a bit smaller and points more towards the right place. After calibrating four neighbours, the push is bigger and points less well. So spread wins **both** ways, mostly by better aim.

**Is spread4 better than no update?** Direction-balanced H_spread4 from saved outputs ("yes" = below 0):

| Monkey | Session | means | offset |
|---|---|---|---|
| Jango | 20150809 | −0.044 yes | −0.095 yes |
| Jango | 20150820 | −0.033 yes | −0.038 yes |
| Jango | 20150824 | −0.055 yes | −0.161 yes |
| Jango | 20150825 | −0.504 yes | −0.596 yes |
| Jango | 20150826 | −0.564 yes | −0.707 yes |
| Jango | 20150827 | −0.596 yes | −0.645 yes |
| Jango | 20150828 | −0.090 yes | −0.122 yes |
| Jango | 20150905 | −0.379 yes | −0.391 yes |
| Jango | 20150906 | −0.122 yes | −0.164 yes |
| Jango | 20150908 | −0.010 yes | −0.101 yes |
| Jango | 20151029 | −0.160 yes | −0.125 yes |
| Jango | 20151102 | −0.066 yes | −0.001 yes |
| Chewie | 20161011 | +0.076 **no** | −0.174 yes |
| Chewie | 20161012 | −0.565 yes | −0.484 yes |
| Chewie | 20161013 | −0.096 yes | −0.201 yes |
| Chewie | 20161102 | +0.273 **no** | −0.007 yes |
| Chewie | 20161103 | −0.015 yes | −0.135 yes |
| Chewie | 20161104 | −0.139 yes | −0.168 yes |
| Mihili | 20140211 | −0.452 yes | −0.464 yes |
| Mihili | 20140217 | −0.242 yes | −0.298 yes |
| Mihili | 20140218 | −0.330 yes | −0.448 yes |
| Mihili | 20140225 | −0.309 yes | −0.507 yes |
| Mihili | 20140227 | +0.149 **no** | −0.148 yes |
| Mihili | 20140228 | +0.120 **no** | −0.035 yes |
| Mihili | 20140303 | +0.105 **no** | −0.089 yes |
| Mihili | 20140304 | −0.204 yes | −0.399 yes |
| Mihili | 20140306 | +0.152 **no** | −0.035 yes |
| Mihili | 20140307 | +0.042 **no** | −0.006 yes |

- **offset: below 0 in 28/28 sessions** (Jango 12/12, Chewie 6/6, Mihili 10/10), but close to 0 in some (e.g. Jango 11-02 −0.001).
- **means: below 0 in 21/28** (Jango 12/12, Chewie 4/6, **Mihili 5/10**). So for means, spread4 is safer than adjacent4 everywhere, but it is **not always safe**: in 7 sessions it is still worse than no update.
- The trial-weighted version gives the same counts. For comparison, adjacent4 is below 0 in 5/28 (means) and 14/28 (offset) sessions.

**Limits:**
- Descriptive, on sessions whose layout effect was already known. The thresholds are my own and exploratory.
- The split shows **how** the errors change, not **why** the aim is better. It agrees with E5 for offset (spread4 cancels more of the direction-dependent drift), but does not test that mechanism.
- "Below 0" is the sign of a session mean, with no within-session uncertainty.

**Decision:** none.
**Evidence:**
- This entry's commit; `src/irp/change_split.py`, `tests/test_change_split.py`, `scripts/run_exploratory3_compute.py`, `scripts/run_exploratory3.py`.
- `results/exploratory3/` (batches, check_harm.csv, exploratory_e6_*.csv, exploratory3_summary.txt, config.json). These are new files, not in the 2026-12-22 manifest or backup.
- Figures `docs/figures/exploratory_e6_split.png`, `exploratory_e6_spread_harm.png`.

**Thesis section affected:** Discussion (why spread calibration is safer; exploratory).
**Open questions:** why the means adapter's gain on Mihili comes mostly from size; why spread4 still harms with means in 7 sessions.

![EXPLORATORY E6 split](figures/exploratory_e6_split.png)
![EXPLORATORY E6 spread harm](figures/exploratory_e6_spread_harm.png)

## 2026-12-22 — Results manifest extended with `results/exploratory3/`
**Step:** on `main`, after merging `chore/results-manifest` and `feat/exploratory-3` (all log entries of both kept).
**What I did:** added a `--add` option to `scripts/make_results_manifest.py`. It first checks that every file already listed is unchanged, then appends the new folder. Used it to add `results/exploratory3/` (E6) to `results/MANIFEST.sha256` and to the backup `Neural_Movement_Decoding/backups/results_2026-12-22/`.
**What I found:** 36 files added, the 572 earlier lines unchanged, now **608 files**. Results and backup both match the manifest (script and `sha256sum -c`). SHA-256 of the extended manifest: `f35d3cbced4757a9b998195f0b6c1772dee1c534279fd3da918728678e840b9d` (replaces the value in the manifest entry above).
**Decision:** none.
**Evidence:** this entry's commit; `tests/test_results_manifest.py`.
**Thesis section affected:** Methods (reproducibility).
**Open questions:** a second copy on another disk or cloud storage (still open).

## 2026-12-22 — PILOT (development data): O3 safety gate, rule (written BEFORE computing)
**Status:** PILOT on development sessions only: Chewie 09-28, 09-29, 09-30, 10-06, 10-07 and Jango 08-05, 08-06, 08-07, 08-08. No final session and no Spike file is opened. No frozen output, rule or verdict changes.
**Question:** can the unweighted prediction change U decide, before any omitted-direction data exist, when an update should be refused?

**Set by Wasif (2026-12-22):**
- **Base update:** `means` adapter, all frozen 2- and 4-direction subsets (264 per session: Chewie 1,320, Jango 1,056).
- **Gate:** accept the update if **U < t**, otherwise keep the unchanged decoder. U is the frozen definition (FROZEN.md §7: R with H_C = I, divided by V_S). It uses the source day and the calibration trials only.
- **Threshold grid:** t ∈ {0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2}.
- **Choice rule:** the t with the lowest mean all-target error change (all 8 directions, vs no update) on the tuning animal.
- **Transfer:** choose on Chewie, evaluate on Jango; choose on Jango, evaluate on Chewie.
- **Compared on identical test trials:** never update, always update, gate, half-size update (0.5 × the means update).
- **GO / NO-GO for Spike:** GO only if, in **both** transfer directions, the gate has (a) a lower mean all-target error change than both always and never updating, (b) mean omitted harm ≤ 0, and (c) at least 20% of updates accepted. Otherwise O3 stays exploratory and is not tested on Spike.

**Details fixed here, before computing:**
- Error change = (MSE after the update − MSE without update) / V_S on the test half; negative = better. **All-target** = over all test trials of the 8 directions together (trial-weighted, as the saved harm). "Never" is 0 by definition; a refused update counts as 0 change.
- All means and the 90th percentile are over **all fits of the evaluation set**, including refused ones. Every session has 264 fits, so sessions weigh equally. The layout mix is that of the frozen subsets (36% adjacent2, 18% opposite2, 36% adjacent4, 9% spread4), which favours adjacent layouts.
- Harmful update = omitted harm > 0; helpful = omitted harm < 0. "Harmful accepted" and "helpful rejected" are given as counts and as shares of all harmful / all helpful updates.
- Ties in the choice rule: the smallest t. (a) needs strictly lower values: a gate that accepts everything equals "always", one that refuses everything equals "never", and both fail.
- Half-size update: A → 0.5 A. The decoder is linear in A, so its predictions lie exactly halfway. It is **not** part of the GO rule, but if it beats the gate this is said plainly.
- Descriptive only, not used for GO: results per session, 95% session bootstrap of the mean all-target change (4–5 sessions, so wide), all-target change with equal direction weights, every t on both animals.

**Checks first:** recomputed omitted harm, represented change and R (means) equal the saved development values (`results/score_real/fits.csv`, `results/jango_pilot/fits.csv`) for every fit, tolerance 1e-9, missing values count as failures. Otherwise stop and report. This happens before any U is saved.

**What was already known when writing this:** the development results of the means adapter (Chewie: 88.9% of fits harmful, mean harm +0.395; the Jango pilot), and U's AUROC on the final sessions of Study 1 and 2. U on the development sessions has not been computed. The development sessions were used to build the pipeline, so this is a pilot, not a test.
**Evidence:** this commit (rule only; no pilot code or number exists yet).
**Thesis section affected:** Discussion / future work (O3).

## 2026-12-22 — PILOT (development data): O3 safety gate, results: **NO-GO for Spike**
**Status:** PILOT on development sessions only (Chewie 5, Jango 4). No final session or Spike file was opened; the 608 files in the results manifest are unchanged.
**Step:** `feat/gate-pilot`. Rule: the entry above (033d62a, before any code). Code: bca4a73, committed before running.
**What I did:** recomputed the full and half-size means updates and U for all 2,376 fits (39 s, 4 workers, ≤ 261 MB each), then applied the gate U < t with t chosen on the other animal.
**Check:** recomputed omitted harm, represented change and R equal the saved development values in all 2,376 fits (maximum difference 6.7e-16, none missing).

**What I found.** Both animals choose **t = 0.2**, so the threshold itself transfers. Changes vs no update, / V_S; negative = better; refused updates count as 0:

| Evaluated on (t from) | Policy | Accepted | Harmful accepted | Helpful rejected | Omitted harm | Calibrated change | All-target change [95% session bootstrap] | 90th pct. omitted harm |
|---|---|---|---|---|---|---|---|---|
| Jango (Chewie) | never | 0% | 0 / 857 | 199 / 199 | 0 | 0 | 0 | 0 |
| | always | 100% | 857 / 857 | 0 / 199 | +0.246 | −0.179 | +0.103 [−0.043, +0.249] | +0.595 |
| | **gate** | 26.3% | 171 / 857 (20%) | 92 / 199 (46%) | **+0.009** | −0.052 | **−0.018** [−0.055, +0.019] | +0.082 |
| | half-size | 100% | 857 / 857 | 0 / 199 | +0.037 | −0.137 | −0.022 [−0.106, +0.056] | +0.193 |
| Chewie (Jango) | never | 0% | 0 / 1172 | 148 / 148 | 0 | 0 | 0 | 0 |
| | always | 100% | 1172 / 1172 | 0 / 148 | +0.395 | −0.152 | +0.205 [+0.059, +0.320] | +0.830 |
| | **gate** | 7.6% | 56 / 1172 (5%) | 104 / 148 (70%) | **+0.004** | −0.005 | **−0.00004** [−0.019, +0.015] | 0 |
| | half-size | 100% | 1172 / 1172 | 0 / 148 | +0.087 | −0.150 | +0.004 [−0.088, +0.078] | +0.275 |

("Harmful" and "helpful" are defined by the full-size update.)

| GO criterion | Chewie → Jango | Jango → Chewie |
|---|---|---|
| (a) all-target change below always and never | yes | yes, but only by 0.00004; +0.0001 with equal direction weights |
| (b) mean omitted harm ≤ 0 | **no** (+0.009) | **no** (+0.004) |
| (c) ≥ 20% accepted | yes (26.3%) | **no** (7.6%) |

**Verdict by the rule: NO-GO.** O3 stays exploratory and is not tested on Spike.

**Plain language:** U measures how far an update moves the decoder's predictions. The gate refuses updates that move them a lot. It is good at stopping disasters: average omitted harm falls from +0.25 to +0.01 (Jango) and from +0.40 to +0.004 (Chewie). But it manages this mostly by refusing nearly everything, and more than half of the updates it lets through are still harmful. A small update is a *less* harmful one, not a *helpful* one. The gate ends up close to "never update", which is safe without needing a gate.

**The half-size update is a strong simple baseline.** On all 8 directions it is about as good as the gate (Jango −0.022 vs −0.018; Chewie +0.004 vs 0.000) and keeps most of the calibrated-direction benefit (77% and 98% of the full update's, against 29% and 3% for the gate). It leaves more omitted harm (+0.037 and +0.087). The intervals overlap widely, so neither is shown to be better.

**POST HOC diagnostic (added after the verdict; cannot change it), `results/gate_pilot/posthoc.txt`:**
- U does rank updates: pooled AUROC 0.789 (Chewie) and 0.739 (Jango). Ranking is not enough, because 89% and 81% of all updates are harmful. Among accepted updates 56% and 62% are still harmful (refused: 92% and 88%).
- The failure is not caused by the grid or by the transfer: **no** threshold meets a, b and c even when chosen on the same animal it is evaluated on.
- The gate accepts mostly by layout: 92% (Jango) and 28% (Chewie) of spread4 updates, against 0.4–6% of the 2-direction updates. Spread4 is also the only layout whose mean omitted harm is below 0 (−0.125 and −0.016). This agrees with H1: choosing a spread layout helps more than filtering updates afterwards.

**Limits:** 9 development sessions, already used to build the pipeline, so nothing is confirmed. The means depend on the layout mix (only 9% spread4). NO-GO applies to this gate (U, means adapter, one fixed threshold), not to every possible gate.
**Decision:** NO-GO, by the rule fixed beforehand (Wasif, 2026-12-22). Spike is not opened.
**Evidence:**
- This entry's commit; `src/irp/gate.py`, `tests/test_gate.py`, `scripts/run_gate_pilot_compute.py`, `scripts/run_gate_pilot.py`.
- `results/gate_pilot/` (batches, check_saved.csv, policies.csv, grid.csv, per_session.csv, go.csv, summary.txt, posthoc.txt). New files, not in the manifest or the backup.
- Figures `docs/figures/gate_pilot_threshold.png`, `gate_pilot_policies.png`.

**Thesis section affected:** Discussion / future work (O3): U ranks harm but does not make a usable stop rule here.
**Open questions:** none needed for the thesis. A gate combined with a smaller update is an idea only, not tested.

![PILOT gate threshold](figures/gate_pilot_threshold.png)
![PILOT gate policies](figures/gate_pilot_policies.png)

## 2026-12-22 — Results manifest: gate pilot added
**Step:** Provenance (on `main`, after merging `feat/gate-pilot`)
**What I did:** Merged `feat/gate-pilot` (PILOT, development data, NO-GO). Added `results/gate_pilot/` (18 files) to `results/MANIFEST.sha256` and to the backup with `python scripts/make_results_manifest.py --add gate_pilot --backup …`. The script's folder list has one new entry, `gate_pilot`.
**Why:** The pilot's saved outputs are reported in this log, so they need the same fingerprint and backup as the other results.
**What I found:** 608 earlier lines unchanged (byte-compared), now **626 files**. `sha256sum -c` passes on both `results/` and the backup `backups/results_2026-12-22/` (same disk as the originals). SHA-256 of the extended manifest: `8ab36c9a4cab4071c6e3bc43f05ade1151e77d28ef9dd625ddc54ed3fea8f77e`.
**Decision:** None; no result, rule or verdict changed.
**Evidence:** `results/MANIFEST.sha256`, `scripts/make_results_manifest.py`.
**Thesis section affected:** Reproducibility / data availability.
**Open questions:** The backup is still on the same disk.

## 2026-12-22 — Study 3, phase 1: Spike session-role rule (written before any Spike file is loaded)
**Step:** Study 3, phase 1 (Spike ISO 2012 data audit), branch `feat/spike-audit`
**What I did:** Wrote down the data checks and the session-role rule for Spike **before** opening any Spike file. Only the folder listing (file names and sizes) has been seen. Data: `Neural_Movement_Decoding/dataset/Spike_ISO_2012_test/Spike_ISO_2012/` (18 sessions, xds `.mat`, isometric wrist task like Jango). No decoder, drift, harm, score or anything outcome-like is computed on Spike in this phase.
**Why:** Same discipline as Studies 1 and 2: roles are fixed by a rule set in advance, never by looking at results. The rule is Jango's (0bee8e0), copied.

**Data checks per session:**
1. The file loads.
2. Trials and target labels are readable.
3. All 8 outer target directions are present (target angle rounded to the nearest 45°; the centre target is not a direction).
4. Channels are present (at least one neural channel).
5. Successful trials = trials with the reward result code `R`. Each session's successful trials are split chronologically into halves (first ⌊n/2⌋ = calibration half, rest = test half). **Every one of the 8 directions has at least 12 successful trials in each half.**

A session passes only if all five checks pass. A failing session is listed with the check it failed and is not used.

**Two details, taken from the Jango code (518c108) so that they are not decided after loading:** "labels readable" means a finite target angle for every successful trial. A successful trial whose readable target is more than 1° off the 45° grid is dropped before the halves are made, and counted; it does not fail the session.

**Roles, among the passing sessions, by recording date only:**
- **source** = the earliest passing session;
- **development** = the next 4 passing sessions in date order;
- **final** = all remaining passing sessions.
- The date is the one in the file name. If the file's own `meta` gives another date, this is reported to Wasif, not acted on.
- If two files share a date, only the **lower file number** is used; the other is listed as "same date" and gets no role. (From the listing, all 18 file names have different dates, so this should not be needed.)
- If fewer than 6 sessions pass (source + 4 development + at least 1 final), no roles are assigned and this is reported to Wasif.

**Lock:** Spike final sessions stay locked (`sessions.check_not_final`) until a `FROZEN_v3.md` is frozen (status line `> **STATUS: FROZEN`). Metadata and data-quality reads for this audit (trial table, labels, cursor / force, channel names, spike count per channel) are the only use of final sessions before then.

**Not part of the rule, reported only:** mean firing rates, trials whose endpoint is > 33.75° from the label, rewarded trials without a go cue, recording settings in `meta`. None of them changes a session's pass/fail or role.

**What I found:** — (rule only)
**Decision:** The rule above, fixed before loading.
**Evidence:** this commit.
**Thesis section affected:** Methods (Study 3 data and session split).
**Open questions:** none yet.

## 2026-12-22 — Study 3, phase 1: Spike data audit and session roles (results)
**Step:** Study 3, phase 1 (branch `feat/spike-audit`)
**What I did:**
- Read all 18 Spike files with the Jango reader (`jango.read_behaviour`, unchanged) and ran Jango's per-session audit on them. `scripts/run_spike_audit.py` adds checks for what differs in these files (13 s) and writes `results/spike_audit/`.
- Applied the rule of bfbdce8 (committed before loading), without change. Put the roles in `src/irp/sessions.py`.
- Added the final-session guard: `sessions.check_not_final` → `FROZEN_v3.md` (does not exist yet = locked). `model.load` also refuses the other Spike sessions until a loader is decided, and `run_plan` does not accept Spike.
- `run_jango_audit.audit_one` now accepts a file without `force`. Re-running it on all 20 Jango files gives the saved `audit.csv` and `channel_rates.csv` exactly.
- No decoder, drift, harm or score was computed. Spike times were used only as spike count / duration per channel; `spike_counts` was never read.

**Why:** Study 3 needs a session split fixed in advance, and a list of what Jango's settings would meet in these files.

**What I found**

*Rule outcome:* 18 of 18 load, **13 pass**. The five failures all lack 90° and / or 135° trials.

| Session | Min per dir (calib / test half) | Role |
|---|---|---|
| 08-21 | 10 / 5 | excluded |
| 08-22 | 15 / 13 | **source** |
| 08-23, 08-24, 10-15, 10-17 | 13 / 12, 13 / 13, 15 / 14, 14 / 14 | **development** (1, 2, 54, 56 days) |
| 08-29, 08-31, 09-05, 09-28 | 4 / 8, 0 / 0, 1 / 0, 1 / 4 | excluded (08-31 also has no 90° trial) |
| 10-18, 10-23, 10-25, 11-05, 11-07, 11-08, 11-09, 11-12 | 13–15 / 13–15 | **final (8)** (57–82 days) |

*Fields:* same xds layout as Jango. `force` is **missing in 08-21** (excluded anyway). The header has two extra unused names (`Row`, `Variables`); the table has the same 11 rows. EMG has 8 channels (Jango 7). Result codes are only `R` and `F`. `meta` has no recording threshold or gain, as for Jango; the dataset README says −6.25 × RMS for Spike and −5.5 × RMS for Jango. File date and `meta` date agree in 18 / 18.

*Timing:* 1 ms samples, no gaps, 1,200–1,206 s (Jango ~900 s). Go cue 1 ms after target onset, as Jango. **Trials are shorter:** go → end median 0.90–1.27 s (Jango 1.18–1.30 s).

*Force:* **the vertical force channel is dead in 10-15, 10-17 (development) and 10-18 (final)**: constant at 980.5 with SD 0.04. On those days the horizontal force and both cursor axes are normal. On all other days the cursor is an exact linear read-out of force (R² ≥ 0.9999 per axis) with the same gain every day (158.0–158.2 force units per cursor unit in x, 157.6–158.0 in y). The endpoint-vs-label R² of force does not reveal this (0.93–0.95), so it is no safeguard here.

*Targets:* 8 directions. **Target distance is 8 on 08-22 (source) and 08-24, but 7 on 08-23 and every session from 10-15 on** (Jango: always 10). Target size is 4, except 3 on 08-24.

*Corrupted target entries:* 9 rewarded trials in the passing sessions have a target centre that is not at the target distance (e.g. radius 0 or 1.4). 2 are off the 45° grid and 3 fail the endpoint check, so Jango's rules drop them. **4 would be kept with a label that cannot be trusted** (08-22: 1, 10-23: 2, 11-08: 1). Removing all 9 changes no session's pass / fail.

*Labels and go cue:* the endpoint is > 33.75° from the label in 3 rewarded trials of the passing sessions; all 3 are corrupted-target trials. Rewarded trials without a go cue: 3 in passing sessions (08-23, 10-15, 11-07), 1 in 08-21. `isCatch` = 1 for all 225 trials of 08-24 and 123 of 233 in 11-08 (never set in Jango); its meaning is not documented.

*Channels:* the same **73 electrodes in all 18 sessions** (Jango 85). Median rate 0.9–13.4 Hz per session; 9–38 channels below 1 Hz. 08-23 is highest and 11-12 lowest.

*Would Jango's window fit?* (Behaviour-only selection, not part of the rule.) **Often not.** A trial needs 700 ms after movement onset, and many Spike trials end sooner. Calibration needs ≥ 6 kept trials per direction for the r = 6 budget:

| Window end | Trials lost to the window (passing sessions) | Target sessions with ≥ 6 per direction in calibration | Smallest calib / test count |
|---|---|---|---|
| **+700 ms (frozen)** | 20–100 | **5 of 12** (final: 2 of 8) | 2 / 0 |
| +600 ms | 0–13 | 12 of 12 | 7 / 5 |
| +500 ms | 0 | 12 of 12 | 8 / 5 |

  The onset rule also drops more trials than in Jango: 7–35 per passing session, and 59 (11-08) and 67 (11-09). Many of these are onsets less than 100 ms after the go cue.

**Decision:** Roles as in the table, by the rule. Final sessions locked until `FROZEN_v3.md`. No setting was changed or chosen.

**Limits:** Only 8 final sessions, so ⌈0.8 n⌉ = 7 of 8. All are 57–82 days after the source, with nothing in between except two development days (54 and 56), so Spike cannot show how effects grow with time. The window comparison used trial timing of the final sessions (metadata, as allowed), not neural data or outcomes.

**Evidence:** rule bfbdce8; this entry's commit; `scripts/run_spike_audit.py`; `src/irp/sessions.py`; `tests/test_sessions.py`; `results/spike_audit/` (audit.csv, extra.csv, direction_counts.csv, channel_rates.csv, field_diff.csv, session_roles.csv, summary.txt; not in the manifest or backup).

**Thesis section affected:** Methods (Study 3 data, cleaning, session split); Limitations.

**Open questions (for Wasif; FROZEN_v2.md §2–6 against these files, nothing decided here):**
1. **Window (§2):** +700 ms does not fit. Shorten to +600 ms, to +500 ms, or keep +700 ms and lose 6 of 8 final sessions under the §13 calibration check?
2. **Decoder target (§2):** the vertical force is unusable on 3 days. Use cursor position minus the centre-hold baseline on every day (same signal as force up to a gain of ~158), rebuild only the 3 days from the cursor, or drop those days?
3. **Corrupted target entries (§2):** also drop rewarded trials whose target centre is not at the session's target distance?
4. **Target distance 8 vs 7 (§2, §6):** accept and report? It is a task difference between the source day and all final days, not neural drift.
5. **`isCatch` trials (§2):** ignore the flag, as Jango's code does?
6. **Early onsets (§2):** keep the 100–700 ms rule, although it drops ~60 trials in 11-08 and 11-09?

Nothing else needs a new choice if Jango's settings are kept: 73 common electrodes; subsets drawn once with the same grid (§3); decoder hyperparameters unchanged (§4); FA stable set B, λ0′, V_S, σ̂², τ, target SD and the MMD bandwidths recomputed by their rules on 08-22 (§5–6). These need the source day's neural data, so they are not computed here.

![Spike audit counts](figures/spike_audit_counts.png)
![Spike audit quality](figures/spike_audit_quality.png)

## 2026-12-22 — Results manifest: Spike audit added
**Step:** Provenance (on `main`, after merging `feat/spike-audit`)
**What I did:** Added `results/spike_audit/` (9 files) to `results/MANIFEST.sha256` and to the backup with `make_results_manifest.py --add spike_audit --backup …` (one new entry in the script's folder list).
**Why:** The session roles and the trial-timing evidence for the Spike settings come from these files.
**What I found:** 626 earlier lines unchanged (byte-compared), now **635 files**. `sha256sum -c` passes on `results/` and on the backup (same disk). SHA-256 of the extended manifest: `4ede134b24bfcdddb6f086a6e2453a297c3133ee2cba9d9abb2fe12d29625d2a`.
**Decision:** None.
**Evidence:** `results/MANIFEST.sha256`, `scripts/make_results_manifest.py`.
**Thesis section affected:** Reproducibility / data availability.
**Open questions:** The backup is still on the same disk.

## 2026-12-22 — Study 3, phase 2: Spike pipeline decisions (Wasif, written before building)
**Step:** Study 3, phase 2 (setup on the source + 4 development sessions; final Spike sessions stay locked), branch `feat/spike-setup`
**What I did:** Recorded Wasif's decisions for the Spike pipeline **before** any Spike neural data are binned or any decoder is fitted.

**Decisions (Wasif, 2026-12-22):**
1. **Window:** movement onset −300 to **+600 ms** (Jango: +700). Changed from trial timing only (audit, eb6219e).
2. **Decoder target:** 2-D **cursor position** minus its centre-hold baseline (200 ms before the go cue), in every session.
3. **Trials:** drop rewarded trials with corrupted target entries, plus the Jango rules (endpoint far from the label, no go cue).
4. **Target distance** 8 on the source day, 7 later: accepted; reported as a limitation.
5. **`isCatch`** is ignored. A pre-registered sensitivity analysis leaves out the catch trials of 11-08.
6. **Onset rule** unchanged (Study 1 / Jango).
7. **Everything else** as FROZEN_v2.md §2–6: Study 1 hyperparameters, no re-tuning; rule-based constants recomputed on 08-22; the same 23 layouts and budget grid; FA B = round(0.6 × kept channels).
8. **Session-count verdicts:** ≥ 7 of 8 final sessions.

**Details filled in here, before building:**
- *Corrupted target entry* = the target centre's distance from the origin differs by more than 0.5 from the session's median over rewarded trials (the audit's definition). These trials are removed before the endpoint check and before the onset rule's session median.
- *Window:* 18 bins of 50 ms + 3 history bins. Jango's rule that the window must lie inside the trial stays. τ = σ̂² / T by its rule, so T = 18.
- *Channels:* the 73 electrodes common to the 13 sessions with a role. The target is in cursor units.
- *Subsets:* 12 target sessions × 276 = 3,312, drawn once from behaviour only, SHA-256 recorded, never regenerated.

**Development pilot (08-23, 08-24, 10-15, 10-17), defined before running:**
- *Harm measurable* = the Gate B criteria, copied (means, 2- and 4-direction fits, trial-weighted harm): (1) > 50% of fits harmful; (2) mean harm > 0 in ⌈0.8 × 4⌉ = 4 of 4 sessions; (3) session-bootstrap 95% CI of the mean above 0 (2,000 resamples, seed 2026).

**Dry runs (code checks, not tests; the same 4 sessions; all direction-balanced as FROZEN_v2.md §7):**
- *D_s* = H_spread4 − H_adjacent4 for means and for offset.
- *Offset + spread4 vs 0:* H_spread4 of the offset adapter per session, compared with 0 (negative = the update helps the omitted directions).
- Both report the count of sessions below 0 and the bootstrap 95% CI (10,000 resamples of sessions, seed 2026), with `layout_test.verdict` unchanged.
- *Size / aim split* (E6 definitions, `change_split`): D_size + D_direction = D_s, and aim = r·c / (‖r‖‖c‖) per layout.
- *Code checks:* trial-weighted harm rebuilt from the per-direction rows equals the pilot's; the split adds up to D_s.

**Rule for this step:** the numbers are reported, and no rule changes afterwards unless the code is wrong. Then stop: FROZEN_v3 is not drafted.
**Evidence:** this commit.
**Thesis section affected:** Methods (Study 3 pipeline).
**Open questions:** —

## 2026-12-22 — Study 3, phase 2: Spike pipeline built and development pilot (results)
**Step:** Study 3, phase 2 (source 08-22 + development 08-23, 08-24, 10-15, 10-17; final sessions locked), branch `feat/spike-setup`
**What I did:**
- **Loader:** `src/irp/spike.py` = Jango's loader with Spike's settings (+600 ms, cursor-position target, corrupted targets dropped). `model.load` sends Spike names to it after the final-session guard. The Jango loader gives the same arrays as on `main` (checked on 08-05), and the Spike audit reproduces byte for byte.
- **Subsets:** `scripts/make_calib_subsets.py --monkey Spike` at code commit 168170d: 3,312 rows (12 sessions × 276), `results/spike_calib_subsets/subsets.csv`, **SHA-256 `9fd7d3e1bf44b3c58e3b47a9c444ed87e19d729e22ea4d9381ea4e061abbb317`**. Never regenerated.
- **Pilot and dry runs:** `scripts/run_spike_pilot.py` (the Jango pilot code, which now takes a study setting; its saved Jango tables are reproduced exactly) and `scripts/run_spike_ds.py`. Both committed (c065d76) **before** running, with definitions fixed in 2f61ebb.

**Why:** Check that the pipeline works on Spike before anything is frozen.

**What I found**

*Trials:* 166–227 kept per session; at least 7 calibration and 5 test trials per direction in every target session (lowest: 11-08, 11-09).

*Source decoder (08-22, 221 trials):* 73 → **59 channels** kept, k = 40, **source CV R² 0.736 ± 0.014** (check only; Jango 0.808, Chewie 0.715). Constants by their rules: V_S **4.1960** (cursor units²), target SD 1.4482, σ̂² 0.36895, τ = σ̂² / 18 = **0.020497**, λ0′ **0.0030932**, FA k 4 and B = round(0.6 × 59) = **35**.

*Pilot* (2- and 4-direction fits; mean harm × V_S, share harmful):

| Session | Days | No-adapt test R² | offset | **means** | mmd | fa |
|---|---|---|---|---|---|---|
| 08-23 | 1 | **−1.989** | −1.951 (0%) | **−1.013 (4%)** | −1.399 (0%) | −1.888 (0%) |
| 08-24 | 2 | 0.595 | −0.025 (34%) | **+0.455 (99%)** | +0.004 (47%) | +0.049 (67%) |
| 10-15 | 54 | 0.190 | −0.126 (6%) | **+0.130 (72%)** | −0.125 (11%) | −0.125 (11%) |
| 10-17 | 56 | 0.492 | −0.008 (42%) | **+0.331 (92%)** | −0.031 (36%) | −0.069 (15%) |
| pooled | | | −0.528 (20%) | **−0.024 (67%)** | −0.388 (24%) | −0.508 (23%) |

***Harm measurable: NO*** (Gate B criteria, means): (1) 66.7% harmful ✓; (2) mean harm > 0 in 3 of 4 sessions, 4 needed ✗; (3) mean −0.024, 95% CI [−0.677, +0.393] ✗. Session 08-23 decides both failures. The criteria are not changed.

Scores (descriptive, 4 sessions): R AUROC 0.609 [0.411, 0.791], R_MA 0.618 [0.439, 0.840] for means.

*Dry runs* (code checks, not tests; direction-balanced; × V_S):

| Measure | 08-23 | 08-24 | 10-15 | 10-17 | Mean [95% CI] | Below 0 |
|---|---|---|---|---|---|---|
| D_s means | −0.446 | −0.369 | −0.322 | −0.329 | −0.367 [−0.417, −0.326] | 4 / 4 |
| D_s offset | −0.024 | −0.012 | −0.111 | −0.095 | −0.061 [−0.103, −0.018] | 4 / 4 |
| Offset + spread4 harm vs 0 | −1.996 | −0.043 | −0.220 | −0.083 | −0.585 [−1.518, −0.063] | 4 / 4 |

  With 4 sessions the intervals mean little.

| Size / aim split | D_size (range) | D_direction (range) | Direction share of D_s | Aim, spread4 vs adjacent4 |
|---|---|---|---|---|
| means | −0.066 to −0.207 | −0.161 to −0.293 | 44–80% | higher for spread4 in 4 / 4 |
| offset | −0.003 to −0.040 | −0.009 to −0.073 | 64–77% | higher for spread4 in 4 / 4 |

*Code checks:* harm equals the pilot's in all 480 fits per adapter (max difference 4.4e-16, none missing); the split adds up to D_s (2.2e-16). The code is correct, so no rule or setting was changed.

*POST HOC, why 08-23 is so different* (`scripts/checks/check_spike_dev_shift.py`, written after the result; changes nothing):

| | 08-22 (source) | 08-23 | 08-24 | 10-15 | 10-17 |
|---|---|---|---|---|---|
| Mean rate, kept channels (Hz) | 18.9 | **31.9** | 16.9 | 9.4 | 13.1 |
| Channels above 2× / below ½ the source rate (of 59) | – | **32 / 5** | 7 / 9 | 4 / 32 | 5 / 28 |
| Share of the frozen decoder's error that is a constant offset | 1% | **86%** | 14% | 43% | 19% |
| Test R² after removing that offset | 0.758 | 0.576 | 0.651 | 0.539 | 0.590 |
| CV R² of a decoder fitted within the session | 0.736 | 0.727 | 0.753 | 0.677 | 0.752 |

  The 08-23 recording is usable, and its labels and target line up. Over half its channels fire more than twice as often as the day before, which pushes the frozen decoder's output to one side. Any update removes part of that, so even the means adapter "helps" there. Why the rates jumped cannot be told from the files. On the other three days the means adapter harms as in Studies 1 and 2 (session mean +0.305, 88% of fits; post hoc).

**Decision:** none beyond 2f61ebb. FROZEN_v3 is not drafted; final sessions stay locked.

**Evidence:** commits 2f61ebb (decisions), 168170d (loader), c065d76 (scripts, before running) and this one; `results/spike_calib_subsets/`, `results/spike_pilot/` (incl. `posthoc_shift.csv`), `results/spike_ds/development/`, `results/spike_pilot.log`, `results/spike_ds_dev.log` (none in the manifest or backup yet); `tests/test_spike.py`.

**Thesis section affected:** Methods (Study 3 pipeline); Results (Study 3 pilot, descriptive).

**Open questions (for Wasif, before FROZEN_v3):**
1. **Harm measurable = NO.** Which claims can Study 3 still test? D_s and offset + spread4 compare layouts or compare with 0 and do not need means to be harmful on average. Claims about predicting harm do need enough harmful and harmless fits in each session.
2. **Large rate jumps like 08-23** can also occur in the final sessions. Report a mean over sessions only, or also a median, fixed in advance? One such day dominates a mean of harm vs 0 (−1.996 against −0.04 to −0.22). D_s is much less affected.
3. **11-08 catch-trial sensitivity:** catch trials are mixed through the session: 45 of 83 kept calibration trials and 49 of 83 test trials. Only 16 of its 276 frozen subsets contain none, and without them some directions have only 2 calibration trials. So the analysis can drop catch trials from the test half only, or leave the whole session out, but not remove them from calibration with the frozen subsets. Which one?

![Spike pilot](figures/spike_pilot_harm.png)

## 2026-12-22 — Study 3: decisions after the development pilot, and the tests for FROZEN_v3 (Wasif)
**Step:** Study 3, before drafting `FROZEN_v3.md` (no final Spike neural data read)
**Decisions (Wasif, 2026-12-22):**
1. **Gate B on Spike development: NOT met** (08-23, likely a recording change). Recorded as it is. Study 3 tests only **layout comparisons**, which do not require average harm, plus the drift replication.
2. **Tests** on the 8 final sessions; session counts ≥ 7 of 8; session bootstrap with 10,000 resamples, seed 2026:
   - **S1 (primary):** means, D_s = spread4 − adjacent4, direction-balanced exactly as Study 2 H1. PASS if D_s < 0 in ≥ 7 of 8 and the 95% CI of mean D_s is below 0.
   - **S2:** the same for offset.
   - **S3:** offset + spread4 beats no update: harm < 0 in ≥ 7 of 8 and the 95% CI of the **median** harm over sessions is below 0 (mean reported alongside).
   - **S4:** the scale-free aim measure (EXPLORATORY E6, rule 8d13176) is higher for spread4 than adjacent4 in ≥ 7 of 8 sessions, for means and for offset (two tests).
   - **S5:** drift replication with Study 1's rules: drift exceeds noise (population); behaviour does not explain it (population); M2 beats M1 and M0 (three tests).
3. **Descriptive only:** harm prediction (R_MA and U AUROCs), harm frequency, restriction, size / aim split.
4. **Sensitivity:** without 11-08 (this settles the catch-trial question: the whole session is left out); medians next to means for every test.
5. `FROZEN_v3.md` is drafted with status DRAFT. Final sessions stay locked.

**Evidence:** this commit.
**Thesis section affected:** Methods (Study 3 tests).
**Open questions:** listed in the draft.

## 2026-12-22 — Study 3: pilot results in the manifest, and FROZEN_v3.md drafted (status DRAFT)
**Step:** Study 3, before freezing, branch `feat/spike-setup`. No final Spike session was opened and no analysis was run in this step.
**What I did:**
- **Manifest and backup:** added `results/spike_pilot/` (13 files), `results/spike_ds/` (18) and `results/spike_calib_subsets/` (2) with `make_results_manifest.py --add … --backup …`.
- **Draft:** wrote `FROZEN_v3.md` from the decisions of 7e9b309: every Spike setting with its commit, the tests, sensitivity analyses, exclusion rule, bug-fix policy, and where each hypothesis came from.

**What I found:**
- Manifest: 635 earlier lines unchanged, now **668 files**; `sha256sum -c` passes on `results/` and on the backup (same disk). SHA-256 of the manifest: `7573bca27e1ffffa0b7398c872b71a3b01d859ee9f17f8801a34ce38606d03c4`.
- **8 tests:** 1 primary (S1) + 7 secondary (S2, S3, S4-means, S4-offset, S5.1, S5.2, S5.3).
- **S3's median condition adds nothing to its count condition.** If 7 of 8 sessions are below 0, a session resample has a median ≥ 0 with probability of at most 1.1% (exact binomial), so the upper end of the 95% interval is always below 0. Also confirmed on 400 random cases with seed 2026. This follows from the test's form, not from any Spike result. It is stated in the draft and left for Wasif to decide.
- **S5.2** passes unless behaviour explains the drift in ≥ 7 of 8 sessions. That is Study 1's rule, unchanged, and it is lenient; the draft reports the count with the verdict.

**Decision:** none here. The status stays DRAFT and the final sessions stay locked.
**Evidence:** `FROZEN_v3.md`, `results/MANIFEST.sha256`, `scripts/make_results_manifest.py`, this entry's commit.
**Thesis section affected:** Methods (Study 3 settings and tests); Reproducibility.
**Open questions:** the 5 points in `FROZEN_v3.md` §12: the S3 condition; the S3 harm definition; S5.2; dry runs of the missing code before freezing; no staleness flag.

## 2026-12-22 — Study 3: Wasif's answers on the FROZEN_v3 draft (written before the missing code and the dry run)
**Step:** Study 3, before freezing, branch `feat/spike-setup`. No Spike drift value exists yet.
**Decisions (Wasif, 2026-12-22):**
1. **S3** = direction-balanced harm of offset + spread4 below 0 in ≥ 7 of 8 sessions. The median-CI condition is removed, because it could not fail once the count held. 7 of 8 corresponds to a one-sided sign test p = 9/256 ≈ 0.035. Mean and median with bootstrap CIs are descriptive only.
2. **S3 harm** is direction-balanced, as in S1: confirmed.
3. **S5.2** is symmetric and stricter: PASS if behaviour does **not** explain the drift in ≥ 7 of 8 sessions. This differs from Study 1's rule, which asked for "explains" in ≥ 80% of sessions and read NO as "not explained"; with 8 sessions that passes even with 6 explained. The per-session condition is unchanged. The count is always reported.
4. Write the missing code (S3 / S4 verdicts, 8-test table, Spike in the drift scripts), commit it, then dry-run all 8 tests on the 4 development sessions as a code check. No rule changes afterwards unless the code is wrong.
5. The staleness check stays out.

**Detail I added (not in the answers), before computing:** a session with too few behaviour-matched trials to judge (km < 2) does not count as "not explained", so it cannot help S5.2 pass.
**Still 8 tests** (1 primary + 7 secondary).
**Evidence:** `FROZEN_v3.md` §7, §9, §12; this commit.
**Thesis section affected:** Methods (Study 3 tests).
**Open questions:** —

## 2026-12-22 — Study 3: code for the 8 tests, and dry run on the 4 development sessions (code check, NOT a test)
**Step:** Study 3, before freezing, branch `feat/spike-setup`. Rules: a615a64 (before the code). Code: 5286609 (committed before running).
**What I did:**
- `src/irp/study3.py`: the 8 tests from saved per-session tables. `scripts/run_spike_table.py`: one table, with the §9 set without 11-08 on the final sessions. `layout_test.boot_ci` can now also use the median (default unchanged).
- Drift scripts accept `--monkey Spike`. `run_plan` still refuses Spike for every other script, so none can fall back to Study 1 settings by accident. The electrode count in one axis label is now read from the data (it said 92 for every monkey).
- `tests/test_study3.py`: 7 of 8 passes and 6 of 8 fails for every count test; S1 and S2 need the CI but S3 does not; a session without enough matched trials does not help S5.2; a missing session is an error.
- Dry run of both drift scripts (26 s in parallel) and the table. S1–S4 use the saved layout dry run (1cdbd26).

**What I found** (4 development sessions, so 4 of 4 are needed; sign test p = 0.0625):

| Test | Sessions | Mean | Median | Result |
|---|---|---|---|---|
| S1 (primary), means D_s | 4/4 | −0.367 [−0.417, −0.326] | −0.349 | would pass |
| S2, offset D_s | 4/4 | −0.061 [−0.103, −0.018] | −0.060 | would pass |
| S3, offset + spread4 harm | 4/4 | −0.585 [−1.518, −0.063] | −0.151 [−1.996, −0.043] | would pass |
| S4-means, aim difference | 4/4 | +0.242 | +0.262 | would pass |
| S4-offset, aim difference | 4/4 | +0.114 | +0.103 | would pass |
| S5.1, drift / noise ratio | 4/4 | 6.33 | 6.70 | would pass |
| S5.2, not explained by behaviour (matched / unmatched excess) | 4/4 | 0.996 | 0.996 | would pass |
| S5.3, M2 best (M1 − M2 error) | 4/4 | +0.0153 | +0.0169 | would pass |

- Per session (08-23, 08-24, 10-15, 10-17): drift / noise ratio 7.29, 4.64, 6.61, 6.78; matched / unmatched excess 0.995, 1.006, 0.997, 0.985; aim difference for offset only +0.006 on 08-23 and +0.026 on 08-24, against +0.180 and +0.242 on the two October days.
- **Code checks:** the S5 counts equal the drift scripts' own counts; S1–S3 equal the saved layout dry run; `--role final` is refused by the table and both drift scripts.
- **Descriptive drift output:** M3 adds little (better in 0/4); mostly gain (4/4); pure-gain slope 1.118 [0.817, 1.444], consistent with pure gain; PD rotation timing-sensitive.
- **Behaviour matching keeps few trials:** 96–110 pairs per session, at least 8–9 per direction, so 4 per half. On the final sessions 11-08 and 11-09 have only 13 and 12 trials in their smallest direction, so matching could leave too few to judge S5.2 there. Two unjudged sessions would make S5.2 fail for lack of data (at most 6 of 8).

**Decision:** none; no rule changed. FROZEN_v3.md stays DRAFT and the final sessions stay locked.
**Evidence:** `results/development/Spike/{drift_size,drift_models,table}/` (not in the manifest yet), logs `results/spike_drift_{size,models}_dev.log`; figures `docs/figures/development_spike_{drift_size,drift_models}.png`; this commit.
**Thesis section affected:** Methods (Study 3); not Results.
**Open questions:**
- How should S5.2 treat a session with too few matched trials? This must be settled before freezing. The number of matched trials can be counted from behaviour alone.
- Still to adapt before the final run: the §13 checks and the descriptive analyses (harm prediction, restriction).

![Spike development drift size](figures/development_spike_drift_size.png)
![Spike development drift models](figures/development_spike_drift_models.png)

## 2026-12-22 — Study 3: S5.2 rule when trials cannot be matched (Wasif; written BEFORE counting any matched trial on a final session)
**Step:** Study 3, before freezing, branch `feat/spike-setup`.
**Decision (Wasif, 2026-12-22):** S5.2 is judged on the sessions that have enough behaviour-matched pairs (the existing minimum).
- **PASS** if behaviour does not explain the drift in ≥ 80% of the judgeable sessions (rounded up).
- If fewer than 6 of the 8 sessions are judgeable, S5.2 is **"not testable"**: reported as such, not as a fail.

This replaces my earlier detail that an unjudgeable session does not count as "not explained" (a615a64).

**How it is applied (fixed now, before counting):**
- **Existing minimum** = the drift script's own condition, km ≥ 2, where km = ⌊smallest number of matched pairs in any direction / 2⌋. That is **at least 4 matched pairs in every direction**. Matching itself is unchanged (rule 82c6145: peak speed and duration, caliper 0.5 source SD).
- **Counts needed:** 8 judgeable → 7; 7 → 6; 6 → 5.
- **Other set sizes** (my detail, not in the decision): "6 of 8" is applied as ⌈0.75 n⌉ judgeable sessions, so 6 of 7 without 11-08.
- The count uses behaviour only (trial table and cursor). No spike data and no outcome of a final session is read. The rule does not change after the count.

**Evidence:** this commit (rule only).
**Thesis section affected:** Methods (Study 3 tests).
**Open questions:** —

## 2026-12-22 — Study 3: matched trials on the final sessions (behaviour only), remaining code adapted, draft updated
**Step:** Study 3, before freezing, branch `feat/spike-setup`. Rule: cb2d083 (before counting).
**What I did:**
- **Count** (`scripts/checks/count_spike_matches.py`, committed in b14352b before the final-session count): the drift script's own matching, using the trial table and cursor only. The script stops if any spike field is opened, including the lengths of the spike lists. On the development sessions it gives the drift script's saved pair counts.
- **S5.2 rule** in `irp.study3` (judgeable sessions, "not testable").
- **§13 checks and descriptive analyses adapted to Spike** (6cb2b5e, committed before running): `run_spike_final_checks.py`, `run_spike_descriptive.py` (harm, harm prediction, size / aim split), `run_restrict.py --monkey Spike` (frozen penalties, no tuning). In the final run every script uses only the sessions that pass §13.
- **Dry run on the 4 development sessions** (code check; 4 min 10 s).

**What I found:**
- **7 of 8 final sessions are judgeable**, so S5.2 is testable and needs 6 of 7. Without 11-08: 6 judgeable, needs 5 of 6.

| Final session | Pairs | Smallest direction | km | Judgeable |
|---|---|---|---|---|
| 10-18 | 111 | 9 | 4 | yes |
| 10-23 | 95 | 8 | 4 | yes |
| 10-25 | 103 | **3** (315°) | 1 | **no** |
| 11-05 | 112 | 11 | 5 | yes |
| 11-07 | 80 | 5 | 2 | yes |
| 11-08 | 81 | 6 | 3 | yes |
| 11-09 | 85 | 7 | 3 | yes |
| 11-12 | 112 | 11 | 5 | yes |

- My earlier guess was wrong: 11-08 and 11-09 have enough matched trials; 10-25 does not, although it has 210 kept trials.
- **Development code check:**
  - §13: 4/4 pass; maximum firing-rate difference 0.0017 Hz.
  - All 1,104 fits equal the pilot's (maximum difference 0). The 8-test table is unchanged.
  - Harm prediction: R_MA pooled AUROC 0.618 [0.439, 0.840]; U median per-session AUROC 0.897 (0.723–0.998). On 08-23 and 08-24 almost all fits fall in one class (4% and 99% harmful), so their AUROCs rest on few fits.
  - Split of D_s: means −0.136 size and −0.231 direction; offset −0.018 and −0.043.
  - Restriction: E_O none 1.270, A0 1.308, selective 1.020, shrinkage 1.262; Δ = −0.242 [−0.623, +0.007], criterion not met. 08-23 drives the mean.
- **Frozen Jango outputs reproduced:** the changed Study 2 scripts were re-run into a scratch folder. All rewritten files are byte-identical, except the commit field of `restrict/config.json`.
- **Slip, fixed:** b14352b was committed with 2 failing tests in `tests/test_spike.py`, because a pipe hid pytest's exit code. The tests' stand-in loader did not accept the new option; the code and the counts were not affected. Fixed in 6cb2b5e.
- **Manifest and backup:** `results/development/Spike/` and `results/spike_match_counts/` added and verified (numbers in this commit's `results/MANIFEST.sha256`). `--add` now also takes a nested folder.

**Decision:** S5.2 rule (Wasif, entry above). It was changed after the development dry run was seen, but the dry run gives the same result under both versions, and the rule was committed before the count. No other rule changed. **Still 8 tests** (1 primary + 7 secondary).
**Evidence:** `results/spike_match_counts/`, `results/development/Spike/{final_checks,score_real,restrict,table}/`, logs `results/spike_{descriptive,restrict}_dev.log`; figure `docs/figures/development_spike_restrict.png`; commits cb2d083, b14352b, 6cb2b5e and this one.
**Thesis section affected:** Methods (Study 3).
**Open questions:** none open in the draft; it is ready for Wasif's review before freezing.

Note on the figure: the title of panel B is left over from Study 1 ("5 sessions; open: without 09-30"); it shows the 4 Spike development sessions. To be corrected before the final run.

![Spike development restriction](figures/development_spike_restrict.png)

## 2026-12-22 — FROZEN_v3.md frozen (approved by Wasif); Spike final sessions unlocked
**Step:** Study 3 freeze, branch `feat/spike-setup`, tag `study3-frozen` on this commit, then merged into `main`.
**What I did:** set the status line to `> **STATUS: FROZEN (2026-12-22)**` with Wasif's approval. No setting, test or threshold changed in this commit. The lock tests now simulate the locked state, and a new test checks that the final sessions are allowed. The commit before this one corrects the title of panel B in the Spike restriction figure (`docs/figures/development_spike_restrict.png`); it was redrawn from the saved fits and every number is identical. The copy in `results/development/Spike/restrict/` keeps the old title, because that file is in the manifest.
**What I found:** no final Spike outcome exists at this commit.
**Decision (Wasif, 2026-12-22):** freeze and run `FROZEN_v3.md` §8 exactly as frozen on `feat/spike-final`.
**Evidence:** this commit; tag `study3-frozen`.
**Thesis section affected:** Methods (pre-registration of Study 3).
**Open questions:** —

## 2026-12-22 — Study 3 final run (FROZEN_v3.md §8): Spike final sessions, all 8 tests
**Step:** `feat/spike-final`. `FROZEN_v3.md` frozen in 87701e3 (tag `study3-frozen`, approved by Wasif), merged into `main` in 9436dca and pushed. Run exactly as frozen, in order: §13 checks → S5 → S1–S4 → descriptive → table with sensitivity. No code, rule or setting changed after the freeze.
**What I did:** ran the committed scripts with `--role final`: `run_spike_final_checks.py`, `run_drift_size.py` and `run_drift_models.py` (43 s in parallel), `run_spike_ds.py` (19 s), `run_spike_descriptive.py` (4 workers, 524 s of fits) with `run_restrict.py` (2 workers), then `run_spike_table.py`.

**What I found:**
- **§13:** 8/8 sessions pass, none excluded. Label R² 0.951–0.961; 166–223 kept trials; at least 7 calibration trials per direction; firing-rate re-check within 0.0017 Hz.
- **All 8 tests** (need 7 of 8; S5.2: 6 of 7 judgeable):

| Test | Estimate (mean) | Interval (95%) | Median | Sessions | Verdict |
|---|---|---|---|---|---|
| **S1 (primary)** means, D_s | **−0.405** | [−0.439, −0.370] | −0.408 | 8/8 | **PASS** |
| S2 offset, D_s | −0.158 | [−0.192, −0.125] | −0.157 | 8/8 | PASS |
| S3 offset + spread4 vs no update | −0.058 | [−0.090, −0.027] (descriptive) | −0.049 | 7/8 | PASS |
| S4-means, aim difference | +0.360 | [+0.302, +0.423] (descriptive) | +0.332 | 8/8 | PASS |
| S4-offset, aim difference | +0.276 | [+0.211, +0.341] (descriptive) | +0.291 | 8/8 | PASS |
| S5.1 drift / noise ratio | 6.93 | per session; lowest lower bound 4.68 | 7.14 | 8/8 | PASS |
| S5.2 not explained by behaviour (matched / unmatched excess) | 0.996 | per session | 0.993 | 7/7 judgeable | PASS |
| S5.3 M2 best (M1 − M2 error) | +0.0315 | per session, electrode bootstrap | +0.0339 | 8/8 | PASS |

- **Sensitivity, without 11-08** (need 6 of 7; S5.2: 5 of 6): all 8 pass. S1 −0.407 [−0.444, −0.366], 7/7; S2 −0.165 [−0.199, −0.129], 7/7; S3 −0.048 [−0.076, −0.021], **6/7** (sign test p = 0.0625); S4 +0.369 and +0.293, 7/7 each; S5.1 7/7; S5.2 6/6; S5.3 7/7.
- **Medians next to means:** the same sign and similar size in every test, so no single day drives a result.
- **S3 is the weakest pass.** It holds at exactly the required count (11-12 is +0.006; 11-09 is −0.014), the effect is small, and p = 0.035 has no correction for 8 tests. S1, S2 and S4 hold in every session.
- **Checks:** S1–S4, S5.1 and S5.2 recomputed with separate code from the saved rows: same counts, and the same means, medians and intervals for S1–S3 (S4: means and medians; its intervals were not recomputed). S5.3 was checked only against the drift script's own count. Harm from the layout script and from the descriptive script agree on all 960 four-direction fits (2.2e-16). S5 counts equal the drift scripts' own.

- **Descriptive (no verdict):**
  - **Harm** (2- and 4-direction fits): means +0.380 V_S, 94.5% harmful; offset +0.064, 60.6%; mmd +0.095, 77.7%; fa +0.069, 61.6%. Means harm is positive in all 8 sessions, unlike the development pilot, where 08-23 pulled the average below 0. This does not change the Gate B result (not met on development).
  - **By layout, means:** adjacent2 +0.503, adjacent4 +0.394, opposite2 +0.303, spread4 −0.013 (46% harmful). **Offset:** +0.121, +0.098, −0.056, −0.063 (7% harmful with spread4).
  - **Test-half R²** (mean over fits; no update 0.361): with 4 directions means 0.240, offset 0.386; with 8 directions means 0.448, offset 0.443.
  - **Harm prediction:** R_MA pooled AUROC 0.740 [0.650, 0.836]; U median per-session AUROC 0.723 (0.610–0.850, 7 sessions). On 10-25 every means fit is harmful, so it has no AUROC. With 91–100% of fits harmful per session, the AUROCs rest on few harmless fits.
  - **Split of D_s:** means −0.146 size and −0.259 direction; offset −0.055 and −0.104 (every part below 0 in 8/8). As in E6, both parts contribute and direction is the larger.
  - **Restriction:** criterion **not met**: E_O(selective) − E_O(shrinkage) = +0.079 [+0.046, +0.108]. Selective improves on the unrestricted update (1.080 vs 1.302) but is worse than no update (1.002). This agrees with Study 1 and not with Jango.
  - **Drift:** mostly gain (8/8); M3 adds little (better in 0/8); shared offset 76–88% of reproducible drift; pure-gain slope 0.711 [0.599, 0.844], **not** consistent with pure gain; PD rotation timing-sensitive; per-electrode drift and \|ΔPD\| also exceed noise in 8/8.
- **§14:** no implementation error found.
- **Limits:** one monkey; all final sessions are 57–82 days after the source; the target distance differs between the source (8) and the final days (7), so part of the drift may come from the task; 10-25 could not be judged for S5.2.

**Decision:** none. Results reported as they are; not merged.
**Evidence:** `results/final/Spike/` (final_checks, drift_size, drift_models, score_real, restrict, table), `results/spike_ds/final/`, both in the manifest and backup; logs `results/spike_final_*.log`, `results/spike_ds_final.log`; figures `docs/figures/final_spike_{drift_size,drift_models,restrict}.png`; this commit.
**Thesis section affected:** Results (Study 3: S1–S5, descriptive); Discussion (layout advice in a further monkey; harm restriction does not generalise).
**Open questions:** why does the selective restriction help on Jango but not on Chewie, Mihili (Study 1 tests) or Spike?

![Spike final drift size](figures/final_spike_drift_size.png)
![Spike final drift models](figures/final_spike_drift_models.png)
![Spike final restriction](figures/final_spike_restrict.png)

## 2026-12-22 — CLAUDE.md facts: Studies 2 and 3 added
**Step:** documentation (after the Study 3 final run)
**What I did:** Five fact updates in `CLAUDE.md`, approved by Wasif: (1) Data: Jango ISO 2015 (17 sessions used) and Spike ISO 2012 (13 used); (2) Data: which freeze file belongs to which study; (3) repo layout: `FROZEN_v2.md`, `FROZEN_v3.md`; (4) wrong heading name in the plan-update status line; (5) status line for Study 3.
**Why:** `CLAUDE.md` still described only Study 1 in its Data section and did not mention Study 3. The Opus 5.6 prompting guide was also checked: Wasif has seen none of the behaviours it describes, so no working rule was changed.
**What I found:** session counts match `src/irp/sessions.py` (Jango 1 + 4 + 12, Spike 1 + 4 + 8).
**Decision:** facts only; no rule, frozen file, code or result changed. The Study 3 status line says "not merged yet" and needs the merge hash once `feat/spike-final` is merged.
**Evidence:** `CLAUDE.md`; this commit (branch `docs/claude-md-studies-2-3`, made from `feat/spike-final` 43600ee).
**Thesis section affected:** none
**Open questions:** none

## 2026-12-23 — EXPLORATORY ROBUSTNESS: each monkey's own decoder settings — rule (written BEFORE computing)
**Status:** EXPLORATORY ROBUSTNESS, requested by Wasif after all final results of Studies 1–3. It changes no frozen output, FROZEN file, test or verdict. The layout effect with the frozen settings is already known.
**Question:** does the calibration-layout effect depend on using Chewie's decoder settings (center, k = 40, α = 100, lags 0–3) for every monkey?

**Settings, chosen per monkey on that monkey's source day only** (Chewie 2016-09-27, Mihili 2014-02-03, Jango 2015-08-01, Spike 2012-08-22). Procedure and grids of 427db50, unchanged:
- standardisation {center, zscore} × PCA k {5, 10, 15, 20, 30, 40, 60, all} × ridge α {0.01 … 10,000}; channels below 1.0 Hz dropped inside each training fold;
- 5 chronological folds, held-out R² of the 2-D target; chosen = smallest PCA dimension within 1 SE of the best mean, ties by the highest mean; then one fit on the whole source day.
- **Lags: a difference from 427db50, fixed now.** That rule did not tune the lags; it fixed them at 0–3. This request names lags as a setting to choose, so a lag dimension is added: past bins {0, 1, 2, 3} (lags 0–L). 3 is the maximum of CLAUDE.md decision 6 and of the stored history. The selection rule itself is unchanged (fewer lags get no preference; they are decided by the tie rule).

**Two sets of own settings per monkey:**
- **OWN (primary):** the grid with lags, 448 settings.
- **OWN-FIXED-LAGS (secondary):** exactly the 427db50 grid, lags 0–3, 112 settings. For Chewie this must return the frozen settings. If OWN and OWN-FIXED-LAGS agree for a monkey, there is one run.
Reported next to the frozen settings: chosen values, source CV R² ± SE, and whether a chosen value lies at an edge of its grid.

**Recomputed on the final sessions** (Chewie 6, Mihili 10, Jango 12, Spike 8): every frozen 4-direction subset, adapters means and offset. Adapters, harm, V_S, λ0′ = 0.01 × mean signal power, test halves and direction balance by the frozen rules; constants that depend on the decoder are recomputed by their rule. One rule is needed for a case that never arose: the means adapter works in the top 16 PCs, so if a chosen k is below 16 it uses min(16, k).

**Measures per monkey** (direction-balanced, `irp.layout_test`):
1. D_s means = H_spread4 − H_adjacent4; 2. D_s offset; 3. H_spread4 of offset (against 0 = no update).
For each: sessions below 0, mean, median, session-bootstrap 95% CI (10,000, seed 2026), next to the frozen values.

**Reading rule, applied identically to the frozen and own numbers:**
- measures 1 and 2 **hold** if below 0 in ≥ ⌈0.8 n⌉ sessions **and** the CI is below 0 (rule of H1/S1);
- measure 3 **holds** if below 0 in ≥ ⌈0.8 n⌉ sessions (rule of S3);
- the conclusion **changes** for a monkey and measure if "holds" differs between frozen and OWN.
- Answer to the question: "does not depend on Chewie's settings" only if measures 1 and 2 hold with OWN in all 4 monkeys; otherwise the exceptions are named. Measure 3 is answered separately. OWN-FIXED-LAGS is reported the same way; a disagreement with OWN is stated.
- The size of the effect may change even if the conclusion does not; the change of the mean is reported.

**Checks, before any own-settings result on a final session is computed; stop if one fails:**
1. The new CV code equals `irp.model.cv_grid`: Chewie's saved `results/model/cv_grid.csv` (all 560 rows) within 1e-9, and the frozen settings' CV R² equals the saved values of Mihili, Jango and Spike.
2. With the frozen settings, the new code reproduces the saved per-session D_s (both adapters) and H_spread4 of every monkey within 1e-9 (`exploratory3`, `jango_ds/final`, `spike_ds/final`).

**Limits known in advance:** the frozen settings were already chosen on Chewie's own source day, so for Chewie only the lags can change; the comparison is informative mainly for Mihili, Jango and Spike. Source CV R² measures same-day decoding, not decoding on later days. Final sessions have been used before, so this is a robustness check and not new confirmation.
**Evidence:** this commit (rule only; no code or number of this check exists yet).
**Thesis section affected:** Results / Discussion (robustness, exploratory).

## 2026-12-23 — EXPLORATORY ROBUSTNESS: each monkey's own decoder settings — results
**Status:** EXPLORATORY ROBUSTNESS, after all final results. No frozen output, FROZEN file, test or verdict changed: all 805 earlier manifest files have the same SHA-256 after the run.
**Step:** `feat/robustness-tuning`. Rule: the entry above (40b4116, before any code). Code: c0a0667, committed before running.
**What I did:** chose decoder settings for each monkey on its own source day, then repeated the 4-direction means and offset fits on all 36 final sessions (frozen settings for the check, then own settings).

**Checks (both passed before any own-settings result on a final session was computed):**
1. New CV code = saved CV: 560 of 560 Chewie rows (largest difference 2.2e-16); frozen CV R² of the other three monkeys matches (≤ 2.2e-16).
2. Frozen settings reproduce the saved D_s and H_spread4 of all 36 sessions: difference 0.

**Chosen settings** (all: `center`, α = 100, lags 0–3):

| Monkey | Frozen k | Own k | Source CV R², frozen | Source CV R², own (± SE) |
|---|---|---|---|---|
| Chewie | 40 | **40 (same)** | 0.715 | 0.715 ± 0.008 |
| Mihili | 40 (= all 38 channels) | **30** | 0.647 | 0.645 ± 0.006 |
| Jango | 40 | **60** | 0.808 | 0.815 ± 0.005 |
| Spike | 40 | **all** (59 in the final fit) | 0.736 | 0.749 ± 0.012 |

- Only k differs. Letting the lags vary changed nothing: OWN and OWN-FIXED-LAGS chose the same settings in every monkey, so there was one own run per monkey (the blue and orange points of the figure are the same numbers).
- **Chewie is not an independent check:** its own settings are the frozen ones, so its rows are identical by construction.
- Lags 0–3 is the top of its grid in all monkeys, and source R² still rises at the last step (e.g. Chewie 0.661 → 0.715). More history might help, but only 3 past bins are stored. Spike's k is also at the top of its grid.

**Layout effect on the final sessions** (× V_S; sessions below 0; mean [95% session bootstrap]; median):

| Monkey | Measure | Frozen settings | Own settings | Conclusion changes? |
|---|---|---|---|---|
| Chewie | D_s means | 6/6, −0.447 [−0.520, −0.370], −0.461 | identical | no |
| Chewie | D_s offset | 6/6, −0.194 [−0.243, −0.150], −0.178 | identical | no |
| Chewie | offset+spread4 harm | 6/6, −0.195 [−0.326, −0.093], −0.171 | identical | no |
| Mihili | D_s means | 10/10, −0.347 [−0.371, −0.321], −0.347 | 10/10, −0.365 [−0.389, −0.342], −0.354 | no |
| Mihili | D_s offset | 10/10, −0.049 [−0.062, −0.038], −0.046 | 10/10, −0.057 [−0.067, −0.047], −0.058 | no |
| Mihili | offset+spread4 harm | 10/10, −0.243 [−0.363, −0.126], −0.223 | 10/10, −0.266 [−0.399, −0.146], −0.185 | no |
| Jango | D_s means | 12/12, −0.367 [−0.403, −0.332], −0.365 | 12/12, −0.357 [−0.394, −0.320], −0.360 | no |
| Jango | D_s offset | 12/12, −0.147 [−0.178, −0.118], −0.142 | 12/12, −0.143 [−0.174, −0.115], −0.134 | no |
| Jango | offset+spread4 harm | 12/12, −0.262 [−0.405, −0.135], −0.143 | 12/12, −0.327 [−0.509, −0.165], −0.144 | no |
| Spike | D_s means | 8/8, −0.405 [−0.439, −0.370], −0.408 | 8/8, −0.381 [−0.413, −0.346], −0.383 | no |
| Spike | D_s offset | 8/8, −0.158 [−0.192, −0.125], −0.157 | 8/8, −0.169 [−0.201, −0.139], −0.163 | no |
| Spike | offset+spread4 harm | 7/8, −0.058 [−0.090, −0.027], −0.049 | 8/8, −0.114 [−0.208, −0.052], −0.075 | no |

**Answer by the rule: the layout effect does not depend on using Chewie's settings.** D_s of means and offset holds in all four monkeys, and so does measure 3. The mean D_s moves by at most 0.024.

![Layout effect with own decoder settings](figures/robustness_tuning.png)

**Read measure 3 with care (seen after computing, descriptive).** Harm is measured against no update, and the own-settings decoders are **worse without an update** on the later days, although they are as good or better on the source day:

| Monkey | No-update R² on final test halves, frozen | own |
|---|---|---|
| Mihili | 0.313 | 0.274 |
| Jango | 0.318 | 0.262 |
| Spike | 0.361 | 0.244 |

- So part of the more negative offset+spread4 harm is a weaker baseline, not a better update. Clearest case: Spike 10-18, harm −0.094 → −0.411 while its no-update R² falls from 0.394 to −0.074. Jango 08-27 is similar.
- Spike's 7/8 → 8/8 is therefore **not** stronger evidence for S3; the S3 verdict and its 7/8 stay as reported.
- D_s compares two layouts against the same baseline, so the baseline cancels. It is the cleaner measure here.
- Means + spread4 (not one of the three measures) is below 0 in fewer sessions with own settings: Jango 12 → 11 of 12, Spike 5 → 3 of 8; Mihili stays 5 of 10. "Spread is safer than adjacent" is robust; "means + spread4 is better than no update" is not.

**Plain language:** all four monkeys had been using a decoder set up for Chewie, like four people wearing glasses made for one of them. Here each monkey got its own pair. The pairs differ a little (how many neural patterns the decoder keeps), but the finding is the same: calibrating every other direction does less damage to the uncalibrated directions than calibrating four neighbours, on every final day of every monkey.

**Limits:**
- These sessions had already been analysed, so this is a robustness check, not new confirmation. It is informative for three monkeys, not four.
- Only the settings in the grid were varied. Bin size, window, decoder type, the adapter's 16 dimensions and its ridge were not.
- The better source-day CV did not carry over to later days; I did not test why.

**Decision:** none.
**Evidence:** this entry's commit; `src/irp/own_settings.py`, `tests/test_own_settings.py` (9 tests), `scripts/run_robustness_tuning.py`; `results/robustness_tuning/` (settings.csv, check1.csv, check2.csv, per_session.csv, summary.csv, summary.txt, run.log; 134 s, 4 workers, ≤ 293 MB each); `docs/figures/robustness_tuning.png`. Manifest 805 → **889 files** (SHA-256 of the manifest f745373c…); results and backup both verified (889 / 889).
**Thesis section affected:** Results / Discussion (robustness, exploratory); Limitations (fixed decoder settings).
**Open questions:** none needed for the thesis.

## 2026-12-23 — Housekeeping: checks, tags and a full results backup
**Step:** housekeeping (no new analysis; no result file changed)
**What I did:** Checked that `main` was clean and equal to `origin/main` (46f0520), ran all checks, compared the 5 tags with GitHub, and made one zip of the whole `results/` folder.
**Why:** The manifest and the backup of 2026-12-22 cover only the 889 reported files. The zip also holds the other 314 files in `results/` (including the manifest itself).
**What I found:**
- `ruff check .`: passed. `pytest`: 269 passed, 2 warnings (both from `test_layout_test.py`). `scripts/smoke_test.py`: 6 / 6 PASS. `make_results_manifest.py --verify results`: 889 / 889 match.
- Tags `calib-frozen`, `gate-A`, `gate-B`, `study2-frozen`, `study3-frozen`: all 5 are on GitHub and point to the same commits as the local tags (30f1770, 51112aa, 2968929, 06241c9, 87701e3).
- Zip: `irp_results_full_2026-12-23.zip`, 140,986,816 bytes (141.0 MB; 475.8 MB unzipped), **1,203 files**, the same count as `results/`.
- Checked by reading the files inside the zip: 889 / 889 manifest files match their SHA-256, and all 1,203 files are identical to `results/`.
- SHA-256 of the zip: `8b962f43eca11f3e5cc5602e464fbc38e542e444ad28faff4ed69757e07d37e3`

**Decision:** none.
**Evidence:** this entry's commit; `Neural_Movement_Decoding\backups\irp_results_full_2026-12-23.zip` and `irp_results_full_2026-12-23.zip.sha256.txt` beside it (outside the repo). `backups\results_2026-12-22` was not changed.
**Thesis section affected:** Implementation (reproducibility)
**Open questions:** **The off-laptop copy of the zip is still to be made by me (Wasif).** Until then, all copies of the full results are on this laptop.

## 2026-12-24 — EXPLORATORY time trend: does the layout effect grow with days? — rule (written BEFORE computing)
**Status:** EXPLORATORY, after all final results of Studies 1–3. Saved results only; nothing is refitted. No frozen output, FROZEN file, test or verdict changes. `FROZEN_v3.md` §11 lists "how effects grow with time" as not part of Study 3, and Jango results by days are descriptive only (fc94198), so this can never become a confirmatory claim.
**Question:** does D_s = H_spread4 − H_adjacent4 (below 0 = spread is safer) get more negative as days since the source day increase? It links RQ1 (drift over days) to RQ2 (layout and harm).
**Seen before writing this rule:** D_s is below 0 in every final session; its mean per monkey; that three Jango days (08-25 to 08-27) are high-drift days; and, while looking up file columns today, the D_s (means) values of 5 of the 6 Chewie final sessions. No correlation with days has been computed or plotted.

**Data (frozen decoder settings, direction-balanced D_s, `irp.layout_test`):**

| Monkey | Later days used (development + final) | Days since source |
|---|---|---|
| Chewie | 5 + 6 = 11 | 1–38 |
| Mihili | 0 + 10 = 10 | 8–32 |
| Jango | 4 + 12 = 16 | 4–93 |
| Spike | 4 + 8 = 12 | 1–82 |

- **Main set = all later days (49).** Development days are included because a time trend needs a wide range of days; on final days alone Spike covers only days 57–82.
- **Second set = final days only (36)**, same calculation, always reported next to the main set.

**Measures:** 1. D_s of the means adapter (**primary**); 2. D_s of the offset adapter (secondary).

**Statistic:** Spearman ρ between days and D_s **inside each monkey** (monkeys are never pooled into one line, because they differ in level, task and range of days). Combined statistic = mean of the four ρ, equal weight. One-sided p for "more negative with days": 10,000 permutations of D_s within each monkey, seed 2026, p = (1 + count of permuted values ≤ observed) / 10,001. The same for each monkey alone.

**Verdict (per measure, from the main set):**
- **YES, it grows with days:** ρ < 0 in at least 3 of 4 monkeys **and** combined p < 0.05.
- **OPPOSITE:** ρ > 0 in at least 3 of 4 monkeys **and** the combined p in the other direction < 0.05.
- **NO CLEAR TREND:** anything else. This means "not shown", not "shown to be absent".
- If the final-only set gives another verdict, the main verdict stands but is called **not robust**.

**Descriptive, no verdict:**
- the straight-line slope of D_s per 10 days, per monkey;
- ρ of days with H_spread4 and with H_adjacent4 (which side moves?);
- the chain days → drift → D_s: ρ of days with population drift, and of population drift with D_s (drift = `excess` of measure `pop`, analysis `unmatched`, in the saved `drift_size/ratios.csv`);
- the main result without Jango 10-29 and 11-02 (possible setup change).

**Checks before any trend is computed; stop if one fails:** (1) the sessions are exactly those of `irp.sessions`, no value missing; (2) the D_s of all 36 final sessions equals the frozen-settings rows of `results/robustness_tuning/per_session.csv` within 1e-9; (3) the saved days equal `sessions.days_since_source`.

**Limits known in advance:** one source day per monkey, so "days" is mixed with everything else that differed on those dates. Neighbouring days resemble each other, so the permutation p is somewhat too small. Few sessions per monkey: only strong trends can be seen. Spike's target distance changed from 8 to 7 between its first two development days and the rest, so an early-versus-late difference there may come from the task.
**Evidence:** this commit (rule only; no code or number of this check exists yet).
**Thesis section affected:** Results / Discussion (exploratory; link RQ1–RQ2).

## 2026-12-24 — EXPLORATORY time trend: results
**Status:** EXPLORATORY, after all final results. Saved results only. No frozen output, FROZEN file, test or verdict changed.
**Step:** `feat/time-trend`. Rule: the entry above (fc38c9f, before any code). Code committed before running; afterwards only the figure and the manifest folder list were changed (`trends.csv` and `descriptive.csv` byte-identical).
**What I did:** compared D_s = H_spread4 − H_adjacent4 with days since the source day in 49 later sessions of 4 monkeys.
**Checks:** all 3 passed before any trend was computed (49 sessions; D_s of the 36 final sessions differs from the saved values by 0; days match).

**Results** (Spearman ρ of days and D_s; below 0 = spread wins by more on later days):

| Measure | Set | Chewie | Mihili | Jango | Spike | Mean ρ | p | Verdict |
|---|---|---|---|---|---|---|---|---|
| **D_s means (primary)** | all later days | −0.17 | −0.15 | −0.46 | −0.20 | **−0.25** | 0.047 | **YES by the rule, NOT ROBUST** |
| | final days only | −0.09 | −0.15 | −0.58 | +0.10 | −0.18 | 0.171 | no clear trend |
| **D_s offset (secondary)** | all later days | −0.59 | −0.76 | −0.79 | −0.56 | **−0.67** | 0.0001 | **YES** |
| | final days only | −0.14 | −0.76 | −0.68 | +0.05 | −0.38 | 0.017 | YES |

**The means "YES" must not be used as a finding.** Three reasons:
1. The final days alone show no clear trend.
2. **p sits on the 0.05 line and depends on the random seed (found after computing).** The rule's seed and 10,000 permutations give 0.047; 5 runs of 100,000 permutations give 0.050–0.052 (mean 0.051), and only 30% of 40 other seeds fall below 0.05. The registered number stays as reported; the fair reading is "borderline".
3. Without Jango 10-29 and 11-02, p = 0.10.

**The offset trend is clear** in the main set: all four monkeys, p ≈ 0.00001 with 100,000 permutations, unchanged without the two Jango days (mean ρ −0.67). It is weaker on the final days alone, where Chewie and Spike show almost none; their trend comes mostly from the early development days against the later ones.

![Time trend](figures/time_trend.png)

**Descriptive (no verdict):**
- **Size:** offset D_s changes by −0.013 to −0.025 V_S per 10 days; means by −0.001 to −0.022.
- **Which side moves (offset)?** Mean ρ of days with harm is +0.40 for adjacent4 and +0.30 for spread4. Both tend to rise (mostly Mihili and Spike), adjacent more; this is not "spread improves with time".
- **Chain days → drift → D_s:** population drift tends to grow with days (mean ρ +0.41; Chewie +0.85, Jango +0.48, Mihili +0.19, Spike +0.10), and D_s tends to be more negative with more drift (means −0.29, offset −0.32; for offset Mihili goes the other way, +0.28). This fits "more drift, more reason to spread", but it is correlation only and does not show that drift is the cause.

**Plain language:** spreading the calibration directions is better on every single later day (49 of 49, both adapters), from day 1 on. With the simple offset adapter the advantage gets bigger as weeks pass. With the means adapter it is already large on day 1 and we cannot show that it grows.

**Limits:** one source day per monkey, so days are mixed with everything else that differed on those dates. Neighbouring days are alike, so the real p values are somewhat larger than shown. For Spike the first two days also had another target distance (8, later 7). Two measures were tested without a correction.

### Four-monkey harm prediction (descriptive; already saved, collected here)
Means adapter, final sessions, AUROC:

| Monkey | R_MA pooled | R_MA per-session median | U per-session median | Sessions with an AUROC |
|---|---|---|---|---|
| Chewie | 0.819 | 0.858 | 0.760 | 5 of 6 |
| Mihili | 0.621 | 0.752 | 0.810 | 9 of 10 |
| Jango | 0.754 | 0.900 | 0.882 | 12 of 12 |
| Spike | 0.740 | 0.881 | 0.723 | 7 of 8 |

- Within single days both scores are above 0.7 in all four monkeys (medians); pooled across days R_MA misses 0.7 in Mihili. Per session, R_MA is higher than U in 3 of 4 monkeys.
- Sessions without an AUROC are those where every fit was harmful. Spike's prediction was never a frozen test (Gate B not met).
- Medians recomputed today from the saved per-session files; pooled values read from the saved summaries.

**Decision:** none. Suggested thesis wording: "the advantage of spread directions was present from the first days; it grew with time for the offset adapter, and no reliable growth was shown for the means adapter (exploratory)".
**Evidence:** this entry's commit; `src/irp/time_trend.py`, `tests/test_time_trend.py` (5 tests), `scripts/run_time_trend.py`; `results/time_trend/` (in the manifest and backup); `docs/figures/time_trend.png`. ρ and p rechecked with separate code (scipy, another seed). Prediction table: `results/final/{Chewie,Mihili}/score_real/per_session_auroc.csv`, `results/final/Jango/score_real/h4b_per_session.csv`, `results/final/Spike/score_real/prediction_per_session.csv`.
**Thesis section affected:** Results / Discussion (exploratory; link RQ1–RQ2); Results (harm prediction, descriptive).
**Open questions:** is the growth caused by drift itself or only by time? The within-day control (handoff step 7) is the better test.

## 2026-12-24 — EXPLORATORY within-day control: drift or just geometry? — rule (written BEFORE computing)
**Status:** EXPLORATORY, after all final results of Studies 1–3 (every session was used before). Approved by Wasif on 2026-12-24. No frozen output, FROZEN file, test or verdict changes.
**Question:** spread-out calibration harms the left-out directions less than neighbouring calibration (D_s = H_spread4 − H_adjacent4 < 0). How much of that is already there when the decoder is trained and calibrated on the **same day**?
**Seen before writing this rule:** all across-day D_s values; the within-day drift results on the Chewie development days (4162287: 0.20–0.77 of the overnight change; 09-30 has an unusual start); trials per direction of every session (behaviour only, counted today). No within-day D has been computed.

**Design: each later day is its own pair.** For a later day t, the trials of every direction are split in time order:

```
day t, direction k:   | first half: TRAIN | next quarter: CALIBRATE | last part: TEST |
source day, dir. k:   | first trials, same number: TRAIN |

WITHIN  = decoder trained on day t's TRAIN      -> calibrated and tested on day t
ACROSS  = decoder trained on source-day TRAIN   -> calibrated and tested on the SAME trials of day t
```

- n = trials of direction k on day t: TRAIN = first ⌊n/2⌋, CALIBRATE = next ⌊n/4⌋, TEST = the rest. The source-day training set has exactly the same number of trials in every direction (its first ones). So the two arms share calibration trials, test trials and training size; **only the day of the training data differs**.
- Splitting per direction means that blocks can overlap slightly in time; the overlap is reported.
- **Sessions:** all later days (development + final) with at least 4 CALIBRATE trials in every direction, i.e. n ≥ 16. This drops Spike 11-08 (13) and 11-09 (12): **47 sessions** (Chewie 11, Mihili 10, Jango 16, Spike 10).
- **Budgets:** 1, 2, 4 trials per direction (6 is not possible); all 8 adjacent4 and 2 spread4 rotations; 3 seeds (nested and shared by all layouts, as in `irp.calib`; new draws, the frozen subsets are not touched).
- **Settings:** the frozen ones (center, PCA 40, ridge 100, lags 0–3, top 16 PCs, λ0′ = 0.01 × mean signal power), refitted on each arm's training trials. Both arms use the monkey's frozen channel list, so channel choice does not differ.
- **Harm** as in `irp.layout_test` (each left-out direction weighted equally), divided by the frozen V_S in both arms.

**Measures per session:** D_W (within), D_A (across), Δ = D_A − D_W. **Primary adapter: means.** Secondary: offset.
Per monkey: the **share** S = mean D_W / mean D_A, the part of the layout effect already present on the same day.
All intervals: session bootstrap, 10,000, seed 2026, 95% percentile.

**Rule per monkey and adapter.** "Holds" = below 0 in ≥ ⌈0.8 n⌉ sessions **and** CI of the mean below 0 (rule of H1/S1).
1. **Interpretable** only if D_A holds (the layout effect survives the smaller training set) and the design worked: the change of mean activity from training to calibration trials is larger across than within in ≥ ⌈0.8 n⌉ sessions.
2. **Same-day effect exists:** D_W holds.
3. **Day-to-day change adds to it:** Δ holds.
4. **Label:**
   - **MOSTLY DAY-TO-DAY CHANGE:** Δ holds and the CI of S is below 0.5;
   - **MOSTLY PRESENT ON THE SAME DAY:** the CI of S is above 0.5 (3. says whether day-to-day change still adds);
   - **MIXED:** anything else.
5. **Overall answer:** a label, or statement 2 or 3, is given for "the monkeys" only if it is true in at least 3 of 4; otherwise "differs between monkeys".

The 0.5 line is a choice ("more than half"), not a law; S with its CI is always reported.

**Descriptive, no verdict:**
- S by budget (r = 1, 2, 4). A same-day effect caused by noise in few calibration trials should shrink as r grows;
- a **SHUFFLED** arm: day t's trials assigned to TRAIN / CALIBRATE / TEST at random with the same counts (5 splits), which also removes slow within-day drift;
- harm of each layout in each arm, no-update R² in each arm;
- final days only; without Chewie 09-30.

**Checks; stop if one fails:** (1) with the whole source day as training set, the frozen subsets and the frozen test halves, the new code reproduces the saved D_s of both adapters for all 49 later sessions (`results/time_trend/sessions.csv`) within 1e-9; (2) in every session TRAIN, CALIBRATE and TEST do not overlap and the two arms have equal training counts per direction.

**Limits known in advance:**
- "Within a day" is little drift, not zero drift.
- ACROSS contains everything that differs between two days: neural drift, recording changes and behaviour. It cannot name one of them.
- The two arms have different decoders, and the same-day one will be better. The baseline error cancels in D, but a different read-out can still change the size of D.
- About half the usual training trials, so the values are not comparable one-to-one with the frozen D_s.
**Evidence:** this commit (rule only; no code or number of this check exists yet).
**Thesis section affected:** Results / Discussion (exploratory; why spread works).

## 2026-12-24 — EXPLORATORY within-day control: results
**Status:** EXPLORATORY, after all final results. No frozen output, FROZEN file, test or verdict changed.
**Step:** `feat/within-day-control`. Rule: the entry above (5d684ec, before any code). Code: 17d3a1d, committed before running; no code of the analysis changed afterwards.
**What I did:** for 47 later days of 4 monkeys, trained one decoder on the first half of the same day (WITHIN) and one on the same number of source-day trials (ACROSS). Both were calibrated and tested on the same trials of that day.

**Checks (both passed):** (1) with the full source day and the frozen subsets, the new code gives the saved D_s of all 49 later days exactly (difference 0); (2) trial sets do not overlap and training counts are equal in all 47 sessions. D_W, D_A and the shares were recomputed from the saved rows with separate code: same values (intervals agree within bootstrap noise).

**Results** (× V_S; below 0 = spread is safer; [95% session bootstrap]):

| Adapter | Monkey | Days | Same day D_W | Across days D_A | Δ = D_A − D_W | Share S = D_W / D_A | Label |
|---|---|---|---|---|---|---|---|
| **means (primary)** | Chewie | 11 | −0.190 | −0.491 | −0.301 [−0.370, −0.225] | 0.39 [0.27, 0.52] | MIXED |
| | Mihili | 10 | −0.053 | −0.382 | −0.329 [−0.361, −0.300] | 0.14 [0.13, 0.15] | MOSTLY DAY-TO-DAY CHANGE |
| | Jango | 16 | −0.080 | −0.423 | −0.343 [−0.375, −0.315] | 0.19 [0.16, 0.22] | MOSTLY DAY-TO-DAY CHANGE |
| | Spike | 10 | −0.056 | −0.426 | −0.370 [−0.423, −0.323] | 0.13 [0.09, 0.18] | MOSTLY DAY-TO-DAY CHANGE |
| **offset (secondary)** | Chewie | 11 | −0.007 | −0.185 | −0.178 [−0.215, −0.142] | 0.04 [0.02, 0.06] | MOSTLY DAY-TO-DAY CHANGE |
| | Mihili | 10 | −0.005 | −0.061 | −0.056 [−0.072, −0.042] | 0.08 [0.04, 0.13] | MOSTLY DAY-TO-DAY CHANGE |
| | Jango | 16 | −0.002 | −0.152 | −0.150 [−0.189, −0.113] | 0.01 [−0.00, 0.03] | MOSTLY DAY-TO-DAY CHANGE |
| | Spike | 10 | −0.004 | −0.121 | −0.117 [−0.149, −0.082] | 0.03 [0.00, 0.08] | MOSTLY DAY-TO-DAY CHANGE |

**Answers by the rule:**
1. **Interpretable:** 4 of 4 monkeys, both adapters. The layout effect survives the smaller training set (47/47 days), and the activity change was larger across days than within the day on 47/47 days (within = 6–50% of across; monkey medians 8–14%).
2. **A same-day effect exists:** means yes, 4 of 4 (47/47 days). Offset 3 of 4 (not Jango: 13/16 days, CI touches 0), but it is tiny (≤ 0.007).
3. **Day-to-day change adds to it:** yes, 4 of 4, both adapters, Δ < 0 on 47/47 days.
4. **Overall: MOSTLY DAY-TO-DAY CHANGE** for both adapters (means 3 of 4 monkeys, Chewie MIXED; offset 4 of 4).

![Within-day control](figures/same_day.png)

**Descriptive (no verdict):**
- **SHUFFLED** (no slow within-day drift): means D is still −0.04 to −0.10 (share 0.09–0.20); offset ≤ 0.003. So with the means adapter a small part of the effect needs no drift at all.
- **Budget:** the means share hardly changes with 1, 2 or 4 trials per direction (Chewie 0.40 / 0.40 / 0.37; Mihili 0.12 / 0.15 / 0.16; Jango 0.19 / 0.19 / 0.18; Spike 0.12 / 0.14 / 0.14). The expected shrinking was **not** seen, so too few calibration trials alone does not explain the same-day part. Its cause is open.
- **Chewie:** its share is 0.27 [0.20, 0.33] on the final days and 0.36 [0.25, 0.48] without 09-30. The three days with the largest same-day effect (09-28, 09-30, 10-06) are also the three with the largest within-day change of activity (seen after computing). The MIXED label stays.
- **Harm, means:** on the same day both layouts harm the left-out directions on average (spread +0.06 to +0.12, adjacent +0.14 to +0.28): the decoder needed no update. Across days spread helps (−0.10 to −0.20) and adjacent harms (+0.23 to +0.39).
- **No-update R²:** same day 0.62–0.79, across days 0.01–0.40.
- Per-direction splitting mixes the blocks slightly in time: 4–23% of calibration trials come before the last training trial, and 7–15% of test trials before the last calibration trial.

**Plain language:** the layout advantage is small when nothing much has changed since training, and large when days have passed. Geometry and change work together: the change is what must be corrected, and the layout decides how well the correction reaches the directions that were not practised.

**What this does not show:**
- It does not show that *neural* drift is the cause. ACROSS contains everything that differs between two days (neurons, recording, behaviour), and the two arms use different decoders.
- "Mostly" refers to the size of the effect. The same-day effect with the means adapter is real in all four monkeys.
- D_A here (half the training trials, budgets 1–4, last quarter as test) is not the frozen D_s.
- All sessions had been used before, so this is not confirmation.

**Decision:** none. Suggested thesis wording: "When the decoder was trained on the same day, the advantage of spread directions was 13–39% (means) and 1–8% (offset) of its size across days, with identical calibration and test trials. The advantage therefore depends mostly on change between days, with a small same-day part for the means adapter (exploratory)."
**Evidence:** this entry's commit; `src/irp/same_day.py`, `tests/test_same_day.py` (10 tests), `scripts/run_same_day.py`; `results/same_day/` (in the manifest and backup; 6 workers, < 300 MB each); `docs/figures/same_day.png`. ruff, pytest (284) and smoke test (6/6) pass.
**Thesis section affected:** Results / Discussion (exploratory; why spread works; link RQ1–RQ2).
**Open questions:** what causes the small same-day part with the means adapter?

## 2026-12-29 — New working repo: co-author lines removed, commit IDs changed
**Step:** housekeeping (no analysis; no result or FROZEN file changed)
**What I did:** The Claude co-author lines were removed from the commit messages with `git filter-repo`. This gave the commits new IDs. I set up this folder as the working repo and copied the git-ignored results and `configs/paths.local.yaml` from the old folder.
**Why:** my decision. The use of Claude Code stays stated openly in `README.md`.
**What I found:**
- **Commit IDs:** 208 of 209 changed; only the first commit (`a0b74a4`) kept its ID. `docs/commit-map-old-to-new.txt` lists every old ID with its new one.
- **Messages:** apart from the removed lines, only 3 messages differ: each mentions another commit's ID, which was updated to the new one.
- **Dates and content:** for all 209 pairs, the author date, the commit date and the files in the commit are identical in the old and the new repo. So the order "rule committed before the result" can still be checked.
- **Results:** 1,313 result files copied, 0 SHA-256 mismatches with the old copies. All 1,001 entries of `results/MANIFEST.sha256` on `feat/within-day-control` match; the other 312 files are not in that manifest.
- **Environment:** new `.venv` with Python 3.11.4 and the same package versions as the old one (without `git-filter-repo`). ruff clean, 284 tests pass, smoke test 6/6 (run on `feat/within-day-control`).
**Decision:** The old repo (`neural-decoding-irp-old`) is kept unchanged as the original record. **Commit IDs written before this entry** (in this log, the FROZEN files, `CLAUDE.md` and the explainers) **are old IDs**: look them up in the commit map. They are not edited.
**Evidence:** this entry's commit; `docs/commit-map-old-to-new.txt`; `README.md` (Use of AI tools).
**Thesis section affected:** Implementation (reproducibility, statement on AI use).
**Open questions:** should the manifest also cover the other 312 result files?

## 2026-12-29 — Cleanup: two empty files and one unused function removed
**Step:** housekeeping, `chore/remove-unused` (no analysis; no result or FROZEN file changed)
**What I did:** Checked all 236 tracked files for use (code, tests, this log, FROZEN files, explainers). Removed `scripts/.gitkeep`, `notebooks/.gitkeep` (empty placeholders) and the function `iv_slope_ci` in `src/irp/drift_models.py`.
**Why:** the folders are no longer empty, and no script or test calls the function.
**What I found:** nothing else was clearly unused. Kept on purpose: `notebooks/01_tuning_results.ipynb` (holds the code of the 270° check), the scripts of failed tests and one-time checks, and the older plan and report.
**Checks:** ruff clean; 284 tests pass; smoke test 6/6; 1,001 / 1,001 manifest files match.
**Decision:** approved by Wasif.
**Evidence:** this entry's commit.
**Thesis section affected:** none.
**Open questions:** `README.md` and `docs/explained/05_experiments.md` do not cover Study 3 (Spike) or the exploratory work after 21 December yet.

## 2026-12-29 — Explainer 05 and the thesis change log brought up to date
**Step:** documentation, `chore/remove-unused` (no analysis; no result or FROZEN file changed)
**What I did:** Added an update to `docs/explained/05_experiments.md`: Study 3 (Spike), E6, the safety-gate pilot, own decoder settings, the time trend and the within-day control. Added rows 28–33 to the thesis change log (kept outside this repo).
**Why:** both stopped before this work.
**Checks:** the main numbers (8 Spike tests, layout effect per monkey, time trend, within-day shares) compared with the saved result files; all figure links work.
**Evidence:** this entry's commit.
**Thesis section affected:** all Results and Discussion parts that use Studies 2 and 3.
**Open questions:** `README.md` still does not cover Study 3 or the later exploratory work.


## 2026-12-29 — RULE (before any code): does the layout effect hold with a small neural network?
**Step:** `feat/mlp-decoder` (EXPLORATORY). The text below is the rule as approved; only its status line and picture path were changed.

**Status:** approved by Wasif on 29 December 2026, before any code or number of this test existed.
**Label:** EXPLORATORY. All four monkeys were already used, so this cannot confirm anything new. No frozen file, result or verdict changes.

![Only the decoder changes](figures/mlp_rule.png)

### In simple words
- A **decoder** turns brain signals into movement. So far it was **ridge regression**: it can only draw straight-line relations.
- An **MLP** (multi-layer perceptron) is a small neural network. It can also learn curved relations.
- Someone may ask in the viva: "Does your finding only work because your decoder is so simple?" This test answers that.
- Everything else stays the same, so any difference comes from the decoder.

**My guess before running:** the effect will probably hold, because the update happens before the decoder, so both decoders receive the same updated signals. That makes this a useful check, not a big new discovery.

### Question
When the decoder is a small MLP, does updating with 4 spread-out directions still harm the skipped directions less than updating with 4 neighbouring ones?

### The exact rule

#### 1. What stays the same
- Source days, the 36 final days (Chewie 6, Mihili 10, Jango 12, Spike 8), test halves and channels.
- Frozen input steps: square root of counts, centring, 40 PCs (38 in Mihili), current time bin plus 3 past bins.
- The saved calibration subsets: all 8 neighbouring and 2 spread-out rotations, 1, 2, 4 and 6 trials per direction, 3 draws.
- The updates `means` (main) and `offset` (second), fitted exactly as before. The MLP is never retrained on a later day.
- Harm = error after the update minus error of the **same** MLP without an update, divided by the frozen V_S. Every skipped direction counts equally.

#### 2. The MLP
- One hidden layer, 32 units, ReLU, 2 outputs. scikit-learn `MLPRegressor`, already in the project's package list.
- Adam optimiser, learning rate 0.001, batch size 200, squared error.
- Inputs are centred and divided by one common number; the target likewise. Both come from the training trials only.
- **5 random starts** (seeds 0 to 4). D_s is worked out for each start, then averaged within a day. Starts are not extra data: the day is the unit.

#### 3. Training: source day only, one set of settings per monkey
- Try 4 weight penalties (0.1, 1, 10, 100) and 5 training lengths (10, 20, 40, 80, 160 passes through the data).
- Score each by R² in 5 blocks of whole trials in time order (the same blocks as the ridge decoder). PCA is refitted inside each block.
- Choose the highest mean R² over blocks and starts. A tie goes to the shorter training, then the larger penalty.
- Train once on the whole source day with that choice, then freeze.
- If the choice is at the edge of the list, report it. The list is not extended.

#### 4. Is the MLP good enough? Decided before opening any later day
- **Fit to test:** its source-day R² is at most 0.05 below the ridge decoder's (Chewie 0.715, Mihili 0.647, Jango 0.808, Spike 0.736).
- If not, that monkey is **INCONCLUSIVE**. No more tuning, and no harm numbers are computed for it.
- This table is saved and committed before step 5 starts.

#### 5. Result per monkey
D_s = harm(spread-4) − harm(neighbouring-4), for each day. Below 0 means spread-out is safer.

| Label | Rule |
|---|---|
| **HOLDS** | D_s below 0 on at least 80% of days (Chewie 5 of 6, Mihili 8 of 10, Jango 10 of 12, Spike 7 of 8) **and** the 95% interval of the mean is fully below 0 |
| **REVERSED** | D_s above 0 on at least 80% of days **and** the interval is fully above 0 |
| **NOT SHOWN** | anything else, for a monkey that is fit to test |

Interval: 10,000 resamples of days, seed 2026, as in the main studies.

#### 6. Overall answer, from the `means` update only
| Monkeys that HOLD | Answer |
|---|---|
| 4 | "The effect also holds with this MLP, in all four monkeys" |
| 3 | "It holds in three of four", and the exception is named |
| 2 or fewer | "Not shown in general with this MLP" |

If 2 or more monkeys are INCONCLUSIVE, the overall answer is INCONCLUSIVE.
The `offset` update gets the same labels, reported next to it. It cannot rescue or change the main answer.

#### 7. Reported with no pass or fail
- Harm of each layout against no update. "Spread is safer than neighbouring" is not the same as "updating helps".
- R² without any update on the later days, MLP next to ridge.
- D_s of the MLP next to D_s of ridge, day by day.
- How many of the 5 starts would give the same label alone.
- How curved the MLP really is: the share of its source-day output that a straight-line fit cannot copy. If this is near 0, the MLP is almost a ridge decoder and the test says little.

#### 8. Checks. Stop if one fails
1. The ridge decoder run through the new code gives the saved D_s of all 36 days, both updates, within 1e-9.
2. Ridge source-day R² equals the saved values within 1e-9.
3. All files in the results manifest are unchanged at the end.

### Limits known now
- This tests one small MLP, not "deep learning" in general. The GRU gets its own rule later.
- The network sees the same 40 PCs as ridge, so it cannot find signals that PCA removed.
- Ridge settings came from Chewie; the MLP is tuned per monkey. So this is not a fair contest of which decoder is better, and none will be claimed.

### Order of work
1. Wasif approves this rule.
2. New branch `feat/mlp-decoder` from `main`. The rule goes into the research log and is committed first.
3. Code and tests, committed.
4. Checks 1 and 2, then the source-day table, committed.
5. Later days, results, figure, log entry.
6. Wasif checks the branch before any merge or push.

### Details fixed together with the rule (also before any code)
- **"One common number" for the inputs:** the square root of the mean variance over all inputs of the training trials. For the target: the velocity SD of the training trials (`model.velocity_sd`).
- **Training lengths** are read along one run of 160 passes (partial_fit, one shuffled pass per call, one random generator per start), so a shorter length is the start of the same run. No early stopping.
- **Weight penalty** = scikit-learn's `alpha`, which it divides by the batch size.
- **Fit to test** compares unrounded mean R² over the 5 blocks (MLP: also over the 5 starts) with the saved ridge value.
- **How curved:** 1 − R² of a least-squares straight-line fit from the inputs to the frozen MLP's own output on the source day, averaged over starts.
- **Seen before writing this rule:** all ridge results of the four monkeys. For the MLP: only the speed of one training on random numbers (1 to 2 s), no project data.

## 2026-12-29 — Small neural network, checks 1 and 2: the new code gives the saved ridge numbers
**Step:** `feat/mlp-decoder` (EXPLORATORY). Rule: the entry above (46bb7ad). Code: 87efff0, committed before running.
**What I did:** Ran the frozen ridge decoder through the new code on all 36 final days (`--stage check`).
**Why:** any later difference must come from the network, not from the new code.
**What I found:** all 12 comparisons pass (tolerance 1e-9): D_s of means and offset on every day of the four monkeys, and the source-day R² of the four monkeys. 67 s, 4 workers, ≤ 293 MB each.
**Decision:** continue to the source day.
**Evidence:** `results/mlp_decoder/checks/` (checks.csv, ridge_per_day.csv, config.json).
**Thesis section affected:** Implementation (verification).
**Open questions:** none.

## 2026-12-29 — Small neural network, source day: all four monkeys are fit to test
**Step:** `feat/mlp-decoder` (EXPLORATORY), rule section 4. **Committed before any later day was opened with the network.**
**What I did:** Tried the 20 settings with 5 starts in 5 time blocks of each source day (`--stage source`), chose one setting per monkey by the rule, trained once on the whole source day and froze the 5 networks.
**What I found:**

| Monkey | Penalty | Passes | R² MLP | R² ridge | Pass mark | Fit to test | Output a straight line cannot copy |
|---|---|---|---|---|---|---|---|
| Chewie | 10 | 80 | **0.834** | 0.715 | 0.665 | yes | 11.2% |
| Mihili | 10 | 160 (edge) | **0.756** | 0.647 | 0.597 | yes | 10.9% |
| Jango | 10 | 80 | **0.907** | 0.808 | 0.758 | yes | 7.7% |
| Spike | 10 | 160 (edge) | **0.852** | 0.736 | 0.686 | yes | 9.1% |

- The network decodes the source day better than ridge in all four monkeys (+0.10 to +0.12 R²).
- 160 passes is the edge of the list for Mihili and Spike. As the rule says, the list is not extended; 80 passes scores almost the same (0.754 and 0.851).
- The MLP score is the best of 20 settings on the same blocks, so it is slightly optimistic. The margin above the pass mark (0.15 to 0.17) is much larger than the differences between the good settings.
- The network is really curved: a straight line cannot copy 8 to 11% of its output.
**Decision:** continue to the later days with all four monkeys.
**Evidence:** `results/mlp_decoder/source_day/` (source_day.csv, cv/, frozen networks, config.json); 153 s, 4 workers, ≤ 269 MB each.
**Thesis section affected:** Results (exploratory).
**Open questions:** none.

## 2026-12-29 — RESULT (exploratory): the layout effect also holds with a small neural network
**Step:** `feat/mlp-decoder`. Rule 46bb7ad, code 87efff0, entry check bf7b106, all committed before this result.
**What I did:** Ran the frozen networks on the 36 final days with the same calibration subsets and updates as ridge (`--stage later`). The networks were never retrained.
**Why:** to answer "does the finding only work because the decoder is a straight line?"
**What I found:** D_s = harm(spread-4) − harm(neighbouring-4), × V_S, below 0 = spread-out is safer.

| Update | Monkey | Days below 0 | MLP mean [95%] | Ridge mean [95%] | Label (MLP) |
|---|---|---|---|---|---|
| means (decides) | Chewie | 6/6 | **−0.407** [−0.504, −0.320] | −0.447 [−0.520, −0.370] | HOLDS |
| means (decides) | Mihili | 10/10 | **−0.413** [−0.443, −0.380] | −0.347 [−0.371, −0.321] | HOLDS |
| means (decides) | Jango | 12/12 | **−0.423** [−0.458, −0.387] | −0.367 [−0.403, −0.332] | HOLDS |
| means (decides) | Spike | 8/8 | **−0.472** [−0.515, −0.432] | −0.405 [−0.439, −0.370] | HOLDS |
| offset | Chewie | 6/6 | −0.177 [−0.226, −0.136] | −0.194 [−0.243, −0.150] | HOLDS |
| offset | Mihili | 10/10 | −0.053 [−0.067, −0.041] | −0.049 [−0.062, −0.038] | HOLDS |
| offset | Jango | 12/12 | −0.143 [−0.176, −0.114] | −0.147 [−0.178, −0.118] | HOLDS |
| offset | Spike | 8/8 | −0.152 [−0.180, −0.124] | −0.158 [−0.192, −0.125] | HOLDS |

**Overall answer by the rule: "The effect also holds with this MLP, in all four monkeys."** Each of the 5 starts alone gives the same label, everywhere.

![Layout effect, ridge and MLP](figures/mlp_decoder.png)

**Descriptive (no pass or fail):**
- **Harm against no update, means:** spread-out −0.08 to −0.31 on average (it helps; below 0 on 5/6, 10/10, 12/12, 7/8 days), neighbouring +0.10 to +0.40 (it harms). So spread-out with means is not safe on every day (2 of 36 days above 0).
- **Harm against no update, offset:** spread-out is below 0 on all 36 days with the MLP. Neighbouring: −0.41 (Mihili) to +0.07 (Spike).
- **R² without update on later days, MLP / ridge:** Chewie 0.22 / 0.16, Mihili **0.20 / 0.31**, Jango 0.50 / 0.32, Spike 0.39 / 0.36. The network is better on the source day in every monkey, but on later days it is on average worse for Mihili (worse on 6 of 10 days). A better same-day decoder is not always better after days have passed.
**What this does not show:** it is one small network that sees the same 40 PCs as ridge (38 in Mihili), not deep learning in general. All days had been used before, so this is not confirmation. Which decoder is better is not claimed.
**Checks:** D_s of all 36 days recomputed with separate code (largest difference 2e-16). ruff clean, 292 tests pass, smoke test 6/6. Manifest 1,001 → **1110 files**, the earlier 1,001 lines and files unchanged; results and backup verified.
**Decision:** none on the thesis wording yet.
**Evidence:** this entry's commit; `src/irp/mlp_decoder.py`, `tests/test_mlp_decoder.py` (8 tests), `scripts/run_mlp_decoder.py`; `results/mlp_decoder/` (98 s for the later days, 4 workers, ≤ 294 MB each); `docs/figures/mlp_decoder.png`.
**Thesis section affected:** Results / Discussion (exploratory; robustness of the layout effect to the decoder); Limitations.
**Open questions:** does it hold for a network with memory (GRU)? It needs its own rule first.

## 2026-12-29 — README, explainer 05 and thesis change log updated with the neural network check
**Step:** documentation, `feat/mlp-decoder` (no analysis; no result or FROZEN file changed)
**What I did:** Added section U9b, a viva answer and the proof links to `docs/explained/05_experiments.md`; added Study 3 and this check to `README.md`; added row 34 to the thesis change log (kept outside this repo).
**Decision:** Wasif approved merging `feat/mlp-decoder` into `main`.
**Evidence:** this entry's commit.
**Thesis section affected:** Results / Discussion (exploratory).
**Open questions:** none.

## 2026-12-29 — RULE (before any code): does the layout effect hold with a GRU?
**Step:** `feat/gru-decoder` (EXPLORATORY). The text below is the rule as approved; only its status line, heading levels and picture path were changed.

**Status:** approved by Wasif on 29 December 2026, before any GRU had seen project data.
**Label:** EXPLORATORY. All four monkeys were already used, so this cannot confirm anything new. No frozen file, result or verdict changes.

![Only the decoder changes](figures/gru_rule.png)

### In simple words
- **Ridge** and the **MLP** look at only the last 4 time steps (200 ms) of brain signal.
- A **GRU** (gated recurrent unit) is a neural network with memory. It reads the reach step by step and carries forward what it finds useful.
- A viva question could be: "Does your finding survive a decoder that uses time, like modern ones do?" This test answers that for one small GRU.

**My guess before running:** it will probably hold, because the update happens before the decoder. But an error in the updated signals can now stay in the memory and build up, so this is a harder test than the MLP.

### Question
When the decoder is a small GRU, does updating with 4 spread-out directions still harm the skipped directions less than updating with 4 neighbouring ones?

### The exact rule

#### 1. What stays the same as in the MLP test
- Source days, the 36 final days (Chewie 6, Mihili 10, Jango 12, Spike 8), test halves and channels.
- Square root of counts, centring and the frozen PCA (40 PCs, 38 in Mihili).
- The saved calibration subsets: all 8 neighbouring and 2 spread-out rotations, 1, 2, 4 and 6 trials per direction, 3 draws.
- The updates `means` (main) and `offset` (second), fitted exactly as before. The GRU is never retrained on a later day.
- Harm = error after the update minus error of the **same** GRU without an update, divided by the frozen V_S. Every skipped direction counts equally.

#### 2. The GRU
- One layer, 32 units, then a straight-line output to the 2 velocities.
- **Input:** the PCA scores of one trial, one 50 ms bin at a time: 3 history bins, then the scored window (20 bins, 18 in Spike). The memory starts empty in every trial. It never sees a future bin.
- Only the window bins are scored, the same bins as for ridge and the MLP.
- Adam, learning rate 0.001, 10 trials per batch (about 200 scored bins, like the MLP), half the mean squared error, gradient length capped at 1.
- Inputs are centred and divided by one common number; the target likewise. Both come from the window bins of the training trials only.
- **5 random starts** (seeds 0 to 4). D_s is worked out for each start, then averaged within a day. Starts are not extra data: the day is the unit.

#### 3. Training: source day only, one set of settings per monkey
- Try 4 weight penalties (0.1, 1, 10, 100; divided by 200 as in the MLP, applied to weights and not to biases) and 5 training lengths (20, 40, 80, 160, 320 passes).
- The lengths go up to 320 because the MLP chose the edge of its list (160) in two monkeys.
- Lengths are read along one run of 320 passes. No early stopping.
- Score by R² in the same 5 blocks of whole trials in time order. PCA is refitted inside each block.
- Choose the highest mean R² over blocks and starts. A tie goes to the shorter training, then the larger penalty.
- Train once on the whole source day with that choice, then freeze.
- If the choice is at the edge of a list, report it. The list is not extended.

#### 4. Is the GRU good enough? Decided before opening any later day
- **Fit to test:** its source-day R² is at most 0.05 below ridge, so at least 0.665 (Chewie), 0.597 (Mihili), 0.758 (Jango), 0.686 (Spike). Unrounded values decide.
- If not, that monkey is **INCONCLUSIVE**. No more tuning, and no harm numbers are computed for it.
- This table is saved and committed before the later days are opened.

#### 5. Result per monkey
D_s = harm(spread-4) − harm(neighbouring-4), for each day. Below 0 means spread-out is safer.

| Label | Rule |
|---|---|
| **HOLDS** | D_s below 0 on at least 80% of days (Chewie 5 of 6, Mihili 8 of 10, Jango 10 of 12, Spike 7 of 8) **and** the 95% interval of the mean is fully below 0 |
| **REVERSED** | D_s above 0 on at least 80% of days **and** the interval is fully above 0 |
| **NOT SHOWN** | anything else, for a monkey that is fit to test |

Interval: 10,000 resamples of days, seed 2026, as before.

#### 6. Overall answer, from the `means` update only

| Monkeys that HOLD | Answer |
|---|---|
| 4 | "The effect also holds with this GRU, in all four monkeys" |
| 3 | "It holds in three of four", and the exception is named |
| 2 or fewer | "Not shown in general with this GRU" |

If 2 or more monkeys are INCONCLUSIVE, the overall answer is INCONCLUSIVE.
The `offset` update gets the same labels, reported next to it. It cannot rescue or change the main answer.

#### 7. Reported with no pass or fail
- Harm of each layout against no update. "Spread is safer than neighbouring" is not the same as "updating helps".
- R² without any update on the later days, and D_s day by day: GRU next to MLP and ridge.
- How many of the 5 starts would give the same label alone.
- **Does the memory matter?** On the source day, run the frozen GRU again with only the last 4 bins at each moment, and report 1 − R² between the two outputs. Near 0 means it hardly uses older signal, so the test says little about memory.

#### 8. Checks. Stop if one fails
1. Ridge through the new code gives the saved D_s of all 36 days (both updates) and the saved source-day R², within 1e-9.
2. The saved MLP networks through the new code give the saved MLP D_s of all 36 days, within 1e-9.
3. Changing a later bin never changes an earlier GRU output (a code test on made-up data).
4. All files in the results manifest are unchanged at the end.

### Limits known now
- One small GRU trained on about 180 to 245 reaches, not "deep learning" in general. It may memorise the training day; section 4 guards against that.
- Every trial is cut out around the movement start, so the GRU can learn "how long since the trial began" as a clock. Ridge and the MLP cannot. Both layouts use the same GRU, so the comparison between layouts stays fair, but its R² may look better than in real-time use.
- The GRU differs from the MLP in both memory and shape. If the result differs, this test alone cannot say which one caused it.
- No claim will be made about which decoder is best.

### New package, time and computer
- **PyTorch**, the standard library for neural networks. It is already in the laptop's main Python (2.6.0) but not in the project's own environment (`.venv`). I would add the CPU version to `.venv` and to `requirements.txt`.
- **The graphics card is not needed.** On made-up data with 200 trials, one training pass took 0.08 s on one processor core and 0.04 s on the graphics card. Three processor jobs side by side should therefore beat the card.
- The source day needs 400 training runs: about 1 hour with 3 jobs, estimated from that timing. The later days should take minutes.
- Memory: about 0.5 GB per job in the timing test, so about 1.6 GB for 3 jobs.

### Order of work
1. Wasif approves this rule and the PyTorch install.
2. New branch `feat/gru-decoder` from `main`. The rule goes into the research log and is committed first.
3. PyTorch, code and tests, committed.
4. Checks 1 to 3, then the source-day table, committed.
5. Later days, results, figure, log entry, check 4.
6. Wasif checks the branch before any merge or push.

### Seen before writing this rule
All ridge and MLP results of the four monkeys (the effect held in all four with both). For the GRU: only its speed on random numbers.

### Details fixed together with the rule (also before any code)
- **"One common number" for the inputs:** the square root of the mean variance over the PCs, from the window bins of the training trials. For the target: `model.velocity_sd` of the training trials. History bins are scaled with the same numbers.
- **Weight penalty:** Adam's `weight_decay` = penalty / 200 on all weight matrices (GRU and output), 0 on biases. With half the mean squared error this is the same scale as scikit-learn's `alpha` at batch size 200.
- **Start values and shuffling:** PyTorch's default start values and one random generator, both set by the start number. Whole trials are shuffled in every pass; the last batch may be smaller. 32-bit numbers, one processor thread.
- **Fit to test** compares unrounded mean R² over the 5 blocks and 5 starts with the saved ridge value.
- **Does the memory matter:** for every window bin, the frozen GRU starts with empty memory 3 bins earlier. Reported: 1 − R² with the full-memory output as the reference, on the source day, averaged over starts.

## 2026-12-29 — GRU, checks 1 to 3: the new code gives the saved ridge and MLP numbers
**Step:** `feat/gru-decoder` (EXPLORATORY). Rule: the entry above (e0269a5). Code: f214bd0, committed before running.
**What I did:** Ran the frozen ridge decoder and the five saved MLP networks per monkey through the new code on all 36 final days (`--stage check`).
**Why:** any later difference must come from the GRU, not from the new code.
**What I found:** all 52 comparisons pass (tolerance 1e-9, largest difference 0e+00): D_s of means and offset for ridge and each MLP start, and the ridge source-day R². The test on made-up data that a later bin never changes an earlier GRU output also passes. 107 s, 4 workers, ≤ 455 MB each.
**Decision:** continue to the source day.
**Evidence:** `results/gru_decoder/checks/` (checks.csv, config.json); `tests/test_gru_decoder.py`.
**Thesis section affected:** Implementation (verification).
**Open questions:** none.

## 2026-12-29 — GRU, source day: all four monkeys are fit to test
**Step:** `feat/gru-decoder` (EXPLORATORY), rule section 4. **Committed before any later day was opened with the GRU.**
**What I did:** Tried the 20 settings with 5 starts in 5 time blocks of each source day (`--stage source`), chose one setting per monkey by the rule, trained once on the whole source day and froze the 5 networks.
**What I found:**

| Monkey | Penalty | Passes | R² GRU | R² MLP | R² ridge | Pass mark | Fit to test | Output that changes without older signal |
|---|---|---|---|---|---|---|---|---|
| Chewie | 1 | 320 (edge) | **0.903** | 0.834 | 0.715 | 0.665 | yes | 32% |
| Mihili | 1 | 320 (edge) | **0.850** | 0.756 | 0.647 | 0.597 | yes | 50% |
| Jango | 1 | 320 (edge) | **0.964** | 0.907 | 0.808 | 0.758 | yes | 55% |
| Spike | 1 | 160 | **0.918** | 0.852 | 0.736 | 0.686 | yes | 41% |

- The GRU decodes the source day better than ridge (+0.16 to +0.20 R²) and the MLP (+0.06 to +0.09) in all four monkeys.
- 320 passes is the edge of the list in three monkeys. As the rule says, the list is not extended; 160 passes scores almost the same (0.900, 0.847, 0.962).
- The GRU score is the best of 20 settings on the same blocks, so it is slightly optimistic. The margin above the pass mark (0.21 to 0.25) is much larger than that.
- The memory is really used: its output changes a lot when it may see only the last 4 bins. This number also contains the "clock" (time since the trial began), which is hidden at the same time, so it is not only about older brain signal.
**Decision:** continue to the later days with all four monkeys.
**Evidence:** `results/gru_decoder/source_day/` (source_day.csv, cv/, frozen networks, config.json); 43 min, 5 workers, ≤ 475 MB each.
**Thesis section affected:** Results (exploratory).
**Open questions:** none.

## 2026-12-29 — RESULT (exploratory): the layout effect also holds with a GRU
**Step:** `feat/gru-decoder`. Rule e0269a5, code f214bd0, entry check 3efff0c, all committed before this result.
**What I did:** Ran the frozen GRUs on the 36 final days with the same calibration subsets and updates as ridge and the MLP (`--stage later`). The GRUs were never retrained.
**Why:** to answer "does the finding survive a decoder that uses time?"
**What I found:** D_s = harm(spread-4) − harm(neighbouring-4), × V_S, below 0 = spread-out is safer.

| Update | Monkey | Days below 0 | GRU mean [95%] | MLP mean | Ridge mean | Label (GRU) |
|---|---|---|---|---|---|---|
| means (decides) | Chewie | 6/6 | **−0.513** [−0.575, −0.444] | −0.407 | −0.447 | HOLDS |
| means (decides) | Mihili | 10/10 | **−0.505** [−0.546, −0.462] | −0.413 | −0.347 | HOLDS |
| means (decides) | Jango | 12/12 | **−0.442** [−0.485, −0.400] | −0.423 | −0.367 | HOLDS |
| means (decides) | Spike | 8/8 | **−0.583** [−0.639, −0.528] | −0.472 | −0.405 | HOLDS |
| offset | Chewie | 6/6 | −0.129 [−0.174, −0.088] | −0.177 | −0.194 | HOLDS |
| offset | Mihili | 10/10 | −0.042 [−0.055, −0.031] | −0.053 | −0.049 | HOLDS |
| offset | Jango | 12/12 | −0.084 [−0.115, −0.058] | −0.143 | −0.147 | HOLDS |
| offset | Spike | 8/8 | −0.154 [−0.194, −0.117] | −0.152 | −0.158 | HOLDS |

**Overall answer by the rule: "The effect also holds with this GRU, in all four monkeys."** Each of the 5 starts alone gives the same label, everywhere.

![Layout effect, ridge, MLP and GRU](figures/gru_decoder.png)

**Descriptive (no pass or fail):**
- **Harm against no update, means:** neighbouring harms on **all 36 days** (+0.26 to +0.40 on average per monkey). Spread-out helps on average (−0.10 to −0.21), but it still harms on 6 of 36 days (Chewie 1/6, **Mihili 5/10**). So "safer" does not mean "always safe".
- **Harm against no update, offset:** spread-out is below 0 on all 36 days. Neighbouring is also below 0 on average (−0.11 to −0.23), above 0 on 5 of 36 days.
- **R² without update on later days, GRU / MLP / ridge:** Chewie 0.36 / 0.22 / 0.16, Mihili 0.50 / 0.20 / 0.31, Jango 0.67 / 0.50 / 0.32, Spike **0.30 / 0.39 / 0.36**. The GRU is best on the source day in every monkey, but on later days it is worst on average in Spike.
**What this does not show:** it is one small GRU, not deep learning in general. All days had been used before, so this is not confirmation. The GRU can use the time since the trial began as a clock, so its R² may look better than in real-time use. The means effect looks larger with the GRU and the offset effect smaller in two monkeys, but no test of these differences was planned. Which decoder is better is not claimed.
**Checks:** D_s of all 36 days recomputed with separate code (largest difference 2e-16). One day (Spike 10-18, no update) recomputed with a hand-written numpy GRU: largest difference 2e-8 (32-bit rounding). ruff clean, 300 tests pass, smoke test 6/6. Manifest 1110 → **1276 files**, the earlier 1110 lines and files unchanged; results and backup verified. (The first commit of this entry, 759655f, said this too early: the manifest script had skipped the new folder. Corrected in the next commit; the script now stops when it finds nothing to add.)
**Decision:** none on the thesis wording yet.
**Evidence:** this entry's commit; `src/irp/gru_decoder.py`, `tests/test_gru_decoder.py` (8 tests), `scripts/run_gru_decoder.py`; `results/gru_decoder/` (85 s for the later days, 5 workers, ≤ 461 MB each); `docs/figures/gru_decoder.png`.
**Thesis section affected:** Results / Discussion (exploratory; robustness of the layout effect to the decoder); Limitations.
**Open questions:** none for this step. Next in the roadmap: the drift check (stop or go), which needs its own rule first.

## 2026-12-29 — README, explainer 05 and thesis change log updated with the GRU check; merge approved
**Step:** documentation, `feat/gru-decoder` (no analysis; no result or FROZEN file changed)
**What I did:** Added section U9c, the viva answer and the proof links to `docs/explained/05_experiments.md`; added the GRU check to `README.md`; added row 35 to the thesis change log (kept outside this repo).
**Decision:** Wasif approved merging `feat/gru-decoder` into `main` and pushing it. Step 1 of the roadmap (neural network decoders) is finished.
**Evidence:** this entry's commit.
**Thesis section affected:** Results / Discussion (exploratory).
**Open questions:** the next roadmap step, the drift check, needs its own rule first.

## 2026-12-29 — RULE (before any code): is the drift pattern of earlier days similar on later days?
**Step:** `feat/drift-check` (EXPLORATORY). The text below is the rule as approved; only its status line, heading levels and picture path were changed.

**Status:** approved by Wasif on 29 December 2026, before any code or number for this check.
**Label:** EXPLORATORY. All four monkeys were already used. No frozen file, result or verdict changes.

![Do the 8 arrows look alike?](figures/drift_check_rule.png)

### In simple words
- The decoder is trained on day 0. On later days it makes new mistakes, because the signals have drifted.
- For each of the 8 reach directions, draw one **arrow**: how the decoder's average mistake changed since day 0. Eight arrows are the **drift pattern** of that day.
- Average the arrows of the earlier days. Do they look like the arrows of each later day?
- **Yes = GO:** the past may tell us which neighbouring block to choose. **No = STOP:** we report that and end the step.

**My guess before running:** I do not know. The directions-differ part of drift is small, so I would not be surprised by a STOP.

### The exact rule

#### 1. Days
"Earlier" is the development days already defined in the project. Mihili has none, so its first 4 later days are used.

| Monkey | Earlier days | Later days |
|---|---|---|
| Chewie | 5 (days 1 to 10) | 6 |
| Mihili | 4 (first four) | 6 |
| Jango | 4 (days 4 to 7) | 12 |
| Spike | 4 (days 1, 2, 54, 56) | 8 |

#### 2. The arrows
- Use the frozen ridge decoder of each monkey, with **no update**.
- Mistake of one trial = decoded movement minus real movement, averaged from movement start to 500 ms after it.
- Arrow for a direction = average mistake on that day minus average mistake on the source day.
- Source-day mistakes come from the usual 5 blocks, each decoded by a decoder that did not see it.
- Arrows are turned into the target frame with one fixed map from the source day.

#### 3. Remove what is the same in every direction
Before comparing, take out three things: a shift shared by all 8 directions, a shared shrink or stretch, and a shared turn.
They can look alike on every day without saying **which** directions drift differently. What is left is the part that differs between directions.

#### 4. Similarity
- One number per later day, from −1 (opposite) through 0 (unrelated) to 1 (same pattern): the correlation between the 16 numbers of the two patterns.
- **Fairness step:** both patterns subtract the source day. If they used the same source trials, the noise in those trials would make them look alike. So the source trials are split in two random halves, one for the earlier days and one for the later day. Then swap, repeat for 20 splits (seeds 0 to 19), and average.

#### 5. First: can we measure the pattern at all?
- Split one day's trials into two random halves and compare the two patterns, again with separate source halves (20 splits).
- **Measurable:** this same-day similarity is at least 0.5, both for the average of the later days and for the earlier-days pattern.
- If not, the monkey is **CANNOT TELL**. That means "too noisy", not "drift is different".
- This table is saved and committed before any earlier-against-later number is computed.

#### 6. Result per monkey
**SIMILAR** needs all three:

| Test | Needed |
|---|---|
| a. Most days agree | similarity above 0 on at least 80% of later days: Chewie 5 of 6, Mihili 5 of 6, Jango 10 of 12, Spike 7 of 8 |
| b. It is strong enough | average similarity at least 0.5 |
| c. It is about the right directions | the average is higher than with each of 7 wrong matches, where the earlier pattern is turned by 45°, 90°, ... 315° |

Anything else, in a measurable monkey, is **NOT SIMILAR**.

The 0.5 line is my choice. With two unrelated patterns, a similarity above 0.5 happens by luck about 4 times in 100 for one comparison (worked out for fully random arrows; smoother patterns can be luckier).

#### 7. Stop or go

| Result | Decision |
|---|---|
| SIMILAR in 3 or 4 monkeys | **GO** |
| 2 or more monkeys CANNOT TELL | **STOP, inconclusive** |
| anything else | **STOP, not similar in general** |

No second version of the rule after a STOP.

#### 8. Reported with no pass or fail
- The same similarity without section 3 (shift, shrink and turn left in).
- The same comparison on the neural activity itself, before the decoder.
- Similarity day by day against days since the source day.

#### 9. Checks. Stop if one fails
1. The new code gives the saved no-update error of every direction on all 49 days, within 1e-9.
2. On made-up data: equal patterns give 1, unrelated patterns give about 0 on average, and a pure shift, shrink or turn is removed.
3. The two source halves never share a trial.
4. All files in the results manifest are unchanged at the end.

### What is already known about these days
This is **not a blind prediction**. The days are in time order, but every one of them has been analysed before:
- Drift is much larger than noise in all four monkeys.
- Most repeatable drift is a shift shared by all directions: 87 to 94% in Chewie and Mihili, 76 to 88% in Spike's final days. The part that differs between directions is the small remainder.
- Preferred directions turned the same way on all 5 earlier Chewie days (about +7°) and on all 10 Mihili days (about −6°), but not clearly on Chewie's later days. This is one reason to remove the shared turn: part of the answer was already seen.
- A related check on the simple offset update failed its rule: the drift-related error explained harm well enough in only 3 of 5, 3 of 6 and 4 of 10 days.
- Spread-out beat neighbouring on all 49 days. Saved files also hold the harm of each neighbouring block. I have not looked at which block is best, and it plays no part in this rule.

I found no earlier comparison of these patterns between earlier and later days in the research log. A GO is therefore a reason to try the next step, not proof. Proof needs new data.

### Limits known now
- All arrows start from **one** source day. If that day was unusual, all later days differ from it in the same way and look similar. That is still useful for choosing directions, but it does not mean drift keeps moving one way.
- The arrows contain neural, recording and behaviour changes together.
- A STOP means this check gives no basis for a drift-based choice. It does not prove that no rule could ever work. For example, shared shift and shrink together might still favour one block, and this check leaves them out.
- Spike's target distance was 8 on the source day and 7 on most later days, so some of its pattern may come from the task.
- Later days are compared with the same earlier pattern, so they are not independent.

### If it is GO
I write a **separate** rule for you to approve: does past drift pick a neighbouring block with less harm than simple choices, such as a random block or the block that was best on past days? All four monkeys would be used, including any that was not similar.

### Order of work
1. Wasif approves this rule.
2. New branch `feat/drift-check` from `main`. The rule goes into the research log and is committed first.
3. Code and tests, checks 1 to 3, committed.
4. The "can we measure it" table, committed.
5. Earlier against later, figure, log entry, check 4.
6. Wasif checks the branch before any merge or push.

No new package and no training of new networks. One day is loaded at a time to keep memory low.

## 2026-12-29 — Drift check, first table: can the pattern be measured? (saved before any earlier-against-later number)
**Step:** `feat/drift-check` (EXPLORATORY). Rule 7ba031c, code ed2952d (committed before running).
**Check 1 passed:** the new code gives the saved no-update error of every direction on all 49 days (largest difference 1.8e-15). Checks 2 and 3 are tests in `tests/test_drift_pattern.py` (pass).
**What I found:** similarity of two halves of the same day (1 = same, 0 = unrelated; both columns must be at least 0.5):

| Monkey | Later days, average (lowest to highest) | Earlier-days pattern | Measurable? |
|---|---|---|---|
| Chewie | 0.888 (0.833 to 0.928) | 0.891 | yes |
| Mihili | 0.827 (0.697 to 0.895) | 0.798 | yes |
| Jango | 0.819 (0.698 to 0.905) | 0.788 | yes |
| Spike | 0.746 (0.386 to 0.895) | **0.475** | **no: CANNOT TELL** |

**Decision:** by the rule Spike is CANNOT TELL, although it misses the line by only 0.025. The line is not moved. GO is still possible, but only if Chewie, Mihili and Jango are all SIMILAR.
**Evidence:** `results/drift_pattern/` (check1.csv, measurable.csv, same_day_*.csv); this commit.
**Thesis section affected:** Results / Discussion (exploratory).
**Open questions:** —

## 2026-12-29 — RESULT (exploratory): STOP, the drift pattern of earlier days is not similar later in general
**Step:** `feat/drift-check` (EXPLORATORY). Rule 7ba031c, code ed2952d, "can we measure it" table bc246da; all committed before this result. No frozen file, result or verdict changed.
**What I found:** similarity of the earlier-days pattern with each later day (1 = same, 0 = unrelated):

| Monkey | Later days above 0 (needed) | Average (needed ≥ 0.5) | Best of 7 wrong matches (must be lower) | Same-day similarity, for scale | Label |
|---|---|---|---|---|---|
| Chewie | 6 of 6 (5) | **0.80** | 0.72 | 0.89 | SIMILAR |
| Mihili | 6 of 6 (5) | **0.77** | 0.54 | 0.83 | SIMILAR |
| Jango | 12 of 12 (10) | **0.32** | 0.56 | 0.82 | NOT SIMILAR |
| Spike | 8 of 8 (7) | 0.26 | 0.16 | 0.75 (earlier days 0.475) | CANNOT TELL |

**Decision by the rule: STOP, not similar in general** (2 of 4 SIMILAR, 3 needed). The follow-up, choosing a neighbouring block from past drift, is not run. There is no second version of the rule.

![Drift pattern, earlier against later](figures/drift_pattern.png)

**Plain language:** in Chewie and Mihili the "map of mistakes" of the first days comes back weeks later. In Jango it does not, although each of Jango's days can be measured well, so noise is not the reason. In Spike the earlier days are too noisy to say. A rule that chooses directions from past drift would therefore lack a basis that holds in most of our monkeys.

**Descriptive (no pass or fail):**
- **With shift, shrink and turn left in:** Chewie 0.79, Mihili 0.57, Jango **0.85**, Spike 0.24. So in Jango the part shared by all directions does come back; the part that differs between directions does not.
- **Neural activity before the decoder** (shared shift removed): 0.62, 0.47, 0.52, 0.62.
- **Similarity against days since the source day:** rank correlation −0.43, −0.09, +0.08, +0.14; no clear change with time.

**Limits:**
- Chewie passes test c narrowly (0.80 against 0.72): its pattern looks almost the same when turned by 180°.
- Every pattern starts from one source day. An unusual source day alone could make later days look alike, so SIMILAR does not show that drift moves steadily one way.
- Seen after the result: the two SIMILAR monkeys did the reaching task and the other two the wrist-force task. Monkey, task and recording days differ together, so the cause cannot be named.
- Spike missed the measurable line by 0.025. This did not decide the answer: its average (0.26) also fails test b, and Jango is NOT SIMILAR.
- STOP means no basis for this drift-based choice. It does not prove that no rule could work.

**Checks:** 1 to 4 of the rule pass. The similarities were recomputed with separate code and 200 other random splits: averages 0.80, 0.77, 0.33, 0.22; same labels. Spike moves most (one day by 0.07), as expected from its noise. ruff clean, 309 tests pass, smoke test 6/6. Manifest 1276 → **1342 files**, earlier entries unchanged; results and backup verified.
**Decision:** none beyond the rule. Suggested thesis wording: "The direction-specific drift pattern of early days recurred on later days in two of four monkeys, was not similar in one and could not be measured reliably in one, so choosing calibration directions from past drift was not pursued (exploratory)."
**Evidence:** this entry's commit; `src/irp/drift_pattern.py`, `tests/test_drift_pattern.py` (9 tests), `scripts/run_drift_pattern.py`; `results/drift_pattern/` (in the manifest and backup); `docs/figures/drift_pattern.png`.
**Thesis section affected:** Results / Discussion (exploratory; RQ4 future work).
**Open questions:** does the pattern come back in other monkeys? This needs new data.

## 2026-12-29 — README, explainer 05 and thesis change log updated with the drift check
**Step:** documentation, `feat/drift-check` (no analysis; no result or FROZEN file changed)
**What I did:** added section U9d, a viva answer and the proof links to `docs/explained/05_experiments.md`; added the drift check to `README.md`; added row 36 to the thesis change log (kept outside this repo).
**Decision:** Wasif approved merging `feat/drift-check` into `main` (29 December). Step 2 of the roadmap (drift check) is finished with STOP.
**Evidence:** this entry's commit.
**Thesis section affected:** Discussion / Future work (exploratory).
**Open questions:** —

## 2026-12-29 — RULE (before any code): can a small Cycle-GAN be trained with only 24 trials?
**Step:** `feat/cycle-gan-pilot` (EXPLORATORY PILOT, development days only). Roadmap step 3.

**Status:** written by Claude and committed before any code or run. Wasif asked for the pilot to start while out (29 December) and **had not read this rule before the run**. Wasif reads it afterwards. The full experiment on the final days is not part of this rule and needs Wasif's own approval.
**Label:** EXPLORATORY. All monkeys were already used. No frozen file, result or verdict changes.

### In simple words
- The decoder learned on day 0. On a later day the signals look different.
- A Cycle-GAN is a **translator**: it rewrites the new day's signals so they look like day-0 signals. The decoder itself does not change.
- It learns by a game. A **forger** (generator) translates; a **detective** (discriminator) tries to tell translated signals from real day-0 signals. "Cycle" means: translate there and back, and you must get the original again.

```
 new-day signals --> [forger] --> looks like day 0? --> frozen decoder --> movement
        ^                               |
        |                               v
   translate back <------------- [detective]: real day 0 or translated?
```

- The published method learned from about 90 trials. We have 24. So the first question is only: **does it train properly with so little data?**

**My guess before running:** I do not know. The paper reports useful results from 20 trials, but its trials covered all directions and its signals were smoothed; ours are not.

### 1. Data
- **Days:** all development days: Chewie 5, Jango 4, Spike 4 = **13 days**. Mihili has none. The script refuses final days.
- **Budget:** the largest, 6 trials per direction × 4 directions = 24 trials. The saved, frozen subsets are used: 4 spread-out (2 sets) and 4 neighbouring (8 sets), 3 trial draws each = 30 subsets per day.
- **Test trials:** the second half of the day, as always.
- **Signals:** what every other update in this project uses: square root of the spike counts in 50 ms bins, kept channels, movement-window bins. No smoothing, because the frozen decoder was trained without it.
- **Day-0 examples shown to the detective:** only the same directions as the calibration trials, equally often (as for the other updates).

### 2. The network (from the published code of Ma et al. 2023, repository `limblab/adversarial_BCI`)

| Part | Setting |
|---|---|
| 2 forgers | 2 hidden layers, as wide as the number of channels, ReLU (also at the output), dropout 0.2 |
| 2 detectives | 2 hidden layers of the same width, ReLU, dropout 0.2, one output |
| Losses | detective: squared error; cycle and identity: absolute error, weight 5 each |
| Optimiser | Adam; the detective learns 10 times faster than the forger |
| Order | forgers first, then detectives |
| Batch | half of the calibration points (240, Spike 216; the paper used 256), so 2 steps per epoch |
| Random starts | 3 per subset, averaged within a day; never counted as extra data |

Not copied: the paper picks the best epoch with labelled trials of the new day. That would use extra data that our other updates do not get.

### 3. How many epochs?
One epoch = the network sees all 24 trials once. The paper used 400 epochs, but with more trials per epoch, so more learning steps. Copying "400" gives us only 800 steps. More epochs also make memorising easier. So the number is chosen on a **practice test on day 0 only**, before any later day is used:
- Candidates: **200, 400, 800, 1600, 3200 epochs**, with forger learning rate **0.001 or 0.0001** (the two values that worked in the paper). 10 settings.
- **Practice test:** split each direction's day-0 trials in time into two halves. One half is "day 0" (the decoder is refitted on it). The other half becomes a **pretend new day** with made-up damage: 25% of the channels are swapped with each other, and each channel loses a random 0 to 50% of its spikes. 24 trials (6 for each of 4 directions) are used to learn, the rest to test. Then the halves change roles. Same 10 direction sets, 3 draws (each with its own damage), 1 start = 60 runs per monkey and learning rate.
- Damage check before any training: it must raise the error without update by at least 0.10 V_S in each of the three monkeys. If not, 50% of the channels are swapped, in all monkeys.
- **Choice:** the one setting, the same for all monkeys, with the lowest error in the **calibrated** directions (spread-out and neighbouring count equally, monkeys count equally). A tie goes to fewer epochs. The skipped directions are not looked at for this choice, so it cannot favour a layout.
- The chosen number is written down and committed, and is **not changed** after later days are seen.

### 4. Gate 1, on the practice test
Go on to the 13 days only if, with the chosen setting:
- the error in the calibrated directions is lower than without update in at least 2 of 3 monkeys, and
- at most 5% of the runs are broken.

Otherwise **STOP: it does not train properly with 24 trials, even when we made the damage ourselves.** (The same runs choose the setting and pass the gate, so this gate is a little generous.)

A run is **broken** if it gives numbers that are not finite, or if its decoded movement in the calibrated directions hardly changes any more (variance below 10% of the variance without update).

### 5. Gate 2, on the 13 development days

| Test | Needed for GO |
|---|---|
| a. Runs are not broken | at most 5% of all runs |
| b. It helps where it had data | error in the calibrated directions below no update on at least **10 of 13 days** (spread-out and neighbouring averaged) |
| c. Luck of the start is small | typical spread between the 3 starts of a day's layout difference at most **0.10 V_S** (square root of the mean variance over days) |

- **All three: GO**, meaning: worth writing a rule for the full experiment. **Anything else: STOP**, reported as it is; Cycle-GAN stays future work.
- Why 10 of 13: with a coin flip, 10 or more happens about 5 times in 100. I looked at saved results first: our main simple update ("means") also reaches 10 of 13.
- **GO does not depend on which layout wins.** Otherwise we would continue only when we like the answer.
- No second version of this rule after a STOP, and no other settings.

### 6. Reported with no pass or fail
- The layout difference per day: harm in skipped directions, spread-out minus neighbouring (below 0 = spread-out is safer). A pilot number on already-used days, not a finding.
- The same measures for the saved simple updates (means, offset) next to it.
- What the Cycle-GAN does when nothing is damaged (practice test without damage).
- Time and memory, and the time the full experiment would need.

### 7. Checks. Stop if one fails
1. No update, means and offset through the new script equal the saved development values within 1e-9.
2. Training many networks side by side gives the same result as training one alone (test on made-up data).
3. Calibration trials never overlap with test trials, in the practice test too.
4. All files in the results manifest are unchanged at the end.

### 8. Limits known now
- 24 trials without smoothing and with only 4 directions is a harder job than in the paper. A STOP says something about this setting, not about Cycle-GAN in general.
- The practice damage is made up. Real drift may be different.
- The development days have been analysed many times. This is a feasibility test, not proof.

### 9. How it runs
Laptop GPU, in a **separate** environment (`.venv-gpu`), so the project's own PyTorch, which made the GRU results, stays as it is. First a speed test on random numbers. Every finished day is saved, so a restart loses at most one day. Order: this rule, code and tests, practice test and chosen epochs, the 13 days, result; one commit each. No merge and no push.

## 2026-12-29 — Cycle-GAN pilot, practice test: 1600 epochs chosen and locked (saved before any later day)
**Step:** `feat/cycle-gan-pilot` (EXPLORATORY PILOT). Rule 5bc34e5, code 3af9665 (committed before running).
**Check 1 passed:** no update, means and offset equal the saved values on all 13 development days (largest difference 2.1e-14). Checks 2 and 3 are in `tests/test_cycle_gan.py` and in the script.
**Damage check passed:** 25% swapped channels plus lost spikes raise the error without update by 0.36 (Chewie), 0.44 (Jango) and 0.39 (Spike) V_S, so 25% is used.
**What I found (day 0 only, calibrated directions):** error change against no update, × V_S; below 0 = the Cycle-GAN helps. Average of the three monkeys:

| Epochs | Learning rate 0.001 | Learning rate 0.0001 |
|---|---|---|
| 200 | −0.087 | +0.340 (most runs broken) |
| 400 | −0.232 | +0.079 |
| 800 | −0.275 | −0.136 |
| **1600** | **−0.289** | −0.227 |
| 3200 | −0.283 | −0.252 |

With the chosen setting: Chewie −0.214, Jango −0.379, Spike −0.275; no broken runs.
**Decision by the rule:** learning rate **0.001, 1600 epochs**, for all monkeys, not changed from here on. **Gate 1 passed** (3 of 3 monkeys, 0% broken).
**Descriptive:** when nothing is damaged, the Cycle-GAN changes the error by +0.038 (Chewie), −0.011 (Jango) and +0.020 (Spike), so translating costs little by itself.
**Evidence:** `results/cycle_gan_pilot/practice/`; this commit.
**Thesis section affected:** none yet (pilot).
**Open questions:** does it also help on real later days? (next)

## 2026-12-29 — RESULT (exploratory pilot): GO, a small Cycle-GAN can be trained with 24 trials
**Step:** `feat/cycle-gan-pilot` (EXPLORATORY PILOT, 13 development days; no final day was loaded). Rule 5bc34e5, code 3af9665, 1600 epochs locked in 132ec73; all committed before this result. No frozen file, result or verdict changed.

| Test of the rule | Needed | Found | |
|---|---|---|---|
| a. Broken runs | at most 5% | **0%** of 1,170 | pass |
| b. Helps in the directions it learned from | at least 10 of 13 days | **13 of 13** | pass |
| c. Luck of the random start (spread of the layout difference) | at most 0.10 V_S | **0.025** | pass |

**Decision by the rule: GO.** This means only: it is worth writing a rule for the full experiment. Wasif has not yet approved the rule of this pilot or a full experiment.

![Cycle-GAN pilot](figures/cycle_gan_pilot.png)

**Plain language:** the translator learned its job from 24 trials. In the directions it practised, the decoder got better on every one of the 13 days. In the directions it never saw, the choice of the 4 practice directions mattered a lot.

**Descriptive (no pass or fail).** Mean over the 13 days, error change against no update, × V_S, below 0 = better:

| Update | Directions it learned from | Skipped, spread-out | Skipped, neighbouring | Spread-out minus neighbouring |
|---|---|---|---|---|
| Cycle-GAN | −0.354 | −0.275 | +0.105 | **−0.380** (13 of 13 days below 0) |
| means (saved) | −0.240 | −0.195 | +0.133 | −0.328 (13 of 13) |
| offset (saved) | −0.293 | −0.271 | −0.177 | −0.095 (13 of 13) |

- One day (Spike 08-23, very poor without update) pulls the means down. Without it the Cycle-GAN has −0.214, −0.133, +0.259 and −0.392.
- After 4 neighbouring directions, the skipped directions got **worse** on 11 of 13 days (+0.08 to +0.46). After 4 spread-out directions they got worse on 3 of 13 days, each time by less than 0.01.
- The simple offset update harms skipped directions less than the Cycle-GAN when the directions are neighbours.
- Time: 20 minutes for the 13 days on the laptop GPU, 0.34 GB of GPU memory. The same runs on all 36 final days would take about 1 hour, or about 4 hours with all four budgets.

**Limits:**
- Not a finding about the layout. These days were analysed many times, only the largest budget was run, and Mihili is not included (it has no development days).
- The Cycle-GAN sees unlabelled signals of chosen directions; it was tested with the frozen ridge decoder only.
- It differs from the paper: no smoothing, no choice of the best epoch with labelled new-day trials, and fewer trials.
- The practice test made its own damage. That the setting also worked on real days is the evidence that this was good enough.

**Checks:** 1 to 4 of the rule pass. All three numbers of every day were recomputed from the saved networks with separate numpy code (largest difference 3e-9). ruff clean, 315 tests pass, smoke test 6/6. Results folder added to the manifest and backup; earlier entries unchanged and verified.
**How to repeat:** `.venv-gpu` was made with the laptop's main Python 3.11 (PyTorch 2.6.0+cu126, access to its packages) plus a path file to `src/`. The project's `.venv` was not changed.
**Evidence:** this entry's commit; `src/irp/cycle_gan.py`, `tests/test_cycle_gan.py` (6 tests), `scripts/run_cycle_gan_pilot.py`; `results/cycle_gan_pilot/`; `docs/figures/cycle_gan_pilot.png`.
**Thesis section affected:** none until the full experiment is decided (Discussion / Future work otherwise).
**Open questions:** does Wasif want the full experiment on the final days? It needs its own rule and approval.

## 2026-12-29 — RULE (before any code): does the layout still matter with a Cycle-GAN?
**Step:** `feat/cycle-gan-full` (EXPLORATORY). The text below is the rule as approved; only its status line and heading levels were changed. Wasif also received the pilot's rule and result before approving this one.

**Status:** approved by Wasif on 29 December 2026, before any code for this step and before any Cycle-GAN had seen a final day.
**Label:** EXPLORATORY. All four monkeys were already used, so this cannot confirm anything new. No frozen file, result or verdict changes.

### In simple words
- Our finding so far: if you can practise only 4 directions, choose 4 **spread-out** ones. The skipped directions are then harmed less than with 4 **neighbouring** ones.
- This held with simple updates. A viva question could be: "Is it still true with a modern deep learning update?"
- The Cycle-GAN is such an update: a **translator** that rewrites the new day's signals so they look like day 0. The decoder does not change.

```
 new day:  brain signals --> [Cycle-GAN translator] --> frozen ridge decoder --> movement
                                     ^
                     learned from only 4 directions:
                     spread-out (N E S W)  or  neighbouring (N NE E SE)
```

**My guess before running:** it will hold. This is not a blind guess: in the pilot, spread-out was better on 13 of 13 development days.

### Question
When the update is a Cycle-GAN, does learning from 4 spread-out directions still harm the skipped directions less than learning from 4 neighbouring ones?

### The exact rule

#### 1. What stays the same as in the main studies
- The **36 final days**: Chewie 6, Mihili 10, Jango 12, Spike 8. Same source days, test halves and channels.
- The frozen ridge decoder.
- The saved calibration subsets: 8 neighbouring and 2 spread-out sets, **1, 2, 4 and 6 trials per direction** (4, 8, 16 and 24 trials), 3 draws = 120 subsets per day.
- Harm = error after the update minus error without update, divided by the frozen V_S. Every skipped direction counts equally.

#### 2. The Cycle-GAN: exactly the one from the pilot
- Same network, losses and signals. **1600 epochs, learning rate 0.001**, for every monkey and every budget. Nothing is tuned again.
- With fewer trials, the batch gets smaller (always half of the points), so every budget gets the same number of learning steps (3,200).
- **3 random starts** per subset. The layout difference is worked out for each start, then averaged within a day. Starts are not extra data: the day is the unit.

#### 3. Is it good enough? Decided on day 0 only, before any final day
The pilot never tried Mihili or the smaller budgets. So the pilot's practice test on day 0 (made-up damage, known answer) is run for **all four monkeys and all four budgets**, with the locked setting. Nothing is chosen here.
- **Fit to test:** averaged over the four budgets, the error in the directions it learned from is lower than without update, and at most 5% of the runs are broken (same meaning as in the pilot).
- If not, that monkey is **INCONCLUSIVE** and its final days are not run.
- This table is saved and committed before any final day is opened.

#### 4. Result per monkey
D_s = harm(4 spread-out) − harm(4 neighbouring), for each day, over all four budgets. Below 0 means spread-out is safer.

| Label | Rule |
|---|---|
| **HOLDS** | D_s below 0 on at least 80% of days (Chewie 5 of 6, Mihili 8 of 10, Jango 10 of 12, Spike 7 of 8) **and** the 95% interval of the mean is fully below 0 |
| **REVERSED** | D_s above 0 on at least 80% of days **and** the interval is fully above 0 |
| **NOT SHOWN** | anything else |
| **INCONCLUSIVE** | not fit to test (section 3), or more than 5% broken runs on its final days |

Interval: 10,000 resamples of days, seed 2026, as before. A broken run stays in the average; only a run whose numbers are not finite is left out, and it is counted and reported.

#### 5. Overall answer

| Monkeys that HOLD | Answer |
|---|---|
| 4 | "The effect also holds with this Cycle-GAN, in all four monkeys" |
| 3 | "It holds in three of four", and the exception is named |
| 2 or fewer | "Not shown in general with this Cycle-GAN" |

If 2 or more monkeys are INCONCLUSIVE, the overall answer is INCONCLUSIVE. There is no second version of this rule after the result.

#### 6. Reported with no pass or fail
- Harm of each layout against no update. "Spread-out is safer than neighbouring" is not the same as "updating helps".
- The change in the directions it learned from.
- The same numbers for the saved simple updates (means, offset), day by day.
- D_s for each budget on its own, and how many of the 3 starts would give the same label alone.
- No claim about which update is best.

#### 7. Checks. Stop if one fails
1. The means and offset updates through the new script give the saved D_s of all 36 days, within 1e-9.
2. One pilot day (Chewie day 1), trained again through the new script, gives the pilot's numbers within 0.01 V_S.
3. Calibration trials never overlap with test trials.
4. All files in the results manifest are unchanged at the end.

### Limits known now
- One Cycle-GAN with one setting, not "deep learning" in general.
- 1600 epochs was chosen with 24 trials. It may be too many or too few for 4 trials.
- It differs from the paper: no smoothing, no choice of the best epoch with labelled new-day trials, and fewer trials.
- All final days were already analysed with the other updates and decoders, so they are not fresh evidence.
- Only the ridge decoder is used, not the MLP or GRU.

### Time and computer
- Your GPU, in the separate environment from the pilot. No new package.
- Practice test: about 30 minutes. Final days: about 4 hours. Estimated from the pilot (1.5 minutes per day and budget).
- Laptop plugged in and lid open. Every finished day and budget is saved, so a restart loses about 2 minutes.
- Disk: about 0.5 GB for the trained networks.

### Order of work
1. Wasif approves this rule.
2. New branch `feat/cycle-gan-full`, starting from the pilot branch. The rule goes into the research log and is committed first.
3. Script and checks 1 to 3, committed.
4. Practice table, committed.
5. Final days, result, picture, log entry, check 4, committed.
6. Wasif checks the branch before any merge or push.

### Seen before writing this rule
All results of the pilot, and all earlier results of the final days with ridge, MLP and GRU. For the Cycle-GAN on final days: nothing.

## 2026-12-29 — Cycle-GAN, checks and practice test: all four monkeys are fit to test
**Step:** `feat/cycle-gan-full` (EXPLORATORY). Rule ca6d704. **Committed before any final day was opened with the Cycle-GAN.**
**Checks 1 to 3 pass:** means and offset through the new script give the saved D_s of all 36 final days (largest difference 9e-16); the pilot day trained again gives the same numbers (difference below 1e-15); no calibration trial is a test trial.
**What I found (day 0 only, made-up damage, locked setting):** error change in the directions it learned from, against no update, × V_S; below 0 = it helps:

| Monkey | 1 trial per direction | 2 | 4 | 6 | Mean | Broken runs | Fit to test |
|---|---|---|---|---|---|---|---|
| Chewie | −0.180 | −0.198 | −0.211 | −0.208 | **−0.199** | 0% | yes |
| Mihili | −0.640 | −0.657 | −0.652 | −0.657 | **−0.652** | 0% | yes |
| Jango | −0.361 | −0.375 | −0.381 | −0.378 | **−0.374** | 0% | yes |
| Spike | −0.231 | −0.263 | −0.275 | −0.268 | **−0.259** | 0% | yes |

**Plain language:** on the practice test even 4 trials were enough to learn most of the repair. This damage was made up, so real days may be harder.
**Decision by the rule:** run the final days of all four monkeys.
**Evidence:** `results/cycle_gan/checks/`, `results/cycle_gan/practice/`; this commit.
**Thesis section affected:** Implementation (verification).
**Open questions:** none.

## 2026-12-29 — RESULT (exploratory): the layout effect also holds with this Cycle-GAN, in all four monkeys
**Step:** `feat/cycle-gan-full` (EXPLORATORY). Rule ca6d704 (approved by Wasif), practice table 64fc333; both committed before any final day was opened with the Cycle-GAN. No frozen file, result or verdict changed.
**What I found:** D_s = harm(4 spread-out) − harm(4 neighbouring), × V_S, all four budgets; below 0 = spread-out is safer:

| Monkey | Days below 0 (needed) | Mean D_s | 95% interval | Same label from each start alone | Broken runs | Label |
|---|---|---|---|---|---|---|
| Chewie | 6 of 6 (5) | **−0.483** | −0.533 to −0.432 | 3 of 3 | 0% | HOLDS |
| Mihili | 10 of 10 (8) | **−0.276** | −0.295 to −0.256 | 3 of 3 | 0% | HOLDS |
| Jango | 12 of 12 (10) | **−0.522** | −0.550 to −0.497 | 3 of 3 | 0% | HOLDS |
| Spike | 8 of 8 (7) | **−0.314** | −0.344 to −0.285 | 3 of 3 | 0% | HOLDS |

**Overall answer by the rule: "The effect also holds with this Cycle-GAN, in all four monkeys."**

![Layout effect with a Cycle-GAN](figures/cycle_gan.png)

**Plain language:** even a deep learning translator is only as good as the directions it has seen. After learning from 4 neighbouring directions, it often made the skipped directions worse than doing nothing. After learning from 4 spread-out directions, it usually made them better.

**Descriptive (no pass or fail).** Mean over days, error change against no update, × V_S, below 0 = better:

| Monkey | Directions it learned from | Skipped, spread-out | Skipped, neighbouring |
|---|---|---|---|
| Chewie | −0.347 | −0.268 | +0.215 |
| Mihili | −0.194 | −0.143 | +0.133 |
| Jango | −0.381 | −0.276 | +0.246 |
| Spike | −0.116 | −0.038 | +0.276 |

- **It helped where it had data** on 36 of 36 days.
- **Skipped directions got worse** on 29 of 36 days after neighbouring directions, and on 6 of 36 days after spread-out ones (by at most 0.08). So spread-out is safer, not perfectly safe.
- **Budget hardly matters for the difference:** D_s is almost the same with 1, 2, 4 or 6 trials per direction (Chewie −0.50 to −0.46, Mihili −0.28 to −0.27, Jango −0.54 to −0.51, Spike −0.33 to −0.30), and below 0 on all 36 days for each budget. In this test, more trials of the same 4 directions did not replace missing directions.
- **Next to the simple updates:** mean D_s over the 36 days is −0.401 for the Cycle-GAN, −0.383 for means and −0.130 for offset. With neighbouring directions the offset update harms skipped directions least (−0.070, against +0.216 for the Cycle-GAN). No claim about which update is best.

**Limits:**
- Not a new confirmation. All 36 days were already used with other updates and decoders, and the pilot had shown the same pattern before.
- One Cycle-GAN with one setting. It has no smoothing, does not choose its best epoch with labelled trials, and sees fewer trials than in Ma et al. (2023). It is not "deep learning in general".
- Only with the ridge decoder.
- The interval describes these days of these four monkeys, not other monkeys.

**Checks:** 1 to 4 of the rule pass. Harm, D_s and the change in learned directions of all 36 days were recomputed from the 144 saved network files with separate numpy code (largest difference 1.2e-9). ruff clean, 315 tests pass, smoke test 6/6. Manifest 1411 → **1781 files**, earlier entries unchanged; results and backup verified. The final days took 2 h 38 min on the laptop GPU.
**Decision:** none beyond the rule. Suggested thesis wording: "The advantage of spread-out over neighbouring calibration directions was also present when the update was a Cycle-GAN (all 36 days, four monkeys; exploratory)."
**Evidence:** this entry's commit; `scripts/run_cycle_gan.py`, `src/irp/cycle_gan.py`; `results/cycle_gan/` (in the manifest and backup); `docs/figures/cycle_gan.png`.
**Thesis section affected:** Results / Discussion (exploratory). FROZEN.md §11 calls Cycle-GAN future work for the frozen studies; that file stays as it is, and this later exploratory test is reported separately.
**Open questions:** README, explainer 05 and the thesis change log do not mention the Cycle-GAN yet; to do after Wasif has checked the branch.

## 2026-12-29 — README, explainer 05 and thesis change log updated with the Cycle-GAN; merge approved
**Step:** documentation, `feat/cycle-gan-full` (no analysis; no result or FROZEN file changed)
**What I did:** added section U9e, two viva answers and the proof links to `docs/explained/05_experiments.md`; added the Cycle-GAN and the GPU environment to `README.md`; added row 37 to the thesis change log (kept outside this repo).
**Decision:** Wasif approved merging `feat/cycle-gan-full` (it contains `feat/cycle-gan-pilot`) into `main` and pushing it (29 December). Step 3 of the roadmap (Cycle-GAN) is finished, and with it the whole roadmap.
**Evidence:** this entry's commit.
**Thesis section affected:** Results / Discussion (exploratory).
**Open questions:** —
