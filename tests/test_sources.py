"""Tests for the grouping of evidence pages into independent sources."""

import pytest

from factories import make_evidence
from opportunity_engine.models import EvidenceItem, SourceType
from opportunity_engine.sources import (
    NGRAM_WORDS,
    counted_sources,
    group_sources,
    overlap,
    word_ngrams,
)

ARTICLE = (
    "Recyclers across Europe say that black plastic packaging cannot be detected by the "
    "near infrared sorters used in most plants, so it ends up in landfill or incineration."
)
OTHER_ARTICLE = (
    "Injection molders report that finding skilled process technicians has become the "
    "main limit on growth, with open positions staying unfilled for many months."
)


def item(
    url: str, domain: str, source_type: SourceType = SourceType.INDUSTRY_PRESS
) -> EvidenceItem:
    return make_evidence(url=url, quote=f"Quote from {url}").model_copy(
        update={"domain": domain, "source_type": source_type}
    )


# N-grams and overlap


def test_word_ngrams_normalize_case_punctuation_and_nfkc() -> None:
    plain = word_ngrams("one two three four five six")
    assert plain == word_ngrams("ONE, two -- three! four; five. six?")
    assert plain == word_ngrams("ＯＮＥ two three four five six")
    assert plain == {
        ("one", "two", "three", "four", "five"),
        ("two", "three", "four", "five", "six"),
    }


def test_word_ngrams_of_short_text_is_empty() -> None:
    assert word_ngrams(" ".join(["word"] * (NGRAM_WORDS - 1))) == frozenset()
    assert word_ngrams("") == frozenset()


def test_overlap_uses_the_smaller_set() -> None:
    small = word_ngrams("a b c d e f")
    large = word_ngrams("a b c d e f g h i")
    assert overlap(small, large) == 1.0
    assert overlap(large, small) == 1.0
    half = word_ngrams("a b c d e x")
    assert overlap(word_ngrams("a b c d e f"), half) == pytest.approx(0.5)


def test_overlap_of_empty_sets_is_zero() -> None:
    assert overlap(frozenset(), word_ngrams("a b c d e f")) == 0.0
    assert overlap(word_ngrams("a b c d e f"), frozenset()) == 0.0
    assert overlap(frozenset(), frozenset()) == 0.0


# Grouping


def test_no_items_give_no_groups() -> None:
    result = group_sources([], {}, 0.6)
    assert (result.groups, result.without_near_duplicates) == ([], 0)


def test_pages_of_one_site_and_its_subdomains_are_one_group() -> None:
    items = [
        item("https://www.news.example.com/a", "www.news.example.com"),
        item("https://prod.example.com/b", "prod.example.com"),
        item("https://www.news.example.com/a", "www.news.example.com"),
        item("https://bpf.co.uk/c", "bpf.co.uk"),
    ]
    result = group_sources(items, {}, 0.6)
    assert result.groups == [
        ["https://www.news.example.com/a", "https://prod.example.com/b"],
        ["https://bpf.co.uk/c"],
    ]
    assert result.without_near_duplicates == 2


def test_academic_papers_on_one_domain_count_separately() -> None:
    items = [
        item("https://doi.org/10.1/a", "doi.org", SourceType.ACADEMIC_PAPER),
        item("https://doi.org/10.1/b", "doi.org", SourceType.ACADEMIC_PAPER),
    ]
    result = group_sources(items, {}, 0.6)
    assert result.groups == [["https://doi.org/10.1/a"], ["https://doi.org/10.1/b"]]
    assert result.without_near_duplicates == 2


def test_academic_paper_and_press_page_on_one_site_are_separate() -> None:
    items = [
        item("https://journal.example.org/news", "journal.example.org"),
        item("https://journal.example.org/paper", "journal.example.org", SourceType.ACADEMIC_PAPER),
        item("https://journal.example.org/more", "journal.example.org"),
    ]
    result = group_sources(items, {}, 0.6)
    assert result.groups == [
        ["https://journal.example.org/news", "https://journal.example.org/more"],
        ["https://journal.example.org/paper"],
    ]


def test_near_duplicate_pages_on_two_sites_are_merged() -> None:
    items = [
        item("https://one.example/a", "one.example"),
        item("https://two.example/b", "two.example"),
    ]
    texts = {"https://one.example/a": ARTICLE, "https://two.example/b": ARTICLE + " Read more."}
    result = group_sources(items, texts, 0.6)
    assert result.groups == [["https://one.example/a", "https://two.example/b"]]
    assert result.without_near_duplicates == 2


def test_merge_is_transitive() -> None:
    words = ARTICLE.split()
    first = " ".join(words[:20])
    middle = " ".join(words[:28])
    last = " ".join(words[8:28])
    items = [
        item("https://one.example/a", "one.example"),
        item("https://two.example/b", "two.example"),
        item("https://three.example/c", "three.example"),
    ]
    texts = {
        "https://one.example/a": first,
        "https://two.example/b": middle,
        "https://three.example/c": last,
    }
    assert overlap(word_ngrams(first), word_ngrams(last)) < 0.6
    result = group_sources(items, texts, 0.6)
    assert result.groups == [
        ["https://one.example/a", "https://two.example/b", "https://three.example/c"]
    ]


def test_pages_below_the_threshold_are_not_merged() -> None:
    items = [
        item("https://one.example/a", "one.example"),
        item("https://two.example/b", "two.example"),
    ]
    texts = {"https://one.example/a": ARTICLE, "https://two.example/b": OTHER_ARTICLE}
    result = group_sources(items, texts, 0.6)
    assert len(result.groups) == 2


def test_page_without_text_is_not_compared() -> None:
    items = [
        item("https://one.example/a", "one.example"),
        item("https://two.example/b", "two.example"),
        item("https://three.example/c", "three.example"),
    ]
    texts = {"https://one.example/a": ARTICLE, "https://three.example/c": ARTICLE}
    result = group_sources(items, texts, 0.6)
    assert result.groups == [
        ["https://one.example/a", "https://three.example/c"],
        ["https://two.example/b"],
    ]


def test_groups_follow_first_page_and_urls_keep_page_order() -> None:
    items = [
        item("https://b.example/1", "b.example"),
        item("https://a.example/1", "a.example"),
        item("https://c.example/1", "c.example"),
        item("https://a.example/2", "a.example"),
    ]
    texts = {"https://c.example/1": ARTICLE, "https://b.example/1": ARTICLE}
    result = group_sources(items, texts, 0.6)
    assert result.groups == [
        ["https://b.example/1", "https://c.example/1"],
        ["https://a.example/1", "https://a.example/2"],
    ]
    assert result.without_near_duplicates == 3


# Paper groups and counted sources


def test_counted_sources_limits_the_papers() -> None:
    assert counted_sources(7, 5, 2) == 4
    assert counted_sources(7, 1, 2) == 7
    assert counted_sources(3, 3, 0) == 0
    assert counted_sources(4, 0, 2) == 4


def test_paper_groups_count_groups_that_hold_only_papers() -> None:
    paper = SourceType.ACADEMIC_PAPER
    items = [
        item("https://doi.org/10.1/a", "doi.org", paper),
        item("https://doi.org/10.1/b", "doi.org", paper),
        item("https://doi.org/10.1/c", "doi.org", paper),
        item("https://widgetnews.example/a", "widgetnews.example"),
    ]

    sources = group_sources(items, {}, 0.6)

    assert len(sources.groups) == 4
    assert sources.paper_groups == 3
    assert sources.counted(2) == 3
    assert sources.counted(5) == 4


def test_paper_merged_with_a_press_page_is_not_a_paper_group() -> None:
    items = [
        item("https://doi.org/10.1/a", "doi.org", SourceType.ACADEMIC_PAPER),
        item("https://widgetnews.example/a", "widgetnews.example"),
    ]
    texts = {entry.url: ARTICLE for entry in items}

    sources = group_sources(items, texts, 0.6)

    assert len(sources.groups) == 1
    assert sources.paper_groups == 0
    assert sources.counted(0) == 1
