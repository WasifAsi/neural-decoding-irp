"""EXPLORATORY time trend (rule: research log 2026-12-24): does D_s get more negative with days since source?

    rho_m     Spearman correlation of days and D_s inside monkey m
    combined  mean of the rho_m (equal weight)
    p         one-sided permutation p: D_s is shuffled inside each monkey, 10,000 times, seed 2026
    verdict   YES       rho_m < 0 in >= 3 of 4 monkeys and p(more negative) < 0.05
              OPPOSITE  rho_m > 0 in >= 3 of 4 monkeys and p(more positive) < 0.05
              NO CLEAR TREND otherwise
"""
import numpy as np
from scipy.stats import rankdata

N_PERM, SEED = 10_000, 2026
MIN_MONKEYS, ALPHA = 3, 0.05


def _unit_ranks(x) -> np.ndarray:
    """Ranks, centred and scaled to length 1, so that a dot product of two of them is Spearman's rho."""
    r = rankdata(x)
    r = r - r.mean()
    return r / np.sqrt((r ** 2).sum())


def trend(groups, n_perm=N_PERM, seed=SEED) -> dict:
    """groups: {monkey: (days, values)}. Returns rho and p per monkey, the combined rho and p, and the verdict."""
    rng = np.random.default_rng(seed)
    rho, null = {}, {}
    for m, (days, values) in groups.items():
        a, b = _unit_ranks(days), _unit_ranks(values)
        rho[m] = float(a @ b)
        null[m] = rng.permuted(np.tile(b, (n_perm, 1)), axis=1) @ a
    comb, comb_null = float(np.mean(list(rho.values()))), np.mean(list(null.values()), axis=0)

    def p_low(obs, sims):                                 # 1e-12: equal values count as "as extreme"
        return float((1 + (sims <= obs + 1e-12).sum()) / (n_perm + 1))

    p_neg, p_pos = p_low(comb, comb_null), p_low(-comb, -comb_null)
    n_neg, n_pos = sum(r < 0 for r in rho.values()), sum(r > 0 for r in rho.values())
    verdict = ("YES" if n_neg >= MIN_MONKEYS and p_neg < ALPHA else
               "OPPOSITE" if n_pos >= MIN_MONKEYS and p_pos < ALPHA else "NO CLEAR TREND")
    return dict(rho=rho, p={m: p_low(rho[m], null[m]) for m in rho}, combined=comb, p_negative=p_neg, p_positive=p_pos,
                n_negative=n_neg, verdict=verdict)


def slope_per_10_days(days, values) -> float:
    """Straight-line (least squares) change of the value per 10 days."""
    return float(10 * np.polyfit(np.asarray(days, float), np.asarray(values, float), 1)[0])
