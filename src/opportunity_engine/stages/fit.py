"""Venture fit: labels the top clusters as addressable by a company or not and as one
specific problem or not, and selects the clusters of search pass 2."""

from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor

from opportunity_engine.config import Limits, SectorConfig, StageLLM
from opportunity_engine.costs import UsageTracker
from opportunity_engine.models import Cluster, StrictModel, VentureFit
from opportunity_engine.prompts import load_prompt
from opportunity_engine.providers.base import LLMError, LLMProvider
from opportunity_engine.stages.queries import pain_point_lines

STAGE = "venture_fit"


class FitAnswer(StrictModel):
    """The LLM answer for one cluster. Each sentence comes before its label, so it is
    written before the label."""

    reason: str
    addressable: bool
    scope: str
    specific: bool


class FailedFitCall(StrictModel):
    """A label call that raised LLMError. The cluster stays without a label."""

    cluster_id: str
    error: str


class FitOutcome(StrictModel):
    """The labels, in cluster order, and the calls that failed."""

    labels: list[VentureFit]
    failed: list[FailedFitCall]


def fit_system_prompt(sector: SectorConfig) -> str:
    """Return the system prompt of the label call, filled with the sector name."""
    return load_prompt("venture_fit").format(sector_name=sector.name)


def fit_user_message(cluster: Cluster) -> str:
    """Return the user message: the `<pain_point>` block of the cluster."""
    return "\n".join(pain_point_lines(cluster))


def label_clusters(
    clusters: list[Cluster],
    sector: SectorConfig,
    llm: LLMProvider,
    stage_llm: StageLLM,
    limits: Limits,
    tracker: UsageTracker,
) -> FitOutcome:
    """Label the first `limits.fit_candidates` clusters, one LLM call each, in a thread
    pool.

    `clusters` must already be sorted by preliminary score. A label says whether a
    company could solve or reduce the problem, and whether the statement is one specific
    problem, each with a one-sentence reason. A call that
    raises LLMError is recorded in `failed`, and its cluster gets no label. With
    `fit_candidates` 0 no call is made.
    """
    system = fit_system_prompt(sector)

    def label_one(cluster: Cluster) -> VentureFit | FailedFitCall:
        try:
            answer, usage = llm.complete(
                system, fit_user_message(cluster), FitAnswer, stage_llm.model, stage_llm.effort
            )
        except LLMError as error:
            tracker.add(STAGE, error.usage)
            return FailedFitCall(cluster_id=cluster.id, error=str(error))
        tracker.add(STAGE, usage)
        return VentureFit(
            cluster_id=cluster.id,
            addressable=answer.addressable,
            reason=answer.reason.strip(),
            specific=answer.specific,
            scope=answer.scope.strip(),
        )

    with tracker.stage(STAGE), ThreadPoolExecutor(max_workers=limits.workers) as pool:
        results = list(pool.map(label_one, clusters[: limits.fit_candidates]))

    return FitOutcome(
        labels=[result for result in results if isinstance(result, VentureFit)],
        failed=[result for result in results if isinstance(result, FailedFitCall)],
    )


def select_for_pass2(
    clusters: list[Cluster], labels: Sequence[VentureFit], top_k: int
) -> list[Cluster]:
    """Return the first `top_k` clusters that are not labeled as not addressable or as
    not specific.

    The order of `clusters` is kept. A cluster without a label can be selected, so a
    failed call or a short label pool never leaves a place of search pass 2 unused.
    """
    rejected = {label.cluster_id for label in labels if not (label.addressable and label.specific)}
    return [cluster for cluster in clusters if cluster.id not in rejected][:top_k]
