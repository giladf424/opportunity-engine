"""Embedding provider that runs a local model through fastembed."""

from pathlib import Path
from typing import Any


class FastembedProvider:
    """Embeds texts on the CPU. The model is loaded on the first call.

    The first load downloads the model into `cache_dir`. `model` replaces the fastembed
    model in tests.
    """

    def __init__(self, model_name: str, cache_dir: Path | None = None, model: Any = None) -> None:
        self._model_name = model_name
        self._cache_dir = cache_dir
        self._model = model

    def _load(self) -> Any:
        if self._model is None:
            from fastembed import TextEmbedding

            cache_dir = str(self._cache_dir) if self._cache_dir is not None else None
            self._model = TextEmbedding(model_name=self._model_name, cache_dir=cache_dir)
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per text, in the order of the texts."""
        if not texts:
            return []
        return [[float(value) for value in vector] for vector in self._load().embed(texts)]
