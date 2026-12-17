"""Tests for irp.calib (synthetic direction labels; no data files needed)."""

import numpy as np
import pytest

from irp import calib
from irp.trajectories import chronological_halves

MONKEY, NAME = "Chewie", "Chewie_20990101_001"


def fake_directions(n=200, seed=0):
    """Shuffled blocks of 8, like the task (every direction ~n/8 times, spread over time)."""
    rng = np.random.default_rng(seed)
    return np.concatenate([rng.permutation(8) for _ in range(n // 8)])


@pytest.fixture(scope="module")
def subsets():
    return calib.make_subsets(MONKEY, NAME, fake_directions())


def test_arrangements_all_rotations():
    for rot in range(8):
        assert calib.arrangement("adjacent2", rot) == [rot, (rot + 1) % 8]
        assert calib.arrangement("opposite2", rot) == [rot, (rot + 4) % 8]
        assert calib.arrangement("adjacent4", rot) == [(rot + j) % 8 for j in range(4)]
        assert calib.arrangement("spread4", rot) == [(rot + j) % 8 for j in (0, 2, 4, 6)]
        assert sorted(calib.arrangement("all8", rot)) == list(range(8))


def test_distinct_rotations_counts_and_balance():
    expected = {"adjacent2": 8, "opposite2": 4, "adjacent4": 8, "spread4": 2, "all8": 1}
    for kind, n in expected.items():
        rots = calib.distinct_rotations(kind)
        assert len(rots) == n
        sets = [frozenset(calib.arrangement(kind, r)) for r in rots]
        assert len(set(sets)) == n
        # every direction is calibrated equally often over the distinct rotations
        counts = np.bincount(np.concatenate([calib.arrangement(kind, r) for r in rots]), minlength=8)
        assert len(set(counts)) == 1


def test_omitted_is_complement(subsets):
    for s in subsets:
        assert sorted(s["calibrated"] + s["omitted"]) == list(range(8))
        assert not set(s["calibrated"]) & set(s["omitted"])
        assert len(s["calibrated"]) == s["n_dirs"]


def test_only_calibration_pool(subsets):
    direction = fake_directions()
    pool, test = chronological_halves(len(direction))
    for s in subsets:
        assert set(s["trial_pos"]) <= set(pool.tolist())
        assert not set(s["trial_pos"]) & set(test.tolist())


def test_exact_counts_per_cell_and_direction(subsets):
    direction = fake_directions()
    for s in subsets:
        assert s["cell"] == f"{s['r']}x{s['n_dirs']}"
        d = direction[s["trial_pos"]]
        assert len(s["trial_pos"]) == s["r"] * s["n_dirs"] == len(set(s["trial_pos"]))
        for k in range(8):
            assert (d == k).sum() == (s["r"] if k in s["calibrated"] else 0)


def test_subset_counts_per_session(subsets):
    assert len(subsets) == 276
    per_cell = {}
    for s in subsets:
        per_cell[s["cell"]] = per_cell.get(s["cell"], 0) + 1
    for r in calib.TRIALS_PER_DIR:
        assert (per_cell[f"{r}x2"], per_cell[f"{r}x4"], per_cell[f"{r}x8"]) == (36, 30, 3)


def test_nested_over_budgets(subsets):
    by_key = {(s["arrangement"], s["rotation"], s["seed"], s["r"]): set(s["trial_pos"]) for s in subsets}
    for (kind, rot, seed, r), trials in by_key.items():
        for r2 in calib.TRIALS_PER_DIR:
            if r2 > r:
                assert trials <= by_key[(kind, rot, seed, r2)]


def test_paired_over_arrangements_and_rotations(subsets):
    """With seed k, a direction gets the same trials in every arrangement and rotation (same r)."""
    direction = fake_directions()
    seen = {}
    for s in subsets:
        for k in s["calibrated"]:
            trials = tuple(t for t in s["trial_pos"] if direction[t] == k)
            assert seen.setdefault((s["seed"], s["r"], k), trials) == trials


def test_same_seed_same_draw_different_seed_different_draw():
    d = fake_directions()
    a = calib.make_subsets(MONKEY, NAME, d)
    assert a == calib.make_subsets(MONKEY, NAME, d)
    draw = lambda subs, seed: [s["trial_pos"] for s in subs if s["seed"] == seed and s["r"] == 6]  # noqa: E731
    assert draw(a, 0) != draw(a, 1) != draw(a, 2) != draw(a, 0)


def test_seed_key_is_unique_across_monkeys():
    assert calib.seed_key("Chewie", "Chewie_20160928_001") == "Chewie_20160928_001"
    assert calib.seed_key("Mihili", "20140211_001") == "Mihili/20140211_001"
    d = fake_directions()
    a = calib.pool_orderings("Chewie", "20990101_001", d, seed=0)
    b = calib.pool_orderings("Mihili", "20990101_001", d, seed=0)
    assert any(not np.array_equal(a[k], b[k]) for k in range(8))


def test_trial_id_follows_positions():
    d = fake_directions()
    ids = np.arange(len(d)) * 3 + 7
    for s in calib.make_subsets(MONKEY, NAME, d, trial_id=ids, seeds=(0,)):
        assert s["trial_id"] == [int(ids[p]) for p in s["trial_pos"]]


def test_too_few_pool_trials_raises():
    d = np.array([0] * 20 + list(range(8)) * 10)     # directions 1..7 have only 5 pool trials
    with pytest.raises(ValueError, match="direction 1"):
        calib.pool_orderings(MONKEY, NAME, d, seed=0)


def test_save_load_roundtrip_and_refuse_overwrite(tmp_path, subsets):
    digest = calib.save_subsets(subsets, tmp_path, dict(note="test"))
    df = calib.load_subsets(tmp_path)
    assert len(df) == len(subsets)
    assert df.loc[0, "trial_pos"] == subsets[0]["trial_pos"]
    assert df.loc[0, "calibrated"] == subsets[0]["calibrated"]
    assert digest == calib.sha256(tmp_path / "subsets.csv")
    with pytest.raises(FileExistsError):
        calib.save_subsets(subsets, tmp_path, dict(note="again"))


def test_load_rejects_changed_file(tmp_path, subsets):
    calib.save_subsets(subsets[:5], tmp_path, {})
    path = tmp_path / "subsets.csv"
    path.write_text(path.read_text() + "tampered\n")
    with pytest.raises(ValueError, match="SHA-256"):
        calib.load_subsets(tmp_path)


def test_simulate_uses_calib_arrangements():
    from irp import simulate
    assert simulate.ARRANGEMENTS is calib.ARRANGEMENTS
    assert simulate.arrangement is calib.arrangement and simulate.omitted is calib.omitted
