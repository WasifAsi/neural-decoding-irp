"""Tests for irp.adapters on synthetic data (no files needed)."""
import numpy as np
import pytest

from irp import adapters as ad, model

H, W, C = 3, 20, 20


def make_day(n_per_dir=12, seed=0):
    """Direction-tuned Poisson counts (n, H + W, C), velocity and directions."""
    rng = np.random.default_rng(seed)
    pds = np.random.default_rng(7).uniform(0, 2 * np.pi, C)
    direction = np.tile(np.arange(8), n_per_dir)
    theta = np.radians(45.0 * direction)[:, None, None]
    lam = 3 + 2 * np.cos(theta - pds[None, None, :]) * np.ones((1, H + W, 1))
    X = rng.poisson(lam).astype(float)
    V = np.stack([np.cos(theta[:, :, 0]), np.sin(theta[:, :, 0])], -1) * np.ones((1, W, 1))
    return X, V + 0.05 * rng.standard_normal(V.shape), direction


@pytest.fixture(scope="module")
def setup():
    X, V, d = make_day()
    dec = model.Decoder("center", None, 1.0).fit(X, V, H)
    return dec, dict(X=X, direction=d, n_hist=H)


def test_identity_drift_gives_near_identity(setup):
    dec, src = setup
    Xc, _, dc = make_day(n_per_dir=3, seed=1)                    # same distribution as source
    off = ad.make("offset", dec).fit(Xc, dc, H, src)
    go = ad.make("gain_offset", dec).fit(Xc, dc, H, src)
    mm = ad.make("mmd", dec, lambda0=1e-2).fit(Xc, dc, H, src)
    assert np.abs(off.shift_).max() < 0.25
    assert np.median(np.abs(go.gain_ - 1)) < 0.25
    assert np.linalg.norm(mm.A_) < 0.5


def test_known_offset_and_gain_recovered(setup):
    dec, src = setup
    rng = np.random.default_rng(3)
    g, o = rng.uniform(0.7, 1.4, C), rng.uniform(0.0, 0.3, C)       # o >= 0 keeps g·√x + o >= 0
    S = np.sqrt(src["X"])
    Xc = (g * S + o) ** 2                                         # sqrt(Xc) = g * sqrt(X) + o exactly
    go = ad.make("gain_offset", dec).fit(Xc, src["direction"], H, src)
    keep = dec.keep_
    assert np.allclose(go.gain_, g[keep], atol=1e-8) and np.allclose(go.offset_, o[keep], atol=1e-8)
    assert np.allclose(go.predict(Xc, H), dec.predict(src["X"]), atol=1e-8)
    Xo = (S + o) ** 2
    off = ad.make("offset", dec).fit(Xo, src["direction"], H, src)
    assert np.allclose(off.shift_, o[keep], atol=1e-8)
    assert np.allclose(off.predict(Xo, H), dec.predict(src["X"]), atol=1e-8)


def test_composition_matching_uses_only_calibrated_directions(setup):
    dec, src = setup
    X2 = src["X"].copy()
    X2[~np.isin(src["direction"], [0, 1])] += 50                  # wild values in directions 2..7
    src2 = dict(src, X=X2)
    m = np.isin(src["direction"], [0, 1])
    a = ad.make("offset", dec).fit(src["X"][m], src["direction"][m], H, src)
    b = ad.make("offset", dec).fit(src["X"][m], src["direction"][m], H, src2)
    assert np.allclose(a.shift_, b.shift_) and np.allclose(a.shift_, 0)
    mm = ad.make("mmd", dec, lambda0=1e-2, max_iter=5).fit(src["X"][m], src["direction"][m], H, src)
    assert mm.source_dirs_ == [0, 1]


def test_mmd_gradient_matches_finite_differences():
    rng = np.random.default_rng(0)
    P, Y = rng.normal(size=(30, 4)), rng.normal(0.3, 1, size=(40, 4))
    A = 0.1 * rng.normal(size=(4, 4))
    bw = (0.7, 1.5)
    _, g = ad.mmd2_and_grad(P, Y, A, bw)
    num = np.zeros_like(A)
    for i in range(4):
        for j in range(4):
            E = np.zeros_like(A)
            E[i, j] = 1e-6
            num[i, j] = (ad.mmd2_and_grad(P, Y, A + E, bw)[0] - ad.mmd2_and_grad(P, Y, A - E, bw)[0]) / 2e-6
    assert np.allclose(g, num, rtol=1e-4, atol=1e-8)


def test_mmd_recovers_a_scaling_drift(setup):
    dec, src = setup
    Xc, _, dc = make_day(n_per_dir=3, seed=2)
    S = np.sqrt(Xc)
    Xd = (S + 0.5) ** 2                                           # shifted day
    none_err = np.mean((dec.predict(Xd) - dec.predict(Xc)) ** 2)
    mm = ad.make("mmd", dec, lambda0=1e-4).fit(Xd, dc, H, src)
    assert mm.opt_["objective"] < mm.opt_["objective_at_0"]
    assert np.mean((mm.predict(Xd, H) - dec.predict(Xc)) ** 2) < none_err


def test_calibration_trials_must_come_from_the_calibration_half():
    assert list(ad.calibration_trials(10, [0, 4])) == [0, 4]
    with pytest.raises(ValueError):
        ad.calibration_trials(10, [0, 5])                         # 5 is in the test half (5..9)


def test_none_equals_frozen_decoder_and_shapes(setup):
    dec, src = setup
    a = ad.make("none", dec).fit(src["X"][:16], src["direction"][:16], H, src)
    assert np.allclose(a.predict(src["X"], H), dec.predict(src["X"]))
    assert a.predict(src["X"][:3], H).shape == (3, W, 2)
    with pytest.raises(ValueError):
        ad.make("gain_offset", dec).fit(src["X"][src["direction"] == 0], np.zeros(12, int), H, src)


def test_unused_calibration_trials():
    d = np.tile(np.arange(8), 4)                                  # 32 trials, pool = 0..15
    out = ad.unused_calibration_trials(d, [0, 1, 8])
    assert list(out[0]) == [] and list(out[1]) == [9] and list(out[2]) == [2, 10]


# ---------------------------------------------------------------- FA stabilisation
@pytest.fixture(scope="module")
def fa_setup(setup):
    dec, src = setup
    return dec, src, ad.fit_source_fa(dec, src, 3)


def test_fa_identical_data_gives_identity(fa_setup):
    dec, src, sfa = fa_setup
    fa = ad.make("fa", dec, source_fa=sfa).fit(src["X"], src["direction"], H, src)
    assert np.allclose(fa.O_, np.eye(3), atol=1e-6)
    assert np.allclose(fa.mu_new_, fa.mu_src_)
    assert np.allclose(fa.predict(src["X"], H), dec.predict(src["X"]), atol=1e-6)


def test_fa_known_rotation_recovered_and_unstable_channels_excluded():
    rng = np.random.default_rng(5)
    L_src = rng.normal(size=(30, 4))
    R = np.linalg.qr(rng.normal(size=(4, 4)))[0]
    assert np.allclose(ad.procrustes(L_src @ R.T, L_src), R)
    L_new = L_src @ R.T
    bad = [2, 11, 25]
    L_new[bad] += 3 * rng.normal(size=(3, 4))                    # three channels change their loadings
    rot, S, _ = ad.stable_alignment(L_new, L_src, n_stable=20)
    assert np.allclose(rot, R, atol=1e-8) and not S[bad].any()


def test_fa_uses_only_calibration_trials_and_refuses_test_half(fa_setup):
    dec, src, sfa = fa_setup
    n = len(src["direction"])
    pos = np.arange(16)                                          # inside the calibration half (0..47)
    a = ad.make("fa", dec, source_fa=sfa).fit_trials(src["X"], src["direction"], H, src, pos)
    X2 = src["X"].copy()
    X2[16:] = np.random.default_rng(9).poisson(20, X2[16:].shape)  # every other trial changed
    b = ad.make("fa", dec, source_fa=sfa).fit_trials(X2, src["direction"], H, src, pos)
    assert np.allclose(a.O_, b.O_) and np.allclose(a.M_, b.M_) and np.allclose(a.mu_new_, b.mu_new_)
    with pytest.raises(ValueError):
        ad.make("fa", dec, source_fa=sfa).fit_trials(src["X"], src["direction"], H, src, [0, n - 1])


def test_fa_k_selection_rule():
    def rows(spread):                                            # fold values m + spread·(0..4): SE = spread·0.707
        return [dict(k=k, fold=f, loglik=m + spread * f) for k, m in [(2, -5.0), (4, -4.02), (6, -4.0)]
                for f in range(5)]
    assert ad.select_k(rows(0.05)) == 4                          # gap 0.02 < SE 0.035
    assert ad.select_k(rows(0.01)) == 6                          # gap 0.02 > SE 0.007


def test_means_ridge_equals_the_adapters_lambda0():
    X, V, d = make_day()
    dec = model.Decoder("center", None, 1.0).fit(X, V, H)
    src = dict(X=X, direction=d, n_hist=H)
    m = ad.make("means", dec).fit(X, d, H, src)
    assert ad.means_ridge(dec, src) == m.lambda0_
