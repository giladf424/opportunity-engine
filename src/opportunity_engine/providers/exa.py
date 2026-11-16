"""Search provider for the Exa API."""

import re
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import urlparse

from exa_py import Exa

from opportunity_engine.config import Prices
from opportunity_engine.costs import search_cost
from opportunity_engine.models import SearchQuery, SearchResult, Usage
from opportunity_engine.providers.base import SearchError

PROVIDER_NAME = "exa"
MAX_ATTEMPTS = 4
_STATUS = re.compile(r"status(?: code)? (\d{3})")


def _domain(url: str) -> str:
    """Return the host of a URL in lower case, without a leading `www.`."""
    host = (urlparse(url).hostname or "").lower()
    return host.removeprefix("www.")


def _published_date(value: str | None) -> date | None:
    """Parse the published date of a result. An empty or unreadable value gives None."""
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


class ExaSearchProvider:
    """Runs one Exa search request per query and asks for the full page text.

    A rate limit or a server error is retried with a growing delay. `client`, `sleep`
    and `now` replace the SDK client, the delay and the clock in tests.
    """

    def __init__(
        self,
        api_key: str,
        prices: Prices,
        client: Any = None,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._prices = prices
        self._client = client if client is not None else Exa(api_key=api_key)
        self._sleep = sleep
        self._now = now

    def search(self, query: SearchQuery) -> tuple[list[SearchResult], Usage]:
        """Return the results that have page text, and the usage of the request."""
        request: dict[str, Any] = {
            "num_results": query.num_results,
            "contents": {"text": True},
        }
        if query.include_domains:
            request["include_domains"] = query.include_domains
        if query.start_published_date is not None:
            request["start_published_date"] = query.start_published_date.isoformat()

        start = time.perf_counter()
        response = self._request(query.text, request)
        seconds = time.perf_counter() - start

        retrieved_at = self._now()
        results = [
            SearchResult(
                url=item.url,
                domain=_domain(item.url),
                title=item.title or "",
                published_date=_published_date(item.published_date),
                retrieved_at=retrieved_at,
                text=item.text,
            )
            for item in response.results
            if getattr(item, "text", None) and _domain(item.url)
        ]
        usage = Usage(calls=1, cost_usd=self._cost(response), seconds=seconds)
        return results, usage

    def _request(self, text: str, request: dict[str, Any]) -> Any:
        """Send the request. Status 429 and 5xx are retried, other errors are not."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                return self._client.search(text, **request)
            except ValueError as error:
                match = _STATUS.search(str(error))
                status = int(match.group(1)) if match else None
                retryable = status == 429 or (status is not None and status >= 500)
                if not retryable or attempt == MAX_ATTEMPTS:
                    raise SearchError(f"Exa search failed: {error}") from error
                self._sleep(float(2 ** (attempt - 1)))
        raise AssertionError("unreachable")

    def _cost(self, response: Any) -> float:
        """Return the cost that Exa reports, or the configured price when it reports none."""
        reported = getattr(response, "cost_dollars", None)
        total = getattr(reported, "total", None)
        if isinstance(total, int | float):
            return float(total)
        return search_cost(self._prices, PROVIDER_NAME)
