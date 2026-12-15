"""Tests for irp.coverage on constructed trajectories (no files needed)."""
import numpy as np
import pytest

from irp import coverage as cv

W, C = 20, 10


def basis(seed=0):
    """Orthonormal vectors u1, u2, u3 in channel space (C,)."""
    Q, _ = np.linalg.qr(np.random.default_rng(seed).standard_normal((C, 3)))
    return Q.T


def planted(omitted_part, seed=0):
    """M (8, W, C): calibration directions 1-4 vary only along u1, u2 around a shared mean mu;
    direction 0 = mu + omitted_part (W, C). Other directions are random."""
    rng = np.random.default_rng(seed)
    u = basis(seed)
    mu = rng.standard_normal((W, C))
    M = rng.standard_normal((8, W, C))
    for d in (1, 2, 3, 4):
        M[d] = mu + np.outer(rng.standard_normal(W), u[0]) + np.outer(rng.standard_normal(W), u[1])
    calib = [1, 2, 3, 4]
    M[calib] -= M[calib].mean(0) - mu                             # make mu exactly their mean
    M[0] = mu + omitted_part
    return M, u


def test_inside_subspace_gives_zero():
    rng = np.random.default_rng(1)
    u = basis(0)
    part = np.outer(rng.standard_normal(W), u[0]) + np.outer(rng.standard_normal(W), u[1])
    M, _ = planted(part, seed=0)
    assert cv.coverage(M, [1, 2, 3, 4], 0, k=2) == pytest.approx(0, abs=1e-10)


def test_orthogonal_gives_one():
    rng = np.random.default_rng(2)
    u = basis(0)
    M, _ = planted(np.outer(rng.standard_normal(W), u[2]), seed=0)
    assert cv.coverage(M, [1, 2, 3, 4], 0, k=2) == pytest.approx(1, abs=1e-10)


def test_half_inside_gives_half():
    u = basis(0)
    t = np.ones(W)
    M, _ = planted(np.outer(t, u[0]) + np.outer(t, u[2]), seed=0)   # equal parts in and out
    assert cv.coverage(M, [1, 2, 3, 4], 0, k=2) == pytest.approx(0.5, abs=1e-10)


def test_mean_subtraction_is_used():
    """An omitted trajectory equal to the calibration mean has nothing left: flagged as NaN."""
    M, _ = planted(np.zeros((W, C)), seed=0)
    with pytest.warns(RuntimeWarning, match="undefined"):
        assert np.isnan(cv.coverage(M, [1, 2, 3, 4], 0, k=2))


def test_more_components_never_increase_coverage():
    M = np.random.default_rng(3).standard_normal((8, W, C))
    vals = [cv.coverage(M, [1, 2, 3, 4], 0, k) for k in (1, 2, 4, 6, 8)]
    assert all(a >= b - 1e-12 for a, b in zip(vals, vals[1:]))
    assert all(0 <= v <= 1 for v in vals)


def test_errors():
    M = np.random.default_rng(4).standard_normal((8, W, C))
    with pytest.raises(ValueError, match="in the calibration set"):
        cv.coverage(M, [0, 1, 2, 3], 0, k=2)
    with pytest.raises(ValueError, match="exceeds the rank"):
        cv.coverage(M, [1, 2, 3, 4], 0, k=C + 1)


@pytest.mark.parametrize("d", range(8))
def test_matched_sets_all_directions(d):
    A, B = cv.matched_sets(d)
    dist = lambda s: sorted(min((x - d) % 8, (d - x) % 8) * 45 for x in s)   # noqa: E731
    assert dist(A) == dist(B) == [45, 90, 135, 180]
    assert d not in A and d not in B and set(A) & set(B) == {(d + 4) % 8}   # share only the opposite


def test_matched_sets_wrap_around():
    assert cv.matched_sets(6) == ([7, 0, 1, 2], [2, 3, 4, 5])
    assert cv.matched_sets(0) == ([1, 2, 3, 4], [4, 5, 6, 7])
    assert cv.matched_sets(8 + 3) == cv.matched_sets(3)


def test_coverage_difference_shape_and_mirror():
    """For a mirror-symmetric fake (direction j <-> -j), D(0) = 0 because A and B are mirror images."""
    rng = np.random.default_rng(5)
    M = rng.standard_normal((8, W, C))
    D = cv.coverage_difference(M, k=2)
    assert D.shape == (8,) and np.all(np.abs(D) <= 1)
    F = np.diag(np.r_[-1.0, np.ones(C - 1)])                       # reflection in channel space
    for j in range(1, 4):
        M[8 - j] = M[j] @ F                                         # 315° mirrors 45°, ...
    M[0], M[4] = M[0] @ np.diag(np.r_[0.0, np.ones(C - 1)]), M[4] @ np.diag(np.r_[0.0, np.ones(C - 1)])
    assert cv.coverage_difference(M, k=2)[0] == pytest.approx(0, abs=1e-10)
