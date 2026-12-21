# Batch report, 2026-12-20 — EXPLORATORY (after final results)

Everything here is **EXPLORATORY (after final results)**.
- No confirmatory verdict was changed or re-tested; the 10-test table stays at 2 of 10 PASS.
- FROZEN.md, CLAUDE.md and `results/final/` were only read.
- Jango and Spike were not touched.

## What was done

| Part | What | Branch / commit |
|---|---|---|
| 0 | `feat/exploratory` merged into `main` and pushed (`46b934e`); branch `feat/exploratory-2` created | `main`, `feat/exploratory-2` |
| 1 | Read-only audit of the spread-4 vs adjacent-4 comparison; nothing computed | log entry + this report (`9ecef6d`) |
| 3 rule | E5 rule written and **committed before any E5 number was computed** | `9ecef6d` |
| compute | `scripts/run_exploratory2_compute.py`: per-direction test errors (5 methods × 8 directions) and offset-shift errors for all 21 sessions × 276 frozen subsets | 1,039 s, 5 workers, ≤ 293 MB per worker |
| 2 | E4 harm severity | `scripts/run_exploratory2.py` |
| 3 | E5 mechanism | `scripts/run_exploratory2.py` |

**Check:** the new per-direction errors, pooled the way the frozen run pools them, reproduce every saved harm and represented-direction change. The largest difference is 7e-16, for all four adapters including MMD.

Outputs:
- Data: `results/exploratory2/` (exploratory_e4_*.csv, exploratory_e5_*.csv, exploratory2_summary.txt, exploratory2_checks.csv); batches in `results/exploratory2/batches/`; run log `results/exploratory2_compute.log`.
- Figures: `docs/figures/exploratory_e4_severity.png`, `docs/figures/exploratory_e5_mechanism.png`.

## Part 1 — evidence table (read-only audit)

| # | Question | Answer | Where |
|---|---|---|---|
| 1a | Scope of the 19 Dec geometry prediction | "the error of the estimated drift at an omitted direction is σ²/r · x0ᵀ(XᵀX)⁻¹x0 … spread-4 < adjacent-4 (next to the block) < adjacent-4 (far side) … **This is the variance of a drift estimate, NOT decoder harm.**" | `docs/research_log.md` line 693; repeated in the results entry, line 712 |
| 1b | Predeclared test of omitted-direction harm by layout | **None.** Gate B tests harm pooled over all layouts. RQ1 by layout is descriptive ("No pass/fail"). The 10 confirmatory tests do not involve layout. | `FROZEN.md` lines 21–26 (Gate B), 131, 140–141, 147–149, 246–247; §7 from line 103 |
| 2a | Physical angles (direction k = 45k°, counter-clockwise) | adjacent4 = {45r, 45r+45, 45r+90, 45r+135}°, 8 rotations. spread4 = {0, 90, 180, 270}° and {45, 135, 225, 315}° | `src/irp/calib.py` lines 4–7, 40–46, 53–70; `CLAUDE.md` decision 4 (line 32) |
| 2b | How often each direction is omitted | adjacent4: every direction omitted in 4 of 8 sets. spread4: every direction in 1 of 2. **Equal within each family.** | follows from `calib.py` lines 40–46, 63–70 |
| 2c | Directions and rotations equally weighted? | Every set has 4 r × 3 seeds = 12 fits per session. Within a family, every direction and rotation has equal weight. Families have 8 vs 2 sets (only matters if pooled). **But** harm per fit pools omitted test trials (trial-weighted), and the two families omit **different sets** of directions. | `calib.py` lines 108–120; `scripts/run_score_real.py` line 122 |
| 2d | Same test trials for the same session and omitted direction? | **Yes.** Fixed second chronological half. | `run_score_real.py` lines 85, 102 |
| 3a | offset implementation | shift = equal-weight mean over calibrated directions of (calibration direction mean − source mean of the **same** directions), sqrt-count space, window bins | `src/irp/adapters.py` lines 109–118, 70–72 |
| 3b | means implementation | A0 = (C − S)(S + λ0′I)⁻¹ on direction × bin means in the top 16 PCs, **no offset term**; λ0′ from all 8 source directions | `adapters.py` lines 211–243 |
| 3c | Does the opposite-pair cancellation apply to offset? | **Yes for offset** (the shift is a mean over directions). **Not directly for means** (no separate offset). | as above |
| 3d | Which adapter gave 82% / 73%? | **means** (Chewie final 0.820, Mihili final 0.725) | `results/final/{Chewie,Mihili}/score_real/summary.txt` |
| 4a | How harm is aggregated | Per fit: (trial-weighted omitted test MSE of the adapter − none's) / V_S. Frequency = share of fits with harm > 0 | `run_score_real.py` lines 61–62, 109, 122 |
| 4b | Layouts in the denominator; 8-direction subsets kept out? | adjacent2, opposite2, adjacent4, spread4 pooled. 8-direction fits have no omitted directions and are excluded (`n_dirs < 8`) | `run_score_real.py` line 265 |
| 4c | E3 ordering: averages or every session? | **Averages over all fits.** Per-session ordering added in E4 (below). | `scripts/run_exploratory.py`, `e3()` |
| 4d | Same-day matched update control? | **None.** Only the within-day drift check. The same-day control table has 9 of 40 empty cells. | `docs/research_log.md` lines 862, 889, 898; within-day entries lines 903, 922 |
| 5a | Saved per-direction errors before / after | **None existed** before this batch (now `results/exploratory2/batches/*_dir.csv`) | — |
| 5b | Saved calibrated-direction errors, session, layout, r, seed | Per-fit pooled `rep_*` and `harm_*`: `results/score_real/fits.csv`, `results/final/*/score_real/fits.csv`. Direction-averaged E_O / E_C: `results/final/*/restrict/fits.csv` (means = A0), `results/exploratory/exploratory_eo.csv` | — |
| 5c | Does U need omitted new-day data or labels? | **No.** U uses the fitted A, the decoder and the **source day's** omitted-direction examples. It needs only which directions were calibrated. | `run_score_real.py` lines 96–99, 126–127 |

## Part 2 — E4: how severe is the harm? (plain language)

![E4](../figures/exploratory_e4_severity.png)

**means harms a lot, and it often makes the whole decoder worse, not only the omitted directions:**

| | adjacent2 | opposite2 | adjacent4 | spread4 | all8 |
|---|---|---|---|---|---|
| Chewie dev: median / p90 harm | 0.54 / 0.94 | 0.28 / 0.60 | 0.39 / 0.83 | 0.00 / 0.22 | — |
| Chewie final | 0.46 / 1.10 | 0.33 / 0.73 | 0.31 / 0.99 | −0.07 / 0.27 | — |
| Mihili final | 0.33 / 0.96 | 0.24 / 0.55 | 0.18 / 0.91 | −0.04 / 0.17 | — |
| all 8 directions worse than none (dev / Chewie final / Mihili) | 91 / 86 / 74% | 83 / 81 / 62% | 79 / 62 / 59% | 46 / 32 / 49% | 45 / 29 / 44% |

- Harm is in V_S, the source velocity power; 1.0 = an error as large as the movement itself. The 90th percentile reaches about 1 V_S with adjacent layouts.
- The calibrated directions always gain a little (means benefit 0.03–0.24 V_S). Under adjacent or opposite layouts the omitted-direction loss is larger, so the **overall** error rises in most fits.

**offset is mild on the final sessions, but not on development:** the overall error gets worse in 61% (adjacent2) and 50% (adjacent4) of development fits, versus ≤ 33% of Chewie-final and ≤ 17% of Mihili fits. With spread4 or opposite2 it almost never harms on the final sessions (0–4.6%).

**fa** sits between offset and means.

**mmd** makes the overall error worse in about half of all fits in every layout, including all 8 directions on Chewie final (51%). On Chewie final its calibrated directions get slightly worse with spread4 (−0.013).

**The layout ordering holds in every session**, not only on average:

| Group | means | offset | mmd | fa |
|---|---|---|---|---|
| Chewie development (5) | 5/5 | 5/5 | 4/5 | 5/5 |
| Chewie final (6) | 6/6 | 6/6 | 6/6 | 6/6 |
| Mihili final (10) | 10/10 | 10/10 | 9/10 | 10/10 |

(Sessions where spread4's mean harm is lower than adjacent4's.)

**Direction-balanced version** (Part 1 found that pooled harm is trial-weighted and the two families omit different direction sets): each omitted physical direction is weighted equally within each session. **Same ordering**: spread4 is lowest for every adapter and group, e.g. means harm frequency 0.47–0.51 for spread4 vs 0.62–0.84 for adjacent4.

**More trials per direction help slowly:** means median harm on Chewie final falls 0.40 → 0.25 for r = 1 → 6. Layout matters more than r.

**Check:** "overall error worse" (derived from the saved harm and represented change, trial-weighted) agrees 100% with "test R² below none" for all four adapters.

## Part 3 — E5: does layout cause harm through a biased offset? (plain language)

![E5](../figures/exploratory_e5_mechanism.png)

**Analytic cancellation on the 8-target grid** (mean of the harmonic over the calibrated set, every rotation):

| Layout | 1st harmonic (cos θ, sin θ) | 2nd harmonic (cos 2θ, sin 2θ) |
|---|---|---|
| adjacent2 | does not cancel | does not cancel |
| opposite2 | **cancels** | does not cancel |
| adjacent4 | does not cancel | **cancels** |
| spread4 | **cancels** | **cancels** |
| all8 | cancels | cancels |

**(c) The offset error is what the drift harmonics predict:** Spearman between predicted and observed bias over session × direction set.

| Group | ρ [95% session CI] | Matches? |
|---|---|---|
| Chewie development | 0.961 [0.905, 0.984] | yes |
| Chewie final | 0.977 [0.964, 0.983] | yes |
| Mihili final | 0.897 [0.850, 0.935] | yes |

Mean bias power by layout (V_S): adjacent2 0.031–0.123 > adjacent4 0.017–0.061 > opposite2 0.010–0.014 > spread4 0.003–0.004. For the offset adapter's mean harm, adjacent2 and adjacent4 come above opposite2 and spread4 in every group.

**(d) Across single fits, the offset error explains harm only partly:**

| Group | Sessions with ρ ≥ 0.5 | Rule needs | Median ρ | Explains? |
|---|---|---|---|---|
| Chewie development | 3 of 5 | 4 | 0.70 | no |
| Chewie final | 3 of 6 | 5 | 0.53 | no |
| Mihili final | 4 of 10 | 8 | 0.32 | no |

**E5 verdict, by the rule written before computing: NO.**
- Layout sets the offset bias almost exactly as the harmonic arithmetic says. Spread layouts remove that bias, and the layout ordering of bias matches the layout ordering of offset harm.
- But within a session the bias does not explain which single fits are harmed well enough to pass the rule.
- Other things (trial noise in the calibrated means, how the bias combines with the existing decoder error on each omitted direction) matter about as much.
- This is a mechanism for the **offset** adapter only. means has no offset term, so its layout effect needs another explanation.

## Decisions I made without you (safest option, with reasons)

| # | Decision | Reason |
|---|---|---|
| 1 | Committed the Part 1 audit together with the E5 rule (`9ecef6d`), before computing anything | The rule had to be on record before the numbers; the audit motivated two rule details (offset only; direction balance) |
| 2 | E5 restricted to the **offset** adapter | The audit showed means has no offset term (`adapters.py` lines 219–243), so the cancellation argument applies to offset only |
| 3 | Reference offset b8 = equal-weight mean over 8 directions using **all** calibration-half trials | Closest to "the offset from all 8 directions in the same calibration half"; equal weight matches how the adapter averages directions |
| 4 | Primary bias measure in velocity units (‖G e‖² / V_S, G = frozen decoder's static gain) | Puts bias in the same units as harm; the channel-space ‖e‖² is also saved |
| 5 | Harmonics fitted in the offset adapter's own space (sqrt counts of the kept channels, full window) instead of re-using the drift-models electrode fits | The drift-models step used all 92 electrodes and the 0→+500 ms window; the adapter uses 53 / 38 kept channels and the full window. The same 5-term basis (`irp.geometry.design(…, "M3")`) was used |
| 6 | Thresholds ρ ≥ 0.5, CI low end > 0, ≥ 80% of sessions | Fixed before computing, in line with earlier rules (80% = FROZEN.md §12 (2)); exploratory only |
| 7 | Recomputed per-direction errors for **all four** adapters, including MMD (~17 min) | Needed for the direction-balanced version; validated to 7e-16 against the frozen outputs, so nothing was changed |
| 8 | Overall (all-8) error change derived from the saved harm and represented change (trial-weighted) instead of a new fit | Exact identity (equal bins per trial); checked against R² sign, 100% agreement |
| 9 | Fixed a misleading summary label ("noise-free" → what B_full really is) and the E5 figure's y-scale before reporting | Presentation only; no number changed |
| 10 | Included the 8-direction (all8) subsets in E4's overall-error and calibrated-benefit columns only | They have no omitted directions; harm columns are blank for them, as in the frozen run |

## Problems found

1. **E3 over-stated one point.** "The geometry prediction holds for harm" was an exploratory reading. The 19 Dec prediction covered drift-estimate variance, "NOT decoder harm", and no layout test was predeclared. The thesis must say so.
2. **E3's ordering was average-based.** It is now confirmed per session (table above). This strengthens E3 but was missing.
3. **There is no same-day matched update control.** Harm cannot yet be split into "drift" and "fitting an update at all".
4. **Per-direction errors were never saved by the frozen runs.** They now exist for this exploratory batch only.
5. **MMD makes the overall error worse in about half of all fits**, even with all 8 directions (Chewie final 51%). Worth one sentence in the Discussion.
6. **The offset adapter is not harmless on development data** (overall error worse in 50–61% of adjacent fits), although it is on the final sessions.

## Recommended next step

Write `docs/explained/05_experiments.md`, the plain-language phase document CLAUDE.md lists as next. Use the confirmatory 10-test table as the main result and E1–E5 clearly marked exploratory. Correct problem 1 (E3 wording) in that document, and ask the supervisor about it.
