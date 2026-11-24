"""Recall of the ground truth, computed from the hand-confirmed matches of a run."""

from collections.abc import Sequence

from opportunity_engine.evaluation.matching import MatchFile
from opportunity_engine.models import Candidate, Cluster, Gate, OpportunityCard, StrictModel


class ClusterHit(StrictModel):
    """A cluster that holds confirmed statements of a ground-truth item.

    `checked` is True when the cluster got a solutions check. `card_rank` is the place
    of its card in the ranked list, from 1, or None when it is not a card.
    """

    cluster_id: str
    size: int
    confirmed_members: int
    checked: bool
    rejected_by: list[Gate]
    card_rank: int | None


class ItemRecall(StrictModel):
    """How far one ground-truth item got in the run.

    `statements` and `blind_statements` count the confirmed statements. `card_ranks`
    holds the ranks of the confirmed cards. `unreviewed` counts the proposals of the
    item that have no `confirmed` value yet.
    """

    item_id: str
    title: str
    statements: int
    blind_statements: int
    clusters: list[ClusterHit]
    card_ranks: list[int]
    unreviewed: int

    @property
    def found(self) -> bool:
        """True when a statement of the run is confirmed for the item."""
        return self.statements > 0

    @property
    def found_blind(self) -> bool:
        """True when a confirmed statement comes from a page of a `{stage}` query text."""
        return self.blind_statements > 0

    @property
    def in_cards(self) -> bool:
        """True when a card of the run is confirmed for the item."""
        return bool(self.card_ranks)


class RecallReport(StrictModel):
    """The recall of a run on its ground truth.

    `found`, `found_blind` and `in_cards` count items. While `unreviewed` is above
    zero the counts are provisional, because an unreviewed proposal counts as no match.
    """

    items: int
    found: int
    found_blind: int
    in_cards: int
    unreviewed: int
    per_item: list[ItemRecall]

    @property
    def recall(self) -> float:
        """The share of items found among the clusters."""
        return self.found / self.items

    @property
    def blind_recall(self) -> float:
        """The share of items found on pages of the `{stage}` query texts."""
        return self.found_blind / self.items

    @property
    def card_recall(self) -> float:
        """The share of items found among the cards."""
        return self.in_cards / self.items


def recall(
    matches: MatchFile,
    clusters: Sequence[Cluster],
    candidates: Sequence[Candidate],
    cards: Sequence[OpportunityCard],
) -> RecallReport:
    """Return the recall of a run from its match file.

    Only proposals with `confirmed` set to true count. The clusters of an item are
    listed by cluster id.
    """
    sizes = {cluster.id: len(cluster.members) for cluster in clusters}
    gates = {candidate.cluster_id: candidate.rejected_by for candidate in candidates}
    ranks = {card.id: rank for rank, card in enumerate(cards, start=1)}

    per_item: list[ItemRecall] = []
    for item in matches.items:
        confirmed = [match for match in item.statements if match.confirmed]
        members: dict[str, int] = {}
        for match in confirmed:
            members[match.cluster_id] = members.get(match.cluster_id, 0) + 1
        hits = [
            ClusterHit(
                cluster_id=cluster_id,
                size=sizes.get(cluster_id, 0),
                confirmed_members=count,
                checked=Gate.NOT_CHECKED not in gates.get(cluster_id, [Gate.NOT_CHECKED]),
                rejected_by=list(gates.get(cluster_id, [])),
                card_rank=ranks.get(cluster_id),
            )
            for cluster_id, count in sorted(members.items())
        ]
        per_item.append(
            ItemRecall(
                item_id=item.item_id,
                title=item.title,
                statements=len(confirmed),
                blind_statements=sum(match.blind for match in confirmed),
                clusters=hits,
                card_ranks=sorted(
                    ranks[match.card_id]
                    for match in item.cards
                    if match.confirmed and match.card_id in ranks
                ),
                unreviewed=sum(match.confirmed is None for match in item.statements)
                + sum(match.confirmed is None for match in item.cards),
            )
        )
    return RecallReport(
        items=len(per_item),
        found=sum(item.found for item in per_item),
        found_blind=sum(item.found_blind for item in per_item),
        in_cards=sum(item.in_cards for item in per_item),
        unreviewed=sum(item.unreviewed for item in per_item),
        per_item=per_item,
    )
