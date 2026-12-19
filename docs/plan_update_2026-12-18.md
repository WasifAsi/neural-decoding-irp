# Plan update — 2026-12-18 (neuroscience-led)

> **Status: ACTIVE since 2026-12-18.** Supersedes `docs/plan_update_2026-12-15.md` (kept for the record).
> **Approval:** on **17 Dec 2026** the mentor (Mr. Fouzul Hassan) approved changing the project from BCI-led to
> **neuroscience-led**, **on condition that the change is backed by evidence**. Every step below therefore
> produces a dated, checkable result (research log + figure/CSV) before the next one builds on it.

## What changes, in one paragraph

Same data, same cleaning rules, same session roles, same frozen calibration subsets. What changes is the
**question**: the project first asks *how* motor-cortex activity drifts across days (and how much of that
drift is not explained by behaviour), then *which parts* of the drift matter for directions left out of
calibration, and only then *when* that drift breaks a decoder that is relearned from incomplete calibration.
The decoder results become the consequence of the neuroscience, not the headline.

## Working title

**How Motor-Cortex Activity Drifts Across Days, and When It Breaks Neural Decoders Under Incomplete Calibration**

Alternative for discussion: *How the Structure of Motor Cortical Drift Constrains Readout Relearning*.

## Research questions

| | Question |
|---|---|
| **RQ1** | How does recorded motor-cortex activity change with time across days, and how much of that change remains after matching movement behaviour? |
| **RQ2** | Which components of that change (shared, cosine, higher-order) predict the activity for directions left out of calibration? |
| **RQ3** | How does drift in the dimensions a fixed linear readout uses relate to errors on omitted directions, beyond the total amount of drift? |
| **RQ4** | How well can information available at calibration time predict harm from relearning, and how much can a restricted update reduce it? |

## Kept and dropped

| Kept (unchanged) | Dropped |
|---|---|
| Data (Chewie CO 2016, Mihili CO 2014) and all cleaning decisions 1–7 in `CLAUDE.md` | Old planner RQ (choosing calibration directions, old RQ4) |
| Preprocessing / loader (`irp.data`) | Cycle-GAN alignment (old Gate C) |
| Session roles (`irp.sessions`) | |
| Frozen calibration subsets (5,796 rows, tag **`calib-frozen`**) | |
| Prop. 3 maths (`docs/maths_note.md`) and the Gate A result (tag `gate-A`) | |

## Theory predictions — committed before any real-data test

Drift model **M2**: the change of each direction's mean activity is
`Δμ(θ) = b + u cos θ + v sin θ` (shared offset + cosine part), with equal noise per direction mean.
Under M2, fitting the drift from the calibrated directions only and predicting the omitted ones gives these
**omitted-direction error multipliers** (error relative to the noise of one direction mean):

| Calibration set | Prediction |
|---|---|
| spread-4 (every other direction) | **0.75** |
| adjacent-4 block — omitted direction next to the block | **4.34** |
| adjacent-4 block — omitted direction opposite the block | **8.82** |
| 2-direction sets (adjacent or opposite) | **not identifiable** (3 parameters b, u, v from 2 means) |

Second prediction to test: is the drift **gain-aligned** (amplitude change along each electrode's existing
preferred direction) or a **PD rotation**? These are different M2 patterns (u, v parallel vs orthogonal to
the source tuning vector), so they can be told apart.

These numbers are fixed here; real-data results are compared against them, never the other way round.

## New build order

| # | Step | Notes |
|---|---|---|
| 1 | **Audit of the mean signed ΔPD = +6.8°** | Retrospective check (number already seen): pre-written decision rule, within-day split controls, reach-angle check, robustness |
| 2 | **Calibration-geometry check** on the 23 frozen direction sets | Which sets identify M2; check against the multipliers above |
| 3 | **RQ1:** drift vs within-day noise, and behaviour-matched drift | |
| 4 | **RQ2:** drift models M0–M3 (M4 descriptive only) | |
| 5 | **Jango / Spike audit** | Same kind of audit as B3 |
| 6 | `model.py` | Source preprocessing + PCA + ridge decoder |
| 7 | Same-day control feasibility | |
| 8 | `drift.py`: potent/null drift vs **equal-rank random subspaces** | (Kaufman et al. 2014) |
| 9 | Controlled simulation | Extends `simulate.py` |
| 10 | `adapters.py` + `score.py` | |
| 11 | `restrict.py`, **Gate B**, `FROZEN.md` | |
| 12 | Final sessions | Only after `FROZEN.md` |

## Statistics

- **The session is the unit of analysis.** Seeds and nested calibration draws are averaged within a session
  before any across-session statistic.
- **Each animal in its own frame:** Chewie = right hand / left-hemisphere M1; Mihili = left hand /
  right-hemisphere M1 (per the dataset README). Results are not pooled across animals in a shared frame.

## What this update changes in the repo

- `CLAUDE.md`: project title and RQs, build order and "Now" line; 2026-12-15 update marked superseded;
  "Supervisor" → "mentor". All rules unchanged.
- `README.md`: title, status and plan summary.
- No code or results changed.
