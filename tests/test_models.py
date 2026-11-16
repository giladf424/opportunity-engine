"""Tests for the data models."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from opportunity_engine.models import (
    SCHEMA_VERSION,
    Cluster,
    CostLevel,
    CostSignal,
    EvidenceItem,
    ExistingSolution,
    OpportunityCard,
    PainStatement,
    RunMetadata,
    ScoreBreakdown,
    SearchPass,
    SearchQuery,
    SearchResult,
    SolutionCheck,
    SolutionGap,
    SolutionType,
    SourceType,
    Usage,
    evidence_id,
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
        quote=QUOTE,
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
        independent_sources=2,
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
        affected_actors=["recyclers", "brand owners"],
        value_chain_stage="recycling",
        sector_tags=["widgets"],
        why_now="New sorting rules start in 2027.",
        score=make_score(),
        run=RunMetadata(
            run_id="20261116-120000",
            timestamp=NOW,
            config_hash="0123456789abcdef",
            models={"extraction": "fake-small"},
        ),
    )


def card_data(**changes: Any) -> dict[str, Any]:
    data = make_card().model_dump(mode="json")
    data.update(changes)
    return data


def test_card_json_round_trip() -> None:
    card = make_card()

    restored = OpportunityCard.model_validate_json(card.model_dump_json())

    assert restored == card
    assert restored.run.schema_version == SCHEMA_VERSION


def test_card_rejects_unknown_field() -> None:
    with pytest.raises(ValidationError, match="confidence"):
        OpportunityCard.model_validate(card_data(confidence=0.9))


@pytest.mark.parametrize("field", ["actor", "process", "cost"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_card_requires_granularity_fields(field: str, value: str | None) -> None:
    with pytest.raises(ValidationError, match=field):
        OpportunityCard.model_validate(card_data(**{field: value}))


def test_card_requires_score() -> None:
    data = card_data()
    del data["score"]

    with pytest.raises(ValidationError, match="score"):
        OpportunityCard.model_validate(data)


def test_card_rejects_cost_signal_without_matching_evidence() -> None:
    signal = {"level": "quantified", "text": "120 EUR per tonne", "evidence_id": "deadbeef"}

    with pytest.raises(ValidationError, match="evidence_id"):
        OpportunityCard.model_validate(card_data(cost_signal=signal))


def test_evidence_id_is_hash_of_url_and_quote() -> None:
    item = make_evidence()

    assert item.id == evidence_id(URL, QUOTE)
    assert len(item.id) == 8
    assert make_evidence().id == item.id
    assert make_evidence(quote="Another quote.").id != item.id


def test_evidence_rejects_wrong_id() -> None:
    data = make_evidence().model_dump(mode="json")
    data["id"] = "deadbeef"

    with pytest.raises(ValidationError, match="id does not match"):
        EvidenceItem.model_validate(data)


def test_evidence_keeps_quote_verbatim() -> None:
    quote = "  spaced quote \n"

    assert make_evidence(quote=quote).quote == quote


def test_evidence_requires_timezone() -> None:
    data = make_evidence().model_dump(mode="json")
    data["retrieved_at"] = "2026-11-16T12:00:00"

    with pytest.raises(ValidationError, match="retrieved_at"):
        EvidenceItem.model_validate(data)


def test_cost_signal_none_has_no_text() -> None:
    assert CostSignal(level=CostLevel.NONE).text is None

    with pytest.raises(ValidationError, match="level none"):
        CostSignal(level=CostLevel.NONE, text="high cost")


@pytest.mark.parametrize("level", [CostLevel.QUANTIFIED, CostLevel.QUALITATIVE])
def test_cost_signal_with_level_needs_text_and_evidence(level: CostLevel) -> None:
    with pytest.raises(ValidationError, match="needs text"):
        CostSignal(level=level, text="high cost")
    with pytest.raises(ValidationError, match="needs text"):
        CostSignal(level=level, evidence_id="abc12345")


def test_score_total_must_match_components() -> None:
    data = make_score().model_dump()
    data["total"] = 0.9

    with pytest.raises(ValidationError, match="weighted sum"):
        ScoreBreakdown.model_validate(data)


def test_score_component_must_be_in_unit_range() -> None:
    data = make_score().model_dump()
    data["sources"] = 1.2

    with pytest.raises(ValidationError, match="sources"):
        ScoreBreakdown.model_validate(data)


def test_discovery_query() -> None:
    query = SearchQuery(
        text="widget sorting problems",
        include_domains=["widgetnews.example"],
        start_published_date=date(2023, 11, 16),
        num_results=10,
        search_pass=SearchPass.DISCOVERY,
    )

    assert query.cluster_id is None
    assert SearchQuery.model_validate_json(query.model_dump_json()) == query


def test_query_cluster_id_must_match_pass() -> None:
    with pytest.raises(ValidationError, match="needs a cluster_id"):
        SearchQuery(text="q", num_results=5, search_pass=SearchPass.FOLLOWUP)
    with pytest.raises(ValidationError, match="must not have a cluster_id"):
        SearchQuery(text="q", num_results=5, search_pass=SearchPass.DISCOVERY, cluster_id="k1")


def test_search_result_round_trip() -> None:
    result = SearchResult(
        url=URL,
        domain="widgetnews.example",
        title="Black widgets",
        retrieved_at=NOW,
        text="Full page text.",
    )

    assert result.published_date is None
    assert SearchResult.model_validate_json(result.model_dump_json()) == result


def test_pain_statement_allows_missing_granularity_fields() -> None:
    statement = PainStatement(
        statement="Widgets are wasted.",
        cost_level=CostLevel.NONE,
        quote=QUOTE,
        source_url=URL,
        source_type=SourceType.OTHER,
    )

    assert (statement.actor, statement.process, statement.cost) == (None, None, None)


def test_enum_rejects_unknown_value() -> None:
    data = make_statement().model_dump(mode="json")
    data["source_type"] = "blog"

    with pytest.raises(ValidationError, match="source_type"):
        PainStatement.model_validate(data)


def test_cluster_round_trip_and_needs_members() -> None:
    cluster = Cluster(
        id="k1",
        statement="Recyclers cannot sort black widgets.",
        actor="recyclers",
        process="optical sorting",
        cost_level=CostLevel.QUANTIFIED,
        members=[make_statement()],
        preliminary_score=2.0,
    )

    assert Cluster.model_validate_json(cluster.model_dump_json()) == cluster
    with pytest.raises(ValidationError, match="members"):
        Cluster.model_validate({**cluster.model_dump(mode="json"), "members": []})


def test_solution_check_round_trip() -> None:
    evidence = make_evidence()
    check = SolutionCheck(
        cluster_id="k1",
        solution_gap=SolutionGap.OPEN,
        cost_signal=CostSignal(
            level=CostLevel.QUALITATIVE, text="costly rejects", evidence_id=evidence.id
        ),
        evidence=[evidence],
    )

    assert check.existing_solutions == []
    assert SolutionCheck.model_validate_json(check.model_dump_json()) == check


def test_usage_defaults_and_bounds() -> None:
    assert Usage() == Usage(input_tokens=0, output_tokens=0, cost_usd=0.0, seconds=0.0)

    with pytest.raises(ValidationError, match="input_tokens"):
        Usage(input_tokens=-1)
