"""Final-session checks BEFORE any outcome (FROZEN.md §13) and the within-day staleness flag (§9).
FROZEN.md frozen 2026-12-20 (tag gate-B). Chewie's 6 final sessions and Mihili's 10; no decoder outcome, harm,
score or restriction result is computed here.

    python scripts/run_final_checks.py

Per monkey: the source decoder with the frozen hyperparameters (Chewie: must equal results/model/decoder.npz) and
the rule-based source constants (channels kept, k, λ0′, σ̂², τ, V_S, velocity SD). Per final session:
  1. loader checks (irp.data.load_session via run_audit.audit_session: SessionExcluded, missing channels)
  2. all matched channels present (Chewie 92, Mihili 94)
  3. every direction has ≥ 6 calibration-pool trials (largest budget)
  4. every frozen subset: trial positions inside the calibration half, trial_id = the loaded trial
  5. re-check of the B3 audit row (incl. mean_rate_hz) against results/audit/audit.csv (logged, not an exclusion)
Then, for sessions passing 1–4: the §9 flag (within_day.staleness on 4 blocks; only block 4's gains, the kept
fraction and the status are saved). Outputs in results/final_checks/: checks.csv, audit_compare.csv, flags.csv,
constants.csv, summary.txt, config.json.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import run_audit as ra  # noqa: E402  (audit_session: the B3 audit row)

from irp import adapters as ad, calib, data, model, score, sessions, within_day as wd  # noqa: E402
from irp.paths import REPO_ROOT, load_paths  # noqa: E402
from irp.trajectories import chronological_halves  # noqa: E402

MONKEYS = ("Chewie", "Mihili")
MATCHED = dict(Chewie=92, Mihili=94)            # CLAUDE.md decision 5
MAX_R = max(calib.TRIALS_PER_DIR)      # 6: the largest budget per direction
FROZEN_CHEWIE = dict(lambda0=0.0018, tau=0.0153, V_S=0.2249)


def source_constants(monkey, paths, chosen):
    """Frozen-hyperparameter decoder on the monkey's source day and its rule-based constants."""
    s0 = model.load(sessions.source(monkey), paths)
    dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
    src = dict(X=dec.session_X(s0), direction=s0.direction, n_hist=s0.n_hist)
    Zs = ad._scores(dec, ad._sqrt_kept(dec, src["X"]))[..., :ad.D_ADAPT]
    s2, tau = score.source_noise_tau(Zs[:, s0.n_hist:], s0.direction)
    const = dict(monkey=monkey, source=sessions.source(monkey), channels_matched=len(s0.channels),
                 channels_kept=len(dec.kept_channels), k=int(dec.components_.shape[0]),
                 lambda0_prime=ad.means_ridge(dec, src), sigma2_src=s2, tau=tau,
                 V_S=float((s0.V ** 2).sum(-1).mean()), vel_sd=float(dec.vel_sd_), n_trials=len(s0.direction))
    return dec, src, const


def same(a, b) -> bool:
    """Audit value from the CSV vs recomputed value: numeric with tolerance, else as text ('' == NaN)."""
    if (a is None or (isinstance(a, float) and np.isnan(a))) and b in ("", None):
        return True
    try:
        return bool(np.isclose(float(a), float(b), rtol=1e-9, atol=1e-12))
    except (TypeError, ValueError):
        return str(a) == str(b)


def subset_check(s, sub):
    """Number of frozen subsets of this session, and how many fail (outside the calibration half or wrong trial_id)."""
    calib_half = set(chronological_halves(len(s.direction))[0])
    bad = [r.Index for r in sub.itertuples()
           if not set(r.trial_pos) <= calib_half or list(s.trial_id[r.trial_pos]) != list(r.trial_id)]
    return len(sub), len(bad)


def main():
    paths = load_paths()
    out = paths["results_root"] / "final_checks"
    out.mkdir(parents=True, exist_ok=True)
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    audit = pd.read_csv(paths["results_root"] / "audit" / "audit.csv").set_index("session")
    subsets = calib.load_subsets(paths["results_root"] / "calib_subsets")
    files = {p.stem: p for p in paths["data_root"].rglob("*.mat")}
    checks, compare, flags, consts = [], [], [], []
    for monkey in MONKEYS:
        dec, src, const = source_constants(monkey, paths, chosen)
        if monkey == "Chewie":                                     # must reproduce the frozen values
            assert np.allclose(np.load(paths["results_root"] / "model" / "decoder.npz")["coef"], dec.coef_)
            for k, v in FROZEN_CHEWIE.items():
                assert abs(const["lambda0_prime" if k == "lambda0" else k] - v) < 5e-5, k
        consts.append(const)
        print(f"{monkey} source: {const}", flush=True)
        union = sorted(set().union(*(data.read_unit_names(p) for n, p in files.items() if n.startswith(monkey))),
                       key=data.electrode_number)
        for name in sessions.final(monkey):
            row = dict(monkey=monkey, session=name, days_since_source=sessions.days_since_source(name))
            try:
                arow, _ = ra.audit_session(files[name], union)
                row["c1_loader"] = not arow.get("excluded")
                row["c1_detail"] = arow.get("excluded") or ""
            except KeyError as e:                                   # a matched channel missing in the file
                arow, row["c1_loader"], row["c1_detail"] = None, False, f"KeyError: {e}"
            s = None
            if row["c1_loader"]:
                s = model.load(name, paths)
                row["n_channels"] = len(s.channels)
                row["c2_channels"] = len(s.channels) == MATCHED[monkey]
                pool = np.bincount(s.direction[chronological_halves(len(s.direction))[0]], minlength=data.N_DIRS)
                row["min_pool_per_dir"] = int(pool.min())
                row["c3_pool"] = bool(pool.min() >= MAX_R)
                row["n_subsets"], row["subsets_bad"] = subset_check(s, subsets[subsets.session == name])
                row["c4_subsets"] = row["subsets_bad"] == 0 and row["n_subsets"] == 276
                diffs = {c: (audit.loc[name, c], arow[c]) for c in arow
                         if c in audit.columns and not same(audit.loc[name, c], arow[c])}
                compare.append(dict(session=name, mean_rate_hz_audit=audit.loc[name, "mean_rate_hz"],
                                    mean_rate_hz_now=arow["mean_rate_hz"], n_columns_compared=sum(c in audit.columns for c in arow),
                                    n_differences=len(diffs), differences="; ".join(f"{c}: {a} -> {b}" for c, (a, b) in diffs.items())))
            row["passes"] = bool(row["c1_loader"] and row.get("c2_channels") and row.get("c3_pool") and row.get("c4_subsets"))
            checks.append(row)
            print(f"  {name}: passes={row['passes']}", flush=True)
            if row["passes"]:                                       # §9 flag, only for sessions kept
                X = dec.session_X(s)
                st = wd.staleness(dec, X, s.V, s.direction, s.n_hist, wd.blocks(len(s.direction)), src)
                status, kept = wd.stale_status(st[3]["gain_fixed"], st[3]["gain_oracle"])
                flags.append(dict(monkey=monkey, session=name, block_sizes=" ".join(str(b["n"]) for b in st),
                                  gain_fixed_b4=st[3]["gain_fixed"], gain_oracle_b4=st[3]["gain_oracle"],
                                  kept_fraction_b4=kept, status=status, flagged=status == "stale"))
    checks, compare, flags, consts = map(pd.DataFrame, (checks, compare, flags, consts))
    for df, f in ((checks, "checks.csv"), (compare, "audit_compare.csv"), (flags, "flags.csv"), (consts, "constants.csv")):
        df.to_csv(out / f, index=False)
    pd.set_option("display.width", 220)
    lines = ["Final-session checks before any outcome (FROZEN.md §13) and the §9 staleness flag.", "",
             "Source-day constants (frozen rules):", consts.round(5).to_string(index=False), "",
             "Session checks (c1 loader, c2 channels, c3 pool >= 6 per direction, c4 frozen subsets):",
             checks.to_string(index=False), "",
             "Audit re-check (B3 audit.csv vs now; mean_rate_hz and all other audit columns):",
             compare.to_string(index=False), "",
             "§9 flag (stale = kept fraction at block 4 < 0.5 with oracle gain >= 0.02):",
             flags.round(4).to_string(index=False), "",
             f"Excluded: {', '.join(checks.loc[~checks.passes, 'session']) or 'none'}; "
             f"flagged: {', '.join(flags.loc[flags.flagged, 'session']) or 'none'}"]
    text = "\n".join(lines)
    print(text)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=REPO_ROOT).stdout.strip()
    (out / "config.json").write_text(json.dumps(dict(code_commit=commit, frozen_tag="gate-B", max_r=MAX_R,
                                                     matched=MATCHED, kept_fraction=wd.KEPT_FRACTION,
                                                     min_oracle=wd.MIN_ORACLE, n_blocks=wd.N_BLOCKS), indent=2),
                                     encoding="utf-8")


if __name__ == "__main__":
    main()
