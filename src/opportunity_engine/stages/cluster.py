"""Clustering stage: group pain statements and write one canonical statement per group."""

from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

import numpy as np
from numpy.typing import NDArray
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

from opportunity_engine.config import Limits, ScoreWeights, SectorConfig, StageLLM, Thresholds
from opportunity_engine.costs import UsageTracker
from opportunity_engine.domains import site_of_url
from opportunity_engine.models import (
    Cluster,
    CostLevel,
    PainStatement,
    StrictModel,
    counts_as_evidence,
)
from opportunity_engine.prompts import load_prompt
from opportunity_engine.providers.base import EmbeddingProvider, LLMError, LLMProvider
from opportunity_engine.ranking import COST_VALUE, sources_value

STAGE = "clustering"


class ClusterAnswer(StrictModel):
    """The LLM answer for one cluster."""

    statement: str
    actor: str | None
    process: str | None
    cost: str | None
    mixed: bool


class FailedClusterCall(StrictModel):
    """A canonical statement call that raised LLMError. The cluster kept its top member's fields."""

    cluster_id: str
    members: int
    error: str


class ClusteringOutcome(StrictModel):
    """The clusters, sorted by preliminary score, and the calls that failed."""

    clusters: list[Cluster]
    failed: list[FailedClusterCall]


def cosine_distances(vectors: Sequence[Sequence[float]]) -> NDArray[np.float64]:
    """Return the matrix of cosine distances (1 minus cosine similarity) between vectors."""
    matrix = np.asarray(vectors, dtype=np.float64)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    unit = matrix / np.where(norms == 0.0, 1.0, norms)
    distances = 1.0 - unit @ unit.T
    np.fill_diagonal(distances, 0.0)
    return np.clip(distances, 0.0, 2.0)


class Described(Protocol):
    """Anything that states a pain point with an actor and a process: a statement, a
    cluster, a card or a ground-truth item."""

    @property
    def statement(self) -> str: ...
    @property
    def actor(self) -> str | None: ...
    @property
    def process(self) -> str | None: ...


def embedding_text(described: Described) -> str:
    """Return the text that is embedded for a pain point: the statement, actor and process."""
    parts = [described.statement]
    if described.actor:
        parts.append(f"Actor: {described.actor}.")
    if described.process:
        parts.append(f"Process: {described.process}.")
    return " ".join(parts)


def group_indices(vectors: Sequence[Sequence[float]], thresholds: Thresholds) -> list[list[int]]:
    """Group vectors by agglomerative clustering on cosine distance.

    Groups are merged while their linkage distance is at most `cluster_distance`. Each
    group lists its indices in ascending order, and the groups are sorted by their first
    index.
    """
    if len(vectors) == 0:
        return []
    if len(vectors) == 1:
        return [[0]]
    condensed = squareform(cosine_distances(vectors), checks=False)
    tree = linkage(condensed, method=thresholds.cluster_linkage.value)
    labels = fcluster(tree, t=thresholds.cluster_distance, criterion="distance")
    groups: dict[int, list[int]] = {}
    for index, label in enumerate(labels):
        groups.setdefault(int(label), []).append(index)
    return sorted(groups.values(), key=lambda group: group[0])


def strongest_level(levels: Sequence[CostLevel]) -> CostLevel:
    """Return the most concrete cost level: quantified, then qualitative, then none."""
    return max(levels, key=lambda level: COST_VALUE[level], default=CostLevel.NONE)


def evidence_sites(members: Sequence[PainStatement]) -> set[str]:
    """Return the sites of the members whose source type counts as evidence."""
    return {
        site_of_url(member.source_url)
        for member in members
        if counts_as_evidence(member.source_type)
    }


def preliminary_score(members: Sequence[PainStatement], weights: ScoreWeights) -> float:
    """Return the score that picks the clusters for search pass 2.

    It is `weights.sources * min(evidence sites, 5) / 5 + weights.cost * cost value`, where
    the cost value is 0, 0.5 or 1 for the strongest member level. Subdomains count as
    their site, and sources that do not count as evidence are not counted.
    """
    sources = sources_value(len(evidence_sites(members)))
    cost = COST_VALUE[strongest_level([member.cost_level for member in members])]
    return weights.sources * sources + weights.cost * cost


def ranked_members(members: Sequence[PainStatement]) -> list[PainStatement]:
    """Return the members with the most concrete cost level first, otherwise in order."""
    return sorted(members, key=lambda member: -COST_VALUE[member.cost_level])


def system_prompt(sector: SectorConfig) -> str:
    """Return the system prompt of the canonical statement call."""
    return load_prompt("cluster_statement").format(sector_name=sector.name)


def user_message(members: Sequence[PainStatement]) -> str:
    """Return the user message with the member statements of one cluster."""
    lines = ["<statements>"]
    for number, member in enumerate(members, start=1):
        lines += [
            f'<statement id="{number}">',
            f"text: {member.statement}",
            f"actor: {member.actor or 'not stated'}",
            f"process: {member.process or 'not stated'}",
            f"cost: {member.cost or 'not stated'}",
            f"cost_level: {member.cost_level.value}",
            "</statement>",
        ]
    lines.append("</statements>")
    return "\n".join(lines)


def _clean(value: str | None) -> str | None:
    """Return the stripped value, or None for a missing or blank value."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _from_member(cluster_id: str, members: list[PainStatement], weights: ScoreWeights) -> Cluster:
    """Return a cluster whose fields are copied from its top-ranked member."""
    top = ranked_members(members)[0]
    return Cluster(
        id=cluster_id,
        statement=top.statement,
        actor=top.actor,
        process=top.process,
        cost=top.cost,
        cost_level=strongest_level([member.cost_level for member in members]),
        members=members,
        preliminary_score=preliminary_score(members, weights),
    )


def cluster_statements(
    statements: list[PainStatement],
    sector: SectorConfig,
    embedder: EmbeddingProvider,
    llm: LLMProvider,
    stage_llm: StageLLM,
    thresholds: Thresholds,
    weights: ScoreWeights,
    limits: Limits,
    tracker: UsageTracker,
) -> ClusteringOutcome:
    """Group the statements and describe each group.

    The statements are embedded with their actor and process and grouped by agglomerative
    clustering. The clusters are sorted by preliminary score, then by size, then by the
    position of their first member, and numbered in that order. A cluster with one member
    copies the member's fields. A cluster with more members gets one LLM call, which sees
    at most `limits.max_cluster_members` members, those with the most concrete cost
    first. A call that raises LLMError, or returns an empty statement, is recorded in
    `failed`, and the cluster copies the fields of its top-ranked member. The cost level
    of a cluster is the strongest level among its members.
    """
    with tracker.stage(STAGE):
        vectors = embedder.embed([embedding_text(statement) for statement in statements])
        groups = group_indices(vectors, thresholds)
        members_of = [[statements[index] for index in group] for group in groups]
        order = sorted(
            range(len(groups)),
            key=lambda g: (
                -preliminary_score(members_of[g], weights),
                -len(groups[g]),
                groups[g][0],
            ),
        )
        width = max(3, len(str(len(order))))
        drafts = [
            _from_member(f"cl{rank:0{width}d}", members_of[g], weights)
            for rank, g in enumerate(order, start=1)
        ]

        system = system_prompt(sector)

        def describe(draft: Cluster) -> Cluster | FailedClusterCall:
            shown = ranked_members(draft.members)[: limits.max_cluster_members]
            try:
                answer, usage = llm.complete(
                    system, user_message(shown), ClusterAnswer, stage_llm.model, stage_llm.effort
                )
            except LLMError as error:
                tracker.add(STAGE, error.usage)
                return FailedClusterCall(
                    cluster_id=draft.id, members=len(draft.members), error=str(error)
                )
            tracker.add(STAGE, usage)
            statement = answer.statement.strip()
            if not statement:
                return FailedClusterCall(
                    cluster_id=draft.id, members=len(draft.members), error="empty statement"
                )
            return draft.model_copy(
                update={
                    "statement": statement,
                    "actor": _clean(answer.actor),
                    "process": _clean(answer.process),
                    "cost": _clean(answer.cost),
                    "mixed": answer.mixed,
                }
            )

        multi = [draft for draft in drafts if len(draft.members) > 1]
        with ThreadPoolExecutor(max_workers=limits.workers) as pool:
            results = dict(zip((d.id for d in multi), pool.map(describe, multi), strict=True))

    clusters: list[Cluster] = []
    failed: list[FailedClusterCall] = []
    for draft in drafts:
        result = results.get(draft.id, draft)
        if isinstance(result, FailedClusterCall):
            failed.append(result)
            clusters.append(draft)
        else:
            clusters.append(result)
    return ClusteringOutcome(clusters=clusters, failed=failed)
