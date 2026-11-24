"""Consistency: how much the top cards of several runs of the same config overlap.

Cluster ids differ between runs, so the cards of two runs are paired by embedding
distance and each pair is confirmed by hand. The pairs are stored as a YAML file in the
folder of the first run.
"""

from collections.abc import Mapping, Sequence
from itertools import combinations

from opportunity_engine.models import OpportunityCard, StrictModel
from opportunity_engine.providers.base import EmbeddingProvider
from opportunity_engine.stages.cluster import cosine_distances, embedding_text

TOP_N = 10


class CardPair(StrictModel):
    """A card of one run and a card of another run that may state the same pain point."""

    run_a: str
    card_a: str
    statement_a: str
    run_b: str
    card_b: str
    statement_b: str
    distance: float
    suggested: bool | None = None
    confirmed: bool | None = None


class ConsistencyFile(StrictModel):
    """The proposed card pairs of a set of runs. Only the first `top_n` cards of each
    run are compared."""

    runs: list[str]
    top_n: int
    pairs: list[CardPair]


class RunPairOverlap(StrictModel):
    """The overlap of the top cards of two runs.

    `shared` counts the confirmed pairs, each card used once. `overlap` is `shared`
    divided by `size`, the larger number of top cards of the two runs.
    """

    run_a: str
    run_b: str
    shared: int
    size: int
    overlap: float


class ConsistencyReport(StrictModel):
    """The overlap of every two runs and their average. While `unreviewed` is above
    zero the values are provisional, because an unreviewed pair counts as no match."""

    runs: list[str]
    top_n: int
    per_pair: list[RunPairOverlap]
    average_overlap: float
    unreviewed: int


def propose_pairs(
    runs: Mapping[str, Sequence[OpportunityCard]],
    embedder: EmbeddingProvider,
    top_n: int = TOP_N,
) -> ConsistencyFile:
    """Return the proposed card pairs of every two runs.

    For two runs, each top card of one is paired with its nearest top card of the
    other, in both directions and without repeats. The pairs of two runs are ordered by
    distance.
    """
    pairs: list[CardPair] = []
    for run_a, run_b in combinations(runs, 2):
        cards_a, cards_b = list(runs[run_a][:top_n]), list(runs[run_b][:top_n])
        if not cards_a or not cards_b:
            continue
        vectors = embedder.embed([embedding_text(card) for card in [*cards_a, *cards_b]])
        distances = cosine_distances(vectors)[: len(cards_a), len(cards_a) :]
        nearest = {(index, int(distances[index].argmin())) for index in range(len(cards_a))}
        nearest.update((int(distances[:, index].argmin()), index) for index in range(len(cards_b)))
        for a, b in sorted(nearest, key=lambda pair: (float(distances[pair]), pair)):
            pairs.append(
                CardPair(
                    run_a=run_a,
                    card_a=cards_a[a].id,
                    statement_a=cards_a[a].statement,
                    run_b=run_b,
                    card_b=cards_b[b].id,
                    statement_b=cards_b[b].statement,
                    distance=round(float(distances[a, b]), 4),
                )
            )
    return ConsistencyFile(runs=list(runs), top_n=top_n, pairs=pairs)


def carry_pair_labels(new: ConsistencyFile, old: ConsistencyFile) -> ConsistencyFile:
    """Return `new` with the `suggested` and `confirmed` values of `old`, for the pairs
    with the same runs, card ids and statements."""

    def key(pair: CardPair) -> tuple[str, ...]:
        return (
            pair.run_a,
            pair.card_a,
            pair.statement_a,
            pair.run_b,
            pair.card_b,
            pair.statement_b,
        )

    labels = {key(pair): (pair.suggested, pair.confirmed) for pair in old.pairs}
    merged = new.model_copy(deep=True)
    for pair in merged.pairs:
        label = labels.get(key(pair))
        if label is not None:
            pair.suggested, pair.confirmed = label
    return merged


def consistency(
    pairs: ConsistencyFile, runs: Mapping[str, Sequence[OpportunityCard]]
) -> ConsistencyReport:
    """Return the overlap of the top cards of every two runs in the pair file.

    Confirmed pairs are taken nearest first, and a card that is already used is
    skipped, so one card never counts twice. Two runs without cards have an overlap of
    1, because they agree.
    """
    per_pair: list[RunPairOverlap] = []
    for run_a, run_b in combinations(pairs.runs, 2):
        used_a: set[str] = set()
        used_b: set[str] = set()
        confirmed = [
            pair
            for pair in pairs.pairs
            if pair.confirmed and pair.run_a == run_a and pair.run_b == run_b
        ]
        for pair in sorted(confirmed, key=lambda pair: pair.distance):
            if pair.card_a not in used_a and pair.card_b not in used_b:
                used_a.add(pair.card_a)
                used_b.add(pair.card_b)
        size = max(len(runs[run_a][: pairs.top_n]), len(runs[run_b][: pairs.top_n]))
        per_pair.append(
            RunPairOverlap(
                run_a=run_a,
                run_b=run_b,
                shared=len(used_a),
                size=size,
                overlap=len(used_a) / size if size else 1.0,
            )
        )
    return ConsistencyReport(
        runs=pairs.runs,
        top_n=pairs.top_n,
        per_pair=per_pair,
        average_overlap=(
            sum(entry.overlap for entry in per_pair) / len(per_pair) if per_pair else 1.0
        ),
        unreviewed=sum(pair.confirmed is None for pair in pairs.pairs),
    )
