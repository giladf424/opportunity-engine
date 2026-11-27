"""Fake providers that script a small run of the whole pipeline, for the pipeline and CLI
tests.

Pass 1 returns two pages for every query. The press page states two pain points and the
association page repeats the first, so clustering gives `cl001` (black widgets, two
sites) and `cl002` (technicians, one site). Pass 2 returns one page for every query.
It states the black widget problem, its cost and one solution, so `cl001` passes the
gates and `cl002` fails the source gate.
"""

import threading
from datetime import UTC, date, datetime
from pathlib import Path

from pydantic import BaseModel

from opportunity_engine.config import RunConfig, load_run_config
from opportunity_engine.models import (
    CostLevel,
    SearchPass,
    SearchQuery,
    SearchResult,
    SolutionGap,
    SolutionType,
    SourceType,
    Usage,
    evidence_id,
)
from opportunity_engine.providers.base import LLMProvider, SearchProvider
from opportunity_engine.providers.registry import ProviderSet
from opportunity_engine.stages.cards import CardAnswer, GroupingAnswer
from opportunity_engine.stages.cluster import ClusterAnswer
from opportunity_engine.stages.extract import ExtractedPain, ExtractionAnswer
from opportunity_engine.stages.fit import FitAnswer
from opportunity_engine.stages.queries import FollowupAnswer
from opportunity_engine.stages.solutions import (
    CheckAnswer,
    JudgedSolution,
    NotedSolution,
    PageAnswer,
)

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)

LLM_PAID = Usage(calls=1, input_tokens=100, output_tokens=20, cost_usd=0.001)
SEARCH_PAID = Usage(calls=1, cost_usd=0.01)

PASS1_QUERIES = 10
PASS2_QUERIES = 7
LLM_CALLS = 12

PRESS = "https://widgetnews.example/sorting"
ASSOC = "https://www.widgets.example.org/report"
PASS2 = "https://other.example/news"

QUOTE_A = "Black widgets end up in landfill."
QUOTE_B = "Idle presses cost them sales."
QUOTE_C = "The association says that black widgets are lost to incineration."
P2_PROBLEM = "Recyclers still cannot sort black widgets."
P2_COST = "Sorters lose about 120 EUR per tonne of black widgets."
P2_SOLUTION = "SortCo sells a sorter that detects clear widgets only."

TEXTS = {
    PRESS: (
        "Recyclers say that black widgets cannot be detected by the sorters used in most "
        f"plants. {QUOTE_A} Molders also report that they cannot find skilled widget "
        f"technicians. {QUOTE_B}"
    ),
    ASSOC: (
        f"Our members report that sorters cannot see black widgets on the belt. {QUOTE_C} "
        "More work on detection is needed across the whole sector."
    ),
    PASS2: (
        f"{P2_PROBLEM} {P2_COST} {P2_SOLUTION} Other news from the widget sector follows "
        "in the next issue of this newsletter."
    ),
}

BLACK = "Recyclers cannot sort black widgets."
TECHNICIANS = "Molders cannot find skilled widget technicians."
TITLE = "Recyclers cannot sort black widgets"


def make_page(url: str) -> SearchResult:
    return SearchResult(
        url=url,
        domain=url.split("/")[2],
        title="t",
        published_date=date(2025, 5, 1),
        retrieved_at=NOW,
        text=TEXTS[url],
    )


class FakeSearch:
    """Returns the two pass-1 pages for a discovery query and the pass-2 page otherwise."""

    def __init__(self) -> None:
        self.calls = 0
        self._lock = threading.Lock()

    def search(self, query: SearchQuery) -> tuple[list[SearchResult], Usage]:
        with self._lock:
            self.calls += 1
        if query.search_pass is SearchPass.FOLLOWUP:
            return [make_page(PASS2)], SEARCH_PAID
        return [make_page(PRESS), make_page(ASSOC)], SEARCH_PAID


class FakeEmbedder:
    """Gives the black widget statements one vector and every other text another."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] if "black" in text else [0.0, 1.0] for text in texts]


def _pain(statement: str, actor: str, process: str, cost: str, quote: str) -> ExtractedPain:
    return ExtractedPain(
        statement=statement,
        actor=actor,
        process=process,
        cost=cost,
        cost_level=CostLevel.QUALITATIVE,
        quotes=[quote],
    )


class FakeLLM:
    """Answers every LLM stage by the response schema. With `pains` off, extraction
    finds no pain point."""

    def __init__(self, pains: bool = True) -> None:
        self.pains = pains
        self.calls = 0
        self._lock = threading.Lock()

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        with self._lock:
            self.calls += 1
        return schema.model_validate(self._answer(user, schema).model_dump()), LLM_PAID

    def _answer(self, user: str, schema: type[BaseModel]) -> BaseModel:
        black = "black" in user.split("</pain_point>")[0]
        if schema is ExtractionAnswer:
            return self._extraction(user)
        if schema is ClusterAnswer:
            return ClusterAnswer(
                statement=BLACK, actor="recyclers", process="sorting", cost="landfill", mixed=False
            )
        if schema is FitAnswer:
            return FitAnswer(
                reason="A sorter or a training tool can reduce it.",
                addressable=True,
                scope="One difficulty in one step.",
                specific=True,
            )
        if schema is FollowupAnswer:
            topic = "black widget sorting" if black else "widget technician training"
            return FollowupAnswer(
                solutions_queries=[f"{topic} products", f"{topic} startups"],
                cost_query=f"cost of {topic}",
                corroboration_query=f"reports about {topic}",
            )
        if schema is PageAnswer:
            return self._page(black)
        if schema is CheckAnswer:
            return self._check(black)
        if schema is GroupingAnswer:
            return GroupingAnswer(groups=[])
        if schema is CardAnswer:
            return CardAnswer(
                title=TITLE,
                value_chain_stage="recycling",
                affected_actors=["brand owners"],
                why_now=None,
            )
        raise AssertionError(f"unexpected schema: {schema.__name__}")

    def _extraction(self, user: str) -> ExtractionAnswer:
        pains: list[ExtractedPain] = []
        page_type = SourceType.INDUSTRY_PRESS
        if self.pains and PRESS in user:
            pains = [
                _pain(BLACK, "recyclers", "sorting", "landfill", QUOTE_A),
                _pain(TECHNICIANS, "molders", "molding", "lost sales", QUOTE_B),
            ]
        elif self.pains and ASSOC in user:
            pains = [_pain(BLACK, "recyclers", "sorting", "incineration", QUOTE_C)]
            page_type = SourceType.TRADE_ASSOCIATION
        return ExtractionAnswer(page_type=page_type, pains=pains)

    def _page(self, black: bool) -> PageAnswer:
        if not black:
            return PageAnswer(
                page_type=SourceType.INDUSTRY_PRESS,
                states_problem=False,
                problem_quotes=[],
                cost_level=CostLevel.NONE,
                cost_text=None,
                cost_quote=None,
                solutions=[],
            )
        return PageAnswer(
            page_type=SourceType.INDUSTRY_PRESS,
            states_problem=True,
            problem_quotes=[P2_PROBLEM],
            cost_level=CostLevel.QUANTIFIED,
            cost_text="120 EUR per tonne",
            cost_quote=P2_COST,
            solutions=[
                NotedSolution(
                    name="SortCo",
                    type=SolutionType.PRODUCT,
                    what_it_does="Detects clear widgets.",
                    limitation="Clear widgets only.",
                    quote=P2_SOLUTION,
                )
            ],
        )

    def _check(self, black: bool) -> CheckAnswer:
        if not black:
            return CheckAnswer(
                existing_solutions=[],
                solution_gap=SolutionGap.OPEN,
                cost_level=CostLevel.QUALITATIVE,
                cost_text="lost sales",
                cost_evidence_id=evidence_id(PRESS, QUOTE_B),
                unverified_solutions=[],
            )
        return CheckAnswer(
            existing_solutions=[
                JudgedSolution(
                    name="SortCo",
                    url=PASS2,
                    type=SolutionType.PRODUCT,
                    gap="It does not detect black widgets.",
                )
            ],
            solution_gap=SolutionGap.PARTIAL,
            cost_level=CostLevel.QUANTIFIED,
            cost_text="120 EUR per tonne",
            cost_evidence_id=evidence_id(PASS2, P2_COST),
            unverified_solutions=["WidgetSort"],
        )


def make_providers(
    search: SearchProvider | None = None, llm: LLMProvider | None = None
) -> ProviderSet:
    return ProviderSet(
        search=search or FakeSearch(), embedder=FakeEmbedder(), llm={"fake": llm or FakeLLM()}
    )


def make_config(tmp_path: Path, **limits: object) -> RunConfig:
    """Return the fixture run config with its folders under `tmp_path`."""
    run = load_run_config(FIXTURES / "run.yaml")
    return run.model_copy(
        update={
            "sector_file": FIXTURES / "sector.yaml",
            "runs_dir": tmp_path / "runs",
            "cache_dir": tmp_path / "cache",
            "limits": run.limits.model_copy(update=limits),
        }
    )
