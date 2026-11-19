"""Tests for the pass-2 page read and the solutions and cost check, with a fake LLM."""

import threading
from collections.abc import Mapping
from datetime import UTC, date, datetime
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
    SearchQuery,
    SearchResult,
    SolutionGap,
    SolutionType,
    SourceType,
    Usage,
    evidence_id,
)
from opportunity_engine.providers.base import LLMError
from opportunity_engine.stages.extract import RejectReason
from opportunity_engine.stages.search import FailedQuery, QueryHits, SearchOutcome
from opportunity_engine.stages.solutions import (
    STAGE_CHECK,
    STAGE_READING,
    CheckAnswer,
    CheckOutcome,
    ExcerptKind,
    JudgedSolution,
    NotedSolution,
    NoteSolution,
    PageAnswer,
    PageNote,
    ReadingOutcome,
    check_clusters,
    check_system_prompt,
    check_user_message,
    cost_candidates,
    page_system_prompt,
    page_user_message,
    read_pages,
)

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
PAID = Usage(calls=1, input_tokens=100, output_tokens=20, cost_usd=0.001)

PRESS = "https://widgetnews.example/sorting"
VENDOR = "https://sortco.example/product"
UNKNOWN = "https://unknown.example/study"

PROBLEM = "Recyclers still cannot sort black widgets with NIR."
COST = "The loss is about 120 EUR per tonne of black widgets."
SOLUTION = "SortCo sells a laser sorter that detects black widgets."
TEXT = f"{PROBLEM}\n\n{COST}\n\n{SOLUTION}"
MEMBER_QUOTE = "Black widgets end up in landfill."
FILLER = "Other news. " * 25


@pytest.fixture
def run() -> RunConfig:
    return load_run_config(FIXTURES / "run.yaml")


@pytest.fixture
def sector() -> SectorConfig:
    return load_sector_config(FIXTURES / "sector.yaml")


def make_page(url: str = PRESS, text: str = TEXT) -> SearchResult:
    return SearchResult(
        url=url,
        domain=url.split("/")[2],
        title="Sorting black widgets",
        published_date=date(2025, 5, 1),
        retrieved_at=NOW,
        text=text,
    )


def member(url: str, source_type: SourceType = SourceType.INDUSTRY_PRESS) -> PainStatement:
    return PainStatement(
        statement="Recyclers cannot sort black widgets.",
        cost_level=CostLevel.QUALITATIVE,
        quotes=[MEMBER_QUOTE],
        source_url=url,
        source_type=source_type,
    )


def make_cluster(cluster_id: str = "cl001", members: list[PainStatement] | None = None) -> Cluster:
    return Cluster(
        id=cluster_id,
        statement=f"Statement {cluster_id}.",
        actor="recyclers",
        process=None,
        cost="landfill",
        cost_level=CostLevel.QUALITATIVE,
        members=members or [member("https://member.example/a")],
        preliminary_score=0.3,
    )


def query(cluster_id: str, purpose: QueryPurpose, text: str = "q") -> SearchQuery:
    return SearchQuery(
        text=f"{text} {cluster_id} {purpose.value}",
        num_results=3,
        search_pass=SearchPass.FOLLOWUP,
        cluster_id=cluster_id,
        purpose=purpose,
    )


def outcome(
    hits: list[tuple[str, QueryPurpose, list[SearchResult]]],
    failed: list[tuple[str, QueryPurpose]] | None = None,
) -> SearchOutcome:
    return SearchOutcome(
        hits=[QueryHits(query=query(c, p), results=r) for c, p, r in hits],
        failed=[FailedQuery(query=query(c, p), error="boom") for c, p in failed or []],
        dropped_short=0,
    )


def noted(quote: str = SOLUTION, name: str = "SortCo laser sorter") -> NotedSolution:
    return NotedSolution(
        name=name,
        type=SolutionType.PRODUCT,
        what_it_does="Detects black widgets with a laser.",
        limitation=" ",
        quote=quote,
    )


def page_answer(
    page_type: SourceType = SourceType.INDUSTRY_PRESS,
    states_problem: bool = True,
    problem_quotes: list[str] | None = None,
    cost_level: CostLevel = CostLevel.QUANTIFIED,
    cost_text: str | None = "120 EUR per tonne",
    cost_quote: str | None = COST,
    solutions: list[NotedSolution] | None = None,
) -> PageAnswer:
    return PageAnswer(
        page_type=page_type,
        states_problem=states_problem,
        problem_quotes=[PROBLEM] if problem_quotes is None else problem_quotes,
        cost_level=cost_level,
        cost_text=cost_text,
        cost_quote=cost_quote,
        solutions=[noted()] if solutions is None else solutions,
    )


def check_answer(**changes: object) -> CheckAnswer:
    data: dict[str, object] = {
        "existing_solutions": [
            JudgedSolution(
                name=" SortCo laser sorter ",
                url=PRESS,
                type=SolutionType.PRODUCT,
                gap=" Not proven at scale. ",
            )
        ],
        "solution_gap": SolutionGap.PARTIAL,
        "cost_level": CostLevel.QUANTIFIED,
        "cost_text": " 120 EUR per tonne ",
        "cost_evidence_id": evidence_id(PRESS, COST),
        "unverified_solutions": [],
    }
    data.update(changes)
    return CheckAnswer.model_validate(data)


Read = PageAnswer | LLMError
Check = CheckAnswer | LLMError


class FakeLLM:
    """Answers page reads by (statement, url, part) and checks by statement."""

    def __init__(
        self,
        reads: Mapping[tuple[str, str, int], Read] | None = None,
        checks: Mapping[str, Check] | None = None,
    ) -> None:
        self.reads = reads or {}
        self.checks = checks or {}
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
        result: BaseModel | LLMError
        if schema is PageAnswer:
            url = user.split("<url>")[1].split("</url>")[0]
            part = int(user.split("<part>")[1].split(" of ")[0]) if "<part>" in user else 1
            result = self.reads.get((statement, url, part), page_answer())
        else:
            assert schema is CheckAnswer
            result = self.checks.get(statement, check_answer())
        if isinstance(result, LLMError):
            raise result
        return schema.model_validate(result.model_dump()), PAID


def read(
    clusters: list[Cluster],
    search: SearchOutcome,
    run: RunConfig,
    sector: SectorConfig,
    llm: FakeLLM | None = None,
    tracker: UsageTracker | None = None,
) -> ReadingOutcome:
    return read_pages(
        clusters,
        search,
        sector,
        llm or FakeLLM(),
        run.llm.pass2_reading,
        run.limits,
        tracker or UsageTracker(),
    )


def check(
    clusters: list[Cluster],
    search: SearchOutcome,
    notes: list[PageNote],
    run: RunConfig,
    sector: SectorConfig,
    llm: FakeLLM | None = None,
    tracker: UsageTracker | None = None,
) -> CheckOutcome:
    return check_clusters(
        clusters,
        search,
        notes,
        sector,
        llm or FakeLLM(),
        run.llm.solutions_check,
        run.limits,
        tracker or UsageTracker(),
    )


def note(
    url: str = PRESS,
    cluster_id: str = "cl001",
    source_type: SourceType = SourceType.INDUSTRY_PRESS,
    with_solution: bool = True,
) -> PageNote:
    solutions = (
        [
            NoteSolution(
                name="SortCo laser sorter",
                type=SolutionType.PRODUCT,
                what_it_does="Detects black widgets with a laser.",
                limitation=None,
                quote=SOLUTION,
            )
        ]
        if with_solution
        else []
    )
    return PageNote(
        cluster_id=cluster_id,
        url=url,
        domain=url.split("/")[2],
        title="t",
        published_date=date(2025, 5, 1),
        retrieved_at=NOW,
        source_type=source_type,
        purposes=[QueryPurpose.SOLUTIONS],
        problem_quotes=[PROBLEM],
        cost_level=CostLevel.QUANTIFIED,
        cost_text="120 EUR per tonne",
        cost_quote=COST,
        solutions=solutions,
    )


# Prompts and messages


def test_prompts_have_no_leftover_placeholders(run: RunConfig, sector: SectorConfig) -> None:
    page = page_system_prompt(sector, run.limits)
    assert sector.name in page
    assert f"between {run.limits.min_quote_chars} and {run.limits.max_quote_chars}" in page
    checker = check_system_prompt(sector)
    assert sector.name in checker
    for prompt in (page, checker):
        assert "{" not in prompt and "}" not in prompt


def test_page_user_message_has_pain_point_then_page() -> None:
    message = page_user_message(make_cluster(), make_page(), "part text", 2, 3)
    assert message.startswith(
        "<pain_point>\nstatement: Statement cl001.\nactor: recyclers\n"
        "process: not stated\ncost: landfill\n</pain_point>\n<page>\n"
    )
    assert "<part>2 of 3</part>" in message
    assert "<text>\npart text\n</text>\n</page>" in message


# Page read


def test_read_stores_verified_excerpts_as_page_text(run: RunConfig, sector: SectorConfig) -> None:
    spaced = PROBLEM.replace(" ", "  ")
    answer = page_answer(problem_quotes=[spaced, PROBLEM])
    llm = FakeLLM(reads={("Statement cl001.", PRESS, 1): answer})
    result = read(
        [make_cluster()],
        outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])]),
        run,
        sector,
        llm,
    )

    [only] = result.notes
    assert only.problem_quotes == [PROBLEM]
    assert (only.cost_level, only.cost_text, only.cost_quote) == (
        CostLevel.QUANTIFIED,
        "120 EUR per tonne",
        COST,
    )
    assert only.solutions[0].quote == SOLUTION
    assert only.solutions[0].limitation is None
    assert only.source_type is SourceType.INDUSTRY_PRESS
    assert (only.domain, only.published_date, only.retrieved_at) == (
        "widgetnews.example",
        date(2025, 5, 1),
        NOW,
    )
    assert result.rejected == []


def test_read_records_rejected_excerpts_by_kind(run: RunConfig, sector: SectorConfig) -> None:
    answer = page_answer(
        problem_quotes=["This sentence is not on the page."],
        cost_quote="Nor is this cost sentence anywhere.",
        solutions=[noted(quote="An invented solution excerpt.")],
    )
    llm = FakeLLM(reads={("Statement cl001.", PRESS, 1): answer})
    result = read(
        [make_cluster()],
        outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])]),
        run,
        sector,
        llm,
    )

    assert [(r.kind, r.reason) for r in result.rejected] == [
        (ExcerptKind.PROBLEM, RejectReason.NOT_FOUND),
        (ExcerptKind.COST, RejectReason.NOT_FOUND),
        (ExcerptKind.SOLUTION, RejectReason.NOT_FOUND),
    ]
    assert all(r.cluster_id == "cl001" and r.url == PRESS for r in result.rejected)
    [only] = result.notes
    assert only.problem_quotes == []
    assert (only.cost_level, only.cost_text, only.cost_quote) == (CostLevel.NONE, None, None)
    assert only.solutions == []


def test_read_ignores_problem_quotes_when_problem_not_stated(
    run: RunConfig, sector: SectorConfig
) -> None:
    answer = page_answer(states_problem=False, problem_quotes=["Not checked at all, invented."])
    llm = FakeLLM(reads={("Statement cl001.", PRESS, 1): answer})
    result = read(
        [make_cluster()],
        outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])]),
        run,
        sector,
        llm,
    )
    assert result.notes[0].problem_quotes == []
    assert result.rejected == []


def test_read_drops_blank_and_duplicate_solutions(run: RunConfig, sector: SectorConfig) -> None:
    blank = noted().model_copy(update={"what_it_does": " "})
    answer = page_answer(
        solutions=[noted(name=" SortCo "), noted(name="sortco"), blank, noted(name=" ")]
    )
    llm = FakeLLM(reads={("Statement cl001.", PRESS, 1): answer})
    result = read(
        [make_cluster()],
        outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])]),
        run,
        sector,
        llm,
    )
    assert [s.name for s in result.notes[0].solutions] == ["SortCo"]


def test_read_merges_the_parts_of_a_split_page(run: RunConfig, sector: SectorConfig) -> None:
    text = f"{PROBLEM}\n\n{FILLER}\n\n{COST}\n\n{FILLER}\n\n{SOLUTION}"
    page = make_page(text=text)
    qualitative = "Recyclers still cannot sort"
    answers = {
        ("Statement cl001.", PRESS, 1): page_answer(
            cost_level=CostLevel.QUALITATIVE,
            cost_text="landfill",
            cost_quote=PROBLEM,
            solutions=[],
            problem_quotes=[PROBLEM, qualitative + " black widgets with NIR."],
        ),
        ("Statement cl001.", PRESS, 2): page_answer(problem_quotes=[COST], solutions=[]),
        ("Statement cl001.", PRESS, 3): page_answer(
            states_problem=False, cost_level=CostLevel.NONE, cost_quote=None, cost_text=None
        ),
    }
    llm = FakeLLM(reads=answers)
    result = read(
        [make_cluster()], outcome([("cl001", QueryPurpose.SOLUTIONS, [page])]), run, sector, llm
    )

    assert len(llm.users) == 3
    [only] = result.notes
    assert only.problem_quotes == [PROBLEM, COST]
    assert (only.cost_level, only.cost_quote) == (CostLevel.QUANTIFIED, COST)
    assert [s.name for s in only.solutions] == ["SortCo laser sorter"]


def test_read_keeps_first_part_cost_on_a_tie(run: RunConfig, sector: SectorConfig) -> None:
    page = make_page(text=f"{PROBLEM}\n\n{FILLER}\n\n{COST}")
    answers = {
        ("Statement cl001.", PRESS, 1): page_answer(cost_text="first", cost_quote=PROBLEM),
        ("Statement cl001.", PRESS, 2): page_answer(cost_text="second", cost_quote=COST),
    }
    result = read(
        [make_cluster()],
        outcome([("cl001", QueryPurpose.SOLUTIONS, [page])]),
        run,
        sector,
        FakeLLM(reads=answers),
    )
    assert result.notes[0].cost_text == "first"


def test_read_demotes_a_listed_domain(run: RunConfig, sector: SectorConfig) -> None:
    page = make_page(text=f"{TEXT}\n\n{FILLER}")
    answers = {
        ("Statement cl001.", PRESS, 2): page_answer(page_type=SourceType.VENDOR_MARKETING),
    }
    result = read(
        [make_cluster()],
        outcome([("cl001", QueryPurpose.SOLUTIONS, [page])]),
        run,
        sector,
        FakeLLM(reads=answers),
    )
    assert result.notes[0].source_type is SourceType.VENDOR_MARKETING
    assert [(d.cluster_id, d.url, d.page_type) for d in result.demoted] == [
        ("cl001", page.url, SourceType.VENDOR_MARKETING)
    ]
    assert result.demoted[0].domain_type is sector.source_type_for(page.domain)


def test_read_unknown_domain_gets_the_llm_type(run: RunConfig, sector: SectorConfig) -> None:
    answers = {("Statement cl001.", UNKNOWN, 1): page_answer(page_type=SourceType.NGO_REPORT)}
    result = read(
        [make_cluster()],
        outcome([("cl001", QueryPurpose.COST, [make_page(UNKNOWN)])]),
        run,
        sector,
        FakeLLM(reads=answers),
    )
    assert result.notes[0].source_type is SourceType.NGO_REPORT
    assert result.demoted == []


def test_read_collects_purposes_and_orders_notes(run: RunConfig, sector: SectorConfig) -> None:
    search = outcome(
        [
            ("cl002", QueryPurpose.SOLUTIONS, [make_page(UNKNOWN)]),
            ("cl001", QueryPurpose.COST, [make_page(PRESS)]),
            ("cl001", QueryPurpose.SOLUTIONS, [make_page(PRESS), make_page(UNKNOWN)]),
            ("cl001", QueryPurpose.CORROBORATION, [make_page(PRESS)]),
            ("cl009", QueryPurpose.SOLUTIONS, [make_page(PRESS)]),
        ]
    )
    result = read([make_cluster("cl001"), make_cluster("cl002")], search, run, sector)

    assert [(n.cluster_id, n.url) for n in result.notes] == [
        ("cl001", PRESS),
        ("cl001", UNKNOWN),
        ("cl002", UNKNOWN),
    ]
    assert result.notes[0].purposes == [
        QueryPurpose.COST,
        QueryPurpose.SOLUTIONS,
        QueryPurpose.CORROBORATION,
    ]
    assert result.notes[1].purposes == [QueryPurpose.SOLUTIONS]


def test_read_failed_call_keeps_other_parts(run: RunConfig, sector: SectorConfig) -> None:
    split = make_page(text=f"{TEXT}\n\n{FILLER}")
    error = LLMError("cut off", Usage(calls=1, input_tokens=40, cost_usd=0.0004))
    answers: dict[tuple[str, str, int], Read] = {
        ("Statement cl001.", PRESS, 2): error,
        ("Statement cl001.", UNKNOWN, 1): error,
    }
    tracker = UsageTracker()
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, [split, make_page(UNKNOWN)])])
    result = read([make_cluster()], search, run, sector, FakeLLM(reads=answers), tracker)

    assert [n.url for n in result.notes] == [PRESS]
    assert [(f.url, f.part, f.parts, f.error) for f in result.failed] == [
        (PRESS, 2, 2, "cut off"),
        (UNKNOWN, 1, 1, "cut off"),
    ]
    usage = tracker.snapshot().stages[STAGE_READING].usage
    assert usage.calls == 3
    assert usage.input_tokens == 100 + 40 + 40


# Check


def test_cost_candidates_skip_lead_only(run: RunConfig) -> None:
    cluster = make_cluster(
        members=[
            member("https://member.example/a"),
            member("https://vendor.example/b", SourceType.VENDOR_MARKETING),
        ]
    )
    notes = [
        note(PRESS),
        note(VENDOR, source_type=SourceType.VENDOR_MARKETING),
        note(cluster_id="cl002"),
    ]
    candidates = cost_candidates(cluster, notes)
    assert list(candidates.items()) == [
        (evidence_id("https://member.example/a", MEMBER_QUOTE), MEMBER_QUOTE),
        (evidence_id(PRESS, PROBLEM), PROBLEM),
        (evidence_id(PRESS, COST), COST),
    ]


def test_cost_candidates_skip_other_members_and_notes() -> None:
    cluster = make_cluster(
        members=[
            member("https://member.example/a"),
            member("https://misc.example/b", SourceType.OTHER),
        ]
    )
    candidates = cost_candidates(cluster, [note(UNKNOWN, source_type=SourceType.OTHER)])
    assert list(candidates) == [evidence_id("https://member.example/a", MEMBER_QUOTE)]


def test_check_user_message_content() -> None:
    cluster = make_cluster()
    notes = [note(PRESS), note(VENDOR, source_type=SourceType.VENDOR_MARKETING)]
    message = check_user_message(cluster, notes)
    assert message.startswith("<pain_point>\nstatement: Statement cl001.\n")
    assert message.count("<solution>") == 2
    assert (
        "<solution>\n"
        f"url: {VENDOR}\n"
        "source_type: vendor_marketing\n"
        "name: SortCo laser sorter\n"
        "type: product\n"
        "what_it_does: Detects black widgets with a laser.\n"
        "limitation: not stated\n"
        f"quote: {SOLUTION}\n"
        "</solution>\n"
    ) in message
    assert f'<excerpt id="{evidence_id(PRESS, COST)}">{COST}</excerpt>' in message
    assert evidence_id(VENDOR, COST) not in message
    assert message.endswith("</cost_excerpts>")


def test_check_user_message_writes_empty_blocks() -> None:
    cluster = make_cluster(members=[member("https://v.example/a", SourceType.FORUM)])
    message = check_user_message(cluster, [])
    assert message.endswith("<solutions>\n</solutions>\n<cost_excerpts>\n</cost_excerpts>")


def test_check_skips_cluster_without_successful_solutions_query(
    run: RunConfig, sector: SectorConfig
) -> None:
    search = outcome(
        [("cl001", QueryPurpose.SOLUTIONS, []), ("cl002", QueryPurpose.COST, [make_page()])],
        failed=[("cl002", QueryPurpose.SOLUTIONS)],
    )
    clusters = [make_cluster("cl001"), make_cluster("cl002"), make_cluster("cl003")]
    llm = FakeLLM()
    result = check(clusters, search, [], run, sector, llm)

    assert [c.cluster_id for c in result.checks] == ["cl001"]
    assert [(s.cluster_id, s.reason) for s in result.skipped] == [
        ("cl002", "no solutions query succeeded")
    ]
    assert len(llm.users) == 1


def test_check_keeps_valid_answer(run: RunConfig, sector: SectorConfig) -> None:
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])])
    result = check([make_cluster()], search, [note()], run, sector)

    [only] = result.checks
    assert [(s.name, s.url, s.gap) for s in only.existing_solutions] == [
        ("SortCo laser sorter", PRESS, "Not proven at scale.")
    ]
    assert only.solution_gap is SolutionGap.PARTIAL
    assert only.cost_signal.level is CostLevel.QUANTIFIED
    assert only.cost_signal.text == "120 EUR per tonne"
    assert only.cost_signal.evidence_id == evidence_id(PRESS, COST)
    assert result.dropped_solutions == []
    assert result.invalid_cost == []


def test_check_drops_solution_with_unknown_url(run: RunConfig, sector: SectorConfig) -> None:
    answer = check_answer(
        existing_solutions=[
            JudgedSolution(name="A", url="https://elsewhere.example", type="startup", gap="g"),
            JudgedSolution(name="B", url=UNKNOWN, type="startup", gap="g"),
            JudgedSolution(name=" ", url=PRESS, type="startup", gap="g"),
            JudgedSolution(name="C", url=PRESS, type="startup", gap=" "),
        ]
    )
    notes = [note(PRESS), note(UNKNOWN, with_solution=False)]
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])])
    result = check(
        [make_cluster()], search, notes, run, sector, FakeLLM(checks={"Statement cl001.": answer})
    )
    assert result.checks[0].existing_solutions == []
    assert [(d.name, d.reason) for d in result.dropped_solutions] == [
        ("A", "url is not a page with a noted solution"),
        ("B", "url is not a page with a noted solution"),
        (" ", "blank name"),
        ("C", "blank gap"),
    ]


def test_check_cost_may_cite_a_member_excerpt(run: RunConfig, sector: SectorConfig) -> None:
    member_id = evidence_id("https://member.example/a", MEMBER_QUOTE)
    answer = check_answer(
        cost_level="qualitative", cost_text="landfill", cost_evidence_id=member_id
    )
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, [])])
    result = check(
        [make_cluster()], search, [], run, sector, FakeLLM(checks={"Statement cl001.": answer})
    )
    assert result.checks[0].cost_signal.evidence_id == member_id


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"cost_evidence_id": "deadbeef"}, "evidence id is not a cost excerpt"),
        ({"cost_evidence_id": None}, "evidence id is not a cost excerpt"),
        ({"cost_text": "  "}, "blank cost text"),
    ],
)
def test_check_invalid_cost_gives_level_none(
    run: RunConfig, sector: SectorConfig, changes: dict[str, object], reason: str
) -> None:
    answer = check_answer(**changes)
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])])
    result = check(
        [make_cluster()],
        search,
        [note()],
        run,
        sector,
        FakeLLM(checks={"Statement cl001.": answer}),
    )
    signal = result.checks[0].cost_signal
    assert (signal.level, signal.text, signal.evidence_id) == (CostLevel.NONE, None, None)
    [invalid] = result.invalid_cost
    assert (invalid.cluster_id, invalid.cost_level, invalid.reason) == (
        "cl001",
        CostLevel.QUANTIFIED,
        reason,
    )
    assert invalid.evidence_id == answer.cost_evidence_id


def test_check_cost_level_none_is_kept(run: RunConfig, sector: SectorConfig) -> None:
    answer = check_answer(cost_level="none", cost_text=None, cost_evidence_id=None)
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, [])])
    result = check(
        [make_cluster()], search, [], run, sector, FakeLLM(checks={"Statement cl001.": answer})
    )
    assert result.checks[0].cost_signal.level is CostLevel.NONE
    assert result.invalid_cost == []


def test_check_cleans_unverified_solutions(run: RunConfig, sector: SectorConfig) -> None:
    answer = check_answer(
        unverified_solutions=[" Acme ", "acme", " ", "sortco LASER sorter", "Beta"]
    )
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])])
    result = check(
        [make_cluster()],
        search,
        [note()],
        run,
        sector,
        FakeLLM(checks={"Statement cl001.": answer}),
    )
    assert result.checks[0].unverified_solutions == ["Acme", "Beta"]


def test_check_evidence_excludes_lead_only_notes(run: RunConfig, sector: SectorConfig) -> None:
    notes = [
        note(PRESS),
        note(VENDOR, source_type=SourceType.VENDOR_MARKETING),
        note(UNKNOWN, cluster_id="cl002"),
    ]
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])])
    result = check([make_cluster()], search, notes, run, sector)
    evidence = result.checks[0].evidence
    assert [(e.url, e.quote) for e in evidence] == [(PRESS, PROBLEM), (PRESS, COST)]
    assert evidence[0].domain == "widgetnews.example"
    assert evidence[0].published_date == date(2025, 5, 1)
    assert evidence[0].source_type is SourceType.INDUSTRY_PRESS
    assert evidence[0].retrieved_at == NOW


def test_check_evidence_excludes_other_notes(run: RunConfig, sector: SectorConfig) -> None:
    notes = [note(UNKNOWN, source_type=SourceType.OTHER), note(PRESS)]
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, [make_page()])])
    result = check([make_cluster()], search, notes, run, sector)
    assert {e.url for e in result.checks[0].evidence} == {PRESS}


def test_check_failed_call_tracks_usage(run: RunConfig, sector: SectorConfig) -> None:
    error = LLMError("refused", Usage(calls=1, input_tokens=60, cost_usd=0.0006))
    search = outcome([("cl001", QueryPurpose.SOLUTIONS, []), ("cl002", QueryPurpose.SOLUTIONS, [])])
    tracker = UsageTracker()
    result = check(
        [make_cluster("cl001"), make_cluster("cl002")],
        search,
        [],
        run,
        sector,
        FakeLLM(checks={"Statement cl001.": error}),
        tracker,
    )
    assert [(f.cluster_id, f.error) for f in result.failed] == [("cl001", "refused")]
    assert [c.cluster_id for c in result.checks] == ["cl002"]
    usage = tracker.snapshot().stages[STAGE_CHECK].usage
    assert (usage.calls, usage.input_tokens) == (2, 160)
