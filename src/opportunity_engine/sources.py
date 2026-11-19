"""Independent sources: grouping of evidence pages by site and by near-duplicate text."""

import re
import unicodedata
from collections.abc import Mapping, Sequence

from opportunity_engine.domains import site_of
from opportunity_engine.models import EvidenceItem, SourceType, StrictModel

NGRAM_WORDS = 5

_WORD = re.compile(r"\w+")

Ngrams = frozenset[tuple[str, ...]]


def word_ngrams(text: str) -> Ngrams:
    r"""All runs of NGRAM_WORDS consecutive words. Words are the \w+ tokens of the
    NFKC-normalized, casefolded text."""
    words = _WORD.findall(unicodedata.normalize("NFKC", text).casefold())
    return frozenset(
        tuple(words[start : start + NGRAM_WORDS]) for start in range(len(words) - NGRAM_WORDS + 1)
    )


def overlap(first: Ngrams, second: Ngrams) -> float:
    """Share of the n-grams of the smaller set that are also in the other set. 0.0 when
    either set is empty."""
    if not first or not second:
        return 0.0
    smaller, larger = (first, second) if len(first) <= len(second) else (second, first)
    return len(smaller & larger) / len(smaller)


class SourceGroups(StrictModel):
    """The independent sources of a list of evidence items.

    `groups` holds the page URLs of each independent source. `without_near_duplicates`
    is the number of groups before near-duplicate pages are merged.
    """

    groups: list[list[str]]
    without_near_duplicates: int


def group_sources(
    items: Sequence[EvidenceItem], texts: Mapping[str, str], threshold: float
) -> SourceGroups:
    """Group the pages of evidence items into independent sources.

    The pages are the distinct URLs of the items, in order of first appearance. A page
    with an item of source type `academic_paper` is a group of its own; the other pages
    are grouped by `site_of` their domain. `without_near_duplicates` is the number of
    these groups. Then two groups are merged, transitively, when a page of one and a
    page of the other have an `overlap` of their word n-grams of at least `threshold`.
    A page whose URL is not in `texts` is not compared. The groups are ordered by their
    first page, and the URLs inside a group keep page order.
    """
    pages: list[str] = []
    key_of: dict[str, str] = {}
    domains: dict[str, str] = {}
    academic: set[str] = set()
    for item in items:
        if item.url not in domains:
            pages.append(item.url)
            domains[item.url] = item.domain
        if item.source_type is SourceType.ACADEMIC_PAPER:
            academic.add(item.url)
    for url in pages:
        key_of[url] = f"page:{url}" if url in academic else f"site:{site_of(domains[url])}"

    keys = list(dict.fromkeys(key_of[url] for url in pages))
    parent = {key: key for key in keys}

    def find(key: str) -> str:
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    ngrams = {url: word_ngrams(texts[url]) for url in pages if url in texts}
    compared = [url for url in pages if url in ngrams]
    for index, first in enumerate(compared):
        for second in compared[index + 1 :]:
            root_first, root_second = find(key_of[first]), find(key_of[second])
            if root_first == root_second:
                continue
            if overlap(ngrams[first], ngrams[second]) >= threshold:
                parent[root_second] = root_first

    # Walking the pages in order lists each group at its first page.
    grouped: dict[str, list[str]] = {}
    for url in pages:
        grouped.setdefault(find(key_of[url]), []).append(url)
    return SourceGroups(groups=list(grouped.values()), without_near_duplicates=len(keys))
