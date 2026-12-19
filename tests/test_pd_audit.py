"""Tests for irp.pd_audit on synthetic cosine electrodes (no files needed)."""
import numpy as np

from irp import pd_audit, tuning
from irp.trajectories import chronological_halves


def cosine_rates(pd_deg, n_per_dir=30, depth=1.0, noise=0.5, seed=0):
    """(n, C) noisy cosine rates for electrodes with the given PDs, and the direction labels."""
    rng = np.random.default_rng(seed)
    direction = np.tile(np.arange(8), n_per_dir)
    theta = np.radians(direction * 45.0)[:, None]
    pd = np.radians(np.asarray(pd_deg, float))[None, :]
    return 5 + depth * np.cos(theta - pd) + noise * rng.standard_normal((len(direction), pd.shape[1])), direction


def session_dpd(rotation, n_elec=30, seed=0):
    """Signed ΔPD per electrode between a 'source' and a 'later' synthetic day rotated by `rotation`°."""
    rng = np.random.default_rng(seed)
    pds = rng.uniform(0, 360, n_elec)
    r0, d0 = cosine_rates(pds, seed=seed)
    r1, d1 = cosine_rates(pds + rotation, seed=seed + 100)
    return tuning.pd_difference(tuning.fit_cosine(r0, d0)["pd_deg"], tuning.fit_cosine(r1, d1)["pd_deg"])


def test_circ_mean_wraps():
    assert np.isclose(pd_audit.circ_mean_deg([350, 10]), 0, atol=1e-9)
    assert np.isclose(pd_audit.circ_mean_deg([170, -170]), -180, atol=1e-9)


def test_known_plus7_rotation_is_recovered_and_ci_excludes_0():
    groups = [session_dpd(7.0, seed=s) for s in range(5)]
    m, lo, hi = pd_audit.hierarchical_mean_ci(groups, n_boot=2000)
    assert abs(m - 7.0) < 2.0
    assert lo > 0 and lo < m < hi


def test_no_rotation_gives_ci_including_0():
    groups = [session_dpd(0.0, seed=s) for s in range(5)]
    m, lo, hi = pd_audit.hierarchical_mean_ci(groups, n_boot=2000)
    assert lo < 0 < hi
    m1, lo1, hi1 = pd_audit.bootstrap_mean_ci(groups[0], n_boot=2000)
    assert lo1 < 0 < hi1


def test_bootstrap_weights_and_constant_data():
    m, lo, hi = pd_audit.bootstrap_mean_ci([1.0, 3.0], w=[3.0, 1.0], n_boot=500)
    assert np.isclose(m, 1.5)
    assert pd_audit.bootstrap_mean_ci(np.full(10, 4.0), n_boot=100) == (4.0, 4.0, 4.0)


def test_split_dpd_same_day_is_near_zero():
    rates, direction = cosine_rates(np.linspace(0, 360, 40, endpoint=False), n_per_dir=40)
    h1, h2 = chronological_halves(len(direction))
    d = pd_audit.split_dpd(rates, direction, h1, h2)
    assert len(d) > 30 and abs(d.mean()) < 3


def test_reach_angles_fixed_map_keeps_a_rotation():
    """A mirrored + scaled frame map from the 'source day' maps a later 10° CCW rotation to +10°."""
    A = np.array([[0.0, 0.04], [0.04, 0.0]])                     # swap x/y (mirror), scale 1/25
    direction = np.repeat(np.arange(8), 5)
    th = np.radians(direction * 45.0 + 10.0)
    disp = np.column_stack([np.cos(th), np.sin(th)]) @ A.T
    ang = pd_audit.reach_angles(disp, A)
    change = pd_audit.wrap180(pd_audit.direction_circ_means(ang, direction) - np.arange(8) * 45.0)
    assert np.allclose(change, 10.0)


def test_similar_and_verdict_labels():
    assert pd_audit.similar(4.0, 7.0) and not pd_audit.similar(3.0, 7.0) and not pd_audit.similar(-5, 7)
    quiet = {"chrono": (0.5, -2, 3), "random": (-0.3, -2, 2)}
    real = pd_audit.verdict((7, 3, 11), [6, 8, 5, 9, -1], quiet, reach=0.5)
    assert real[0] == "Shared rotation (real)"
    assert pd_audit.verdict((7, 3, 11), [6, 8, 5, 9, -1], quiet, reach=6.0)[0] == "Behavioural"
    assert pd_audit.verdict((7, -1, 11), [6, 8, 5, 9, -1], quiet, reach=0.5)[0] == "Not different from noise"
    shifty = {"chrono": (5.0, 2, 8), "random": (0.0, -2, 2)}
    assert pd_audit.verdict((7, 3, 11), [6, 8, 5, 9, -1], shifty, reach=0.5)[0] == "Not different from noise"
    assert pd_audit.verdict((7, 3, 11), [6, 8, -5, 9, -1], quiet, reach=0.5)[0] == "Inconclusive"
