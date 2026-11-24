"""Builders shared by the evaluation tests."""

from factories import NOW, make_card
from opportunity_engine.evaluation.ground_truth import GroundTruth
from opportunity_engine.models import (
    Cluster,
    CostLevel,
    OpportunityCard,
    PageRecord,
    PainStatement,
    SourceType,
)

WORDS = ("black", "technician", "odor")


class WordEmbedder:
    """Gives a text one dimension per word of `WORDS` it contains, and a last one that
    is always set, so no vector is zero."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[float(word in text.lower()) for word in WORDS] + [0.2] for text in texts]


def pain(
    statement: str,
    url: str = "https://widgetnews.example/a",
    source_type: SourceType = SourceType.INDUSTRY_PRESS,
) -> PainStatement:
    return PainStatement(
        statement=statement,
        actor="recyclers",
        process="sorting",
        cost="lost material",
        cost_level=CostLevel.QUALITATIVE,
        quotes=[f"Quote for {statement}"],
        source_url=url,
        source_type=source_type,
    )


def cluster(cluster_id: str, *members: PainStatement) -> Cluster:
    return Cluster(
        id=cluster_id,
        statement=members[0].statement,
        actor="recyclers",
        process="sorting",
        cost="lost material",
        cost_level=CostLevel.QUALITATIVE,
        members=list(members),
        preliminary_score=0.5,
    )


def card(card_id: str, statement: str) -> OpportunityCard:
    return make_card().model_copy(
        update={"id": card_id, "statement": statement, "title": f"Title of {card_id}"}
    )


def page(url: str, *query_texts: str, source_type: SourceType | None = None) -> PageRecord:
    return PageRecord(
        url=url,
        domain=url.split("/")[2],
        title="t",
        retrieved_at=NOW,
        text_chars=1000,
        source_type=source_type,
        query_texts=list(query_texts),
    )


def truth() -> GroundTruth:
    return GroundTruth.model_validate(
        {
            "sector": "widgets",
            "verified_on": "2026-11-20",
            "items": [
                {
                    "id": "gt01",
                    "title": "Black widgets",
                    "statement": "Sorters cannot detect black widgets.",
                    "actor": "sorting plants",
                    "process": "optical sorting",
                    "reference_urls": ["https://widgetnews.example/ref"],
                    "leak_terms": ["black widget", "smell"],
                },
                {
                    "id": "gt02",
                    "title": "Technicians",
                    "statement": "Molders cannot find a technician.",
                    "actor": "molders",
                    "process": "staffing",
                    "reference_urls": ["https://widgetnews.example/ref2"],
                    "leak_terms": ["technician"],
                },
            ],
        }
    )
