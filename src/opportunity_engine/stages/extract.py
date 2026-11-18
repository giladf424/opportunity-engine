"""Extraction stage: pain statements per page, with verified excerpts and a source type."""

import re
import unicodedata
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from enum import StrEnum

from opportunity_engine.config import Limits, SectorConfig, StageLLM
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import (
    LEAD_ONLY_SOURCE_TYPES,
    CostLevel,
    PainStatement,
    SearchResult,
    SourceType,
    StrictModel,
)
from opportunity_engine.prompts import load_prompt
from opportunity_engine.providers.base import LLMError, LLMProvider

STAGE = "extraction"
MAX_QUOTES = 3


class ExtractedPain(StrictModel):
    """One pain point as the LLM returns it, before the quote check."""

    statement: str
    actor: str | None
    process: str | None
    cost: str | None
    cost_level: CostLevel
    quotes: list[str]


class ExtractionAnswer(StrictModel):
    """The LLM answer for one page or one part of a page."""

    page_type: SourceType
    pains: list[ExtractedPain]


class RejectReason(StrEnum):
    """Why an excerpt was dropped.

    `too_long` means that even the first sentence of the excerpt is longer than
    `max_quote_chars`. `too_many` marks the excerpts after the third. `empty_statement`
    marks every excerpt of a pain point with an empty statement, and `no_quote` a pain
    point with no excerpt at all.
    """

    EMPTY_STATEMENT = "empty_statement"
    NO_QUOTE = "no_quote"
    TOO_MANY = "too_many"
    TOO_SHORT = "too_short"
    TOO_LONG = "too_long"
    NOT_FOUND = "not_found"


class RejectedExcerpt(StrictModel):
    """An excerpt that was dropped, with the reason.

    `quote` is the excerpt as the LLM returned it. `statement_kept` is True when another
    excerpt of the same pain point passed, so the statement itself was not lost.
    """

    url: str
    statement: str
    quote: str
    reason: RejectReason
    statement_kept: bool


class TrimmedExcerpt(StrictModel):
    """An excerpt that was longer than `max_quote_chars` and was cut to whole sentences."""

    url: str
    original: str
    kept: str


class FailedCall(StrictModel):
    """An extraction call that returned no usable answer. `part` counts from 1."""

    url: str
    part: int
    parts: int
    error: str


class DemotedPage(StrictModel):
    """A page whose domain has an evidence type, but which the LLM classified as lead-only.

    `statements` counts the statements from the page that passed the quote check.
    """

    url: str
    domain_type: SourceType
    page_type: SourceType
    statements: int


class ExtractionOutcome(StrictModel):
    """Result of the extraction stage, with everything that was dropped or changed."""

    statements: list[PainStatement]
    rejected: list[RejectedExcerpt]
    trimmed: list[TrimmedExcerpt]
    failed: list[FailedCall]
    demoted: list[DemotedPage]


_SINGLE_QUOTES = (0x2018, 0x2019, 0x201A, 0x201B, 0x2032)
_DOUBLE_QUOTES = (0x201C, 0x201D, 0x201E, 0x201F, 0x2033)
_DASHES = (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2015, 0x2212)
_CHAR_MAP = str.maketrans(
    {
        **{code: "'" for code in _SINGLE_QUOTES},
        **{code: '"' for code in _DOUBLE_QUOTES},
        **{code: "-" for code in _DASHES},
    }
)
_EDGE_CHARS = " \"'"
_TRAILING_CHARS = " \"'.,;:"


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Return the normalized text and, for each of its characters, the index in `text`.

    Normalization applies NFKC to each character, turns curly quotes and dashes into
    their ASCII forms, and collapses each run of whitespace into one space. Case is kept.
    """
    chars: list[str] = []
    origin: list[int] = []
    for index, char in enumerate(text):
        for out in unicodedata.normalize("NFKC", char).translate(_CHAR_MAP):
            if out.isspace():
                if chars and chars[-1] == " ":
                    continue
                out = " "
            chars.append(out)
            origin.append(index)
    return "".join(chars), origin


def normalize(text: str) -> str:
    """Return the normalized form of `text`, without leading or trailing whitespace."""
    return normalize_with_map(text)[0].strip()


def find_quote(
    page_text: str, quote: str, normalized: tuple[str, list[int]] | None = None
) -> str | None:
    """Return the span of `page_text` that matches `quote` after normalization, or None.

    The quote is searched as given first. When it is not found, it is searched again
    without the quote marks at both ends and the punctuation at its end, so an excerpt
    that adds a closing quote mark or a final period still matches. The returned span is
    cut from the original page text, so it is verbatim. When the quote occurs several
    times, the first occurrence is used. `normalized` is the result of
    `normalize_with_map(page_text)`, passed in to avoid normalizing a page once per quote.
    """
    full = normalize(quote)
    stripped = full.lstrip(_EDGE_CHARS).rstrip(_TRAILING_CHARS)
    if not stripped:
        return None
    haystack, origin = normalized if normalized is not None else normalize_with_map(page_text)
    for needle in (full, stripped):
        start = haystack.find(needle)
        if start >= 0:
            end = start + len(needle) - 1
            return page_text[origin[start] : origin[end] + 1]
    return None


_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def trim_to_sentences(span: str, max_chars: int) -> str | None:
    """Return the leading whole sentences of `span` that fit in `max_chars`, or None.

    Lengths are measured on the normalized text. The result is a prefix of `span`, so it
    stays verbatim. None means that the first sentence alone is too long.
    """
    if len(normalize(span)) <= max_chars:
        return span
    kept: str | None = None
    for match in _SENTENCE_END.finditer(span):
        prefix = span[: match.start()]
        if len(normalize(prefix)) > max_chars:
            break
        kept = prefix
    return kept


_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")


def split_text(text: str, max_chars: int) -> list[str]:
    """Split `text` into parts of at most `max_chars` characters.

    Parts end at blank lines where possible. A paragraph longer than `max_chars` is cut
    into pieces of `max_chars` characters. A text within the limit is one part.
    """
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    for paragraph in _PARAGRAPH_BREAK.split(text):
        if not paragraph.strip():
            continue
        pieces.extend(paragraph[i : i + max_chars] for i in range(0, len(paragraph), max_chars))
    parts: list[str] = []
    current = ""
    for piece in pieces:
        joined = f"{current}\n\n{piece}" if current else piece
        if len(joined) <= max_chars:
            current = joined
        else:
            parts.append(current)
            current = piece
    if current:
        parts.append(current)
    return parts


def system_prompt(sector: SectorConfig, limits: Limits) -> str:
    """Return the extraction system prompt, filled with the sector content and quote limits."""
    return load_prompt("extraction").format(
        sector_name=sector.name,
        sector_description=sector.description,
        value_chain_stages=", ".join(sector.value_chain_stages),
        min_quote_chars=limits.min_quote_chars,
        max_quote_chars=limits.max_quote_chars,
    )


def user_message(page: SearchResult, text: str, part: int, parts: int) -> str:
    """Return the user message for one part of a page. `part` counts from 1."""
    lines = [
        "<page>",
        f"<url>{page.url}</url>",
        f"<domain>{page.domain}</domain>",
        f"<title>{page.title}</title>",
    ]
    if parts > 1:
        lines.append(f"<part>{part} of {parts}</part>")
    lines += ["<text>", text, "</text>", "</page>"]
    return "\n".join(lines)


def resolve_source_type(
    domain_type: SourceType | None, page_type: SourceType
) -> tuple[SourceType, bool]:
    """Return the source type of a page, and whether the LLM demoted it.

    The type from the domain list wins, except that an LLM type that is lead-only replaces
    an evidence type. A page on an unknown domain gets the LLM type.
    """
    if domain_type is None:
        return page_type, False
    if page_type in LEAD_ONLY_SOURCE_TYPES and domain_type not in LEAD_ONLY_SOURCE_TYPES:
        return page_type, True
    return domain_type, False


def _clean(value: str | None) -> str | None:
    """Return the stripped value, or None for a missing or blank value."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def merge_page_types(page_types: Sequence[SourceType]) -> SourceType:
    """Return the LLM type of a page from the types given for its parts.

    A lead-only type from any part wins. Otherwise the type of the first part is used.
    `page_types` must not be empty.
    """
    for page_type in page_types:
        if page_type in LEAD_ONLY_SOURCE_TYPES:
            return page_type
    return page_types[0]


class _CheckedPain:
    """The verified excerpts of one pain point, and what was dropped or cut on the way."""

    def __init__(self) -> None:
        self.quotes: list[str] = []
        self.rejected: list[tuple[str, RejectReason]] = []
        self.trimmed: list[tuple[str, str]] = []


def check_excerpt(
    excerpt: str, page: SearchResult, normalized: tuple[str, list[int]], limits: Limits
) -> tuple[str, str] | RejectReason:
    """Return the verbatim span of an excerpt and the part of it that is kept, or a reason.

    The kept part is the span cut to the whole sentences that fit in `max_quote_chars`.
    """
    span = find_quote(page.text, excerpt, normalized)
    if span is None:
        return RejectReason.NOT_FOUND
    kept = trim_to_sentences(span, limits.max_quote_chars)
    if kept is None:
        return RejectReason.TOO_LONG
    if len(normalize(kept)) < limits.min_quote_chars:
        return RejectReason.TOO_SHORT
    return span, kept


def _check_pain(
    pain: ExtractedPain,
    page: SearchResult,
    normalized: tuple[str, list[int]],
    limits: Limits,
) -> _CheckedPain:
    """Check each excerpt of a pain point against the full page text."""
    checked = _CheckedPain()
    if not pain.statement.strip():
        checked.rejected = [(quote, RejectReason.EMPTY_STATEMENT) for quote in pain.quotes]
        return checked
    if not pain.quotes:
        checked.rejected = [("", RejectReason.NO_QUOTE)]
        return checked
    for quote in pain.quotes[MAX_QUOTES:]:
        checked.rejected.append((quote, RejectReason.TOO_MANY))
    for quote in pain.quotes[:MAX_QUOTES]:
        result = check_excerpt(quote, page, normalized, limits)
        if isinstance(result, RejectReason):
            checked.rejected.append((quote, result))
            continue
        span, kept = result
        if kept != span:
            checked.trimmed.append((quote, kept))
        if kept not in checked.quotes:
            checked.quotes.append(kept)
    return checked


def extract_statements(
    pages: list[SearchResult],
    sector: SectorConfig,
    llm: LLMProvider,
    stage_llm: StageLLM,
    limits: Limits,
    tracker: UsageTracker,
) -> ExtractionOutcome:
    """Extract pain statements from the pages, in a thread pool.

    A page longer than `limits.max_chunk_chars` is sent in parts. A call that raises
    LLMError is recorded in `failed`, its usage is still tracked, and the other parts of
    the page are kept. Each excerpt is checked against the full page text: a failed
    excerpt is recorded in `rejected`, and a long one is cut to whole sentences and
    recorded in `trimmed`. A statement is kept when at least one excerpt passes. A
    statement that repeats the URL, excerpts and text of an earlier one is dropped.
    """
    system = system_prompt(sector, limits)
    tasks: list[tuple[int, int, int, str]] = []
    for page_index, page in enumerate(pages):
        parts = split_text(page.text, limits.max_chunk_chars)
        for part_index, text in enumerate(parts, start=1):
            tasks.append((page_index, part_index, len(parts), text))

    def run_one(task: tuple[int, int, int, str]) -> ExtractionAnswer | FailedCall:
        page_index, part, parts, text = task
        page = pages[page_index]
        try:
            answer, usage = llm.complete(
                system,
                user_message(page, text, part, parts),
                ExtractionAnswer,
                stage_llm.model,
                stage_llm.effort,
            )
        except LLMError as error:
            tracker.add(STAGE, error.usage)
            return FailedCall(url=page.url, part=part, parts=parts, error=str(error))
        tracker.add(STAGE, usage)
        return answer

    with tracker.stage(STAGE), ThreadPoolExecutor(max_workers=limits.workers) as pool:
        results = list(pool.map(run_one, tasks))

    answers: dict[int, list[ExtractionAnswer]] = {}
    failed: list[FailedCall] = []
    for (page_index, _, _, _), result in zip(tasks, results, strict=True):
        if isinstance(result, FailedCall):
            failed.append(result)
        else:
            answers.setdefault(page_index, []).append(result)

    statements: list[PainStatement] = []
    rejected: list[RejectedExcerpt] = []
    trimmed: list[TrimmedExcerpt] = []
    demoted: list[DemotedPage] = []
    for page_index, page in enumerate(pages):
        page_answers = answers.get(page_index)
        if not page_answers:
            continue
        domain_type = sector.source_type_for(page.domain)
        source_type, was_demoted = resolve_source_type(
            domain_type, merge_page_types([answer.page_type for answer in page_answers])
        )
        normalized = normalize_with_map(page.text)
        seen: set[tuple[tuple[str, ...], str]] = set()
        kept = 0
        for answer in page_answers:
            for pain in answer.pains:
                checked = _check_pain(pain, page, normalized, limits)
                rejected.extend(
                    RejectedExcerpt(
                        url=page.url,
                        statement=pain.statement,
                        quote=quote,
                        reason=reason,
                        statement_kept=bool(checked.quotes),
                    )
                    for quote, reason in checked.rejected
                )
                trimmed.extend(
                    TrimmedExcerpt(url=page.url, original=original, kept=cut)
                    for original, cut in checked.trimmed
                )
                if not checked.quotes:
                    continue
                statement = pain.statement.strip()
                key = (tuple(checked.quotes), statement)
                if key in seen:
                    continue
                seen.add(key)
                statements.append(
                    PainStatement(
                        statement=statement,
                        actor=_clean(pain.actor),
                        process=_clean(pain.process),
                        cost=_clean(pain.cost),
                        cost_level=pain.cost_level,
                        quotes=checked.quotes,
                        source_url=page.url,
                        source_type=source_type,
                    )
                )
                kept += 1
        if was_demoted and domain_type is not None:
            demoted.append(
                DemotedPage(
                    url=page.url, domain_type=domain_type, page_type=source_type, statements=kept
                )
            )
    return ExtractionOutcome(
        statements=statements, rejected=rejected, trimmed=trimmed, failed=failed, demoted=demoted
    )
