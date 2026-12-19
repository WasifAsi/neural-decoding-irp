"""Tests for irp.within_day on synthetic data (no files needed)."""
import numpy as np
import pytest

from irp import model, within_day as wd

H, W, C = 3, 20, 20


def make_day(n_per_dir=24, seed=0, drift=None):
    """Direction-tuned Poisson counts, trial-ordered; drift(pos in 0..1) -> (C,) offset in sqrt space."""
    rng = np.random.default_rng(seed)
    pds = np.random.default_rng(7).uniform(0, 2 * np.pi, C)
    direction = np.tile(np.arange(8), n_per_dir)
    theta = np.radians(45.0 * direction)[:, None, None]
    lam = 4 + 3 * np.cos(theta - pds[None, None, :]) * np.ones((1, H + W, 1))
    X = rng.poisson(lam).astype(float)
    V = np.stack([np.cos(theta[:, :, 0]), np.sin(theta[:, :, 0])], -1) * np.ones((1, W, 1))
    V = V + 0.05 * rng.standard_normal(V.shape)
    if drift is not None:
        pos = np.linspace(0, 1, len(direction))
        X = np.stack([(np.sqrt(X[i]) + drift(p)) ** 2 for i, p in enumerate(pos)])
    return X, V, direction


@pytest.fixture(scope="module")
def setup():
    X, V, d = make_day()
    dec = model.Decoder("center", None, 1.0).fit(X, V, H)
    return dec, dict(X=X, direction=d, n_hist=H)


def run(setup, drift, seed=1):
    dec, src = setup
    X, V, d = make_day(seed=seed, drift=drift)
    return wd.staleness(dec, X, V, d, H, wd.blocks(len(d)), src)


def test_blocks_are_contiguous_and_cover_all():
    b = wd.blocks(10)
    assert [list(x) for x in b] == [[0, 1, 2], [3, 4, 5], [6, 7], [8, 9]]


def test_constant_offset_gives_no_staleness(setup):
    o = np.random.default_rng(3).choice([-1, 1], C) * 0.6
    rows = run(setup, lambda p: o)
    for r in rows:
        assert r["gain_oracle"] > 0.05
        assert r["gain_fixed"] / r["gain_oracle"] > 0.9
    status, kept = wd.stale_status(rows[-1]["gain_fixed"], rows[-1]["gain_oracle"])
    assert status == "not stale" and kept > 0.9


def test_linear_trend_staleness_grows_with_block_distance(setup):
    o = np.random.default_rng(4).choice([-1, 1], C) * 0.8
    rows = run(setup, lambda p: o * p)
    loss = [r["gain_oracle"] - r["gain_fixed"] for r in rows]
    assert abs(loss[0]) < 1e-12                                  # block 1: fixed = oracle
    assert loss[1] < loss[2] < loss[3]
    assert wd.stale_status(rows[-1]["gain_fixed"], rows[-1]["gain_oracle"])[0] == "stale"


def test_drift_norms_constant_vs_trend(setup):
    dec, src = setup
    move = np.zeros(W, bool)
    move[6:16] = True
    for drift, small in [(lambda p: np.full(C, 0.5), True), (lambda p: np.full(C, 0.5) + p, False)]:
        X, _, d = make_day(seed=2, drift=drift)
        S = np.sqrt(X[:, H:])
        bl = wd.blocks(len(d))
        dirs = wd.shared_directions(d, bl, src["direction"])
        m = [wd.balanced_mean(S[b], d[b], move, dirs) for b in bl]
        m_src = wd.balanced_mean(np.sqrt(src["X"][:, H:]), src["direction"], move, dirs)
        out = wd.drift_norms(m_src, m[0], m[3])
        floor = wd.noise_floor(S[bl[0]], d[bl[0]], move, dirs)
        assert (out["ratio"] < 0.5) == small
        if small:
            assert out["within"] < 3 * floor


def test_stale_status_and_helpers():
    assert wd.stale_status(0.1, 0.01)[0] == "no offset to correct"
    assert wd.stale_status(0.04, 0.1) == ("stale", pytest.approx(0.4))
    assert wd.trial_rate([0, 30, 60]) == pytest.approx(2.0)
    c = wd.corr_ci(np.arange(20.0), np.arange(20.0) + np.random.default_rng(0).normal(0, 0.1, 20))
    assert c["r"] > 0.99 and c["lo"] < c["r"] < c["hi"]


def test_behaviour_measures():
    class S:
        n_hist = 0
    s = S()
    s.bin_start_ms = np.arange(-300, 700, 50)
    s.go_time, s.onset_time = np.array([1.0]), np.array([1.25])
    speed = np.zeros(20)
    speed[6:12] = [1, 3, 5, 3, 0.5, 0.2]                         # peak 5 at 100 ms; < 1 at 300 ms
    s.V = np.stack([speed, np.zeros(20)], -1)[None]
    b = wd.behaviour(s)
    assert b["rt_ms"][0] == pytest.approx(250) and b["peak_speed"][0] == 5 and b["duration_ms"][0] == 200
