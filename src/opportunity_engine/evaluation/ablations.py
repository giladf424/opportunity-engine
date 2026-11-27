"""Ablations: the ranking of a run when one part of the pipeline is taken out.

Each ablation is computed from the run folder, with no search and no LLM call. It
applies the card gates and the ranking order again to the candidates of the run, with
one input changed, and compares the result with the same computation unchanged.
"""

from collections.abc import Callable, Mapping, Sequence

from opportunity_engine.config import ScoreWeights, Thresholds
from opportunity_engine.models import (
    Candidate,
    Cluster,
    EvidenceItem,
    Gate,
    PageRecord,
    SourceType,
    StrictModel,
    counts_as_evidence,
)
from opportunity_engine.ranking import COST_VALUE, GAP_VALUE, order_key, sources_value
from opportunity_engine.sources import counted_sources, group_sources
from opportunity_engine.stages.solutions import PageNote

NO_SOLUTIONS_CHECK = "no_solutions_check"
NO_NEAR_DUPLICATES = "no_near_duplicate_grouping"
NO_DEMOTIONS = "no_demotions"


class Ranked(StrictModel):
    """A candidate that passes the gates, with its score total and its source count."""

    cluster_id: str
    total: float
    sources: int


class GateChange(StrictModel):
    """A candidate whose failed gates differ between the baseline and the ablation."""

    cluster_id: str
    before: list[Gate]
    after: list[Gate]


class Ablation(StrictModel):
    """The result of one ablation.

    `baseline` and `ranking` hold the passing candidates in ranking order, cut at
    `max_cards`. `entered` and `left` compare their first `top_n` places, and
    `top_overlap` counts the candidates in both. `sources_changed` counts the
    candidates whose source count differs.
    """

    name: str
    top_n: int
    baseline: list[Ranked]
    ranking: list[Ranked]
    entered: list[str]
    left: list[str]
    top_overlap: int
    gate_changes: list[GateChange]
    sources_changed: int


def _gates(candidate: Candidate, sources: int, thresholds: Thresholds, use_gap: bool) -> list[Gate]:
    """Return the failed gates of a candidate with another source count.

    The sources gate is decided again from `sources`. Without `use_gap` the solution
    gap gate is dropped. The other gates stay as the run recorded them.
    """
    gates: list[Gate] = [gate for gate in candidate.rejected_by if gate is not Gate.SOURCES]
    if not use_gap:
        gates = [gate for gate in gates if gate is not Gate.SOLUTION_GAP]
    if sources < thresholds.min_independent_sources:
        gates.append(Gate.SOURCES)
    return sorted(gates, key=list(Gate).index)


def _rank(
    candidates: Sequence[Candidate],
    weights: ScoreWeights,
    thresholds: Thresholds,
    max_cards: int,
    sources_of: Callable[[Candidate], int],
    use_gap: bool,
) -> tuple[list[Ranked], dict[str, list[Gate]]]:
    """Return the passing candidates in ranking order, and the failed gates of each."""
    gates = {
        candidate.cluster_id: _gates(candidate, sources_of(candidate), thresholds, use_gap)
        for candidate in candidates
    }
    ranked: list[Ranked] = []
    for candidate in candidates:
        if gates[candidate.cluster_id]:
            continue
        sources = sources_of(candidate)
        total = (
            weights.sources * sources_value(sources)
            + weights.cost * COST_VALUE[candidate.cost_level]
        )
        if use_gap and candidate.solution_gap is not None:
            total += weights.gap * GAP_VALUE[candidate.solution_gap]
        ranked.append(Ranked(cluster_id=candidate.cluster_id, total=total, sources=sources))
    ranked.sort(key=lambda entry: order_key(entry.total, entry.sources, entry.cluster_id))
    return ranked[:max_cards], gates


def _ablation(
    name: str,
    candidates: Sequence[Candidate],
    weights: ScoreWeights,
    thresholds: Thresholds,
    max_cards: int,
    top_n: int,
    sources_of: Callable[[Candidate], int] = lambda candidate: candidate.counted_sources,
    use_gap: bool = True,
) -> Ablation:
    """Rank the candidates with and without the change, and compare the two."""
    baseline, gates_before = _rank(
        candidates,
        weights,
        thresholds,
        max_cards,
        lambda candidate: candidate.counted_sources,
        True,
    )
    ranking, gates_after = _rank(candidates, weights, thresholds, max_cards, sources_of, use_gap)
    top_before = [entry.cluster_id for entry in baseline[:top_n]]
    top_after = [entry.cluster_id for entry in ranking[:top_n]]
    return Ablation(
        name=name,
        top_n=top_n,
        baseline=baseline,
        ranking=ranking,
        entered=[cluster_id for cluster_id in top_after if cluster_id not in top_before],
        left=[cluster_id for cluster_id in top_before if cluster_id not in top_after],
        top_overlap=len(set(top_before) & set(top_after)),
        gate_changes=[
            GateChange(
                cluster_id=candidate.cluster_id,
                before=gates_before[candidate.cluster_id],
                after=gates_after[candidate.cluster_id],
            )
            for candidate in candidates
            if gates_before[candidate.cluster_id] != gates_after[candidate.cluster_id]
        ],
        sources_changed=sum(
            sources_of(candidate) != candidate.counted_sources for candidate in candidates
        ),
    )


def without_solutions_check(
    candidates: Sequence[Candidate],
    weights: ScoreWeights,
    thresholds: Thresholds,
    max_cards: int,
    top_n: int = 10,
) -> Ablation:
    """Rank without the result of the existing-solutions check.

    The solution gap gate is dropped and the gap component is left out of the score, so
    a solved candidate can rank. A candidate that was never checked stays out.
    """
    return _ablation(
        NO_SOLUTIONS_CHECK, candidates, weights, thresholds, max_cards, top_n, use_gap=False
    )


def without_near_duplicates(
    candidates: Sequence[Candidate],
    weights: ScoreWeights,
    thresholds: Thresholds,
    max_cards: int,
    top_n: int = 10,
) -> Ablation:
    """Rank with the source count before near-duplicate pages are merged.

    Without merging, every academic paper page is a source of its own, and the limit on
    counted papers still applies.
    """

    def sources_of(candidate: Candidate) -> int:
        papers = len(
            {
                item.url
                for item in candidate.evidence
                if item.source_type is SourceType.ACADEMIC_PAPER
            }
        )
        return counted_sources(
            candidate.sources_without_near_duplicates, papers, thresholds.max_paper_sources
        )

    return _ablation(
        NO_NEAR_DUPLICATES, candidates, weights, thresholds, max_cards, top_n, sources_of=sources_of
    )


def demoted_evidence(
    clusters: Sequence[Cluster],
    notes: Sequence[PageNote],
    pages: Mapping[str, PageRecord],
) -> dict[str, list[EvidenceItem]]:
    """Return, per cluster, the evidence that the demotions removed.

    A page was demoted when the type of its domain counts as evidence and the type that
    the LLM gave it does not. The removed evidence is the excerpts of such cluster
    members, and the problem and cost excerpts of such pass-2 page notes. `pages` maps
    a URL to its page record of either search pass, which holds the domain type. An
    item carries the domain type of its page.
    """
    removed: dict[str, list[EvidenceItem]] = {}

    def add(cluster_id: str, url: str, quotes: Sequence[str]) -> None:
        page = pages.get(url)
        if page is None or page.source_type is None or not counts_as_evidence(page.source_type):
            return
        for quote in quotes:
            removed.setdefault(cluster_id, []).append(
                EvidenceItem(
                    url=url,
                    domain=page.domain,
                    quote=quote,
                    published_date=page.published_date,
                    source_type=page.source_type,
                    retrieved_at=page.retrieved_at,
                )
            )

    for cluster in clusters:
        for member in cluster.members:
            if not counts_as_evidence(member.source_type):
                add(cluster.id, member.source_url, member.quotes)
    for note in notes:
        if counts_as_evidence(note.source_type):
            continue
        quotes = [*note.problem_quotes, *([note.cost_quote] if note.cost_quote else [])]
        add(note.cluster_id, note.url, quotes)
    return removed


def without_demotions(
    candidates: Sequence[Candidate],
    removed: Mapping[str, Sequence[EvidenceItem]],
    weights: ScoreWeights,
    thresholds: Thresholds,
    max_cards: int,
    top_n: int = 10,
) -> Ablation:
    """Rank with the evidence of the demoted pages counted again.

    `removed` comes from `demoted_evidence`. The source count of a candidate grows by
    the number of site groups that its removed pages add to its evidence pages. The
    added pages are not compared for near-duplicate text, because the run folder holds
    no page text, so the count is an upper bound. Every added group counts in
    full. The cost level of a candidate stays as the run
    set it.
    """

    def sources_of(candidate: Candidate) -> int:
        extra = removed.get(candidate.cluster_id, [])
        if not extra:
            return candidate.counted_sources
        with_extra = group_sources([*candidate.evidence, *extra], {}, 1.0)
        added = with_extra.without_near_duplicates - candidate.sources_without_near_duplicates
        return candidate.counted_sources + max(added, 0)

    return _ablation(
        NO_DEMOTIONS, candidates, weights, thresholds, max_cards, top_n, sources_of=sources_of
    )
