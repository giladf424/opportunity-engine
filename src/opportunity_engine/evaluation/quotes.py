"""A second check that every quote of every card is on its source page."""

from collections.abc import Mapping, Sequence

from pydantic import Field

from opportunity_engine.models import OpportunityCard, StrictModel


class MissingQuote(StrictModel):
    """An evidence item whose quote is not a substring of its page text."""

    card_id: str
    evidence_id: str
    url: str


class QuoteCheck(StrictModel):
    """The result of the quote check on the cards of a run.

    `found` counts the quotes that are a substring of their page text. `no_text` counts
    the quotes whose page text was not available, which are not checked.
    """

    quotes: int
    found: int
    no_text: int
    missing: list[MissingQuote] = Field(default_factory=list)


def check_quotes(cards: Sequence[OpportunityCard], texts: Mapping[str, str]) -> QuoteCheck:
    """Check each evidence quote of each card against the text of its page.

    `texts` maps a page URL to its full text. A stored quote is a span cut from the
    page, so the test is an exact substring match.
    """
    found = no_text = total = 0
    missing: list[MissingQuote] = []
    for card in cards:
        for item in card.evidence:
            total += 1
            text = texts.get(item.url)
            if text is None:
                no_text += 1
            elif item.quote in text:
                found += 1
            else:
                missing.append(MissingQuote(card_id=card.id, evidence_id=item.id, url=item.url))
    return QuoteCheck(quotes=total, found=found, no_text=no_text, missing=missing)
