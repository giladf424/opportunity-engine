"""The evaluation of a run, computed from its run folder.

`propose` writes the files that a person fills in: the proposed ground-truth matches,
the review of the top cards and, for a set of runs, the proposed card pairs. `evaluate`
reads them back and returns the report.
"""

from collections.abc import Sequence

from opportunity_engine.cache import DiskCache
from opportunity_engine.evaluation.ablations import (
    Ablation,
    demoted_evidence,
    without_demotions,
    without_near_duplicates,
    without_solutions_check,
)
from opportunity_engine.evaluation.consistency import (
    ConsistencyFile,
    ConsistencyReport,
    carry_pair_labels,
    consistency,
    propose_pairs,
)
from opportunity_engine.evaluation.ground_truth import GroundTruth
from opportunity_engine.evaluation.matching import (
    MatchFile,
    blind_urls,
    carry_labels,
    propose_matches,
)
from opportunity_engine.evaluation.quotes import QuoteCheck, check_quotes
from opportunity_engine.evaluation.recall import RecallReport, recall
from opportunity_engine.evaluation.review import (
    PrecisionReport,
    ReviewFile,
    carry_answers,
    precision,
    review_template,
)
from opportunity_engine.models import (
    Candidate,
    Cluster,
    PageRecord,
    SearchQuery,
    StrictModel,
)
from opportunity_engine.providers.base import CacheMissError, EmbeddingProvider
from opportunity_engine.providers.cached import CachedSearchProvider
from opportunity_engine.runstore import (
    CANDIDATES_FILE,
    CLUSTERS_FILE,
    CONSISTENCY_FILE,
    MATCHES_FILE,
    NOTES_FILE,
    PAGES_FILE,
    PASS2_PAGES_FILE,
    PASS2_QUERIES_FILE,
    QUERIES_FILE,
    REVIEW_FILE,
    RunStore,
)
from opportunity_engine.stages.solutions import PageNote


class StageCost(StrictModel):
    """The cost and the wall time of one stage of the run."""

    cost_usd: float
    wall_seconds: float


class EvaluationReport(StrictModel):
    """The evaluation of one run.

    A part is None when its input file is not in the run folder: `recall` needs the
    match file, `precision` the review file, `consistency` the pair file, and `quotes`
    the page texts of the search cache.
    """

    run_id: str
    cards: int
    cost_usd: float
    wall_seconds: float
    stages: dict[str, StageCost]
    recall: RecallReport | None = None
    precision: PrecisionReport | None = None
    consistency: ConsistencyReport | None = None
    ablations: list[Ablation]
    quotes: QuoteCheck | None = None


def propose(
    store: RunStore,
    ground_truth: GroundTruth,
    embedder: EmbeddingProvider,
    labels_from: RunStore | None = None,
    compare: Sequence[RunStore] = (),
) -> None:
    """Write the match file and the review file of a run, and with `compare` the pair
    file of the run and the compared runs.

    Labels and answers that are already in the run folder are kept. `labels_from` is
    another run whose match labels are carried over first, for the statements and cards
    that both runs hold.
    """
    _, sector = store.read_config()
    clusters = store.read_jsonl(CLUSTERS_FILE, Cluster)
    cards = store.read_cards() if store.has("cards.json") else []
    pages = store.read_jsonl(PAGES_FILE, PageRecord)

    matches = propose_matches(
        store.run_id, ground_truth, clusters, cards, blind_urls(pages, sector), embedder
    )
    for earlier in (labels_from, store):
        if earlier is not None and earlier.has(MATCHES_FILE):
            matches = carry_labels(matches, earlier.read_yaml(MATCHES_FILE, MatchFile))
    store.write_yaml(MATCHES_FILE, matches)

    review = review_template(store.run_id, cards)
    if store.has(REVIEW_FILE):
        review = carry_answers(review, store.read_yaml(REVIEW_FILE, ReviewFile))
    store.write_yaml(REVIEW_FILE, review)

    if compare:
        runs = {run.run_id: run.read_cards() for run in (store, *compare)}
        pairs = propose_pairs(runs, embedder)
        if store.has(CONSISTENCY_FILE):
            pairs = carry_pair_labels(pairs, store.read_yaml(CONSISTENCY_FILE, ConsistencyFile))
        store.write_yaml(CONSISTENCY_FILE, pairs)


def page_texts(store: RunStore, cache: DiskCache) -> dict[str, str] | None:
    """Return the text of the pages of both search passes, read from the search cache.

    Returns None when a query of the run is not in the cache.
    """
    config, _ = store.read_config()
    replay = CachedSearchProvider(None, cache, config.search.provider)
    queries = store.read_jsonl(QUERIES_FILE, SearchQuery)
    if store.has(PASS2_QUERIES_FILE):
        queries += store.read_jsonl(PASS2_QUERIES_FILE, SearchQuery)
    texts: dict[str, str] = {}
    for query in queries:
        try:
            results, _ = replay.search(query)
        except CacheMissError:
            return None
        for result in results:
            texts.setdefault(result.url, result.text)
    return texts


def _ablations(store: RunStore) -> list[Ablation]:
    """Return the three ablations of a run."""
    config, _ = store.read_config()
    candidates = store.read_jsonl(CANDIDATES_FILE, Candidate)
    clusters = store.read_jsonl(CLUSTERS_FILE, Cluster)
    records: dict[str, PageRecord] = {}
    for name in (PAGES_FILE, PASS2_PAGES_FILE):
        for record in store.read_jsonl(name, PageRecord):
            records.setdefault(record.url, record)
    removed = demoted_evidence(clusters, store.read_jsonl(NOTES_FILE, PageNote), records)
    shared = (config.weights, config.thresholds, config.limits.max_cards)
    return [
        without_solutions_check(candidates, *shared),
        without_near_duplicates(candidates, *shared),
        without_demotions(candidates, removed, *shared),
    ]


def evaluate(store: RunStore, compare: Sequence[RunStore] = ()) -> EvaluationReport:
    """Return the evaluation of a finished run.

    `compare` holds the other runs named in the pair file of the run. The
    consistency part is left out when one of them is missing from the list. The quote
    check reads the search cache of the run config.
    """
    config, _ = store.read_config()
    cards = store.read_cards()
    usage = store.read_usage()
    report = EvaluationReport(
        run_id=store.run_id,
        cards=len(cards),
        cost_usd=usage.total.usage.cost_usd,
        wall_seconds=usage.total.wall_seconds,
        stages={
            name: StageCost(cost_usd=stage.usage.cost_usd, wall_seconds=stage.wall_seconds)
            for name, stage in usage.stages.items()
        },
        ablations=_ablations(store),
    )
    if store.has(MATCHES_FILE):
        report.recall = recall(
            store.read_yaml(MATCHES_FILE, MatchFile),
            store.read_jsonl(CLUSTERS_FILE, Cluster),
            store.read_jsonl(CANDIDATES_FILE, Candidate),
            cards,
        )
    if store.has(REVIEW_FILE):
        report.precision = precision(store.read_yaml(REVIEW_FILE, ReviewFile))
    if store.has(CONSISTENCY_FILE):
        pairs = store.read_yaml(CONSISTENCY_FILE, ConsistencyFile)
        others = {run.run_id: run.read_cards() for run in compare}
        runs = {store.run_id: cards, **others}
        if all(run_id in runs for run_id in pairs.runs):
            report.consistency = consistency(pairs, runs)
    texts = page_texts(store, DiskCache(config.cache_dir))
    if texts is not None:
        report.quotes = check_quotes(cards, texts)
    return report


def _percent(part: int, whole: int) -> str:
    """Return "part of whole (percent)", without a percent for an empty whole."""
    return f"{part} of {whole} ({part / whole:.0%})" if whole else f"{part} of {whole}"


def render_evaluation(report: EvaluationReport) -> str:
    """Return the evaluation report as Markdown."""
    lines = [
        f"# Evaluation of run {report.run_id}",
        "",
        f"- Cards: {report.cards}",
        f"- Cost: ${report.cost_usd:.2f}",
        f"- Wall time: {report.wall_seconds:.0f} s",
        "",
        "| Stage | Cost | Wall time |",
        "| --- | --- | --- |",
        *(
            f"| {name} | ${stage.cost_usd:.3f} | {stage.wall_seconds:.0f} s |"
            for name, stage in report.stages.items()
        ),
        "",
        "## Recall",
        "",
    ]
    found = report.recall
    if found is None:
        lines.append("No match file.")
    else:
        lines += [
            f"- Found among the clusters: {_percent(found.found, found.items)}",
            f"- Found on pages of the stage query texts (blind): "
            f"{_percent(found.found_blind, found.items)}",
            f"- Found among the cards: {_percent(found.in_cards, found.items)}",
            f"- Proposals not reviewed yet: {found.unreviewed}"
            + (" (the counts are provisional)" if found.unreviewed else ""),
            "",
            "| Item | Statements | Blind | Clusters (members of size) | Checked | Card ranks |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for item in found.per_item:
            clusters = ", ".join(
                f"{hit.cluster_id} ({hit.confirmed_members} of {hit.size})" for hit in item.clusters
            )
            ranks = ", ".join(str(rank) for rank in item.card_ranks)
            lines.append(
                f"| {item.item_id} {item.title} | {item.statements} | {item.blind_statements} "
                f"| {clusters or '-'} | {sum(hit.checked for hit in item.clusters)} "
                f"| {ranks or '-'} |"
            )
    lines += ["", "## Precision review", ""]
    if report.precision is None:
        lines.append("No review file.")
    else:
        review = report.precision
        lines += [
            f"- Cards reviewed: {review.reviewed} of {review.cards}",
            f"- Passed all four questions: {_percent(review.passed, review.reviewed)}",
            *(f"- Yes on `{question}`: {count}" for question, count in review.yes.items()),
            f"- Worth an industry interview: "
            f"{_percent(review.worth_interview, review.worth_interview_answered)}",
        ]
    lines += ["", "## Consistency", ""]
    if report.consistency is None:
        lines.append("No pair file, or a compared run was not given.")
    else:
        stable = report.consistency
        lines += [
            f"- Average overlap of the top {stable.top_n}: {stable.average_overlap:.0%}",
            f"- Pairs not reviewed yet: {stable.unreviewed}"
            + (" (the values are provisional)" if stable.unreviewed else ""),
            *(
                f"- {pair.run_a} and {pair.run_b}: {_percent(pair.shared, pair.size)}"
                for pair in stable.per_pair
            ),
        ]
    lines += ["", "## Ablations", ""]
    for ablation in report.ablations:
        lines += [
            f"### {ablation.name}",
            "",
            f"- Candidates that pass the gates: {len(ablation.ranking)} "
            f"(baseline {len(ablation.baseline)}, both cut at the card limit)",
            f"- Shared in the top {ablation.top_n}: {ablation.top_overlap}",
            f"- Entered the top {ablation.top_n}: {', '.join(ablation.entered) or 'none'}",
            f"- Left the top {ablation.top_n}: {', '.join(ablation.left) or 'none'}",
            f"- Candidates with another source count: {ablation.sources_changed}",
            f"- Candidates with other failed gates: {len(ablation.gate_changes)}",
            f"- Order: {', '.join(entry.cluster_id for entry in ablation.ranking) or 'none'}",
            "",
        ]
    lines += ["## Quote check", ""]
    if report.quotes is None:
        lines.append("Not run: a query of the run is not in the search cache.")
    else:
        quotes = report.quotes
        lines += [
            f"- Quotes found on their page: {_percent(quotes.found, quotes.quotes)}",
            f"- Quotes with no page text: {quotes.no_text}",
            *(
                f"- Missing: card {miss.card_id}, evidence {miss.evidence_id}, {miss.url}"
                for miss in quotes.missing
            ),
        ]
    return "\n".join(lines) + "\n"
