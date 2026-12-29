"""Drift-pattern comparison on made-up data (check 2 and 3 of the rule)."""
import numpy as np
import pytest

from irp import drift_pattern as dp
from irp.trajectories import split_half_indices

RNG = np.random.default_rng(0)
D = np.repeat(np.arange(8), 24)


def day(p, noise=0.0, rng=RNG):
    """Trials whose mean error per direction is p (8, 2)."""
    return p[D] + noise * rng.normal(size=(len(D), 2)), D


def test_shift_shrink_and_turn_are_removed_and_the_rest_is_kept():
    shared = np.array([0.4, -1.0]) - 0.7 * dp.OUT + 0.3 * dp.SIDE
    assert np.allclose(dp.remove_shared(shared), 0)
    p = RNG.normal(size=(8, 2))
    assert np.allclose(dp.remove_shared(p + shared), dp.remove_shared(p))
    assert np.allclose(dp.remove_shared(dp.remove_shared(p)), dp.remove_shared(p))


def test_equal_patterns_give_one_and_unrelated_patterns_about_zero():
    zero, p = np.zeros((8, 2)), RNG.normal(size=(8, 2))
    assert dp.across_days([day(p)] * 3, day(2 * p), day(zero)) == pytest.approx(1)
    sims = [dp.across_days([day(RNG.normal(size=(8, 2)))], day(RNG.normal(size=(8, 2))), day(zero)) for _ in range(400)]
    assert abs(np.mean(sims)) < 0.05
    assert 0.01 < np.mean(np.array(sims) > 0.5) < 0.08                      # about 4 in 100, as the rule says


def test_no_drift_does_not_look_similar_because_of_shared_source_noise():
    """Only noise: a shared source day would give about 0.5; separate source halves must not give more than 0."""
    zero = np.zeros((8, 2))
    sims, shared = [], []
    for _ in range(100):
        e, later, src = day(zero, 1), day(zero, 1), day(zero, 1)
        sims.append(dp.across_days([e], later, src))
        s = dp.dir_mean(*src)
        shared.append(dp.similarity(dp.remove_shared(dp.dir_mean(*e) - s), dp.remove_shared(dp.dir_mean(*later) - s)))
    assert np.mean(sims) < 0.05 and np.mean(shared) > 0.35


def test_same_day_similarity_separates_signal_from_noise():
    p, zero = dp.remove_shared(RNG.normal(size=(8, 2))), np.zeros((8, 2))
    assert dp.same_day([day(p, 0.3)], day(zero, 0.3)) > 0.9
    assert np.mean([dp.same_day([day(zero, 1)], day(zero, 1)) for _ in range(50)]) < 0.15


def test_turning_a_pattern():
    p = RNG.normal(size=(8, 2))
    assert np.allclose(dp.turned(dp.OUT, 3), dp.OUT) and np.allclose(dp.turned(dp.turned(p, 3), 5), p)
    q = np.zeros((8, 2))
    q[0] = [1, 0]                                                           # outwards at 0°
    assert np.allclose(dp.turned(q, 2)[2], [0, 1])                          # outwards at 90°
    assert np.allclose(dp.remove_shared(dp.turned(p, 1)), dp.turned(dp.remove_shared(p), 1))


def test_frame_map_recovers_target_directions():
    A = np.array([[0.2, -1.1], [-0.9, 0.1]])                                # mirrored, rotated, scaled
    V = np.repeat((dp.OUT[D] @ A.T)[:, None], 4, axis=1)
    M = dp.frame(V, D, np.ones(4, bool))
    assert np.allclose(dp.to_target_frame(dp.OUT[D] @ A.T, M), dp.OUT[D])


def test_source_halves_never_share_a_trial():
    for i in dp.SPLITS:
        a, b = split_half_indices(D, np.arange(len(D)), seed=i)
        assert not set(np.concatenate(a)) & set(np.concatenate(b))


def test_held_out_predictions_do_not_use_the_block_itself():
    X, V = RNG.poisson(4.0, (40, 9, 6)).astype(float), RNG.normal(size=(40, 6, 2))
    frozen = dict(standardise="center", n_pca=4, alpha=1.0)
    P = dp.held_out_predictions(X, V, 3, frozen)
    V2 = V.copy()
    V2[:8] += 100                                                           # first of 5 blocks
    assert np.allclose(dp.held_out_predictions(X, V2, 3, frozen)[:8], P[:8])


def test_labels_and_decision():
    ok = [0.7, 0.6, 0.8, 0.5, 0.9, -0.1]
    assert dp.label(ok, [0.1] * 7, True, 5)["label"] == dp.SIMILAR
    assert dp.label(ok, [0.1] * 7, False, 5)["label"] == dp.CANNOT_TELL
    assert dp.label(ok, [0.1] * 6 + [0.7], True, 5)["label"] == dp.NOT_SIMILAR
    assert dp.label([0.9, 0.9, 0.9, 0.9, -0.1, -0.1], [0] * 7, True, 5)["label"] == dp.NOT_SIMILAR
    assert dp.label([0.4] * 6, [0] * 7, True, 5)["label"] == dp.NOT_SIMILAR
    assert dp.measurable([0.4, 0.6], 0.5) and not dp.measurable([0.4, 0.6], 0.49)
    S, N, C = dp.SIMILAR, dp.NOT_SIMILAR, dp.CANNOT_TELL
    assert dp.decision([S, S, S, C]) == "GO"
    assert dp.decision([S, S, C, C]) == "STOP, inconclusive"
    assert dp.decision([S, S, N, C]) == "STOP, not similar in general"
