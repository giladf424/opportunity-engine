import pytest

from evaluation_fakes import WordEmbedder, card, cluster, page, pain, truth
from opportunity_engine.config import load_sector_config
from opportunity_engine.evaluation import matching
from opportunity_engine.evaluation.matching import (
    blind_urls,
    carry_labels,
    propose_matches,
    stage_query_texts,
    statement_key,
)
from opportunity_engine.stages.cluster import embedding_text
from pipeline_fakes import FIXTURES

SECTOR = load_sector_config(FIXTURES / "sector.yaml")
URL_A = "https://widgetnews.example/a"
URL_B = "https://widgetnews.example/b"


def test_statement_key_depends_on_the_page_and_the_text() -> None:
    first = statement_key(pain("Black widgets are lost.", URL_A))

    assert len(first) == 12
    assert first == statement_key(pain("Black widgets are lost.", URL_A))
    assert first != statement_key(pain("Black widgets are lost.", URL_B))
    assert first != statement_key(pain("Black widgets are burned.", URL_A))


def test_stage_query_texts_come_only_from_stage_templates() -> None:
    assert stage_query_texts(SECTOR) == {
        "production problems in widget making",
        "recycling problems in widget making",
        "widget production cost increase",
        "widget recycling cost increase",
    }


def test_a_page_is_blind_when_one_stage_text_returned_it() -> None:
    pages = [
        page(URL_A, "widget makers skilled labor shortage"),
        page(URL_B, "widget makers skilled labor shortage", "widget recycling cost increase"),
    ]

    assert blind_urls(pages, SECTOR) == {URL_B}


def test_propose_orders_the_statements_by_distance() -> None:
    clusters = [
        cluster("cl001", pain("Black widgets are lost.", URL_A), pain("Odor in pellets.", URL_B)),
        cluster("cl002", pain("No technician can be hired.", URL_A)),
    ]

    matches = propose_matches("run-a", truth(), clusters, [], {URL_B}, WordEmbedder())

    black, technicians = matches.items
    assert (matches.run_id, black.item_id, technicians.item_id) == ("run-a", "gt01", "gt02")
    assert black.statements[0].statement == "Black widgets are lost."
    assert black.statements[0].distance == 0.0
    assert black.statements[0].cluster_id == "cl001"
    assert technicians.statements[0].statement == "No technician can be hired."
    assert [match.blind for match in black.statements] == [False, True, False]
    assert all(match.confirmed is None for match in black.statements)


def test_propose_adds_blind_statements_and_term_hits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(matching, "NEAREST_STATEMENTS", 1)
    monkeypatch.setattr(matching, "NEAREST_BLIND_STATEMENTS", 1)
    clusters = [
        cluster("cl001", pain("Black widgets are lost.", URL_A)),
        cluster("cl002", pain("A plain problem on a blind page.", URL_B)),
        cluster("cl003", pain("The pellets have a smell.", URL_A)),
        cluster("cl004", pain("An unrelated problem.", URL_A)),
    ]

    matches = propose_matches("run-a", truth(), clusters, [], {URL_B}, WordEmbedder())

    proposed = {match.statement: match for match in matches.items[0].statements}
    assert set(proposed) == {
        "Black widgets are lost.",
        "A plain problem on a blind page.",
        "The pellets have a smell.",
    }
    assert proposed["The pellets have a smell."].term_hit is True
    assert proposed["A plain problem on a blind page."].term_hit is False


def test_propose_keeps_one_statement_per_key() -> None:
    same = pain("Black widgets are lost.", URL_A)

    matches = propose_matches(
        "run-a",
        truth(),
        [cluster("cl001", same), cluster("cl002", same)],
        [],
        set(),
        WordEmbedder(),
    )

    assert [match.cluster_id for match in matches.items[0].statements] == ["cl001"]


def test_propose_adds_the_nearest_cards_and_the_cards_of_proposed_statements(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(matching, "NEAREST_CARDS", 1)
    clusters = [
        cluster("cl001", pain("Black widgets are lost.", URL_A)),
        cluster("cl002", pain("No technician can be hired.", URL_A)),
    ]
    cards = [card("cl001", "Black widgets are lost."), card("cl002", "Mixed card.")]

    matches = propose_matches("run-a", truth(), clusters, cards, set(), WordEmbedder())

    assert [match.card_id for match in matches.items[0].cards] == ["cl001", "cl002"]
    assert matches.items[0].cards[0].title == "Title of cl001"


def test_carry_labels_keeps_labels_of_the_same_statement_and_card() -> None:
    clusters = [cluster("cl001", pain("Black widgets are lost.", URL_A))]
    cards = [card("cl001", "Black widgets are lost.")]
    old = propose_matches("run-a", truth(), clusters, cards, set(), WordEmbedder())
    old.items[0].statements[0].confirmed = True
    old.items[0].statements[0].suggested = True
    old.items[0].cards[0].confirmed = False
    renamed = [card("cl001", "Another statement under the same id.")]
    new = propose_matches("run-b", truth(), clusters, renamed, set(), WordEmbedder())

    merged = carry_labels(new, old)

    assert merged.run_id == "run-b"
    assert merged.items[0].statements[0].confirmed is True
    assert merged.items[0].statements[0].suggested is True
    assert merged.items[1].statements[0].confirmed is None
    assert merged.items[0].cards[0].confirmed is None
    assert carry_labels(old, old).items[0].cards[0].confirmed is False


def test_a_ground_truth_item_is_embedded_like_a_statement() -> None:
    assert embedding_text(truth().items[0]) == (
        "Sorters cannot detect black widgets. Actor: sorting plants. Process: optical sorting."
    )
