"""Query generation: the discovery queries of search pass 1, built from the sector
config, and the follow-up queries of search pass 2, written by an LLM per cluster."""

from concurrent.futures import ThreadPoolExecutor

from opportunity_engine.config import RunConfig, SectorConfig, template_has_stage
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import (
    Cluster,
    CostLevel,
    QueryPurpose,
    SearchPass,
    SearchQuery,
    StrictModel,
)
from opportunity_engine.prompts import load_prompt
from opportunity_engine.providers.base import LLMError, LLMProvider
from opportunity_engine.stages.cluster import evidence_sites


def discovery_query_texts(sector: SectorConfig) -> list[str]:
    """Return the query texts of a sector, without duplicates, in config order.

    A template with the `{stage}` placeholder gives one text per value-chain stage. A
    template without it gives one text as written.
    """
    texts: list[str] = []
    for template in sector.query_templates:
        if template_has_stage(template):
            texts.extend(template.format(stage=stage) for stage in sector.value_chain_stages)
        else:
            texts.append(template)
    return list(dict.fromkeys(texts))


def build_discovery_queries(sector: SectorConfig, run: RunConfig) -> list[SearchQuery]:
    """Return the discovery queries of each text: one on the open web, then one per seed
    group, restricted to the domains of the group."""
    queries: list[SearchQuery] = []
    for text in discovery_query_texts(sector):
        for domains in ([], *(list(group) for group in sector.seed_groups.values())):
            queries.append(
                SearchQuery(
                    text=text,
                    include_domains=domains,
                    start_published_date=run.limits.discovery_start_date,
                    num_results=run.limits.results_per_query,
                    search_pass=SearchPass.DISCOVERY,
                )
            )
    return queries


STAGE_FOLLOWUP = "pass2_queries"
SOLUTIONS_QUERIES = 2


class FollowupAnswer(StrictModel):
    """The LLM answer for one cluster: the query texts of search pass 2."""

    solutions_queries: list[str]
    cost_query: str | None
    corroboration_query: str | None


class FailedQueryCall(StrictModel):
    """A query-writing call that gave no usable solutions query. The cluster gets no pass 2."""

    cluster_id: str
    error: str


class FollowupOutcome(StrictModel):
    """The follow-up queries of search pass 2, and the calls that gave none."""

    queries: list[SearchQuery]
    failed: list[FailedQueryCall]


def wants_cost_query(cluster: Cluster) -> bool:
    """Return True when a cluster has no quantified cost, so pass 2 looks for one."""
    return cluster.cost_level is not CostLevel.QUANTIFIED


def wants_corroboration(cluster: Cluster, run: RunConfig) -> bool:
    """Return True when the corroboration switch is on and the cluster has fewer
    evidence sites than `min_independent_sources`."""
    return (
        run.search.corroboration
        and len(evidence_sites(cluster.members)) < run.thresholds.min_independent_sources
    )


def followup_system_prompt(sector: SectorConfig) -> str:
    """Return the system prompt of the query-writing call, filled with the sector name."""
    return load_prompt("pass2_queries").format(sector_name=sector.name)


def pain_point_lines(cluster: Cluster) -> list[str]:
    """Return the `<pain_point>` block of a cluster, one line per item.

    A missing actor, process or cost is written as "not stated".
    """
    return [
        "<pain_point>",
        f"statement: {cluster.statement}",
        f"actor: {cluster.actor or 'not stated'}",
        f"process: {cluster.process or 'not stated'}",
        f"cost: {cluster.cost or 'not stated'}",
        "</pain_point>",
    ]


def followup_user_message(cluster: Cluster, cost: bool, corroboration: bool) -> str:
    """Return the user message with the pain point of a cluster and the queries wanted.

    The solutions queries are always wanted, and the message says so.
    """
    return "\n".join(
        [
            *pain_point_lines(cluster),
            "<wanted>",
            f"solutions_queries: yes, {SOLUTIONS_QUERIES}",
            f"cost_query: {'yes' if cost else 'no'}",
            f"corroboration_query: {'yes' if corroboration else 'no'}",
            "</wanted>",
        ]
    )


def _clean(value: str | None) -> str | None:
    """Return the stripped value, or None for a missing or blank value."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def write_followup_queries(
    clusters: list[Cluster],
    sector: SectorConfig,
    run: RunConfig,
    llm: LLMProvider,
    tracker: UsageTracker,
) -> FollowupOutcome:
    """Write the search pass 2 queries for the clusters selected for pass 2.

    Each cluster gets one LLM call, in a thread pool, and the cluster order is kept. The
    answer gives at most `SOLUTIONS_QUERIES` solutions queries, after blanks and
    duplicates are dropped, plus a cost query when the cluster
    has no quantified cost and a corroboration query when `wants_corroboration` holds.
    A text that was not asked for is ignored. A call that raises LLMError, or gives no
    solutions query, is recorded in `failed`, and the cluster gets no query. Solutions
    queries have no date filter; cost and corroboration queries start at
    `discovery_start_date`. The queries are ordered by cluster, then solutions, cost and
    corroboration.
    """
    stage_llm = run.llm.pass2_queries
    system = followup_system_prompt(sector)

    def query(cluster: Cluster, text: str, purpose: QueryPurpose) -> SearchQuery:
        start = None if purpose is QueryPurpose.SOLUTIONS else run.limits.discovery_start_date
        return SearchQuery(
            text=text,
            include_domains=[],
            start_published_date=start,
            num_results=run.limits.results_per_query,
            search_pass=SearchPass.FOLLOWUP,
            cluster_id=cluster.id,
            purpose=purpose,
        )

    def write_one(cluster: Cluster) -> list[SearchQuery] | FailedQueryCall:
        cost = wants_cost_query(cluster)
        corroboration = wants_corroboration(cluster, run)
        try:
            answer, usage = llm.complete(
                system,
                followup_user_message(cluster, cost, corroboration),
                FollowupAnswer,
                stage_llm.model,
                stage_llm.effort,
            )
        except LLMError as error:
            tracker.add(STAGE_FOLLOWUP, error.usage)
            return FailedQueryCall(cluster_id=cluster.id, error=str(error))
        tracker.add(STAGE_FOLLOWUP, usage)
        texts = [text for text in map(_clean, answer.solutions_queries) if text is not None]
        solutions = list(dict.fromkeys(texts))[:SOLUTIONS_QUERIES]
        if not solutions:
            return FailedQueryCall(cluster_id=cluster.id, error="no solutions query")
        queries = [query(cluster, text, QueryPurpose.SOLUTIONS) for text in solutions]
        cost_text = _clean(answer.cost_query)
        if cost and cost_text is not None:
            queries.append(query(cluster, cost_text, QueryPurpose.COST))
        corroboration_text = _clean(answer.corroboration_query)
        if corroboration and corroboration_text is not None:
            queries.append(query(cluster, corroboration_text, QueryPurpose.CORROBORATION))
        return queries

    with tracker.stage(STAGE_FOLLOWUP), ThreadPoolExecutor(max_workers=run.limits.workers) as pool:
        results = list(pool.map(write_one, clusters))

    queries: list[SearchQuery] = []
    failed: list[FailedQueryCall] = []
    for result in results:
        if isinstance(result, FailedQueryCall):
            failed.append(result)
        else:
            queries.extend(result)
    return FollowupOutcome(queries=queries, failed=failed)
