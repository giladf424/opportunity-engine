"""Search stage: runs queries through a search provider and collects the pages."""

from concurrent.futures import ThreadPoolExecutor

from opportunity_engine.config import SectorConfig
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import PageRecord, SearchQuery, SearchResult, StrictModel
from opportunity_engine.providers.base import SearchError, SearchProvider


class QueryHits(StrictModel):
    """The pages that one query returned, after short pages were dropped."""

    query: SearchQuery
    results: list[SearchResult]


class FailedQuery(StrictModel):
    """A query whose search request failed, with the error message."""

    query: SearchQuery
    error: str


class SearchOutcome(StrictModel):
    """Result of running a list of queries.

    `hits` has one entry per successful query, in the order of the queries.
    `dropped_short` counts the results that were dropped for being too short.
    """

    hits: list[QueryHits]
    failed: list[FailedQuery]
    dropped_short: int

    def pages(self) -> list[SearchResult]:
        """Return each page once, by URL, in the order the pages first appeared."""
        unique: dict[str, SearchResult] = {}
        for hit in self.hits:
            for result in hit.results:
                unique.setdefault(result.url, result)
        return list(unique.values())

    def pages_by_cluster(self) -> dict[str, list[SearchResult]]:
        """Return the pages of the pass-2 queries per cluster id, each page once."""
        by_cluster: dict[str, dict[str, SearchResult]] = {}
        for hit in self.hits:
            if hit.query.cluster_id is None:
                continue
            pages = by_cluster.setdefault(hit.query.cluster_id, {})
            for result in hit.results:
                pages.setdefault(result.url, result)
        return {cluster_id: list(pages.values()) for cluster_id, pages in by_cluster.items()}

    def records(self, sector: SectorConfig) -> list[PageRecord]:
        """Return one record per page for the run folder, without the page text."""
        records: dict[str, PageRecord] = {}
        for hit in self.hits:
            for result in hit.results:
                record = records.get(result.url)
                if record is None:
                    record = PageRecord(
                        url=result.url,
                        domain=result.domain,
                        title=result.title,
                        published_date=result.published_date,
                        retrieved_at=result.retrieved_at,
                        text_chars=len(result.text),
                        source_type=sector.source_type_for(result.domain),
                        query_texts=[hit.query.text],
                    )
                    records[result.url] = record
                elif hit.query.text not in record.query_texts:
                    record.query_texts.append(hit.query.text)
                cluster_id = hit.query.cluster_id
                if cluster_id is not None and cluster_id not in record.cluster_ids:
                    record.cluster_ids.append(cluster_id)
        return list(records.values())


def run_searches(
    queries: list[SearchQuery],
    provider: SearchProvider,
    tracker: UsageTracker,
    stage: str,
    workers: int,
    min_page_chars: int,
) -> SearchOutcome:
    """Run the queries in a thread pool and record their usage under `stage`.

    A query that fails is recorded and skipped. When every query fails, SearchError is
    raised. Results with less than `min_page_chars` characters of text are dropped.
    """

    def run_one(query: SearchQuery) -> QueryHits | FailedQuery:
        try:
            results, usage = provider.search(query)
        except SearchError as error:
            return FailedQuery(query=query, error=str(error))
        tracker.add(stage, usage)
        return QueryHits(query=query, results=results)

    with tracker.stage(stage), ThreadPoolExecutor(max_workers=workers) as pool:
        outcomes = list(pool.map(run_one, queries))

    failed = [outcome for outcome in outcomes if isinstance(outcome, FailedQuery)]
    if queries and len(failed) == len(queries):
        raise SearchError(f"all {len(queries)} queries failed, first error: {failed[0].error}")

    hits: list[QueryHits] = []
    dropped_short = 0
    for outcome in outcomes:
        if isinstance(outcome, FailedQuery):
            continue
        kept = [result for result in outcome.results if len(result.text) >= min_page_chars]
        dropped_short += len(outcome.results) - len(kept)
        hits.append(QueryHits(query=outcome.query, results=kept))
    return SearchOutcome(hits=hits, failed=failed, dropped_short=dropped_short)
