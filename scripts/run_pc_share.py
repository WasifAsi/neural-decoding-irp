"""Descriptive only (no rule, no verdict): variance share of the decoder's top PCs on each monkey's source day.

The adapters act on the top 16 PCs (adapters.D_ADAPT). Share = sum of the top-q eigenvalues / total variance of the
decoder's PCA input (centred sqrt counts of the kept channels, window bins, source day). Reported for q = 16 and
q = k (the decoder's PCA size: Chewie 40, Mihili 38 = all kept channels).

    python scripts/run_pc_share.py        -> results/final/pc_share.csv
"""
import json

import numpy as np
import pandas as pd

from irp import adapters as ad, model, sessions
from irp.paths import load_paths


def pc_shares(dec, s, qs):
    """Share of the source window variance in the top q PCs of the decoder's PCA, for each q."""
    S = np.sqrt(dec.session_X(s)[:, s.n_hist:][..., dec.keep_].astype(float)).reshape(-1, int(dec.keep_.sum()))
    ev = np.linalg.svd((S - dec.mean_) / dec.scale_, compute_uv=False) ** 2
    return {q: float(ev[:q].sum() / ev.sum()) for q in qs}


def main():
    paths = load_paths()
    chosen = json.loads((paths["results_root"] / "model" / "chosen.json").read_text(encoding="utf-8"))
    rows = []
    for monkey in ("Chewie", "Mihili"):
        s0 = model.load(sessions.source(monkey), paths)
        dec = model.Decoder(chosen["standardise"], chosen["n_pca"], chosen["alpha"]).fit_session(s0)
        k = int(dec.components_.shape[0])
        sh = pc_shares(dec, s0, (ad.D_ADAPT, k))
        rows.append(dict(monkey=monkey, source=s0.name, channels_kept=int(dec.keep_.sum()), k=k,
                         share_top16=sh[ad.D_ADAPT], share_top_k=sh[k]))
    df = pd.DataFrame(rows)
    out = paths["results_root"] / "final"
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "pc_share.csv", index=False)
    print(df.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
