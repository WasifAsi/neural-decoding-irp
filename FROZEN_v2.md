# FROZEN_v2.md — Study 2 (Jango ISO 2015): frozen settings and tests for the final sessions

> **STATUS: FROZEN (2026-12-21).** Approved by Wasif on 2026-12-21. This commit is tagged `study2-frozen`; it also
> unlocks the Jango final sessions (`irp.sessions.check_not_final` allows them only while this line says FROZEN).
> Nothing in this file is edited afterwards; changes after the final run follow §14 only. The open points of the
> draft were decided by Wasif on 2026-12-21 (§12). Before this commit no final Jango neural data, decoder output, harm
> or score had been read or computed; behaviour-only trial metadata was read for the audit and for drawing subsets,
> as CLAUDE.md allows.

Every value below was chosen on the Jango source day (2015-08-01) and the 4 development sessions only, or copied
unchanged from Study 1's `FROZEN.md` (frozen 2026-12-20, tag `gate-B`). Each item gives the commit where its rule was
written (and, where different, where it was applied). Numbers are copied from `docs/research_log.md`.

**Where the hypotheses came from, stated openly:** H1–H3 (layout) and H4 (U) were formed **after** seeing Study 1's
exploratory analyses (E2–E4; for means, spread4 had lower harm than adjacent4 in 5/5, 6/6 and 10/10 sessions) and the
Jango development pilot (trial-weighted, spread4 lower in 4/4). They are tested on 12 Jango final sessions that no
analysis has touched. The **direction-balanced** D_s of H1–H3 has **not** been computed on Jango development data.

---

## 1. Development pilot ("harm measurable", the Gate B criteria) — rule and result

The rule was copied unchanged from FROZEN.md §1. It was fixed in `scripts/run_jango_pilot.py` (commit b619669) **before
it was run**, using ⌈0.8 × 4⌉ = 4 of 4 sessions. Pilot results: research log, "Study 2, phase 2 … development pilot
(results)" (d10f10d).

| Session | Days | No-adapt test R² | means mean harm (× V_S) | share harmful |
|---|---|---|---|---|
| 08-05 | 4 | 0.643 | +0.400 | 95% |
| 08-06 | 5 | 0.295 | +0.038 | 57% |
| 08-07 | 6 | 0.344 | +0.172 | 73% |
| 08-08 | 7 | 0.664 | +0.373 | 99% |
| **all** | | | **+0.246** | **81.2%** |

The three criteria:
1. 81.2% > 50% ✓
2. 4/4 sessions > 0 ✓
3. Session-level mean +0.246, bootstrap 95% CI [+0.105, +0.387] ✓

**Harm measurable: YES.** Descriptive (pooled 2- and 4-direction): offset −0.143 / 28%, mmd −0.095 / 37%,
fa −0.151 / 28%. spread4 vs adjacent4 (trial-weighted): spread4 lower in 4/4 sessions for every adapter.

## 2. Data and sessions

| Choice | Value | Commit |
|---|---|---|
| Data | `Jango_ISO_2015`, 20 xds `.mat` files (MATLAB v7.3, h5py), isometric wrist task, 8 outer targets at radius 10 | audit 518c108 |
| Data checks and roles rule | Written before any file was loaded: file loads; labels readable; 8 outer directions; channels present; ≥ 12 successful trials per direction in each chronological half. Roles by date among passing sessions. | rule 0bee8e0 |
| Passing sessions | 17 of 20. Failed: 07-30 (min 8), 07-31 (11), 08-31 (10) | 518c108 |
| **Session roles** | **source 2015-08-01**; **development** 08-05, 08-06, 08-07, 08-08; **final (12)** 08-09, 08-20, 08-24, 08-25, 08-26, 08-27, 08-28, 09-05, 09-06, 09-08, 10-29, 11-02 (days since source 8, 19, 23–27, 35, 36, 38, 89, 93) | `src/irp/sessions.py` (518c108) |
| Labels | `tgtDir` (degrees; 0° = right, counter-clockwise) → direction `round(deg / 45) mod 8`. Targets more than 1° off the 45° grid are dropped (1 trial, 08-20). No `tgtID` in these files. | 518c108, e8b0888 |
| Successful trials | result `'R'`. Rewarded trials with no go cue are dropped (2 in roled sessions: 08-08, 08-27) | decisions 051b655 (3), e8b0888 |
| Endpoint-vs-label check | Hold-period cursor endpoint (mean in [end − 0.5 s, end − 0.1 s] minus the position at the go cue), mapped with the fitted 2 × 2 map; more than 33.75° from the label → dropped (the 4 trials of the audit: 08-01, 08-25, 08-28, 09-05) | 051b655 (3), e8b0888 |
| Movement onset | Study 1 rule (CLAUDE.md decision 6) applied to **cursor speed** (`curs_v`): peak in [go, go + 1 s]; onset = last time before the peak below 20% of it; valid if the peak is ≥ 30% of the session median and onset − go is 100–700 ms | 051b655 (2), e8b0888 |
| Window | onset − 300 → + 700 ms (20 bins of 50 ms) + 3 past-only history bins. Windows outside [trial start, trial end] are dropped and counted (08-07: 1, 08-27: 1) | 051b655 (2), e8b0888 |
| **Decoder target** | 2-D `force` minus the trial's centre-hold baseline = mean force in **[go − 200 ms, go)**, averaged per 50 ms window bin. Stored JR3 units. | 051b655 (1); baseline window accepted fc94198 |
| Channels | the **85 electrodes common to all 17 passing sessions** (matched by name, `jango.common_channels`) | 051b655 (4), e8b0888 |
| EMG | ignored | 051b655 |
| Kept trials | 204–226 per session, ≥ 25 per direction (`results/jango_pilot/selection.csv`) | b619669 run |
| Loader | `irp.jango.select_trials` (behaviour only) and `irp.jango.load_session`, reached only through `irp.model.load` (final-session guard first). The shared `data.window_bounds` / `cut_and_bin` / `bin_layout` give byte-identical Study 1 output (Chewie 09-28 hash 8b2ff7e7…). | e8b0888 |

## 3. Calibration subsets

- `results/jango_calib_subsets/subsets.csv`, **SHA-256 `dfaa6dd03d213ed578a1c8cbd2ab88fda30cdd91a61d30cd509104d9a4b646c1`**,
  4,416 rows: 16 target sessions × 276 (development 1,104; final 3,312). Drawn once by
  `scripts/make_calib_subsets.py --monkey Jango` at code commit e8b0888, using behaviour-only trial selection.
  Read only with `irp.calib.load_subsets`, which checks the SHA. Never regenerated.
- The same grid and layouts as Study 1 (CLAUDE.md decision 7): r ∈ {1, 2, 4, 6} per direction × 23 direction sets
  (adjacent2 8, opposite2 4, adjacent4 8, spread4 2, all8 1) × seeds 0–2. Calibration pool = the first ⌊n/2⌋ kept
  trials; test block = the rest. Same seed scheme (seed key = session name).

## 4. Decoder (`model.py`) — Study 1's frozen hyperparameters, no re-tuning

- Copied from FROZEN.md §4: √counts; drop channels whose mean window rate is < **1.0 Hz** on the source day;
  standardise **center**; PCA **k = 40** (or all kept channels if fewer, FROZEN.md §12 (4)); lags **0–3**;
  ridge **α = 100** with intercept. Fitted once on 2015-08-01 and never refitted. Decision 051b655 (5).
- Jango source day: 215 trials; 85 → **67 channels kept**; **k = 40**; target SD **329.33** (force units).
- **Source CV R² 0.808 ± 0.005** (5 chronological folds, single frozen setting). This is a check only, not used for tuning
  (`results/jango_pilot/source.json`, b619669 run).

## 5. Adapters (`adapters.py`)

| Adapter | Role in Study 2 | Settings (frozen; constants recomputed on the Jango source day) |
|---|---|---|
| **means** | **primary** (H1, H4) | closed form A0 in the top **16** PCs, λ0′ = 0.01 × mean source signal power → **0.0048008** (Jango) |
| **offset** | secondary (H2, H3) | per kept channel, composition-matched calibration mean − source mean |
| **fa** | secondary (H2) | **k = 4** factors (fixed number, from Study 1). Stable set **B = round(0.6 × kept channels) = 40** of 67 (`adapters.STABLE_FRAC`; frozen by Wasif, 2026-12-21, §12 (3)). Ψ floor 0.01 × source variance; ≤ 20 Procrustes iterations |
| mmd | descriptive only | 16 × 16 A, RBF bandwidths {0.5, 1, 2} × median source distance (recomputed), 100 source points per calibrated direction (seed 0), L-BFGS-B ≤ 200 iterations, **λ0 = 1e-3** (fixed) |

All adapters are fitted only on the frozen calibration trials (`calibration_trials` refuses test-half trials).
The fits use `run_score_real.session_job`, unchanged (b619669 passes the Jango subsets folder; its default is unchanged).

## 6. Harm, scores and constants (`score.py`)

- **Harm** (per fit; FROZEN.md §6, rule aa18cec): on the test half, window bins, MSE = mean over bins of ‖v − v̂‖²;
  harm = (MSE_O(adapter) − MSE_O(none)) / V_S over the omitted directions' trials.
- **Per-direction harm** (used by H1–H3): h_k = (MSE_k(adapter) − MSE_k(none)) / V_S over the test trials of
  direction k. Computed as in `scripts/run_exploratory2_compute.py` (24028b9), which reproduced the trial-weighted
  harm exactly (max difference 7.2e-16).
- **Constants recomputed by the frozen rules on 2015-08-01:**

| Constant | Jango value |
|---|---|
| V_S (mean ‖v‖² over source window bins) | **220,514.06** (force units²) |
| σ̂²_src | 0.29409 |
| τ = σ̂² / 20 | **0.014705** |
| λ0′ (means) | 0.0048008 |
| target SD (for E in RQ3) | 329.33 |
| ε, ε_w | relative, as FROZEN.md §6 |

- **R**, **R_MA** and **U**: definitions as in FROZEN.md §6 and §7 (U = R with H_C = I).

## 7. Tests for the final sessions

All tests use the **12 final sessions**, each against the source day 2015-08-01. Development sessions are never
pooled with final ones. Session-count thresholds are ⌈0.8 n⌉ of the sessions actually analysed: **10 of 12**; 8 of
10 without 10-29 / 11-02. Fits are the frozen subsets of §3.

### H1 — PRIMARY (means adapter, spread4 vs adjacent4)

- **Fits:** all `means` fits of the 4-direction cells. spread4: 2 rotations × 4 r × 3 seeds = 24 per session.
  adjacent4: 8 rotations × 4 r × 3 seeds = 96 per session.
- **Direction-balanced family harm**, per session and family F:
  - for each physical direction k (0–7), take the mean of h_k over the fits of F in which k is omitted;
  - the family harm H_F is the mean of those 8 values, each direction weighted equally.

  Every direction is omitted in at least one fit of each family: spread4 in 1 of 2 rotations, adjacent4 in 4 of 8.
  This is the definition of `run_exploratory2.py` lines 110–121 (24028b9).
- **D_s = H_spread4 − H_adjacent4** (× V_S).
- **PASS** if both hold:
  1. D_s < 0 in **≥ 10 of 12** sessions;
  2. the session-level bootstrap 95% CI of mean D_s lies **entirely below 0**. Bootstrap: 10,000 resamples of
     sessions with replacement, mean of D_s, percentile interval, seed 2026.

### Secondary tests (each judged alone; all reported)

- **H2-offset** and **H2-fa:** H1's test, unchanged, for the offset and fa adapters.
- **H3 (offset, opposite2 vs adjacent2):**
  - D_s = H_opposite2 − H_adjacent2, direction-balanced as in H1.
  - Fits: opposite2 has 4 rotations × 4 r × 3 seeds = 48 per session; each direction is omitted in 3 of 4 rotations.
    adjacent2 has 8 × 4 × 3 = 96; each direction is omitted in 6 of 8.
  - PASS: D_s < 0 in ≥ 10 of 12 **and** bootstrap CI (10,000, seed 2026) entirely below 0.
- **H4 (scores for means):** over all 2- and 4-direction `means` fits (12 × 264 = 3,168); harmful = harm > 0 (trial-weighted, §6).
  - **H4a, R_MA:** pooled AUROC **≥ 0.7** **and** lower end of the session-level bootstrap 95% CI **> 0.5**. Bootstrap:
    2,000 resamples of sessions, all fits of a drawn session pooled, percentile, seed 2026, as FROZEN.md §7 claim 2a.
  - **H4b, U:** AUROC of U computed **within each session** over its 264 fits; PASS if the **median over sessions
    ≥ 0.7**. A session where every fit, or none, is harmful has no AUROC. It is left out of the median and reported.
    **If fewer than 6 sessions have an AUROC, H4b is "not testable"** (reported as such, neither PASS nor FAIL).
    In the sensitivity analyses, the same rule applies to the sessions analysed.
- **H5 (Plan A replication).** Rules 82c6145 (drift size) and b4a58dc (drift models), with Study 1's code. Settings:
  - the 85 channels;
  - onset → +500 ms main window;
  - tuning cut-off R² ≥ 0.10;
  - behaviour (reaction time, duration, peak speed, path) from the **cursor**.

  Each verdict below **replicates** if Jango reaches the same verdict as Study 1's development data under ≥ 10 of 12.
  Each verdict is reported as PASS (replicates) or FAIL.

| H5 item | Verdict to replicate (Study 1 development) |
|---|---|
| H5.1–3 Drift size V1, drift exceeds noise, for (a) population, (b) per-electrode, (c) \|ΔPD\| | YES |
| H5.4–6 Drift size V2, behaviour explains drift, for (a), (b), (c) | NO |
| H5.7 Drift models V1, M2 beats M1 and M0 | YES |
| H5.8 Drift models V2, M3 adds little | YES |
| H5.9 Drift models V3, gain vs rotation | mostly gain |

  Drift size V3 (timing), the pure-gain slope, variance shares and growth with days are descriptive.

### RQ3 restriction — descriptive only

- Same methods, grids and outcome measures as FROZEN.md §7–8, with no pass/fail.
- Values transfer relative to Jango's own ridge, by the Mihili formulas (FROZEN.md §8):

| Setting | Jango value |
|---|---|
| fixed λ0 = λ0′ × 10⁶ | **4,800.8** |
| selective γ = (λ0′ / 0.030) × 10^3.5 | **506.05** |
| support-only γ = (λ0′ / 0.145) × 10^3.5 | **104.70** |
| sensitivity-only γ = (λ0′ / 0.918) × 10^3.5 | **16.538** |
| ρ (unitless) | **0.0178** |

- E = per-direction RMSE / source target SD (329.33).
- The trade-off curves, γ → ∞ limits and results by layout and r are also descriptive.

### Descriptive (no verdict)

- No-adaptation and adapter test-half R².
- Harm and deterioration frequency per adapter, by layout and r.
- R / R_MA for offset, fa and mmd, labelled not validated.
- mmd in every layout.
- All results **by days since source** (8–93 days): descriptive only (decision fc94198).

### Multiple tests

There is **1 primary test (H1)** and these secondary tests, each judged at its own threshold with no multiplicity
correction:
- H2-offset, H2-fa;
- H3;
- H4a, H4b;
- H5.1–H5.9.

That makes **15 secondary tests** and **16 tests in total**. **All are reported together, whatever the outcome**, in
one table with estimate, interval and PASS/FAIL. None is dropped or reported alone. Study 1's 10 confirmatory tests
are not re-tested.

## 8. Final analyses to run (after FROZEN_v2)

Order: §13 checks → §9 flag → Plan A (H5) → Plan B (H1–H4, RQ3 descriptive). Every script is the Study 1 or Jango
development one, unchanged except the session list. Final outputs go to `results/final/Jango/<analysis>/` and
figures to `docs/figures/final_jango_*.png`. The memory-safe runner is used (spawn pool, 1 BLAS thread per worker).
D_s for H1–H3 is computed by `irp.layout_test` and `scripts/run_jango_ds.py` (per-direction MSE as in 24028b9).
Before the freeze, the code was dry-run on the 4 **development** sessions, only to check that it works (§12 (5); numbers in
the research log). No rule was changed because of those numbers. The final run uses `--role final`.

## 9. Sensitivity analyses (pre-registered)

1. **Without 10-29 and 11-02** (`IsoCO` files; decision fc94198): every test repeated on the other 10 final sessions,
   with session counts of ≥ 8 of 10.
2. **Without flagged sessions:**
   - A final session is flagged if Study 1's within-day test (rule bc7a9c7, FROZEN.md §9) marks it **"stale"**:
     kept fraction at block 4 < 0.5 with oracle gain ≥ 0.02. Offset adapter, 4 contiguous blocks, R² on the force target.
   - The flag is computed after freezing and before any harm result.
   - Every test is repeated without flagged sessions, with ⌈0.8 n⌉ of those left.
   - If none is flagged: "none flagged".

The primary verdicts are always those on all analysed final sessions. Sensitivity results are reported next to them
and never replace them. There is no low-R² rule for development days (decision fc94198).

## 10. Locking

- `irp.sessions.check_not_final` refuses Jango final sessions until this file's status line starts with
  "> **STATUS: FROZEN**". Tests: `tests/test_sessions.py::test_jango_final_unlocked_by_frozen_v2`,
  `test_jango_final_locked_until_frozen_v2`; `tests/test_jango.py::test_model_load_refuses_jango_final_before_reading`.
- Freezing is a separate commit on Wasif's approval, tagged `study2-frozen` (the name Wasif gave on approval). Study 1's FROZEN.md is unaffected.

## 11. Not in Study 2

- Cycle-GAN (future work, FROZEN.md §11).
- RQ4 planner.
- Re-tests of Study 1 claims.
- EMG.

## 12. Decisions on the open points (Wasif, 2026-12-21)

The draft (0189135) listed 5 open points. They were decided before any final Jango neural data was read, and are
written into the sections above:

1. **H4a and H4b are two separate tests**, each judged alone. → §7.
2. **H5 replication** = Jango reaches the same verdict as Study 1's development data under ≥ 10 of 12 sessions, for
   each of the 9 items of §7. There is no overall H5 verdict. → §7.
3. **FA stable set for Jango:** B = round(0.6 × kept channels) = **40**, frozen. → §5.
   Study 1's mismatch (FROZEN.md §10 says "B = 32" for Mihili; the code used B = 23) is logged as an implementation
   error under FROZEN.md §14. Mihili's FA (descriptive only) will be re-run with B = 32 later, on a separate branch,
   keeping both outputs. No Study 1 verdict changes.
4. **Per-session AUROC undefined** (one class only): the session is left out of the H4b median and reported. If fewer
   than 6 sessions have an AUROC, H4b is "not testable". → §7.
5. **Dry run of D_s on the 4 development sessions**, to check the code works. Numbers are reported; no rule is changed
   because of them unless the code itself is wrong (then the error is logged). → §8; results in the research log.

## 13. Session exclusion rule (copied from FROZEN.md §13, adapted to Jango)

A final session is excluded **only if a data check fails before any outcome is computed**. The checks run first and
are logged before any decoder prediction, harm, score or restriction outcome of that session exists:
1. **Loader:** `irp.jango.load_session` raises, or the endpoint-vs-label fit has R² ≤ 0.5 (decision 3; audit range
   0.955–0.990).
2. **Channels:** any of the 85 common electrodes is missing.
3. **Calibration pool:** any direction has fewer than 6 calibration-pool trials (r = 6).
4. **Frozen subsets match the loaded session:** every subset's `trial_pos` is in the calibration half and its
   `trial_id` matches the loaded trial.
5. **Rate re-check:** the mean firing rate per channel is recomputed from the binned spikes and compared with
   `results/jango_audit/channel_rates.csv`. A difference is logged and investigated. It is not an exclusion criterion
   by itself.

**No session is excluded, re-included or down-weighted because of its results.** The session counts then apply to the
sessions analysed (⌈0.8 n⌉).

## 14. Bug-fix policy after the final run (copied from FROZEN.md §14)

After the final run, **only implementation errors** may be fixed: places where the code does not do what the frozen
rule in this file says.
- Each fix is logged with: what the code did, what the rule says, how it was found, and the fix (with its commit).
- The outputs before and after the fix are both kept; the earlier run goes in a `*_v1_invalid` folder.
- **No rule, threshold, grid, setting, session list or adapter may change.** A wanted change is a new, dated,
  non-confirmatory analysis, reported next to the frozen one.
- The corrected run's results are the ones reported, with the difference from the earlier run stated.

---

## Dated note, 2026-12-22 (added after the freeze; the frozen text above is not edited)

§7 "Multiple tests" says "15 secondary tests and 16 tests in total". This is an addition error. The IDs listed there
are 1 primary test (H1) and **14 secondary tests**: H2-offset, H2-fa, H3, H4a, H4b and H5.1–H5.9. That makes
**15 tests in total**. No test was added, dropped or changed; no rule, threshold, estimate or verdict changes. The
version as frozen is at tag `study2-frozen` (06241c9). See the research log, 2026-12-22.
