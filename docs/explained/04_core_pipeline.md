# Part 4 — The core pipeline: decoder, adapters, harm score and restriction (plain-language explanation)

*Written 20 December 2026, at the end of B5 (plans 11–16). Read this before writing the thesis sections on the
decoder, the adapters, the harm score (RQ2) and the selective penalty (RQ3).*
*Exact numbers and decisions: `docs/research_log.md`, entries of 2026-12-17 ("Calibration subsets drawn and
frozen"), 2026-12-19 ("model.py", "adapters.py part 1/2", "MMD cause control", "Decision: harm scores per
adapter") and 2026-12-20 ("score.py part 1/2", "rule v2", "restrict.py" rule, results and "γ → ∞ limits").
Code: `src/irp/calib.py`, `model.py`, `adapters.py`, `score.py`, `restrict.py`; scripts `scripts/run_*.py`.*

*All real-data results here use only the Chewie source day (2016-09-27) and the 5 development days (09-28,
09-29, 09-30, 10-06, 10-07). No final session and no Mihili session was read.*

---

## 1. The big picture in one paragraph

I built the whole pipeline the project is about. A **decoder** trained on one day turns brain activity into
hand velocity. On a later day it gets much worse (R² falls from 0.72 to 0.10–0.45). **Adapters** use a few
calibration trials to fix it; with all 8 directions calibrated they help in some sessions, but none met the
pre-registered "beats no adaptation in 4 of 5 sessions" test. When only 2 or 4 directions are calibrated, the
simplest adapter (`means`) **helps the calibrated directions but harms the omitted ones in 89% of fits**. The
**harm score** R, derived in Part 2, **predicts which fits are harmful** on real data (AUROC 0.72; its
method-agnostic version R_MA 0.77). But using R as a **penalty** while fitting (the selective penalty) does
**not** beat simply shrinking the update (the RQ3 pilot failed). In short: the score is a good warning light,
but steering by it is not better than braking evenly.

## 2. What the data and methods are

- **Calibration subsets (`calib.py`):** for each target day, calibration trials come from the **first half** of
  the day; the **second half** is the test block. Grid: 1, 2, 4 or 6 trials per direction × 2, 4 or 8
  directions; 2 directions adjacent (45° apart) or opposite (180°); 4 directions adjacent or spread (every other);
  3 paired seeds. Drawn **once** and frozen: 5,796 subsets, SHA-256 704f9e79…; scripts can only read them back.
- **Decoder (`model.py`):** √spike counts → drop channels firing < 1 Hz on the source day → subtract the source
  mean → PCA (40 components) → the scores of the current bin and 3 past bins → ridge regression (α = 100) to the
  2-D cursor velocity. Fitted once on the source day, then **frozen**.
- **Adapter:** a small fix applied to the new day's activity before the frozen decoder. Most adapters here are
  a 16 × 16 matrix A acting on the top 16 PCA scores: z ↦ (I + A) z.
- **Omitted vs represented directions:** with 2 or 4 calibrated directions, the other 6 or 4 are **omitted**.
  Their error is E_O (or "harm" = how much worse than no adaptation); the calibrated ones give E_C.
- **Harm score R:** how much the update changes the predictions for omitted movements, counting mostly the
  parts of the update that calibration could not check well (weak support, weights H_C) and that the decoder
  reads (W). R_MA is the same idea computed only from predictions, so it works for any adapter.

> **Analogy.** Calibration is like tuning a car's steering on the roads you drove today. The adapter learns a
> correction. On roads you did not drive (omitted directions) the correction may make things worse. R estimates
> how much the correction touches things you never tested.

## 3. What I did, in order (the story)

### Step 1 — Freeze the calibration subsets (plan 11)
Every method must be compared on the **same** trials, and the trials must not be chosen after seeing results.
All 23 distinct direction sets (adjacent2 8, opposite2 4, adjacent4 8, spread4 2, all8 1) × 4 budgets × 3 seeds
were drawn once: 276 subsets per session. Seeds are **paired**: with seed k a direction always gets the same
trials, and smaller budgets are nested in larger ones (1 ⊂ 2 ⊂ 4 ⊂ 6). Only trial **metadata** (labels, order)
of final sessions was used, which CLAUDE.md allows before FROZEN.md.

### Step 2 — The source decoder and the cost of doing nothing (plan 12)
Settings were chosen on the source day only, with 5 chronological folds and a "1 standard error" rule (take the
simplest setting close to the best). 39 of 92 channels fire < 1 Hz and were dropped (53 kept).
- Chosen: centre, **k = 40**, **α = 100**; source CV R² **0.715** (RMSE / velocity SD 0.53).
- **No adaptation** on the development test halves: R² **0.10 / 0.45 / 0.33 / 0.34 / 0.27** (+1 / +2 / +3 / +9 /
  +10 days). Every day is far below 0.72, and the loss is not ordered by days.
- On 09-28 the decoder has a constant velocity offset; without it R² would be 0.57. This matches Part 3: most
  drift is a shared offset per electrode.

![Decoder and no-adaptation baseline](../figures/model_baseline.png)

### Step 3 — Adapters with all 8 directions (plan 13 part 1)
Four adapters, all fitted on calibration trials only:
**offset** (shift each channel back to its source mean), **gain_offset** (also rescale each channel),
**mmd** (the matrix A chosen so that the adapted activity looks like the source activity, measured by MMD;
λ0 = 1e-3 chosen on unused calibration trials, never on the test half).

| Test-half R² (r = 6) | none | offset | gain_offset | mmd |
|---|---|---|---|---|
| 09-28 | 0.096 | **0.540** | 0.307 | 0.414 |
| 09-29 | **0.451** | 0.479 | 0.408 | 0.295 |
| 09-30 | **0.334** | 0.134 | −0.240 | 0.065 |
| 10-06 | 0.337 | 0.438 | −0.019 | **0.452** |
| 10-07 | 0.267 | 0.256 | −0.279 | **0.352** |

- **Done-when NOT met** (needed: beat none in ≥ 4 of 5 sessions at every r): offset 3/5, mmd 3/5, gain_offset 1/5.
  Wasif accepted the FAIL as it is (no rule v2).
- Why: on **09-30** an offset fitted on the first half over-corrects the second half (the day changes inside
  itself, Part 3, U5). gain_offset divides by noisy per-channel gains (21–47% hit the clip) and breaks the decoder.

![Adapters, full coverage](../figures/adapters_full_coverage.png)

### Step 4 — FA stabilisation (plan 13 part 2a)
Factor analysis (after Degenhart et al. 2020): find a few shared factors on the source day (k = 4 by the 1-SE
rule), find them again on the new day, align the two using the channels that look stable (32 of 53), and map the
new activity back.
- FA is the **only adapter that improves with more trials**: mean R² 0.355 → 0.398 (r = 1 → 6); 09-28 jumps
  from 0.096 to **0.587**.
- **Done-when NOT met:** 3 of 5 sessions (loses on 09-29 and 09-30). Recorded as it is.

![FA stabilisation](../figures/adapters_fa.png)

### Step 5 — Does the theory hold for the MMD adapter? (MMD re-check and cause control)
Part 2's formula (Prop. 3) was checked for a simple "surrogate" adapter that matches **means**. Does it also hold
for the MMD adapter used on real data? The B4 simulator was re-run with the MMD fit, with Gate A's thresholds:

| check | surrogate (same draws) | MMD 1× source sample | MMD 3× |
|---|---|---|---|
| A3 (harm where expected) | PASS | **FAIL** | — |
| A4 Spearman / slope | 0.993 / 0.951 | 0.547 / 0.090 | 0.586 / 0.063 |
| A5 AUROC | 0.801 | 0.552 | 0.532 |

- **Prop. 3 does NOT hold for MMD.** The MMD fit moves much less (median ‖A0‖ 1.02 vs 3.13) and its harm does
  not follow the formula.
- **Cause control:** tripling the MMD's source sample made things slightly *worse*, not better → **"objective
  cause"**: the MMD objective itself, not a too-small sample.
- **Decision (option A, Wasif):** use R only with a **mean-matching** adapter (where it was validated); use R_MA
  for MMD and FA, after validating it.
- Run note: the first full re-check crashed Windows (out of memory: every worker started 16 maths threads). Fix,
  used in every later run: 1 thread per worker, one saved batch per job, workers chosen to stay under 70% of free
  RAM. Outputs were byte-identical with 1 or 4 workers.

![MMD re-check](../figures/mmd_recheck.png)
![MMD cause control](../figures/mmd_cause.png)

### Step 6 — The harm scores in simulation (`score.py` part 1)
New adapter **`means`**: the closed-form mean-matching fit of the maths note, on real data (A0 = (Ĉ − Ŝ)(Ŝ + λ0′I)⁻¹
in the top 16 PCs). Then R_MA was validated in the simulator.
- **Rule v1** asked for A4 Spearman ≥ 0.9 and A5 AUROC ≥ 0.7 → R_MA **not usable** (surrogate 0.696 / 0.753;
  MMD 0.402 / 0.474).
- But R itself, validated at Gate A, scores only 0.736 on that A4 criterion: A4 tests the harm **formula**, not a
  score. **Rule v2** (written **after** the results and labelled so): A5 AUROC ≥ 0.7 decides; A4 is descriptive.
  → **surrogate R_MA usable (0.753), MMD R_MA not (0.474).** Both verdicts are kept in the log.
- `means` with all 8 directions: mean R² 0.290 / 0.332 / 0.363 / 0.364 (r = 1 / 2 / 4 / 6; none 0.297).

![Score validation in simulation](../figures/score_sim.png)
![Means adapter](../figures/means_adapter.png)

### Step 7 — The harm score on real data (`score.py` part 2, RQ2)
All 1,320 frozen 2- and 4-direction subsets of the 5 development days. R needed two real-data details, both fixed
before running: the decoder's 4 lags are handled **exactly** (tested), and the noise level τ = 0.0153 comes from
the **source day** only.

| | offset | **means** | mmd | fa |
|---|---|---|---|---|
| mean harm (omitted, × V_S) | +0.040 | **+0.395** | +0.059 | +0.061 |
| deterioration frequency | 62% | **89%** | 55% | 63% |
| represented-direction change | −0.143 | −0.152 | −0.092 | −0.059 |

- `means` helps the calibrated directions as much as offset but harms the omitted ones in **89%** of fits.
- **Pre-registered test** (pooled AUROC ≥ 0.7 and session-bootstrap CI lower end > 0.5):
  **R 0.718 [0.632, 0.859] → WORKS; R_MA 0.771 [0.696, 0.901] → WORKS**; also without 09-30 (0.722, 0.777).
  Baselines: ‖A‖ 0.698 [0.438, 0.752] (CI includes 0.5), fewer directions 0.613, no-adaptation error 0.388.
- Per session, R_MA is above 0.5 in every session (0.67–0.93), so it is not only a between-session effect.

![Harm score on real data](../figures/score_real.png)

### Step 8 — Using the score as a brake (`restrict.py`, RQ3 pilot)
The selective penalty adds γ·R(A) to the `means` fit (eq:fitg). Because R is quadratic in A, the fit has an exact
closed form (one 256 × 256 linear system; tested: γ = 0 gives A0, larger γ never raises R). It was compared with
**equally tuned** controls: no adaptation, A0, a stronger ridge (fixed λ0), **uniform shrinkage ρ·A0**, and two
single-ingredient penalties (support-only, sensitivity-only). Every grid value was chosen by leave-one-session-out
on the other 4 sessions.

| (means over held-out sessions) | E_O (omitted) | E_C (represented) |
|---|---|---|
| none | 1.227 | 1.227 |
| A0 | 1.506 | 1.106 |
| shrinkage ρA0 | 1.234 | 1.218 |
| **selective A_γ** | **1.295** | **1.134** |
| support-only | 1.296 | 1.126 |
| sensitivity-only | 1.276 | 1.159 |

- **Pilot criterion FAIL:** E_O(selective) − E_O(shrinkage) = **+0.061 [−0.056, +0.160]** (should be < 0 with the CI
  below 0); without 09-30 +0.029 [−0.098, +0.136]. The E_C part passed (ratio 0.93). Wasif **accepted the FAIL**:
  no rule v2, no wider grid.
- The penalty does cut R (to ~1.5% of A0's) and is far better than A0 (−0.21), but not better than not adapting.
- All three penalties chose the **largest** γ in every session: more braking was always better.
- spread4 is the only layout where the penalty beats shrinkage and no adaptation (1.210 vs 1.225 / 1.227).

![restrict.py](../figures/restrict.png)

### Step 9 — Why the brake fails (limits and trade-off curves, descriptive)
- **γ → ∞ limit = no adaptation**, for all three penalties, in every fit (difference ~1e-12). The penalty only
  allows changes the decoder cannot read, so in the limit predictions do not change at all. H_C changes the
  *path* to the limit, not the end point.
- **Trade-off curves** (E_C against E_O over each grid): against the exact shrinkage curve (101 ρ values), the
  selective curve is **never below** shrinkage, pooled or in any layout. Shrinking A0 evenly is a better use of
  the calibrated-direction gain.

![Trade-off curves](../figures/restrict_tradeoff.png)

## 4. The problems found — summary table

| Problem | How found | Reported elsewhere? | What I did |
|---|---|---|---|
| Adapters beat none in only 3/5 sessions | Pre-registered done-when | — | FAIL accepted; 09-30 traced to a start-of-day transient (Part 3, U5) |
| gain_offset destroys the decoder | Clip diagnostics (21–47% of gains clipped) | — | Reported; not used later |
| Prop. 3 does not hold for MMD | MMD re-check (A3, A4, A5 fail) | — | Cause control → "objective cause"; option A: R only for mean-matching |
| Windows ran out of memory | First full re-check crashed | — | 1 BLAS thread per worker, saved batches, RAM budget; outputs byte-identical |
| Rule v1 asked R_MA to pass a test R also fails | score part 1 (R scores 0.736 on A4) | Same pattern as Gate A v1 → v2 | Rule v2, labelled "written after results"; v1 verdict kept |
| 09-29 / 09-30 have only 1 and 3 harmless means fits | Per-session AUROC | — | Stated as a caveat; per-session AUROC descriptive |
| Selective penalty does not beat shrinkage | Pre-registered RQ3 pilot | Strong-shrinkage baselines are known to be hard to beat (L2-SP) | FAIL accepted; limits and trade-off curves explain why |
| First restrict analysis averaged different fits together | Wrong fit key, noticed after the first run | — | Fixed (one row per fit, asserted); Δ +0.0617 → +0.0612; logged |
| Coarse shrinkage grid gave a false "selective is better" | Curve doubles back in E_C | — | Compared with the exact 101-point curve; two wrong comparisons logged, not reported |

## 5. The resulting pipeline

1. `calib.load_subsets` → frozen calibration trial positions (SHA-256 checked); `calibration_trials` refuses
   test-half trials
2. `model.Decoder` (frozen): √counts → 53 channels → centre → PCA 40 → lags 0–3 → ridge 100
3. `adapters.make(kind, decoder).fit(...).predict(...)` for none / offset / gain_offset / mmd / fa / **means**
4. `score.harm_score_lagged` (R, exact lags, τ = 0.0153, V_S = 0.2249) and `score.r_ma` (R_MA, any adapter)
5. `restrict.fit_penalized` (closed-form A_γ, any quadratic penalty), `fit_limit` (γ → ∞),
   `prediction_change`, `direction_rmse`
6. Runner pattern: one job per session, 1 BLAS thread, batches saved and skipped on re-run, ≤ 70% of free RAM

## 6. What changed compared with my submitted methodology (v5)

- **New adapters:** offset, gain_offset (motivated by the drift-models result) and `means` (the closed-form
  mean-matching fit the theory describes). v5 had A0 by MMD, FA and Cycle-GAN.
- **Scope of R narrowed:** R is used only for mean-matching updates (option A); for MMD neither R nor R_MA
  passed in simulation, so MMD has **no validated harm score**. FA was never simulated.
- **Score validation rule v2** (A5 decides) replaced v1 after the results; both reported.
- **Sensitivity "without 09-30"** added (pre-registered before any harm result).
- **Unchanged:** RQ1–RQ4, the session split, the frozen subsets, the decoder settings rule, the RQ3 criterion
  (and it failed as written).

## 7. Still open

- **Gate B / FROZEN.md (plan 17):** which settings and tests to freeze, given the accepted FAILs (adapter
  done-whens, RQ3 pilot). To decide with the supervisor before any final session is read.
- Whether to keep the selective penalty in the final experiments as a pre-registered negative result, or report
  RQ3 from the pilot only.
- MMD: R and R_MA look near the bar on real data (0.73 / 0.72) although both failed in simulation; a
  pre-registered test or descriptive only?
- R_MA for FA is unvalidated (no simulated FA adapter).
- Cycle-GAN (Gate C) not started.

## 8. Likely viva questions and my answers

- **"Your adapters failed their own test. Why continue?"** — The test asked for a win in 4 of 5 sessions at every
  budget; they won in 3. The failure has a reason I could show (09-30's start-of-day transient), and the project is
  about **harm on omitted directions**, which needs adapters that move the decoder, not perfect ones. I reported
  the FAIL as written.
- **"Why a new `means` adapter?"** — The harm theory (Prop. 3) describes mean-matching updates, and the MMD re-check
  showed it does not describe MMD. `means` is exactly the update the theory is about, so it is the fair test of R.
- **"Isn't rule v2 just moving the goalposts?"** — v1 required R_MA to pass a test that Gate A's own R fails, because
  A4 checks the formula, not a score. v2 is labelled "written after the results", v1's verdict stays in the log,
  and no threshold was changed.
- **"Does the harm score work?"** — As a warning, yes: on 1,320 real fits R has AUROC 0.718 and R_MA 0.771, both
  with session-bootstrap CIs above 0.5, also without 09-30. Simple baselines do worse.
- **"Then why does the penalty fail?"** — Because a big R-penalty's end point is "no adaptation": it removes every
  change the decoder can read. Shrinking the whole update keeps more of the useful part for calibrated directions
  at the same omitted-direction cost. The trade-off curves show selective never beats shrinkage.
- **"Did you tune the controls as hard as your method?"** — Yes: same grid size (13 values), same
  leave-one-session-out rule, same data for every method; the held-out session's test half was never used for
  any choice.
- **"Why are your penalty choices at the edge of the grid?"** — They are, and that is reported. The rule said
  grids are not extended after seeing results; the γ → ∞ limit shows what extending them would give: no
  adaptation, which is still not better than shrinkage.

## 9. Draft thesis paragraph (edit into your own words)

> A velocity decoder (principal components of square-root spike counts with three past bins, ridge regression) was
> fitted on the source session only and frozen; its source cross-validated R² was 0.72, but without adaptation it
> fell to 0.10–0.45 on the five development sessions. With full eight-direction calibration, offset, MMD and FA
> adapters each improved on no adaptation in three of five sessions, so the pre-registered criterion (four of five)
> was not met. With two or four calibrated directions, a closed-form mean-matching adapter improved the calibrated
> directions but worsened the omitted directions in 89% of 1,320 fits. The derived harm score identified these
> harmful fits (AUROC 0.72, session-bootstrap 95% CI 0.63–0.86; the method-agnostic score 0.77, 0.70–0.90), above
> simple baselines and also without the atypical session. Adding the score as a penalty during fitting, however,
> did not reduce omitted-direction error relative to equally tuned uniform shrinkage (difference +0.06, 95% CI
> −0.06 to +0.16), so the pre-registered RQ3 pilot criterion was not met. As the penalty grows, the update converges
> to no change in the decoder's predictions, and its error trade-off never improves on uniform shrinkage.

## 10. Where the proof is

- Plain explanation: this file
- Detailed log with numbers: `docs/research_log.md` (2026-12-17 "Calibration subsets" to 2026-12-20 "restrict.py:
  γ → ∞ limits and trade-off curves")
- Maths: `docs/maths_note.md` (§5 surrogate and Prop. 3; §7 eq:ma and the ε_w units fix)
- Figures: `docs/figures/model_baseline.png`, `adapters_full_coverage.png`, `adapters_fa.png`, `mmd_recheck.png`,
  `mmd_cause.png`, `score_sim.png`, `means_adapter.png`, `score_real.png`, `restrict.png`, `restrict_tradeoff.png`
- Code: `src/irp/calib.py`, `model.py`, `adapters.py`, `score.py`, `restrict.py`; tests in `tests/`; scripts
  `scripts/make_calib_subsets.py`, `run_model.py`, `run_adapters.py`, `run_adapters_fa.py`, `run_mmd_recheck.py`,
  `run_mmd_cause.py`, `run_score_sim.py`, `run_means_adapter.py`, `run_score_real.py`, `run_restrict.py`,
  `run_restrict_tradeoff.py`, `smoke_test.py`
- Commits (merged into `main`): calib 30f1770; model 38b1d7b; adapters part 1 ae9500c; adapters part 2 6aac5a4;
  MMD cause 4c166a2; score part 1 708b41c (rule v2 d9d8a6a); score part 2 4ec1f0c; restrict 718d5a0
