# Plan update — 2026-12-15 (ACTIVE)

> **Status: ACTIVE — started 2026-12-15 by Wasif; mentor to be informed with the first results. Gate N decides whether the neural-led paper continues.**
> **Update 2026-12-15: Gate N FAILED (rule v1: 3 of 5; rule v2 with smoothing: 3 of 5) → fallback taken:** phase 3 skipped, continue with `calib.py`; paper stays decoder-led (research log, "Gate N rule v2 result").
> Mentor document: `Neural_Movement_Decoding\Claude outputs\IRP_Plan_Update_for_Mentor.pdf` (outside the repo).

## What changes, in one paragraph

Same data, same cleaning rules, same code, same thesis title and research questions (RQ1–RQ4).
What changes is the **paper** (IEEE EMBS NER 2027, deadline 15 March 2027): besides asking
*whether* adaptation harms omitted directions, it also asks *why*, by analysing the neural
activity itself. Three small analyses are added (A, B, C) and one checkpoint (Gate N). If
Gate N fails, the paper stays decoder-led and the previous order is used.

## The three added analyses

| | Question | Method (short) | Uses the decoder? |
|---|---|---|---|
| **A. Population coverage** | How much of an omitted direction's activity lies outside the space of the calibrated directions? Is the A-vs-B ranking the same on later days? | Trial-averaged trajectories per direction; subtract the calibration set's time-specific mean; PCA on the calibrated directions; coverage = residual sum of squares of the omitted trajectory ÷ its total sum of squares (0 = fully covered). Matched design: two calibration sets that omit the same direction at the same angular distances. Inspired by Elsayed et al. (2016). | No |
| **B. Tuning drift** | Does each electrode's preferred direction shift over days, and is the shift uneven across directions? | Cosine fit per electrode per session: rate = b0 + b1·cos θ + b2·sin θ; preferred direction = atan2(b2, b1); keep electrodes above a pre-set R² cut-off. Georgopoulos et al. (1982). | No |
| **C. Where drift lands** | Does day-to-day change fall in the dimensions the decoder reads ("potent") or in silent ones ("null")? | Source decoder's read-out directions = potent space; split the change in trial-averaged activity between days into potent and null parts; compare the potent share with chance. Kaufman et al. (2014); here "potent" is defined by the decoder, not by muscles. | Yes (source decoder only) |

## Proposed order

| Phase | Dates | Branch | Work | Done when |
|---|---|---|---|---|
| 0 | 15–20 Dec | `feat/data-audit`, then `feat/trajectories` | Budget grid agreed and written into `CLAUDE.md`; merge `feat/data-audit`; `src/irp/trajectories.py` (trial-averaged trajectories per direction, balanced trial counts) + tests | Clean data on `main`; trajectories tested |
| 1 | 21–24 Dec | `feat/tuning` | **B:** `src/irp/tuning.py` + tests, development sessions only | Plot of preferred-direction shift |
| 2 | 25 Dec–3 Jan | `feat/coverage` | **A pilot:** `src/irp/coverage.py` + tests; one development day; split-half reliability | **Gate N** decided (tag `gate-N`) |
| 3 | 4–17 Jan | `feat/coverage` | Dated "Neural analysis" entry in `FROZEN.md` first; then A on final Chewie sessions, shuffle control, Mihili | Neural-result figures |
| 4 | 18 Jan–7 Feb | `feat/calib`, `feat/model`, `feat/adapters`, `feat/score` | First part of the existing B5: `calib.py`, `model.py`, `adapters.py`, `score.py` (unchanged plan items) | No-adaptation baseline + adapter results |
| 5 | 8–21 Feb | `feat/drift` | **C** in `drift.py` (already planned there for principal angles) + harm test: two matched calibration sets per omitted direction, ΔRMSE vs no adaptation, does coverage predict the worse set | Decoder-result figure |
| 6 | 22 Feb–1 Mar | — | Behaviour-only baseline, sensitivity (dimension, FA alignment), session-level bootstrap, gap re-check | Results final |
| 7 | 1–12 Mar | — | Write 6-page paper, co-author review, submit before 15 Mar | Submitted |
| 8 | 13 Mar–Apr | `feat/simulation`, `feat/restrict`, ... | B4 maths + simulation (Gate A), `restrict.py` (RQ3), remaining B5/B6 items, thesis | Thesis submitted |

## Gate N and fallback

**Gate N (end of phase 2):** on one development day, split the trials into two halves. Does the
coverage score rank the two calibration sets the same way in both halves?

| Result | Next |
|---|---|
| Pass | Continue this order; paper leads with the neural question |
| Fail (after checking trial counts, alignment, number of PCA components) | Skip phase 3; continue from phase 4; paper stays decoder-led; B and C can stay as supporting results |
| Mentor/supervisor prefer the previous order | Go back fully to the `CLAUDE.md` build order (B4 → B5 → B6); A, B, C become optional thesis extras |

Nothing is lost on fallback: `trajectories.py`, the clean data and the phase-4 decoder code are
needed by the previous plan anyway.

## Rules that do not change

- Chronological splits and session roles; final sessions untouched until settings are frozen in `FROZEN.md`.
- All cleaning decisions 1–6 in `CLAUDE.md`.
- One branch per step, tests per module, research-log entry per step, plain-language explanation per phase.
- Linear/regression pipeline before any deep learning.

## Open questions for mentor / supervisor

1. ~~Budget grid: proposal {1, 2, 4, 6} trials per direction × {2, 4, 8} directions.~~ — decided 2026-12-15, see CLAUDE.md decision 7
2. Is it OK for the paper to lead with the neural question while the thesis stays unchanged?
3. NER co-author rule (a co-author who agrees to review, with at least second-year graduate experience and two relevant peer-reviewed first/corresponding-author papers): who qualifies?
4. Order of B4: after the paper (proposed) or before the decoder work (paper loses ~2 weeks)?

## If approved, then update

- `CLAUDE.md`: replace the build-order table with this order; add Gate N to the tags; mark this file **Approved (date)**.
- `README.md`: Status table and Layout (new modules).
- `docs/explained/`: decide the numbering (e.g. `02_neural_analysis.md`).
