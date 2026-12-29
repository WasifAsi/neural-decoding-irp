"""EXPLORATORY (all monkeys already used; changes no verdict): does the layout still matter with a Cycle-GAN?
Rule: research log 2026-12-29, "does the layout still matter with a Cycle-GAN?" (written before this script).
Network: irp.cycle_gan. Day and practice helpers: run_cycle_gan_pilot. Setting locked by the pilot (132ec73).

    .venv-gpu\\Scripts\\python scripts/run_cycle_gan.py --stage check      # simple updates and one pilot day come back
    .venv-gpu\\Scripts\\python scripts/run_cycle_gan.py --stage practice   # day 0 only: which monkeys are fit to test
    .venv-gpu\\Scripts\\python scripts/run_cycle_gan.py --stage final      # the 36 final days (about 4 hours)
    .venv-gpu\\Scripts\\python scripts/run_cycle_gan.py --stage result     # labels, answer and picture from saved files

Each stage refuses to start before the one above it is finished. One process; every finished day and budget is saved
and skipped on a re-run. Outputs: results/cycle_gan/ (checks/, practice/, final_days/), docs/figures/cycle_gan.png.
"""
import argparse
import json
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).parent))
import run_cycle_gan_pilot as pilot  # noqa: E402
import run_robustness_tuning as rt  # noqa: E402  (saved D_s of the simple updates)

from irp import calib, mlp_decoder as mlp, sessions  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402

plt = pilot.plt
MONKEYS, BUDGETS, STARTS, SIMPLE = rt.MONKEYS, calib.TRIALS_PER_DIR, pilot.STARTS, pilot.SIMPLE
EPOCHS, LR, SWAP_SHARE = 1600, 0.001, 0.25                                  # locked by the pilot
PILOT_DAY, PILOT_TOL = "Chewie_20160928_001", 0.01
MEASURES = ["calibrated_change", "H_spread4", "H_adjacent4", "D_s"]


def final_days(monkeys=MONKEYS) -> list:
    return [n for m in monkeys for n in sessions.final(m)]


def save_config(out, frozen, **more):
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        code_commit=commit, torch=torch.__version__, gpu=torch.cuda.get_device_name(0), epochs=EPOCHS, lr=LR,
        starts=STARTS, budgets=BUDGETS, frozen=frozen, **more), indent=2), encoding="utf-8")


def finite(dirs) -> pd.DataFrame:
    """Errors that are not finite become NaN, so that run is left out of the averages (it is counted as broken)."""
    return dirs.replace([np.inf, -np.inf], np.nan)


# ---------------------------------------------------------------- stages
def stage_check(root, frozen):
    """Checks 1 and 2 of the rule (check 3 is made for every subset when a day is opened)."""
    out, t0 = root / "checks", time.time()
    (out / "simple").mkdir(parents=True, exist_ok=True)
    df, _ = pilot.fit_day(pilot.Day(PILOT_DAY, frozen), EPOCHS, LR, zlib.crc32(PILOT_DAY.encode()))
    new = pd.concat([pilot.day_table(df, f"mse_cg{i}") for i in STARTS]).mean()
    old = pd.read_csv(root.parent / "cycle_gan_pilot" / "days" / "per_day.csv").set_index(["update", "session"])
    rows = [dict(check=f"pilot day {q}", n=1, max_abs_diff=abs(new[q] - old.loc[("cycle_gan", PILOT_DAY), q]),
                 tol=PILOT_TOL) for q in MEASURES]
    for name in final_days():
        path = out / "simple" / f"{name}.csv"
        if not path.exists():
            day = pilot.Day(name, frozen, role="final")
            pilot.save_csv(pd.concat([day.budget(r).simple_rows().assign(r=r) for r in BUDGETS]), path)
            print(f"  {name}: {time.time() - t0:.0f} s", flush=True)
    saved = rt.saved_measures(root.parent).set_index("session")
    simple = pd.concat([pd.read_csv(out / "simple" / f"{n}.csv") for n in final_days()])
    for a in SIMPLE:
        d = (pilot.day_table(simple, f"mse_{a}").D_s - saved[f"D_s {a}"].reindex(final_days())).abs()
        rows.append(dict(check=f"D_s {a}", n=len(d), max_abs_diff=d.max(skipna=False), tol=pilot.TOL))
    t = pd.DataFrame(rows)
    t["ok"] = t.max_abs_diff <= t.tol                                       # NaN also fails
    t.to_csv(out / "checks.csv", index=False)
    print(t.to_string(index=False))
    if not t.ok.all():
        sys.exit("STOP: a check failed")


def stage_practice(root, frozen):
    """Day 0 only, locked setting: which monkeys are fit to test (rule section 3)."""
    if not pd.read_csv(root / "checks" / "checks.csv").ok.all():
        sys.exit("STOP: the checks did not pass")
    out, t0, parts = root / "practice", time.time(), []
    (out / "runs").mkdir(parents=True, exist_ok=True)
    for m in MONKEYS:
        for f in (0, 1):
            todo = [r for r in BUDGETS if not (out / "runs" / f"{m}_{f}_{r}.csv").exists()]
            p = pilot.Practice(m, f, frozen, SWAP_SHARE) if todo else None
            for r in todo:
                df = p.run((EPOCHS,), LR, zlib.crc32(f"full/practice/{m}/{f}/{r}".encode()), r)
                pilot.save_csv(df.assign(monkey=m, fold=f, r=r), out / "runs" / f"{m}_{f}_{r}.csv")
                print(f"  {m} half {f}, {r} per direction: {time.time() - t0:.0f} s", flush=True)
            parts += [pd.read_csv(out / "runs" / f"{m}_{f}_{r}.csv") for r in BUDGETS]
    df = finite(pd.concat(parts))
    t = pd.concat([pilot.practice_table(g).assign(r=r) for r, g in df.groupby("r")])
    t.to_csv(out / "per_budget.csv", index=False)
    s = t.groupby("monkey")[["change", "broken"]].mean().reindex(MONKEYS)
    s["fit_to_test"] = (s.change < 0) & (s.broken <= pilot.MAX_BROKEN)
    s.to_csv(out / "fit_to_test.csv")
    save_config(out, frozen, seconds=round(time.time() - t0))
    print(t.pivot(index="monkey", columns="r", values="change").round(3).to_string())
    print(s.round(3).to_string())


def fit_monkeys(root) -> list:
    s = pd.read_csv(root / "practice" / "fit_to_test.csv").set_index("monkey")
    return [m for m in MONKEYS if s.fit_to_test[m]]


def stage_final(root, frozen):
    out, t0, done = root / "final_days", time.time(), 0
    for sub in ("runs", "nets"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    names = final_days(fit_monkeys(root))
    for name in names:
        todo = [r for r in BUDGETS if not (out / "runs" / f"{name}_{r}.csv").exists()]
        day = pilot.Day(name, frozen, role="final") if todo else None
        for r in todo:
            df, net = pilot.fit_day(day.budget(r), EPOCHS, LR, zlib.crc32(f"full/{name}/{r}".encode()))
            torch.save(net, out / "nets" / f"{name}_{r}.pt")
            pilot.save_csv(df.assign(r=r), out / "runs" / f"{name}_{r}.csv")
            done += 1
            print(f"  {name}, {r} per direction: saved ({done} this run, {time.time() - t0:.0f} s)", flush=True)
    save_config(out, frozen, seconds_last_run=round(time.time() - t0), days=len(names))
    print("ALL FINAL DAYS DONE", flush=True)


def label(ds, monkey, broken) -> dict:
    out = mlp.label(ds, sessions.min_sessions(len(sessions.final(monkey))))
    return dict(out, label="INCONCLUSIVE") if broken > pilot.MAX_BROKEN else out


def stage_result(root, frozen):
    out, fit = root / "final_days", fit_monkeys(root)
    names = final_days(fit)
    dirs = pd.concat([pd.read_csv(out / "runs" / f"{n}_{r}.csv") for n in names for r in BUDGETS])   # all must exist
    simple = pd.concat([pd.read_csv(root / "checks" / "simple" / f"{n}.csv") for n in names])
    dirs = finite(dirs)
    dirs["broken"] = dirs[[f"broken{i}" for i in STARTS]].mean(axis=1)
    dirs["monkey"] = dirs.session.map(sessions.monkey_of)
    starts = pd.concat({i: pilot.day_table(dirs, f"mse_cg{i}") for i in STARTS}, names=["start"])
    starts.to_csv(out / "per_day_and_start.csv")

    def mean_over_starts(d):
        return pd.concat([pilot.day_table(d, f"mse_cg{i}") for i in STARTS]).groupby("session").mean()

    t = pd.concat({"cycle_gan": starts.groupby("session").mean(),
                   **{a: pilot.day_table(simple, f"mse_{a}") for a in SIMPLE}}, names=["update"]).reset_index()
    t["monkey"] = t.session.map(sessions.monkey_of)
    t.to_csv(out / "per_day.csv", index=False)
    budgets = pd.concat({r: mean_over_starts(g) for r, g in dirs.groupby("r")}, names=["r"]).reset_index()
    budgets["monkey"] = budgets.session.map(sessions.monkey_of)
    budgets.to_csv(out / "per_day_and_budget.csv", index=False)
    broken, rows = dirs.groupby("monkey").broken.mean(), []
    for u in ("cycle_gan", *SIMPLE):
        for m in MONKEYS:
            if m not in fit:
                rows.append(dict(update=u, monkey=m, label="INCONCLUSIVE"))
                continue
            ds = t[(t["update"] == u) & (t.monkey == m)].set_index("session").D_s
            r = dict(update=u, monkey=m, **label(ds, m, broken[m] if u == "cycle_gan" else 0))
            if u == "cycle_gan":
                r["broken"] = broken[m]
                r["starts_same_label"] = sum(label(starts.loc[i].D_s.reindex(ds.index), m, broken[m])["label"]
                                             == r["label"] for i in STARTS)
            rows.append(r)
    s = pd.DataFrame(rows)
    s.to_csv(out / "summary.csv", index=False)
    answer = mlp.overall(s[s["update"] == "cycle_gan"].set_index("monkey").label.to_dict(), "Cycle-GAN")
    order = [m for m in MONKEYS if m in fit]
    text = "\n".join([
        "EXPLORATORY: layout effect with a Cycle-GAN (D_s = harm spread4 - harm adjacent4)", "",
        s.round(3).to_string(index=False), "", "means over days (descriptive):",
        t.groupby(["update", "monkey"])[MEASURES].mean().round(3).to_string(), "",
        "Cycle-GAN D_s per trials per direction:",
        budgets.pivot_table(index="monkey", columns="r", values="D_s").reindex(order).round(3).to_string(), "",
        "Cycle-GAN days with D_s < 0 per trials per direction:",
        budgets.assign(n=budgets.D_s < 0).pivot_table(index="monkey", columns="r", values="n", aggfunc="sum")
        .reindex(order).to_string(), "", f"OVERALL: {answer}"])
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    figure(t, s, answer, out / "cycle_gan.png")
    (REPO_ROOT / "docs" / "figures" / "cycle_gan.png").write_bytes((out / "cycle_gan.png").read_bytes())


def figure(t, s, answer, path):
    """Left: D_s per day for three updates. Right: harm of the Cycle-GAN in the skipped directions, both layouts."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.6))
    lab = s[s["update"] == "cycle_gan"].set_index("monkey").label

    def group(ax, x, v, color, name):
        lo, hi = mlp.lt.boot_ci(v)
        ax.scatter(x + np.linspace(-0.07, 0.07, len(v)), v, s=20, color=color, alpha=0.4, lw=0, zorder=2)
        ax.errorbar(x, v.mean(), yerr=[[v.mean() - lo], [hi - v.mean()]], fmt="D", ms=7, color=color, mec="white",
                    mew=0.8, lw=2.5, zorder=3, label=name)

    for i, m in enumerate(MONKEYS):
        g = t[t.monkey == m].set_index("session")
        if g.empty:
            for ax in axes:
                ax.text(i, 0.02, "not tested", ha="center", fontsize=9, color=pilot.MUTED)
            continue
        first = m == t.monkey.iloc[0]
        for u, dx in (("cycle_gan", -0.26), ("means", 0.0), ("offset", 0.26)):
            group(axes[0], i + dx, g[g["update"] == u].D_s, pilot.COLORS[u], pilot.NAMES[u] if first else None)
        for k, dx in (("spread4", -0.17), ("adjacent4", 0.17)):
            group(axes[1], i + dx, g[g["update"] == "cycle_gan"][f"H_{k}"], pilot.COLORS[k],
                  pilot.NAMES[k] if first else None)
    axes[0].set_title("1  Which layout is safer? Below 0 = spread-out", loc="left", fontsize=11, color=pilot.TEXT)
    axes[1].set_title("2  Cycle-GAN: directions it never saw. Above 0 = harm", loc="left", fontsize=11, color=pilot.TEXT)
    axes[0].set_ylabel("Harm of spread-out minus harm of neighbouring (× V_S)")
    axes[1].set_ylabel("Error change against no update (× V_S)")
    for ax in axes:
        ax.axhline(0, color=pilot.TEXT, lw=1)
        ax.set_xticks(range(len(MONKEYS)), [f"{m}\n{lab[m]}" for m in MONKEYS])
        ax.grid(axis="y", color=pilot.GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3)
    fig.suptitle(f"EXPLORATORY. {answer}\n(dots = days, diamonds = mean with 95% interval; labels are for the Cycle-GAN)",
                 fontsize=11, color=pilot.TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("check", "practice", "final", "result"), required=True)
    opt = ap.parse_args()
    res = load_paths()["results_root"]
    dict(check=stage_check, practice=stage_practice, final=stage_final, result=stage_result)[opt.stage](
        res / "cycle_gan", pilot.frozen_settings(res))


if __name__ == "__main__":
    main()
