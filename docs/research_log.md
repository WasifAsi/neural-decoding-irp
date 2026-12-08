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
**Thesis section affected:** see `Neural_Movement_Decoding\Claude outputs\Thesis_Change_Log.md`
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
