# Draft: CLAUDE.md changes to apply in the FROZEN.md freeze commit

*Drafted 2026-12-20 on `feat/frozen`. **Not applied yet.** Apply these edits to `CLAUDE.md` in the same commit that
sets FROZEN.md to FROZEN, tags `gate-B` and relaxes the final-session guard; delete this file in that commit.
Decisions behind them: FROZEN.md §11 (Cycle-GAN → future work) and §12 (6) (RQ4 → future work).*

Only these lines change; rules, data decisions and the rest of the build order stay as they are.

## 1. Plan update paragraph (line 64)
**Before:**
> … → `restrict.py` → pilot/freeze (Gate B) → Cycle-GAN (Gate C) → experiments.

**After:**
> … → `restrict.py` → pilot/freeze (Gate B) → experiments. **Cycle-GAN (Gate C) moved to future work (decided 2026-12-20, FROZEN.md §11).**

## 2. Build-order table, plan 18 row (line 81)
**Before:**
> | plan 18 | `adapters.py` | Cycle-GAN alignment (Ma et al. 2023) wrapped into the same pipeline (PyTorch) | **Gate C:** fits compute |

**After:**
> | plan 18 | — | ~~Cycle-GAN alignment (Ma et al. 2023)~~ **Future work (decided 2026-12-20):** not needed for RQ2/RQ3 (answered with the validated mean-matching adapter; MMD and FA already have no validated score); PyTorch training on a 4 GB GPU for 5,796 subsets does not fit the time left | **Gate C:** not run |

## 3. Build-order table, plan 19–21 row (line 82)
**Before:**
> | plan 19–21 | `evaluate.py`, `planner.py` | Main experiments RQ1–RQ3, planner RQ4, Mihili replication | |

**After:**
> | plan 19–21 | `evaluate.py` | Main experiments on the final sessions exactly as frozen in `FROZEN.md` (RQ1–RQ3, drift analyses), Mihili replication; RQ4 planner = future work | All 10 confirmatory tests reported together (FROZEN.md §7) |

## 4. Research question RQ4 (line 19) — optional
**Before:**
> - **RQ4** (optional extension) How much …

**After:**
> - **RQ4** (optional extension; **future work**, decided 2026-12-20) How much …

## 5. Git workflow (line 103)
**Before:**
> - Tag a release at each gate (`gate-N`, `gate-A`, `gate-B`, `gate-C`).

**After:**
> - Tag a release at each gate (`gate-N`, `gate-A`, `gate-B`; `gate-C` not used: Cycle-GAN is future work).

## 6. Current status (line 140)
**Before:**
> - [ ] **Now:** Gate B / `FROZEN.md` planning step (plan 17): …

**After:**
> - [x] Plan 17: **Gate B PASSED** (rule written after the development results; means harm 88.9% of fits, +0.395 V_S, 5/5 sessions); `FROZEN.md` frozen <date>, tag `gate-B` (<commit>); final-session guard relaxed in the same commit
> - [ ] **Now:** final-session checks (FROZEN.md §13), then plans A and B on the final sessions (FROZEN.md §10), Chewie then Mihili
