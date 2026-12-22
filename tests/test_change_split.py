"""EXPLORATORY E6: the split is exact, direction-balanced, and separates size from aim."""
import numpy as np
import pandas as pd

from irp import change_split as cs


def fake(scale=1.0, seed=0):
    rng = np.random.default_rng(seed)
    d = np.repeat(np.arange(8), [3, 4, 5, 3, 4, 5, 3, 4])
    y, p = rng.normal(size=(2, len(d), 6, 2))
    return y, p, p + scale * rng.normal(size=p.shape), d


def test_split_is_exact():
    y, p, q, d = fake()
    for row in cs.split_rows({}, y, p, q, d, V_S=2.0):
        m = d == row["direction"]
        direct = (((y[m] - q[m]) ** 2).sum(-1).mean() - ((y[m] - p[m]) ** 2).sum(-1).mean()) / 2.0
        assert np.isclose(row["size"] + row["direction_part"], direct, atol=1e-12)
        assert np.isclose(row["change"], direct, atol=1e-12)


def test_perfect_update_removes_all_error():
    y, p, _, d = fake()
    for row in cs.split_rows({}, y, p, y, d, V_S=1.0):
        assert np.isclose(row["change"], -row["rr"]) and np.isclose(row["direction_part"], -2 * row["size"])


def test_balanced_weights_and_aim():
    y, p, q, d = fake()
    rows = []
    for rot, q_ in ((0, q), (1, p + 3 * (q - p))):
        for r_ in cs.split_rows(dict(session="s", adapter="a", arrangement="spread4", rotation=rot), y, p, q_, d, 1.0):
            r_["calibrated"] = r_["direction"] % 2 == rot
            rows.append(r_)
    rows = pd.DataFrame(rows)
    b = cs.balanced(rows).iloc[0]
    om = rows[~rows.calibrated]
    assert np.isclose(b.change, om.change.mean())                       # each direction once: plain mean, not n_test
    assert np.isclose(b["size"] + b.direction_part, b.change)
    # aim does not depend on the size of the change
    one = [pd.DataFrame(cs.split_rows(dict(session="s", adapter="a", arrangement="x"), y, p, p + s * (q - p), d, 1.0))
           .assign(calibrated=False) for s in (1.0, 5.0)]
    assert np.isclose(cs.balanced(one[0]).aim.iloc[0], cs.balanced(one[1]).aim.iloc[0])
