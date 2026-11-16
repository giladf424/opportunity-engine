"""LLM provider for the Claude API."""

import time
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError

from opportunity_engine.config import Prices
from opportunity_engine.costs import llm_cost
from opportunity_engine.models import Usage
from opportunity_engine.providers.base import LLMError

MAX_TOKENS = 16000
MAX_RETRIES = 5


class AnthropicLLMProvider:
    """Calls the Messages API with structured outputs.

    API errors such as a wrong key or a rate limit that outlasts the retries are not
    caught. `client` replaces the SDK client in tests.
    """

    def __init__(self, api_key: str, prices: Prices, client: Any = None) -> None:
        self._prices = prices
        self._client = (
            client
            if client is not None
            else anthropic.Anthropic(api_key=api_key, max_retries=MAX_RETRIES)
        )

    def complete[T: BaseModel](
        self, system: str, user: str, schema: type[T], model: str, effort: str | None
    ) -> tuple[T, Usage]:
        """Return the parsed answer and the usage. A missing answer raises LLMError."""
        request: dict[str, Any] = {
            "model": model,
            "max_tokens": MAX_TOKENS,
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "output_format": schema,
        }
        if effort is not None:
            request["output_config"] = {"effort": effort}

        start = time.perf_counter()
        try:
            response = self._client.messages.parse(**request)
        except ValidationError as error:
            raise LLMError(f"{model} returned an answer that does not fit the schema") from error
        usage = self._usage(model, response.usage, time.perf_counter() - start)

        if response.stop_reason == "refusal":
            raise LLMError(f"{model} refused the request", usage)
        if response.stop_reason == "max_tokens":
            raise LLMError(f"{model} was cut off at {MAX_TOKENS} output tokens", usage)
        parsed = response.parsed_output
        if not isinstance(parsed, schema):
            raise LLMError(f"{model} returned no parsed answer", usage)
        return parsed, usage

    def _usage(self, model: str, reported: Any, seconds: float) -> Usage:
        """Build the usage of one call. Tokens written to or read from the prompt cache
        count as input tokens."""
        input_tokens = (
            reported.input_tokens
            + (reported.cache_creation_input_tokens or 0)
            + (reported.cache_read_input_tokens or 0)
        )
        return Usage(
            calls=1,
            input_tokens=input_tokens,
            output_tokens=reported.output_tokens,
            cost_usd=llm_cost(self._prices, model, input_tokens, reported.output_tokens),
            seconds=seconds,
        )
