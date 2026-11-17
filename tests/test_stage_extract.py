"""Tests for the extraction stage, with a fake LLM provider."""

import threading
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import BaseModel

from opportunity_engine.config import RunConfig, SectorConfig, load_run_config, load_sector_config
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import CostLevel, SearchResult, SourceType, Usage
from opportunity_engine.providers.base import LLMError
from opportunity_engine.stages.extract import (
    STAGE,
    ExtractedPain,
    ExtractionAnswer,
    ExtractionOutcome,
    RejectReason,
    extract_statements,
    find_quote,
    normalize,
    resolve_source_type,
    split_text,
    system_prompt,
    trim_to_sentences,
    user_message,
)

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
PAID = Usage(calls=1, input_tokens=100, output_tokens=20, cost_usd=0.001, seconds=0.2)

APOSTROPHE = chr(0x2019)
LEFT_QUOTE = chr(0x201C)
RIGHT_QUOTE = chr(0x201D)
EN_DASH = chr(0x2013)
EM_DASH = chr(0x2014)
NBSP = chr(0x00A0)

PRESS_URL = "https://widgetnews.example/black-widgets"
UNKNOWN_URL = "https://unknown.example/page"
PAGE_QUOTE = (
    f"Sorters can{APOSTROPHE}t detect black widgets {EM_DASH} they lose 120{NBSP}EUR per tonne."
)
PAGE_TEXT = f"Black widgets are a problem.\n\n{PAGE_QUOTE}\n\nOther news follows."
ASCII_QUOTE = "Sorters can't detect black widgets - they lose 120 EUR per tonne."


@pytest.fixture
def run() -> RunConfig:
    return load_run_config(FIXTURES / "run.yaml")


@pytest.fixture
def sector() -> SectorConfig:
    return load_sector_config(FIXTURES / "sector.yaml")


def make_page(url: str = PRESS_URL, text: str = PAGE_TEXT) -> SearchResult:
    return SearchResult(
        url=url, domain=url.split("/")[2], title="Black widgets", retrieved_at=NOW, text=text
    )


def make_pain(
    *quotes: str, statement: str = "Recyclers cannot sort black widgets."
) -> ExtractedPain:
    return ExtractedPain(
        statement=statement,
        actor="recyclers",
        process="optical sorting",
        cost="120 EUR per tonne",
        cost_level=CostLevel.QUANTIFIED,
        quotes=list(quotes) if quotes else [ASCII_QUOTE],
    )


def answer(
    *pains: ExtractedPain, page_type: SourceType = SourceType.INDUSTRY_PRESS
) -> ExtractionAnswer:
    return ExtractionAnswer(page_type=page_type, pains=list(pains))


class FakeLLM:
    """Answers by page URL and part. A prepared LLMError is raised instead of an answer."""

    def __init__(self, answers: dict[tuple[str, int], ExtractionAnswer | LLMError]) -> None:
        self.answers = answers
        self.users: list[str] = []
        self.systems: list[str] = []
        self._lock = threading.Lock()

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        with self._lock:
            self.users.append(user)
            self.systems.append(system)
        url = user.split("<url>")[1].split("</url>")[0]
        part = 1
        if "<part>" in user:
            part = int(user.split("<part>")[1].split(" of ")[0])
        result = self.answers.get((url, part), answer())
        if isinstance(result, LLMError):
            raise result
        assert isinstance(result, schema)
        return result, PAID


def extract(
    llm: FakeLLM,
    pages: list[SearchResult],
    run: RunConfig,
    sector: SectorConfig,
    tracker: UsageTracker | None = None,
) -> ExtractionOutcome:
    return extract_statements(
        pages, sector, llm, run.llm.extraction, run.limits, tracker or UsageTracker()
    )


# Normalization and the quote check


def test_normalize_unifies_quotes_dashes_and_whitespace() -> None:
    text = f"  It{APOSTROPHE}s {LEFT_QUOTE}fine{RIGHT_QUOTE} {EN_DASH} really{NBSP}\n\n  so.  "

    assert normalize(text) == 'It\'s "fine" - really so.'


def test_find_quote_returns_the_original_span() -> None:
    assert find_quote(PAGE_TEXT, ASCII_QUOTE) == PAGE_QUOTE


def test_find_quote_matches_across_a_line_break() -> None:
    text = "Molders lose\n  two hours per changeover."

    assert find_quote(text, "Molders lose two hours per changeover.") == text


def test_find_quote_ignores_added_quote_marks_and_final_punctuation() -> None:
    text = "He said: Molders lose two hours per changeover (Smith, 2023)."

    assert find_quote(text, '"Molders lose two hours per changeover."') == (
        "Molders lose two hours per changeover"
    )


def test_find_quote_keeps_case() -> None:
    assert find_quote(PAGE_TEXT, "sorters can't detect black widgets") is None


def test_find_quote_rejects_a_changed_word() -> None:
    assert find_quote(PAGE_TEXT, "Sorters cannot detect black widgets") is None


def test_find_quote_rejects_a_blank_quote() -> None:
    assert find_quote(PAGE_TEXT, ' " ') is None


def test_trim_keeps_a_short_span() -> None:
    assert trim_to_sentences("One. Two.", 50) == "One. Two."


def test_trim_keeps_the_leading_sentences_that_fit() -> None:
    span = "First sentence here. Second sentence here. Third sentence here."

    assert trim_to_sentences(span, 45) == "First sentence here. Second sentence here."


def test_trim_gives_none_when_the_first_sentence_is_too_long() -> None:
    assert trim_to_sentences("A very long first sentence. Short.", 10) is None


# Splitting long pages


def test_split_text_keeps_a_short_text_whole() -> None:
    assert split_text("short text", 100) == ["short text"]


def test_split_text_ends_parts_at_blank_lines() -> None:
    text = "a" * 40 + "\n\n" + "b" * 40 + "\n\n" + "c" * 40

    assert split_text(text, 90) == ["a" * 40 + "\n\n" + "b" * 40, "c" * 40]


def test_split_text_cuts_a_long_paragraph() -> None:
    assert split_text("x" * 250, 100) == ["x" * 100, "x" * 100, "x" * 50]


# Source type


def test_known_domain_type_wins_over_another_evidence_type() -> None:
    assert resolve_source_type(SourceType.INDUSTRY_PRESS, SourceType.NGO_REPORT) == (
        SourceType.INDUSTRY_PRESS,
        False,
    )


def test_lead_only_llm_type_demotes_an_evidence_domain() -> None:
    assert resolve_source_type(SourceType.INDUSTRY_PRESS, SourceType.VENDOR_MARKETING) == (
        SourceType.VENDOR_MARKETING,
        True,
    )


def test_llm_type_never_promotes_a_lead_only_domain() -> None:
    assert resolve_source_type(SourceType.FORUM, SourceType.INDUSTRY_PRESS) == (
        SourceType.FORUM,
        False,
    )


def test_unknown_domain_gets_the_llm_type() -> None:
    assert resolve_source_type(None, SourceType.ACADEMIC_PAPER) == (
        SourceType.ACADEMIC_PAPER,
        False,
    )


# Prompts


def test_system_prompt_is_filled(run: RunConfig, sector: SectorConfig) -> None:
    prompt = system_prompt(sector, run.limits)

    assert "{" not in prompt and "}" not in prompt
    assert "widgets" in prompt
    assert "production, recycling" in prompt
    assert f"{run.limits.min_quote_chars} and {run.limits.max_quote_chars} characters" in prompt


def test_user_message_names_the_part_only_for_split_pages() -> None:
    page = make_page()

    assert "<part>" not in user_message(page, page.text, 1, 1)
    assert "<part>2 of 3</part>" in user_message(page, "text", 2, 3)


# The stage


def test_statement_gets_the_verbatim_quote_and_the_domain_type(
    run: RunConfig, sector: SectorConfig
) -> None:
    llm = FakeLLM({(PRESS_URL, 1): answer(make_pain())})

    outcome = extract(llm, [make_page()], run, sector)

    [statement] = outcome.statements
    assert statement.quotes == [PAGE_QUOTE]
    assert statement.source_url == PRESS_URL
    assert statement.source_type is SourceType.INDUSTRY_PRESS
    assert statement.cost_level is CostLevel.QUANTIFIED
    assert outcome.rejected == [] and outcome.trimmed == []
    assert outcome.failed == [] and outcome.demoted == []


def test_system_prompt_and_model_come_from_the_config(run: RunConfig, sector: SectorConfig) -> None:
    llm = FakeLLM({})

    extract(llm, [make_page()], run, sector)

    assert llm.systems == [system_prompt(sector, run.limits)]
    assert "<text>\n" + PAGE_TEXT + "\n</text>" in llm.users[0]


def test_excerpts_from_different_places_are_kept_separately(
    run: RunConfig, sector: SectorConfig
) -> None:
    pain = make_pain("Black widgets are a problem.", ASCII_QUOTE)
    llm = FakeLLM({(PRESS_URL, 1): answer(pain)})

    [statement] = extract(llm, [make_page()], run, sector).statements

    assert statement.quotes == ["Black widgets are a problem.", PAGE_QUOTE]


def test_failed_excerpt_is_recorded_and_the_statement_kept(
    run: RunConfig, sector: SectorConfig
) -> None:
    pain = make_pain("Sorters detect every black widget with ease.", ASCII_QUOTE)
    llm = FakeLLM({(PRESS_URL, 1): answer(pain)})

    outcome = extract(llm, [make_page()], run, sector)

    assert outcome.statements[0].quotes == [PAGE_QUOTE]
    [rejected] = outcome.rejected
    assert rejected.reason is RejectReason.NOT_FOUND
    assert rejected.statement_kept is True


def test_statement_without_a_valid_excerpt_is_dropped(run: RunConfig, sector: SectorConfig) -> None:
    pains = [
        make_pain("Black"),
        make_pain("Sorters detect every black widget with ease."),
        make_pain(statement="  "),
    ]
    llm = FakeLLM({(PRESS_URL, 1): answer(*pains)})

    outcome = extract(llm, [make_page()], run, sector)

    assert outcome.statements == []
    assert [(item.reason, item.statement_kept) for item in outcome.rejected] == [
        (RejectReason.TOO_SHORT, False),
        (RejectReason.NOT_FOUND, False),
        (RejectReason.EMPTY_STATEMENT, False),
    ]


def test_pain_without_excerpts_is_recorded(run: RunConfig, sector: SectorConfig) -> None:
    pain = make_pain().model_copy(update={"quotes": []})
    llm = FakeLLM({(PRESS_URL, 1): answer(pain)})

    outcome = extract(llm, [make_page()], run, sector)

    assert outcome.statements == []
    assert [item.reason for item in outcome.rejected] == [RejectReason.NO_QUOTE]


def test_excerpts_after_the_third_are_rejected(run: RunConfig, sector: SectorConfig) -> None:
    quotes = [ASCII_QUOTE, "Black widgets are a problem.", "Other news follows.", ASCII_QUOTE]
    llm = FakeLLM({(PRESS_URL, 1): answer(make_pain(*quotes))})

    outcome = extract(llm, [make_page()], run, sector)

    assert len(outcome.statements[0].quotes) == 3
    assert [item.reason for item in outcome.rejected] == [RejectReason.TOO_MANY]


def test_duplicate_excerpts_are_stored_once(run: RunConfig, sector: SectorConfig) -> None:
    llm = FakeLLM({(PRESS_URL, 1): answer(make_pain(ASCII_QUOTE, PAGE_QUOTE))})

    [statement] = extract(llm, [make_page()], run, sector).statements

    assert statement.quotes == [PAGE_QUOTE]


def test_long_excerpt_is_cut_and_recorded(run: RunConfig, sector: SectorConfig) -> None:
    first = "Molders lose two hours per changeover on every line."
    text = f"{first} " + "Then the purge scrap piles up on the floor. " * 5
    llm = FakeLLM({(PRESS_URL, 1): answer(make_pain(text))})

    outcome = extract(llm, [make_page(text=text)], run, sector)

    [statement] = outcome.statements
    assert statement.quotes[0].startswith(first)
    assert len(statement.quotes[0]) <= run.limits.max_quote_chars
    [trimmed] = outcome.trimmed
    assert trimmed.original == text and trimmed.kept == statement.quotes[0]


def test_excerpt_with_a_too_long_first_sentence_is_rejected_and_kept_for_review(
    run: RunConfig, sector: SectorConfig
) -> None:
    sentence = "Molders lose " + "a lot of " * 20 + "time."
    llm = FakeLLM({(PRESS_URL, 1): answer(make_pain(sentence))})

    outcome = extract(llm, [make_page(text=sentence)], run, sector)

    assert outcome.statements == []
    [rejected] = outcome.rejected
    assert rejected.reason is RejectReason.TOO_LONG
    assert rejected.quote == sentence


def test_blank_fields_become_none(run: RunConfig, sector: SectorConfig) -> None:
    pain = make_pain().model_copy(update={"actor": "  ", "cost": None})
    llm = FakeLLM({(PRESS_URL, 1): answer(pain)})

    [statement] = extract(llm, [make_page()], run, sector).statements

    assert statement.actor is None
    assert statement.cost is None
    assert statement.process == "optical sorting"


def test_empty_answer_gives_no_statements(run: RunConfig, sector: SectorConfig) -> None:
    outcome = extract(FakeLLM({}), [make_page()], run, sector)

    assert outcome.statements == []
    assert outcome.rejected == []


def test_demoted_page_is_recorded_with_its_statement_count(
    run: RunConfig, sector: SectorConfig
) -> None:
    llm = FakeLLM({(PRESS_URL, 1): answer(make_pain(), page_type=SourceType.VENDOR_MARKETING)})

    outcome = extract(llm, [make_page()], run, sector)

    assert outcome.statements[0].source_type is SourceType.VENDOR_MARKETING
    [demoted] = outcome.demoted
    assert demoted.url == PRESS_URL
    assert demoted.domain_type is SourceType.INDUSTRY_PRESS
    assert demoted.page_type is SourceType.VENDOR_MARKETING
    assert demoted.statements == 1


def test_unknown_domain_is_not_counted_as_demoted(run: RunConfig, sector: SectorConfig) -> None:
    llm = FakeLLM({(UNKNOWN_URL, 1): answer(make_pain(), page_type=SourceType.VENDOR_MARKETING)})

    outcome = extract(llm, [make_page(UNKNOWN_URL)], run, sector)

    assert outcome.statements[0].source_type is SourceType.VENDOR_MARKETING
    assert outcome.demoted == []


def test_failed_call_is_recorded_and_its_usage_tracked(
    run: RunConfig, sector: SectorConfig
) -> None:
    failed_usage = Usage(calls=1, input_tokens=50, cost_usd=0.002)
    llm = FakeLLM(
        {
            (PRESS_URL, 1): LLMError("fake-small refused the request", failed_usage),
            (UNKNOWN_URL, 1): answer(make_pain()),
        }
    )
    tracker = UsageTracker()

    outcome = extract(llm, [make_page(), make_page(UNKNOWN_URL)], run, sector, tracker)

    [failed] = outcome.failed
    assert failed.url == PRESS_URL and failed.error == "fake-small refused the request"
    assert [s.source_url for s in outcome.statements] == [UNKNOWN_URL]
    usage = tracker.snapshot().stages[STAGE].usage
    assert usage.calls == 2
    assert usage.cost_usd == pytest.approx(0.003)


def test_other_errors_propagate(run: RunConfig, sector: SectorConfig) -> None:
    class Broken(FakeLLM):
        def complete[T: BaseModel](
            self, system: str, user: str, schema: type[T], model: str, effort: str | None
        ) -> tuple[T, Usage]:
            raise RuntimeError("wrong key")

    with pytest.raises(RuntimeError, match="wrong key"):
        extract(Broken({}), [make_page()], run, sector)


CHANGEOVER = "Molders lose two hours per changeover on every line."
CHANGEOVER_PAIN = make_pain(CHANGEOVER, statement="Molders lose machine time in changeovers.")


def long_page() -> SearchResult:
    """A page of 3 parts under the fixture limit, with the same sentence in parts 1 and 3."""
    filler = "Filler text without problems. " * 11
    text = f"{CHANGEOVER}\n\n{filler}\n\n{filler}\n\n{filler}\n\n{CHANGEOVER}"
    return make_page(PRESS_URL, text)


def test_long_page_is_sent_in_parts_and_quotes_check_the_full_page(
    run: RunConfig, sector: SectorConfig
) -> None:
    page = long_page()
    llm = FakeLLM(
        {(PRESS_URL, 1): answer(CHANGEOVER_PAIN), (PRESS_URL, 3): answer(CHANGEOVER_PAIN)}
    )

    outcome = extract(llm, [page], run, sector)

    assert len(page.text) > run.limits.max_chunk_chars
    assert len(llm.users) == 3
    [statement] = outcome.statements
    assert statement.quotes == [CHANGEOVER]


def test_lead_only_type_from_any_part_demotes_the_page(
    run: RunConfig, sector: SectorConfig
) -> None:
    llm = FakeLLM({(PRESS_URL, 2): answer(page_type=SourceType.VENDOR_MARKETING)})

    outcome = extract(llm, [long_page()], run, sector)

    assert [page.page_type for page in outcome.demoted] == [SourceType.VENDOR_MARKETING]


def test_failed_part_keeps_the_other_parts(run: RunConfig, sector: SectorConfig) -> None:
    llm = FakeLLM({(PRESS_URL, 1): answer(CHANGEOVER_PAIN), (PRESS_URL, 2): LLMError("cut off")})

    outcome = extract(llm, [long_page()], run, sector)

    assert len(outcome.statements) == 1
    assert [(f.part, f.parts) for f in outcome.failed] == [(2, 3)]


def test_statements_keep_the_page_order(run: RunConfig, sector: SectorConfig) -> None:
    urls = [f"https://unknown.example/{i}" for i in range(6)]
    llm = FakeLLM(
        {(url, 1): answer(make_pain(statement=f"Problem {i}.")) for i, url in enumerate(urls)}
    )

    outcome = extract(llm, [make_page(url) for url in urls], run, sector)

    assert [s.statement for s in outcome.statements] == [f"Problem {i}." for i in range(6)]
