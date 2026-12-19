"""Smoke test: does the whole repo still run end to end? Run before each phase (< 5 minutes).

    python scripts/smoke_test.py

Uses Chewie source 2016-09-27 + ONE development session 2016-09-28 only; final and Mihili
sessions are never read (sessions.check_not_final). Prints a PASS/FAIL table; exit code 1 if any
check fails.

    1 environment   Python and package versions, `pip check`
    2 data          both sessions load; trial counts, 92 channels, tgtID label counts = audit.csv
    3 pipeline      direction means + chronological halves; tuning fits; ΔPD 09-28 = pd_change.csv
    4 calib         frozen subsets.csv SHA-256 = 704f9e79...; a few 09-28 subsets (metadata only)
    5 simulation    one tiny irp.simulate fit
    6 skeleton      PCA(10) + ridge, source -> 09-28 test half, then ridge refit on one frozen
                    subset (4 directions x 4 trials). NOT A RESULT: numbers are not interpreted;
                    it only proves the end-to-end path runs before model.py is built.
"""
import importlib.metadata as md
import platform
import subprocess
import sys
import time

import numpy as np
import pandas as pd

from irp import calib, data, sessions, simulate, tuning
from irp.paths import load_paths
from irp.trajectories import chronological_halves, direction_means, window_rates

SOURCE = sessions.source("Chewie")
DEV = "Chewie_20160928_001"
EXPECTED_SHA = "704f9e7987e77239b29a155e8af79a5be0de5be58a54132a8b42d1b0cbf3cae0"
N_CHANNELS = 92
PACKAGES = ("numpy", "scipy", "h5py", "pandas", "scikit-learn", "matplotlib", "pyyaml")

_cache = {}


def _session(name):
    """Load a session once (guarded: never a final session)."""
    sessions.check_not_final(name)
    if name not in _cache:
        files = {p.stem: p for p in load_paths()["data_root"].rglob(f"{name}.mat")}
        _cache[name] = data.load_session(files[name])
    return _cache[name]


# ---------------------------------------------------------------- checks: each returns (ok, detail)
def check_environment():
    vers = ", ".join(f"{p} {md.version(p)}" for p in PACKAGES)
    r = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True, text=True)
    detail = f"Python {platform.python_version()}; {vers}; pip check: {r.stdout.strip() or r.stderr.strip()}"
    return r.returncode == 0, detail


def check_data():
    audit = pd.read_csv(load_paths()["results_root"] / "audit" / "audit.csv").set_index("session")
    bad = []
    for name in (SOURCE, DEV):
        s, a = _session(name), audit.loc[name]
        counts = np.bincount(s.direction, minlength=8).tolist()
        want = [int(a[f"all_d{45 * d}"]) for d in range(8)]
        if len(s.direction) != a["n_kept"]:
            bad.append(f"{name} n_kept {len(s.direction)} != {a['n_kept']}")
        if len(s.channels) != N_CHANNELS or a["channels_used"] != N_CHANNELS:
            bad.append(f"{name} channels {len(s.channels)}")
        if counts != want:
            bad.append(f"{name} per-direction {counts} != {want}")
        if abs(s.info["label_r2"] - a["label_r2"]) > 1e-4:
            bad.append(f"{name} label_r2 {s.info['label_r2']} != {a['label_r2']}")
    if _session(SOURCE).channels != _session(DEV).channels:
        bad.append("channel lists differ")
    s0, s1 = _session(SOURCE), _session(DEV)
    detail = f"source {len(s0.direction)} trials, 09-28 {len(s1.direction)} trials, {len(s0.channels)} channels"
    return not bad, "; ".join(bad) or detail


def check_pipeline():
    s0, s1 = _session(SOURCE), _session(DEV)
    calib_idx, test_idx = chronological_halves(len(s1.direction))
    M, counts = direction_means(s1, trials=calib_idx)
    shapes_ok = M.shape == (8, 20, N_CHANNELS) and np.isfinite(M).all() and counts.min() > 0
    f0 = tuning.fit_cosine(tuning.movement_rates(s0), s0.direction)
    f1 = tuning.fit_cosine(tuning.movement_rates(s1), s1.direction)
    dpd = pd.Series(tuning.pd_difference(f0["pd_deg"], f1["pd_deg"]), index=s1.channels)
    ref = pd.read_csv(load_paths()["results_root"] / "tuning" / "pd_change.csv")
    ref = ref[ref.session == DEV].set_index("channel")["dpd"]
    common = ref.dropna().index
    diff = float(np.max(np.abs(tuning.pd_difference(ref[common], dpd[common])))) if len(common) else np.inf
    ok = shapes_ok and len(common) == N_CHANNELS and diff < 1e-6
    return ok, (f"direction means {M.shape}, halves {len(calib_idx)}/{len(test_idx)}; "
                f"ΔPD vs pd_change.csv: {len(common)} electrodes, max |diff| {diff:.1e}°")


def check_calib():
    out_dir = load_paths()["results_root"] / "calib_subsets"
    digest = calib.sha256(out_dir / "subsets.csv")
    if digest != EXPECTED_SHA:
        return False, f"SHA-256 {digest[:8]}... != {EXPECTED_SHA[:8]}..."
    df = calib.load_subsets(out_dir)                         # re-verifies against config.json
    dev = df[df.session == DEV]
    s1 = _session(DEV)
    pool = set(chronological_halves(len(s1.direction))[0])
    sample = dev.groupby("cell").head(1)
    bad = [r.cell for r in sample.itertuples()
           if len(r.trial_pos) != r.r * r.n_dirs or not set(r.trial_pos) <= pool
           or list(s1.trial_id[r.trial_pos]) != r.trial_id]
    return not bad, (f"SHA-256 {digest[:8]}... ok; {len(df)} rows; 09-28: {len(dev)} subsets; "
                     f"checked {len(sample)} (size, inside calibration half, trial_id) {'ok' if not bad else bad}")


def check_simulation():
    rng = np.random.default_rng(0)
    system = simulate.tuned_system(rng, d=8)
    out = simulate.simulate_fit(system, calib.arrangement("spread4", 0), r=2, lam0=0.1, rng=rng, with_score=True)
    ok = np.isfinite(out["delta2"]) and np.isfinite(out["R"]) and out["A0"].shape == (8, 8)
    return bool(ok), f"tuned_system d=8, spread4 r=2: Δ²_O {out['delta2']:.3g}, score {out['R']:.3g}"


def _features(session):
    """(n * W, C) sqrt counts per window bin and (n * W, 2) velocity, trial-major."""
    R = window_rates(session)
    return R.reshape(-1, R.shape[-1]), session.V.reshape(-1, 2)


def _rows(trials, W=20):
    return (np.asarray(trials)[:, None] * W + np.arange(W)).ravel()


def check_skeleton():
    from sklearn.decomposition import PCA
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler

    s0, s1 = _session(SOURCE), _session(DEV)
    X0, V0 = _features(s0)
    X1, V1 = _features(s1)
    keep = X0.std(0) > 0
    scaler = StandardScaler().fit(X0[:, keep])
    pca = PCA(10, random_state=0).fit(scaler.transform(X0[:, keep]))
    Z0, Z1 = pca.transform(scaler.transform(X0[:, keep])), pca.transform(scaler.transform(X1[:, keep]))
    src = Ridge(alpha=1.0).fit(Z0, V0)
    vel_sd = V0.std(0).mean()

    sub = calib.load_subsets(load_paths()["results_root"] / "calib_subsets")
    sub = sub[(sub.session == DEV) & (sub.cell == "4x4") & (sub.arrangement == "spread4")
              & (sub.rotation == 0) & (sub.seed == 0)].iloc[0]
    test = chronological_halves(len(s1.direction))[1]
    test_omit = test[np.isin(s1.direction[test], sub.omitted)]
    refit = Ridge(alpha=1.0).fit(Z1[_rows(sub.trial_pos)], V1[_rows(sub.trial_pos)])

    def nrmse(model, trials):
        r = _rows(trials)
        return float(np.sqrt(((model.predict(Z1[r]) - V1[r]) ** 2).mean()) / vel_sd)

    within = Ridge(alpha=1.0).fit(Z0[_rows(chronological_halves(len(s0.direction))[0])],
                                  V0[_rows(chronological_halves(len(s0.direction))[0])])
    r2_within = within.score(Z0[_rows(chronological_halves(len(s0.direction))[1])],
                             V0[_rows(chronological_halves(len(s0.direction))[1])])
    a, b = nrmse(src, test_omit), nrmse(refit, test_omit)
    ok = all(np.isfinite([a, b, r2_within, nrmse(src, test)]))
    return ok, (f"NOT A RESULT — source within-day R² {r2_within:.2f}; 09-28 test nRMSE {nrmse(src, test):.2f}; "
                f"omitted {sub.omitted}: no-adapt {a:.2f} -> refit on {len(sub.trial_pos)} trials {b:.2f} "
                f"(change {b - a:+.2f})")


CHECKS = [("1 environment", check_environment), ("2 data", check_data), ("3 pipeline", check_pipeline),
          ("4 calib subsets", check_calib), ("5 simulation", check_simulation), ("6 skeleton", check_skeleton)]


def run(checks=CHECKS) -> list:
    """Run each check; an exception counts as FAIL. Returns [(name, ok, detail, seconds)]."""
    results = []
    for name, fn in checks:
        t0 = time.time()
        try:
            ok, detail = fn()
        except Exception as e:                               # noqa: BLE001  (report, never crash)
            ok, detail = False, f"{type(e).__name__}: {e}"
        results.append((name, bool(ok), detail, time.time() - t0))
    return results


def report(results) -> int:
    """Print the PASS/FAIL table; return the exit code (0 = all pass)."""
    w = max(len(n) for n, *_ in results)
    print(f"\n{'check'.ljust(w)}  result  time   detail")
    for name, ok, detail, sec in results:
        print(f"{name.ljust(w)}  {'PASS' if ok else 'FAIL'}    {sec:5.1f}s {detail}")
    n_fail = sum(not ok for _, ok, *_ in results)
    print(f"\n{'ALL PASS' if n_fail == 0 else f'{n_fail} FAILED'} ({sum(r[3] for r in results):.0f} s)")
    return int(n_fail > 0)


def main() -> int:
    return report(run())


if __name__ == "__main__":
    sys.exit(main())
