"""Tests for the data models."""

from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from factories import NOW, QUOTE, URL, make_card, make_evidence, make_score, make_statement
from opportunity_engine.models import (
    SCHEMA_VERSION,
    Candidate,
    Cluster,
    CostLevel,
    CostSignal,
    EvidenceItem,
    Gate,
    OpportunityCard,
    PageRecord,
    PainStatement,
    QueryPurpose,
    ScoreBreakdown,
    SearchPass,
    SearchQuery,
    SearchResult,
    SolutionCheck,
    SolutionGap,
    SourceType,
    Usage,
    counts_as_evidence,
    evidence_id,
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


def test_card_source_count_must_match_groups() -> None:
    with pytest.raises(ValidationError, match="source_groups"):
        OpportunityCard.model_validate(card_data(independent_sources=3))


def test_card_needs_a_source_group() -> None:
    with pytest.raises(ValidationError, match="source_groups"):
        OpportunityCard.model_validate(card_data(source_groups=[], independent_sources=0))


def test_card_unverified_solutions_are_not_blank() -> None:
    with pytest.raises(ValidationError, match="unverified_solutions"):
        OpportunityCard.model_validate(card_data(unverified_solutions=[" "]))


def make_candidate(**changes: Any) -> Candidate:
    data: dict[str, Any] = {
        "cluster_id": "cl001",
        "statement": "Recyclers cannot sort black widgets.",
        "cost_level": "quantified",
        "source_groups": [[URL]],
        "independent_sources": 1,
        "counted_sources": 1,
        "sources_without_near_duplicates": 1,
    }
    data.update(changes)
    return Candidate.model_validate(data)


def test_candidate_defaults_and_round_trip() -> None:
    candidate = make_candidate(evidence=[make_evidence().model_dump(mode="json")])
    assert candidate.passed
    assert candidate.cost_signal is None and candidate.solution_gap is None
    assert (candidate.actor, candidate.title, candidate.value_chain_stage) == (None, None, None)
    assert Candidate.model_validate_json(candidate.model_dump_json()) == candidate


def test_candidate_with_a_failed_gate_did_not_pass() -> None:
    candidate = make_candidate(rejected_by=["sources", "cost"])
    assert not candidate.passed
    assert candidate.rejected_by == [Gate.SOURCES, Gate.COST]


def test_candidate_source_count_must_match_groups() -> None:
    with pytest.raises(ValidationError, match="source_groups"):
        make_candidate(independent_sources=2)


def test_counts_as_evidence() -> None:
    assert counts_as_evidence(SourceType.INDUSTRY_PRESS)
    assert counts_as_evidence(SourceType.ACADEMIC_PAPER)
    for source_type in (SourceType.FORUM, SourceType.VENDOR_MARKETING, SourceType.OTHER):
        assert not counts_as_evidence(source_type)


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
        SearchQuery(
            text="q",
            num_results=5,
            search_pass=SearchPass.FOLLOWUP,
            purpose=QueryPurpose.SOLUTIONS,
        )
    with pytest.raises(ValidationError, match="must not have a cluster_id"):
        SearchQuery(text="q", num_results=5, search_pass=SearchPass.DISCOVERY, cluster_id="k1")


def test_query_purpose_must_match_pass() -> None:
    with pytest.raises(ValidationError, match="needs a purpose"):
        SearchQuery(text="q", num_results=5, search_pass=SearchPass.FOLLOWUP, cluster_id="k1")
    with pytest.raises(ValidationError, match="must not have a purpose"):
        SearchQuery(
            text="q", num_results=5, search_pass=SearchPass.DISCOVERY, purpose=QueryPurpose.COST
        )


def test_followup_query_round_trip() -> None:
    query = SearchQuery(
        text="q",
        num_results=5,
        search_pass=SearchPass.FOLLOWUP,
        cluster_id="k1",
        purpose=QueryPurpose.CORROBORATION,
    )

    assert SearchQuery.model_validate_json(query.model_dump_json()) == query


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


def test_page_record_round_trip() -> None:
    record = PageRecord(
        url=URL,
        domain="widgetnews.example",
        title="Black widgets",
        retrieved_at=NOW,
        text_chars=1500,
        query_texts=["widget sorting problems"],
    )

    assert record.source_type is None
    assert record.cluster_ids == []
    assert PageRecord.model_validate_json(record.model_dump_json()) == record
    assert "text" not in record.model_dump()


def test_page_record_needs_a_query() -> None:
    with pytest.raises(ValidationError, match="query_texts"):
        PageRecord(
            url=URL,
            domain="widgetnews.example",
            title="",
            retrieved_at=NOW,
            text_chars=0,
            query_texts=[],
        )


def test_pain_statement_allows_missing_granularity_fields() -> None:
    statement = PainStatement(
        statement="Widgets are wasted.",
        cost_level=CostLevel.NONE,
        quotes=[QUOTE],
        source_url=URL,
        source_type=SourceType.OTHER,
    )

    assert (statement.actor, statement.process, statement.cost) == (None, None, None)


@pytest.mark.parametrize("quotes", [[], ["a", "b", "c", "d"], [""]])
def test_pain_statement_needs_one_to_three_non_empty_quotes(quotes: list[str]) -> None:
    data = make_statement().model_dump(mode="json")
    data["quotes"] = quotes

    with pytest.raises(ValidationError, match="quotes"):
        PainStatement.model_validate(data)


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
    assert check.unverified_solutions == []
    assert SolutionCheck.model_validate_json(check.model_dump_json()) == check


def test_solution_check_unverified_solutions_are_not_blank() -> None:
    data = {
        "cluster_id": "k1",
        "solution_gap": "open",
        "cost_signal": {"level": "none"},
        "unverified_solutions": [" SortCo ", " "],
    }

    with pytest.raises(ValidationError, match="unverified_solutions"):
        SolutionCheck.model_validate(data)
    data["unverified_solutions"] = [" SortCo "]
    assert SolutionCheck.model_validate(data).unverified_solutions == ["SortCo"]


def test_usage_defaults_and_bounds() -> None:
    assert Usage() == Usage(input_tokens=0, output_tokens=0, cost_usd=0.0, seconds=0.0)

    with pytest.raises(ValidationError, match="input_tokens"):
        Usage(input_tokens=-1)


def test_counted_sources_cannot_pass_the_independent_sources() -> None:
    with pytest.raises(ValidationError, match="counted_sources"):
        make_candidate(counted_sources=2)
    with pytest.raises(ValidationError, match="counted_sources"):
        OpportunityCard.model_validate(card_data(counted_sources=3))


def test_candidate_grouping_fields_default_to_empty() -> None:
    candidate = make_candidate()
    assert candidate.duplicate_of is None
    assert candidate.related_clusters == []
