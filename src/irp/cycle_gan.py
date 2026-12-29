"""EXPLORATORY PILOT: Cycle-GAN alignment (Ma et al. 2023, eLife 12:e84296) with calibration trials of few directions.
Rule: research log 2026-12-29, "can a small Cycle-GAN be trained with only 24 trials?" (5bc34e5).

Two forgers (generators) and two detectives (discriminators), trained on single 50 ms bins of sqrt counts:

    new day x2 --G2--> looks like day 0 --G1--> x2 again        D1: real day 0, or G2(x2)?
    day 0   x1 --G1--> looks like the new day --G2--> x1 again  D2: real new day, or G1(x1)?

Later only G2 is used: new-day sqrt counts -> G2 -> the frozen decoder.
Many independent networks are trained side by side: every weight has a first axis M (one slice per network). The
losses are summed over M and Adam works number by number, so the networks do not influence each other.
"""
import numpy as np
import torch

from irp import adapters as ad

WIDTHS, DROPOUT = 3, 0.2                    # 3 weight layers = 2 hidden layers
CYCLE, IDENTITY, D_LR_FACTOR = 5.0, 5.0, 10.0
LEARNING_RATES = (0.001, 0.0001)            # forger; the detective learns 10 times faster
EPOCHS = (200, 400, 800, 1600, 3200)
STEPS_PER_EPOCH = 2
SWAP_SHARE, MAX_LOSS = 0.25, 0.5            # practice damage: swapped channels, largest share of lost spikes
MIN_VAR_SHARE = 0.10                        # broken run: decoded movement hardly changes any more


# ---------------------------------------------------------------- networks
class Stack:
    """M separate networks n_in -> n_in -> n_in -> n_out (ReLU, dropout); input (M, batch, n_in)."""

    def __init__(self, M, n_in, n_out, relu_out, gen, device):
        self.relu_out, self.params = relu_out, []
        bound = n_in ** -0.5                                      # the default start of torch.nn.Linear
        for n in (n_in, n_in, n_out):
            for shape in ((M, n_in, n), (M, 1, n)):
                p = (torch.rand(shape, generator=gen, device=device) * 2 - 1) * bound
                self.params.append(p.requires_grad_())

    def __call__(self, x, gen=None, dropout=0.0):
        for i in range(WIDTHS):
            x = torch.baddbmm(self.params[2 * i + 1], x, self.params[2 * i])
            if i < WIDTHS - 1:
                if dropout:
                    x = x * (torch.rand(x.shape, generator=gen, device=x.device) >= dropout) / (1 - dropout)
                x = torch.relu(x)
        return torch.relu(x) if self.relu_out else x


def _each(loss):
    """Mean per network, then the sum over networks."""
    return loss.mean((1, 2)).sum()


def train(new, ref, epochs, lr, seed, device="cuda", dropout=DROPOUT, log=None):
    """Train M aligners; yields (epoch, G2) each time one of `epochs` is reached.

    new  (M, n, C)      calibration bins of the new day
    ref  (M, K, m, C)   day-0 bins of the same K directions (every direction is drawn equally often)
    log  a list: gets one dict of mean losses at each yielded epoch
    """
    new, ref = (torch.as_tensor(np.asarray(a, np.float32), device=device) for a in (new, ref))
    M, n, C = new.shape
    K, m, batch = ref.shape[1], ref.shape[2], n // STEPS_PER_EPOCH
    gen = torch.Generator(device).manual_seed(int(seed))
    G1, G2 = (Stack(M, C, C, True, gen, device) for _ in range(2))
    D1, D2 = (Stack(M, C, 1, False, gen, device) for _ in range(2))
    opt_g = torch.optim.Adam(G1.params + G2.params, lr=lr)
    opt_d = torch.optim.Adam(D1.params + D2.params, lr=lr * D_LR_FACTOR)
    nets = torch.arange(M, device=device)[:, None]
    k = torch.arange(batch, device=device)[None] % K

    def run(net, x):
        return net(x, gen, dropout)

    for epoch in range(1, max(epochs) + 1):
        order = torch.rand((M, n), generator=gen, device=device).argsort(1)
        for step in range(STEPS_PER_EPOCH):
            x2 = new[nets, order[:, step * batch:(step + 1) * batch]]
            x1 = ref[nets, k, torch.randint(m, (M, batch), generator=gen, device=device)]
            fake2, fake1 = run(G1, x1), run(G2, x2)
            loss_id = _each((run(G2, x1) - x1).abs()) + _each((run(G1, x2) - x2).abs())
            loss_cycle = _each((run(G2, fake2) - x1).abs()) + _each((run(G1, fake1) - x2).abs())
            loss_fool = _each((run(D2, fake2) - 1) ** 2) + _each((run(D1, fake1) - 1) ** 2)
            grads = torch.autograd.grad(loss_fool + IDENTITY * loss_id + CYCLE * loss_cycle, G1.params + G2.params)
            for p, g in zip(G1.params + G2.params, grads):
                p.grad = g
            opt_g.step()
            with torch.no_grad():                                 # fresh fakes from the updated forgers, as published
                fake2, fake1 = run(G1, x1), run(G2, x2)
            loss_d = 0.5 * (_each((run(D1, x1) - 1) ** 2) + _each(run(D1, fake1) ** 2)
                            + _each((run(D2, x2) - 1) ** 2) + _each(run(D2, fake2) ** 2))
            grads = torch.autograd.grad(loss_d, D1.params + D2.params)
            for p, g in zip(D1.params + D2.params, grads):
                p.grad = g
            opt_d.step()
        if epoch in epochs:
            if log is not None:
                log.append({"epoch": epoch, **{q: float(v.detach()) / M / 2 for q, v in dict(
                    identity=loss_id, cycle=loss_cycle, fool=loss_fool, detective=loss_d).items()}})
            yield epoch, G2


def translate(G2, S, device="cuda") -> np.ndarray:
    """New-day sqrt counts -> day-0-like sqrt counts, no dropout. S (n, T, C) shared by all networks, or (M, n, T, C)."""
    M, C = G2.params[0].shape[0], S.shape[-1]
    x = torch.as_tensor(np.asarray(S, np.float32), device=device)
    x = x.reshape(1, -1, C).expand(M, -1, C) if S.ndim == 3 else x.reshape(M, -1, C)
    with torch.no_grad():
        return G2(x).cpu().numpy().astype(float).reshape(M, *S.shape[-3:])


# ---------------------------------------------------------------- data for training
def bins(S, n_hist) -> np.ndarray:
    """(n_trials · W, C) movement-window bins of sqrt counts S (n, H + W, C)."""
    return S[:, n_hist:].reshape(-1, S.shape[-1])


def reference_bins(S, direction, n_hist, dirs) -> np.ndarray:
    """(len(dirs), m, C) day-0 window bins per direction; shorter directions are filled up by repeating their trials
    from the start (they are drawn at random anyway)."""
    per = [bins(S[direction == d], n_hist) for d in dirs]
    m = max(map(len, per))
    return np.stack([p[np.arange(m) % len(p)] for p in per])


def decode(dec, S, n_hist) -> np.ndarray:
    """The frozen decoder applied to sqrt counts of its kept channels (n, H + W, C)."""
    return ad._readout(dec, ad._scores(dec, S), n_hist)


def is_broken(pred, pred_none) -> bool:
    """Rule section 4: not finite, or decoded movement with < 10% of the variance it has without update."""
    if not np.isfinite(pred).all():
        return True
    return bool(np.var(pred, axis=(0, 1)).sum() < MIN_VAR_SHARE * np.var(pred_none, axis=(0, 1)).sum())


# ---------------------------------------------------------------- practice test (day 0 only)
def half_of_each_direction(direction) -> np.ndarray:
    """0 / 1 per trial: first or second half (in time) of the trials of its own direction."""
    out = np.zeros(len(direction), int)
    for d in np.unique(direction):
        pos = np.flatnonzero(direction == d)
        out[pos[len(pos) // 2:]] = 1
    return out


def damage(X, channels, swap_share, rng) -> np.ndarray:
    """Pretend new day from counts X (n, T, C): swap a share of `channels` with each other, and let each channel lose
    a random 0..50% of its spikes."""
    X = np.asarray(X).astype(int).copy()
    channels = np.asarray(channels)
    moved = rng.choice(channels, max(2, round(swap_share * len(channels))), replace=False)
    X[..., moved] = X[..., np.roll(moved, 1)]
    keep = 1 - rng.uniform(0, MAX_LOSS, len(channels))
    X[..., channels] = rng.binomial(X[..., channels], keep)
    return X.astype(float)
