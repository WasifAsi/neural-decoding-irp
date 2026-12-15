# Part 1 — The data and how I cleaned it (plain-language explanation)

*Written 8 December 2026, updated the same evening after switching the label source to `tgtID`. Read this first when you come back to the project or start writing the thesis Data / Preprocessing chapter.*
*Technical details and exact numbers: `docs/research_log.md` (the entries from "Do TCLA's labels contain the first-of-block errors?" onward describe the final label rule). Code: `src/irp/data.py`, `scripts/`.*

---

## 1. The big picture in one paragraph

My research asks: when a brain decoder is recalibrated on a new day using only a few movement directions, does it secretly get **worse on the directions that were left out**? To study that, every trial must have (1) the correct **brain activity**, (2) the correct **movement (velocity)**, and (3) the correct **direction label** — because the whole study splits trials into "calibrated directions" and "omitted directions". Before building any decoder, I checked the data carefully. I found several problems in the published files — most importantly, that the documented direction field is wrong for about 1 in 10 trials while a second field in the same file is correct — fixed them with fixed rules, and built one tested loader (`data.py`) that cleans every session the same way.

## 2. What the data is

- Two monkeys, **Chewie** (12 sessions, Sep–Nov 2016) and **Mihili** (11 sessions, Feb–Mar 2014), from Ma et al. (2023), Dryad. The sessions are the *baseline* blocks of the curl-field / visuomotor-rotation experiments in Perich et al. (2018).
- **Task:** the monkey holds a handle and moves a cursor from the centre to one of **8 targets** (45° apart, 8 cm away). One reach = one **trial**; one day = one **session** (~240 trials).
- **Recorded:** ~96 electrodes in motor cortex (spike counts every 1 ms) and the cursor position/velocity every 1 ms.
- **Targets are shown in shuffled blocks of 8**: the computer shuffles the 8 directions like a deck of cards, shows all 8, then reshuffles.
- **Each file stores the target direction twice:** in `trial_target_dir` (`tgtDir`, the field the README documents) and as `tgtID` in the trial table.

## 3. What I did, in order (the story)

### Step 1 — Looked inside the files
The files are MATLAB v7.3 (HDF5). Each holds one structure called `xds`. There is no "hand velocity" — only **cursor** position and velocity (`curs_p`, `curs_v`). My methodology said "hand velocity", so the wording must change.

### Step 2 — Drew every reach ("does the cursor go where the label says?")
For each session I drew the cursor path after the go cue, coloured by the target given in `tgtDir`. A healthy session makes a coloured **star**, each colour going to its own target.

![Mihili label shift](../figures/reach_Mihili_20140203_label_shift.png)
![Chewie frame](../figures/reach_Chewie_20161104_frame.png)

What this showed:
- **All 23 sessions make a clean star → the movement data is real and usable.**
- **Chewie's cursor is in strange units:** the star is mirrored, rotated ~133° and ~30× smaller than 8 cm — but identical on all 12 days. (Like a ruler printed backwards in an unknown unit; fine for comparing days, which is what my study does.)
- **The `tgtDir` labels have two systematic errors:** in 3 Mihili sessions (02-03, 02-18, 02-28) every label belongs to the *next* trial; in the other 20 sessions about 11% of trials carry the wrong label.

### Step 3 — Checked the dataset README and other papers
- The README confirms `curs_*` is the screen cursor driven by the handle (encoders in the manipulandum joints). So: **"cursor velocity"** is the correct term.
- README: an electrode with **zero spikes** that day is **left out of the file** → the "same column number" can be a different electrode on different days.
- README says directions are in **degrees** — but `tgtDir` is in **radians**. The documentation is wrong here.
- **No paper using this data that I examined (Ma 2023, FDA, PDA, TCLA, NoMAD, UnSPC) mentions label or unit problems.** Most use no direction labels at all (they score velocity with R², which ignores units).

### Step 4 — Pinned down the `tgtDir` error exactly
In every block of 8 trials, the directions actually reached cover all 8 once. Of the 467 `tgtDir` errors in the 20 unshifted sessions, **464 are the first trial of a block**, and **462 reached exactly the direction missing from that block**. So the error in this field is precise: *the first trial of each shuffled block has the wrong direction written in `tgtDir`.* The movements are fine; only that field is wrong.

### Step 5 — Found the correct label field (`tgtID`)
TCLA (Zhao et al., 2026) groups trials by direction, so I checked their released example data. Their labels had **no** first-of-block errors and **no** shift. They come from the other field, **`tgtID`** in the trial table. Checking `tgtID` against the actual reach in all 23 sessions:

| Field | Trials whose label disagrees with the reach |
|---|---|
| `tgtDir` (documented) | about **470**, plus the 3 shifted sessions |
| `tgtID` (trial table) | **5** (out of ~4,700) |

So the loader now takes labels from **`tgtID`** (direction = (2 − `tgtID`) mod 8), with **no shift correction needed**, and keeps a **safety check**: every label is compared with the actual reach, and the few trials that disagree are dropped (7 in total: the 5 `tgtID` errors plus 2 odd reaches). A whole session would be excluded if its labels did not match its reaches (fit R² ≤ 0.5); none is.

### Step 6 — Chose movement onset and the time window
Monkeys react at different speeds (Chewie ~300 ms after the go cue, Mihili ~370 ms). So I align each trial on the moment the hand actually starts moving. **Onset rule:** find the peak speed in the first second after the go cue, then go back from the peak to the **last moment the speed was below 20% of that peak**. (Going back from the peak means a small early twitch of the hand is ignored.) The window is **300 ms before to 700 ms after onset**: before, because the brain fires before the hand moves; until +700 ms, because 98–100% of reaches finish by then.

![Onset alignment, Chewie](../figures/onset_Chewie_20160927.png)

Because the second half of the window is mostly "holding still", I also pre-specified a second error measure using only the **moving part (onset → +500 ms)**, so harm is not hidden by easy "zero-speed" bins.

### Step 7 — Built and tested the loader (`data.py`)
One function, `load_session`, applies every rule and returns a `Session`:
- **X** = brain activity: trials × 23 time bins (3 history + 20 window, 50 ms each) × electrodes.
- **V** = cursor velocity: trials × 20 bins × 2 (x, y).
- **direction** (0–7, from `tgtID`), trial ids, onset times, and an `is_movement` mask.

**Tests:** 14 tests on small fake files, each with one planted problem: `tgtDir` errors (a shift and wrong first-of-block labels) must change nothing; planted `tgtID` errors must be caught by the reach check; random labels must exclude the session; shuffled electrodes, a time gap and bump trials must be handled. I also deliberately broke each rule (labels from `tgtDir`, no reach check, no session guard, channels by position…) and checked that exactly the matching test failed — proof the tests really catch mistakes.

### Step 8 — Audited all 23 sessions
- **No session excluded.** Labels match reaches in every session (fit R² 0.94–0.99). Session roles match my methodology's Table 4 exactly.
- **Kept trials per session: Chewie 167–239, Mihili 173–224.** (With `tgtDir` it would have been 148–217: the switch recovered almost 500 trials.)
- Electrodes present every day: **Chewie 92, Mihili 94** (matched by name).
- Firing rate changes a lot between days (Chewie 8–16 Hz) — real drift, which is what the project studies.
- **Calibration budget:** calibration may only use the earlier half of each new day. There, the rarest direction has at least **9** trials in every Chewie final session and **6** in every Mihili final session (only Mihili 02-11 is that low; the others have ≥ 8). So "16 / 32 / 64 trials from 2 directions"-type cells that need 16–32 trials per direction are still impossible; a grid of **1, 2, 4 or 6 trials per direction × 2, 4 or 8 directions** works in every final session of both monkeys. (Decided 2026-12-15 — decision 7 in `CLAUDE.md`.)

![Trials per direction](../figures/audit_trials_per_direction.png)

## 4. The problems found — summary table

| Problem | How I found it | Reported by other papers I examined? | What I did |
|---|---|---|---|
| No hand velocity, only cursor | Looking inside the file | They call it "cursor velocity" | Use `curs_v`; change wording |
| Chewie cursor in unknown units (mirrored, rotated, ~30× small) | Reach plots | No | Keep stored units; compare with normalised error (RMSE ÷ source velocity SD) |
| Documented direction field `tgtDir` wrong for ~11% of trials (first of each block of 8) and shifted by one trial in 3 Mihili sessions | Reach plots, block test | No | Use `tgtID` instead (correct in 99.9% of trials), verified against each reach; drop the 7 trials that still disagree |
| Electrodes missing on some days | README | Not discussed | Match by electrode name; keep only those present every day |
| `tgtDir` in radians, README says degrees | Checking values | — | No longer used for labels; noted |
| Bump trials, one corrupt target value (Mihili 02-27) | Inspection | — | Drop bump trials; the corrupt field is not used |

## 5. The cleaning pipeline (what `data.py` does to every session)

1. Read the raw file (1 ms, ~240 trials)
2. Take direction labels from `tgtID`; drop trials whose reach disagrees with the label
3. Keep good trials (rewarded, no bump, valid movement onset)
4. Match electrodes by name (Chewie 92, Mihili 94)
5. Find movement onset (last point before the peak where speed < 20% of peak)
6. Cut the window (−300 … +700 ms) and bin into 50 ms (+3 history bins)
7. Output the Session (X, V, direction, is_movement)

Not in the loader on purpose: square-root transform, standardising and dropping low-firing channels — these are learned from the **source session only**, so they live in `model.py`.

## 6. What changed compared with my submitted methodology (v5)

- "Hand velocity" → **cursor velocity**
- New data rules: labels from `tgtID` verified against each reach; electrodes matched by name
- Channels: 92 (Chewie), 94 (Mihili)
- Trials per session: 167–239 (Chewie), 173–224 (Mihili), not "roughly 200"
- Extra pre-specified metric: movement-period error
- Budget grid: 16/32/64 trials → {1, 2, 4, 6} trials per direction × {2, 4, 8} directions (decided 2026-12-15, decision 7)
- **Unchanged:** 50 ms bins, movement-onset window, chronological splits, session roles (Table 4 confirmed exactly)

Full list for rewriting: `Neural_Movement_Decoding\Thesis_Change_Log.md`.

## 7. Still open

- ~~**Budget grid**~~ — **decided 2026-12-15:** {1, 2, 4, 6} trials per direction × {2, 4, 8} directions (feasible in every final session of both monkeys); see decision 7 in `CLAUDE.md` and the research log entry "Budget grid and session split decided". Supervisor to be informed.
- **Chewie's cursor units** — ask supervisor or the dataset author.
- 92 vs 95 Chewie electrodes — current rule: 92.

## 8. Likely viva questions and my answers

- **"How do you know your direction labels are right?"** — Every label is checked against the direction the cursor actually went. The documented field (`tgtDir`) failed this check for ~11% of trials in a precise pattern (first trial of each block of 8, plus a one-trial shift in three sessions); the trial-table field `tgtID` passed it for 99.9% of trials, so I use `tgtID` and drop the 7 trials that still disagree.
- **"Isn't using the movement to check labels circular?"** — The movement is only used to *verify* labels, with a rule fixed before any decoding; the decoder predicts velocity, not labels; and the errors in `tgtDir` follow the task's block structure, which confirms the cause independently.
- **"Why didn't other papers notice?"** — Most report only velocity R², which uses no labels and ignores units. TCLA, which does use direction labels, took them from `tgtID`, the correct field.
- **"Why movement onset, not the go cue?"** — Reaction time varies by ~250 ms between trials; aligning on onset lines trials up, and the window starts 300 ms before onset because motor cortex activity leads movement.
- **"Chewie isn't in centimetres — is that a problem?"** — The frame is identical on all 12 days, and the study compares days. I report normalised error so the two monkeys are comparable.

## 9. Draft thesis paragraph (edit into your own words)

> Before modelling, every session was audited with a scripted pipeline. Only rewarded trials were kept, and trials with perturbations ("bump" trials) were removed. Plotting each reach against its stored target showed that the movement data were consistent in all 23 sessions, but that the documented target-direction field (`trial_target_dir`) contained systematic errors not reported in previous work using these recordings: the first trial of each block of eight targets carried a wrong direction (about 11% of trials), and in three Mihili sessions the field was offset by one trial. The target identifier in the trial table (`tgtID`) agreed with the reached direction in 99.9% of trials and was therefore used as the label; every label was verified against its reach, and the seven trials that disagreed were removed. Electrodes were matched across sessions by name, keeping those present in every session of an animal (92 for Chewie, 94 for Mihili). Trials were aligned on movement onset and cut from 300 ms before to 700 ms after onset in 50 ms bins. After cleaning, sessions retained 167–239 (Chewie) and 173–224 (Mihili) trials.

## 10. Where the proof is

- Plain explanation: this file
- Detailed log with numbers: `docs/research_log.md`
- Figures: `docs/figures/`
- Code: `src/irp/data.py`, tests `tests/test_data.py`, checks in `scripts/checks/` (`check_tgtid.py` compares the two label fields)
- Branch `feat/data-audit`; key commits: `bce35e4` (first loader), `f5429a5` (first audit), `3c44230` (tgtID check), `bc91623` (loader switched to tgtID), `f912cd2` (audit re-run)
