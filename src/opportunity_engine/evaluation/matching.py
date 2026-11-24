"""Proposed matches between ground-truth items and the statements and cards of a run.

A match is proposed by embedding distance and confirmed by hand. The proposals of a run
are stored in its run folder as a YAML file, where a person sets `confirmed` to true or
false on every proposal. `suggested` holds a first label to review, and it is never
counted.
"""

import hashlib
from collections.abc import Sequence

from pydantic import Field

from opportunity_engine.config import SectorConfig, template_has_stage
from opportunity_engine.evaluation.ground_truth import GroundTruth, contains_term
from opportunity_engine.models import (
    Cluster,
    OpportunityCard,
    PageRecord,
    PainStatement,
    StrictModel,
)
from opportunity_engine.providers.base import EmbeddingProvider
from opportunity_engine.stages.cluster import cosine_distances, embedding_text

NEAREST_STATEMENTS = 10
NEAREST_BLIND_STATEMENTS = 5
NEAREST_TERM_HITS = 10
NEAREST_CARDS = 3


class StatementMatch(StrictModel):
    """One proposed match between a ground-truth item and a statement of the run.

    `key` identifies the statement by its page and text, so a label can be carried to
    another run that holds the same statement. `blind` is True when a `{stage}` query
    text returned the page of the statement. `term_hit` is True when the statement
    contains a leak term of the item.
    """

    key: str
    distance: float
    blind: bool
    term_hit: bool
    cluster_id: str
    source_url: str
    statement: str
    suggested: bool | None = None
    confirmed: bool | None = None


class CardMatch(StrictModel):
    """One proposed match between a ground-truth item and a card of the run."""

    card_id: str
    distance: float
    title: str
    statement: str
    suggested: bool | None = None
    confirmed: bool | None = None


class ItemMatches(StrictModel):
    """The proposed matches of one ground-truth item, nearest first."""

    item_id: str
    title: str
    statement: str
    statements: list[StatementMatch] = Field(default_factory=list)
    cards: list[CardMatch] = Field(default_factory=list)


class MatchFile(StrictModel):
    """The proposed matches of one run, one entry per ground-truth item."""

    run_id: str
    items: list[ItemMatches]


def statement_key(statement: PainStatement) -> str:
    """Return the key of a statement: 12 hex characters of a hash of its page URL and
    its text."""
    digest = hashlib.sha256(f"{statement.source_url}\n{statement.statement}".encode())
    return digest.hexdigest()[:12]


def stage_query_texts(sector: SectorConfig) -> set[str]:
    """Return the query texts that come from a template with the `{stage}` placeholder."""
    return {
        template.format(stage=stage)
        for template in sector.query_templates
        if template_has_stage(template)
        for stage in sector.value_chain_stages
    }


def blind_urls(pages: Sequence[PageRecord], sector: SectorConfig) -> set[str]:
    """Return the URLs of the pages that at least one `{stage}` query text returned.

    Such a page was found without a query text that names a kind of problem, so its
    statements count for the blind recall.
    """
    texts = stage_query_texts(sector)
    return {page.url for page in pages if texts.intersection(page.query_texts)}


def propose_matches(
    run_id: str,
    ground_truth: GroundTruth,
    clusters: Sequence[Cluster],
    cards: Sequence[OpportunityCard],
    blind: set[str],
    embedder: EmbeddingProvider,
) -> MatchFile:
    """Return the proposed matches of every ground-truth item.

    The statements are the members of the clusters, without repeated keys. An item gets
    its `NEAREST_STATEMENTS` nearest statements and its `NEAREST_BLIND_STATEMENTS`
    nearest statements from the `blind` pages, by cosine distance of the embedding
    texts, and its `NEAREST_TERM_HITS` nearest statements that contain one of its leak
    terms, because a statement about a known item can sit far from the wording of the
    item. It gets its `NEAREST_CARDS` nearest cards, and every card whose cluster holds
    one of its proposed statements.
    """
    members: dict[str, tuple[PainStatement, str]] = {}
    for cluster in clusters:
        for member in cluster.members:
            members.setdefault(statement_key(member), (member, cluster.id))
    keys = list(members)
    items = ground_truth.items
    texts = [
        *(embedding_text(item) for item in items),
        *(embedding_text(members[key][0]) for key in keys),
        *(embedding_text(card) for card in cards),
    ]
    distances = cosine_distances(embedder.embed(texts))
    first_statement, first_card = len(items), len(items) + len(keys)
    card_ids = {card.id for card in cards}

    proposals: list[ItemMatches] = []
    for row, item in enumerate(items):
        to_statement = {
            key: float(distances[row, first_statement + index]) for index, key in enumerate(keys)
        }
        to_card = {
            card.id: float(distances[row, first_card + index]) for index, card in enumerate(cards)
        }
        ordered = sorted(keys, key=lambda key: to_statement[key])
        chosen = set(ordered[:NEAREST_STATEMENTS])
        blind_ordered = [key for key in ordered if members[key][0].source_url in blind]
        chosen.update(blind_ordered[:NEAREST_BLIND_STATEMENTS])
        hits = {
            key
            for key in keys
            if any(contains_term(members[key][0].statement, term) for term in item.leak_terms)
        }
        chosen.update([key for key in ordered if key in hits][:NEAREST_TERM_HITS])
        statements = [
            StatementMatch(
                key=key,
                distance=round(to_statement[key], 4),
                blind=members[key][0].source_url in blind,
                term_hit=key in hits,
                cluster_id=members[key][1],
                source_url=members[key][0].source_url,
                statement=members[key][0].statement,
            )
            for key in ordered
            if key in chosen
        ]
        by_distance = sorted(cards, key=lambda card: to_card[card.id])
        wanted = {card.id for card in by_distance[:NEAREST_CARDS]}
        wanted.update(match.cluster_id for match in statements if match.cluster_id in card_ids)
        proposals.append(
            ItemMatches(
                item_id=item.id,
                title=item.title,
                statement=item.statement,
                statements=statements,
                cards=[
                    CardMatch(
                        card_id=card.id,
                        distance=round(to_card[card.id], 4),
                        title=card.title,
                        statement=card.statement,
                    )
                    for card in by_distance
                    if card.id in wanted
                ],
            )
        )
    return MatchFile(run_id=run_id, items=proposals)


def carry_labels(new: MatchFile, old: MatchFile) -> MatchFile:
    """Return `new` with the `suggested` and `confirmed` values of `old`.

    A statement label is carried when the item and the statement key are the same. A
    card label is carried when the item, the card id and the card statement are the
    same, so a card of another run with the same id is not labeled by mistake.
    """
    statement_labels = {
        (item.item_id, match.key): (match.suggested, match.confirmed)
        for item in old.items
        for match in item.statements
    }
    card_labels = {
        (item.item_id, match.card_id, match.statement): (match.suggested, match.confirmed)
        for item in old.items
        for match in item.cards
    }
    merged = new.model_copy(deep=True)
    for item in merged.items:
        for statement in item.statements:
            label = statement_labels.get((item.item_id, statement.key))
            if label is not None:
                statement.suggested, statement.confirmed = label
        for card in item.cards:
            label = card_labels.get((item.item_id, card.card_id, card.statement))
            if label is not None:
                card.suggested, card.confirmed = label
    return merged
