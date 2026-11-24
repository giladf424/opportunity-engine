"""The human review of the top cards of a run.

The review is a YAML file in the run folder with one entry per card. The reviewer
answers four yes/no questions, and a card passes with four yes. A fifth question, whether
the card is worth an industry interview, measures usefulness and is reported apart.
"""

from collections.abc import Sequence

from pydantic import Field

from opportunity_engine.models import OpportunityCard, StrictModel

TOP_N = 10
QUESTIONS = ("problem_is_real", "granularity_is_right", "evidence_supports", "not_already_solved")


class CardReview(StrictModel):
    """The answers for one card. None means that the question is not answered yet."""

    card_id: str
    rank: int
    title: str
    statement: str
    problem_is_real: bool | None = None
    granularity_is_right: bool | None = None
    evidence_supports: bool | None = None
    not_already_solved: bool | None = None
    worth_interview: bool | None = None
    note: str = ""

    @property
    def answers(self) -> list[bool | None]:
        """The answers to the four pass questions, in the order of `QUESTIONS`."""
        return [getattr(self, question) for question in QUESTIONS]

    @property
    def reviewed(self) -> bool:
        """True when the four pass questions are all answered."""
        return all(answer is not None for answer in self.answers)

    @property
    def passed(self) -> bool:
        """True when the four pass questions are all answered yes."""
        return all(answer is True for answer in self.answers)


class ReviewFile(StrictModel):
    """The review of the top cards of one run."""

    run_id: str
    cards: list[CardReview]


class PrecisionReport(StrictModel):
    """The result of the review.

    `passed` counts the cards with four yes among the `reviewed` cards. `yes` counts
    the yes answers per pass question, and `worth_interview` the yes answers to the
    usefulness question out of `worth_interview_answered`.
    """

    cards: int
    reviewed: int
    passed: int
    yes: dict[str, int] = Field(default_factory=dict)
    worth_interview: int
    worth_interview_answered: int


def review_template(
    run_id: str, cards: Sequence[OpportunityCard], top_n: int = TOP_N
) -> ReviewFile:
    """Return an unanswered review of the first `top_n` cards."""
    return ReviewFile(
        run_id=run_id,
        cards=[
            CardReview(card_id=card.id, rank=rank, title=card.title, statement=card.statement)
            for rank, card in enumerate(cards[:top_n], start=1)
        ],
    )


def carry_answers(new: ReviewFile, old: ReviewFile) -> ReviewFile:
    """Return `new` with the answers and notes of `old`, for the cards with the same id
    and statement."""
    answered = {(card.card_id, card.statement): card for card in old.cards}
    cards: list[CardReview] = []
    for card in new.cards:
        earlier = answered.get((card.card_id, card.statement))
        cards.append(
            card
            if earlier is None
            else earlier.model_copy(update={"rank": card.rank, "title": card.title})
        )
    return ReviewFile(run_id=new.run_id, cards=cards)


def precision(review: ReviewFile) -> PrecisionReport:
    """Return the counts of a review file."""
    reviewed = [card for card in review.cards if card.reviewed]
    return PrecisionReport(
        cards=len(review.cards),
        reviewed=len(reviewed),
        passed=sum(card.passed for card in reviewed),
        yes={
            question: sum(getattr(card, question) is True for card in review.cards)
            for question in QUESTIONS
        },
        worth_interview=sum(card.worth_interview is True for card in review.cards),
        worth_interview_answered=sum(card.worth_interview is not None for card in review.cards),
    )
