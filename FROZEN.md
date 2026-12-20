# FROZEN.md — frozen settings and tests for the final sessions (plan 17)

> **STATUS: DRAFT (2026-12-20), NOT FROZEN.** Written on `feat/frozen` for Wasif's review. Nothing here is frozen
> until Wasif approves it, the status line is changed to FROZEN with the date, and that commit is tagged
> `gate-B`. Until then no final session's neural data or outcomes, and no Mihili data, are read.
> The open points of the first draft were decided by Wasif on 2026-12-20 (§12); they are written into the
> sections below. The final-session guard is relaxed only in the commit that marks this file FROZEN.

Every value below was chosen on the Chewie source day and the 5 development sessions only. The commit given for
each item is where its rule was written (and, where different, where it was applied). Numbers are copied from
`docs/research_log.md`.

---

## 1. Gate B (plan 17) — rule and result

**Written after the development results.** The rule below was written on 2026-12-20, *after*
`score.py` part 2 (2026-12-20, merged 4ec1f0c) had shown the omitted-direction harm of the means adapter. It is
therefore a check that the result exists, not a blind test.

**Rule:** Gate B passes if omitted-direction harm is **measurable on development data** for the primary adapter
(`means`), on the 1,320 frozen 2- and 4-direction development fits (harm = (MSE_O(adapter) − MSE_O(none)) / V_S on
the test half, §6):
1. deterioration frequency (share of fits with harm > 0) > 50% pooled, **and**
2. mean harm > 0 in at least 4 of 5 development sessions, **and**
3. the session-level mean harm is above 0 with a session-bootstrap 95% interval excluding 0.

**Numbers (`results/score_real/fits.csv`):**

| session | fits | mean harm (× V_S) | median | share harmful |
|---|---|---|---|---|
| 09-28 | 264 | +0.110 | +0.094 | 61.7% |
| 09-29 | 264 | +0.553 | +0.513 | 99.6% |
| 09-30 | 264 | +0.419 | +0.368 | 98.9% |
| 10-06 | 264 | +0.396 | +0.386 | 89.8% |
| 10-07 | 264 | +0.498 | +0.511 | 93.9% |
| **all** | 1,320 | **+0.395** | | **88.9%** |

1. 88.9% > 50% ✓. 2. 5 of 5 sessions > 0 ✓. 3. Every session mean is > 0, so every bootstrap resample of
sessions has mean ≥ 0.110: the interval lies above 0 ✓ (no computation needed). Without 09-30: +0.389, 86%.
For comparison (descriptive): offset +0.040 / 62%, mmd +0.059 / 55%, fa +0.061 / 63%.

**Result: Gate B PASSES** (on approval: tag `gate-B` on the commit that sets this file to FROZEN).

## 2. Data and sessions

| Choice | Value | Commit |
|---|---|---|
| Data cleaning decisions 1–6 (velocity target `curs_v`, labels from `tgtID`, reach-vs-label check, trial rules, channels present in every session, 50 ms bins and onset window) | as in CLAUDE.md "Data-cleaning decisions" | loader merged 3dd7b1e; `tgtID` switch f912cd2 |
| Decision 7: budget grid {1, 2, 4, 6} × {2, 4, 8}, arrangements, 3 paired seeds, calibration pool = first ⌊n/2⌋ kept trials, test block = second half | as in CLAUDE.md | fc12df6 |
| Session roles | Chewie source 2016-09-27; development 09-28, 09-29, 09-30, 10-06, 10-07; final 10-11, 10-12, 10-13, 11-02, 11-03, 11-04. Mihili source 2014-02-03; final 02-11, 02-17, 02-18, 02-25, 02-27, 02-28, 03-03, 03-04, 03-06, 03-07 | `src/irp/sessions.py` (823f48d) |
| Channels | Chewie 92, Mihili 94 matched electrodes (by name) | 3dd7b1e |

## 3. Calibration subsets

- `results/calib_subsets/subsets.csv`, **SHA-256 `704f9e7987e77239b29a155e8af79a5be0de5be58a54132a8b42d1b0cbf3cae0`**,
  5,796 rows (Chewie 3,036 = development 1,380 + final 1,656; Mihili 2,760 final). Read only with
  `irp.calib.load_subsets` (checks the SHA). Rule a9bc258, code eef596f, merged 30f1770.
- 23 direction sets (adjacent2 8, opposite2 4, adjacent4 8, spread4 2, all8 1) × r ∈ {1, 2, 4, 6} × seeds 0–2 =
  276 per session. Never regenerated.

## 4. Decoder (`model.py`)

- Rule 427db50 (source-day chronological 5-fold CV, 1-SE rule); applied and merged 38b1d7b.
- **Frozen hyperparameters:** √counts; drop channels with mean window rate < **1.0 Hz** on the source day;
  standardise **center**; PCA **k = 40** on single bins; lags **0–3** (3 past bins); ridge **α = 100** with
  intercept; target 2-D `curs_v`, 50 ms bins, window onset − 300 → + 700 ms.
- Chewie: 53 channels kept (39 dropped), source CV R² 0.715, source velocity SD 0.3347
  (`results/model/chosen.json`). Fitted once on the source day; never refitted on another session.

## 5. Adapters (`adapters.py`)

| Adapter | Role | Frozen settings | Commit |
|---|---|---|---|
| **means** | **primary** (R and R_MA validated for it) | closed form A0 = (Ĉ − Ŝ)(Ŝ + λ0′I)⁻¹ in the top **16** PCs; calibration direction × window-bin means vs the source day's for the calibrated directions; **λ0′ = 0.01 × mean source signal power** (trace of the source direction × bin second moment / 16; Chewie 0.0018) | rule 1a28b06, merged 708b41c |
| offset | descriptive | per kept channel, composition-matched calibration mean − source mean | 9ece71a, ae9500c |
| mmd | descriptive (no validated score) | 16 × 16 A, composition-matched MMD², RBF bandwidths {0.5, 1, 2} × median distance of the source points, 100 source points per calibrated direction (seed 0), L-BFGS-B ≤ 200 iterations, **λ0 = 1e-3** | 9ece71a, ae9500c |
| fa | descriptive (R_MA unvalidated for FA) | **k = 4** factors (source day, 1-SE rule), stable set **B = 32** channels by iterative Procrustes (≤ 20 iterations), Ψ floor 0.01 × source variance | fd901fa, 2329994, merged 6aac5a4 |
| gain_offset | **not carried forward** (failed in part 1: 1/5; gains clipped) | — | ae9500c |

All adapters are fitted only on the frozen calibration trials (`calibration_trials` refuses test-half trials).

## 6. Harm, scores and constants (`score.py`)

- **Harm** (per fit): on the test half, window bins, MSE = mean over bins of ‖v − v̂‖²;
  **harm = (MSE_O(adapter) − MSE_O(none)) / V_S** over the omitted directions' trials; harmful = harm > 0.
  Represented change = the same over the calibrated directions. Deterioration frequency = share of fits with
  harm > 0. Rule aa18cec.
- **V_S** = mean ‖v‖² over all source window bins (Chewie **0.2249**). ε = 1e-8 V_S; ε_w = 1e-8 × mean ‖f(x)‖²
  over P_O (units fix, maths note decision 6; 1a28b06).
- **τ rule:** τ = σ̂²_src / T, T = 20, σ̂²_src = the source day's single-trial noise variance of the 16 adapter PCs
  (residuals from direction × window-bin means, pooled, df-corrected, averaged over the 16 PCs)
  (`score.source_noise_tau`). Chewie σ̂² = 0.306, **τ = 0.0153**. Rule aa18cec.
- **H_C** = Û diag(τ / (n λ̂_j + τ)) Ûᵀ from the measured calibration direction × bin means, n = r·|C|, no κ term.
- **R** (eq:risk, exact lags): R(A) = tr(M̃ Q̃ M̃ᵀ) / (V_S + ε), M̃_l = W_l[:, :16] A H_C^½, Q̃ = second moment of
  the lagged omitted source points (`score.harm_score_lagged`). Used for **means only** (decision option A,
  2026-12-19).
- **R_MA** (eq:ma): f(x) = 16-PC scores of source bins of the omitted directions; ŷ_new vs ŷ_old (`score.r_ma`).
  Validated for mean-matching updates (rule v2, d9d8a6a: A5 AUROC 0.753); **not validated** for MMD (0.474) or
  FA (never simulated).
- Baselines: ‖A‖_F; −|C| (fewer directions = riskier); no-adaptation error on the fit's own calibration trials.

## 7. Pass rules for the final sessions (copied from the development rules)

Each monkey is tested **separately** (Chewie: 6 final sessions; Mihili: 10). Development sessions are not pooled
with final sessions.

**RQ2 — two separate claims (decided 2026-12-20, §12 (1)); primary adapter `means`, scores R and R_MA, each
judged separately:**
- **Claim 2a — the score predicts harm** (rule aa18cec, copied from the development test): over all 2- and
  4-direction `means` fits of the monkey's final sessions (Chewie 6 × 264 = 1,584; Mihili 10 × 264 = 2,640), the
  **pooled AUROC ≥ 0.7** (harmful = harm > 0) **and** the **lower end of the session-level bootstrap 95% CI > 0.5**
  (2,000 resamples of sessions with replacement, all fits of a drawn session pooled, percentile, seed 2026).
  Development result: R 0.718 [0.632, 0.859], R_MA 0.771 [0.696, 0.901] (both passed).
- **Claim 2b — the score beats unweighted prediction change** (Methodology v5, "Success criteria", primary RQ2
  test): **AUROC(score) − AUROC(unweighted prediction change)**, session-level bootstrap 95% CI **above 0**.
  Unweighted prediction change U = mean over the omitted directions' source bins P_O of ‖ŷ_new(x) − ŷ_old(x)‖² /
  (V_S + ε), i.e. R with H_C = I (the support weighting removed). Bootstrap: the same 2,000 session resamples
  (seed 2026) for both AUROCs (paired), percentile interval. **Claim 2b was never piloted on development data**:
  it was not part of the development rule, U was not one of its baselines, and it has not been computed.
- Baselines reported with claim 2a's statistics: ‖A‖_F, −|C|, no-adaptation error on the calibration trials, and U.
  Per-session AUROC descriptive.
- **Other adapters:** for `mmd` and `fa`, R and R_MA are reported **descriptively only, labelled not validated**
  (MMD failed in simulation; FA never simulated); no claim is tested for them. Deep alignment methods (Cycle-GAN)
  are future work (§11).

**RQ3 — restriction (rule f8af39e, copied):** PASS if (1) mean over sessions of Δ_s = E_O(A_γ) − E_O(ρA0) < 0
**and** its session-level bootstrap 95% CI (10,000 resamples, percentile, seed 2026) excludes 0, **and**
(2) mean E_C(A_γ) ≤ 1.05 × mean E_C(ρA0). E = per-direction RMSE / source velocity SD, directions weighted
equally; E_O over omitted, E_C over calibrated directions. Single-ingredient controls, fixed λ0, A0 and none
reported with the same Δ and CI, descriptive. Outcomes also by layout and r (descriptive, 0722b76).

**Multiple tests (decided 2026-12-20):** the confirmatory tests are **RQ2: 2 claims (2a, 2b) × 2 scores (R, R_MA)
× 2 monkeys = 8 tests** and **RQ3: 2 tests (one per monkey)**, 10 in total. Each is judged **separately at its stated
threshold**, with **no multiplicity correction**, and **all 10 are reported together, whatever the outcome** (a table
with every test, its estimate, its interval and PASS / FAIL). No test is dropped or reported alone.

**Descriptive analyses frozen with RQ3 (decided 2026-12-20, §12 (5)):** the trade-off curves (E_C against E_O over
each method's grid, pooled and per layout, with "below" judged against the **exact shrinkage curve**, 101 ρ values
in [0, 1], dominance with tolerance 1e-6; `scripts/run_restrict_tradeoff.py`, 0aa8c11), the **γ → ∞ limits** of the
three penalties (`restrict.fit_limit`), and all outcomes **by layout and r**. No pass/fail.

**Session-count verdicts (decided 2026-12-20, §12 (2)):** every development rule that needs "≥ 4 of 5 sessions"
(drift size, drift models, potent share, noise-corrected share, PD shift S2, within-day verdicts) uses
**≥ 5 of 6** for Chewie's final sessions and **≥ 8 of 10** for Mihili.

**RQ1 and RQ4 (decided 2026-12-20, §12 (6)):** RQ1 is answered by harm and E_O / E_C **by layout and r** (Plan B)
together with the calibration-geometry analysis (756ff7e); the layout comparison at equal budget (adjacent vs
opposite vs spread) is reported under RQ1. **RQ4 (planner) is future work.**

Not tested on final sessions: the adapter "done-when" rules (both failed on development and were accepted; final
adapter R² reported descriptively next to none).

## 8. Restriction settings (frozen values, no tuning on final sessions)

For the final sessions each method uses **one value per method**, chosen on **all 5 development sessions
together** (lowest mean E_O over the 1,320 development fits, mean of session means; grids of rule f8af39e). Read
from `results/restrict/fits.csv` (no new fits):

| Method | Grid (13 values) | **Chosen (all 5)** | Grid index | Without 09-30 (descriptive) |
|---|---|---|---|---|
| selective γ (R) | {0} ∪ λ0′/0.030 × 10^c, c = −2 … 3.5 | **189.7** | 12 of 12 (top edge) | 189.7 (edge) |
| support-only γ | {0} ∪ λ0′/0.145 × 10^c | **39.26** | 12 (edge) | 39.26 (edge) |
| sensitivity-only γ | {0} ∪ λ0′/0.918 × 10^c | **6.201** | 12 (edge) | 6.201 (edge) |
| fixed λ0 | λ0′ × 10^{0 … 6} | **1,800** (= 10⁶ λ0′) | 12 (edge) | 18 (index 8) |
| shrinkage ρ | {0} ∪ 10^{−2.75 … 0} | **0.0178** | 5 | 0.0562 (index 7) |

Development E_O at these values: selective 1.2949, support-only 1.2956, sensitivity-only 1.2755, fixed λ0 1.2266,
shrinkage 1.2264 (none 1.2266). **Note, written openly:** the tuned shrinkage (ρ = 0.018) and fixed λ0 (edge) are
practically "no adaptation", and every penalty sits at its top edge. Grids are not extended (rule f8af39e). So the
final RQ3 test compares the selective penalty with an almost-no-adaptation control; on development data that
comparison failed (Δ = +0.061 [−0.056, +0.160]). **Decision (2026-12-20, §12 (5)):** RQ3 stays as the confirmatory
test with these frozen values.

**Mihili (decided 2026-12-20, §12 (3)):** the values transfer **relative to Mihili's own ridge** λ0′_Mihili
(computed by the frozen rule on Mihili's source day): fixed λ0 = λ0′_Mihili × 10⁶; selective γ =
(λ0′_Mihili / 0.030) × 10^3.5; support-only γ = (λ0′_Mihili / 0.145) × 10^3.5; sensitivity-only γ =
(λ0′_Mihili / 0.918) × 10^3.5 (the curvature scales Ĝ stay Chewie's); ρ = 0.0178 (unitless). On Chewie these
formulas give exactly the values in the table.

## 9. Sensitivity rule (the "09-30" rule for final sessions)

Fixed now, from the development rule (fd901fa, part c) and the within-day staleness test (bc7a9c7):
- A final session is **flagged** if the within-day test marks it **"stale"**: kept fraction at block 4 < 0.5
  (offset fitted on block 1 of 4 contiguous blocks vs the oracle offset on block 4), with oracle gain ≥ 0.02.
  This is computed on the final session after freezing, with the code and rule of bc7a9c7, before any harm
  result is computed.
- Every harm, score and restriction result is reported **with all final sessions (primary verdict)** and
  **without the flagged sessions** (sensitivity). If the verdicts differ, both are reported; the primary is not
  replaced. If no session is flagged, the sensitivity analysis is "none flagged".
- On the development data this rule would flag 09-30 only (1 of 5), matching the decision of 2026-12-19.

## 10. Final analyses to run (after FROZEN)

Each final session against its **own monkey's source session**; Chewie and Mihili reported separately. Every
script and rule is the development one, unchanged, except the session list (and §12 (2)).

**Plan A — drift (descriptive context and analysis C):**
1. Drift size vs noise, behaviour, timing — rule 82c6145.
2. Drift models M0–M3, variance shares, gain vs rotation — rule b4a58dc.
3. Potent / null share with covariance-matched chance — rules 8457415, 8d0f5d4; noise-corrected share — rule bd4e2ea
   (bootstrap fix applied).
4. PD shift (ΔPD audit, now a pre-registered test, not retrospective) — rule e5026cb; tuning cut-off R² ≥ 0.10.
5. Within-day drift (needed for §9's flag) — rule bc7a9c7.
6. Principal angles and no-adaptation error, used only to group RQ3 results (Methodology v5).

**Plan B — harm, score, restriction:**
1. No-adaptation baseline and adapters (none, offset, means, mmd, fa) on all frozen subsets of the final sessions;
   test-half R² descriptive.
2. Harm and deterioration frequency per adapter (rule aa18cec).
3. RQ2 test for R and R_MA (means), §7; R_MA for offset / mmd / fa descriptive and labelled unvalidated.
4. RQ3 test with the frozen values of §8, §7; ingredient controls; outcomes by layout and r.
5. Everything with and without flagged sessions (§9).

**Mihili:** its **own source session (2014-02-03)**: the decoder is fitted there once with the **same frozen
hyperparameters** (1 Hz drop, center, k = 40, lags 0–3, α = 100); 94 matched channels before the drop. The
rule-based constants are recomputed by the frozen rules on Mihili's source day only (channel drop, λ0′, τ, V_S,
source velocity SD, MMD bandwidth). Fixed numbers stay fixed (λ0 = 1e-3 for MMD, FA k = 4, B = 32, AUROC 0.7,
ρ). **No re-tuning** of anything on Mihili; Mihili has no development sessions. Restriction values transfer as
in §8. **PCA size (decided 2026-12-20, §12 (4)):** if fewer than 40 channels survive the 1 Hz drop, k = all kept
channels (recorded, not tuned); the adapters keep the top 16 PCs.

## 11. Cycle-GAN (Gate C) — moved to future work

Cycle-GAN alignment (Ma et al. 2023; plan 18, Gate C) is **not run** in this project; it moves to future work.
Reasons: (1) it is not needed to answer the main questions: RQ2 and RQ3 are answered with the validated
mean-matching adapter, and the score's validity for non-linear methods is already unanswered for MMD and FA
(neither has a validated harm score), so one more unvalidated method would add a descriptive row, not an answer;
(2) cost: it needs PyTorch training on a 4 GB laptop GPU for 5,796 subsets, plus a compute pilot and its own
tuning budget, in the time left. CLAUDE.md (build order, Gate C) is **not changed yet**; that follows Wasif's
decision.

## 12. Decisions on the open points (Wasif, 2026-12-20)

The first draft (a810c74) listed 7 open points. Decided on 2026-12-20, before any final-session or Mihili data was
read, and written into the sections above:

1. **RQ2:** both tests are frozen as **separate claims**: 2a (AUROC ≥ 0.7, session CI lower end > 0.5) and 2b (the
   v5 test: AUROC difference vs unweighted prediction change, session CI above 0). 2b was **never piloted** on
   development data. For MMD and FA, R / R_MA are descriptive only (not validated); deep methods are future
   work. → §7.
2. **Session counts:** ≥ 5 of 6 (Chewie final), ≥ 8 of 10 (Mihili). → §7, §10.
3. **Restriction values for Mihili:** relative to Mihili's own ridge, as proposed. → §8.
4. **Mihili PCA size:** if fewer than 40 channels survive the 1 Hz drop, k = all kept channels. → §10.
5. **RQ3** stays the confirmatory test with the frozen values; trade-off curves (exact shrinkage curve), γ → ∞
   limits and results by layout and r are frozen as descriptive analyses. → §7, §8.
6. **RQ1** = harm by layout and r + the geometry analysis; the layout comparison at equal budget is reported
   under RQ1. **RQ4** = future work. → §7.
7. **Final-session guard:** relaxed only in the commit that marks this file FROZEN (not before). Until then
   `model.load` keeps refusing final sessions.

Operational details filled in for claim 2b (not stated in Methodology v5): U is R with H_C = I; the bootstrap
reuses claim 2a's 2,000 paired session resamples, seed 2026. Wasif to confirm when approving the freeze.

## 13. Session exclusion rule (decided 2026-12-20)

A final session is **excluded only if a data check fails before any outcome is computed**. The checks run on each
final session first, in this order, and their results are logged before any decoder prediction, harm, score or
restriction outcome of that session exists:
1. **Loader checks fail:** `irp.data.load_session` raises (e.g. `SessionExcluded`: reach-vs-label fit R² ≤ 0.5;
   decision 3), or the time-frame / trial checks of decisions 4 and 6 leave the session unusable.
2. **Channels:** fewer than the matched channels are present (Chewie 92, Mihili 94, matched by name; decision 5).
3. **Calibration pool:** any direction has fewer calibration-pool trials than the largest budget needs (r = 6 per
   direction; decision 7). Audit before freezing (from trial metadata): Chewie final ≥ 9, Mihili final ≥ 6
   (02-11 at 45° has exactly 6).
4. **Frozen subsets match the loaded session:** every frozen subset's `trial_pos` lies in the calibration half and
   its `trial_id` matches the loaded trial (the smoke-test check, on every subset of the session).
5. **Re-check of `mean_rate_hz`** (open item from `calib.py`, 2026-12-17): recomputed from the final session's
   spikes and compared with `results/audit/audit.csv` (B3). A difference is logged and investigated as a possible
   loader error; it is **not** an exclusion criterion by itself.

An excluded session is logged in the research log with the failed check and its numbers. **No session is
excluded, re-included or down-weighted because of its results.** The session-count rules (§7) then use the number
of sessions actually analysed, as a proportion (≥ 80%, rounded up), and the exclusion is stated next to every
result.

## 14. Bug-fix policy after the final run (decided 2026-12-20)

After the final run, **only implementation errors** may be fixed: places where the code does not do what the frozen
rule in this file says.
- Each fix is logged in the research log with: what the code did, what the frozen rule says, how it was found, and
  the fix (with its commit).
- The outputs **before and after** the fix are both kept (the earlier run in a `*_v1_invalid` folder, as done for
  `drift_nc`).
- **No rule, threshold, grid, setting, session list or adapter may change.** A change of any of these is not a bug
  fix; if it is wanted, it is a new, dated, non-confirmatory analysis, reported as such next to the frozen one.
- The corrected run's results are the ones reported, with the difference from the earlier run stated (which
  numbers and verdicts changed, and by how much).
