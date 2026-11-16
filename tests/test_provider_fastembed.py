"""Tests for the fastembed provider, with a fake model."""

from collections.abc import Iterator

from opportunity_engine.providers.fastembed import FastembedProvider


class FakeModel:
    """Returns one vector per text: its length and its number of words."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> Iterator[tuple[int, int]]:
        self.calls.append(texts)
        return ((len(text), len(text.split())) for text in texts)


def test_embed_returns_one_float_vector_per_text() -> None:
    provider = FastembedProvider("fake-embedding", model=FakeModel())

    vectors = provider.embed(["black widgets", "odor"])

    assert vectors == [[13.0, 2.0], [4.0, 1.0]]
    assert all(isinstance(value, float) for vector in vectors for value in vector)


def test_embed_with_no_texts_does_not_load_the_model() -> None:
    model = FakeModel()

    assert FastembedProvider("fake-embedding", model=model).embed([]) == []
    assert model.calls == []
