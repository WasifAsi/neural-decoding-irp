# Part 1 — The data and how I cleaned it (plain-language explanation)

*Written 8 December 2026. Read this first when you come back to the project or start writing the thesis Data / Preprocessing chapter.*
*Technical details and exact numbers: `docs/research_log.md`. Code: `src/irp/data.py`, `scripts/`.*

---

## 1. The big picture in one paragraph

My research asks: when a brain decoder is recalibrated on a new day using only a few movement directions, does it secretly get **worse on the directions that were left out**? To study that, every trial must have (1) the correct **brain activity**, (2) the correct **movement (velocity)**, and (3) the correct **direction label** — because the whole study splits trials into "calibrated directions" and "omitted directions". Before building any decoder, I checked the data carefully. I found several problems in the published files, fixed them with fixed rules, and built one tested loader (`data.py`) that cleans every session the same way.

## 2. What the data is

- Two monkeys, **Chewie** (12 sessions, Sep–Nov 2016) and **Mihili** (11 sessions, Feb–Mar 2014), from Ma et al. (2023), Dryad. The sessions are the *baseline* blocks of the curl-field / visuomotor-rotation experiments in Perich et al. (2018).
- **Task:** the monkey holds a handle and moves a cursor from the centre to one of **8 targets** (45° apart, 8 cm away). One reach = one **trial**; one day = one **session** (~240 trials).
- **Recorded:** ~96 electrodes in motor cortex (spike counts every 1 ms) and the cursor position/velocity every 1 ms.
- **Targets are shown in shuffled blocks of 8**: the computer shuffles the 8 directions like a deck of cards, shows all 8, then reshuffles.

## 3. What I did, in order (the story)

### Step 1 — Looked inside the files
The files are MATLAB v7.3 (HDF5). Each holds one structure called `xds`. **Surprise #1:** there is no "hand velocity" — only **cursor** position and velocity (`curs_p`, `curs_v`). My methodology said "hand velocity", so the wording must change.

### Step 2 — Drew every reach ("does the cursor go where the label says?")
For each session I drew the cursor path after the go cue, coloured by the target the file says. A healthy session makes a coloured **star**, each colour going to its own target.

![Mihili label shift](../figures/reach_Mihili_20140203_label_shift.png)
![Chewie frame](../figures/reach_Chewie_20161104_frame.png)

What this showed:
- **All 23 sessions make a clean star → the movement data is real and usable.**
- **Chewie's cursor is in strange units:** the star is mirrored, rotated ~133° and ~30× smaller than 8 cm — but identical on all 12 days. (Like a ruler printed backwards in an unknown unit; fine for comparing days, which is what my study does.)
- **3 Mihili sessions (02-03, 02-18, 02-28) have labels shifted by one trial:** every reach belongs to the label stored for the *next* trial. Shifting back makes the fit jump from R² ≈ 0.02 to ≈ 0.98.
- **About 11% of trials in the other 20 sessions have the wrong label.**

### Step 3 — Checked the dataset README and other papers
- The README confirms `curs_*` is the screen cursor driven by the handle (encoders in the manipulandum joints). So: **"cursor velocity"** is the correct term.
- README: an electrode with **zero spikes** that day is **left out of the file** → the "same column number" can be a different electrode on different days.
- README says directions are in **degrees** — but the files are in **radians**. The documentation is wrong here.
- **No paper using this data (Ma 2023, FDA, PDA, TCLA, NoMAD, UnSPC) mentions the label or unit problems.** Most only report R² of velocity, which ignores units and never uses direction labels, so they were not affected. TCLA does group trials by direction and used the labels as stored.

### Step 4 — Found the exact cause of the 11% wrong labels
In every block of 8 trials, the directions actually reached cover all 8 once. Of the 467 mislabelled trials, **464 are the first trial of a block**, and **462 reached exactly the direction missing from that block**. (An early version of the check used slightly different rules and counted 471 / 468 / 466; after the cleanup the check uses exactly the loader's rules. 3 further first-of-block trials are 25–32° off their label — probably also mislabelled — but fall inside the loader's 33.75° tolerance and are kept: 3 of ~4,200 trials.) So the bug is precise: *the first trial of each shuffled block got the wrong label written in the file.* The movements are fine; only the name tags are wrong.

### Step 5 — Chose movement onset and the time window
Monkeys react at different speeds (Chewie ~300 ms after the go cue, Mihili ~370 ms). So I align each trial on the moment the hand actually starts moving. **Onset rule:** find the peak speed in the first second after the go cue, then go back from the peak to the **last moment the speed was below 20% of that peak**. (Going back from the peak, instead of forward from the go cue, means a small early twitch of the hand is ignored.) Aligned this way, all reaches line up tightly (see figure). The window is **300 ms before to 700 ms after onset**: before, because the brain fires before the hand moves; until +700 ms, because 98–100% of reaches finish by then.

![Onset alignment, Chewie](../figures/onset_Chewie_20160927.png)

Because the second half of the window is mostly "holding still", I also pre-specified a second error measure using only the **moving part (onset → +500 ms)**, so harm is not hidden by easy "zero-speed" bins.

### Step 6 — Built and tested the loader (`data.py`)
One function, `load_session`, applies every rule and returns a `Session`:
- **X** = brain activity: trials × 23 time bins (3 history + 20 window, 50 ms each) × electrodes.
- **V** = cursor velocity: trials × 20 bins × 2 (x, y).
- **direction** (0–7), trial ids, onset times, and an `is_movement` mask.

**Tests:** 12 tests on small fake files, each with one planted problem (label shift, wrong labels, shuffled electrodes, time gap, bump trials…). I also deliberately broke three rules and checked that exactly the matching test failed — proof the tests really catch mistakes.

### Step 7 — Audited all 23 sessions
- **No session excluded.** Kept trials: Chewie 148–214, Mihili 154–217 per session.
- Electrodes present every day: **Chewie 92, Mihili 94** (matched by name).
- Firing rate changes a lot between days (Chewie 8–16 Hz) — real drift, which is what the project studies.
- **Problem for the experiment design:** the calibration half of a session has only **6–7 trials in the rarest direction**, so the planned 16/32/64 × 2/4/8 grid only works for 3 of 9 cells. (Decision pending — see section 7.)

![Trials per direction](../figures/audit_trials_per_direction.png)

## 4. The problems found — summary table

| Problem | How I found it | Did other papers report it? | What I did |
|---|---|---|---|
| No hand velocity, only cursor | Looking inside the file | They call it "cursor velocity" | Use `curs_v`; change wording |
| Chewie cursor in unknown units (mirrored, rotated, ~30× small) | Reach plots | No | Keep stored units; compare with normalised error (RMSE ÷ source velocity SD) |
| Labels shifted by one trial (3 Mihili sessions) | Reach plots + shift test | No | Automatic test (−2…+2), apply if R² > 0.5, else exclude |
| ~11% wrong labels, first trial of each block of 8 | Reach plots + block test | No | Drop these trials (recovery from block structure noted as alternative) |
| Electrodes missing on some days | README | Not discussed | Match by electrode name; keep only those present every day |
| Directions in radians, README says degrees | Checking values | — | Code checks and converts |
| Bump trials, one corrupt target value (Mihili 02-27) | Inspection | — | Drop bump trials; use the clean direction field |

## 5. The cleaning pipeline (what `data.py` does to every session)

1. Read the raw file (1 ms, ~240 trials)
2. Fix labels (shift test; drop first-of-block mislabelled trials)
3. Keep good trials (rewarded, no bump, valid movement onset)
4. Match electrodes by name (Chewie 92, Mihili 94)
5. Find movement onset (last point before the peak where speed < 20% of peak)
6. Cut the window (−300 … +700 ms) and bin into 50 ms (+3 history bins)
7. Output the Session (X, V, direction, is_movement)

Not in the loader on purpose: square-root transform, standardising and dropping low-firing channels — these are learned from the **source session only**, so they live in `model.py`.

## 6. What changed compared with my submitted methodology (v5)

- "Hand velocity" → **cursor velocity**
- New cleaning rules (label shift, mislabelled trials, electrode matching by name)
- Channels: 92 (Chewie), 94 (Mihili)
- Trials per session: 148–217 (not "roughly 200")
- Extra pre-specified metric: movement-period error
- Budget grid must shrink (pending)
- **Unchanged:** 50 ms bins, movement-onset window, chronological splits, session roles (Table 4 confirmed exactly)

Full list for rewriting: `Neural_Movement_Decoding\Thesis_Change_Log.md`.

## 7. Still open

- **Budget grid** — options in the research log (A–D). Proposal: {1, 2, 4, 6} trials per direction × {2, 4, 8} directions. Discuss with mentor/supervisor when ready.
- **Chewie's cursor units** — ask supervisor or the dataset author.
- 92 vs 95 Chewie electrodes — current rule: 92.

## 8. Likely viva questions and my answers

- **"Why did you drop 11% of trials?"** — Their direction labels were wrong: always the first trial of each block of 8, and the reach went to the direction missing from that block. My study compares calibrated and omitted directions, so wrong labels would contaminate the results.
- **"Isn't using the movement to fix labels circular?"** — The label shift and the dropping rule were fixed before any decoding, the decoder predicts velocity (not labels), and the block structure independently confirms the cause.
- **"Why didn't other papers notice?"** — Most report only velocity R², which does not depend on labels or units. Label errors matter for methods that split trials by direction, like mine.
- **"Why movement onset, not the go cue?"** — Reaction time varies by ~250 ms between trials; aligning on onset lines trials up, and the window starts 300 ms before onset because motor cortex activity leads movement.
- **"Chewie isn't in centimetres — is that a problem?"** — The frame is identical on all 12 days, and the study compares days. I report normalised error so the two monkeys are comparable.

## 9. Draft thesis paragraph (edit into your own words)

> Before modelling, every session was audited with a scripted pipeline. Only rewarded trials were kept, and trials with perturbations ("bump" trials) were removed. Plotting each reach against its stored target showed that the movement data were consistent in all 23 sessions, but that direction labels contained two systematic errors not reported in previous work using these recordings: in three Mihili sessions the labels were offset by one trial (corrected by a pre-specified shift test), and in the remaining sessions the first trial of each block of eight targets carried a wrong label (about 11% of trials; removed). Electrodes were matched across sessions by name, keeping those present in every session of an animal (92 for Chewie, 94 for Mihili). Trials were aligned on movement onset (20% of peak cursor speed) and cut from 300 ms before to 700 ms after onset in 50 ms bins. After cleaning, sessions retained 148–217 trials.

## 10. Where the proof is

- Plain explanation: this file
- Detailed log with numbers: `docs/research_log.md`
- Figures: `docs/figures/`
- Code: `src/irp/data.py`, tests `tests/test_data.py`, checks in `scripts/`
- Commits on branch `feat/data-audit`: a0b74a4 → 33677f4 → d298cab → 8519fb2 → bce35e4 → f5429a5
