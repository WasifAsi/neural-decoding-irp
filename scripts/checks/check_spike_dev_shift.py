"""POST HOC check (after the Spike pilot): why is the frozen decoder so poor on 08-23, one day after the source?

Source + 4 development sessions only. Per session: total spike rate of the kept channels, how many channels fire more
than twice / less than half the source rate, the constant bias of the frozen decoder on the test half (as a share of
its error), test R² after removing that bias, and the CV R² of a decoder fitted within the session itself (is the
recording usable, are labels and target aligned?). Changes no rule or setting.
Writes results/spike_pilot/posthoc_shift.csv.    Usage: python scripts/checks/check_spike_dev_shift.py
"""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from irp import data, model, sessions
from irp.paths import load_paths
from irp.trajectories import chronological_halves


def one(name):
    paths = load_paths()
    c = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    s0, s = (model.load(n, paths) for n in (sessions.source("Spike"), name))
    dec = model.Decoder(c["standardise"], c["n_pca"], c["alpha"]).fit_session(s0)
    hz = [x.X[:, x.n_hist:][..., dec.keep_].mean((0, 1)) / (data.BIN_MS / 1000) for x in (s0, s)]
    ratio = hz[1] / hz[0]
    te = chronological_halves(len(s.direction))[1]
    V, P = s.V[te], dec.predict(dec.session_X(s), s.n_hist)[te]
    bias = (P - V).mean((0, 1))
    cv = model.cv_grid(s.X, s.V, s.n_hist, standardise=(c["standardise"],), pca_dims=(c["n_pca"],), alphas=(c["alpha"],))
    return dict(session=name, days=sessions.days_since_source(name), mean_rate_hz=hz[1].mean(), source_rate_hz=hz[0].mean(),
                channels_over_2x=int((ratio > 2).sum()), channels_under_half=int((ratio < 0.5).sum()), n_kept=len(ratio),
                r2_frozen=model.r2(V, P), bias_x=bias[0], bias_y=bias[1],
                bias_share_of_mse=float((bias ** 2).sum() / ((P - V) ** 2).sum(-1).mean()),
                r2_bias_removed=model.r2(V, P - bias), r2_within_session_cv=float(cv.r2.mean()))


if __name__ == "__main__":
    names = [sessions.source("Spike")] + sessions.development("Spike")
    with ProcessPoolExecutor(3) as ex:
        t = pd.DataFrame(ex.map(one, names))
    t.to_csv(load_paths()["results_root"] / "spike_pilot" / "posthoc_shift.csv", index=False)
    print(t.round(3).T.to_string(header=False))
