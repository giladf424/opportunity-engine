from evaluation_fakes import WordEmbedder, card, cluster, pain, truth
from factories import make_candidate
from opportunity_engine.evaluation.matching import MatchFile, propose_matches
from opportunity_engine.evaluation.recall import recall
from opportunity_engine.models import Candidate, Gate

URL_A = "https://widgetnews.example/a"
URL_B = "https://widgetnews.example/b"

CLUSTERS = [
    cluster("cl001", pain("Black widgets are lost.", URL_A), pain("Black widgets burn.", URL_B)),
    cluster("cl002", pain("Black widget sorting fails.", URL_A)),
    cluster("cl003", pain("No technician can be hired.", URL_A)),
]
CARDS = [card("cl003", "No technician can be hired."), card("cl001", "Black widgets are lost.")]


def candidates() -> list[Candidate]:
    unchecked = make_candidate("cl002")
    unchecked.rejected_by = [Gate.NOT_CHECKED, Gate.SOURCES]
    return [make_candidate("cl001"), unchecked, make_candidate("cl003")]


def matches() -> MatchFile:
    return propose_matches("run-a", truth(), CLUSTERS, CARDS, {URL_B}, WordEmbedder())


def test_nothing_is_found_before_the_review() -> None:
    report = recall(matches(), CLUSTERS, candidates(), CARDS)

    assert (report.items, report.found, report.found_blind, report.in_cards) == (2, 0, 0, 0)
    assert report.unreviewed == 12
    assert report.recall == 0.0


def test_recall_counts_confirmed_matches_only() -> None:
    file = matches()
    black = file.items[0]
    for match in black.statements:
        match.confirmed = "lack" in match.statement
    for proposed in black.cards:
        proposed.confirmed = proposed.card_id == "cl001"

    report = recall(file, CLUSTERS, candidates(), CARDS)

    item = report.per_item[0]
    assert (report.found, report.found_blind, report.in_cards) == (1, 1, 1)
    assert (report.recall, report.blind_recall, report.card_recall) == (0.5, 0.5, 0.5)
    assert (item.statements, item.blind_statements, item.card_ranks) == (3, 1, [2])
    assert item.unreviewed == 0
    assert report.unreviewed == 6
    first, second = item.clusters
    assert (first.cluster_id, first.size, first.confirmed_members) == ("cl001", 2, 2)
    assert (first.checked, first.rejected_by, first.card_rank) == (True, [], 2)
    assert (second.cluster_id, second.checked, second.card_rank) == ("cl002", False, None)
    assert second.rejected_by == [Gate.NOT_CHECKED, Gate.SOURCES]


def test_an_item_found_only_off_the_blind_pages_is_not_blind() -> None:
    file = matches()
    for match in file.items[1].statements:
        match.confirmed = "technician" in match.statement

    report = recall(file, CLUSTERS, candidates(), CARDS)

    item = report.per_item[1]
    assert (item.found, item.found_blind, item.in_cards) == (True, False, False)
