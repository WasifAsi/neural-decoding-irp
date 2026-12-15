# Part 2 — The harm formula and the simulation that checks it (plain-language explanation)

*Written 15 December 2026, at the end of B4 (Gate A passed under rule v2). Read this before writing the
Methodology section on the harm estimate, the simulation study, or the Appendix derivation.*
*Maths and exact definitions: `docs/maths_note.md`. Numbers and decisions: `docs/research_log.md` (entries
"Maths note v2" to "Gate A rule v2 result"). Code: `src/irp/simulate.py`, `scripts/run_gate_a.py`.*

---

## 1. The big picture in one paragraph

My project claims that recalibrating a decoder with only a few movement directions can **quietly harm the
directions that were left out**, and that a formula can **predict** that harm before it happens. Before using
that formula on real monkey data, I had to check it somewhere where I know the right answer. So I built a
**simulator**: fake "brain patterns" where I choose exactly how strongly calibration exercises each pattern,
how much the omitted directions use it, and how the brain drifted between days. Then I checked, with tests fixed
**before** running, that (1) calibration is truly blind to some updates, (2) the harm estimate R means what it
claims, (3) harm appears exactly where the theory says, (4) a formula I derived predicts the size of the harm,
and (5) R picks out harmful updates. The checks passed (Gate A), after one honest correction to how two
pass/fail rules were worded.

## 2. What the method is

- **Patterns, not spikes.** The decoder first squeezes ~92 electrodes into 16 **patterns** (PCA). A fixed
  decoder `W` turns patterns into velocity. On a new day, a small **adapter** `A` (16 × 16) corrects the
  patterns before the decoder. If `A` changes a pattern, the predicted velocity changes by `W A z`.
- **Excitation.** Calibration trials "exercise" each pattern by some amount, λ̄_j. A pattern that the calibrated
  directions barely use is **weakly excited**: the calibration data say little about how to correct it.
- **The harm estimate.**

  R(A) = tr(W A H^{1/2} Q_O H^{1/2} Aᵀ Wᵀ) / (V_S + ε)

  In words: *how much does the update change the omitted directions' predictions, counting only the part of the
  update that calibration did not check?* It multiplies three things, and all three must be large:

| Ingredient | Symbol | Question |
|---|---|---|
| Weak support | H_C | Did calibration leave this pattern unchecked? |
| Omitted use | Q_O | Do the omitted movements use this pattern? |
| Decoder sensitivity | W (with A) | Does changing this pattern move the predicted velocity? |

  Analogy: you re-tune a radio using only two stations. Knobs those stations never exercised could end up
  anywhere, and nobody checked. R asks: *how far did I turn the unchecked knobs, and do the stations I did not
  test depend on them?*

## 3. What I did, in order (the story)

### Step 1 — Read the maths in Methodology v5 and wrote it out plainly
I wrote `docs/maths_note.md`: the formula in words with a 2-pattern example, every symbol in a table, and a
list of things that looked unclear. Two examples of what I found: v5's noise term had **no ridge factor**, and it
was unclear whether `n` (in H_C) means trials **per direction** or **in total**.

### Step 2 — Decided the open points and fixed the tests *before* any code
Decisions (2026-12-15): Gate A checks A1–A6 with CI- and slope-based pass rules; Q_O = uncentred second moment
of the omitted directions' source patterns; `n` = **total** trials; ε = ε_w = 1e-8 × V_S; the MMD version of
the adapter is re-checked later, in `adapters.py`. **R is always computed as on real data**: from the measured,
noisy calibration means, never from the simulator's hidden true values.

### Step 3 — Derived the formula that A4 would test (Proposition 3)
For a simple, exactly solvable version of the adapter fit (matching calibration means to source means, with a
ridge penalty λ0′), I derived what the fit does to each pattern j:

| Effect | Formula | Plain meaning |
|---|---|---|
| Kept correction | ρ_j = λ̄_j / (λ̄_j + s_j + λ0′) | Well-excited patterns get almost all of the needed correction b_j |
| **Shrink (new)** | κ_j = s_j / (λ̄_j + s_j + λ0′) | Noisy calibration means make the fit scale patterns **down**, a systematic bias v5 did not have |
| Noise | v_j, with the ridge factor λ̄_j / (λ̄_j + s_j + λ0′)² | Random error of the fit |

Here s_j = σ_j² / r is the noise in one calibration mean (r = trials per direction). The expected harm is

  E Δ²_O ≈ Σ_j c_j [ v_j − ρ_j(2 − ρ_j) b_j² + 2(1 − ρ_j) b_j κ_j + κ_j² ],  c_j = (decoder use) × (omitted use)

The terms are: **cost** (noise + shrink) minus **gain** (correction recovered). Without the shrink it is exactly
v5's equation. Two side results:
- **`n` should be the total** number of trials (r × |C|): the precision ≈ T · r|C| · λ̄_j / σ_j². A pattern shared by
  all calibrated directions is seen by more trials when more directions are calibrated. (I had first suggested
  "per direction"; the derivation showed Wasif's total was right.)
- **A pattern present only as noise** in calibration (λ̄ = 0 but s > 0) is not harmless: the fit learns to delete it.

### Step 4 — Built the simulator
`simulate.py` works directly in the 16-pattern space (no spikes). The **diagonal system** gives each pattern its
own cosine time course, so excitation, omitted use, noise and drift can be set exactly, one pattern at a time.
The **tuned system** is more realistic: patterns tuned to reach direction (like real neurons), a random full
drift and a random decoder. The code was committed before Gate A was run.

### Step 5 — Ran Gate A (rule v1): FAIL on two checks
| Check | Question | v1 result |
|---|---|---|
| A1 | Is calibration blind to updates on absent patterns? | PASS: objective unchanged (0.0), omitted predictions do change |
| A2 | Does R become "harm from the blind part" in the limit? | **FAIL**: gap 0.40 → 7.2e-6, but not strictly decreasing |
| A3 | Is there harm in weak/used cells and none in absent/unused cells? | **FAIL**: 2 of 24 "zero" cells had mean 4e-32 |
| A4 | Does the derived formula predict the simulated harm? | PASS: Spearman 0.993, slope 0.955 |
| A5 | Does R flag harmful updates? | PASS: AUROC 0.804 |
| A6 | Can calibration tell two drifts apart on a weak pattern? | Descriptive: AUROC drops to 0.58 |

### Step 6 — Found why the two checks failed, and fixed the *wording* (rule v2)
- **A2:** the gap is a signed number that crosses zero near the limit (it shrinks like √ratio), so its size
  dipped and rose slightly (1.7e-5 → 1.9e-5) before falling again. "Strictly decreasing" was the wrong rule.
- **A3:** two cells were exactly zero in theory but came out as 4e-32, which is computer rounding. The rule "CI
  includes 0" has no tolerance for that.

Like Gate N, the rule was not silently changed: **rule v2** was logged as a new dated entry *before* re-scoring,
stating that it fixes a specification oversight and does not change what is tested. Same simulations, same
numbers. Under v2: **A2 PASS** (final gap 7.2e-6 < 1e-3, 56,000× smaller than at the start); **A3 PASS** (24 of 24).
**Gate A PASS (v2)**, tag `gate-A`. Both results are reported.

![A3: harm where predicted](../figures/gate_a_A3_cells.png)
![A4: formula vs simulation](../figures/gate_a_A4_formula.png)
![A5: R flags harmful fits](../figures/gate_a_A5_roc.png)
![A6: weak patterns cannot be identified](../figures/gate_a_A6_identifiability.png)

## 4. The problems found — summary table

| Problem | How found | Reported elsewhere? | What I did |
|---|---|---|---|
| v5's noise term had no ridge factor | Writing the maths note | No | Derived v_j with the factor λ̄_j/(λ̄_j+s_j+λ0′)² |
| v5 assumed zero-mean fit noise; noisy means actually **shrink** the fit | Derivation | Classic "errors-in-variables" effect, not in v5 | Added the κ_j terms to the formula |
| Unclear whether `n` is per direction or total | Maths note | — | Derived: **total**; decided |
| "Zero excitation" was ambiguous: noise-only patterns can harm | Derivation | No | A3 zero cells = fully absent; noise-only reported separately |
| "Zero decoder use" only gives zero harm if the patterns the decoder *does* read are clean | Derivation (term q_j Σ_i w_i 𝒱_ij) | No | A3 design: clean read patterns; noisy case reported separately |
| A2/A3 pass rules too strict (signed gap; rounding zeros) | Gate A v1 run | — | Rule v2, logged before re-scoring; v1 FAIL kept |
| ε_w = 1e-8 × V_S mixes units in R_MA | Checking v5 | — | Noted for `score.py` (not used at Gate A) |

## 5. The resulting method (what `simulate.py` and Gate A do)

1. Build a system: target pattern means (8 directions × 20 bins × 16 patterns), noise, drift A*, decoder W
2. Draw calibration trials: r per direction for the calibrated directions (budget grid of decision 7)
3. Fit the adapter A₀ (closed form; source means taken as exact)
4. Measure the true harm Δ²_O on the omitted directions (population, i.e. infinitely many test trials)
5. Compute R(A₀) as on real data: H_C from the measured noisy means, Q_O and V_S from 30 simulated source
   trials per direction, one fixed τ = 0.08/20
6. Compare: with the formula (A4), with the harm label (A5), and against the theory checks (A1–A3, A6)

## 6. What changed compared with my submitted methodology (v5)

- Proposition 3 now has an explicit derivation (for the means-matching surrogate), with **two new terms** (shrink κ_j)
  and **the ridge factor in v_j**.
- `n` in H_C = **total** calibration trials.
- Q_O defined exactly (uncentred second moment over all trials and bins of the omitted directions).
- R in simulation is computed **as on real data** (noisy means); a noise-corrected variant is only descriptive.
- The MMD version of the adapter is re-checked in the `adapters.py` step, not at Gate A.
- Gate A has explicit, pre-registered pass rules (v1 and v2).
- **Unchanged:** the harm estimate itself (eq:risk), Propositions 1–2, the role of the simulation as a gate.

## 7. Still open

- **Small-N accuracy:** the formula **over-predicts** harm by up to ~1.8× for very weak patterns with 2 calibrated
  directions (0.20 predicted vs 0.11 simulated at r = 6). Likely second-order (d/N) terms. It matters only if
  `score.py` needs exact sizes rather than rankings.
- **Realistic system:** the formula is looser there (Spearman 0.86, slope 1.06), because it is derived for the
  diagonal case.
- **A5 class balance:** 88% of the simulated fits were harmful; AUROC 0.80 must be reported with that.
- Whether `score.py` uses the noise-corrected R (it gave 0.800, about the same as 0.804); a pattern-specific τ.
- ε_w units in R_MA.

## 8. Likely viva questions and my answers

- **"Why should I trust the formula?"** — It was derived first, written down and committed, and only then
  compared with simulations it had never seen: Spearman 0.993 and slope 0.955 over 80 random settings.
- **"You changed the pass rules after failing. Isn't that p-hacking?"** — The v1 failures were a rounding residue
  of 4e-32 in cells that are exactly zero in theory, and a gap that kept shrinking (to 7.2e-6) but not
  monotonically. The fix was logged as a dated v2 before re-scoring; no simulation or number changed, and both
  results are reported. That is the same procedure I used for Gate N, where v2 did *not* rescue the result.
- **"Why simulate in pattern space and not with spikes?"** — The theory assumes a fixed pattern map and decoder.
  Working in pattern space lets me set every quantity in the formula exactly, which a spike simulation would blur.
- **"Is R just measuring how big the update is?"** — No. Update size alone gives AUROC 0.70, and the omitted change
  without the support weighting also gives 0.70; R gives 0.80. The support weighting adds information.
- **"What does A6 show?"** — When a pattern is barely exercised, calibration cannot tell whether it should be turned
  up or down (AUROC 0.58), yet accepting the update harms in one case (+0.455) and not the other (−0.016). No rule
  that only sees calibration data can always decide correctly, which is the motivation for restriction.
- **"Why is n the total number of trials?"** — The information about a pattern grows with every trial that shows
  it; λ̄ already averages over the calibrated directions, so total trials × λ̄ is the right count.

## 9. Draft thesis paragraph (edit into your own words)

> Before applying the harm estimate to recorded data, it was validated in a pattern-space simulation in which
> calibration excitation, omitted-direction use, trial noise and day-to-day drift could be set exactly. For a
> ridge-regularised means-matching surrogate of the adapter, the expected change in omitted-direction squared
> error was derived per pattern: well-excited patterns recover most of the required correction, whereas weakly
> excited patterns contribute fitting noise and a systematic shrinkage caused by noisy calibration means. All
> checks were specified before running. Updates confined to patterns absent from calibration left the fitting
> objective unchanged while altering omitted predictions (Proposition 1), and the harm estimate converged to the
> blind-part change as support became sharp (Proposition 2). Harm appeared in weakly excited, decoder-relevant
> patterns and was absent where patterns were missing or unread. Across 80 random settings the derived expression
> predicted the simulated harm closely (Spearman 0.99, slope 0.96), and the estimate, computed from noisy
> calibration means as it would be on real data, separated harmful from harmless updates (AUROC 0.80, with 88%
> of fits harmful), outperforming update size (0.70). Two pass criteria were corrected in a logged second version
> to tolerate floating-point zeros and a sign-changing convergence gap; the simulations were unchanged. The
> expression over-predicted harm by up to 1.8× for very weakly excited patterns with two calibrated directions.

## 10. Where the proof is

- Plain explanation: this file
- Maths, symbols, derivation, frozen Gate A design: `docs/maths_note.md`
- Detailed log with numbers: `docs/research_log.md` (2026-12-15 entries from "Maths note v2" onward)
- Figures: `docs/figures/gate_a_*.png`
- Code: `src/irp/simulate.py`, tests `tests/test_simulate.py`, gate `scripts/run_gate_a.py`
  (`--rescore v2` for rule v2); outputs `results/gate_a/` (`gate_a.txt` = v1, `gate_a_v2.txt` = v2)
- Branch `feat/simulation`; key commits: `f1e63b1` (maths note v2), `ea2fc52` (Gate A design frozen),
  `98def8f` (code before running), `3e8c1c0` (v1 run: FAIL), `d03d9b1` (rule v2), `51112aa` (v2: PASS, tag `gate-A`)
