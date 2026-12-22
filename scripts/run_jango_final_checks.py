"""Study 2: FROZEN_v2.md §13 session exclusion checks on the 12 Jango final sessions (before any outcome).

No decoder prediction, harm, score or restriction outcome is computed here. Per final session:
  c1 loader: irp.model.load (Jango loader) works and the endpoint-vs-label fit R² > 0.5
  c2 channels: all 85 common electrodes present
  c3 calibration pool: every direction has >= 6 trials in the first ⌊n/2⌋ kept trials
  c4 frozen subsets: every subset's trial_pos lies in the calibration half and trial_id = the loaded trial
  c5 rate re-check (logged, not an exclusion): whole-session rate per channel from spike_counts (sum / duration)
     vs results/jango_audit/channel_rates.csv (from the `spikes` cells)
Outputs: results/final/Jango/final_checks/{checks.csv, rate_check.csv, summary.txt}.

    python scripts/run_jango_final_checks.py
"""
import h5py
import numpy as np
import pandas as pd

from irp import calib, jango, model, sessions
from irp.paths import load_paths
from irp.trajectories import chronological_halves

MIN_POOL = 6
STUDY = dict(monkey="Jango", n_channels=85, subsets="jango_calib_subsets", audit="jango_audit",
             title="Study 2: FROZEN_v2.md §13 exclusion checks, Jango final sessions (before any outcome)")
CHUNK = 100_000


def session_rates(path, duration):
    """Spike count per channel from spike_counts, summed in column chunks, / duration (Hz), with unit names."""
    with h5py.File(path, "r") as f:
        sc = f["xds/spike_counts"]
        tot = np.zeros(sc.shape[0])
        for a in range(0, sc.shape[1], CHUNK):
            tot += sc[:, a:a + CHUNK].sum(1)
    return tot / duration


def main(study=STUDY, role="final"):
    monkey = study["monkey"]
    names = getattr(sessions, role)(monkey)
    for name in names:
        sessions.check_not_final(name)                                 # a locked session must not look like a failed check
    paths = load_paths()
    out = paths["results_root"] / role / monkey / "final_checks"
    out.mkdir(parents=True, exist_ok=True)
    subsets = calib.load_subsets(paths["results_root"] / study["subsets"])
    audit_rates = pd.read_csv(paths["results_root"] / study["audit"] / "channel_rates.csv")
    rows, rate_rows = [], []
    for name in names:
        row = dict(session=name, days=sessions.days_since_source(name))
        try:
            s = model.load(name, paths)
            row.update(c1_loader=s.info["label_r2"] > 0.5, label_r2=s.info["label_r2"], n_kept=len(s.direction),
                       **{k: v for k, v in s.info.items() if k.startswith("dropped")})
        except Exception as e:                                         # loader failure = exclusion
            row.update(c1_loader=False, error=repr(e))
            rows.append(row)
            continue
        row["c2_channels"] = len(s.channels) == study["n_channels"]
        cal, _ = chronological_halves(len(s.direction))
        pool = np.bincount(s.direction[cal], minlength=8)
        row.update(c3_pool=bool(pool.min() >= MIN_POOL), min_pool=int(pool.min()))
        sub = subsets[subsets.session == name]
        ok = [all(p < len(cal) for p in r.trial_pos) and list(s.trial_id[r.trial_pos]) == list(r.trial_id)
              for r in sub.itertuples()]
        row.update(c4_subsets=bool(len(sub) == 276 and all(ok)), n_subsets=len(sub))
        row["passes"] = bool(row["c1_loader"] and row["c2_channels"] and row["c3_pool"] and row["c4_subsets"])

        path = next(paths["data_root"].rglob(f"{name}.mat"))
        b = jango.read_behaviour(path)
        rates = session_rates(path, b["duration"])
        ref = audit_rates[audit_rates.session == name].set_index("channel")["rate_hz"]
        diff = np.abs(rates - ref.reindex(b["unit_names"]).to_numpy())
        rate_rows += [dict(session=name, channel=c, rate_spike_counts=r, rate_audit=ref.get(c), abs_diff=dd)
                      for c, r, dd in zip(b["unit_names"], rates, diff)]
        row.update(rate_max_abs_diff_hz=float(np.nanmax(diff)))
        rows.append(row)
        print(f"{name}: passes={row['passes']} kept={row['n_kept']} min_pool={row['min_pool']} "
              f"label_r2={row['label_r2']:.3f} rate diff max {row['rate_max_abs_diff_hz']:.2e} Hz", flush=True)
    checks = pd.DataFrame(rows)
    checks.to_csv(out / "checks.csv", index=False)
    pd.DataFrame(rate_rows).to_csv(out / "rate_check.csv", index=False)
    n_ok = int(checks.passes.fillna(False).sum())
    text = "\n".join([
        study["title"],
        f"sessions passing all checks: {n_ok}/{len(checks)}; excluded: "
        + (", ".join(checks.session[~checks.passes.fillna(False)]) or "none"),
        f"label R² {checks.label_r2.min():.3f}-{checks.label_r2.max():.3f}; kept trials {checks.n_kept.min()}-"
        f"{checks.n_kept.max()}; min calibration pool per direction {checks.min_pool.min()}",
        f"rate re-check (spike_counts vs spikes cells): max |difference| {checks.rate_max_abs_diff_hz.max():.2e} Hz",
        f"session-count threshold: ceil(0.8 x {n_ok}) = {sessions.min_sessions(n_ok)}",
    ])
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
