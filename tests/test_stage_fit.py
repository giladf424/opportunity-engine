"""Tests for the venture-fit label and the selection of search pass 2, with a fake LLM."""

import threading
from pathlib import Path

import pytest
from pydantic import BaseModel

from opportunity_engine.config import RunConfig, SectorConfig, load_run_config, load_sector_config
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import (
    Cluster,
    CostLevel,
    PainStatement,
    SourceType,
    Usage,
    VentureFit,
)
from opportunity_engine.providers.base import LLMError
from opportunity_engine.stages.fit import (
    STAGE,
    FitAnswer,
    FitOutcome,
    fit_system_prompt,
    fit_user_message,
    label_clusters,
    select_for_pass2,
)

FIXTURES = Path(__file__).parent / "fixtures"
PAID = Usage(calls=1, input_tokens=100, output_tokens=20, cost_usd=0.001)
FAILED = Usage(calls=1, input_tokens=100, cost_usd=0.0001)


@pytest.fixture
def run() -> RunConfig:
    return load_run_config(FIXTURES / "run.yaml")


@pytest.fixture
def sector() -> SectorConfig:
    return load_sector_config(FIXTURES / "sector.yaml")


def make_cluster(cluster_id: str, actor: str | None = "recyclers") -> Cluster:
    return Cluster(
        id=cluster_id,
        statement=f"Statement {cluster_id}.",
        actor=actor,
        process="optical sorting",
        cost="120 EUR per tonne",
        cost_level=CostLevel.QUANTIFIED,
        members=[
            PainStatement(
                statement="Recyclers cannot sort black widgets.",
                cost_level=CostLevel.NONE,
                quotes=["A quote that is long enough."],
                source_url="https://one.example/a",
                source_type=SourceType.INDUSTRY_PRESS,
            )
        ],
        preliminary_score=0.5,
    )


def answer(
    reason: str, addressable: bool, scope: str = " One difficulty. ", specific: bool = True
) -> FitAnswer:
    return FitAnswer(reason=reason, addressable=addressable, scope=scope, specific=specific)


def fit(cluster_id: str, addressable: bool = True, specific: bool = True) -> VentureFit:
    return VentureFit(
        cluster_id=cluster_id, addressable=addressable, reason="r", specific=specific, scope="s"
    )


class FakeLLM:
    """Answers by the statement of the cluster, or raises a prepared LLMError."""

    def __init__(self, answers: dict[str, FitAnswer | LLMError] | None = None) -> None:
        self.answers = answers or {}
        self.users: list[str] = []
        self.systems: list[str] = []
        self.models: list[tuple[str, str | None]] = []
        self._lock = threading.Lock()

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        with self._lock:
            self.users.append(user)
            self.systems.append(system)
            self.models.append((model, effort))
        statement = user.split("statement: ")[1].split("\n")[0]
        result = self.answers.get(statement, answer(" A tool can help. ", True))
        if isinstance(result, LLMError):
            raise result
        assert schema is FitAnswer
        return schema.model_validate(result.model_dump()), PAID


def label(
    clusters: list[Cluster],
    run: RunConfig,
    sector: SectorConfig,
    llm: FakeLLM | None = None,
    tracker: UsageTracker | None = None,
) -> FitOutcome:
    return label_clusters(
        clusters,
        sector,
        llm or FakeLLM(),
        run.llm.venture_fit,
        run.limits,
        tracker or UsageTracker(),
    )


def test_system_prompt_names_the_sector(sector: SectorConfig) -> None:
    prompt = fit_system_prompt(sector)
    assert sector.name in prompt
    assert "{" not in prompt


def test_user_message_is_the_pain_point_block() -> None:
    assert fit_user_message(make_cluster("cl001", actor=None)).splitlines() == [
        "<pain_point>",
        "statement: Statement cl001.",
        "actor: not stated",
        "process: optical sorting",
        "cost: 120 EUR per tonne",
        "</pain_point>",
    ]


def test_labels_keep_the_cluster_order_and_strip_the_reasons(
    run: RunConfig, sector: SectorConfig
) -> None:
    llm = FakeLLM(
        {
            "Statement cl002.": answer(
                "The cause is a market price.", False, " Three difficulties. ", False
            )
        }
    )
    tracker = UsageTracker()

    outcome = label([make_cluster("cl001"), make_cluster("cl002")], run, sector, llm, tracker)

    assert outcome.labels == [
        VentureFit(
            cluster_id="cl001",
            addressable=True,
            reason="A tool can help.",
            specific=True,
            scope="One difficulty.",
        ),
        VentureFit(
            cluster_id="cl002",
            addressable=False,
            reason="The cause is a market price.",
            specific=False,
            scope="Three difficulties.",
        ),
    ]
    assert outcome.failed == []
    assert set(llm.systems) == {fit_system_prompt(sector)}
    assert set(llm.models) == {(run.llm.venture_fit.model, run.llm.venture_fit.effort)}
    assert tracker.snapshot().stages[STAGE].usage.calls == 2


def test_only_the_first_fit_candidates_get_a_call(run: RunConfig, sector: SectorConfig) -> None:
    clusters = [make_cluster(f"cl{i:03d}") for i in range(1, 10)]
    llm = FakeLLM()

    outcome = label(clusters, run, sector, llm)

    assert run.limits.fit_candidates == 6
    assert len(llm.users) == 6
    assert [label.cluster_id for label in outcome.labels] == [f"cl{i:03d}" for i in range(1, 7)]


def test_zero_fit_candidates_makes_no_call(run: RunConfig, sector: SectorConfig) -> None:
    off = run.model_copy(update={"limits": run.limits.model_copy(update={"fit_candidates": 0})})
    llm = FakeLLM()
    tracker = UsageTracker()

    outcome = label([make_cluster("cl001")], off, sector, llm, tracker)

    assert outcome == FitOutcome(labels=[], failed=[])
    assert llm.users == []
    assert STAGE in tracker.snapshot().stages


def test_failed_call_is_recorded_and_its_usage_tracked(
    run: RunConfig, sector: SectorConfig
) -> None:
    llm = FakeLLM({"Statement cl001.": LLMError("refused", FAILED)})
    tracker = UsageTracker()

    outcome = label([make_cluster("cl001"), make_cluster("cl002")], run, sector, llm, tracker)

    assert [label.cluster_id for label in outcome.labels] == ["cl002"]
    assert [(call.cluster_id, call.error) for call in outcome.failed] == [("cl001", "refused")]
    assert tracker.snapshot().stages[STAGE].usage.cost_usd == pytest.approx(0.0011)


def test_selection_skips_not_addressable_and_fills_from_unlabeled() -> None:
    clusters = [make_cluster(f"cl{i:03d}") for i in range(1, 7)]
    labels = [fit("cl001", addressable=False), fit("cl002"), fit("cl004", addressable=False)]

    selected = select_for_pass2(clusters, labels, 3)

    assert [cluster.id for cluster in selected] == ["cl002", "cl003", "cl005"]


def test_selection_skips_not_specific() -> None:
    clusters = [make_cluster(f"cl{i:03d}") for i in range(1, 5)]
    labels = [fit("cl001", specific=False), fit("cl002"), fit("cl003", False, False)]

    selected = select_for_pass2(clusters, labels, 2)

    assert [cluster.id for cluster in selected] == ["cl002", "cl004"]


def test_selection_without_labels_is_the_first_top_k() -> None:
    clusters = [make_cluster(f"cl{i:03d}") for i in range(1, 5)]
    assert [cluster.id for cluster in select_for_pass2(clusters, [], 2)] == ["cl001", "cl002"]
    assert select_for_pass2(clusters, [], 10) == clusters
