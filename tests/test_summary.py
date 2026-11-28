"""Tests for the summary renderer."""

from factories import NOW, make_candidate
from opportunity_engine.config import ScoreWeights
from opportunity_engine.models import Candidate, CostLevel, Gate, RunMetadata, SolutionGap
from opportunity_engine.ranking import EvidenceRanker
from opportunity_engine.summary import LABELED_OUT_LISTED, render_card, render_summary

RUN = RunMetadata(
    run_id="20261116-120000",
    timestamp=NOW,
    config_hash="0123456789abcdef",
    models={"extraction": "fake-small"},
)
RANKER = EvidenceRanker(ScoreWeights(sources=0.4, cost=0.3, gap=0.3), 15, RUN)


def make_lead(cluster_id: str, level: CostLevel = CostLevel.QUANTIFIED) -> Candidate:
    return make_candidate(cluster_id, sources=1, level=level).model_copy(
        update={"rejected_by": [Gate.NOT_CHECKED, Gate.SOURCES], "statement": "Lead | one.\nMore."}
    )


def test_summary_lists_counts_ranking_cards_and_leads() -> None:
    first = make_candidate("cl001", sources=6, gap=SolutionGap.OPEN)
    second = make_candidate("cl002", sources=2).model_copy(update={"mixed": None})
    lead = make_lead("cl003")
    solved = make_candidate("cl004").model_copy(update={"rejected_by": [Gate.SOLUTION_GAP]})
    candidates = [first, second, lead, solved]
    cards = RANKER.rank(candidates)

    text = render_summary(cards, candidates, [lead], 7, RUN, "Widgets")

    assert text.startswith("# Opportunity Cards: Widgets\n")
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "Run `20261116-120000` at 2026-11-16T12:00:00+00:00, config `0123456789abcdef`." in text
    assert "- Clusters: 4" in text
    assert "- Passed the card gates: 2" in text
    assert "- Cards listed: 2" in text
    assert "- Single-source leads: 7" in text
    assert "| not_checked | 1 |" in text
    assert "| sources | 1 |" in text
    assert "| solution_gap | 1 |" in text
    assert "| cost |" not in text
    assert (
        "| 1 | `cl001` | Black widgets are not sortable (cl001) | 1.00 | 6 | quantified | open |"
        in text
    )
    assert text.index("### 1. Black widgets are not sortable (cl001) (`cl001`)") < text.index(
        "### 2. Black widgets are not sortable (cl002) (`cl002`)"
    )
    assert "Score 1.00: `0.40 * 1.00 (sources) + 0.30 * 1.00 (cost) + 0.30 * 1.00 (gap)`" in text
    assert "Cost signal (quantified): 120 EUR per tonne" in text
    assert '> "Sorters lose about 120 EUR per tonne of black widgets." (widgetnews.example)' in text
    assert "Existing solutions (gap: open):" in text
    assert "- [SortCo](<https://sortco.example>) (startup): Works only on rigid widgets." in text
    assert "To verify (named by the model, not found on a page): WidgetSort" in text
    assert "Independent sources (6), one excerpt each:" in text
    assert (
        "([widgetnews.example](<https://site5.example/cl001>), industry_press, 2025-03-01)" in text
    )
    assert text.count("Mixed cluster:") == 1
    assert "## Single-source leads (1 of 7)" in text
    assert "- `cl003` (quantified): Lead \\| one. More. Source: https://site0.example/cl003" in text


def test_summary_marks_several_pages_of_one_source_and_no_solutions() -> None:
    candidate = make_candidate("cl001", sources=2)
    merged = candidate.model_copy(
        update={
            "source_groups": [[item.url for item in candidate.evidence]],
            "independent_sources": 1,
            "counted_sources": 1,
            "existing_solutions": [],
            "unverified_solutions": [],
        }
    )
    (card,) = RANKER.rank([merged])
    text = render_summary([card], [merged], [], 0, RUN, "Widgets")
    assert "industry_press, 2025-03-01, 1 more page)" in text
    assert "- None found in the searched pages." in text
    assert "To verify" not in text
    assert "Single-source leads (" not in text
    assert "Not addressable" not in text
    assert "Too broad" not in text


def test_summary_lists_the_clusters_that_are_not_addressable() -> None:
    card = make_candidate("cl001")
    rejected = make_candidate("cl002").model_copy(
        update={
            "statement": "Makers lose margin | to cheap imports.",
            "addressable": False,
            "addressable_reason": "The cause is a\nmarket price.",
            "rejected_by": [Gate.NOT_ADDRESSABLE, Gate.NOT_CHECKED],
        }
    )
    unexplained = rejected.model_copy(update={"cluster_id": "cl003", "addressable_reason": None})
    candidates = [card, rejected, unexplained]

    text = render_summary(RANKER.rank(candidates), candidates, [], 0, RUN, "Widgets")

    assert "| not_addressable | 2 |" in text
    assert "## Not addressable by a venture (2)" in text
    assert (
        "- `cl002`: Makers lose margin \\| to cheap imports. Reason: The cause is a market price."
        in text
    )
    assert "- `cl003`: Makers lose margin \\| to cheap imports. Reason: no reason given" in text
    assert text.index("## Cards") < text.index("## Not addressable by a venture")


def test_summary_lists_the_clusters_that_are_not_specific_up_to_the_limit() -> None:
    card = make_candidate("cl001")
    broad = [
        make_candidate(f"cl{index:03d}").model_copy(
            update={
                "specific": False,
                "specific_reason": f"Reason {index}.",
                "rejected_by": [Gate.NOT_SPECIFIC, Gate.NOT_CHECKED],
            }
        )
        for index in range(2, 2 + LABELED_OUT_LISTED + 3)
    ]
    candidates = [card, *broad]

    text = render_summary(RANKER.rank(candidates), candidates, [], 0, RUN, "Widgets")

    assert f"## Too broad for a card ({LABELED_OUT_LISTED + 3})" in text
    assert "Reason: Reason 2." in text
    assert f"Reason: Reason {LABELED_OUT_LISTED + 1}." in text
    assert f"Reason: Reason {LABELED_OUT_LISTED + 2}." not in text
    assert f"The first {LABELED_OUT_LISTED} are listed." in text
    assert "Not addressable" not in text


def test_summary_without_cards() -> None:
    lead = make_lead("cl001", CostLevel.QUALITATIVE)
    text = render_summary([], [lead], [lead], 1, RUN, "Widgets")
    assert "No cluster passed the card gates." in text
    assert "## Ranking" not in text
    assert "## Cards" not in text
    assert "## Single-source leads (1 of 1)" in text


def test_summary_shows_counted_sources_and_merged_clusters() -> None:
    candidate = make_candidate("cl001", sources=6).model_copy(
        update={"counted_sources": 3, "related_clusters": ["cl004", "cl009"]}
    )
    (card,) = RANKER.rank([candidate])

    text = render_summary([card], [candidate], [], 0, RUN, "Widgets")

    assert "| 3 | quantified | partial |" in text
    assert (
        "Independent sources (6, 3 counted (the limit on academic papers applies)), "
        "one excerpt each:" in text
    )
    assert "Clusters with the same problem, merged into this card: `cl004`, `cl009`" in text


def test_summary_without_merged_clusters_has_no_such_line() -> None:
    candidate = make_candidate("cl001")
    (card,) = RANKER.rank([candidate])
    text = render_summary([card], [candidate], [], 0, RUN, "Widgets")
    assert "merged into this card" not in text
    assert "Independent sources (2), one excerpt each:" in text


def test_render_card_is_the_card_section_of_the_summary() -> None:
    candidates = [make_candidate("cl001", sources=6, gap=SolutionGap.OPEN)]
    cards = RANKER.rank(candidates)

    text = render_card(1, cards[0])

    assert text.startswith("### 1. Black widgets are not sortable (cl001) (`cl001`)\n")
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert text in render_summary(cards, candidates, [], 0, RUN, "Widgets")
