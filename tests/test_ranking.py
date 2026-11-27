"""Tests for the evidence score and the evidence ranker."""

import pytest

from factories import NOW, make_candidate
from opportunity_engine.config import ScoreWeights
from opportunity_engine.models import CostLevel, Gate, RunMetadata, SolutionGap
from opportunity_engine.ranking import (
    COST_VALUE,
    GAP_VALUE,
    MAX_SOURCES,
    EvidenceRanker,
    Ranker,
    score,
    sources_value,
)

WEIGHTS = ScoreWeights(sources=0.4, cost=0.3, gap=0.3)
RUN = RunMetadata(
    run_id="20261116-120000",
    timestamp=NOW,
    config_hash="0123456789abcdef",
    models={"extraction": "fake-small"},
)


def ranker(max_cards: int = 15) -> EvidenceRanker:
    return EvidenceRanker(WEIGHTS, max_cards, RUN)


def test_component_values() -> None:
    assert MAX_SOURCES == 5
    assert COST_VALUE == {
        CostLevel.NONE: 0.0,
        CostLevel.QUALITATIVE: 0.5,
        CostLevel.QUANTIFIED: 1.0,
    }
    assert GAP_VALUE == {
        SolutionGap.SOLVED: 0.0,
        SolutionGap.PARTIAL: 0.5,
        SolutionGap.OPEN: 1.0,
    }
    assert sources_value(0) == 0.0
    assert sources_value(2) == pytest.approx(0.4)
    assert sources_value(12) == 1.0


def test_score_is_the_weighted_sum() -> None:
    candidate = make_candidate(sources=3, level=CostLevel.QUALITATIVE, gap=SolutionGap.OPEN)
    breakdown = score(candidate, WEIGHTS)
    assert breakdown.sources == pytest.approx(0.6)
    assert breakdown.cost == 0.5
    assert breakdown.gap == 1.0
    assert (breakdown.w_sources, breakdown.w_cost, breakdown.w_gap) == (0.4, 0.3, 0.3)
    assert breakdown.total == pytest.approx(0.4 * 0.6 + 0.3 * 0.5 + 0.3 * 1.0)


def test_score_caps_the_sources() -> None:
    assert score(make_candidate(sources=5), WEIGHTS).total == pytest.approx(
        score(make_candidate(sources=12), WEIGHTS).total
    )


def test_score_needs_a_solution_gap() -> None:
    candidate = make_candidate().model_copy(update={"solution_gap": None})
    with pytest.raises(ValueError, match="no solution gap"):
        score(candidate, WEIGHTS)


def test_evidence_ranker_is_a_ranker() -> None:
    chosen: Ranker = ranker()
    assert chosen.rank([]) == []


def test_rank_orders_by_total() -> None:
    low = make_candidate("cl001", sources=2, level=CostLevel.QUALITATIVE)
    high = make_candidate("cl002", sources=4, gap=SolutionGap.OPEN)
    middle = make_candidate("cl003", sources=4)
    cards = ranker().rank([low, high, middle])
    assert [card.id for card in cards] == ["cl002", "cl003", "cl001"]
    totals = [card.score.total for card in cards]
    assert totals == sorted(totals, reverse=True)


def test_rank_breaks_a_tie_by_sources_then_cluster_id() -> None:
    candidates = [
        make_candidate("cl004", sources=6),
        make_candidate("cl003", sources=12),
        make_candidate("cl002", sources=6),
        make_candidate("cl001", sources=5),
    ]
    cards = ranker().rank(candidates)
    assert len({round(card.score.total, 9) for card in cards}) == 1
    assert [card.id for card in cards] == ["cl003", "cl002", "cl004", "cl001"]


def test_rank_treats_totals_with_float_noise_as_equal() -> None:
    # 0.4 * 0.6 + 0.3 * 1.0 + 0.3 * 0.5 and 0.4 * 0.6 + 0.3 * 0.5 + 0.3 * 1.0 are the
    # same total from different components.
    by_cost = make_candidate("cl002", sources=3)
    by_gap = make_candidate("cl001", sources=3, level=CostLevel.QUALITATIVE, gap=SolutionGap.OPEN)
    cards = ranker().rank([by_cost, by_gap])
    assert [card.id for card in cards] == ["cl001", "cl002"]


def test_rank_cuts_at_max_cards_and_never_pads() -> None:
    candidates = [make_candidate(f"cl00{index}", sources=index + 1) for index in range(1, 5)]
    assert [card.id for card in ranker(max_cards=2).rank(candidates)] == ["cl004", "cl003"]
    assert len(ranker(max_cards=15).rank(candidates)) == 4


def test_rank_skips_rejected_candidates() -> None:
    rejected = make_candidate("cl001", sources=9).model_copy(update={"rejected_by": [Gate.COST]})
    cards = ranker().rank([rejected, make_candidate("cl002")])
    assert [card.id for card in cards] == ["cl002"]


def test_rank_copies_the_candidate_into_the_card() -> None:
    candidate = make_candidate("cl007", sources=3)
    (card,) = ranker().rank([candidate])
    assert card.id == "cl007"
    assert card.run == RUN
    assert card.score == score(candidate, WEIGHTS)
    assert card.mixed is True
    for name in (
        "title",
        "statement",
        "actor",
        "process",
        "cost",
        "evidence",
        "source_groups",
        "independent_sources",
        "counted_sources",
        "related_clusters",
        "cost_signal",
        "existing_solutions",
        "solution_gap",
        "unverified_solutions",
        "affected_actors",
        "value_chain_stage",
        "sector_tags",
        "why_now",
    ):
        assert getattr(card, name) == getattr(candidate, name), name


@pytest.mark.parametrize("field", ["title", "value_chain_stage", "cost_signal"])
def test_rank_rejects_a_passed_candidate_without_header_fields(field: str) -> None:
    candidate = make_candidate("cl009").model_copy(update={field: None})
    with pytest.raises(ValueError, match="cl009"):
        ranker().rank([candidate])


def test_rank_rejects_duplicate_cluster_ids() -> None:
    with pytest.raises(ValueError, match="share a cluster id"):
        ranker().rank([make_candidate("cl001"), make_candidate("cl001")])


def test_score_and_order_use_the_counted_sources() -> None:
    papers = make_candidate("cl001", sources=6).model_copy(update={"counted_sources": 3})
    press = make_candidate("cl002", sources=4)

    assert score(papers, WEIGHTS).sources == pytest.approx(0.6)
    cards = ranker().rank([papers, press])

    assert [card.id for card in cards] == ["cl002", "cl001"]
    assert (cards[1].independent_sources, cards[1].counted_sources) == (6, 3)


def test_card_carries_the_related_clusters() -> None:
    candidate = make_candidate("cl001").model_copy(update={"related_clusters": ["cl004"]})
    (card,) = ranker().rank([candidate])
    assert card.related_clusters == ["cl004"]
