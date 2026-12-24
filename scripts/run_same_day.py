"""EXPLORATORY within-day control (after all final results; changes no verdict): how much of the layout effect
D = H_spread4 − H_adjacent4 is already there on the same day? Rule: research log 2026-12-24 (5d684ec, before this script).

    python scripts/run_same_day.py --workers 6

Step 1  check 1 for all 49 later sessions: full source day + frozen subsets + frozen test halves = saved D_s (1e-9).
        Stops before any within-day fit if one session differs.
Step 2  WITHIN, ACROSS and SHUFFLED fits of the 47 sessions with enough trials (irp.same_day).
Memory-safe: spawn pool, 1 BLAS thread per worker, one session per job, finished sessions are skipped on a re-run.
Outputs: results/same_day/ (batches/, check1.csv, sessions.csv, verdicts.csv, overall.csv, descriptive.csv, harm.csv,
summary.txt, config.json, memory.json, same_day.png (copied to docs/figures/)).
"""
import argparse
import json
import multiprocessing as mp
import os
import subprocess
import sys
import time
import zlib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_mmd_recheck as rc  # noqa: E402  (memory helpers)

from irp import calib, layout_test as lt, model, same_day as sd, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEYS = ("Chewie", "Mihili", "Jango", "Spike")
SUBSETS = dict(Chewie="calib_subsets", Mihili="calib_subsets", Jango="jango_calib_subsets", Spike="spike_calib_subsets")
RULE, TOL, DROP = "5d684ec", 1e-9, "Chewie_20160930_001"
ARMS = ("within", "across", "shuffled")
COLORS = dict(within="#2a9d6f", across="#f47230")
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"


def later_days(m):
    return sessions.development(m) + sessions.final(m)


def prepare(name, paths):
    """Frozen settings, V_S and both days' data on the monkey's frozen channels."""
    c = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    st = dict(standardise=c["standardise"], n_pca=c["n_pca"], alpha=c["alpha"])
    s0 = model.load(sessions.source(sessions.monkey_of(name)), paths)
    dec = model.Decoder(**st).fit_session(s0)                              # only for the frozen channel list
    s = model.load(name, paths)
    if s.n_hist != s0.n_hist:
        raise ValueError(f"{name}: history bins differ")
    return st, s0, dec.session_X(s0)[..., dec.keep_], s, dec.session_X(s)[..., dec.keep_], float((s0.V ** 2).sum(-1).mean())


def check_job(name):
    """Largest |D_s − saved D_s| of the two adapters with the frozen training set, subsets and test half."""
    paths = load_paths()
    st, s0, X0, s, X, V_S = prepare(name, paths)
    subs = calib.load_subsets(paths["results_root"] / SUBSETS[s.monkey])
    subs = subs[(subs.session == name) & subs.arrangement.isin(sd.LAYOUTS)]
    dr = [dict(arrangement=r.arrangement, rotation=r.rotation, r=r.r, seed=r.seed, calibrated=r.calibrated,
               pos=np.array(r.trial_pos)) for r in subs.itertuples()]
    test = chronological_halves(len(s.direction))[1]
    rows, _ = sd.fit_rows(dict(session=name), X0, s0.V, s0.direction, X, s.V, s.direction, test, dr, s.n_hist, st, V_S)
    saved = pd.read_csv(paths["results_root"] / "time_trend" / "sessions.csv").set_index("session").loc[name]
    out = {k: lt.d_s(rows, k, "spread4", "adjacent4")[name] for k in sd.ADAPTERS}
    return dict(session=name, fits=len(dr), **{f"D_s {k}": v for k, v in out.items()},
                max_abs_diff=max(abs(out[k] - saved[f"D_s {k}"]) for k in sd.ADAPTERS)), os.getpid(), rc.peak_mb()


def session_job(name):
    """(per-direction rows of all arms, session facts) of one later day."""
    paths = load_paths()
    st, s0, X0, s, X, V_S = prepare(name, paths)
    d, d0, H = s.direction, s0.direction, s.n_hist
    tr, ca, te = sd.three_way(d)
    tr0 = sd.first_trials(d0, sd.counts(d, tr))
    if len(np.unique(np.concatenate([tr, ca, te]))) != len(d) or len(tr) + len(ca) + len(te) != len(d) \
            or not np.array_equal(sd.counts(d, tr), sd.counts(d0, tr0)):
        raise ValueError(f"{name}: check 2 failed (trial sets)")
    dr = sd.draws(name, d, ca)
    m_cal = sd.mean_activity(X[ca], d[ca], H)
    facts = dict(session=name, monkey=s.monkey, role=sessions.role(name), days=sessions.days_since_source(name),
                 n_train=len(tr), n_cal=len(ca), n_test=len(te), min_cal=int(sd.counts(d, ca).min()),
                 cal_before_last_train=float((ca < tr.max()).mean()), test_before_last_cal=float((te < ca.max()).mean()))
    parts = []
    for arm, (A, B, C) in dict(within=(X[tr], s.V[tr], d[tr]), across=(X0[tr0], s0.V[tr0], d0[tr0])).items():
        rows, dec = sd.fit_rows(dict(session=name, arm=arm, split=0), A, B, C, X, s.V, d, te, dr, H, st, V_S)
        parts.append(rows)
        facts[f"r2_none_{arm}"] = model.r2(s.V[te], dec.predict(X[te], H))
        facts[f"change_{arm}"] = float(np.linalg.norm(m_cal - sd.mean_activity(A, C, H)))
    for i in range(sd.N_SHUFFLE):
        a, b, c = sd.three_way(d, np.random.default_rng(np.random.SeedSequence([zlib.crc32(name.encode()), i, 2])))
        parts.append(sd.fit_rows(dict(session=name, arm="shuffled", split=i), X[a], s.V[a], d[a], X, s.V, d, c,
                                 sd.draws(f"{name}/shuffle{i}", d, b), H, st, V_S)[0])
    return name, pd.concat(parts), facts, os.getpid(), rc.peak_mb()


# ---------------------------------------------------------------- analysis
def session_table(rows, facts) -> pd.DataFrame:
    """One row per session and adapter: D and the two family harms of every arm."""
    out = []
    for k in sd.ADAPTERS:
        t = facts.set_index("session").copy()
        for arm, tag in zip(ARMS, "WAS"):
            g = rows[rows.arm == arm]
            for f in sd.LAYOUTS:
                t[f"H_{f}_{tag}"] = pd.concat([lt.family_harm(x, k, f) for _, x in g.groupby("split")], axis=1).mean(axis=1)
            t[f"D_{tag}"] = t[f"H_spread4_{tag}"] - t[f"H_adjacent4_{tag}"]
        t.insert(0, "adapter", k)
        out.append(t.reset_index())
    return pd.concat(out, ignore_index=True)


def verdicts(t) -> pd.DataFrame:
    return pd.DataFrame([dict(adapter=k, monkey=m, **sd.judge(g)) for k in sd.ADAPTERS for m in MONKEYS
                         for g in [t[(t.adapter == k) & (t.monkey == m)]]])


def overall(v) -> pd.DataFrame:
    """Statement true in at least 3 of 4 monkeys?"""
    rows = []
    for k, g in v.groupby("adapter", sort=False):
        ok = g.label != sd.NOT_INTERPRETABLE
        top = g.label.value_counts()
        label = top.index[0] if top.iloc[0] >= 3 else "DIFFERS BETWEEN MONKEYS"
        rows.append(dict(adapter=k, interpretable=int(ok.sum()), same_day_effect=int((g.D_W_holds & ok).sum()),
                         change_adds=int((g.Delta_holds & ok).sum()), label=label))
    return pd.DataFrame(rows)


def descriptive(rows, facts, t) -> pd.DataFrame:
    """Share per budget, with the shuffled arm, on final days only and without 09-30."""
    out = []

    def add(what, tab, w="D_W"):
        for (k, m), g in tab.groupby(["adapter", "monkey"], sort=False):
            s, lo, hi = sd.share_ci(g[w], g.D_A)
            out.append(dict(what=what, adapter=k, monkey=m, n=len(g), same_day=g[w].mean(), across=g.D_A.mean(),
                            share=s, share_lo=lo, share_hi=hi))
    for r in sd.BUDGETS:
        add(f"{r} per direction", session_table(rows[rows.r == r], facts))
    add("shuffled instead of within", t, "D_S")
    add("final days only", t[t.role == "final"])
    add("without 09-30", t[(t.monkey == "Chewie") & (t.session != DROP)])
    return pd.DataFrame(out)


def figure(t, v, path):
    """One dot per day: D on the same day against D across days; the bar is the mean."""
    fig, axes = plt.subplots(2, 4, figsize=(14, 8.4), sharey="row")
    for row, k in zip(axes, sd.ADAPTERS):
        for ax, m in zip(row, MONKEYS):
            g, j = t[(t.adapter == k) & (t.monkey == m)], v[(v.adapter == k) & (v.monkey == m)].iloc[0]
            for x, (c, arm) in enumerate((("D_W", "within"), ("D_A", "across"))):
                ax.bar(x, g[c].mean(), width=0.6, color=COLORS[arm], alpha=0.35, zorder=1)
                ax.scatter(np.full(len(g), x), g[c], s=26, color=COLORS[arm], zorder=3)
            ax.plot([0, 1], g[["D_W", "D_A"]].to_numpy().T, color=MUTED, lw=0.7, alpha=0.6, zorder=2)
            ax.axhline(0, color=TEXT, lw=1)
            ax.set_xticks([0, 1], ["same day", "across days"])
            ax.set_xlim(-0.5, 1.5)
            ax.set_title(f"{m} ({len(g)} days)\nshare {j.share:.0%} [{j.share_lo:.0%}, {j.share_hi:.0%}]", fontsize=10.5,
                         loc="left", color=TEXT)
            ax.grid(axis="y", color=GRID, lw=0.8)
            ax.set_axisbelow(True)
            ax.tick_params(colors=MUTED)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
        row[0].set_ylabel(f"{k} adapter\nspread − adjacent harm (× V_S)\nlower = spread wins by more", color=TEXT)
    fig.suptitle("EXPLORATORY within-day control: how much of the spread advantage is there on the same day?\n"
                 "each line = one day, same calibration and test trials; share = same-day mean ÷ across-day mean [95% CI]",
                 fontsize=12, color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    fig.savefig(path, dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------- run
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    opt = ap.parse_args()
    out = load_paths()["results_root"] / "same_day"
    (out / "batches").mkdir(parents=True, exist_ok=True)
    for x in rc.THREAD_VARS:
        os.environ[x] = "1"
    names, memory, t0 = [n for m in MONKEYS for n in later_days(m)], {}, time.time()
    keep = [n for n in names if sd.enough(model.select_trials(n)["direction"])]
    print(f"{len(names)} later days, {len(keep)} with enough trials; left out: {sorted(set(names) - set(keep))}", flush=True)
    with mp.get_context("spawn").Pool(opt.workers) as pool:
        if not (out / "check1.csv").exists():
            chk = []
            for row, pid, mem in pool.imap_unordered(check_job, names):
                chk.append(row)
                memory[pid] = mem
            chk = pd.DataFrame(chk).sort_values("session")
            if not (chk.max_abs_diff <= TOL).all():
                chk.to_csv(out / "check1_failed.csv", index=False)
                pool.terminate()
                sys.exit(f"STOP: check 1 failed\n{chk[~(chk.max_abs_diff <= TOL)].to_string()}")
            chk.to_csv(out / "check1.csv", index=False)
        chk = pd.read_csv(out / "check1.csv")
        print(f"check 1: {len(chk)} sessions, max |D_s − saved| {chk.max_abs_diff.max():.1e}, {time.time() - t0:.0f} s", flush=True)
        todo = [n for n in keep if not (out / "batches" / f"{n}.json").exists()]
        for name, df, facts, pid, mem in pool.imap_unordered(session_job, todo):
            df.to_csv(out / "batches" / f"{name}.csv", index=False)
            (out / "batches" / f"{name}.json").write_text(json.dumps(facts), encoding="utf-8")        # last = done mark
            memory[pid] = mem
            print(f"{name}: done, {time.time() - t0:.0f} s", flush=True)
    if memory:
        (out / "memory.json").write_text(json.dumps(dict(workers=opt.workers, seconds=round(time.time() - t0, 1),
                                                         per_worker={str(k): x for k, x in memory.items()}), indent=2), encoding="utf-8")
    rows = pd.concat([pd.read_csv(out / "batches" / f"{n}.csv") for n in keep], ignore_index=True)
    facts = pd.DataFrame([json.loads((out / "batches" / f"{n}.json").read_text(encoding="utf-8")) for n in keep])
    t = session_table(rows, facts)
    v = verdicts(t)
    ov, de = overall(v), descriptive(rows, facts, t)
    harm = t.groupby(["adapter", "monkey"], sort=False)[[c for c in t if c.startswith("H_")]].mean().reset_index()
    fm = facts.groupby("monkey", sort=False)[["r2_none_within", "r2_none_across", "change_within", "change_across",
                                              "cal_before_last_train", "test_before_last_cal", "n_train"]].mean().reset_index()
    for f, x in dict(sessions=t, verdicts=v, overall=ov, descriptive=de, harm=harm).items():
        x.to_csv(out / f"{f}.csv", index=False)
    text = "\n".join([f"EXPLORATORY within-day control (after all final results; changes no verdict). Rule: {RULE}",
                      f"check 1: {len(chk)} sessions, max |D_s − saved| {chk.max_abs_diff.max():.1e}; check 2: passed in {len(keep)} sessions",
                      "", v.round(3).T.to_string(header=False), "", "number of monkeys (of 4):", ov.to_string(index=False), "",
                      "descriptive:", de.round(3).to_string(index=False), "", "harm per layout (W same day, A across, S shuffled):",
                      harm.round(3).to_string(index=False), "", fm.round(3).to_string(index=False)])
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    figure(t, v, out / "same_day.png")
    (REPO_ROOT / "docs" / "figures" / "same_day.png").write_bytes((out / "same_day.png").read_bytes())
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, rule_commit=RULE, budgets=sd.BUDGETS, seeds=calib.SEEDS,
                                                     n_shuffle=sd.N_SHUFFLE, tol=TOL), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
