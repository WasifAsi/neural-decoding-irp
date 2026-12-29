"""GRU read-out (EXPLORATORY): never sees the future, repeatable training, uses its memory, settings by the rule."""
import joblib
import numpy as np
import pandas as pd
import pytest
import torch

from irp import gru_decoder as gru, mlp_decoder as mlp, model

H = 3


def memory_day(n, delay=6):
    """Synthetic day: velocity follows the signal `delay` bins earlier (further back than the 4 bins of ridge)."""
    rng = np.random.default_rng(0)
    Z = rng.normal(size=(n, H + 12, 5))
    V = np.zeros((n, 12, 2))
    V[:, delay - H:] = 3 * Z[:, :H + 12 - delay, :2]
    return Z, V


@pytest.fixture(scope="module")
def day():
    return memory_day(40)


@pytest.fixture(scope="module")
def net(day):
    return gru.GRUReadout(1.0, 3, 0).fit(*day, H)


def test_output_shape_and_a_later_bin_never_changes_an_earlier_output(day, net):
    Z = day[0]
    p = net.predict(Z)
    assert p.shape == day[1].shape
    for t in (H + 1, H + 5, H + 11):
        Z2 = Z.copy()
        Z2[:, t:] += 10
        q = net.predict(Z2)
        assert np.array_equal(q[:, :t - H], p[:, :t - H]) and not np.allclose(q[:, t - H], p[:, t - H])


def test_memory_is_empty_at_the_start_of_every_trial(day, net):
    assert np.allclose(net.predict(day[0][7:8]), net.predict(day[0])[7:8], atol=1e-5)


def test_training_is_repeatable_and_a_path_contains_the_shorter_run(day, net):
    Z, V = day
    torch.manual_seed(99)                                                  # the global generator must not matter
    a, c = (gru.GRUReadout(1.0, 3, s).fit(Z, V, H).predict(Z) for s in (0, 1))
    assert np.array_equal(a, net.predict(Z)) and not np.allclose(a, c)
    long = gru.GRUReadout(1.0, 5, 0)
    at = {n: long.predict(Z) for n in long.path(Z, V, H, (3, 5))}
    assert np.array_equal(at[3], a) and not np.allclose(at[5], a)


def test_a_saved_network_gives_the_same_output(day, net, tmp_path):
    joblib.dump([net], tmp_path / "n.joblib")
    assert np.array_equal(joblib.load(tmp_path / "n.joblib")[0].predict(day[0]), net.predict(day[0]))


def test_gru_learns_something_ridge_cannot_see_and_needs_its_memory_for_it():
    Z, V = memory_day(350)
    net = gru.GRUReadout(0.1, 60, 0).fit(Z[:300], V[:300], H)
    assert model.r2(V[300:], net.predict(Z[300:])) > 0.5
    F = model.lagged(Z, H).reshape(350 * 12, -1)                           # the 4 bins ridge gets
    w = np.linalg.lstsq(F[:300 * 12], V[:300].reshape(-1, 2), rcond=None)[0]
    assert model.r2(V[300:], F[300 * 12:] @ w) < 0.1
    assert gru.memory_share(net, Z[300:]) > 0.5


def test_short_memory_equals_full_memory_in_the_first_window_bin(day, net):
    assert np.allclose(net.predict_short(day[0])[:, 0], net.predict(day[0])[:, 0], atol=1e-5)


def test_penalty_shrinks_weights(day):
    size = [sum(float((p.detach() ** 2).sum()) for n, p in gru.GRUReadout(a, 20, 0).fit(*day, H).net_.named_parameters()
                if "bias" not in n) for a in (0.1, 100.0)]
    assert size[1] < 0.5 * size[0]


def test_fold_scores_and_choice_use_the_gru_lists():
    rng = np.random.default_rng(1)
    X, V = rng.poisson(4.0, (30, H + 6, 8)).astype(float), rng.normal(size=(30, 6, 2))
    cv = gru.fold_scores(X, V, H, dict(standardise="center", n_pca=4, alpha=1.0), 0, 1.0, passes=(1, 2), starts=(0, 1))
    assert len(cv) == 4 and set(cv.decoder) == {"gru"} and np.isfinite(cv.r2).all()
    t = pd.DataFrame([dict(decoder="gru", penalty=a, passes=n, r2=0.7 if n == 320 else 0.6)
                      for a in gru.PENALTIES for n in gru.PASSES])
    c = mlp.choose(t, "gru", passes=gru.PASSES)
    assert (c["penalty"], c["passes"], c["edge"]) == (100.0, 320, "penalty passes")
    m = dict.fromkeys(("Chewie", "Mihili", "Jango", "Spike"), "HOLDS")
    assert mlp.overall(m, "GRU") == "The effect also holds with this GRU, in all four monkeys"
