"""Known pain points of a sector, which a run should rediscover.

Each item holds a statement with an actor and a process, so it can be embedded in the
same form as a cluster, and the reference pages that document it. The `leak_terms` of an
item are the words that name its mechanism. A discovery query that contains one of them
points the search at the item, and the recall metric would then measure the query, not
the pipeline.
"""

import re
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Self

import yaml
from pydantic import Field, HttpUrl, model_validator

from opportunity_engine.models import NonEmptyStr, StrictModel


class GroundTruthItem(StrictModel):
    """One known pain point, with the pages that document it."""

    id: NonEmptyStr
    title: NonEmptyStr
    statement: NonEmptyStr
    actor: NonEmptyStr
    process: NonEmptyStr
    reference_urls: list[HttpUrl] = Field(min_length=1, max_length=2)
    leak_terms: list[NonEmptyStr] = Field(min_length=1)


class GroundTruth(StrictModel):
    """The known pain points of one sector. `verified_on` is the day the reference
    pages were collected."""

    sector: NonEmptyStr
    verified_on: date
    items: list[GroundTruthItem] = Field(min_length=1)

    @model_validator(mode="after")
    def _ids_are_unique(self) -> Self:
        ids = [item.id for item in self.items]
        repeated = sorted({item_id for item_id in ids if ids.count(item_id) > 1})
        if repeated:
            raise ValueError(f"repeated ground-truth ids: {', '.join(repeated)}")
        return self


class Leak(StrictModel):
    """A query text that contains a leak term of a ground-truth item."""

    text: str
    item_id: str
    term: str


def load_ground_truth(path: Path) -> GroundTruth:
    """Read a ground-truth set from a YAML file."""
    return GroundTruth.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def contains_term(text: str, term: str) -> bool:
    """Return True when the text contains the term at the start of a word, in any case.

    So "pellet" matches "pellets", and "NIR" does not match "monitoring".
    """
    return re.search(rf"\b{re.escape(term)}", text, flags=re.IGNORECASE) is not None


def leaking_queries(texts: Iterable[str], ground_truth: GroundTruth) -> list[Leak]:
    """Return every query text that contains a leak term, by `contains_term`."""
    leaks: list[Leak] = []
    for text in texts:
        for item in ground_truth.items:
            for term in item.leak_terms:
                if contains_term(text, term):
                    leaks.append(Leak(text=text, item_id=item.id, term=term))
    return leaks
