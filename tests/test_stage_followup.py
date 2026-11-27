"""Tests for the follow-up queries of search pass 2, with a fake LLM provider."""

import threading
from datetime import date
from pathlib import Path

import pytest
from pydantic import BaseModel

from opportunity_engine.config import RunConfig, SectorConfig, load_run_config, load_sector_config
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import (
    Cluster,
    CostLevel,
    PainStatement,
    QueryPurpose,
    SearchPass,
    SourceType,
    Usage,
)
from opportunity_engine.providers.base import LLMError
from opportunity_engine.stages.queries import (
    STAGE_FOLLOWUP,
    FollowupAnswer,
    FollowupOutcome,
    followup_system_prompt,
    followup_user_message,
    wants_corroboration,
    wants_cost_query,
    write_followup_queries,
)

FIXTURES = Path(__file__).parent / "fixtures"
PAID = Usage(calls=1, input_tokens=100, output_tokens=20, cost_usd=0.001)


@pytest.fixture
def run() -> RunConfig:
    return load_run_config(FIXTURES / "run.yaml")


@pytest.fixture
def sector() -> SectorConfig:
    return load_sector_config(FIXTURES / "sector.yaml")


def member(url: str, source_type: SourceType = SourceType.INDUSTRY_PRESS) -> PainStatement:
    return PainStatement(
        statement="Recyclers cannot sort black widgets.",
        cost_level=CostLevel.NONE,
        quotes=["A quote that is long enough."],
        source_url=url,
        source_type=source_type,
    )


def make_cluster(
    cluster_id: str = "cl001",
    level: CostLevel = CostLevel.QUANTIFIED,
    urls: tuple[str, ...] = ("https://one.example/a", "https://two.example/b"),
    actor: str | None = "recyclers",
) -> Cluster:
    return Cluster(
        id=cluster_id,
        statement=f"Statement {cluster_id}.",
        actor=actor,
        process="optical sorting",
        cost="120 EUR per tonne",
        cost_level=level,
        members=[member(url) for url in urls],
        preliminary_score=0.5,
    )


def full_answer() -> FollowupAnswer:
    return FollowupAnswer(
        solutions_queries=["commercial sorters for black widgets", "research on widget sorting"],
        cost_query="cost of unsorted black widgets",
        corroboration_query="black widget detection problems in recycling",
    )


class FakeLLM:
    """Answers by the statement of the cluster, or raises a prepared LLMError."""

    def __init__(self, answers: dict[str, FollowupAnswer | LLMError] | None = None) -> None:
        self.answers = answers or {}
        self.users: list[str] = []
        self.systems: list[str] = []
        self._lock = threading.Lock()

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        with self._lock:
            self.users.append(user)
            self.systems.append(system)
        statement = user.split("statement: ")[1].split("\n")[0]
        result = self.answers.get(statement, full_answer())
        if isinstance(result, LLMError):
            raise result
        assert schema is FollowupAnswer
        return schema.model_validate(result.model_dump()), PAID


def write(
    clusters: list[Cluster],
    run: RunConfig,
    sector: SectorConfig,
    llm: FakeLLM | None = None,
    tracker: UsageTracker | None = None,
) -> FollowupOutcome:
    return write_followup_queries(
        clusters, sector, run, llm or FakeLLM(), tracker or UsageTracker()
    )


def purposes(outcome: FollowupOutcome) -> list[QueryPurpose | None]:
    return [query.purpose for query in outcome.queries]


def test_wants_cost_query_only_without_quantified_cost() -> None:
    assert not wants_cost_query(make_cluster(level=CostLevel.QUANTIFIED))
    assert wants_cost_query(make_cluster(level=CostLevel.QUALITATIVE))
    assert wants_cost_query(make_cluster(level=CostLevel.NONE))


def test_wants_corroboration_below_min_sources(run: RunConfig) -> None:
    assert not wants_corroboration(make_cluster(), run)
    one_site = make_cluster(urls=("https://a.widgets.com/x", "https://b.widgets.com/y"))
    assert wants_corroboration(one_site, run)


def test_wants_corroboration_skips_lead_only_members(run: RunConfig) -> None:
    cluster = make_cluster().model_copy(
        update={
            "members": [
                member("https://one.example/a"),
                member("https://vendor.example/b", SourceType.VENDOR_MARKETING),
            ]
        }
    )
    assert wants_corroboration(cluster, run)


def test_wants_corroboration_needs_the_switch(run: RunConfig) -> None:
    off = run.model_copy(update={"search": run.search.model_copy(update={"corroboration": False})})
    assert not wants_corroboration(make_cluster(urls=("https://one.example/a",)), off)


def test_system_prompt_has_no_leftover_placeholder(sector: SectorConfig) -> None:
    prompt = followup_system_prompt(sector)
    assert sector.name in prompt
    assert "{" not in prompt and "}" not in prompt


def test_user_message_format() -> None:
    message = followup_user_message(make_cluster(actor=None), cost=True, corroboration=False)
    assert message == (
        "<pain_point>\n"
        "statement: Statement cl001.\n"
        "actor: not stated\n"
        "process: optical sorting\n"
        "cost: 120 EUR per tonne\n"
        "</pain_point>\n"
        "<wanted>\n"
        "solutions_queries: yes, 2\n"
        "cost_query: yes\n"
        "corroboration_query: no\n"
        "</wanted>"
    )


def test_quantified_cluster_gets_no_cost_query(run: RunConfig, sector: SectorConfig) -> None:
    llm = FakeLLM()
    outcome = write([make_cluster(level=CostLevel.QUANTIFIED)], run, sector, llm)
    assert purposes(outcome) == [QueryPurpose.SOLUTIONS, QueryPurpose.SOLUTIONS]
    assert "cost_query: no\ncorroboration_query: no" in llm.users[0]


def test_all_three_purposes_in_order(run: RunConfig, sector: SectorConfig) -> None:
    cluster = make_cluster(level=CostLevel.NONE, urls=("https://one.example/a",))
    outcome = write([cluster], run, sector)
    assert purposes(outcome) == [
        QueryPurpose.SOLUTIONS,
        QueryPurpose.SOLUTIONS,
        QueryPurpose.COST,
        QueryPurpose.CORROBORATION,
    ]
    assert [query.text for query in outcome.queries] == [
        "commercial sorters for black widgets",
        "research on widget sorting",
        "cost of unsorted black widgets",
        "black widget detection problems in recycling",
    ]


def test_corroboration_only_with_the_switch(run: RunConfig, sector: SectorConfig) -> None:
    off = run.model_copy(update={"search": run.search.model_copy(update={"corroboration": False})})
    cluster = make_cluster(urls=("https://one.example/a",))
    llm = FakeLLM()
    outcome = write([cluster], off, sector, llm)
    assert QueryPurpose.CORROBORATION not in purposes(outcome)
    assert "corroboration_query: no" in llm.users[0]


def test_query_fields_and_date_filters(run: RunConfig, sector: SectorConfig) -> None:
    cluster = make_cluster(level=CostLevel.NONE, urls=("https://one.example/a",))
    outcome = write([cluster], run, sector)
    for query in outcome.queries:
        assert query.include_domains == []
        assert query.num_results == run.limits.results_per_query
        assert query.search_pass is SearchPass.FOLLOWUP
        assert query.cluster_id == "cl001"
        expected = None if query.purpose is QueryPurpose.SOLUTIONS else date(2023, 11, 16)
        assert query.start_published_date == expected


def test_every_given_cluster_gets_a_call(run: RunConfig, sector: SectorConfig) -> None:
    clusters = [make_cluster(f"cl{i:03d}") for i in range(1, 8)]
    llm = FakeLLM()
    outcome = write(clusters, run, sector, llm)
    assert len(llm.users) == 7
    assert list(dict.fromkeys(q.cluster_id for q in outcome.queries)) == [
        f"cl{i:03d}" for i in range(1, 8)
    ]


def test_unasked_texts_are_ignored(run: RunConfig, sector: SectorConfig) -> None:
    outcome = write([make_cluster(level=CostLevel.QUANTIFIED)], run, sector)
    assert [query.text for query in outcome.queries] == [
        "commercial sorters for black widgets",
        "research on widget sorting",
    ]


def test_wanted_but_missing_texts_are_absent(run: RunConfig, sector: SectorConfig) -> None:
    answer = FollowupAnswer(
        solutions_queries=["sorters for black widgets"], cost_query="  ", corroboration_query=None
    )
    cluster = make_cluster(level=CostLevel.NONE, urls=("https://one.example/a",))
    outcome = write([cluster], run, sector, FakeLLM({"Statement cl001.": answer}))
    assert purposes(outcome) == [QueryPurpose.SOLUTIONS]
    assert outcome.failed == []


def test_blank_and_duplicate_solutions_queries(run: RunConfig, sector: SectorConfig) -> None:
    answer = FollowupAnswer(
        solutions_queries=[" ", " sorters for widgets ", "sorters for widgets", "a", "b"],
        cost_query=None,
        corroboration_query=None,
    )
    outcome = write([make_cluster()], run, sector, FakeLLM({"Statement cl001.": answer}))
    assert [query.text for query in outcome.queries] == ["sorters for widgets", "a"]


def test_no_solutions_query_is_a_failure(run: RunConfig, sector: SectorConfig) -> None:
    answer = FollowupAnswer(
        solutions_queries=["", "  "], cost_query="cost of widgets", corroboration_query=None
    )
    clusters = [make_cluster("cl001", level=CostLevel.NONE), make_cluster("cl002")]
    outcome = write(clusters, run, sector, FakeLLM({"Statement cl001.": answer}))
    assert [f.cluster_id for f in outcome.failed] == ["cl001"]
    assert {q.cluster_id for q in outcome.queries} == {"cl002"}


def test_failed_call_tracks_usage(run: RunConfig, sector: SectorConfig) -> None:
    error = LLMError("refused", Usage(calls=1, input_tokens=70, cost_usd=0.0007))
    tracker = UsageTracker()
    clusters = [make_cluster("cl001"), make_cluster("cl002")]
    outcome = write(clusters, run, sector, FakeLLM({"Statement cl001.": error}), tracker)
    assert outcome.failed[0].cluster_id == "cl001"
    assert outcome.failed[0].error == "refused"
    assert {q.cluster_id for q in outcome.queries} == {"cl002"}
    usage = tracker.snapshot().stages[STAGE_FOLLOWUP].usage
    assert usage.calls == 2
    assert usage.input_tokens == 170


def test_output_follows_cluster_order(run: RunConfig, sector: SectorConfig) -> None:
    clusters = [make_cluster(f"cl{i:03d}") for i in (3, 1, 2)]
    outcome = write(clusters, run, sector)
    assert list(dict.fromkeys(q.cluster_id for q in outcome.queries)) == [
        "cl003",
        "cl001",
        "cl002",
    ]
