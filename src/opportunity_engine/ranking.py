"""Ranking: the `Ranker` interface, the evidence score and the evidence ranker."""

from typing import Protocol

from opportunity_engine.config import ScoreWeights
from opportunity_engine.models import (
    Candidate,
    CostLevel,
    OpportunityCard,
    RunMetadata,
    ScoreBreakdown,
    SolutionGap,
)

MAX_SOURCES = 5
"""The number of sources at which the sources component reaches 1."""

COST_VALUE = {CostLevel.NONE: 0.0, CostLevel.QUALITATIVE: 0.5, CostLevel.QUANTIFIED: 1.0}
GAP_VALUE = {SolutionGap.SOLVED: 0.0, SolutionGap.PARTIAL: 0.5, SolutionGap.OPEN: 1.0}

_TOTAL_DECIMALS = 9


def sources_value(count: int) -> float:
    """Return the sources component: `min(count, MAX_SOURCES) / MAX_SOURCES`."""
    return min(count, MAX_SOURCES) / MAX_SOURCES


def score(candidate: Candidate, weights: ScoreWeights) -> ScoreBreakdown:
    """Return the evidence score of a candidate with its components and weights.

    The total is `w_sources * sources + w_cost * cost + w_gap * gap`. `sources` comes
    from the counted sources, `cost` from the candidate's cost level, and `gap` from
    its solution gap. Raises ValueError when the candidate has no solution gap.
    """
    if candidate.solution_gap is None:
        raise ValueError(f"candidate {candidate.cluster_id} has no solution gap")
    sources = sources_value(candidate.counted_sources)
    cost = COST_VALUE[candidate.cost_level]
    gap = GAP_VALUE[candidate.solution_gap]
    return ScoreBreakdown(
        sources=sources,
        cost=cost,
        gap=gap,
        w_sources=weights.sources,
        w_cost=weights.cost,
        w_gap=weights.gap,
        total=weights.sources * sources + weights.cost * cost + weights.gap * gap,
    )


def order_key(total: float, sources: int, cluster_id: str) -> tuple[float, int, str]:
    """Return the sort key of the ranking: the score total (rounded to 9 decimals)
    descending, then the number of counted sources descending, then the cluster id."""
    return (-round(total, _TOTAL_DECIMALS), -sources, cluster_id)


class Ranker(Protocol):
    """Turns the passed candidates into ranked cards."""

    def rank(self, candidates: list[Candidate]) -> list[OpportunityCard]:
        """Return the cards of the passed candidates, best first."""
        ...


class EvidenceRanker:
    """Ranks by the evidence score and keeps at most `max_cards` cards.

    `run` is the run metadata stored on every card.
    """

    def __init__(self, weights: ScoreWeights, max_cards: int, run: RunMetadata) -> None:
        self._weights = weights
        self._max_cards = max_cards
        self._run = run

    def rank(self, candidates: list[Candidate]) -> list[OpportunityCard]:
        """Return the cards of the passed candidates, best first, at most `max_cards`.

        Candidates that did not pass are skipped. The order is: the score total
        (rounded to 9 decimals) descending, then the number of counted sources
        descending, then the cluster id ascending. The id of a card is its cluster id.
        Raises ValueError when two passed candidates share a cluster id, or when a
        passed candidate has no title, value-chain stage, cost signal or solution gap.
        """
        passed = [candidate for candidate in candidates if candidate.passed]
        ids = [candidate.cluster_id for candidate in passed]
        if len(set(ids)) != len(ids):
            raise ValueError("two passed candidates share a cluster id")
        scored = [(score(candidate, self._weights), candidate) for candidate in passed]
        scored.sort(
            key=lambda pair: order_key(pair[0].total, pair[1].counted_sources, pair[1].cluster_id)
        )
        return [self._card(candidate, breakdown) for breakdown, candidate in scored][
            : self._max_cards
        ]

    def _card(self, candidate: Candidate, breakdown: ScoreBreakdown) -> OpportunityCard:
        """Build the card of one passed candidate."""
        if (
            candidate.title is None
            or candidate.value_chain_stage is None
            or candidate.cost_signal is None
            or candidate.solution_gap is None
        ):
            raise ValueError(
                f"candidate {candidate.cluster_id} passed the gates but has no title, "
                "value-chain stage, cost signal or solution gap"
            )
        return OpportunityCard(
            id=candidate.cluster_id,
            title=candidate.title,
            statement=candidate.statement,
            actor=candidate.actor or "",
            process=candidate.process or "",
            cost=candidate.cost or "",
            evidence=list(candidate.evidence),
            source_groups=[list(group) for group in candidate.source_groups],
            independent_sources=candidate.independent_sources,
            counted_sources=candidate.counted_sources,
            related_clusters=list(candidate.related_clusters),
            cost_signal=candidate.cost_signal,
            existing_solutions=list(candidate.existing_solutions),
            solution_gap=candidate.solution_gap,
            unverified_solutions=list(candidate.unverified_solutions),
            affected_actors=list(candidate.affected_actors),
            value_chain_stage=candidate.value_chain_stage,
            sector_tags=list(candidate.sector_tags),
            why_now=candidate.why_now,
            mixed=candidate.mixed,
            score=breakdown,
            run=self._run,
        )
