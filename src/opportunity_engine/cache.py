"""On-disk cache for search results and LLM responses, shared by all runs."""

import hashlib
import json
import os
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from opportunity_engine.models import SearchQuery

SEARCH_NAMESPACE = "search"
LLM_NAMESPACE = "llm"


def search_key(provider: str, query: SearchQuery) -> dict[str, Any]:
    """Return the cache key of a search call.

    The key holds only what changes the results. The search pass, the cluster id and the
    purpose are left out, so the same query from two clusters shares one entry.
    """
    start = query.start_published_date
    return {
        "provider": provider,
        "text": query.text,
        "include_domains": sorted(query.include_domains),
        "start_published_date": start.isoformat() if start is not None else None,
        "num_results": query.num_results,
    }


def llm_key(
    model: str, effort: str | None, system: str, user: str, schema: type[BaseModel]
) -> dict[str, Any]:
    """Return the cache key of an LLM call.

    The JSON schema of the response model is part of the key, so a changed response
    model does not match an entry stored in the old shape.
    """
    return {
        "model": model,
        "effort": effort,
        "system": system,
        "user": user,
        "schema": schema.model_json_schema(),
    }


def _digest(key: Mapping[str, Any]) -> str:
    canonical = json.dumps(key, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class DiskCache:
    """Stores one JSON file per entry under `root/<namespace>/`.

    Each file holds the key next to the value. Keys and values must be JSON-serializable.
    The cache is safe to use from several threads.
    """

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, namespace: str, key: Mapping[str, Any]) -> Path:
        return self.root / namespace / f"{_digest(key)}.json"

    def get(self, namespace: str, key: Mapping[str, Any]) -> Any | None:
        """Return the cached value, or None when the entry is missing or unreadable."""
        try:
            entry = json.loads(self._path(namespace, key).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(entry, dict) or "value" not in entry:
            return None
        return entry["value"]

    def put(self, namespace: str, key: Mapping[str, Any], value: Any) -> None:
        """Store a value. The file is written under a temporary name and then renamed."""
        path = self._path(namespace, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.stem}.{uuid.uuid4().hex}.tmp")
        temp.write_text(json.dumps({"key": key, "value": value}), encoding="utf-8")
        os.replace(temp, path)
