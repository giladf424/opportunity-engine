from evaluation_fakes import WordEmbedder, card
from opportunity_engine.evaluation.consistency import (
    carry_pair_labels,
    consistency,
    propose_pairs,
)
from opportunity_engine.models import OpportunityCard

RUNS: dict[str, list[OpportunityCard]] = {
    "run-a": [card("cl001", "Black widgets are lost."), card("cl002", "No technician.")],
    "run-b": [card("cl001", "No technician can be hired."), card("cl002", "Odor in pellets.")],
    "run-c": [],
}


def test_propose_pairs_each_card_with_its_nearest_in_the_other_run() -> None:
    file = propose_pairs(RUNS, WordEmbedder())

    assert (file.runs, file.top_n) == (["run-a", "run-b", "run-c"], 10)
    assert {(pair.run_a, pair.run_b) for pair in file.pairs} == {("run-a", "run-b")}
    assert (file.pairs[0].card_a, file.pairs[0].card_b, file.pairs[0].distance) == (
        "cl002",
        "cl001",
        0.0,
    )
    assert len({(pair.card_a, pair.card_b) for pair in file.pairs}) == len(file.pairs)
    assert all(pair.confirmed is None for pair in file.pairs)


def test_propose_looks_only_at_the_top_cards() -> None:
    file = propose_pairs(RUNS, WordEmbedder(), top_n=1)

    assert [(pair.card_a, pair.card_b) for pair in file.pairs] == [("cl001", "cl001")]


def test_overlap_counts_confirmed_pairs_and_uses_a_card_once() -> None:
    file = propose_pairs(RUNS, WordEmbedder())
    for pair in file.pairs:
        pair.confirmed = pair.card_a == "cl002"
    assert sum(bool(pair.confirmed) for pair in file.pairs) >= 1
    file.pairs.append(
        file.pairs[0].model_copy(update={"card_b": "cl002", "distance": 0.5, "confirmed": True})
    )

    report = consistency(file, RUNS)

    by_runs = {(entry.run_a, entry.run_b): entry for entry in report.per_pair}
    assert (by_runs["run-a", "run-b"].shared, by_runs["run-a", "run-b"].size) == (1, 2)
    assert by_runs["run-a", "run-b"].overlap == 0.5
    assert by_runs["run-a", "run-c"].overlap == 0.0
    assert report.average_overlap == 0.5 / 3
    assert report.unreviewed == 0


def test_two_runs_without_cards_agree() -> None:
    runs: dict[str, list[OpportunityCard]] = {"run-a": [], "run-b": []}

    report = consistency(propose_pairs(runs, WordEmbedder()), runs)

    assert report.average_overlap == 1.0


def test_carry_pair_labels_keeps_the_labels_of_the_same_pair() -> None:
    old = propose_pairs(RUNS, WordEmbedder())
    old.pairs[0].confirmed = True

    merged = carry_pair_labels(propose_pairs(RUNS, WordEmbedder()), old)

    assert [pair.confirmed for pair in merged.pairs][0] is True
    assert all(pair.confirmed is None for pair in merged.pairs[1:])
