# Part 5 — The experiments: Study 1 final results, exploratory analyses, Studies 2 (Jango) and 3 (Spike) (plain-language explanation)

*Written 21 December 2026, at the end of B6 (plans 17–21 and Study 2). Read this before writing the thesis
Results and Discussion chapters.*
*Exact numbers and decisions: `docs/research_log.md`, entries of 2026-12-20 ("Final-session checks", "Final runs,
Plan A", "Final runs, Plan B", the four "EXPLORATORY" entries) and 2026-12-21 (all "Study 2" entries, ending with
"Study 2 final run"). Frozen rules: `FROZEN.md` (Study 1, frozen 2026-12-20, tag `gate-B`) and `FROZEN_v2.md`
(Study 2, frozen 2026-12-21, tag `study2-frozen`).*

*Every number below is copied from the research log. Nothing here is new.*

*Updated 29 December 2026: Study 3 (Spike) and the later exploratory checks are at the end, from "Update
2026-12-29". Section U11 says which statements in the older part have changed.*

---

## 1. The big picture in one paragraph

After freezing every setting (FROZEN.md), I ran the whole pipeline once on the **final** sessions: 6 later Chewie
days and 10 Mihili days. **Plan A** (what drift looks like) replicated well: drift is far above noise, is not
explained by behaviour and is mostly a gain change. **Plan B** (harm and the harm score) was mixed. The `means`
adapter harmed the omitted directions in most fits in both monkeys (82% and 73%). The harm score **predicted
harm on Chewie but not on Mihili**. The stronger v5 claim (the support weighting beats a plain "how much did the
prediction change" measure U) **failed everywhere**. The selective penalty **failed RQ3** in both monkeys. So
**2 of 10** confirmatory tests passed. Exploratory analyses afterwards showed that the **layout** of the calibrated
directions matters a lot: "every other direction" (spread4) is much safer than four neighbours (adjacent4). That
was not a test in Study 1, so I made it the primary test of a second, pre-registered study on a **new monkey and
task** (Jango, isometric wrist). There, **all 15 tests passed**, including the layout test (H1), the harm scores
(H4a, H4b) and the drift replication (H5).

## 2. What the data and methods are

- **Study 1 final sessions.** Chewie 10-11, 10-12, 10-13, 11-02, 11-03, 11-04 (against source 2016-09-27) and
  Mihili 02-11 … 03-07, 10 days (against its own source 2014-02-03). Settings exactly as in FROZEN.md. Verdicts
  need ≥ 5 of 6 (Chewie) or ≥ 8 of 10 (Mihili) sessions.
- **Plan A** = the drift analyses from Part 3 (drift size vs noise, drift models M0–M3, potent share, PD shift,
  within-day drift). **Plan B** = adapters, harm, the harm scores (RQ2) and the selective penalty (RQ3).
- **The 10 confirmatory tests (FROZEN.md §7).** RQ2 has 2 claims × 2 scores (R, R_MA) × 2 monkeys = 8 tests. RQ3
  has 1 test per monkey = 2 tests. Each test is judged alone, with no multiplicity correction.
  - Claim **2a**: pooled AUROC ≥ 0.7 and the session-bootstrap CI lower end > 0.5.
  - Claim **2b**: AUROC(score) − AUROC(U) with its CI above 0. U is the plain prediction change (R with H_C = I).
- **Exploratory analyses E1–E5**: run **after** the final results. They are labelled exploratory everywhere and
  change no verdict.
- **Study 2 (Jango).** A third monkey, in a different task: isometric wrist force, not reaching. Decoder target =
  2-D force minus the centre-hold baseline. The same frozen decoder settings and calibration grid were used, with
  constants recomputed on Jango's source day (2015-08-01). New rules were frozen in `FROZEN_v2.md` before any
  final Jango data was read.
- **D_s (Study 2 layout test).** For one session, D_s = H(spread4) − H(adjacent4). H is the **direction-balanced**
  omitted-direction harm: the mean over directions, so each omitted direction counts equally. D_s < 0 means
  spread4 harms less.

> **Analogy.** Study 1 is an exam set before the course ended. I passed 2 of 10 questions, and the mistakes
> pointed to a topic (layout) the exam never asked about. Study 2 is a second exam, written in advance, that asks
> about that topic, given in a different classroom (a new monkey and task).

## 3. What I did, in order (the story)

### Step 1 — Freeze, check, flag (plan 17 and FROZEN.md §13, §9)

Gate B passed on development data: the means adapter harmed omitted directions in **88.9%** of fits, with mean
harm **+0.395 V_S** and 5/5 sessions > 0. FROZEN.md was frozen on 2026-12-20 (tag `gate-B`). Only then were the
final sessions opened.

- **Exclusion checks:** all 16 final sessions pass, so none was excluded. Mihili keeps only **38 channels**, so
  k = 38 (FROZEN.md §12 (4)).
- **Staleness flag:** no session flagged. The "without flagged sessions" analysis is therefore the same as the
  main one.

### Step 2 — Plan A on the final sessions (what drift looks like)

| Verdict | Development (≥ 4/5) | Chewie final (≥ 5/6) | Mihili final (≥ 8/10) |
|---|---|---|---|
| Drift exceeds noise (pop / elec / \|ΔPD\|) | YES 5/5, 5/5, 5/5 | **YES** 6/6, 6/6, 6/6 | **YES** 10/10, 10/10; \|ΔPD\| **NO** 4/10 |
| Behaviour explains drift | NO 0/5, 0/5, 3/5 | **NO** 0/6, 0/6, 0/6 | **NO** 0/10, 0/10; \|ΔPD\| **YES** 9/10 |
| M2 beats M1 and M0 | YES 5/5 | **YES** 6/6 | **YES** 10/10 |
| M3 adds little | YES | **NO** (M3 better in 3/6) | **YES** |
| Gain vs rotation | mostly gain | **mostly gain** | **mostly gain** |
| PD shift | shared rotation +7.33° | **not different from noise**, +11.82° [−1.80, +25.48] | **shared rotation −6.40°** [−10.54, −2.70] |
| Potent share | no preference | **no preference** | **no preference** |
| Within-day: calibration goes stale | NO | **NO** 0/6 | **NO** 0/10 |

In plain words, the picture from development mostly holds: drift is big, real and mostly a gain change (the shared
offset is ~90% of it). Two results differ. Chewie's PD rotation is no longer clear, and Mihili's rotation has the
**opposite sign** in all 10 sessions while the reach itself does not rotate.

![Chewie final drift size](../figures/final_chewie_drift_size.png)
![Mihili final PD shift](../figures/final_mihili_pd_shift_audit.png)

### Step 3 — Plan B on the final sessions: the 10 confirmatory tests

| Monkey | Test | Estimate [95% CI] | Verdict |
|---|---|---|---|
| Chewie | 2a R predicts harm (AUROC) | 0.765 [0.700, 0.831] | **PASS** |
| Chewie | 2a R_MA predicts harm | 0.819 [0.761, 0.890] | **PASS** |
| Chewie | 2b R − U | −0.019 [−0.103, +0.113] | FAIL |
| Chewie | 2b R_MA − U | +0.035 [−0.040, +0.168] | FAIL |
| Chewie | RQ3 Δ = E_O(selective) − E_O(shrinkage) | +0.065 [−0.085, +0.201]; E_C ratio 0.910 | FAIL |
| Mihili | 2a R | 0.578 [0.501, 0.681] | FAIL |
| Mihili | 2a R_MA | 0.621 [0.534, 0.728] | FAIL |
| Mihili | 2b R − U | −0.071 [−0.173, +0.043] | FAIL |
| Mihili | 2b R_MA − U | −0.027 [−0.109, +0.071] | FAIL |
| Mihili | RQ3 Δ | −0.011 [−0.098, +0.073]; E_C ratio 0.870 | FAIL |

**2 of 10 pass.** Harm itself is clear (2- and 4-direction fits):

| Adapter | Chewie mean harm | Chewie share harmful | Mihili mean harm | Mihili share harmful |
|---|---|---|---|---|
| offset | −0.043 | 37.8% | −0.200 | 20.1% |
| means | **+0.374** | **82.0%** | **+0.260** | **72.5%** |
| mmd | +0.125 | 61.7% | −0.025 | 47.4% |
| fa | +0.005 | 49.5% | −0.142 | 31.9% |

*Mihili FA uses the frozen stable set B = 32. A first run used B = 23 by mistake; it was fixed under FROZEN.md §14,
and no confirmatory verdict changed (research log 2026-12-21).*

What it means:

- **The harm score works as a warning on Chewie's later days** (as it did on development) but **not on Mihili**.
- **U is as good as the derived scores.** U has AUROC 0.785 (Chewie) and 0.649 (Mihili), so the support weighting
  does not add anything measurable (2b).
- **RQ3 fails, as in the pilot.** The γ → ∞ limits equal no adaptation exactly, and the selective trade-off curve
  is never below the exact shrinkage curve. The "sensitivity-only" control did better than the full selective
  penalty in both monkeys.

![Chewie final scores](../figures/final_chewie_score_real.png)
![Mihili final scores](../figures/final_mihili_score_real.png)
![Chewie final restriction](../figures/final_chewie_restrict.png)

### Step 4 — EXPLORATORY E1–E3 (after the final results)

All of this is **exploratory**: it was done after seeing the results and is not a test.

- **E1, why Mihili differs.** Within single Mihili sessions R_MA still ranks harm fairly well (per-session median
  0.75, like Chewie). The pooled AUROC is low mainly because **Mihili's sessions differ a lot in how harmful they
  are**: the share of harmful fits per session is 0.36–1.00, and no-adaptation R² is 0.01–0.56. Mihili also has
  fewer channels (38), a lower source CV R² (0.647 vs 0.715) and more variance in its top 16 PCs (0.724 vs 0.595).
- **E2, U as a warning.** U is as good as R_MA on Chewie and better on Mihili (per-session median 0.81 vs 0.75),
  and simpler. It fails badly in one session (Chewie 10-11, 0.38).
- **E3, calibration layout.** spread4 was safer than adjacent4 for every adapter in both monkeys. For example,
  means harm frequency is 0.36 vs 0.80 (Chewie) and 0.48 vs 0.68 (Mihili). With 2 directions, opposite2 is safe
  for the offset adapter (harmful in 4% of fits); adjacent2 is the riskiest layout. More trials per direction (r)
  helps only slowly.

![EXPLORATORY E3](../figures/exploratory_e3_layout.png)

**Corrected wording (important).** E3 first said "the geometry prediction holds for harm". That is too strong.
The 19 Dec geometry prediction was about the **variance of a drift estimate** under model M2: in its own words,
"NOT decoder harm". There was **no** pre-declared test of omitted-direction harm by layout. So E3 is an
exploratory observation that *agrees with* the geometry ordering. It does not confirm a prediction.

### Step 5 — EXPLORATORY audit, E4 and E5

- **Read-only audit.** The spread4 vs adjacent4 comparison is balanced by direction at the set level. However,
  harm per fit is **trial-weighted**, and the two families omit different directions. So a **direction-balanced**
  version was needed, and that needs per-direction errors, which had not been saved.
- **E4, severity.** With adjacent or opposite layouts, the means adapter's median harm is 0.18–0.54 V_S, and the
  90th percentile reaches 0.55–1.10 V_S. spread4's median is −0.07 to 0.00. spread4 has lower mean harm than
  adjacent4 in **5/5, 6/6 and 10/10 sessions** for means, offset and fa, and the direction-balanced version keeps
  the same ordering.
- **E5, a mechanism for the offset adapter** (rule written before computing). Layout sets the offset bias almost
  exactly as predicted: Spearman 0.961 / 0.977 / 0.897, all CIs above 0. But within a session the bias does
  **not** explain single-fit harm well enough (ρ ≥ 0.5 in only 3/5, 3/6 and 4/10 sessions). **E5 verdict by its
  rule: NO.** The means adapter has no offset term, so its layout effect has no tested mechanism.

![EXPLORATORY E4](../figures/exploratory_e4_severity.png)
![EXPLORATORY E5](../figures/exploratory_e5_mechanism.png)

### Step 6 — Study 2, phase 1: Jango audit and session roles

The session-role rule was written **before** any Jango file was opened (commit 0bee8e0). A session passes 5 checks;
the key one is ≥ 12 successful trials per direction in each chronological half. Then:

- source = the earliest passing session;
- development = the next 4;
- final = the rest.

- **17 of 20 sessions pass:** source 08-01; development 08-05 to 08-08; **12 final** (08-09, 08-20, 08-24 to
  08-28, 09-05, 09-06, 09-08, 10-29, 11-02). 07-30, 07-31 and 08-31 are excluded.
- **Differences from Study 1:**
  - `tgtDir` is in degrees, and there is no `tgtID`.
  - There is no movement-onset field.
  - The cursor is a linear read-out of force.
  - 85 electrodes are common to all passing sessions.
- **One problem fixed before the roles were written:** my code excluded 08-20 because of a single off-grid trial.
  The rule only asks that labels be readable, so the trial is now dropped and counted instead, and 08-20 passes.

![Jango audit](../figures/jango_audit_counts.png)

### Step 7 — Study 2, phase 2: pipeline and development pilot

- **Decisions (Wasif):**
  - Target = force minus the centre-hold baseline (mean force in [go − 200 ms, go)).
  - Onset = Study 1's rule on cursor speed.
  - Study 1's frozen decoder settings, with constants recomputed on Jango's source day.
  - The same grid and 23 layouts; new subsets drawn once (4,416; SHA-256 dfaa6dd0…).
- **Source decoder:** 85 → **67 channels** kept, k = 40, **source CV R² 0.808** (Chewie 0.715).
- **Pilot (4 development sessions):** the means adapter harms in **81.2%** of fits (mean +0.246 V_S, CI
  [+0.105, +0.387]), so harm is measurable, as in Gate B. spread4 has lower harm than adjacent4 in **4/4 sessions
  for every adapter**.
- **Dry run of the D_s code** on development data: H1 −0.341 [−0.357, −0.320]. This was a code check, not a test.

![Jango pilot](../figures/jango_pilot_harm.png)

### Step 8 — FROZEN_v2 and the 15 tests

`FROZEN_v2.md` was frozen on 2026-12-21 (tag `study2-frozen`) before any final Jango data was read.

| Test | What it asks | Pass rule |
|---|---|---|
| **H1 (primary)** | means: is spread4 less harmful than adjacent4? (D_s) | D_s < 0 in ≥ 10/12 sessions **and** bootstrap CI entirely < 0 |
| H2-offset, H2-fa | the same for offset and fa | the same |
| H3 | offset: opposite2 vs adjacent2 | the same |
| H4a | R_MA (means) predicts harm | pooled AUROC ≥ 0.7, CI lower end > 0.5 |
| H4b | U predicts harm within sessions | median per-session AUROC ≥ 0.7 (≥ 6 sessions needed) |
| H5.1–H5.9 | Plan A replication: the same verdict as Study 1 development | ≥ 10/12 |

**RQ3 is descriptive only** in Study 2. **Sensitivity analyses:** without 10-29 and 11-02 (these come from an
`IsoCO` file, maybe a changed setup), and without sessions flagged as stale.

### Step 9 — Study 2 final run: all 15 tests

The checks came first: all 12 final sessions pass the exclusion checks, and **none is flagged** as stale.

| Test | Estimate [95% CI] | Verdict |
|---|---|---|
| **H1 (primary)** means, spread4 − adjacent4 | **−0.367 [−0.403, −0.332]**, D_s < 0 in 12/12 | **PASS** |
| H2-offset | −0.147 [−0.178, −0.118], 12/12 | PASS |
| H2-fa | −0.113 [−0.140, −0.092], 12/12 | PASS |
| H3 offset, opposite2 − adjacent2 | −0.150 [−0.182, −0.122], 12/12 | PASS |
| H4a R_MA (means), pooled AUROC | 0.754 [0.706, 0.843] | PASS |
| H4b U, median per-session AUROC | 0.882 (12 sessions; range 0.686–0.957) | PASS |
| H5.1–3 drift exceeds noise | YES 12/12 each | PASS ×3 |
| H5.4–6 behaviour explains drift | NO 0/12 each | PASS ×3 |
| H5.7 M2 beats M1 and M0 | YES 12/12 | PASS |
| H5.8 M3 adds little | YES | PASS |
| H5.9 gain vs rotation | mostly gain | PASS |

- **Sensitivity, without 10-29 and 11-02** (need 8 of 10): all 15 still pass. H1 −0.358 [−0.399, −0.320], 10/10;
  H4a 0.723; H4b 0.899.
- **Descriptive:**
  - Pooled harm: means **+0.170 (68.5% harmful)**; offset −0.150 (32.8%); mmd −0.142 (29.0%); fa −0.208 (25.6%).
  - RQ3 (not a test): the criterion as computed is met. Δ = −0.085 [−0.160, −0.017], E_C ratio 0.782.
  - Pure-gain check: not consistent (slope 1.852).
  - **Three days (08-25, 08-26, 08-27) have no-adaptation R² below 0.** There every adapter, means included,
    improves the omitted directions on average.

![Jango final D_s](../figures/final_jango_ds.png)
![Jango final drift size](../figures/final_jango_drift_size.png)
![Jango restriction (descriptive)](../figures/final_jango_restrict.png)

## 4. The problems found — summary table

| Problem | How found | Reported elsewhere? | What I did |
|---|---|---|---|
| Harm score fails on Mihili (2a) | Frozen test | — | FAIL reported; E1 (exploratory) traces it to large differences between sessions |
| Support weighting does not beat U (2b) | Frozen test | — | FAIL reported in both monkeys; U studied in E2 |
| Selective penalty fails RQ3 again | Frozen test | Strong shrinkage is hard to beat (L2-SP) | FAIL reported; in Study 2, RQ3 is descriptive only |
| Mihili PD rotation has the opposite sign | Plan A | — | Reported as is; open question |
| E3 overstated the geometry prediction | Read-only audit | — | Wording corrected: the prediction was about drift-estimate variance, "NOT decoder harm" |
| Pooled harm is trial-weighted and the families omit different directions | Read-only audit | — | E4 direction-balanced version; Study 2 tests use direction-balanced D_s |
| Jango audit excluded 08-20 for one off-grid trial | First audit run | — | Code fixed to match the written rule before roles were set |
| Study 1 FA used B = 23 for Mihili, not the frozen 32 | While writing FROZEN_v2 | FROZEN.md §14 | Re-run with B = 32 (old outputs kept); Mihili FA mean harm −0.116 → −0.142; 10-test table byte-identical |
| Jango rate re-check differs by ≤ 0.16 Hz | §13 check | — | Traced to spikes before the binned frame starts; not a loader error |

## 5. The resulting pipeline

1. `sessions.py` holds all roles (Chewie, Mihili, Jango) and the final-session locks (FROZEN.md, FROZEN_v2.md)
2. Final-session checks: `scripts/run_final_checks.py` (Study 1), `scripts/run_jango_final_checks.py` (Study 2)
3. Plan A scripts with `--monkey` and `--role`; data loaded only through `model.load`
4. Plan B: `run_score_real.session_job` (all adapters and scores); `run_restrict.py`
5. Study 2 layout test: `layout_test.py` (`d_s`, `boot_ci`, `verdict`) and `scripts/run_jango_ds.py`
6. Tables: `scripts/run_confirmatory_table.py` (10 tests) and `scripts/run_jango_table.py` (15 tests + sensitivity)

## 6. What changed compared with my submitted methodology (v5)

- **A second study (Jango)** was added after Study 1's final results. It has its own frozen rules (FROZEN_v2),
  written before any final Jango data was read.
- **Layout is the primary test in Study 2** (H1). In Study 1, layout was only descriptive under RQ1.
- **U** (the plain prediction change) became a test in Study 2 (H4b), because in Study 1 it was as good as R_MA.
- **RQ3 is descriptive only in Study 2.**
- **Unchanged:** the Study 1 verdicts (2 of 10) stand as frozen. RQ4 remains future work. Cycle-GAN was future work for the
  frozen studies; an exploratory test followed later (U9e).

## 7. Still open

- Why the harm score transfers to Chewie and Jango but not to Mihili (E1 points to session-to-session differences).
- How to read Mihili's opposite-sign PD rotation.
- The means adapter's layout effect has no tested mechanism (E5 covers offset only).
- No same-day matched update control exists.
- Jango's three negative-R² days (08-25 to 08-27).
- Whether a per-session AUROC should be the main measure in future work.

## 8. Likely viva questions and my answers

- **"Only 2 of 10 tests passed. Is the project a failure?"** — No. The tests were set in advance, and I reported
  them as they came out. They show where the idea works (harm prediction on Chewie), where it does not (Mihili,
  the weighting, the penalty), and they led to a sharper question that I then tested properly in Study 2.
- **"Isn't Study 2 just fishing after Study 1 failed?"** — Study 2 was designed after Study 1, yes. But its tests,
  session roles and rules were frozen **before** any final Jango data was read, it uses a different monkey and
  task, and every test was reported whatever the outcome. The Study 1 exploratory results are labelled as such.
- **"Did the geometry analysis predict the layout result?"** — Not as a test. It predicted the **variance of a
  drift estimate**, explicitly "NOT decoder harm". The harm ordering agrees with it, which is supporting evidence
  only. The real test of layout and harm is H1 in Study 2.
- **"Why is spread4 safer?"** — For the offset adapter, spread4 cancels both the 1st and 2nd harmonics of the drift
  (E5), so its offset estimate is less biased. For means there is no tested mechanism; I say so.
- **"Why does H4 pass on Jango when 2a failed on Mihili?"** — I do not know yet. The monkey, the task and the target
  all differ. On Mihili, the pooled AUROC was pulled down by large differences in harm level between sessions,
  while ranking within single sessions was fair (E1, exploratory). I report both and do not claim that the score
  works everywhere; this is an open question for the Discussion.
- **"What about 10-29 and 11-02?"** — They may come from a changed setup. The pre-registered sensitivity analysis
  without them gives the same 15 verdicts.

## 9. Draft thesis paragraph (edit into your own words)

> On the final sessions, the drift findings from the development data largely replicated in both monkeys: drift
> exceeded within-day noise, was not explained by behaviour and was dominated by a shared gain change. The
> mean-matching adapter worsened omitted-direction decoding in 82% (Chewie) and 73% (Mihili) of two- and
> four-direction calibrations. Of the ten pre-registered tests, two passed: the derived harm score and its
> method-agnostic version predicted harmful calibrations on Chewie (AUROC 0.77 and 0.82) but not on Mihili (0.58 and
> 0.62); neither beat an unweighted prediction-change measure, and the selective restriction did not beat tuned
> uniform shrinkage in either monkey. Exploratory analyses suggested that spreading calibration directions reduces
> harm. A second pre-registered study in a different monkey and task (isometric wrist force, 12 final sessions)
> confirmed this: with four calibrated directions, spreading them reduced direction-balanced omitted-direction
> harm in all 12 sessions (difference −0.37 V_S, 95% CI −0.40 to −0.33). In the same study the harm score (AUROC
> 0.75) and the unweighted measure (median per-session AUROC 0.88) both predicted harm, and all drift findings
> replicated. All 15 verdicts were unchanged without the two sessions recorded with a different setup.

## 10. Where the proof is

- Plain explanation: this file
- Detailed log with numbers: `docs/research_log.md` (2026-12-20 "Final-session checks" to 2026-12-21 "Study 2
  final run")
- Frozen rules: `FROZEN.md` (tag `gate-B`), `FROZEN_v2.md` (tag `study2-frozen`)
- Exploratory report: `docs/reports/2026-12-20_batch_report.md`; Mihili FA B = 32 comparison:
  `scripts/compare_mihili_fa_b32.py` → `results/final/Mihili/fa_b32_compare.txt`
- Figures: `docs/figures/final_{chewie,mihili}_*.png`, `exploratory_e1`–`e5_*.png`, `jango_audit_counts.png`,
  `jango_pilot_harm.png`, `development_jango_*.png`, `final_jango_*.png`
- Code: `src/irp/sessions.py`, `jango.py`, `layout_test.py`; scripts `run_final_checks.py`,
  `run_confirmatory_table.py`, `run_exploratory*.py`, `run_jango_audit.py`, `run_jango_pilot.py`,
  `run_jango_ds.py`, `run_jango_final_checks.py`, `run_jango_final_b.py`, `run_jango_table.py`
- Commits (merged into `main`): frozen d737ddf; final checks c8dd7e2; Plan A 31bd028; Plan B 00d60d2; exploratory
  46b934e and 765cfe3; Jango audit ae2160e; Jango setup and FROZEN_v2 a181cc6; Jango final 419cf16

---

# Update 2026-12-29 — Study 3 (Spike) and the later exploratory checks

*This part covers 22 to 24 December. It uses the same rules as above: every number is copied from
`docs/research_log.md` (entries of 2026-12-22, 12-23 and 12-24), and nothing here is new. Frozen rules of Study 3:
`FROZEN_v3.md` (frozen 2026-12-22, tag `study3-frozen`).*

## U1. The big picture in one paragraph

Study 2 had confirmed the layout effect in one new monkey, so I asked whether it also holds in a **fourth monkey**
(Spike, isometric wrist task, 8 final sessions). The rules were frozen first again. **All 8 tests passed.** Spread4
harmed the left-out directions less than adjacent4 on all 8 days. I also ran four exploratory checks (E6 before
Study 3, the others after it). They are **not tests**. They say that spread4 makes smaller and better-aimed changes (E6), that the effect does not depend on using
Chewie's decoder settings, that growth with time was shown only for the offset adapter, and that it depends mostly on change
between days. One idea did not work: a "safety gate" that refuses risky updates (NO-GO).

```
The 8 reach directions go round in a circle.   x = calibrated, o = left out

direction   0   45   90   135   180   225   270   315
adjacent4   x    x    x    x     o     o     o     o     four neighbours; one side is never practised
spread4     x    o    x    o     x     o     x     o     every left-out direction sits between two calibrated ones
```

| Study | Monkey | Final sessions | Tests passed | Layout effect, means adapter (D_s) |
|---|---|---|---|---|
| 1 | Chewie | 6 | 2 of 5 | −0.447, 6/6 (exploratory) |
| 1 | Mihili | 10 | 0 of 5 | −0.347, 10/10 (exploratory) |
| 2 | Jango | 12 | 15 of 15 | **−0.367, 12/12 (primary test H1)** |
| 3 | Spike | 8 | 8 of 8 | **−0.405, 8/8 (primary test S1)** |

*Layout was not a test in Study 1. The tests differ between studies, so do not add the counts together.*

## U2. Study 3, phase 1: Spike audit and session roles

The role rule was Jango's, written down **before** any Spike file was opened.

- **13 of 18 sessions pass.** The five failures have too few trials towards 90° and / or 135°.
- Source = 2012-08-22. Development = 08-23, 08-24, 10-15, 10-17. **Final (8)** = 10-18, 10-23, 10-25, 11-05, 11-07,
  11-08, 11-09, 11-12. The final days are 57–82 days after the source.
- 73 electrodes are common to all sessions.

Three things in the files needed a decision before building the pipeline:

| Problem in the files | Decision (Wasif, before any decoder was fitted) |
|---|---|
| Trials are shorter, so a window up to +700 ms leaves enough calibration trials in only 2 of the 8 final sessions | Window is onset −300 to **+600 ms** (18 bins) |
| The vertical force channel is dead on 10-15, 10-17 and 10-18 | Decode **cursor position** minus its centre-hold baseline, on every day |
| Some target entries are corrupted | Drop those trials |

The target distance is 8 on the source day and 7 on all final days. This was accepted and is a limitation.

![Spike audit](../figures/spike_audit_counts.png)

## U3. Study 3, phase 2: the pilot did not meet Gate B

- **Source decoder:** 73 → 59 channels kept, k = 40, source CV R² 0.736.
- **Gate B on development: NOT met.** The means adapter harmed in 66.7% of fits, but the mean harm was above 0 in only
  3 of 4 sessions (4 needed), and the mean was −0.024 [−0.677, +0.393].
- **One day causes this, 08-23.** Over half of its channels fire more than twice as often as the day before, so the
  frozen decoder is pushed far to one side (no-update R² −1.989). Any update then helps. The reason for the jump cannot
  be told from the files.

I did not change the criteria. The consequence was a **narrower study**: Study 3 tests only layout comparisons and the
drift replication, which do not need average harm. Harm prediction on Spike is therefore descriptive only.

![Spike pilot](../figures/spike_pilot_harm.png)

## U4. Study 3 final run: all 8 tests

Need: 7 of 8 sessions (S5.2: 6 of the 7 sessions that can be judged). All 8 sessions passed the exclusion checks.

| Test | What it asks | Result (mean [95% CI]) | Sessions | Verdict |
|---|---|---|---|---|
| **S1 (primary)** | means: is spread4 less harmful than adjacent4? | **−0.405 [−0.439, −0.370]** | 8/8 | **PASS** |
| S2 | the same for offset | −0.158 [−0.192, −0.125] | 8/8 | PASS |
| S3 | is offset + spread4 better than no update? | −0.058 [−0.090, −0.027] | 7/8 | PASS |
| S4-means | is the update better aimed with spread4? | +0.360 [+0.302, +0.423] | 8/8 | PASS |
| S4-offset | the same for offset | +0.276 [+0.211, +0.341] | 8/8 | PASS |
| S5.1 | is drift larger than noise? | ratio 6.93 | 8/8 | PASS |
| S5.2 | is drift **not** explained by behaviour? | 0.996 of it remains after matching | 7/7 | PASS |
| S5.3 | does drift model M2 beat M1 and M0? | +0.0315 | 8/8 | PASS |

*For S3 and S4 the verdict uses only the session count; their intervals are descriptive.*

- **Without 11-08** (sensitivity analysis fixed in advance): all 8 still pass.
- **S3 is the weakest pass.** It passes with exactly the count it needs, and the effect is small. The sign test gives
  p = 0.035 one-sided, with no correction for 8 tests.
- **Descriptive:**
  - The means adapter harmed in 94.5% of the 2- and 4-direction fits (mean +0.380 V_S). With spread4 it was about
    neutral (−0.013).
  - Harm prediction: R_MA pooled AUROC 0.740 [0.650, 0.836]; U median per-session AUROC 0.723.
  - The selective penalty again did not beat uniform shrinkage; here it was worse (+0.079 [+0.046, +0.108]).

![Spike final drift size](../figures/final_spike_drift_size.png)
![Spike restriction (descriptive)](../figures/final_spike_restrict.png)

## U5. EXPLORATORY E6 — why does spread work?

An update is like a **push** on the decoder's output. Pushing costs something, and it pays off only if the push points
towards the true correction. So harm can be split exactly into a **size** part and a **direction** part.

- In Jango, Chewie and Mihili, with both adapters, the answer was **"both"**: spread4 makes smaller **and** better-aimed
  changes.
- The direction part is the larger one in 5 of 6 cases (63–74% of D_s). The exception is the means adapter on Mihili,
  where size gives 67%.
- **Aim** is a separate measure that ignores the size of the push. It is higher for spread4 in every session. Study 3
  then tested aim in advance (S4), and it passed.
- **Safer is not always safe.** Offset + spread4 beats no update in 28/28 sessions, but means + spread4 only in 21/28.

This shows **how** the errors change, not **why** the aim is better.

![EXPLORATORY E6](../figures/exploratory_e6_split.png)

## U6. PILOT — can a safety gate refuse bad updates? NO-GO

The idea: use the update only if U (how much the predictions change) is small. This was tried on development sessions
of Chewie and Jango only.

- The gate stopped the worst damage: mean omitted harm fell from +0.246 to +0.009 (Jango) and from +0.395 to +0.004
  (Chewie).
- But it did this mostly by refusing updates. It accepted only 26.3% and 7.6% of them, and more than half of the
  accepted ones were still harmful.
- By the rule fixed beforehand the verdict was **NO-GO**, so it was not tested on Spike.

In one line: choosing a spread layout **before** calibration helps more than filtering updates **afterwards**.

![Gate pilot](../figures/gate_pilot_policies.png)

## U7. EXPLORATORY — is it only because every monkey used Chewie's settings?

All monkeys used decoder settings chosen on Chewie, like four people wearing glasses made for one of them. Here each
monkey got settings chosen on its own source day.

- Only the number of patterns kept (k) changed: Mihili 40 → 30, Jango 40 → 60, Spike 40 → all. Chewie stayed at 40, so
  Chewie is not an independent check.
- **The layout effect holds for both adapters in all four monkeys.** The mean D_s moves by at most 0.024.

![Own settings](../figures/robustness_tuning.png)

## U8. EXPLORATORY — does the effect grow with days?

Spearman ρ between days since the source day and D_s, over 49 later sessions (below 0 = spread wins by more later):

| Adapter | Mean ρ, all later days | p | Mean ρ, final days only | How to say it |
|---|---|---|---|---|
| offset | −0.67 | 0.0001 | −0.38 (p = 0.017) | It grows with days |
| means | −0.25 | 0.047 | −0.18 (p = 0.171) | **Borderline and not robust. Do not use as a finding** |

Spread4 was better on every one of the 49 later days, from day 1 on.

![Time trend](../figures/time_trend.png)

## U9. EXPLORATORY — is it drift, or just geometry?

If the layout effect were only geometry, it should be just as large when the decoder is trained and calibrated on the
**same day**. I compared two decoders on identical calibration and test trials, over 47 later days:

```
WITHIN : trained on the first half of day t   -> calibrated and tested on day t
ACROSS : trained on the source day            -> calibrated and tested on the same trials of day t
```

Share = same-day effect ÷ across-day effect:

| Monkey | means (primary) | offset |
|---|---|---|
| Chewie | 0.39 [0.27, 0.52] — MIXED | 0.04 |
| Mihili | 0.14 [0.13, 0.15] | 0.08 |
| Jango | 0.19 [0.16, 0.22] | 0.01 |
| Spike | 0.13 [0.09, 0.18] | 0.03 |

**Overall label: mostly day-to-day change.** The advantage is small when little has changed since training, and large
when days have passed. The change is what must be corrected, and the layout decides how well the correction reaches the
directions that were not practised.

**Do not say "neural drift is the cause".** Two days also differ in recording and behaviour. The small same-day part
with the means adapter is real in all four monkeys, and its cause is open.

![Within-day control](../figures/same_day.png)

## U9b. EXPLORATORY — does it only work because the decoder is a straight line?

**The worry:** ridge can only draw straight-line relations. Maybe the layout effect exists only for such a simple decoder.

**The test (29 December, rule written first):** swap ridge for an **MLP**, a small neural network with 32 units that can
also bend. Everything before it stays the same: channels, PCs, calibration trials and updates. It learns on the source
day only and is then frozen.

**Entry check, source day only:** the network had to score at most 0.05 R² below ridge. All four passed, and all scored
higher: Chewie 0.834 (ridge 0.715), Mihili 0.756 (0.647), Jango 0.907 (0.808), Spike 0.852 (0.736).

**Result, means update** (spread-4 minus adjacent-4, below 0 = spread is safer):

| Monkey | Days below 0 | MLP | Ridge |
|---|---|---|---|
| Chewie | 6/6 | −0.407 | −0.447 |
| Mihili | 10/10 | −0.413 | −0.347 |
| Jango | 12/12 | −0.423 | −0.367 |
| Spike | 8/8 | −0.472 | −0.405 |

**Answer:** the effect also holds with this MLP, in all four monkeys. The offset update gives the same labels.

**Be careful:**
- This was expected, because the update happens before the decoder. It is a check, not a new discovery.
- It is one small network, not deep learning in general, and the days had been used before.
- Do not say "the network is better". Without an update on later days it was worse than ridge for Mihili (0.20 against 0.31).
- Spread is still not always safe: with means it did some harm on 2 of 36 days.

![Layout effect, ridge and MLP](../figures/mlp_decoder.png)

## U9c. EXPLORATORY — does it survive a decoder with memory?

**The worry:** ridge and the MLP see only the last 4 time steps (200 ms). Modern decoders also use older signal.

**The test (29 December, rule written first):** swap the decoder for a **GRU**, a small neural network with memory
(32 units). It reads one reach step by step and never sees the future. Everything before it stays the same. It learns on
the source day only and is then frozen.

![What memory means](../figures/gru_rule.png)

**Entry check, source day only:** all four passed, with R² 0.903 (Chewie), 0.850 (Mihili), 0.964 (Jango) and
0.918 (Spike), above both ridge and the MLP.

**Result, means update** (spread-4 minus adjacent-4, below 0 = spread is safer):

| Monkey | Days below 0 | GRU | MLP | Ridge |
|---|---|---|---|---|
| Chewie | 6/6 | −0.513 | −0.407 | −0.447 |
| Mihili | 10/10 | −0.505 | −0.413 | −0.347 |
| Jango | 12/12 | −0.442 | −0.423 | −0.367 |
| Spike | 8/8 | −0.583 | −0.472 | −0.405 |

**Answer:** the effect also holds with this GRU, in all four monkeys. The offset update gives the same labels.

**Be careful:**
- It is a check on days that had been used before, with one small GRU. It is not confirmation.
- Safer is not always safe: with means, spread still did some harm on 6 of 36 days (5 of them Mihili). Neighbouring did
  harm on all 36.
- Do not say "the GRU is the best decoder". On later days without an update it was worst for Spike (R² 0.30, ridge 0.36).
- The GRU can also learn the time since the reach began, like a clock. Both layouts use the same GRU, so comparing them
  stays fair, but its R² may look better than in real-time use.

![Layout effect, ridge, MLP and GRU](../figures/gru_decoder.png)

## U9d. EXPLORATORY — does the drift of the first days tell us about later days?

**The idea:** if drift hits the same directions in the same way every time, past drift could tell us which directions to
calibrate next time. So first ask only: does the pattern come back?

**The test (29 December, rule written first):** for each reach direction, draw one arrow: how the decoder's average
mistake changed since the source day. Eight arrows are the pattern of a day. Take out what all directions share (shift,
shrink, turn). Then compare the average pattern of the earlier days with each later day: 1 = same, 0 = unrelated.

**First check, can we measure it?** Two halves of one day must agree by at least 0.5. Chewie, Mihili and Jango pass.
Spike's earlier days give 0.475, so Spike is CANNOT TELL.

| Monkey | Similarity, earlier with later days | Best wrong match | Label |
|---|---|---|---|
| Chewie | 0.80 | 0.72 | SIMILAR |
| Mihili | 0.77 | 0.54 | SIMILAR |
| Jango | 0.32 | 0.56 | NOT SIMILAR |
| Spike | 0.26 | 0.16 | CANNOT TELL |

**Answer: STOP.** The rule needed 3 similar monkeys and only 2 were. The next step, choosing a neighbouring block from
past drift, was not run.

**Be careful:**
- Do not say "drift is random". In two monkeys the pattern came back weeks later.
- Do not say "drift keeps moving one way" either. All patterns start from one source day, and an unusual source day alone
  could make later days look alike.
- The two similar monkeys did reaching and the other two did the wrist task. We saw this afterwards and cannot say if the
  task is the reason.

![Drift pattern, earlier and later days](../figures/drift_pattern.png)

## U9e. EXPLORATORY — does it survive a deep learning update?

**The idea:** the MLP and GRU changed the *decoder*. This time the *update* changes. A Cycle-GAN is a translator: it
rewrites the new day's signals so they look like day 0. The decoder stays the frozen ridge.

```
new day --> [forger: translate] --> frozen decoder --> movement
                    |
            [detective: real day 0, or translated?]      "cycle" = translate back and get the original again
```

**How many epochs?** Not a guess. It practised on day 0 only, where I damaged the signals myself, so the right answer was
known. Of 200, 400, 800, 1600 and 3200 epochs, 1600 was best. It was locked before any later day was used.

**Pilot (29 December, 13 development days): GO.** It learned from only 24 trials and helped the directions it had seen
on 13 of 13 days.

![Cycle-GAN pilot](../figures/cycle_gan_pilot.png)

**Full test (36 final days, rule written first), all four budgets** (spread-4 minus adjacent-4, below 0 = spread is safer):

| Monkey | Days below 0 | Cycle-GAN | Means | Offset |
|---|---|---|---|---|
| Chewie | 6/6 | −0.483 | −0.447 | −0.194 |
| Mihili | 10/10 | −0.276 | −0.347 | −0.049 |
| Jango | 12/12 | −0.522 | −0.367 | −0.147 |
| Spike | 8/8 | −0.314 | −0.405 | −0.158 |

**Answer:** the effect also holds with this Cycle-GAN, in all four monkeys.

**More trials did not replace missing directions:** the difference was almost the same with 1, 2, 4 or 6 trials per
direction.

**Be careful:**
- It is a check on days that had been used before, with one Cycle-GAN and one setting. It is not confirmation, and not
  "deep learning in general".
- Safer is not always safe: spread still did a little harm on 6 of 36 days (at most 0.08). Neighbouring did harm on 29.
- Do not say "the Cycle-GAN is the best update". With neighbouring directions, the simple offset update harmed the
  skipped directions less.
- The rule of the *pilot* was written while I was out, and I got it afterwards. I approved the rule of the full test
  before it ran.
- It differs from the paper (Ma et al. 2023): no smoothing, fewer trials, and no labelled trials to pick the best epoch.

![Layout effect with a Cycle-GAN](../figures/cycle_gan.png)

## U10. Problems found in this part

| Problem | How found | What I did |
|---|---|---|
| Window too long for Spike | Audit, from trial timing | Window end +600 ms, decided before any decoder |
| Vertical force dead on 3 days | Audit | Cursor position used on every day |
| Gate B not met on development | Pilot | Reported; harm prediction not tested on Spike |
| Study 1's "not explained by behaviour" rule was too easy with 8 sessions | While drafting FROZEN_v3 | Stricter S5.2 rule, written before any matched trial of a final session was counted |
| 10-25 has too few behaviour-matched trials | Count, behaviour only | Not judged for S5.2 (7 judgeable sessions left) |
| The E6 check ignored missing values | My own review | Code fixed; 6,720 of 6,720 fits compared again |
| The p value of the means time trend depends on the random seed | Re-check after computing | Called borderline; not used as a finding |

## U11. What this changes in the sections above

- **§7 "No same-day matched update control exists":** now done (U9).
- **§7 and §8, "The means adapter's layout effect has no tested mechanism":** still no tested **cause**. But the better
  aim is now measured (U5) and was confirmed as a test in Spike (S4-means).
- **§8 "Why does H4 pass on Jango when 2a failed on Mihili?":** still open. Within single days the median AUROC of R_MA
  is above 0.7 in all four monkeys (Chewie 0.858, Mihili 0.752, Jango 0.900, Spike 0.881; descriptive).

**Still open:** the cause of the small same-day effect; why means + spread4 still harms on some days; why the selective
penalty looked good only on Jango.

## U12. Likely viva questions and my answers

- **"How many times did you confirm the layout effect?"** — Twice, as a primary test frozen in advance: Jango (12/12)
  and Spike (8/8). In Chewie and Mihili it was exploratory.
- **"Your pilot on Spike failed. Why did you go on?"** — The pilot failed the condition for testing harm
  **prediction**, so I dropped those tests. Comparing two layouts does not need average harm.
- **"You changed the window and the target for Spike. Is that tuning?"** — No decoder had been fitted when I decided.
  The reasons were trial length and a dead force channel, and both are in the audit.
- **"Is drift the cause of the layout effect?"** — I can say that it depends mostly on change between days. I cannot say
  which change: neurons, recording or behaviour.
- **"Does it only work because your decoder is linear?"** — No. I repeated it with a small neural network (MLP) and
  with a network that has memory (GRU). Each rule was written first, and it held in all four monkeys (exploratory).
- **"Would a deep learning method solve this?"** — Not the one I tried. A Cycle-GAN helped the directions it had seen, but
  4 neighbouring directions still harmed the others on 29 of 36 days. Spread was safer on all 36 (exploratory).
- **"Why 1600 epochs?"** — I chose it on day 0 with made-up damage and locked it before using any later day.
- **"Why not use past drift to choose the directions?"** — I checked first if the drift pattern comes back. It did in two
  of four monkeys, not in one, and one was too noisy to measure. My rule needed three, so I stopped (exploratory).
- **"So is spread calibration always safe?"** — No. It is safer than four neighbours on every final day. With the means
  adapter it can still be worse than no update. With offset it was better than no update on 35 of 36 final days.

## U13. Draft thesis paragraph (edit into your own words)

> A third pre-registered study in a fourth monkey (isometric wrist task, eight final sessions, 57–82 days after the
> source day) repeated the layout comparison. Spreading four calibration directions again reduced direction-balanced
> omitted-direction harm in every session (difference −0.41 V_S, 95% CI −0.44 to −0.37), and all eight tests passed. The
> development pilot had not met the criterion for measurable harm, so harm prediction was reported descriptively only.
> Exploratory analyses showed that updates from spread directions were smaller and better aimed, and that the effect did
> not depend on the decoder settings, and it also held when the ridge decoder was replaced by a small neural network
> or by a recurrent network with memory, and when the update itself was a Cycle-GAN (36 of 36 days each). When the decoder was trained on the same day, the advantage was 13–39%
> (mean-matching) and 1–8% (offset) of its size across days. The advantage therefore depended mostly on change between
> days, although these analyses cannot separate neural drift from changes in recording or behaviour.

## U14. Where the proof is

- Log: `docs/research_log.md`, entries of 2026-12-22 ("E6", "PILOT", all "Study 3"), 2026-12-23 ("own decoder
  settings"), 2026-12-24 ("time trend", "within-day control") and 2026-12-29 ("small neural network", "GRU", "drift check", "Cycle-GAN")
- Frozen rules: `FROZEN_v3.md` (tag `study3-frozen`)
- Code: `src/irp/spike.py`, `study3.py`, `change_split.py`, `gate.py`, `own_settings.py`, `time_trend.py`,
  `same_day.py`, `mlp_decoder.py`, `gru_decoder.py`, `drift_pattern.py`, `cycle_gan.py`; scripts `run_spike_*.py`, `run_exploratory3*.py`, `run_gate_pilot*.py`, `run_robustness_tuning.py`,
  `run_time_trend.py`, `run_same_day.py`, `run_mlp_decoder.py`, `run_gru_decoder.py`, `run_drift_pattern.py`,
  `run_cycle_gan_pilot.py`, `run_cycle_gan.py`
- Results: `results/final/Spike/`, `results/spike_ds/final/`, `results/exploratory3/`, `results/gate_pilot/`,
  `results/robustness_tuning/`, `results/time_trend/`, `results/same_day/`,
  `results/mlp_decoder/`, `results/gru_decoder/`, `results/drift_pattern/`,
  `results/cycle_gan_pilot/`, `results/cycle_gan/`
- **Commit IDs in the older part of this file are old IDs.** Look them up in `docs/commit-map-old-to-new.txt`.
