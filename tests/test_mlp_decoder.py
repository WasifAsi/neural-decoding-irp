"""MLP read-out (EXPLORATORY): same inputs as ridge, repeatable training, and the labels of the rule."""
import numpy as np
import pandas as pd
import pytest

from irp import adapters as ad, mlp_decoder as mlp, model

FROZEN = dict(standardise="center", n_pca=6, alpha=1.0)


def curved_day(n):
    """Synthetic day: velocity is a curved function of the activity."""
    rng = np.random.default_rng(0)
    H, W, C = 3, 8, 12
    X = rng.poisson(4.0, (n, H + W, C)).astype(float)
    U = (np.sqrt(X) - np.sqrt(X).mean((0, 1)))[:, H:] @ np.linalg.qr(rng.normal(size=(C, 2)))[0]
    V = np.stack([U[..., 0] + 2 * np.abs(U[..., 1]), U[..., 1]], axis=-1) * 5
    return X, V, H, np.arange(n) % 8


@pytest.fixture(scope="module")
def ses():
    return curved_day(80)


@pytest.fixture(scope="module")
def dec(ses):
    return model.Decoder("center", None, 1.0).fit(ses[0], ses[1], ses[2])


@pytest.mark.parametrize("kind", ["none", "offset", "means"])
def test_ridge_on_the_new_inputs_equals_the_adapter(ses, dec, kind):
    X, V, H, d = ses
    a = ad.make(kind, dec, **(dict(d_adapt=8) if kind == "means" else {}))
    a.fit_trials(X + 1, d, H, dict(X=X, direction=d, n_hist=H), np.arange(16))
    new = mlp.ridge_readout(dec, mlp.adapted_features(a, X, H))
    assert np.abs(new - a.predict(X, H)).max() < 1e-12


def test_training_is_repeatable_and_a_path_contains_the_shorter_run(ses, dec):
    F, V = dec.features(ses[0]), ses[1]
    a, b, c = (mlp.MLPReadout(0.1, 5, s).fit(F, V).predict(F) for s in (0, 0, 1))
    assert np.array_equal(a, b) and not np.allclose(a, c)
    long = mlp.MLPReadout(0.1, 9, 0)
    at = {n: long.predict(F) for n in long.path(F, V, (5, 9))}
    assert np.array_equal(at[5], a) and not np.allclose(at[9], a)


def test_mlp_learns_a_curve_that_ridge_cannot():
    X, V, H, _ = curved_day(500)
    dec = model.Decoder("center", None, 1.0).fit(X[:400], V[:400], H)
    F = dec.features(X)
    net = mlp.MLPReadout(0.1, 160, 0).fit(F[:400], V[:400])
    assert model.r2(V[400:], net.predict(F[400:])) > model.r2(V[400:], mlp.ridge_readout(dec, F[400:])) + 0.1
    assert mlp.not_linear_share(F, net.predict(F)) > 0.05
    assert abs(mlp.not_linear_share(F, mlp.ridge_readout(dec, F))) < 1e-9


def test_fold_scores_ridge_equals_model_cv(ses):
    X, V, H, _ = ses
    cv = pd.concat([mlp.fold_scores(X, V, H, FROZEN, f, penalties=(1.0,), passes=(1, 2), starts=(0,))
                    for f in range(5)])
    ref = model.cv_grid(X, V, H, standardise=("center",), pca_dims=(6,), alphas=(1.0,))
    assert np.allclose(cv[cv.decoder == "ridge"].r2, ref.r2, atol=1e-12, rtol=0)
    assert len(cv[cv.decoder == "mlp"]) == 5 * 2


def test_choose_takes_the_best_and_breaks_ties_by_the_rule():
    def table(best):
        return pd.DataFrame([dict(decoder="mlp", penalty=a, passes=n, start=s, fold=f,
                                  r2=0.7 if (a, n) in best else 0.6)
                             for a in mlp.PENALTIES for n in mlp.PASSES for s in (0, 1) for f in (0, 1)])
    c = mlp.choose(table({(1.0, 40)}))
    assert (c["penalty"], c["passes"], c["edge"]) == (1.0, 40, "") and c["r2"] == pytest.approx(0.7)
    c = mlp.choose(table({(1.0, 80), (1.0, 20), (100.0, 20)}))
    assert (c["penalty"], c["passes"], c["edge"]) == (100.0, 20, "penalty")


def test_labels_and_overall_answer():
    down = [-0.4, -0.3, -0.5, -0.4, -0.3, 0.02]
    assert mlp.label(down, 5)["label"] == "HOLDS"
    assert mlp.label([-x for x in down], 5)["label"] == "REVERSED"
    assert mlp.label([-0.4, -0.3, -0.5, -0.4, 0.1, 0.1], 5)["label"] == "NOT SHOWN"      # count fails
    assert mlp.label([-0.01] * 5 + [0.9], 5)["label"] == "NOT SHOWN"                    # interval fails
    m = ("Chewie", "Mihili", "Jango", "Spike")
    H, N, X = "HOLDS", "NOT SHOWN", "INCONCLUSIVE"
    assert "all four" in mlp.overall(dict(zip(m, (H, H, H, H))))
    assert "exception is Mihili (INCONCLUSIVE)" in mlp.overall(dict(zip(m, (H, X, H, H))))
    assert mlp.overall(dict(zip(m, (H, N, N, H)))) == "Not shown in general with this MLP"
    assert mlp.overall(dict(zip(m, (H, X, X, H)))) == "INCONCLUSIVE"
    assert mlp.fit_to_test(0.67, 0.715) and not mlp.fit_to_test(0.66, 0.715)
