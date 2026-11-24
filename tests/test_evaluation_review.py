from evaluation_fakes import card
from opportunity_engine.evaluation.quotes import check_quotes
from opportunity_engine.evaluation.review import (
    carry_answers,
    precision,
    review_template,
)

CARDS = [card(f"cl00{index}", f"Statement {index}.") for index in range(1, 4)]


def test_template_holds_the_top_cards_unanswered() -> None:
    review = review_template("run-a", CARDS, top_n=2)

    assert [(entry.card_id, entry.rank) for entry in review.cards] == [("cl001", 1), ("cl002", 2)]
    assert review.cards[0].reviewed is False
    assert precision(review).model_dump() == {
        "cards": 2,
        "reviewed": 0,
        "passed": 0,
        "yes": {
            "problem_is_real": 0,
            "granularity_is_right": 0,
            "evidence_supports": 0,
            "not_already_solved": 0,
        },
        "worth_interview": 0,
        "worth_interview_answered": 0,
    }


def test_a_card_passes_with_four_yes() -> None:
    review = review_template("run-a", CARDS)
    for entry in review.cards[:2]:
        entry.problem_is_real = entry.granularity_is_right = True
        entry.evidence_supports = entry.not_already_solved = True
    review.cards[1].not_already_solved = False
    review.cards[1].worth_interview = False
    review.cards[0].worth_interview = True
    review.cards[2].problem_is_real = True

    report = precision(review)

    assert (report.cards, report.reviewed, report.passed) == (3, 2, 1)
    assert report.yes["problem_is_real"] == 3
    assert report.yes["not_already_solved"] == 1
    assert (report.worth_interview, report.worth_interview_answered) == (1, 2)


def test_carry_answers_keeps_the_answers_of_the_same_card() -> None:
    old = review_template("run-a", CARDS)
    old.cards[0].problem_is_real = True
    old.cards[0].note = "checked the sources"
    changed = [CARDS[1], CARDS[0], card("cl003", "A new statement.")]

    merged = carry_answers(review_template("run-a", changed), old)

    assert [entry.card_id for entry in merged.cards] == ["cl002", "cl001", "cl003"]
    assert (merged.cards[1].rank, merged.cards[1].problem_is_real) == (2, True)
    assert merged.cards[1].note == "checked the sources"
    assert merged.cards[2].statement == "A new statement."


def test_quote_check_counts_found_missing_and_unchecked_quotes() -> None:
    first, second = CARDS[0].evidence
    texts = {first.url: f"Before. {first.quote} After."}

    partial = check_quotes(CARDS[:1], texts)
    wrong = check_quotes(CARDS[:1], {**texts, second.url: "Another text."})

    assert (partial.quotes, partial.found, partial.no_text, partial.missing) == (2, 1, 1, [])
    assert (wrong.found, wrong.no_text) == (1, 0)
    assert [(miss.card_id, miss.evidence_id) for miss in wrong.missing] == [("cl001", second.id)]
