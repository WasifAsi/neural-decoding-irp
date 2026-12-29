"""EXPLORATORY PILOT (development days only): can a small Cycle-GAN be trained with only 24 trials?
Rule: research log 2026-12-29 (5bc34e5, written before this script). Code of the network: irp.cycle_gan.

GPU environment (the project's .venv keeps its CPU version of PyTorch):
    .venv-gpu\\Scripts\\python scripts/run_cycle_gan_pilot.py --stage check      # simple updates = saved values (1e-9)
    .venv-gpu\\Scripts\\python scripts/run_cycle_gan_pilot.py --stage practice   # day 0 only: epochs, gate 1
    .venv-gpu\\Scripts\\python scripts/run_cycle_gan_pilot.py --stage days       # 13 development days, gate 2
    .venv-gpu\\Scripts\\python scripts/run_cycle_gan_pilot.py --stage figure     # picture from the saved tables

Each stage refuses to start before the one above it has passed. One process, one day in memory at a time; finished
jobs are skipped on a re-run. Outputs: results/cycle_gan_pilot/ (checks/, practice/, days/).
"""
import argparse
import json
import subprocess
import sys
import time
import zlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch

from irp import adapters as ad, calib, cycle_gan as cg, layout_test as lt, model, own_settings as own, sessions
from irp.paths import REPO_ROOT, load_paths
from irp.trajectories import chronological_halves

SAVED = dict(Chewie=("calib_subsets", "score_real"), Jango=("jango_calib_subsets", "jango_pilot"),
             Spike=("spike_calib_subsets", "spike_pilot"))                 # frozen subsets, saved development fits
SUBSETS = dict({m: v[0] for m, v in SAVED.items()}, Mihili="calib_subsets")
CELL, R, STARTS, DRAWS, TOL = "6x4", 6, (0, 1, 2), (0, 1, 2), 1e-9
LAYOUTS = [(k, rot) for k in ("spread4", "adjacent4") for rot in calib.distinct_rotations(k)]
SIMPLE = ("means", "offset")
MIN_DAMAGE, MAX_BROKEN, MIN_DAYS, MAX_START_SD = 0.10, 0.05, 10, 0.10
KEY = ["arrangement", "rotation", "seed"]


def frozen_settings(res) -> dict:
    c = json.loads((res / "model" / "chosen.json").read_text(encoding="utf-8"))
    return {k: c[k] for k in ("standardise", "n_pca", "alpha")}


def save_csv(df, path):
    tmp = path.with_suffix(".tmp")
    df.to_csv(tmp, index=False)
    tmp.replace(path)


def save_config(out, **more):
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(
        rule_commit="5bc34e5", code_commit=commit, torch=torch.__version__, gpu=torch.cuda.get_device_name(0),
        peak_gpu_mb=torch.cuda.max_memory_allocated() // 2 ** 20, **more), indent=2), encoding="utf-8")


def error_change(row, col="mse_cg"):
    return row[col] - row.mse_none


def by_layout(df, col, value="change") -> pd.DataFrame:
    """Mean of `value` per group of `col`: directions -> layout (spread-out and neighbouring count equally)."""
    return df.groupby([*col, "arrangement"])[value].mean().groupby(level=list(range(len(col)))).mean()


# ---------------------------------------------------------------- one development day
class Day:
    """Frozen decoder of the monkey, the day's sqrt counts, its test half and its 30 four-direction subsets of one budget
    (r trials per direction). The pilot uses development days only; run_cycle_gan.py asks for role='final'."""

    def __init__(self, name, frozen, r=R, role="development"):
        if sessions.role(name) != role:
            raise ValueError(f"{name} is not a {role} day")
        monkey, paths = sessions.monkey_of(name), load_paths()
        s0 = model.load(sessions.source(monkey), paths)
        self.dec = model.Decoder(**frozen).fit_session(s0)
        self.src = dict(X=self.dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)
        self.V_S = float((s0.V ** 2).sum(-1).mean())
        s = model.load(name, paths)
        self.X, self.d, self.n_hist = self.dec.session_X(s), s.direction, s.n_hist
        self.test = chronological_halves(len(self.d))[1]
        self.y, self.dt = s.V[self.test], self.d[self.test]
        subs = calib.load_subsets(paths["results_root"] / SUBSETS[monkey])
        self.all_subs = subs[(subs.session == name) & (subs.n_dirs == 4)]
        self.none = self.dec.predict(self.X, self.n_hist)[self.test]
        self.budget(r)

    def budget(self, r):
        """Use the subsets with r trials per direction."""
        self.subs = self.all_subs[self.all_subs.r == r]
        if len(self.subs) != len(LAYOUTS) * len(DRAWS):
            raise ValueError(f"{len(self.subs)} subsets with {r} trials per direction")
        for row in self.subs.itertuples():
            ad.calibration_trials(len(self.d), row.trial_pos)               # check 3: never a test trial
        return self

    def simple_rows(self) -> pd.DataFrame:
        """Per-direction test errors of the means and offset updates for the chosen budget."""
        opts, out = dict(means=dict(d_adapt=own.d_adapt(self.dec)), offset={}), []
        for row in self.subs.itertuples():
            out += self.rows(row, {a: ad.make(a, self.dec, **opts[a]).fit_trials(
                self.X, self.d, self.n_hist, self.src, row.trial_pos).predict(self.X, self.n_hist)[self.test]
                for a in SIMPLE})
        return pd.DataFrame(out)

    def rows(self, row, preds) -> list:
        """Per-direction test error / V_S of one subset."""
        key = dict({k: getattr(row, k) for k in KEY}, session=row.session)
        out = lt.per_direction_rows(key, self.y, self.dt, dict(none=self.none, **preds))
        for q in out:
            q.update({c: v / self.V_S for c, v in q.items() if c.startswith("mse_")},
                     calibrated=q["direction"] in set(row.calibrated))
        return out


# ---------------------------------------------------------------- stage check
def stage_check(res, root, frozen):
    """Check 1: no update, means and offset through this script = the saved development values."""
    out, rows = root / "checks", []
    (out / "simple").mkdir(parents=True, exist_ok=True)
    for m, (_, saved_dir) in SAVED.items():
        saved = pd.read_csv(res / saved_dir / "fits.csv")
        saved = saved[saved.cell == CELL].set_index(["session", *KEY])
        for name in sessions.development(m):
            day = Day(name, frozen)
            df = day.simple_rows()
            save_csv(df, out / "simple" / f"{name}.csv")
            om = df[~df.calibrated]                                          # trial-weighted, as saved
            for a in SIMPLE:
                h = (om[f"mse_{a}"] - om.mse_none) * om.n_test
                new = h.groupby([om.session, *(om[k] for k in KEY)]).sum() / om.groupby(["session", *KEY]).n_test.sum()
                diff = (new - saved[f"harm_{a}"].reindex(new.index)).abs().max(skipna=False)
                rows.append(dict(session=name, check=f"harm {a}", n=len(new), max_abs_diff=diff))
            rows.append(dict(session=name, check="R² without update", n=1, max_abs_diff=abs(
                model.r2(day.y, day.none) - saved.loc[name].r2_none.iloc[0])))
    t = pd.DataFrame(rows)
    t["ok"] = t.max_abs_diff <= TOL                                          # NaN also fails
    t.to_csv(out / "checks.csv", index=False)
    print(t.groupby("check").agg(n=("n", "sum"), max_abs_diff=("max_abs_diff", "max"), ok=("ok", "all")))
    if not t.ok.all():
        sys.exit("STOP: check 1 failed")


# ---------------------------------------------------------------- stage practice (day 0 only)
class Practice:
    """One monkey, one half of day 0 as reference; the other half is the pretend new day (3 damaged versions)."""

    def __init__(self, monkey, fold, frozen, swap_share):
        s = model.load(sessions.source(monkey), load_paths())
        half = cg.half_of_each_direction(s.direction)
        a, b = np.flatnonzero(half == fold), np.flatnonzero(half != fold)
        self.V_S, self.n_hist = float((s.V ** 2).sum(-1).mean()), s.n_hist
        self.dec = dec = model.Decoder(**frozen).fit(s.X[a], s.V[a], s.n_hist)
        self.ref, self.ref_d = ad._sqrt_kept(dec, s.X[a]), s.direction[a]
        self.d, self.V, self.draws = s.direction[b], s.V[b], []
        for draw in DRAWS:
            rng = np.random.default_rng([zlib.crc32(monkey.encode()), fold, draw])
            X = cg.damage(s.X[b], np.flatnonzero(dec.keep_), swap_share, rng) if swap_share else s.X[b]
            pick = {k: rng.permutation(np.flatnonzero(self.d == k))[:R] for k in range(8)}
            test = np.setdiff1d(np.arange(len(b)), np.concatenate(list(pick.values())))
            if any(len(v) != R for v in pick.values()) or len(np.unique(self.d[test])) != 8:
                raise ValueError(f"{monkey}: not enough day-0 trials for the practice test")
            S = ad._sqrt_kept(dec, X)
            self.draws.append(dict(S=S, pick=pick, test=test, none=cg.decode(dec, S[test], s.n_hist),
                                   clean=cg.decode(dec, ad._sqrt_kept(dec, s.X[b])[test], s.n_hist)))

    def damage_cost(self) -> float:
        """Extra error without update that the damage causes (/ V_S, mean over draws)."""
        def err(p, t):
            return ((self.V[t] - p) ** 2).sum(-1).mean()
        return float(np.mean([err(g["none"], g["test"]) - err(g["clean"], g["test"]) for g in self.draws])) / self.V_S

    def run(self, epochs, lr, seed, r=R) -> pd.DataFrame:
        """All direction sets and draws with r trials per direction; the test trials are the same for every r."""
        jobs = [(k, rot, i) for k, rot in LAYOUTS for i in range(len(DRAWS))]
        new, ref = [], []
        for k, rot, i in jobs:
            g, dirs = self.draws[i], sorted(calib.arrangement(k, rot))
            new.append(cg.bins(g["S"][np.concatenate([g["pick"][q][:r] for q in dirs])], self.n_hist))
            ref.append(cg.reference_bins(self.ref, self.ref_d, self.n_hist, range(8))[dirs])
        rows, log = [], []
        for epoch, G2 in cg.train(np.stack(new), np.stack(ref), epochs, lr, seed, log=log):
            for i, g in enumerate(self.draws):
                moved, d = cg.translate(G2, g["S"][g["test"]]), self.d[g["test"]]
                for j, (k, rot, i_) in enumerate(jobs):
                    if i_ != i:
                        continue
                    pred, cal = cg.decode(self.dec, moved[j], self.n_hist), calib.arrangement(k, rot)
                    on = np.isin(d, cal)
                    key = dict(lr=lr, epochs=epoch, arrangement=k, rotation=rot, draw=i,
                               broken=cg.is_broken(pred[on], g["none"][on]), **{q: v for q, v in log[-1].items()
                                                                               if q != "epoch"})
                    for q in lt.per_direction_rows(key, self.V[g["test"]], d, dict(none=g["none"], cg=pred)):
                        q.update(mse_none=q["mse_none"] / self.V_S, mse_cg=q["mse_cg"] / self.V_S,
                                 calibrated=q["direction"] in cal)
                        rows.append(q)
        return pd.DataFrame(rows)


def practice_table(df) -> pd.DataFrame:
    """Calibrated directions only: error change per (monkey, lr, epochs) and share of broken runs."""
    c = df[df.calibrated & (df.n_test > 0)].copy()
    c["change"] = error_change(c)
    t = by_layout(c, ["monkey", "lr", "epochs"]).rename("change").to_frame()
    t["broken"] = c.groupby(["monkey", "lr", "epochs"]).broken.mean()
    t["error_none"] = by_layout(c, ["monkey", "lr", "epochs"], "mse_none")
    return t.reset_index()


def stage_practice(res, root, frozen):
    if not pd.read_csv(root / "checks" / "checks.csv").ok.all():
        sys.exit("STOP: the checks did not pass")
    out, t0 = root / "practice", time.time()
    (out / "runs").mkdir(parents=True, exist_ok=True)
    for swap in (cg.SWAP_SHARE, 2 * cg.SWAP_SHARE):
        cost = {m: float(np.mean([Practice(m, f, frozen, swap).damage_cost() for f in (0, 1)])) for m in SAVED}
        print(f"damage with {swap:.0%} of the channels swapped, extra error / V_S: {cost}", flush=True)
        if min(cost.values()) >= MIN_DAMAGE:
            break

    def job(m, f, lr, epochs, share, path):
        if not path.exists():
            seed = zlib.crc32(f"practice/{m}/{f}/{lr}".encode())
            save_csv(Practice(m, f, frozen, share).run(epochs, lr, seed).assign(monkey=m, fold=f), path)
            print(f"  {path.stem}: {time.time() - t0:.0f} s", flush=True)
        return pd.read_csv(path)

    df = pd.concat([job(m, f, lr, cg.EPOCHS, swap, out / "runs" / f"{m}_{f}_{lr:g}.csv")
                    for m in SAVED for f in (0, 1) for lr in cg.LEARNING_RATES])
    t = practice_table(df)
    t.to_csv(out / "calibrated.csv", index=False)
    s = t.groupby(["lr", "epochs"]).change.mean().reset_index()
    best = s.sort_values(["change", "epochs"], na_position="last").iloc[0]
    c = t[(t.lr == best.lr) & (t.epochs == best.epochs)]
    n_better, broken = int((c.change < 0).sum()), float(c.broken.mean())
    chosen = dict(lr=float(best.lr), epochs=int(best.epochs), monkeys_better=n_better, broken=broken,
                  gate1=bool(n_better >= 2 and broken <= MAX_BROKEN), swap_share=swap, damage_cost=cost)
    (out / "chosen.json").write_text(json.dumps(chosen, indent=2), encoding="utf-8")
    save_config(out, frozen=frozen, seconds=round(time.time() - t0))
    print(t.pivot_table(index=["lr", "epochs"], columns="monkey", values=["change", "broken"]).round(3).to_string())
    print(json.dumps(chosen, indent=2), flush=True)
    clean = pd.concat([job(m, f, chosen["lr"], (chosen["epochs"],), 0, out / "runs" / f"clean_{m}_{f}.csv")
                       for m in SAVED for f in (0, 1)])                       # descriptive: nothing was damaged
    practice_table(clean).to_csv(out / "clean_calibrated.csv", index=False)


# ---------------------------------------------------------------- stage days
def fit_day(day, epochs, lr, seed):
    """Train every subset of the day's budget from every start. Returns per-direction rows and the day-0 forgers."""
    subs = list(day.subs.itertuples())
    jobs = [(row, i) for row in subs for i in STARTS]
    S, R0 = ad._sqrt_kept(day.dec, day.X), ad._sqrt_kept(day.dec, day.src["X"])
    ref = cg.reference_bins(R0, day.src["direction"], day.src["n_hist"], range(8))
    log = []
    _, G2 = next(cg.train(np.stack([cg.bins(S[row.trial_pos], day.n_hist) for row, _ in jobs]),
                          np.stack([ref[sorted(row.calibrated)] for row, _ in jobs]),
                          (epochs,), lr, seed, log=log))
    moved, rows = cg.translate(G2, S[day.test]), []
    for j, row in enumerate(subs):
        preds = {f"cg{i}": cg.decode(day.dec, moved[j * len(STARTS) + i], day.n_hist) for i in STARTS}
        on = np.isin(day.dt, row.calibrated)
        bad = {f"broken{i}": cg.is_broken(preds[f"cg{i}"][on], day.none[on]) for i in STARTS}
        rows += [dict(q, **bad) for q in day.rows(row, preds)]
    return pd.DataFrame(rows).assign(**log[0]), [p.detach().cpu() for p in G2.params]


def day_table(dirs, col) -> pd.DataFrame:
    """Per day: error change in the calibrated directions, harm of both layouts and their difference."""
    d = dirs.rename(columns={col: "mse_x"})
    c = d[d.calibrated].copy()
    c["change"] = error_change(c, "mse_x")
    H = {k: lt.family_harm(d, "x", k) for k in ("spread4", "adjacent4")}
    return pd.DataFrame({"calibrated_change": by_layout(c, ["session"]), "H_spread4": H["spread4"],
                         "H_adjacent4": H["adjacent4"], "D_s": H["spread4"] - H["adjacent4"]})


def stage_days(res, root, frozen):
    path = root / "practice" / "chosen.json"
    chosen = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not chosen.get("gate1"):
        sys.exit("STOP: gate 1 was not passed")
    out, t0 = root / "days", time.time()
    for sub in ("runs", "nets"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    names = [n for m in SAVED for n in sessions.development(m)]
    for name in names:
        if not (out / "runs" / f"{name}.csv").exists():
            df, net = fit_day(Day(name, frozen), chosen["epochs"], chosen["lr"], zlib.crc32(name.encode()))
            torch.save(net, out / "nets" / f"{name}.pt")
            save_csv(df, out / "runs" / f"{name}.csv")
            print(f"  {name}: {time.time() - t0:.0f} s", flush=True)
    dirs = pd.concat([pd.read_csv(out / "runs" / f"{n}.csv") for n in names])
    simple = pd.concat([pd.read_csv(root / "checks" / "simple" / f"{n}.csv") for n in names])
    starts = pd.concat({i: day_table(dirs, f"mse_cg{i}") for i in STARTS}, names=["start"])
    starts.to_csv(out / "per_day_and_start.csv")
    t = pd.concat({"cycle_gan": starts.groupby("session").mean(),
                   **{a: day_table(simple, f"mse_{a}") for a in SIMPLE}}, names=["update"])
    t.to_csv(out / "per_day.csv")
    broken = float(dirs[[f"broken{i}" for i in STARTS]].to_numpy().mean())
    n_days = int((t.loc["cycle_gan"].calibrated_change < 0).sum())
    sd = float(np.sqrt(starts.D_s.groupby("session").var(ddof=1).mean()))
    tests = dict(a_broken_share=broken, a=broken <= MAX_BROKEN, b_days_better=n_days, b=n_days >= MIN_DAYS,
                 c_start_sd=sd, c=sd <= MAX_START_SD)
    tests["answer"] = "GO" if tests["a"] and tests["b"] and tests["c"] else "STOP"
    (out / "gate2.json").write_text(json.dumps(tests, indent=2), encoding="utf-8")
    save_config(out, frozen=frozen, chosen=chosen, seconds=round(time.time() - t0))
    print(t.round(3).to_string())
    print(json.dumps(tests, indent=2))


# ---------------------------------------------------------------- figure
FLOOR = -0.65                                                  # one day (Spike day 1) goes far below
TEXT, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
COLORS = dict(cycle_gan="#7a3fa0", means="#2a9d6f", offset="#e08a1e", spread4="#1f5fa8", adjacent4="#c8442c")
NAMES = dict(cycle_gan="Cycle-GAN", means="means update", offset="offset update", spread4="4 spread-out directions",
             adjacent4="4 neighbouring directions")


def stage_figure(res, root, frozen):
    """Three pictures: epochs (day 0), help where it had data (13 days), harm where it had none (13 days)."""
    chosen = json.loads((root / "practice" / "chosen.json").read_text(encoding="utf-8"))
    gate = json.loads((root / "days" / "gate2.json").read_text(encoding="utf-8"))
    prac = pd.read_csv(root / "practice" / "calibrated.csv")
    t = pd.read_csv(root / "days" / "per_day.csv").set_index(["update", "session"])
    names = [n for m in SAVED for n in sessions.development(m)]
    fig, axes = plt.subplots(1, 3, figsize=(17, 5.4), width_ratios=(0.8, 1.2, 1.2))
    p = prac[prac.lr == chosen["lr"]].groupby("epochs").change.mean()
    axes[0].plot(range(len(p)), p, "o-", color=COLORS["cycle_gan"], lw=2)
    axes[0].axvline(list(p.index).index(chosen["epochs"]), color=MUTED, ls=":", lw=1.5)
    axes[0].set_xticks(range(len(p)), p.index)
    axes[0].set(xlabel=f"epochs (dotted: {chosen['epochs']}, chosen and locked)")
    axes[0].set_title("1  Practice on day 0: how many epochs?", loc="left", fontsize=11, color=TEXT)
    x = np.arange(len(names))
    for ax, series, title in (
            (axes[1], [(u, t.loc[u].calibrated_change) for u in ("cycle_gan", "means", "offset")],
             "2  Real later days: directions it learned from"),
            (axes[2], [(k, t.loc["cycle_gan"][f"H_{k}"]) for k in ("spread4", "adjacent4")],
             "3  Cycle-GAN: directions it never saw")):
        w = 0.8 / len(series)
        for i, (k, v) in enumerate(series):
            v, at = v.reindex(names), x + (i - (len(series) - 1) / 2) * w
            ax.bar(at, v, w * 0.92, color=COLORS[k], label=NAMES[k])
            for xi, vi in zip(at, v):
                if vi < FLOOR:                                        # bar cut off: write its value
                    ax.text(xi, FLOOR + 0.01, f"{vi:.2f}", rotation=90, ha="center", va="bottom", fontsize=8, color="white")
        ax.set_ylim(FLOOR, 0.62)
        ax.set_xticks(x, [f"{sessions.monkey_of(n)} day {sessions.days_since_source(n)}" for n in names],
                      rotation=60, ha="right", fontsize=8)
        ax.set_title(title, loc="left", fontsize=11, color=TEXT)
        ax.legend(frameon=False, fontsize=9, loc="upper left", ncol=3)
    for ax in axes:
        ax.axhline(0, color=TEXT, lw=1)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Error change against no update (× V_S)\nbelow 0 = better, above 0 = harm")
    fig.suptitle(f"EXPLORATORY PILOT, development days only. Can a Cycle-GAN learn from 24 trials?  Answer by the rule: "
                 f"{gate['answer']}", fontsize=12, color=TEXT)
    fig.tight_layout()
    path = root / "days" / "cycle_gan_pilot.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    (REPO_ROOT / "docs" / "figures" / path.name).write_bytes(path.read_bytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("check", "practice", "days", "figure"), required=True)
    opt = ap.parse_args()
    res = load_paths()["results_root"]
    dict(check=stage_check, practice=stage_practice, days=stage_days, figure=stage_figure)[opt.stage](
        res, res / "cycle_gan_pilot", frozen_settings(res))


if __name__ == "__main__":
    main()
