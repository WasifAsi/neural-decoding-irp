"""EXPLORATORY: a small GRU (a neural network with memory) as the read-out instead of ridge.
Rule: research log 2026-12-29, "does the layout effect hold with a GRU?" (e0269a5).

Only the last step changes. Channels, PCA and the adapters are the frozen ones:

    counts X --(adapter._scores)--> PCA scores Z --(one bin at a time, past only)--> GRU --> velocity
    (n, H + W, C)                   (n, H + W, k)                                            (n, W, 2)

The memory starts empty in every trial. The GRU is trained on the source day only and never retrained later.
"""
import numpy as np
import pandas as pd
import torch
from torch import nn

from irp import adapters as ad, model
from irp.mlp_decoder import PENALTIES, STARTS

torch.set_num_threads(1)                  # repeatable numbers; the scripts run several processes side by side

PASSES = (20, 40, 80, 160, 320)           # passes through the training data
HIDDEN, LEARNING_RATE, BATCH_TRIALS, MAX_GRAD_NORM = 32, 0.001, 10, 1.0
PENALTY_DIVISOR = 200                     # scikit-learn divides alpha by the batch size (200 bins) in the MLP


class _Net(nn.Module):
    def __init__(self, k):
        super().__init__()
        self.gru = nn.GRU(k, HIDDEN, batch_first=True)
        self.out = nn.Linear(HIDDEN, 2)

    def forward(self, z):
        return self.out(self.gru(z)[0])


class GRUReadout:
    """One GRU layer (32 units) from the scores Z (n, H + W, k) to window velocity (n, W, 2).
    Inputs are centred and divided by one common number (window bins of the training trials); the target likewise."""

    def __init__(self, penalty, passes, start):
        self.penalty, self.passes, self.start = float(penalty), int(passes), int(start)

    def _scale(self, Z):
        return torch.as_tensor((np.asarray(Z, float) - self.x_mean_) / self.x_scale_, dtype=torch.float32)

    def path(self, Z, V, n_hist, lengths):
        """Train up to max(lengths) passes; yields the length each time one of `lengths` is reached."""
        rows = np.asarray(Z, float)[:, n_hist:].reshape(-1, Z.shape[-1])
        self.n_hist_ = n_hist
        self.x_mean_, self.x_scale_ = rows.mean(0), float(np.sqrt(rows.var(0).mean()))
        self.y_mean_, self.y_scale_ = np.asarray(V, float).reshape(-1, 2).mean(0), model.velocity_sd(V)
        x = self._scale(Z)
        y = torch.as_tensor((np.asarray(V, float) - self.y_mean_) / self.y_scale_, dtype=torch.float32)
        with torch.random.fork_rng(devices=[]):                    # start values without touching the global generator
            torch.manual_seed(self.start)
            self.net_ = _Net(x.shape[-1])
        rng = torch.Generator().manual_seed(self.start)
        named = list(self.net_.named_parameters())
        opt = torch.optim.Adam([
            dict(params=[p for n, p in named if "bias" not in n], weight_decay=self.penalty / PENALTY_DIVISOR),
            dict(params=[p for n, p in named if "bias" in n], weight_decay=0.0)], lr=LEARNING_RATE)
        for i in range(1, max(lengths) + 1):
            for b in torch.randperm(len(x), generator=rng).split(BATCH_TRIALS):
                opt.zero_grad()
                loss = 0.5 * ((self.net_(x[b])[:, n_hist:] - y[b]) ** 2).mean()
                loss.backward()
                nn.utils.clip_grad_norm_(self.net_.parameters(), MAX_GRAD_NORM)
                opt.step()
            if i in lengths:
                yield i

    def fit(self, Z, V, n_hist):
        for _ in self.path(Z, V, n_hist, (self.passes,)):
            pass
        return self

    def _run(self, Z):
        """Velocity at every bin of Z, memory empty before the first bin."""
        with torch.no_grad():
            return self.net_(self._scale(Z)).numpy().astype(float) * self.y_scale_ + self.y_mean_

    def predict(self, Z) -> np.ndarray:
        return self._run(Z)[:, self.n_hist_:]

    def predict_short(self, Z, n_bins=model.N_LAGS) -> np.ndarray:
        """The same GRU when it may use only the last n_bins bins at each moment (as ridge and the MLP do)."""
        H = self.n_hist_
        return np.stack([self._run(Z[:, t - n_bins + 1:t + 1])[:, -1] for t in range(H, Z.shape[1])], axis=1)


def memory_share(net, Z) -> float:
    """1 − R² between the full-memory output (reference) and the short-memory output; 0 = older signal is not used."""
    return 1 - model.r2(net.predict(Z), net.predict_short(Z))


def fold_scores(X, V, n_hist, frozen, fold, penalty, passes=PASSES, starts=STARTS) -> pd.DataFrame:
    """Held-out R² of one penalty, every length and start, in one time block (PCA refitted without it)."""
    test = model.chrono_folds(len(X))[fold]
    train = np.setdiff1d(np.arange(len(X)), test)
    none = ad.make("none", model.Decoder(**frozen).fit(X[train], V[train], n_hist))
    Z, T = none._scores(X[train]), none._scores(X[test])
    rows = []
    for s in starts:
        net = GRUReadout(penalty, max(passes), s)
        for n in net.path(Z, V[train], n_hist, passes):
            rows.append(dict(decoder="gru", penalty=penalty, passes=n, start=s, fold=fold,
                             r2=model.r2(V[test], net.predict(T))))
    return pd.DataFrame(rows)


__all__ = ["GRUReadout", "PASSES", "PENALTIES", "STARTS", "fold_scores", "memory_share"]
