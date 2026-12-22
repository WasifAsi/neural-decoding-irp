# FROZEN_v3.md — Study 3 (Spike ISO 2012): settings and tests for the final sessions

> **STATUS: FROZEN (2026-12-22)**
> Approved by Wasif on 2026-12-22 ("Approved: freeze FROZEN_v3.md now"). Tag `study3-frozen`. This line unlocks the 8
> Spike final sessions (`irp.sessions.check_not_final`). Nothing below changes after this commit; corrections only under
> §14, and any addition is a dated note at the end.
> When this file was frozen, no decoder output, harm, score or drift value of a final session had been computed, and
> their binned spikes (`spike_counts`) had not been read. What had been seen of them: trial metadata and behaviour
> (audit, choice of the window end, drawing subsets, counting behaviour-matched trials for S5.2), and each channel's mean
> firing rate over the whole session (audit, data quality only; spike count / duration).

Every value was fixed on the Spike source day (2012-08-22), on trial timing, or copied from Study 1 / Study 2
(`FROZEN.md`, tag `gate-B`; `FROZEN_v2.md`, tag `study2-frozen`). Numbers are copied from `docs/research_log.md` and
the saved outputs. Decisions on the tests: 7e9b309 and Wasif's answers of 2026-12-22 (§12).

---

## 1. Development pilot (Gate B criteria): NOT met

Rule fixed in 2f61ebb, script c065d76 (committed before running), results 1cdbd26. Means adapter, 2- and 4-direction
fits, harm in V_S.

| Session | Days | No-adapt test R² | Mean harm | Share harmful |
|---|---|---|---|---|
| 08-23 | 1 | −1.989 | −1.013 | 4% |
| 08-24 | 2 | 0.595 | +0.455 | 99% |
| 10-15 | 54 | 0.190 | +0.130 | 72% |
| 10-17 | 56 | 0.492 | +0.331 | 92% |

1. Share harmful 66.7% > 50%: met.
2. Mean harm > 0 in 4 of 4 sessions: **not met** (3 of 4).
3. Bootstrap 95% CI of the mean above 0: **not met** (−0.024 [−0.677, +0.393]).

**Harm measurable: NO.** Session 08-23 decides both failures. In a post-hoc check, 32 of its 59 kept channels fire at
more than twice the source rate, and a constant offset is 86% of the frozen decoder's error. A change in the recording
is likely, but the files do not show the cause.

**Consequence (Wasif, 2026-12-22, 7e9b309):** Study 3 makes **no confirmatory claim about average harm or harm
prediction**. It tests layout comparisons, which do not require average harm, and the drift replication.

## 2. Data and sessions

| Choice | Value | Commit |
|---|---|---|
| Data | `Spike_ISO_2012`, 18 xds `.mat` files, isometric wrist task, 8 outer targets | audit eb6219e |
| Data checks and roles rule | Written before any file was opened: file loads; labels readable; 8 outer directions; channels present; ≥ 12 successful trials per direction in each chronological half. Roles by date among passing sessions. | rule bfbdce8 (copied from Jango, 0bee8e0) |
| Passing sessions | 13 of 18. Failed: 08-21, 08-29, 08-31, 09-05, 09-28 (too few 90° / 135° trials) | eb6219e |
| **Session roles** | **source 2012-08-22**; **development** 08-23, 08-24, 10-15, 10-17; **final (8)** 10-18, 10-23, 10-25, 11-05, 11-07, 11-08, 11-09, 11-12 (days since source 57, 62, 64, 75, 77, 78, 79, 82) | `src/irp/sessions.py` (eb6219e) |
| Labels | `tgtDir` (degrees; 0° = right, counter-clockwise) → `round(deg / 45) mod 8`; targets more than 1° off the 45° grid are dropped (1 trial each in 08-22 and 11-09) | Jango rule (e8b0888), 168170d |
| Successful trials | result `'R'`; rewarded trials without a go cue are dropped (08-23, 10-15, 11-07: 1 each) | decision 3, 2f61ebb; 168170d |
| **Corrupted targets** | rewarded trials whose target distance differs by more than 0.5 from the session's median over rewarded trials are dropped, before the endpoint and onset steps (7 trials beyond the 2 already off the grid: 08-22: 2, 10-17: 1, 10-23: 2, 10-25: 1, 11-08: 1) | decision 3, 2f61ebb; 168170d |
| Endpoint-vs-label check | Jango rule: hold-period cursor endpoint > 33.75° from the label → dropped (0 trials left after the previous step) | 2f61ebb; 168170d |
| Movement onset | Study 1 rule on cursor speed, unchanged: peak in [go, go + 1 s]; onset = last time before the peak below 20% of it; valid if the peak is ≥ 30% of the session median and onset − go is 100–700 ms (58 and 67 trials dropped in 11-08 and 11-09; 7–35 in the others) | decision 6, 2f61ebb; 168170d |
| **Window** | onset − 300 → **+ 600 ms** (18 bins of 50 ms) + 3 past-only history bins. Windows outside [trial start, trial end] are dropped (0–13 per session). Changed from Jango's + 700 ms because of trial timing only | decision 1, 2f61ebb; 168170d |
| **Decoder target** | 2-D **cursor position** minus the trial's centre-hold baseline = mean position in [go − 200 ms, go), averaged per 50 ms bin; cursor units; every session (the vertical force channel is dead on 10-15, 10-17 and 10-18) | decision 2, 2f61ebb; 168170d |
| Channels | the **73 electrodes common to all 13 sessions** with a role, matched by name | 168170d |
| `isCatch`, EMG | ignored | decision 5, 2f61ebb |
| Kept trials | 166–227 per session, ≥ 12 per direction; ≥ 7 per direction in every calibration half | `results/spike_pilot/selection.csv` |
| Loader | `irp.spike.select_trials` / `load_session` (Jango's functions with the settings above), reached through `irp.model` (final-session guard first in `model.load`) | 168170d |

**Known limitation (decision 4):** the target distance is 8 on the source day and 08-24, and 7 on 08-23 and every session
from 10-15 on. The source and all final days therefore differ in the task as well as in the neural recording.

## 3. Calibration subsets

- `results/spike_calib_subsets/subsets.csv`, **SHA-256 `9fd7d3e1bf44b3c58e3b47a9c444ed87e19d729e22ea4d9381ea4e061abbb317`**,
  3,312 rows: 12 target sessions × 276 (development 1,104; final 2,208). Drawn once by
  `scripts/make_calib_subsets.py --monkey Spike` at code commit 168170d, behaviour only. Read only with
  `irp.calib.load_subsets`, which checks the SHA. Never regenerated.
- Same grid and layouts as Studies 1 and 2: r ∈ {1, 2, 4, 6} per direction × 23 direction sets (adjacent2 8,
  opposite2 4, adjacent4 8, spread4 2, all8 1) × seeds 0–2. Calibration pool = first ⌊n/2⌋ kept trials; test block =
  the rest.

## 4. Decoder (`model.py`): Study 1's hyperparameters, no re-tuning

- √counts; drop channels with mean window rate < **1.0 Hz** on the source day; **center**; PCA **k = 40**; lags **0–3**;
  ridge **α = 100** with intercept (FROZEN.md §4; decision 7, 2f61ebb). Fitted once on 2012-08-22, never refitted.
- Spike source day: 221 trials; 73 → **59 channels kept**; k = 40; target SD **1.4482** cursor units.
- **Source CV R² 0.736 ± 0.014** (5 chronological folds, the single frozen setting): a check only
  (`results/spike_pilot/source.json`, c065d76 run).

## 5. Adapters (`adapters.py`)

| Adapter | Role in Study 3 | Settings (constants recomputed on the Spike source day) |
|---|---|---|
| **means** | **primary** (S1), S4 | closed form A0 in the top **16** PCs, λ0′ = 0.01 × mean source signal power → **0.0030932** |
| **offset** | S2, S3, S4 | per kept channel, composition-matched calibration mean − source mean |
| fa | descriptive only | k = 4 factors; stable set **B = round(0.6 × 59) = 35**; Ψ floor 0.01 × source variance; ≤ 20 Procrustes iterations |
| mmd | descriptive only | 16 × 16 A; RBF bandwidths {0.5, 1, 2} × median source distance (recomputed); 100 source points per calibrated direction (seed 0); L-BFGS-B ≤ 200 iterations; λ0 = 1e-3 |

All adapters are fitted only on the frozen calibration trials (`calibration_trials` refuses test-half trials).

## 6. Harm and constants

- **Trial-weighted harm** (FROZEN.md §6, rule aa18cec): on the test half, window bins,
  harm = (MSE_O(adapter) − MSE_O(none)) / V_S over the omitted directions' trials. Used only descriptively here.
- **Per-direction harm:** h_k = (MSE_k(adapter) − MSE_k(none)) / V_S over the test trials of direction k (24028b9;
  `irp.layout_test`, 0544490).
- **Direction-balanced family harm** H_F, per session (FROZEN_v2.md §7, H1): for each direction k, the mean of h_k over
  the fits of layout F that omit k; then the mean of the 8 values.

| Constant (rule-based, 2012-08-22) | Spike value |
|---|---|
| V_S (mean ‖v‖² over source window bins) | **4.1960** cursor units² |
| σ̂²_src | 0.36895 |
| τ = σ̂² / 18 (T = 18 window bins; T = 20 for Jango) | **0.020497** |
| λ0′ (means) | 0.0030932 |
| target SD | 1.4482 |

R, R_MA and U (descriptive only) are defined as in FROZEN.md §6–7.

## 7. Tests for the final sessions

All tests use the **8 final sessions**, each against the source day 2012-08-22. Development sessions are never pooled
with final ones. Session counts are ⌈0.8 n⌉ of the sessions analysed: **≥ 7 of 8** (≥ 6 of 7 without one session); S5.2 counts
judgeable sessions only.
"Bootstrap" = 10,000 resamples of sessions with replacement, 95% percentile interval, seed 2026.

### PRIMARY

**S1 — means, spread4 vs adjacent4.** D_s = H_spread4 − H_adjacent4, exactly as Study 2's H1. Fits per session:
spread4 2 rotations × 4 r × 3 seeds = 24; adjacent4 8 × 4 × 3 = 96. **PASS** if both hold:
1. D_s < 0 in ≥ 7 of 8 sessions;
2. the bootstrap 95% CI of **mean** D_s is entirely below 0.

### SECONDARY (each judged alone; all reported)

**S2 — offset, spread4 vs adjacent4.** S1's test, unchanged, for the offset adapter.

**S3 — offset + spread4 beats no update.** H_spread4 of the offset adapter per session (direction-balanced as in S1, §6;
no update = 0). **PASS** if H_spread4 < 0 in ≥ 7 of 8 sessions. This is a session-count test: if each session were
equally likely to fall on either side of 0, ≥ 7 of 8 would happen with probability 9/256, i.e. a one-sided sign test
with **p ≈ 0.035**. The mean and the median of H_spread4 over sessions are reported with bootstrap 95% CIs,
**descriptive only**.

**S4 — aim is better for spread4** (measure of EXPLORATORY E6, rule 8d13176; `irp.change_split`, 60702ba). With
r = y − p (error without update) and c = q − p (change made by the update), direction-balanced per session and layout:
aim = mean(r·c) / √(mean‖r‖² · mean‖c‖²). It does not depend on the size of the change.
- **S4-means:** PASS if aim(spread4) > aim(adjacent4) in ≥ 7 of 8 sessions, means adapter.
- **S4-offset:** the same, offset adapter.

**S5 — drift replication.** Study 1's rules and code: 82c6145 (drift size) and b4a58dc (drift models). The 73 channels;
main window onset → + 500 ms; behaviour from the cursor. The rules' "4 of 5" becomes ≥ 7 of 8; S5.2 is stricter than
Study 1.
- **S5.1:** drift exceeds noise, population measure (a). PASS if the verdict is YES: the ratio interval's lower bound is
  > 1 in ≥ 7 of 8 sessions.
- **S5.2:** behaviour does not explain the drift, population measure (a). A session is "explained" by Study 1's
  per-session condition: matched excess ≤ 50% of the unmatched excess, or the matched ratio interval includes 1.
  - **Judgeable sessions** have enough behaviour-matched trials: km ≥ 2, i.e. at least 4 matched pairs with the source
    day in every direction (the drift script's existing minimum; matching rule 82c6145).
  - **PASS** if the drift is **not explained in ≥ 80% of the judgeable sessions**, rounded up (8 → 7, 7 → 6, 6 → 5).
  - **"Not testable"** if fewer than 6 of the 8 sessions are judgeable (⌈0.75 n⌉ for other set sizes, so 6 of 7 without
    11-08). It is reported as such, not as a fail. The count is always reported.
  - **Known from behaviour alone** (cb2d083 rule, b14352b count, no spike field opened): **7 of the 8 final sessions are
    judgeable, so S5.2 needs 6 of 7.** Without 11-08: 6 of 7 judgeable, needs 5 of 6.

    | Final session | 10-18 | 10-23 | 10-25 | 11-05 | 11-07 | 11-08 | 11-09 | 11-12 |
    |---|---|---|---|---|---|---|---|---|
    | Matched pairs, all directions | 111 | 95 | 103 | 112 | 80 | 81 | 85 | 112 |
    | Smallest direction | 9 | 8 | **3** (315°) | 11 | 5 | 6 | 7 | 11 |
    | Judgeable | yes | yes | **no** | yes | yes | yes | yes | yes |

  - **This differs from Study 1's rule.** Study 1 asked whether behaviour explains the drift in at least 80% of
    sessions and read "NO" as "not explained". With 8 sessions that would pass even if behaviour explained the drift in
    6 of them. S5.2 asks for positive evidence instead. The per-session condition is not changed. This was decided before
    any Spike drift value was computed.
- **S5.3:** M2 beats M1 and M0. PASS if the verdict is YES: in ≥ 7 of 8 sessions M2 has the lowest mean error of the
  three and both electrode-bootstrap CIs (M1 − M2, M0 − M2) are above 0.

### List of all tests

| # | Test | Type |
|---|---|---|
| 1 | S1 means, D_s | **primary** |
| 2 | S2 offset, D_s | secondary |
| 3 | S3 offset + spread4 vs no update (session count) | secondary |
| 4 | S4-means, aim | secondary |
| 5 | S4-offset, aim | secondary |
| 6 | S5.1 drift exceeds noise (population) | secondary |
| 7 | S5.2 behaviour does not explain drift (population; judgeable sessions; stricter than Study 1) | secondary |
| 8 | S5.3 M2 beats M1 and M0 | secondary |

**1 primary + 7 secondary = 8 tests.** There is no multiplicity correction. All 8 are reported together in one table,
whatever the outcome; none is dropped or reported alone. No claim of Study 1 or 2 is re-tested. The tests are not
independent: S1 and S4-means use the same fits, and so do S2, S3 and S4-offset.

### Descriptive only (no PASS / FAIL)

- **Harm prediction:** pooled AUROC of R_MA (means) with its session bootstrap, and per-session AUROC of U. Not tests,
  because Gate B was not met.
- **Harm frequency** and mean harm per adapter (means, offset, mmd, fa), by layout and r; test-half R².
- **Size / aim split** of D_s (size part and direction part; E6 definitions).
- **Restriction (RQ3):** methods and measures of FROZEN.md §7–8; values transferred relative to Spike's own λ0′ by the
  same formulas:

| Setting | Spike value |
|---|---|
| fixed λ0 = λ0′ × 10⁶ | 3,093.2 |
| selective γ = (λ0′ / 0.030) × 10^3.5 | 326.05 |
| support-only γ = (λ0′ / 0.145) × 10^3.5 | 67.458 |
| sensitivity-only γ = (λ0′ / 0.918) × 10^3.5 | 10.655 |
| ρ (unitless) | 0.0178 |

- The remaining outputs of the drift scripts (per-electrode drift, |ΔPD|, timing, M3, gain vs rotation).

### Where the hypotheses came from

They were formed on **data already seen**. Study 3 tests them on 8 sessions of a fourth monkey (second isometric data set)
whose neural data have been used only for the audit's mean firing rates.

| Test | Study 1 (Chewie, Mihili) | Study 2 (Jango) | Spike development (4 sessions) |
|---|---|---|---|
| S1 | exploratory E3 / E4: spread4 lower in 5/5, 6/6 and 10/10 sessions | confirmed (H1): −0.367, 12/12 | dry run: −0.367, 4/4 |
| S2 | exploratory E4, same counts | confirmed (H2-offset): −0.147, 12/12 | dry run: −0.061, 4/4 |
| S3 | exploratory E6: below 0 in 6/6 and 10/10 final sessions | exploratory E6: 12/12 | dry run: 4/4 (median −0.151, mean −0.585) |
| S4 | exploratory E6: 6/6 and 10/10, both adapters | exploratory E6: 12/12, both adapters | dry run: 4/4, both adapters |
| S5.1 | YES in development (5/5) and final sessions (6/6, 10/10) | confirmed (H5.1): 12/12 | dry run: 4/4 |
| S5.2 | behaviour explains it in 0/5, 0/6, 0/10 | confirmed (H5.4): 0/12 | dry run: not explained in 4/4 |
| S5.3 | YES: 5/5, 6/6, 10/10 | confirmed (H5.7): 12/12 | dry run: 4/4 |

S3 and S4 have never been tested as confirmatory claims before. Not carried over from Study 2: H2-fa, H3, H4a, H4b and
the other H5 items.

## 8. Final analyses to run (only after freezing)

Order: §13 checks → S5 (drift) → S1–S4 → descriptive analyses → sensitivity → one table with all 8 tests. Memory-safe
runner (spawn pool, 1 BLAS thread per worker, 4 workers).

| Part | Code | State on 2026-12-22 |
|---|---|---|
| D_s, H_spread4, aim and split per session | `scripts/run_spike_ds.py --role final` | written; dry run done on development (c065d76, 1cdbd26) |
| 8 tests, one table, sensitivity (§9) | `src/irp/study3.py`, `scripts/run_spike_table.py` | written (5286609); dry run done on development |
| Drift size and models (S5) | `run_drift_size.py`, `run_drift_models.py --monkey Spike` | enabled (5286609); dry run done on development |
| Harm, harm prediction, size / aim split (descriptive) | `scripts/run_spike_descriptive.py` | written (6cb2b5e); dry run done on development |
| Restriction (descriptive) | `run_restrict.py --monkey Spike` | adapted (6cb2b5e); dry run done on development |
| §13 checks | `scripts/run_spike_final_checks.py` | adapted (6cb2b5e); dry run done on development (4/4 pass) |

Every script takes `--role final`, refuses it until this file is frozen, and then uses only the sessions that pass §13.
The dry runs on the 4 development sessions (code 5286609 and 6cb2b5e) are code checks, not tests; their results were seen
before freezing. **One rule changed after them:** how S5.2 treats sessions without enough matched trials (§12 (6)).

## 9. Sensitivity analyses (pre-registered)

1. **Without 11-08.** `isCatch` is set in 123 of its 233 trials, mixed through the session, with undocumented meaning.
   Only 16 of its 276 frozen subsets contain no such trial, so the whole session is left out. Every test is repeated on
   the other 7 sessions (counts ≥ 6 of 7; for S3 the sign-test p is then 8/128 ≈ 0.063). This replaces "without 11-08's catch trials" of 2f61ebb (decision 4, 7e9b309).
2. **Medians next to means for every test:** S1–S3: median and mean with bootstrap CIs; S4: median and mean of the aim
   difference; S5: median and mean over sessions of the tested quantity (drift / noise ratio; matched / unmatched excess;
   M1 − M2 and M0 − M2). They show whether one unusual day, like 08-23, drives a result.

The verdicts are always those of §7 on all analysed final sessions. Sensitivity results are reported next to them and
never replace them.

## 10. Locking

- `irp.sessions.check_not_final` refuses Spike final sessions until this file's status line starts with
  `> **STATUS: FROZEN` (eb6219e). Tests: `tests/test_sessions.py::test_spike_final_locked_until_frozen_v3`,
  `test_spike_model_load_refused`.
- Freezing is a separate commit, only on Wasif's approval. FROZEN.md and FROZEN_v2.md are unaffected.

## 11. Not in Study 3

- Confirmatory claims about average harm, harm prediction or restriction.
- FA or 2-direction layout tests (H2-fa, H3 of Study 2).
- The O3 safety gate (pilot: NO-GO), Cycle-GAN, the RQ4 planner, EMG.
- How effects grow with time: all final sessions are 57–82 days after the source.

## 12. Decisions on the draft's open points (Wasif, 2026-12-22)

1. **S3** has no median-CI condition: that condition could not fail once 7 of 8 sessions were below 0. S3 is the session
   count alone (sign test p ≈ 0.035). Mean and median with CIs are descriptive.
2. **S3 harm** is direction-balanced, as in S1.
3. **S5.2** is made symmetric and stricter than Study 1's rule (§7).
4. **The missing code** for the 8 tests is written and committed first, then all 8 tests are dry-run on the 4 development sessions as a
   code check. No rule changes afterwards unless the code is wrong.
5. **Within-day staleness flag** (Study 2, §9): not part of Study 3.

6. **S5.2 and matched trials** (cb2d083): judged on judgeable sessions only; "not testable" below 6 of 8 (§7). Decided
   **after** the development dry run was seen, but the dry run could not guide it: all 4 development sessions are
   judgeable, so their result is the same under both versions. Decided **before** the final sessions' matched trials were
   counted. It replaces "an unjudgeable session does not count towards the 7" (a615a64).

## 13. Session exclusion rule (copied from FROZEN_v2.md §13, adapted to Spike)

A final session is excluded **only if a data check fails before any outcome is computed**. The checks run first and are
logged before any decoder prediction, harm, drift value or score of that session exists:
1. **Loader:** `irp.spike.load_session` raises, or the endpoint-vs-label fit has R² ≤ 0.5 (behaviour-only range over the
   13 sessions: 0.951–0.982).
2. **Channels:** any of the 73 common electrodes is missing.
3. **Calibration pool:** any direction has fewer than 6 calibration-pool trials (r = 6).
4. **Frozen subsets match the loaded session:** every subset's `trial_pos` is in the calibration half and its `trial_id`
   matches the loaded trial.
5. **Rate re-check:** the mean firing rate per channel is recomputed from the binned spikes and compared with
   `results/spike_audit/channel_rates.csv`. A difference is logged and investigated; it is not an exclusion criterion by
   itself.

**No session is excluded, re-included or down-weighted because of its results**, including days with a large rate change
like 08-23. The session counts then apply to the sessions analysed (⌈0.8 n⌉).

## 14. Bug-fix policy after the final run (copied from FROZEN_v2.md §14)

After the final run, **only implementation errors** may be fixed: places where the code does not do what the frozen rule
in this file says.
- Each fix is logged with: what the code did, what the rule says, how it was found, and the fix (with its commit).
- The outputs before and after the fix are both kept; the earlier run goes in a `*_v1_invalid` folder.
- **No rule, threshold, grid, setting, session list or adapter may change.** A wanted change is a new, dated,
  non-confirmatory analysis, reported next to the frozen one.
- The corrected run's results are the ones reported, with the difference from the earlier run stated.
