# Part 3 — The neural analyses: trajectories, tuning drift and coverage (plain-language explanation)

*Written 15 December 2026, after phases 0–2 of the plan update (`docs/plan_update_2026-12-15.md`). Read this
before writing the thesis sections on the neural analyses (Methodology: analyses A and B; Results: tuning drift,
the Gate N outcome).*
*Exact numbers and decisions: `docs/research_log.md` (2026-12-15 entries "Shared helper `irp.trajectories`",
"Tuning drift", "Gate N rule v1", "Coverage pilot and Gate N (rule v1)", "Gate N rule v2" and its result). Code:
`src/irp/trajectories.py`, `src/irp/tuning.py`, `src/irp/coverage.py`, `scripts/run_tuning.py`,
`scripts/run_coverage_pilot.py`.*

---

## 1. The big picture in one paragraph

Before building decoders, I asked two questions about the brain activity itself, using only the source day and
the five Chewie **development** days (never the final test days). **(B) Do electrodes change their preferred
reach direction from day to day?** Yes: by about 12° after 1–3 days and about 21° after 9–10 days, clearly
more than the ~7° measurement noise. So the drift that the adapters must correct is real and grows with time.
**(A) Can I predict, from the activity alone, which set of calibration directions "covers" an omitted
direction better?** The comparison is clearly above chance, but it was **not reliable enough within a day** by
a test I fixed in advance (Gate N): it failed under rule v1 and under the one allowed diagnostic (rule v2,
smoothing). So the paper stays **decoder-led**, and A and B become supporting results.

## 2. What the data and methods are

- **Data:** Chewie, 92 electrodes, √spike counts in 50 ms bins, window −300 … +700 ms around movement onset
  (20 bins), from the loader of Part 1. Source day 2016-09-27; development days 09-28, 09-29, 09-30, 10-06, 10-07.
  Mihili has no development days, so it is not used here.
- **Direction-mean trajectory:** for each of the 8 reach directions, average all its trials → an (8, 20, 92)
  array: one "typical path" through 92-dimensional activity space per direction.
- **Cosine tuning (analysis B):** many motor-cortex electrodes fire most for one reach direction and less for
  others, roughly like a cosine. Fitting `rate = b0 + b1·cos θ + b2·sin θ` gives the **preferred direction (PD)**
  and an R² that says how well the cosine fits.
- **Coverage (analysis A):** take the calibration directions' trajectories and find the k main axes they span
  (PCA). An omitted direction is "covered" if its trajectory lies mostly inside those axes. The score is the
  **share outside** (0 = fully covered, 1 = completely outside).

> **"Electrode-level", not "neuron".** The spikes come from threshold crossings on each electrode, and an
> electrode can pick up several nearby cells. So every result here is about **electrodes (multi-unit
> activity)**, not single neurons. The thesis must say "electrode" or "multi-unit".

## 3. What I did, in order (the story)

### Step 1 — Phase 0: one shared helper for trajectories (`trajectories.py`)
Analyses A, B and C all start from direction-mean trajectories, so I wrote them once and tested them (14 tests):
direction means, balanced random draws (the same number of trials per direction), random split halves (for
Gate N) and the chronological halves of decision 7. On Chewie 09-28 (207 trials) the first five principal
components of the direction means explain **21.2, 20.2, 11.3, 8.6 and 6.8%** of the variance (68.1% together).

![Direction trajectories, Chewie 09-28](../figures/trajectories_Chewie_20160928_001_pc12.png)

What the figure shows: at movement onset the 8 directions spread out in the first two components, mostly in
angular order. They already differ 300 ms **before** the movement (preparatory activity), and after the
movement they all return to a common region. One direction, **270°**, sat near the centre.

### Step 2 — The 270° puzzle: a viewing angle, not a special direction
Was 270° badly represented in the brain? No. Plain PCA spent part of its first two axes on the **time course
that all directions share** (activity rising and falling around movement, whatever the direction). Subtracting
the mean over the 8 directions at each time bin before PCA raised the share of 270°'s distance from the centre
that is visible in PC1–PC2 from **0.52 to 0.77** (90°: 0.12 → 0.69). The distances in the full 92-D space
did not change. Analogy: a statue looks flat from one side and round from another; the statue did not change,
only the viewing angle did. **Consequence:** coverage (Step 5) subtracts the calibration set's mean before PCA.

### Step 3 — Phase 1: fitting cosine tuning per electrode (analysis B)
For each electrode, on each day: average √counts over the movement bins (onset → +500 ms) per trial, fit the
cosine, record PD and R². A "chance" R² comes from 1000 fits with shuffled direction labels.
- Single-trial R² is mostly small: median per session 0.010–0.072; the best electrodes reach 0.72–0.85.
- Chance: 95th percentile 0.030, 99th percentile **0.045**.
- **Noisy fits give noisy PDs:** splitting a day's trials in two, the PD difference between the halves is
  about 92° for R² ≤ 0.03 (pure noise), 16° for R² 0.10–0.15 and 4° for R² > 0.50.

![R² distribution](../figures/tuning_r2_distribution.png)

### Step 4 — Choosing "well-tuned" before looking at drift, then measuring PD change
**Cut-off (decided before the drift results): well-tuned = R² ≥ 0.10 on both days.** Why: it is about 2× the
chance 99th percentile (0.045), and at that level the within-day PD noise is ≤ ~16°, well below the 45°
spacing of the targets. This gives 26–40 well-tuned electrodes per session and **134 electrode pairs** with the
source day.

| Development day | Days after source | Median \|ΔPD\| [25–75%] | Pairs |
|---|---|---|---|
| 09-28 | 1 | 11.6° [7.8–25.8] | 31 |
| 09-29 | 2 | 11.7° [4.3–14.8] | 33 |
| 09-30 | 3 | 13.3° [6.4–24.4] | 26 |
| 10-06 | 9 | 20.2° [6.4–30.5] | 18 |
| 10-07 | 10 | 22.5° [11.8–46.0] | 26 |

- Pooled median 13.2°; mean signed change **+6.8°** (a small shared turn in one direction?). A few electrodes
  change by ~90–120°.
- **Noise reference:** the same comparison between two halves of one day gives a median of **7.2°** (5.1–8.8°
  per session). Every development day is above it.
- **In short: ≈ 12° after 1–3 days, ≈ 21° after 9–10 days, against ≈ 7° noise.** The drift is real and grows
  with time. It is a trend from 5 days only, so it should be reported as such, not as a fitted rate.

![Example electrode](../figures/tuning_curves_example.png)
![PD change histogram](../figures/tuning_pd_change_hist.png)
![PD change vs days](../figures/tuning_pd_change_vs_days.png)

Example: elec42 (stable, R² 0.52–0.68) has PDs of 292°, 281°, 296°, 318°, 293° and 318°. The shape stays the
same and the PD wobbles by up to 26°.

### Step 5 — Phase 2: the coverage comparison (analysis A)
**Question:** for an omitted direction d, which of two calibration sets covers it better? The sets are
**matched**: A = the 4 directions from d+45° to d+180°, B = the 4 from d+180° to d+315°. Both have the same
angular distances to d (45, 90, 135, 180°) and share the opposite direction, so geometry alone cannot favour
either. The score is **D(d) = coverage(A) − coverage(B)**, with the calibration mean subtracted first (Step 2)
and k principal axes. This idea follows Elsayed et al. (2016).

### Step 6 — Gate N rule v1, fixed before computing any reliability
If D(d) is to mean something, it must **replicate within a day**. The rule, written down and approved before
looking:
- Split each day's trials into two random halves with equal trials per direction (11 per half; 8 for 10-07),
  100 times. Compute D for all 8 directions in each half.
- **k = 6**, chosen beforehand as the smallest k capturing ≥ 70% of the calibration variance (k = 6 → 75%).
- A day passes if the median Spearman correlation between the halves is **≥ 0.5** AND the median share of
  directions with the same sign of D is **≥ 0.75** (6 of 8).
- **Gate N passes if ≥ 4 of 5 days pass.** Other k are sensitivity only and cannot turn a FAIL into a PASS. If
  it fails, **one** diagnostic check is allowed, as a new dated rule version, and both results are reported.

### Step 7 — Result v1: FAIL (3 of 5)
| Day | ρ | Sign agreement | Passes |
|---|---|---|---|
| 09-28 | 0.50 | 0.625 | no (sign) |
| 09-29 | 0.81 | 0.750 | yes |
| 09-30 | 0.69 | 0.750 | yes |
| 10-06 | 0.57 | 0.625 | no (sign) |
| 10-07 | 0.83 | 0.875 | yes |

The chance level is ρ ≈ 0 and sign 0.50, so every day is well above chance. But in 09-28 and 10-06 several
directions have D ≈ 0 (sets A and B cover them about equally), and their sign flips from split to split.
Sensitivity (not part of the decision): k = 2: 5 of 5; k = 4: 2 of 5; k = 8: 3 of 5.

![D half 1 vs half 2 (v1)](../figures/coverage_D_half1_vs_half2.png)
![Reliability per session (v1)](../figures/coverage_reliability_per_session.png)

### Step 8 — The one diagnostic (rule v2), and why the "near-tie exclusion" was rejected
The obvious idea from the figure was to judge the sign only on directions whose D is clearly not zero. **Wasif
rejected it:** it would change the test *after seeing which directions failed*. That is choosing the test to fit
the result. Instead, the one allowed diagnostic was **smoothing**: a Gaussian along time with SD 100 ms
(2 bins). This is a standard preprocessing step for trajectory analyses (the dataset's own papers use it), and it
does not depend on which directions or days failed. Everything else stayed identical, and the rule said in
advance: **if v2 fails, take the fallback with no further checks.**

| Day | v2 ρ | v2 sign | Passes |
|---|---|---|---|
| 09-28 | 0.43 | 0.625 | no |
| 09-29 | 0.83 | 0.875 | yes |
| 09-30 | 0.58 | 0.750 | yes |
| 10-06 | 0.55 | 0.625 | no |
| 10-07 | 0.83 | 0.750 | yes |

**v2: FAIL, 3 of 5 again.** Smoothing did not change which days pass. In v2 even k = 2 gives only 3 of 5, so the
v1 k = 2 result was not robust either.

![Reliability per session (v2)](../figures/coverage_reliability_per_session_v2.png)

### Step 9 — The fallback
As fixed in advance: phase 3 (coverage on the final days) is **skipped**, there is no `gate-N` tag, and the
paper is **decoder-led** again. Tuning drift (B) and coverage (A, reported with both gate results) become
supporting results; potent/null drift (C) moves into `drift.py`. Because the harm score depends on the harm
formula, the order was then corrected so that B4 (simulation, Gate A) came before `score.py` (see Part 2).

## 4. The problems found — summary table

| Problem | How found | Reported elsewhere? | What I did |
|---|---|---|---|
| 270° looked "missing" in PC1–PC2 | Trajectory figure | — | Mean subtraction showed a viewing-angle effect (0.52 → 0.77); coverage subtracts the calibration mean |
| Low single-trial R² makes PDs noisy (≈ 92° at R² ≤ 0.03) | Split-half PDs by R² band | Known in the tuning literature | Cut-off R² ≥ 0.10, fixed before the drift results |
| A PD of 0° stored as 360.0 | Unit test | — | `wrap360` |
| Near-tie directions (D ≈ 0) flip sign between halves | Gate N v1 figure | — | Not excluded after the fact; one diagnostic (smoothing) as v2; fallback |
| Coverage not reliable within a day (3 of 5 under v1 and v2) | Gate N | — | Fallback: decoder-led paper; A reported as a negative result |
| Session lists hard-coded in several scripts | Cleanup | — | One module `irp.sessions` (outputs byte-identical) |

## 5. The resulting analyses (what the code does)

1. `trajectories.window_rates`: √counts, optional smoothing, history bins dropped → (n, 20, 92)
2. `trajectories.direction_means` / `split_half_means`: mean per direction, balanced if asked → (8, 20, 92)
3. **B:** `tuning.fit_cosine` per electrode on movement-bin rates → PD, depth, R²; `pd_difference` wraps to
   [−180°, 180°); `run_tuning.py` compares well-tuned electrodes with the source day
4. **A:** `coverage.calib_subspace` (subtract the calibration mean, PCA k axes) → `coverage` (share outside) →
   `coverage_difference` D(d) over `matched_sets`; `split_half_reliability` + `gate_n_session_passes` apply Gate N
5. Development sessions only (`irp.sessions` guards against loading final sessions)

## 6. What changed compared with my submitted methodology (v5)

- **New:** analyses A (coverage) and B (tuning drift), from the plan update of 2026-12-15; C (potent/null)
  added to `drift.py`.
- **New gate:** Gate N (reliability of A), pre-registered; failed under v1 and v2 → A is a supporting,
  negative result, not the lead of the paper.
- Order of work: neural analyses first, then B4 (simulation) before `score.py` (corrected after the fallback).
- **Unchanged:** the decoder-led research questions RQ1–RQ4, the data rules of Part 1, the session split.

## 7. Still open

- Mean signed ΔPD +6.8°: a shared rotation across electrodes rather than independent drift? To look at in
  `drift.py` (potent/null, analysis C).
- Tuning drift on the **final** sessions waits until settings are frozen in `FROZEN.md`.
- Inform the mentor and supervisor: Gate N failed (v1 and v2) → decoder-led paper.
- D(d) per direction differs between days (e.g. 90° near 0 on 09-28/09-29, positive later). This would matter
  only if coverage is revisited.

## 8. Likely viva questions and my answers

- **"Are these neurons?"** — No. They are electrodes (threshold crossings, multi-unit activity). Several cells can
  contribute to one electrode, so I say "electrode-level tuning".
- **"How do you know the PD change is not just noise?"** — Comparing two halves of the *same* day gives a median of
  7.2°. Every development day differs from the source by more (11.6–22.5°), and the change grows with days.
  Noisy electrodes were excluded with a cut-off fixed before looking at drift.
- **"Why R² ≥ 0.10?"** — It is about twice the 99th percentile of shuffled-label R² (0.045), and above it the
  within-day PD noise is ≤ ~16°, well below the 45° target spacing. It was chosen before the drift results.
- **"Gate N failed. Why not just drop the near-tie directions? It would probably pass."** — Because I would be
  changing the test after seeing which directions failed. That would make the pass meaningless. I allowed one
  diagnostic chosen for a reason independent of the failures (smoothing), fixed the consequence in advance, and
  reported both failures.
- **"So is coverage useless?"** — No. The comparison is far above chance in every day (ρ 0.43–0.83 vs ≈ 0). But it
  is not reliable enough within a day, by a standard set beforehand, to lead the paper. It is reported as a
  supporting, partly negative result.
- **"Why was 270° in the centre of your PCA plot?"** — Raw PCA spends axes on the time course shared by all
  directions. After subtracting the across-direction mean, 270° is as visible as the others (0.52 → 0.77 of its
  distance). The full-space distances never changed.
- **"Why only Chewie?"** — Mihili has no development sessions in the pre-registered split, and final sessions are
  not touched before the settings are frozen.

## 9. Draft thesis paragraph (edit into your own words)

> Two neural analyses were run on the Chewie source session and the five development sessions only. First,
> electrode-level directional tuning was estimated by fitting a cosine to the mean square-root spike count over the
> movement period of each trial. Electrodes were included if the fit explained at least 10% of single-trial variance
> in both sessions (about twice the 99th percentile of a label-shuffled null), a threshold fixed before drift was
> examined. Preferred directions changed by a median of about 12° one to three days after the source session and
> about 21° after nine to ten days (134 electrode pairs), compared with a within-session split-half difference of
> 7.2°, indicating genuine drift that grows with time. Second, I tested whether the population activity predicts
> which of two geometrically matched calibration sets better covers an omitted direction. A pre-registered
> reliability criterion (Gate N: median split-half Spearman correlation ≥ 0.5 and sign agreement ≥ 0.75 in at least
> four of five sessions) was not met (three of five sessions), nor after one pre-specified diagnostic change
> (temporal smoothing; again three of five). The coverage comparison was well above chance in every session but not
> reliable enough within a day, so it is reported as a supporting result and the study proceeds with the
> decoder-based analyses.

## 10. Where the proof is

- Plain explanation: this file
- Detailed log with numbers: `docs/research_log.md` (2026-12-15 entries from "Plan update activated" to
  "Gate N rule v2 result")
- Plan and history: `docs/plan_update_2026-12-15.md`
- Figures: `docs/figures/trajectories_*.png`, `tuning_*.png`, `coverage_*.png`
- Code: `src/irp/trajectories.py`, `tuning.py`, `coverage.py`, `sessions.py`; tests in `tests/`; scripts
  `scripts/run_tuning.py`, `scripts/run_coverage_pilot.py`, `scripts/checks/plot_trajectories.py`; viewer notebook
  `notebooks/01_tuning_results.ipynb`
- Commits: phase 0 merged a58807a; phase 1 merged 0c4fe03; Gate N rule v1 c1803f1; v2 rule 573db5d, v2 result
  65fce7f; `feat/coverage` merged f3882c4

---

## Update 2026-12-20 — what the drift analyses added (19–20 December)

*Numbers: `docs/research_log.md`, entries of 2026-12-19 ("ΔPD audit", "Calibration geometry", "Drift size vs
noise", "Drift models M0–M3", "Within-day drift") and 2026-12-20 ("drift.py", "Noise-corrected potent share").
Every analysis below used only the Chewie source day and the 5 development days, and every rule was committed
before its numbers were computed.*

### The short version
Day-to-day drift is **real** (3–8× larger than within-day noise) and **not caused by changed movements**. Most
of it (88–93%) is a **shared offset per electrode** that moves with each electrode's tuning depth, like a change
of gain. A small **shared rotation** of preferred directions (+7°) is real too, but carries little of the
energy. Inside a day the activity changes much less, and calibration from the first half of a day mostly stays
useful (09-30 is the exception: an odd start of the day). The decoder reads the drift **about as much as chance
predicts**: the drift does not hide from the decoder, and it does not aim at it either.

### U1 — Is the +6.8° shared turn real? (ΔPD audit)
The number had already been seen, so this was a **retrospective check** with a rule written first: the shift must
be clearly non-zero, share its sign across sessions, be absent inside a day, and not come from the reach itself.
- Pooled (mean of the 5 session means): **+7.33° [+1.28, +13.29]**; **5 of 5** sessions positive.
- Inside a day (half 2 − half 1): chronological −1.60° [−5.78, +1.68], random split −0.18° [−2.35, +1.86].
  Both include 0, so it is not a within-day trend.
- The reach does not rotate: pooled +0.63°, 9% of the ΔPD.
- **Verdict: "shared rotation (real)".** Caveat: with a channel set fixed on the source day alone it is +2.67°
  [−5.65, +12.72], i.e. not significant. The shift is seen in electrodes that are well tuned on both days.

![ΔPD audit](../figures/pd_shift_audit.png)

### U2 — Which calibration sets can even estimate the drift? (geometry, angles only)
Under a simple drift model (M2: each electrode's change = offset + cosine of direction), the error of the
estimated drift at an omitted direction depends only on the angles of the calibrated directions.
- spread4: multiplier **0.75** for every omitted direction.
- adjacent4: **4.34** next to the calibrated block, **8.82** on the far side.
- 2-direction sets **cannot identify M2** at all (an opposite pair only estimates the offset).
- Even 6 trials per direction in adjacent4 do not beat 1 trial in spread4 on the far side (1.47 vs 0.75).
- Prediction (written first) **held**. These are drift-estimate variances, **not decoder harm**.

![Calibration geometry](../figures/calib_geometry.png)

### U3 — Is the drift bigger than noise, and is it behaviour? (drift size)
Each development day was compared with the source day, against two halves of the same day with matched trial
counts (1,000 random splits).
- Cross-day / within-day ratio: population **4.45–7.97**, per electrode 2.64–4.37, |ΔPD| 1.78–3.30. Above 1 in
  5 of 5 sessions for all three → **"drift exceeds noise": YES**.
- Behaviour barely changes (reaction time 296–305 vs 299 ms; peak speed +1 to +7%). After matching trials on
  peak speed and duration, the excess stays at 97–104% (population / per electrode) → **"behaviour explains
  drift": NO**.
- Timing: the rotation is positive in every window and with peak-speed alignment (+6.9°), but bigger early in
  the movement (0 → +300 ms: +11.6°). So its **size** depends on the window, its **sign and presence** do not.

![Drift size](../figures/drift_size.png)

### U4 — What shape does the drift have? (drift models M0–M3)
Leave-one-direction-out prediction of each electrode's drift, on independent halves:
- **M2 beats M1 and M0** in 5 of 5 sessions (M2 error 0.0093–0.0158; M1 54–111% higher). M3 adds little (mean
  +2.8%).
- Reproducible energy: **shared offset 88–93%**, first harmonic 5.5–10%, the rest about 0.
- Gain vs rotation: in-phase (gain) energy beats quadrature (rotation) in 5 of 5 → **"mostly gain"**.
  Quadrature share 0.05–0.24, larger at 9–10 days (fits U1's small rotation).
- Pure-gain check: slope 0.96 [0.79, 1.21], consistent with a pure gain change (main window only; the early
  window gives 1.46).

![Drift models](../figures/drift_models.png)

### U5 — Does calibration go stale inside a day? (within-day drift)
Each day was cut into 4 blocks of trials in time order.
- **"Within-day drift is important": NO** (2 of 5). The change from block 1 to block 4 is real (3.3–9.6× its
  noise floor) but smaller than the overnight change (ratio 0.20–0.77).
- **"Calibration goes stale": NO** (1 of 5). An offset fitted on block 1 still keeps 71–82% of the best possible
  gain at block 4, except **09-30**.
- **09-30** has a strange **first quarter** (decoder R² by block 0.20 / 0.45 / 0.39 / 0.28): an offset fitted
  there hurts later blocks. Because every 09-30 calibration subset comes from the first half, every harm result
  is reported **with and without 09-30** from then on.
- During the day, channels move slightly **back** towards the source (descriptive).

![Within-day drift](../figures/within_day_drift.png)

### U6 — Does the decoder "see" the drift? (`drift.py`, analysis C)
The decoder reads an 8-dimensional **potent** subspace of the 53 channels (all 4 lags together). The rest (45
dimensions) is **null**: changes there do not change any prediction (tested exactly).
- Potent share of the total drift: **0.145–0.216**. Against random subspaces shaped like normal activity
  (covariance-matched chance), this sits at the 11th–81st percentile → **verdict: "no preference"**.
- For comparison, the decoder reads **0.445** of the source day's normal direction-related activity, but only
  15–22% of the drift. So drift is less "readable" than tuned activity, but no less readable than random
  activity-shaped directions.
- Principal angles: top-16 PCs of each day vs source 42–50°, against 14–18° between two halves of one day. The
  main activity axes change far more than noise.
- Link to harm (5 sessions only): no pattern (Spearman with mean harm 0.00).

![drift.py](../figures/drift.png)

### U7 — The same with noise removed (noise-corrected potent share)
The direction-dependent part of the drift is small and close to the noise level, and noise pulls a share towards
chance. Multiplying two **independent** halves cancels the noise (like measuring a signal twice and keeping only
what agrees).
- Direction-dependent part: **0.291 / 0.291 / 0.318 / 0.366 / 0.417**; above the chance 97.5th percentile only
  in **10-06 and 10-07** (2 of 5) → **"no preference"** (rule needs 4 of 5).
- All 5 sit above the chance median, and the signal is real in 5 of 5 (39–56% of that part's energy, growing
  with days). Descriptively: at 9–10 days the direction-dependent drift leans towards the read-out.
- One implementation fix after the first run: the bootstrap resampled inside each split, which made the CIs ~10×
  too narrow. Fixed (one resample per repetition); point values unchanged; first outputs kept, not reported.

![Noise-corrected potent share](../figures/drift_nc.png)

### What this changes in sections 7–10 above
- §7's open question about the +6.8° turn is **answered**: a small, real shared rotation (U1), mostly a gain-like
  drift otherwise (U4).
- New viva questions:
  - **"Is the drift just the monkey moving differently?"** — No. Behaviour barely changes, and matching trials on
    speed and duration leaves 97–104% of the drift (U3).
  - **"Does the drift avoid the decoder, so adaptation is unnecessary?"** — No. The share the decoder reads is what
    chance predicts (U6, U7); and without adaptation the decoder loses most of its accuracy (Part 4).
  - **"Why report everything without 09-30 too?"** — Its first quarter is unusual (U5), and that quarter is inside
    every 09-30 calibration subset. The rule was fixed before any harm result.
- Commits (merged into `main`): ΔPD audit 945deb9; geometry 756ff7e; drift size de680f9; drift models d4e7e44;
  within-day drift 4162287; `drift.py` 064c393; noise-corrected share 4c4d536.
