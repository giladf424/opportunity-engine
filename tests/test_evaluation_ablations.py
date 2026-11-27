from evaluation_fakes import cluster, page, pain
from factories import NOW, make_candidate, make_evidence
from opportunity_engine.config import ScoreWeights, Thresholds
from opportunity_engine.evaluation.ablations import (
    demoted_evidence,
    without_demotions,
    without_near_duplicates,
    without_solutions_check,
)
from opportunity_engine.models import (
    Candidate,
    CostLevel,
    Gate,
    QueryPurpose,
    SolutionGap,
    SourceType,
)
from opportunity_engine.stages.solutions import PageNote

WEIGHTS = ScoreWeights(sources=0.4, cost=0.3, gap=0.3)
THRESHOLDS = Thresholds.model_validate(
    {
        "cluster_distance": 0.17,
        "cluster_linkage": "average",
        "near_duplicate_overlap": 0.6,
        "min_independent_sources": 2,
        "max_paper_sources": 2,
    }
)


def solved(cluster_id: str, sources: int) -> Candidate:
    candidate = make_candidate(cluster_id, sources=sources, gap=SolutionGap.SOLVED)
    candidate.rejected_by = [Gate.SOLUTION_GAP]
    return candidate


def single(cluster_id: str, unmerged: int = 1) -> Candidate:
    candidate = make_candidate(cluster_id, sources=1)
    candidate.sources_without_near_duplicates = unmerged
    candidate.rejected_by = [Gate.SOURCES]
    return candidate


def test_baseline_is_the_order_of_the_ranker() -> None:
    candidates = [
        make_candidate("cl003", sources=2),
        make_candidate("cl001", sources=2, gap=SolutionGap.OPEN),
        make_candidate("cl002", sources=2),
    ]

    result = without_near_duplicates(candidates, WEIGHTS, THRESHOLDS, max_cards=2)

    assert [entry.cluster_id for entry in result.baseline] == ["cl001", "cl002"]
    assert result.baseline == result.ranking
    assert (result.entered, result.left, result.top_overlap) == ([], [], 2)
    assert result.baseline[0].total == 0.4 * 0.4 + 0.3 * 1.0 + 0.3 * 1.0


def test_without_solutions_check_lets_solved_candidates_rank() -> None:
    unchecked = make_candidate("cl004", sources=5)
    unchecked.rejected_by = [Gate.NOT_CHECKED]
    candidates = [
        make_candidate("cl001", sources=2, gap=SolutionGap.OPEN),
        make_candidate("cl002", sources=3),
        solved("cl003", sources=5),
        unchecked,
    ]

    result = without_solutions_check(candidates, WEIGHTS, THRESHOLDS, max_cards=15, top_n=2)

    assert result.name == "no_solutions_check"
    assert [entry.cluster_id for entry in result.baseline] == ["cl001", "cl002"]
    assert [entry.cluster_id for entry in result.ranking] == ["cl003", "cl002", "cl001"]
    assert result.ranking[0].total == 0.4 * 1.0 + 0.3 * 1.0
    assert (result.entered, result.left, result.top_overlap) == (["cl003"], ["cl001"], 1)
    assert [change.cluster_id for change in result.gate_changes] == ["cl003"]
    assert (result.gate_changes[0].before, result.gate_changes[0].after) == (
        [Gate.SOLUTION_GAP],
        [],
    )


def test_without_near_duplicates_uses_the_unmerged_count() -> None:
    candidates = [make_candidate("cl001", sources=2), single("cl002", unmerged=3)]

    result = without_near_duplicates(candidates, WEIGHTS, THRESHOLDS, max_cards=15)

    assert [entry.cluster_id for entry in result.ranking] == ["cl002", "cl001"]
    assert result.ranking[0].sources == 3
    assert result.entered == ["cl002"]
    assert result.sources_changed == 1
    assert (result.gate_changes[0].before, result.gate_changes[0].after) == ([Gate.SOURCES], [])


def note(cluster_id: str, url: str, source_type: SourceType) -> PageNote:
    return PageNote(
        cluster_id=cluster_id,
        url=url,
        domain=url.split("/")[2],
        title="t",
        published_date=None,
        retrieved_at=NOW,
        source_type=source_type,
        purposes=[QueryPurpose.SOLUTIONS],
        problem_quotes=["The problem is stated here."],
        cost_level=CostLevel.QUALITATIVE,
        cost_text="lost sales",
        cost_quote="Sales are lost.",
        solutions=[],
    )


def test_demoted_evidence_holds_only_pages_whose_domain_type_is_evidence() -> None:
    demoted = "https://widgetnews.example/product"
    unknown = "https://vendor.example/product"
    press = "https://widgetnews.example/staff"
    pass2 = "https://widgets.example.org/case-study"
    clusters = [
        cluster(
            "cl001",
            pain("Kept.", press),
            pain("Demoted.", demoted, SourceType.VENDOR_MARKETING),
            pain("Vendor.", unknown, SourceType.VENDOR_MARKETING),
        )
    ]
    pages = {
        press: page(press, "q", source_type=SourceType.INDUSTRY_PRESS),
        demoted: page(demoted, "q", source_type=SourceType.INDUSTRY_PRESS),
        unknown: page(unknown, "q"),
        pass2: page(pass2, "q", source_type=SourceType.TRADE_ASSOCIATION),
    }
    notes = [
        note("cl002", pass2, SourceType.VENDOR_MARKETING),
        note("cl002", press, SourceType.INDUSTRY_PRESS),
    ]

    removed = demoted_evidence(clusters, notes, pages)

    assert [(item.url, item.source_type) for item in removed["cl001"]] == [
        (demoted, SourceType.INDUSTRY_PRESS)
    ]
    assert [item.quote for item in removed["cl002"]] == [
        "The problem is stated here.",
        "Sales are lost.",
    ]
    assert {item.url for item in removed["cl002"]} == {pass2}


def test_without_demotions_adds_a_source_only_for_a_new_site() -> None:
    same_site = make_evidence(url="https://site0.example/other-page")
    same_site.domain = "site0.example"
    new_site = make_evidence(url="https://newsite.example/page")
    new_site.domain = "newsite.example"
    first, second = single("cl001"), single("cl002")
    for candidate in (first, second):
        candidate.evidence[0].domain = "site0.example"

    result = without_demotions(
        [first, second],
        {"cl001": [same_site], "cl002": [new_site, new_site]},
        WEIGHTS,
        THRESHOLDS,
        max_cards=15,
    )

    assert result.name == "no_demotions"
    assert result.baseline == []
    assert [(entry.cluster_id, entry.sources) for entry in result.ranking] == [("cl002", 2)]
    assert result.sources_changed == 1


def test_without_near_duplicates_still_limits_the_papers() -> None:
    candidate = make_candidate("cl001", sources=2)
    papers = [
        make_evidence(url=f"https://doi.org/10.1/{index}").model_copy(
            update={"source_type": SourceType.ACADEMIC_PAPER}
        )
        for index in range(4)
    ]
    candidate.evidence = [*candidate.evidence, *papers]
    candidate.sources_without_near_duplicates = 6

    result = without_near_duplicates([candidate], WEIGHTS, THRESHOLDS, max_cards=15)

    assert result.ranking[0].sources == 4
    assert result.baseline[0].sources == 2
