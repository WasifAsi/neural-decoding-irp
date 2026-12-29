"""Cycle-GAN pilot: networks side by side = one alone, practice data, broken-run rule."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")

from irp import cycle_gan as cg  # noqa: E402


def _toy(M=3, n=40, C=5, K=4, m=30, seed=0):
    rng = np.random.default_rng(seed)
    return rng.poisson(2, (M, n, C)) ** 0.5, rng.poisson(2, (M, K, m, C)) ** 0.5


def test_stack_equals_ordinary_layers():
    gen = torch.Generator().manual_seed(0)
    net = cg.Stack(3, 5, 5, True, gen, "cpu")
    x = torch.rand(3, 7, 5)
    out = net(x)
    for i in range(3):
        y = x[i]
        for layer in range(3):
            lin = torch.nn.Linear(5, 5)
            lin.weight.data, lin.bias.data = net.params[2 * layer][i].detach().T, net.params[2 * layer + 1][i, 0].detach()
            y = torch.relu(lin(y))
        assert torch.allclose(out[i], y, atol=1e-6)


def test_side_by_side_equals_alone(monkeypatch):
    """Network i of a stack ends the same as when trained alone from the same start and the same draws."""
    new, ref = _toy()
    rand, randint, pick = torch.rand, torch.randint, [None]

    def full(shape):
        return (3, *tuple(shape)[1:])

    monkeypatch.setattr(torch, "rand", lambda shape, **k: rand(full(shape), **k)[pick[0]])
    monkeypatch.setattr(torch, "randint", lambda m, shape, **k: randint(m, full(shape), **k)[pick[0]])
    pick[0] = slice(None)
    _, G = next(cg.train(new, ref, (15,), 0.001, 1, device="cpu"))
    both = [p.detach().numpy() for p in G.params]
    for i in range(3):
        pick[0] = slice(i, i + 1)
        _, G = next(cg.train(new[i:i + 1], ref[i:i + 1], (15,), 0.001, 1, device="cpu"))
        for a, b in zip(both, G.params):
            np.testing.assert_allclose(a[i], b.detach().numpy()[0], atol=1e-5)


def test_training_learns_to_copy_and_is_repeatable():
    new, _ = _toy(M=1, n=200, C=12)
    ref = new.reshape(1, 4, 50, 12)
    log, runs = [], []
    for _ in range(2):
        for _, G in cg.train(new, ref, (1, 400), 0.001, 3, device="cpu", dropout=0.0, log=log):
            pass
        runs.append(cg.translate(G, new[0].reshape(10, 20, 12), "cpu"))
    assert log[1]["identity"] < 0.7 * log[0]["identity"]
    np.testing.assert_array_equal(*runs)
    assert runs[0].shape == (1, 10, 20, 12) and (runs[0] >= 0).all()


def test_reference_bins_repeat_only_the_same_direction():
    d = np.array([0, 0, 1, 1, 1, 2])
    S = np.repeat(d[:, None, None], 5, 1).astype(float)
    R = cg.reference_bins(S, d, 1, [1, 2])
    assert R.shape == (2, 12, 1) and (R[0] == 1).all() and (R[1] == 2).all()


def test_halves_and_damage():
    d = np.tile(np.arange(8), 5)
    h = cg.half_of_each_direction(d)
    assert all((h[d == k] == [0, 0, 1, 1, 1]).all() for k in range(8))
    X = np.random.default_rng(0).poisson(np.arange(1, 13), (30, 23, 12))
    kept = np.arange(1, 12)
    a, b = (cg.damage(X, kept, 0.25, np.random.default_rng(1)) for _ in range(2))
    np.testing.assert_array_equal(a, b)
    np.testing.assert_array_equal(a[..., 0], X[..., 0])           # a channel the decoder does not use
    moved = sum((a[..., c] > X[..., c]).any() for c in kept)      # spikes are only lost, unless channels were swapped
    assert 1 <= moved <= 3


def test_broken_rule():
    p = np.random.default_rng(0).normal(size=(6, 20, 2))
    assert not cg.is_broken(p, p)
    assert cg.is_broken(p * 0.3, p)                               # 9% of the variance
    q = p.copy()
    q[0, 0, 0] = np.nan
    assert cg.is_broken(q, p)
    assert cg.is_broken(np.full_like(p, np.nan), p)
