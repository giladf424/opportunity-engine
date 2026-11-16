"""Query generation: builds the discovery queries of search pass 1 from the sector config."""

from opportunity_engine.config import RunConfig, SectorConfig, template_has_stage
from opportunity_engine.models import SearchPass, SearchQuery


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
    """Return two discovery queries per text: one on the open web, then one restricted
    to the seed domains."""
    queries: list[SearchQuery] = []
    for text in discovery_query_texts(sector):
        for domains in ([], list(sector.seed_domains)):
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
