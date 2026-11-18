from pathlib import Path

import pytest

from opportunity_engine.evaluation.pairs import (
    PairLabel,
    load_pairs,
    nearest_pairs,
    separation,
    stratified_sample,
)
from opportunity_engine.stages.cluster import cosine_distances

SAME = PairLabel.SAME
DIFFERENT = PairLabel.DIFFERENT


def test_cosine_distances_of_known_vectors() -> None:
    distances = cosine_distances([[1.0, 0.0], [0.0, 1.0], [2.0, 0.0], [-1.0, 0.0]])
    assert distances[0, 1] == pytest.approx(1.0)
    assert distances[0, 2] == pytest.approx(0.0)
    assert distances[0, 3] == pytest.approx(2.0)
    assert distances[1, 1] == 0.0
    assert (distances == distances.T).all()


def test_cosine_distances_of_zero_vector_do_not_divide_by_zero() -> None:
    distances = cosine_distances([[0.0, 0.0], [1.0, 0.0]])
    assert distances[0, 1] == pytest.approx(1.0)


def test_nearest_pairs_returns_each_index_with_its_neighbor() -> None:
    distances = cosine_distances([[1.0, 0.0], [0.99, 0.1], [0.0, 1.0], [0.1, 0.99]])
    assert nearest_pairs(distances) == {(0, 1), (2, 3)}


def test_nearest_pairs_with_k_two() -> None:
    distances = cosine_distances([[1.0, 0.0], [0.99, 0.1], [0.0, 1.0]])
    assert nearest_pairs(distances, k=2) == {(0, 1), (0, 2), (1, 2)}


def test_nearest_pairs_of_one_vector_is_empty() -> None:
    assert nearest_pairs(cosine_distances([[1.0, 0.0]])) == set()


def test_stratified_sample_takes_from_every_band() -> None:
    items = list(range(100))
    keys = [float(item) for item in items]
    sample = stratified_sample(items, keys, n=10, bands=5, seed=1)
    assert len(sample) == 10
    assert sample == sorted(sample)
    for band in range(5):
        assert sum(band * 20 <= item < (band + 1) * 20 for item in sample) == 2


def test_stratified_sample_gives_remainder_to_first_bands() -> None:
    items = list(range(30))
    sample = stratified_sample(items, [float(item) for item in items], n=4, bands=3, seed=1)
    assert [sum(band * 10 <= item < (band + 1) * 10 for item in sample) for band in range(3)] == [
        2,
        1,
        1,
    ]


def test_stratified_sample_is_deterministic() -> None:
    items = list(range(50))
    keys = [float(item) for item in items]
    assert stratified_sample(items, keys, 10, 5, seed=3) == stratified_sample(
        items, keys, 10, 5, seed=3
    )


def test_stratified_sample_with_small_bands_gives_all_members() -> None:
    assert stratified_sample(["a", "b"], [0.2, 0.1], n=10, bands=2, seed=0) == ["b", "a"]


def test_stratified_sample_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError):
        stratified_sample([1, 2], [0.1], n=1, bands=1, seed=0)


def test_separation_of_perfectly_separated_pairs() -> None:
    result = separation([0.1, 0.2, 0.3, 0.4], [SAME, SAME, DIFFERENT, DIFFERENT])
    assert result.accuracy == 1.0
    assert result.auc == 1.0
    assert 0.2 <= result.threshold < 0.3
    assert (result.same_count, result.different_count) == (2, 2)


def test_separation_with_overlap() -> None:
    result = separation([0.1, 0.3, 0.2, 0.4], [SAME, SAME, DIFFERENT, DIFFERENT])
    assert result.accuracy == 0.75
    assert result.auc == 0.75


def test_separation_counts_ties_as_half() -> None:
    result = separation([0.2, 0.2], [SAME, DIFFERENT])
    assert result.auc == 0.5


def test_separation_when_all_pairs_are_different_by_label_order() -> None:
    result = separation([0.1, 0.2], [DIFFERENT, SAME])
    assert result.auc == 0.0
    assert result.accuracy == 0.5


def test_separation_needs_both_labels() -> None:
    with pytest.raises(ValueError):
        separation([0.1, 0.2], [SAME, SAME])


def test_load_pairs(tmp_path: Path) -> None:
    path = tmp_path / "pairs.yaml"
    path.write_text(
        "source: dev run\n"
        "pairs:\n"
        "  - id: p01\n"
        "    a: {statement: Molders lose time on color changes., actor: molders}\n"
        "    b: {statement: Purging between colors wastes resin.}\n"
        "    label: same\n"
        "    unsure: true\n"
        "    reason: both are changeover losses\n",
        encoding="utf-8",
    )
    pair_set = load_pairs(path)
    assert pair_set.pairs[0].label is SAME
    assert pair_set.pairs[0].unsure
    assert pair_set.pairs[0].b.actor is None


def test_load_pairs_rejects_unknown_label(tmp_path: Path) -> None:
    path = tmp_path / "pairs.yaml"
    path.write_text(
        "pairs:\n  - id: p01\n    a: {statement: x}\n    b: {statement: y}\n    label: maybe\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        load_pairs(path)
