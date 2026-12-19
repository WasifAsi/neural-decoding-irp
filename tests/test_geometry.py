"""Tests for irp.geometry (angles only, no data)."""
from itertools import combinations

import numpy as np
import pytest

from irp import geometry as g


def idx(deg):
    return [d // 45 for d in deg]


def test_spread4_multiplier_at_0deg():
    assert g.multiplier(idx([45, 135, 225, 315]), 0) == pytest.approx(0.75)


def test_adjacent4_multiplier_next_to_block():
    assert g.multiplier(idx([45, 90, 135, 180]), 0) == pytest.approx(4.34099, abs=1e-5)


def test_far_side_is_worse_than_next_to_block():
    cal = idx([45, 90, 135, 180])
    assert g.multiplier(cal, idx([270])[0]) > g.multiplier(cal, 0)


@pytest.mark.parametrize("n", range(1, 9))
def test_rank_by_number_of_directions(n):
    for cal in combinations(range(8), n):
        r = g.rank(cal)
        assert (r == 3) if n >= 3 else (r < 3), cal


def test_closed_form_equals_min_norm_lstsq_when_identifiable():
    for n in (3, 4, 5, 6, 7):
        for cal in combinations(range(8), n):
            for d in set(range(8)) - set(cal):
                assert g.multiplier(cal, d) == pytest.approx(g.multiplier_lstsq(cal, d), rel=1e-9)


def test_two_directions_not_identifiable_and_opposite_pair_estimates_only_b():
    for cal in ([0, 1], [0, 4], [3, 7]):
        assert not g.identifiable(cal) and np.isnan(g.multiplier(cal, 2))
    assert g.estimable([0, 4], [1, 0, 0])
    assert not g.estimable([0, 4], g.design([2])[0])
    assert not g.estimable([0, 1], [1, 0, 0])


def test_m1_is_one_over_n_and_m3_needs_five_directions():
    assert g.multiplier([0, 2, 5], 1, "M1") == pytest.approx(1 / 3)
    assert np.isnan(g.multiplier([1, 3, 5, 7], 0, "M3"))
    assert np.isfinite(g.multiplier([0, 1, 2, 4, 6], 3, "M3"))


def test_eight_directions_have_no_omitted_direction():
    assert g.omitted_table(range(8)) == []


def test_angular_distance():
    assert g.angular_distance(0, [1, 2]) == 45 and g.angular_distance(6, [1, 2]) == 135
