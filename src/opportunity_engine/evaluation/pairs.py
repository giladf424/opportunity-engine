"""Statement pairs labeled by hand as same or different, used to set the clustering threshold.

The labels decide which distance separates pairs that describe the same pain point from
pairs that do not. The same labels compare embedding models and embedding texts.
"""

import random
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path

import numpy as np
import yaml
from numpy.typing import NDArray
from pydantic import Field

from opportunity_engine.models import NonEmptyStr, StrictModel


class PairLabel(StrEnum):
    """Whether two statements describe the same pain point."""

    SAME = "same"
    DIFFERENT = "different"


class PairSide(StrictModel):
    """One statement of a pair, with the fields that go into its embedding text."""

    statement: NonEmptyStr
    actor: str | None = None
    process: str | None = None


class LabeledPair(StrictModel):
    """Two statements and a label. `unsure` marks a label that needs a second look."""

    id: NonEmptyStr
    a: PairSide
    b: PairSide
    label: PairLabel
    unsure: bool = False
    reason: str = ""


class PairSet(StrictModel):
    """A set of labeled pairs and a note on where the statements came from."""

    source: str = ""
    pairs: list[LabeledPair] = Field(min_length=1)


class Separation(StrictModel):
    """How well a distance separates same pairs from different pairs.

    `threshold` is the distance with the highest accuracy when a pair at or below it is
    called same. `auc` is the share of (same, different) pairs in which the same pair has
    the smaller distance, with ties counted as half. It does not depend on a threshold.
    """

    threshold: float
    accuracy: float
    auc: float
    same_count: int
    different_count: int


def load_pairs(path: Path) -> PairSet:
    """Read a pair set from a YAML file."""
    return PairSet.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def nearest_pairs(distances: NDArray[np.float64], k: int = 1) -> set[tuple[int, int]]:
    """Return each index paired with its k nearest other indices, as (smaller, larger)."""
    size = distances.shape[0]
    pairs: set[tuple[int, int]] = set()
    if size < 2:
        return pairs
    masked = distances + np.diag(np.full(size, np.inf))
    for i in range(size):
        for j in np.argsort(masked[i], kind="stable")[: min(k, size - 1)]:
            pairs.add((min(i, int(j)), max(i, int(j))))
    return pairs


def stratified_sample[T](
    items: Sequence[T], keys: Sequence[float], n: int, bands: int, seed: int
) -> list[T]:
    """Draw n items spread evenly over `bands` equal-count bands of their keys.

    The items are sorted by key and cut into bands of equal size. Each band gives n // bands
    items, and the first n % bands bands give one more. A band with too few items gives
    all of them. The result is sorted by key.
    """
    if len(items) != len(keys):
        raise ValueError("items and keys must have the same length")
    if n < 0 or bands < 1:
        raise ValueError("n must be at least 0 and bands at least 1")
    order = sorted(range(len(items)), key=lambda index: keys[index])
    rng = random.Random(seed)
    chosen: list[int] = []
    for band in range(bands):
        members = order[band * len(order) // bands : (band + 1) * len(order) // bands]
        quota = n // bands + (1 if band < n % bands else 0)
        chosen.extend(rng.sample(members, min(quota, len(members))))
    return [items[index] for index in sorted(chosen, key=lambda index: keys[index])]


def separation(distances: Sequence[float], labels: Sequence[PairLabel]) -> Separation:
    """Measure how well the distances separate same pairs from different pairs."""
    if len(distances) != len(labels):
        raise ValueError("distances and labels must have the same length")
    same = [d for d, label in zip(distances, labels, strict=True) if label is PairLabel.SAME]
    different = [
        d for d, label in zip(distances, labels, strict=True) if label is PairLabel.DIFFERENT
    ]
    if not same or not different:
        raise ValueError("separation needs at least one same and one different pair")

    wins = sum(1.0 if s < d else 0.5 if s == d else 0.0 for s in same for d in different)
    auc = wins / (len(same) * len(different))

    values = sorted(set(distances))
    candidates = [values[0] - 1e-9] + [
        (low + high) / 2 for low, high in zip(values, values[1:], strict=False)
    ]
    candidates.append(values[-1])
    best_threshold, best_correct = candidates[0], -1
    for threshold in candidates:
        correct = sum(d <= threshold for d in same) + sum(d > threshold for d in different)
        if correct > best_correct:
            best_threshold, best_correct = threshold, correct
    return Separation(
        threshold=best_threshold,
        accuracy=best_correct / len(distances),
        auc=auc,
        same_count=len(same),
        different_count=len(different),
    )
