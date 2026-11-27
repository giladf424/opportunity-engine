"""Tests for the card stage: evidence merging, gates, synthesis and leads, with a fake LLM."""

import threading
from collections.abc import Mapping
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel

from opportunity_engine.config import (
    RunConfig,
    ScoreWeights,
    SectorConfig,
    load_run_config,
    load_sector_config,
)
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import (
    OTHER_STAGE,
    Candidate,
    Cluster,
    CostLevel,
    CostSignal,
    EvidenceItem,
    ExistingSolution,
    Gate,
    PainStatement,
    SearchResult,
    SolutionCheck,
    SolutionGap,
    SolutionType,
    SourceType,
    Usage,
    VentureFit,
    evidence_id,
)
from opportunity_engine.providers.base import LLMError
from opportunity_engine.stages.cards import (
    STAGE_SYNTHESIS,
    CardAnswer,
    DuplicateGroup,
    GroupAnswer,
    GroupingAnswer,
    GroupingOutcome,
    SynthesisOutcome,
    build_candidates,
    card_system_prompt,
    card_user_message,
    group_duplicates,
    grouping_system_prompt,
    grouping_user_message,
    member_evidence,
    single_source_leads,
    synthesize,
)

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
PAID = Usage(calls=1, input_tokens=100, output_tokens=20, cost_usd=0.001)

PRESS = "https://widgetnews.example/sorting"
ASSOC = "https://www.widgets.example.org/report"
PASS2 = "https://other.example/news"
VENDOR = "https://sortco.example/product"

QUOTE_A = "Black widgets end up in landfill."
QUOTE_B = "Sorters lose about 120 EUR per tonne."
PASS2_QUOTE = "Recyclers still cannot sort black widgets."

ARTICLE = (
    "Recyclers across Europe say that black widget packaging cannot be detected by the "
    "near infrared sorters used in most plants, so it ends up in landfill or incineration."
)


@pytest.fixture
def run() -> RunConfig:
    return load_run_config(FIXTURES / "run.yaml")


@pytest.fixture
def sector() -> SectorConfig:
    return load_sector_config(FIXTURES / "sector.yaml")


def make_page(url: str, text: str = "", published: date | None = date(2025, 5, 1)) -> SearchResult:
    return SearchResult(
        url=url,
        domain=url.split("/")[2],
        title="t",
        published_date=published,
        retrieved_at=NOW,
        text=text or f"Page {url}.",
    )


def pages_of(*urls: str, texts: Mapping[str, str] | None = None) -> dict[str, SearchResult]:
    texts = texts or {}
    return {url: make_page(url, texts.get(url, "")) for url in urls}


def member(
    url: str,
    quotes: list[str] | None = None,
    source_type: SourceType = SourceType.INDUSTRY_PRESS,
) -> PainStatement:
    return PainStatement(
        statement="Recyclers cannot sort black widgets.",
        cost_level=CostLevel.QUALITATIVE,
        quotes=quotes or [QUOTE_A],
        source_url=url,
        source_type=source_type,
    )


def make_cluster(
    cluster_id: str = "cl001",
    members: list[PainStatement] | None = None,
    actor: str | None = "recyclers",
    process: str | None = "sorting",
    cost: str | None = "landfill",
    level: CostLevel = CostLevel.QUALITATIVE,
) -> Cluster:
    return Cluster(
        id=cluster_id,
        statement=f"Statement {cluster_id}.",
        actor=actor,
        process=process,
        cost=cost,
        cost_level=level,
        members=members or [member(PRESS), member(ASSOC)],
        preliminary_score=0.3,
        mixed=True,
    )


def pass2_item(url: str = PASS2, quote: str = PASS2_QUOTE) -> EvidenceItem:
    return EvidenceItem(
        url=url,
        domain=url.split("/")[2],
        quote=quote,
        published_date=date(2024, 10, 23),
        source_type=SourceType.INDUSTRY_PRESS,
        retrieved_at=NOW,
    )


def make_check(
    cluster_id: str = "cl001",
    gap: SolutionGap = SolutionGap.PARTIAL,
    signal: CostSignal | None = None,
    evidence: list[EvidenceItem] | None = None,
) -> SolutionCheck:
    return SolutionCheck(
        cluster_id=cluster_id,
        existing_solutions=[
            ExistingSolution(
                name="SortCo", url=VENDOR, type=SolutionType.PRODUCT, gap="Only rigid widgets."
            )
        ],
        solution_gap=gap,
        cost_signal=signal
        or CostSignal(
            level=CostLevel.QUANTIFIED, text="120 EUR per tonne", evidence_id=pass2_item().id
        ),
        evidence=[pass2_item()] if evidence is None else evidence,
        unverified_solutions=["WidgetSort"],
    )


def build(
    clusters: list[Cluster],
    checks: list[SolutionCheck],
    pages: dict[str, SearchResult],
    run: RunConfig,
    sector: SectorConfig,
) -> list[Candidate]:
    return build_candidates(clusters, checks, pages, sector, run.thresholds)


def candidate(**changes: object) -> Candidate:
    data: dict[str, object] = {
        "cluster_id": "cl001",
        "statement": "Statement cl001.",
        "actor": "recyclers",
        "process": "sorting",
        "cost": "landfill",
        "cost_level": CostLevel.QUANTIFIED,
        "source_groups": [[PRESS], [ASSOC]],
        "independent_sources": 2,
        "counted_sources": 2,
        "sources_without_near_duplicates": 2,
        "solution_gap": SolutionGap.PARTIAL,
    }
    data.update(changes)
    return Candidate.model_validate(data)


# Member evidence


def test_member_evidence_ids_and_page_metadata() -> None:
    cluster = make_cluster(members=[member(PRESS, [QUOTE_A, QUOTE_B]), member(PRESS, [QUOTE_A])])
    pages = {PRESS: make_page(PRESS, published=date(2024, 1, 2))}
    items = member_evidence(cluster, pages)
    assert [item.id for item in items] == [evidence_id(PRESS, QUOTE_A), evidence_id(PRESS, QUOTE_B)]
    assert items[0].domain == "widgetnews.example"
    assert items[0].published_date == date(2024, 1, 2)
    assert items[0].retrieved_at == NOW
    assert items[0].source_type is SourceType.INDUSTRY_PRESS


def test_member_evidence_skips_non_evidence_members() -> None:
    cluster = make_cluster(
        members=[
            member(VENDOR, source_type=SourceType.VENDOR_MARKETING),
            member("https://forum.example/t", source_type=SourceType.FORUM),
            member("https://misc.example/p", source_type=SourceType.OTHER),
        ]
    )
    assert member_evidence(cluster, {}) == []


def test_member_evidence_needs_the_page() -> None:
    with pytest.raises(ValueError, match=ASSOC):
        member_evidence(make_cluster(), pages_of(PRESS))


# Candidates and gates


def test_candidate_merges_evidence_and_copies_check(run: RunConfig, sector: SectorConfig) -> None:
    duplicate = EvidenceItem(
        url=PRESS,
        domain="widgetnews.example",
        quote=QUOTE_A,
        published_date=date(2020, 1, 1),
        source_type=SourceType.INDUSTRY_PRESS,
        retrieved_at=NOW,
    )
    check = make_check(evidence=[duplicate, pass2_item()])
    [only] = build([make_cluster()], [check], pages_of(PRESS, ASSOC, PASS2), run, sector)

    assert [item.url for item in only.evidence] == [PRESS, ASSOC, PASS2]
    assert only.evidence[0].published_date == date(2025, 5, 1)
    assert only.source_groups == [[PRESS], [ASSOC], [PASS2]]
    assert (only.independent_sources, only.sources_without_near_duplicates) == (3, 3)
    assert only.cost_signal == check.cost_signal
    assert only.existing_solutions == check.existing_solutions
    assert only.solution_gap is SolutionGap.PARTIAL
    assert only.unverified_solutions == ["WidgetSort"]
    assert (only.statement, only.actor, only.process, only.cost, only.mixed) == (
        "Statement cl001.",
        "recyclers",
        "sorting",
        "landfill",
        True,
    )
    assert only.sector_tags == sector.sector_tags
    assert only.sector_tags is not sector.sector_tags
    assert only.rejected_by == []
    assert only.passed


def test_cost_level_from_the_signal_overrides_the_cluster(
    run: RunConfig, sector: SectorConfig
) -> None:
    cluster = make_cluster(level=CostLevel.QUALITATIVE)
    [only] = build([cluster], [make_check()], pages_of(PRESS, ASSOC, PASS2), run, sector)
    assert only.cost_level is CostLevel.QUANTIFIED

    none = make_check(signal=CostSignal(level=CostLevel.NONE))
    [weak] = build([cluster], [none], pages_of(PRESS, ASSOC, PASS2), run, sector)
    assert weak.cost_level is CostLevel.NONE
    assert weak.rejected_by == [Gate.COST]


def test_unchecked_cluster(run: RunConfig, sector: SectorConfig) -> None:
    [only] = build(
        [make_cluster(level=CostLevel.QUANTIFIED)], [], pages_of(PRESS, ASSOC), run, sector
    )
    assert only.rejected_by == [Gate.NOT_CHECKED]
    assert only.cost_level is CostLevel.QUANTIFIED
    assert only.cost_signal is None and only.solution_gap is None
    assert only.existing_solutions == [] and only.unverified_solutions == []
    assert only.independent_sources == 2


def test_sources_gate_alone(run: RunConfig, sector: SectorConfig) -> None:
    cluster = make_cluster(members=[member(PRESS)])
    check = make_check(
        signal=CostSignal(
            level=CostLevel.QUALITATIVE, text="landfill", evidence_id=evidence_id(PRESS, QUOTE_A)
        ),
        evidence=[],
    )
    [only] = build([cluster], [check], pages_of(PRESS), run, sector)
    assert only.rejected_by == [Gate.SOURCES]


@pytest.mark.parametrize(
    "changes", [{"actor": None}, {"process": " "}, {"cost": None}, {"actor": "", "cost": ""}]
)
def test_granularity_gate_alone(
    run: RunConfig, sector: SectorConfig, changes: dict[str, str | None]
) -> None:
    cluster = make_cluster().model_copy(update=changes)
    [only] = build([cluster], [make_check()], pages_of(PRESS, ASSOC, PASS2), run, sector)
    assert only.rejected_by == [Gate.GRANULARITY]


def test_solved_gap_fails_the_gap_gate(run: RunConfig, sector: SectorConfig) -> None:
    check = make_check(gap=SolutionGap.SOLVED)
    [only] = build([make_cluster()], [check], pages_of(PRESS, ASSOC, PASS2), run, sector)
    assert only.rejected_by == [Gate.SOLUTION_GAP]
    assert only.solution_gap is SolutionGap.SOLVED


def test_several_gates_in_order(run: RunConfig, sector: SectorConfig) -> None:
    cluster = make_cluster(members=[member(PRESS)], actor=None, level=CostLevel.NONE)
    [unchecked] = build([cluster], [], pages_of(PRESS), run, sector)
    assert unchecked.rejected_by == [Gate.NOT_CHECKED, Gate.SOURCES, Gate.COST, Gate.GRANULARITY]

    check = make_check(gap=SolutionGap.SOLVED, signal=CostSignal(level=CostLevel.NONE), evidence=[])
    [checked] = build([cluster], [check], pages_of(PRESS), run, sector)
    assert checked.rejected_by == [Gate.SOURCES, Gate.COST, Gate.GRANULARITY, Gate.SOLUTION_GAP]


def test_cost_signal_may_cite_a_member_excerpt(run: RunConfig, sector: SectorConfig) -> None:
    signal = CostSignal(
        level=CostLevel.QUALITATIVE, text="landfill", evidence_id=evidence_id(ASSOC, QUOTE_A)
    )
    [only] = build(
        [make_cluster()], [make_check(signal=signal)], pages_of(PRESS, ASSOC, PASS2), run, sector
    )
    assert only.passed
    assert only.cost_level is CostLevel.QUALITATIVE


def test_cost_signal_citing_an_unknown_id_raises(run: RunConfig, sector: SectorConfig) -> None:
    signal = CostSignal(level=CostLevel.QUALITATIVE, text="landfill", evidence_id="deadbeef")
    with pytest.raises(ValueError, match="deadbeef"):
        build(
            [make_cluster()],
            [make_check(signal=signal)],
            pages_of(PRESS, ASSOC, PASS2),
            run,
            sector,
        )


def test_near_duplicate_pages_lower_the_source_count(run: RunConfig, sector: SectorConfig) -> None:
    pages = pages_of(PRESS, ASSOC, texts={PRESS: ARTICLE, ASSOC: ARTICLE})
    check = make_check(
        signal=CostSignal(
            level=CostLevel.QUALITATIVE, text="landfill", evidence_id=evidence_id(PRESS, QUOTE_A)
        ),
        evidence=[],
    )
    [only] = build([make_cluster()], [check], pages, run, sector)
    assert only.source_groups == [[PRESS, ASSOC]]
    assert (only.independent_sources, only.sources_without_near_duplicates) == (1, 2)
    assert only.rejected_by == [Gate.SOURCES]


def test_candidates_follow_cluster_order(run: RunConfig, sector: SectorConfig) -> None:
    clusters = [make_cluster("cl002"), make_cluster("cl001")]
    checks = [make_check("cl001"), make_check("cl002")]
    result = build(clusters, checks, pages_of(PRESS, ASSOC, PASS2), run, sector)
    assert [c.cluster_id for c in result] == ["cl002", "cl001"]


# Prompt and user message


def test_system_prompt_has_sector_and_stages(sector: SectorConfig) -> None:
    prompt = card_system_prompt(sector)
    assert sector.name in prompt
    assert "production, recycling" in prompt
    assert "{" not in prompt and "}" not in prompt


def test_user_message_content() -> None:
    item = pass2_item("https://www.resource-recycling.com/a")
    undated = item.model_copy(update={"published_date": None, "source_type": SourceType.NGO_REPORT})
    message = card_user_message(
        candidate(
            process=None,
            cost_signal=CostSignal(
                level=CostLevel.QUANTIFIED, text="120 EUR per tonne", evidence_id=item.id
            ),
            existing_solutions=[
                ExistingSolution(
                    name="SortCo", url=VENDOR, type=SolutionType.PRODUCT, gap="gap text"
                )
            ],
            evidence=[item, undated],
        )
    )
    assert message == "\n".join(
        [
            "<pain_point>",
            "statement: Statement cl001.",
            "actor: recyclers",
            "process: not stated",
            "cost: landfill",
            "evidenced_cost: 120 EUR per tonne",
            "</pain_point>",
            "<solution_gap>partial</solution_gap>",
            "<solutions>",
            '<solution name="SortCo" type="product">gap text</solution>',
            "</solutions>",
            "<evidence>",
            '<excerpt site="resource-recycling.com" source_type="industry_press" '
            f'published="2024-10-23">{PASS2_QUOTE}</excerpt>',
            '<excerpt site="resource-recycling.com" source_type="ngo_report" '
            f'published="unknown">{PASS2_QUOTE}</excerpt>',
            "</evidence>",
        ]
    )


def test_user_message_writes_empty_blocks() -> None:
    message = card_user_message(candidate(cost_signal=CostSignal(level=CostLevel.NONE)))
    assert "evidenced_cost: not stated" in message
    assert message.endswith("<solutions>\n</solutions>\n<evidence>\n</evidence>")


# Synthesis


Reply = CardAnswer | LLMError


def answer(**changes: object) -> CardAnswer:
    data: dict[str, object] = {
        "title": " Recyclers cannot sort black widgets ",
        "value_chain_stage": " Recycling ",
        "affected_actors": [" brand owners ", "Brand Owners", " ", "converters"],
        "why_now": " New rules start in 2027. ",
    }
    data.update(changes)
    return CardAnswer.model_validate(data)


class FakeLLM:
    """Answers synthesis calls by the statement of the candidate."""

    def __init__(self, replies: Mapping[str, Reply] | None = None) -> None:
        self.replies = replies or {}
        self.users: list[str] = []
        self.systems: list[str] = []
        self._lock = threading.Lock()

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        assert schema is CardAnswer
        with self._lock:
            self.users.append(user)
            self.systems.append(system)
        statement = user.split("statement: ")[1].split("\n")[0]
        result = self.replies.get(statement, answer())
        if isinstance(result, LLMError):
            raise result
        return schema.model_validate(result.model_dump()), PAID


def synth(
    candidates: list[Candidate],
    run: RunConfig,
    sector: SectorConfig,
    llm: FakeLLM | None = None,
    tracker: UsageTracker | None = None,
) -> SynthesisOutcome:
    return synthesize(
        candidates,
        sector,
        llm or FakeLLM(),
        run.llm.synthesis,
        run.limits,
        tracker or UsageTracker(),
    )


def test_synthesis_fills_header_fields(run: RunConfig, sector: SectorConfig) -> None:
    llm = FakeLLM()
    result = synth([candidate()], run, sector, llm)
    [only] = result.candidates
    assert only.title == "Recyclers cannot sort black widgets"
    assert only.value_chain_stage == "recycling"
    assert only.affected_actors == ["brand owners", "converters"]
    assert only.why_now == "New rules start in 2027."
    assert only.passed
    assert result.failed == [] and result.unlisted_stages == []
    assert llm.systems == [card_system_prompt(sector)]


@pytest.mark.parametrize("why_now", [None, "  "])
def test_synthesis_blank_why_now_is_none(
    run: RunConfig, sector: SectorConfig, why_now: str | None
) -> None:
    llm = FakeLLM({"Statement cl001.": answer(why_now=why_now)})
    assert synth([candidate()], run, sector, llm).candidates[0].why_now is None


def test_synthesis_other_stage(run: RunConfig, sector: SectorConfig) -> None:
    llm = FakeLLM({"Statement cl001.": answer(value_chain_stage=" OTHER ")})
    result = synth([candidate()], run, sector, llm)
    assert result.candidates[0].value_chain_stage == OTHER_STAGE
    assert result.unlisted_stages == []


def test_synthesis_records_unlisted_stage(run: RunConfig, sector: SectorConfig) -> None:
    llm = FakeLLM({"Statement cl001.": answer(value_chain_stage="logistics")})
    result = synth([candidate()], run, sector, llm)
    assert result.candidates[0].value_chain_stage == OTHER_STAGE
    assert [(u.cluster_id, u.answer) for u in result.unlisted_stages] == [("cl001", "logistics")]


def test_synthesis_failures_get_the_gate_and_track_usage(
    run: RunConfig, sector: SectorConfig
) -> None:
    error = LLMError("refused", Usage(calls=1, input_tokens=60, cost_usd=0.0006))
    llm = FakeLLM({"Statement cl001.": error, "Statement cl002.": answer(title="  ")})
    tracker = UsageTracker()
    inputs = [candidate(), candidate(cluster_id="cl002", statement="Statement cl002.")]
    result = synth(inputs, run, sector, llm, tracker)

    assert [(f.cluster_id, f.error) for f in result.failed] == [
        ("cl001", "refused"),
        ("cl002", "blank title"),
    ]
    for failed in result.candidates:
        assert failed.rejected_by == [Gate.SYNTHESIS]
        assert (failed.title, failed.value_chain_stage, failed.why_now) == (None, None, None)
        assert failed.affected_actors == []
    usage = tracker.snapshot().stages[STAGE_SYNTHESIS].usage
    assert (usage.calls, usage.input_tokens) == (2, 160)


def test_synthesis_skips_rejected_keeps_order_and_input(
    run: RunConfig, sector: SectorConfig
) -> None:
    rejected = candidate(cluster_id="cl001", statement="Statement cl001.", rejected_by=["sources"])
    passed = candidate(cluster_id="cl002", statement="Statement cl002.")
    later = candidate(cluster_id="cl003", statement="Statement cl003.")
    inputs = [rejected, passed, later]
    before = [c.model_copy(deep=True) for c in inputs]
    llm = FakeLLM()
    result = synth(inputs, run, sector, llm)

    assert len(llm.users) == 2
    assert all("Statement cl001." not in user for user in llm.users)
    assert [c.cluster_id for c in result.candidates] == ["cl001", "cl002", "cl003"]
    assert result.candidates[0] == rejected
    assert result.candidates[1].title is not None
    assert inputs == before
    assert all(out is not given for out, given in zip(result.candidates, inputs, strict=True))


def test_synthesis_other_errors_propagate(run: RunConfig, sector: SectorConfig) -> None:
    class Broken(FakeLLM):
        def complete[T: BaseModel](
            self, system: str, user: str, schema: type[T], model: str, effort: str | None
        ) -> tuple[T, Usage]:
            raise RuntimeError("bad key")

    with pytest.raises(RuntimeError, match="bad key"):
        synth([candidate()], run, sector, Broken())


# Leads


def lead(cluster_id: str, **changes: object) -> Candidate:
    data: dict[str, object] = {
        "cluster_id": cluster_id,
        "source_groups": [[PRESS]],
        "independent_sources": 1,
        "counted_sources": 1,
        "sources_without_near_duplicates": 1,
        "cost_level": CostLevel.QUALITATIVE,
        "solution_gap": None,
        "rejected_by": [Gate.SOURCES],
    }
    data.update(changes)
    return candidate(**data)


def test_leads_selection_order_cut_and_total() -> None:
    candidates = [
        lead("cl001"),
        lead("cl002", cost_level=CostLevel.QUANTIFIED),
        lead("cl003", cost_level=CostLevel.NONE),
        lead("cl004", actor=" "),
        lead("cl005", solution_gap=SolutionGap.SOLVED),
        lead("cl006", solution_gap=SolutionGap.OPEN),
        candidate(cluster_id="cl007"),
        lead("cl008", cost_level=CostLevel.QUANTIFIED),
        lead("cl009", cost=None),
        lead("cl010", addressable=False),
        lead("cl011", specific=False),
    ]
    leads, total = single_source_leads(candidates, 10)
    assert [c.cluster_id for c in leads] == ["cl002", "cl008", "cl001", "cl006"]
    assert total == 4

    cut, total = single_source_leads(candidates, 3)
    assert [c.cluster_id for c in cut] == ["cl002", "cl008", "cl001"]
    assert total == 4

    assert single_source_leads(candidates, 0) == ([], 4)


def test_not_addressable_label_is_a_gate(run: RunConfig, sector: SectorConfig) -> None:
    clusters = [make_cluster("cl001"), make_cluster("cl002"), make_cluster("cl003")]
    checks = [make_check("cl001"), make_check("cl002")]
    fits = [
        VentureFit(
            cluster_id="cl001",
            addressable=True,
            reason="A sorter can detect them.",
            specific=True,
            scope="One difficulty.",
        ),
        VentureFit(
            cluster_id="cl003",
            addressable=False,
            reason="The cause is a market price.",
            specific=True,
            scope="One difficulty.",
        ),
    ]

    labeled, unlabeled, rejected = build_candidates(
        clusters, checks, pages_of(PRESS, ASSOC, PASS2), sector, run.thresholds, fits
    )

    assert (labeled.addressable, labeled.addressable_reason) == (True, "A sorter can detect them.")
    assert Gate.NOT_ADDRESSABLE not in labeled.rejected_by
    assert (unlabeled.addressable, unlabeled.addressable_reason) == (None, None)
    assert Gate.NOT_ADDRESSABLE not in unlabeled.rejected_by
    assert rejected.addressable is False
    assert rejected.rejected_by[:2] == [Gate.NOT_ADDRESSABLE, Gate.NOT_CHECKED]


def test_not_specific_label_is_a_gate(run: RunConfig, sector: SectorConfig) -> None:
    clusters = [make_cluster("cl001"), make_cluster("cl002")]
    checks = [make_check("cl001"), make_check("cl002")]
    fits = [
        VentureFit(
            cluster_id="cl001",
            addressable=True,
            reason="A sorter can detect them.",
            specific=False,
            scope="Three different difficulties.",
        )
    ]

    broad, unlabeled = build_candidates(
        clusters, checks, pages_of(PRESS, ASSOC, PASS2), sector, run.thresholds, fits
    )

    assert (broad.specific, broad.specific_reason) == (False, "Three different difficulties.")
    assert broad.rejected_by == [Gate.NOT_SPECIFIC]
    assert (unlabeled.specific, unlabeled.specific_reason) == (None, None)
    assert Gate.NOT_SPECIFIC not in unlabeled.rejected_by


# Counted sources


def test_papers_count_up_to_the_limit_at_the_source_gate(
    run: RunConfig, sector: SectorConfig
) -> None:
    urls = [f"https://doi.org/10.1/{index}" for index in range(3)]
    paper = SourceType.ACADEMIC_PAPER
    cluster = make_cluster(members=[member(url, source_type=paper) for url in urls])
    signal = CostSignal(
        level=CostLevel.QUALITATIVE, text="landfill", evidence_id=evidence_id(urls[0], QUOTE_A)
    )
    checks = [make_check(signal=signal, evidence=[])]
    pages = pages_of(*urls)
    limit_one = run.thresholds.model_copy(update={"max_paper_sources": 1})

    (limited,) = build_candidates([cluster], checks, pages, sector, limit_one)
    (default,) = build_candidates([cluster], checks, pages, sector, run.thresholds)

    assert (limited.independent_sources, limited.counted_sources) == (3, 1)
    assert limited.rejected_by == [Gate.SOURCES]
    assert (default.independent_sources, default.counted_sources) == (3, 2)
    assert default.passed


# Grouping of passed candidates

GROUP_WEIGHTS = ScoreWeights(sources=0.4, cost=0.3, gap=0.3)


class GroupingLLM:
    """Answers the grouping call with prepared groups, or raises a prepared LLMError."""

    def __init__(self, reply: GroupingAnswer | LLMError) -> None:
        self.reply = reply
        self.users: list[str] = []
        self.systems: list[str] = []

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        assert schema is GroupingAnswer
        self.users.append(user)
        self.systems.append(system)
        if isinstance(self.reply, LLMError):
            raise self.reply
        return schema.model_validate(self.reply.model_dump()), PAID


def groups_of(*groups: list[str]) -> GroupingAnswer:
    return GroupingAnswer(groups=[GroupAnswer(reason=" Same step. ", ids=ids) for ids in groups])


def group(
    candidates: list[Candidate],
    reply: GroupingAnswer | LLMError,
    run: RunConfig,
    sector: SectorConfig,
    tracker: UsageTracker | None = None,
) -> tuple[GroupingOutcome, GroupingLLM]:
    llm = GroupingLLM(reply)
    outcome = group_duplicates(
        candidates,
        GROUP_WEIGHTS,
        sector,
        llm,
        run.llm.card_grouping,
        tracker or UsageTracker(),
    )
    return outcome, llm


def passed_candidates() -> list[Candidate]:
    """Three passed candidates, best first by score: cl003 (open gap), cl001, cl002."""
    return [
        candidate(cluster_id="cl001"),
        candidate(cluster_id="cl002", cost_level=CostLevel.QUALITATIVE),
        candidate(cluster_id="cl003", solution_gap=SolutionGap.OPEN),
    ]


def test_grouping_prompt_and_message(run: RunConfig, sector: SectorConfig) -> None:
    rejected = candidate(cluster_id="cl004", rejected_by=[Gate.SOURCES])
    outcome, llm = group([*passed_candidates(), rejected], groups_of(), run, sector)

    assert llm.systems == [grouping_system_prompt(sector)]
    assert sector.name in llm.systems[0] and "{" not in llm.systems[0]
    assert llm.users == [
        grouping_user_message([candidate(cluster_id="cl003"), *passed_candidates()[:2]])
    ]
    assert llm.users[0].splitlines()[:5] == [
        "<pain_points>",
        '<pain_point id="cl003">',
        "statement: Statement cl001.",
        "actor: recyclers",
        "process: sorting",
    ]
    assert "cl004" not in llm.users[0]
    assert outcome.groups == [] and outcome.error is None


def test_grouping_keeps_the_best_ranked_and_rejects_the_others(
    run: RunConfig, sector: SectorConfig
) -> None:
    candidates = passed_candidates()
    tracker = UsageTracker()

    outcome, _ = group(candidates, groups_of(["cl002", "cl003", "cl001"]), run, sector, tracker)

    first, second, third = outcome.candidates
    assert outcome.groups == [
        DuplicateGroup(kept="cl003", merged=["cl001", "cl002"], reason="Same step.")
    ]
    assert third.passed and third.related_clusters == ["cl001", "cl002"]
    assert (first.rejected_by, first.duplicate_of) == ([Gate.DUPLICATE], "cl003")
    assert (second.rejected_by, second.duplicate_of) == ([Gate.DUPLICATE], "cl003")
    assert all(original.passed for original in candidates)
    assert tracker.snapshot().stages[STAGE_SYNTHESIS].usage.calls == 1


def test_grouping_ignores_unknown_repeated_and_rejected_ids(
    run: RunConfig, sector: SectorConfig
) -> None:
    rejected = candidate(cluster_id="cl004", rejected_by=[Gate.SOURCES])
    reply = groups_of(["cl001", "cl009", "cl004"], ["cl001", " cl002 ", "cl003"])

    outcome, _ = group([*passed_candidates(), rejected], reply, run, sector)

    assert outcome.ignored_ids == ["cl009", "cl004"]
    assert outcome.groups == [
        DuplicateGroup(kept="cl003", merged=["cl001", "cl002"], reason="Same step.")
    ]
    assert outcome.candidates[3].rejected_by == [Gate.SOURCES]
    assert outcome.candidates[3].duplicate_of is None


def test_grouping_keeps_the_first_group_of_an_id(run: RunConfig, sector: SectorConfig) -> None:
    reply = groups_of(["cl001", "cl002"], ["cl002", "cl003"])

    outcome, _ = group(passed_candidates(), reply, run, sector)

    assert outcome.groups == [DuplicateGroup(kept="cl001", merged=["cl002"], reason="Same step.")]
    assert outcome.ignored_ids == ["cl002"]
    assert outcome.candidates[2].passed and outcome.candidates[2].related_clusters == []


def test_grouping_with_fewer_than_two_passed_makes_no_call(
    run: RunConfig, sector: SectorConfig
) -> None:
    rejected = candidate(cluster_id="cl002", rejected_by=[Gate.COST])
    outcome, llm = group([candidate(), rejected], groups_of(["cl001", "cl002"]), run, sector)

    assert llm.users == []
    assert outcome.candidates == [candidate(), rejected]
    assert outcome.groups == []


def test_failed_grouping_call_leaves_the_candidates(run: RunConfig, sector: SectorConfig) -> None:
    tracker = UsageTracker()
    failed = LLMError("cut off", Usage(calls=1, cost_usd=0.002))

    outcome, _ = group(passed_candidates(), failed, run, sector, tracker)

    assert outcome.error == "cut off"
    assert outcome.candidates == passed_candidates()
    assert tracker.snapshot().stages[STAGE_SYNTHESIS].usage.cost_usd == pytest.approx(0.002)
