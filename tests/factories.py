"""Builders of valid models, shared by the tests."""

from datetime import UTC, date, datetime

from opportunity_engine.models import (
    Candidate,
    CostLevel,
    CostSignal,
    EvidenceItem,
    ExistingSolution,
    OpportunityCard,
    PainStatement,
    RunMetadata,
    ScoreBreakdown,
    SolutionGap,
    SolutionType,
    SourceType,
)

NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
URL = "https://widgetnews.example/black-widgets"
QUOTE = "Sorters lose about 120 EUR per tonne of black widgets."


def make_evidence(url: str = URL, quote: str = QUOTE) -> EvidenceItem:
    return EvidenceItem(
        url=url,
        domain="widgetnews.example",
        quote=quote,
        published_date=date(2025, 3, 1),
        source_type=SourceType.INDUSTRY_PRESS,
        retrieved_at=NOW,
    )


def make_statement() -> PainStatement:
    return PainStatement(
        statement="Recyclers cannot sort black widgets.",
        actor="recyclers",
        process="optical sorting",
        cost="120 EUR per tonne",
        cost_level=CostLevel.QUANTIFIED,
        quotes=[QUOTE],
        source_url=URL,
        source_type=SourceType.INDUSTRY_PRESS,
    )


def make_score() -> ScoreBreakdown:
    return ScoreBreakdown(
        sources=0.4, cost=1.0, gap=0.5, w_sources=0.4, w_cost=0.3, w_gap=0.3, total=0.61
    )


def make_card() -> OpportunityCard:
    evidence = make_evidence()
    other = make_evidence(url="https://widgets.example.org/report", quote="Black widgets end up")
    return OpportunityCard(
        id="c01",
        title="Black widgets are not sortable",
        statement="Recyclers cannot sort black widgets.",
        actor="recyclers",
        process="optical sorting",
        cost="120 EUR per tonne",
        evidence=[evidence, other],
        source_groups=[[evidence.url], [other.url]],
        independent_sources=2,
        counted_sources=2,
        cost_signal=CostSignal(
            level=CostLevel.QUANTIFIED, text="120 EUR per tonne", evidence_id=evidence.id
        ),
        existing_solutions=[
            ExistingSolution(
                name="SortCo",
                url="https://sortco.example",
                type=SolutionType.STARTUP,
                gap="Works only on rigid widgets.",
            )
        ],
        solution_gap=SolutionGap.PARTIAL,
        unverified_solutions=["WidgetSort"],
        affected_actors=["recyclers", "brand owners"],
        value_chain_stage="recycling",
        sector_tags=["widgets"],
        why_now="New sorting rules start in 2027.",
        mixed=False,
        score=make_score(),
        run=RunMetadata(
            run_id="20261116-120000",
            timestamp=NOW,
            config_hash="0123456789abcdef",
            models={"extraction": "fake-small"},
        ),
    )


def make_candidate(
    cluster_id: str = "cl001",
    sources: int = 2,
    level: CostLevel = CostLevel.QUANTIFIED,
    gap: SolutionGap = SolutionGap.PARTIAL,
) -> Candidate:
    """Return a passed candidate with one evidence page per independent source."""
    evidence = [
        make_evidence(url=f"https://site{index}.example/{cluster_id}") for index in range(sources)
    ]
    return Candidate(
        cluster_id=cluster_id,
        statement="Recyclers cannot sort black widgets.",
        actor="recyclers",
        process="optical sorting",
        cost="120 EUR per tonne",
        cost_level=level,
        mixed=True,
        evidence=evidence,
        source_groups=[[item.url] for item in evidence],
        independent_sources=sources,
        counted_sources=sources,
        sources_without_near_duplicates=sources,
        cost_signal=CostSignal(level=level, text="120 EUR per tonne", evidence_id=evidence[0].id),
        existing_solutions=[
            ExistingSolution(
                name="SortCo",
                url="https://sortco.example",
                type=SolutionType.STARTUP,
                gap="Works only on rigid widgets.",
            )
        ],
        solution_gap=gap,
        unverified_solutions=["WidgetSort"],
        title=f"Black widgets are not sortable ({cluster_id})",
        value_chain_stage="recycling",
        affected_actors=["brand owners"],
        sector_tags=["widgets"],
        why_now="New sorting rules start in 2027.",
    )
