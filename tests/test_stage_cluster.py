import threading
from pathlib import Path

import pytest
from pydantic import BaseModel

from opportunity_engine.config import (
    ClusterLinkage,
    RunConfig,
    ScoreWeights,
    SectorConfig,
    Thresholds,
    load_run_config,
    load_sector_config,
)
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import CostLevel, PainStatement, SourceType, Usage
from opportunity_engine.providers.base import LLMError
from opportunity_engine.stages.cluster import (
    STAGE,
    ClusterAnswer,
    ClusteringOutcome,
    cluster_statements,
    embedding_text,
    evidence_sites,
    group_indices,
    preliminary_score,
    ranked_members,
    strongest_level,
    system_prompt,
    user_message,
)

FIXTURES = Path(__file__).parent / "fixtures"
WEIGHTS = ScoreWeights(sources=0.4, cost=0.3, gap=0.3)


def pain(
    statement: str,
    url: str = "https://news.example.com/a",
    level: CostLevel = CostLevel.NONE,
    source_type: SourceType = SourceType.INDUSTRY_PRESS,
    actor: str | None = "molders",
    process: str | None = "changeovers",
    cost: str | None = None,
) -> PainStatement:
    return PainStatement(
        statement=statement,
        actor=actor,
        process=process,
        cost=cost,
        cost_level=level,
        quotes=["A quote that is long enough."],
        source_url=url,
        source_type=source_type,
    )


def thresholds(
    distance: float = 0.2, linkage: ClusterLinkage = ClusterLinkage.AVERAGE
) -> Thresholds:
    return Thresholds(
        cluster_distance=distance,
        cluster_linkage=linkage,
        near_duplicate_overlap=0.8,
        min_independent_sources=2,
        max_paper_sources=2,
    )


class FakeEmbedder:
    """Returns the vector prepared for the first word of the text."""

    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self.vectors = vectors
        self.texts: list[str] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.texts.extend(texts)
        return [self.vectors[text.split()[0]] for text in texts]


class FakeLLM:
    """Answers by the first member text in the message, or raises a prepared LLMError."""

    def __init__(self, answers: dict[str, ClusterAnswer | LLMError] | None = None) -> None:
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
        first = user.split("text: ")[1].split("\n")[0]
        result = self.answers.get(first) or ClusterAnswer(
            statement=f"Canonical: {first}",
            actor="actor",
            process="process",
            cost="cost",
            mixed=False,
        )
        if isinstance(result, LLMError):
            raise result
        assert schema is ClusterAnswer
        return schema.model_validate(result.model_dump()), Usage(
            calls=1, input_tokens=100, output_tokens=20, cost_usd=0.001
        )


@pytest.fixture
def run() -> RunConfig:
    return load_run_config(FIXTURES / "run.yaml")


@pytest.fixture
def sector() -> SectorConfig:
    return load_sector_config(FIXTURES / "sector.yaml")


def cluster(
    statements: list[PainStatement],
    vectors: dict[str, list[float]],
    run: RunConfig,
    sector: SectorConfig,
    llm: FakeLLM | None = None,
    tracker: UsageTracker | None = None,
    distance: float = 0.2,
) -> ClusteringOutcome:
    return cluster_statements(
        statements,
        sector,
        FakeEmbedder(vectors),
        llm or FakeLLM(),
        run.llm.cluster_statement,
        thresholds(distance),
        WEIGHTS,
        run.limits,
        tracker or UsageTracker(),
    )


# Two directions: "a" statements point along x, "b" statements along y.
VECTORS = {
    "a1": [1.0, 0.0],
    "a2": [0.99, 0.05],
    "a3": [0.98, 0.1],
    "b1": [0.0, 1.0],
    "b2": [0.05, 0.99],
    "c1": [-1.0, 0.0],
}


def test_embedding_text_adds_actor_and_process() -> None:
    assert embedding_text(pain("Lost time.")) == "Lost time. Actor: molders. Process: changeovers."


def test_embedding_text_skips_missing_fields() -> None:
    assert embedding_text(pain("Lost time.", actor=None, process=None)) == "Lost time."


def test_group_indices_of_empty_and_single_input() -> None:
    assert group_indices([], thresholds()) == []
    assert group_indices([[1.0, 0.0]], thresholds()) == [[0]]


def test_group_indices_groups_close_vectors() -> None:
    vectors = [VECTORS["a1"], VECTORS["b1"], VECTORS["a2"], VECTORS["b2"], VECTORS["c1"]]
    assert group_indices(vectors, thresholds()) == [[0, 2], [1, 3], [4]]


def test_group_indices_with_a_large_threshold_merges_all() -> None:
    vectors = [VECTORS["a1"], VECTORS["b1"], VECTORS["a2"]]
    assert group_indices(vectors, thresholds(distance=2.0)) == [[0, 1, 2]]


def test_average_linkage_keeps_apart_what_single_linkage_chains() -> None:
    # Each step is 0.1 rad: single linkage chains all five, average linkage does not.
    import math

    vectors = [[math.cos(0.1 * i), math.sin(0.1 * i)] for i in range(5)]
    single = group_indices(vectors, thresholds(distance=0.006, linkage=ClusterLinkage.SINGLE))
    average = group_indices(vectors, thresholds(distance=0.006, linkage=ClusterLinkage.AVERAGE))
    assert single == [[0, 1, 2, 3, 4]]
    assert len(average) > 1


def test_strongest_level() -> None:
    assert strongest_level([CostLevel.NONE, CostLevel.QUALITATIVE]) is CostLevel.QUALITATIVE
    assert strongest_level([CostLevel.QUALITATIVE, CostLevel.QUANTIFIED]) is CostLevel.QUANTIFIED
    assert strongest_level([]) is CostLevel.NONE


def test_evidence_sites_merge_subdomains_and_skip_lead_only() -> None:
    members = [
        pain("x", url="https://prod.plastics.example.com/a"),
        pain("x", url="https://www.plastics.example.com/b"),
        pain("x", url="https://bpf.co.uk/c"),
        pain("x", url="https://vendor.example.org/d", source_type=SourceType.VENDOR_MARKETING),
        pain("x", url="https://forum.example.net/e", source_type=SourceType.FORUM),
    ]
    assert evidence_sites(members) == {"example.com", "bpf.co.uk"}


def test_evidence_sites_skip_other() -> None:
    members = [
        pain("x", url="https://news.example.com/a"),
        pain("x", url="https://misc.example.org/b", source_type=SourceType.OTHER),
    ]
    assert evidence_sites(members) == {"example.com"}


def test_preliminary_score() -> None:
    members = [
        pain("x", url="https://one.example/a", level=CostLevel.QUALITATIVE),
        pain("x", url="https://two.example/a", level=CostLevel.QUANTIFIED),
    ]
    assert preliminary_score(members, WEIGHTS) == pytest.approx(0.4 * 2 / 5 + 0.3 * 1.0)


def test_preliminary_score_caps_sources_at_five() -> None:
    members = [pain("x", url=f"https://site{i}.example/a") for i in range(7)]
    assert preliminary_score(members, WEIGHTS) == pytest.approx(0.4)


def test_preliminary_score_of_lead_only_cluster_has_no_sources() -> None:
    members = [pain("x", source_type=SourceType.VENDOR_MARKETING, level=CostLevel.QUANTIFIED)]
    assert preliminary_score(members, WEIGHTS) == pytest.approx(0.3)


def test_ranked_members_put_concrete_cost_first_and_keep_order_otherwise() -> None:
    members = [
        pain("first", level=CostLevel.NONE),
        pain("second", level=CostLevel.QUALITATIVE),
        pain("third", level=CostLevel.QUANTIFIED),
        pain("fourth", level=CostLevel.QUALITATIVE),
    ]
    assert [m.statement for m in ranked_members(members)] == ["third", "second", "fourth", "first"]


def test_system_prompt_names_the_sector(sector: SectorConfig) -> None:
    assert sector.name in system_prompt(sector)
    assert "{" not in system_prompt(sector)


def test_user_message_lists_members_in_tags() -> None:
    message = user_message(
        [
            pain("a1 lost time", cost="2 hours", level=CostLevel.QUANTIFIED),
            pain("a2 lost", actor=None),
        ]
    )
    assert message.startswith("<statements>\n")
    assert message.endswith("</statements>")
    assert '<statement id="1">\ntext: a1 lost time\nactor: molders' in message
    assert "cost: 2 hours\ncost_level: quantified" in message
    assert '<statement id="2">\ntext: a2 lost\nactor: not stated' in message


def test_cluster_statements_groups_and_describes(run: RunConfig, sector: SectorConfig) -> None:
    statements = [
        pain("a1 time", url="https://one.example/x", level=CostLevel.QUALITATIVE),
        pain("b1 resin", url="https://one.example/y"),
        pain("a2 time", url="https://two.example/x", level=CostLevel.QUANTIFIED, cost="2 h"),
        pain("c1 alone", url="https://three.example/x", cost="scrap"),
    ]
    llm = FakeLLM()
    outcome = cluster(statements, VECTORS, run, sector, llm)

    assert [c.id for c in outcome.clusters] == ["cl001", "cl002", "cl003"]
    first = outcome.clusters[0]
    assert [m.statement for m in first.members] == ["a1 time", "a2 time"]
    assert first.statement == "Canonical: a2 time"
    assert (first.actor, first.process, first.cost, first.mixed) == (
        "actor",
        "process",
        "cost",
        False,
    )
    assert first.cost_level is CostLevel.QUANTIFIED
    assert first.preliminary_score == pytest.approx(0.4 * 2 / 5 + 0.3)

    singles = outcome.clusters[1:]
    assert {c.statement for c in singles} == {"b1 resin", "c1 alone"}
    assert all(c.mixed is None for c in singles)
    alone = next(c for c in singles if c.statement == "c1 alone")
    assert alone.cost == "scrap"
    assert len(llm.users) == 1
    assert outcome.failed == []


def test_cluster_order_uses_size_then_first_member(run: RunConfig, sector: SectorConfig) -> None:
    statements = [pain("c1 x"), pain("b1 y"), pain("a1 z"), pain("a2 z")]
    outcome = cluster(statements, VECTORS, run, sector)
    # Same score for all: the pair comes first, then the singles in input order.
    assert [c.members[0].statement for c in outcome.clusters] == ["a1 z", "c1 x", "b1 y"]


def test_cluster_ids_widen_for_many_clusters(run: RunConfig, sector: SectorConfig) -> None:
    import math

    vectors = {f"s{i}": [math.cos(i * 0.5), math.sin(i * 0.5), float(i)] for i in range(3)}
    outcome = cluster([pain(f"s{i} x") for i in range(3)], vectors, run, sector, distance=0.0001)
    assert [c.id for c in outcome.clusters] == ["cl001", "cl002", "cl003"]


def test_failed_call_keeps_top_member_fields(run: RunConfig, sector: SectorConfig) -> None:
    statements = [
        pain("a1 time", level=CostLevel.NONE),
        pain("a2 time", level=CostLevel.QUANTIFIED, cost="2 h", actor="extruders"),
    ]
    llm = FakeLLM(
        {"a2 time": LLMError("refused", Usage(calls=1, input_tokens=50, cost_usd=0.0005))}
    )
    tracker = UsageTracker()
    outcome = cluster(statements, VECTORS, run, sector, llm, tracker)

    assert len(outcome.failed) == 1
    assert outcome.failed[0].cluster_id == "cl001"
    assert outcome.failed[0].members == 2
    only = outcome.clusters[0]
    assert (only.statement, only.actor, only.cost, only.mixed) == (
        "a2 time",
        "extruders",
        "2 h",
        None,
    )
    assert tracker.snapshot().stages[STAGE].usage.input_tokens == 50


def test_empty_answer_statement_is_a_failure(run: RunConfig, sector: SectorConfig) -> None:
    empty = ClusterAnswer(statement="  ", actor=None, process=None, cost=None, mixed=True)
    outcome = cluster([pain("a1 x"), pain("a2 x")], VECTORS, run, sector, FakeLLM({"a1 x": empty}))
    assert outcome.failed[0].error == "empty statement"
    assert outcome.clusters[0].statement == "a1 x"


def test_blank_answer_fields_become_none(run: RunConfig, sector: SectorConfig) -> None:
    answer = ClusterAnswer(statement="Shared.", actor=" ", process=None, cost="", mixed=True)
    outcome = cluster([pain("a1 x"), pain("a2 x")], VECTORS, run, sector, FakeLLM({"a1 x": answer}))
    only = outcome.clusters[0]
    assert (only.actor, only.process, only.cost, only.mixed) == (None, None, None, True)


def test_call_sees_at_most_max_members(run: RunConfig, sector: SectorConfig) -> None:
    vectors = {f"m{i}": [1.0, 0.001 * i] for i in range(6)}
    statements = [
        pain(f"m{i} x", level=CostLevel.QUANTIFIED if i == 5 else CostLevel.NONE) for i in range(6)
    ]
    llm = FakeLLM()
    outcome = cluster(statements, vectors, run, sector, llm)
    assert len(outcome.clusters[0].members) == 6
    assert llm.users[0].count("<statement id=") == run.limits.max_cluster_members
    assert "text: m5 x" in llm.users[0].split("</statement>")[0]


def test_usage_is_tracked_per_call(run: RunConfig, sector: SectorConfig) -> None:
    tracker = UsageTracker()
    statements = [pain("a1 x"), pain("a2 x"), pain("b1 y"), pain("b2 y"), pain("c1 z")]
    cluster(statements, VECTORS, run, sector, tracker=tracker)
    assert tracker.snapshot().stages[STAGE].usage.calls == 2


def test_no_statements_gives_no_clusters(run: RunConfig, sector: SectorConfig) -> None:
    llm = FakeLLM()
    outcome = cluster([], VECTORS, run, sector, llm)
    assert outcome.clusters == []
    assert llm.users == []


def test_other_errors_propagate(run: RunConfig, sector: SectorConfig) -> None:
    class Broken(FakeLLM):
        def complete[T: BaseModel](
            self, system: str, user: str, schema: type[T], model: str, effort: str | None
        ) -> tuple[T, Usage]:
            raise RuntimeError("wrong key")

    with pytest.raises(RuntimeError, match="wrong key"):
        cluster([pain("a1 x"), pain("a2 x")], VECTORS, run, sector, Broken())
