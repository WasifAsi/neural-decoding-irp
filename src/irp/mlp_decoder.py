"""EXPLORATORY: a small neural network (MLP) as the read-out instead of ridge.
Rule: research log 2026-12-29, "does the layout effect hold with a small neural network?" (46bb7ad).

Only the last step changes. Channels, PCA, lags and the adapters are the frozen ones:

    counts X --(adapter._scores)--> PCA scores --(lagged)--> inputs F --> ridge  or  MLP --> velocity
    (n, H + W, C)                   (n, H + W, k)            (n, W, 4·k)                      (n, W, 2)

The MLP is trained on the source day only and never retrained on a later day.
"""
import numpy as np
import pandas as pd
from sklearn.neural_network import MLPRegressor

from irp import adapters as ad, layout_test as lt, model

PENALTIES = (0.1, 1.0, 10.0, 100.0)       # scikit-learn's alpha
PASSES = (10, 20, 40, 80, 160)            # passes through the training data
STARTS = (0, 1, 2, 3, 4)                  # random starts; averaged within a day, never extra data
HIDDEN, LEARNING_RATE, BATCH = 32, 0.001, 200
MAX_R2_GAP = 0.05                         # fit to test: at most this far below ridge


def adapted_features(adapter, X, n_hist) -> np.ndarray:
    """(n, W, 4·k) inputs of the read-out after an adapter ('none' gives the frozen source features)."""
    return model.lagged(adapter._scores(X), n_hist)


def ridge_readout(dec, F) -> np.ndarray:
    """The frozen ridge read-out applied to the same inputs (used by the checks)."""
    return F @ dec.coef_ + dec.intercept_


class MLPReadout:
    """One hidden layer (32 ReLU units) from the inputs F (n, W, p) to velocity (n, W, 2).
    Inputs are centred and divided by one common number, so PCs keep their relative size; the target likewise."""

    def __init__(self, penalty, passes, start):
        self.penalty, self.passes, self.start = float(penalty), int(passes), int(start)

    def path(self, F, V, lengths):
        """Train up to max(lengths) passes; yields the length each time one of `lengths` is reached."""
        x = np.asarray(F, float).reshape(-1, F.shape[-1])
        y = np.asarray(V, float).reshape(-1, 2)
        self.x_mean_, self.x_scale_ = x.mean(0), float(np.sqrt(x.var(0).mean()))
        self.y_mean_, self.y_scale_ = y.mean(0), model.velocity_sd(V)
        x, y = (x - self.x_mean_) / self.x_scale_, (y - self.y_mean_) / self.y_scale_
        # A generator, not a number: partial_fit would restart a number and shuffle every pass the same way.
        self.net_ = MLPRegressor(hidden_layer_sizes=(HIDDEN,), activation="relu", solver="adam", alpha=self.penalty,
                                 batch_size=BATCH, learning_rate_init=LEARNING_RATE,
                                 random_state=np.random.RandomState(self.start))
        for i in range(1, max(lengths) + 1):
            self.net_.partial_fit(x, y)
            if i in lengths:
                yield i

    def fit(self, F, V):
        for _ in self.path(F, V, (self.passes,)):
            pass
        return self

    def predict(self, F) -> np.ndarray:
        x = (np.asarray(F, float).reshape(-1, F.shape[-1]) - self.x_mean_) / self.x_scale_
        return (self.net_.predict(x) * self.y_scale_ + self.y_mean_).reshape(*F.shape[:-1], 2)


# ---------------------------------------------------------------- source day
def fold_scores(X, V, n_hist, frozen, fold, penalties=PENALTIES, passes=PASSES, starts=STARTS) -> pd.DataFrame:
    """Held-out R² of ridge and of every MLP setting and start in one time block (PCA refitted without it)."""
    test = model.chrono_folds(len(X))[fold]
    train = np.setdiff1d(np.arange(len(X)), test)
    dec = model.Decoder(**frozen).fit(X[train], V[train], n_hist)
    none = ad.make("none", dec)
    F, T = adapted_features(none, X[train], n_hist), adapted_features(none, X[test], n_hist)
    rows = [dict(decoder="ridge", fold=fold, r2=model.r2(V[test], ridge_readout(dec, T)))]
    for a in penalties:
        for s in starts:
            net = MLPReadout(a, max(passes), s)
            for n in net.path(F, V[train], passes):
                rows.append(dict(decoder="mlp", penalty=a, passes=n, start=s, fold=fold,
                                 r2=model.r2(V[test], net.predict(T))))
    return pd.DataFrame(rows)


def choose(cv, decoder="mlp", penalties=PENALTIES, passes=PASSES) -> dict:
    """Highest mean R² over blocks and starts; a tie goes to the shorter training, then the larger penalty."""
    m = cv[cv.decoder == decoder].groupby(["penalty", "passes"]).r2.mean().reset_index()
    b = m.sort_values(["r2", "passes", "penalty"], ascending=[False, True, False]).iloc[0]
    edge = [n for n, v, grid in (("penalty", b.penalty, penalties), ("passes", b.passes, passes))
            if v in (grid[0], grid[-1])]
    return dict(penalty=float(b.penalty), passes=int(b.passes), r2=float(b.r2), edge=" ".join(edge))


def fit_to_test(r2_mlp, r2_ridge) -> bool:
    return bool(r2_mlp >= r2_ridge - MAX_R2_GAP)


def not_linear_share(F, out) -> float:
    """Share of the MLP's own output that a straight-line fit from its inputs cannot copy (0 = a linear decoder)."""
    x, y = np.asarray(F, float).reshape(-1, F.shape[-1]), np.asarray(out, float).reshape(-1, 2)
    x = np.column_stack([x, np.ones(len(x))])
    return 1 - model.r2(y, x @ np.linalg.lstsq(x, y, rcond=None)[0])


# ---------------------------------------------------------------- verdict
def label(ds, n_min) -> dict:
    """HOLDS / REVERSED / NOT SHOWN from one D_s per day (count rule and 95% interval, both needed)."""
    ds = pd.Series(ds)
    v = lt.verdict(ds, n_min)
    n_pos = int((ds > 0).sum())
    name = "HOLDS" if v["passes"] else "REVERSED" if n_pos >= n_min and v["ci_low"] > 0 else "NOT SHOWN"
    v.pop("passes")
    return dict(v, n_positive=n_pos, label=name)


def overall(labels, name="MLP") -> str:
    """Overall answer from the four monkeys' labels ({monkey: label}, means update only)."""
    holds = [m for m, x in labels.items() if x == "HOLDS"]
    if sum(x == "INCONCLUSIVE" for x in labels.values()) >= 2:
        return "INCONCLUSIVE"
    if len(holds) == 4:
        return f"The effect also holds with this {name}, in all four monkeys"
    if len(holds) == 3:
        m = next(m for m in labels if m not in holds)
        return f"It holds in three of four; the exception is {m} ({labels[m]})"
    return f"Not shown in general with this {name}"
