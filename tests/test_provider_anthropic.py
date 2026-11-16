"""Tests for the Claude API provider, with a fake SDK client."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel

from opportunity_engine.config import Prices, load_run_config
from opportunity_engine.providers.anthropic import MAX_TOKENS, AnthropicLLMProvider
from opportunity_engine.providers.base import LLMError

FIXTURES = Path(__file__).parent / "fixtures"


class Answer(BaseModel):
    text: str


class FakeMessages:
    """Records the request and returns a prepared response, or raises a prepared error."""

    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.requests: list[dict[str, Any]] = []

    def parse(self, **request: Any) -> Any:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return self.response


def make_response(
    parsed: Any = None,
    stop_reason: str = "end_turn",
    input_tokens: int = 1000,
    output_tokens: int = 100,
    cache_creation: int | None = None,
    cache_read: int | None = None,
) -> Any:
    usage = SimpleNamespace(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_creation_input_tokens=cache_creation,
        cache_read_input_tokens=cache_read,
    )
    return SimpleNamespace(parsed_output=parsed, stop_reason=stop_reason, usage=usage)


@pytest.fixture
def prices() -> Prices:
    return load_run_config(FIXTURES / "run.yaml").prices


def make_provider(prices: Prices, messages: FakeMessages) -> AnthropicLLMProvider:
    return AnthropicLLMProvider("unused-key", prices, client=SimpleNamespace(messages=messages))


def test_complete_returns_parsed_answer_and_usage(prices: Prices) -> None:
    messages = FakeMessages(make_response(Answer(text="hello")))
    provider = make_provider(prices, messages)

    answer, usage = provider.complete("instructions", "page text", Answer, "fake-large", "medium")

    assert answer == Answer(text="hello")
    assert usage.calls == 1
    assert usage.cached_calls == 0
    assert usage.input_tokens == 1000
    assert usage.output_tokens == 100
    assert usage.cost_usd == pytest.approx((1000 * 3.0 + 100 * 15.0) / 1_000_000)
    assert usage.seconds >= 0.0


def test_complete_sends_system_user_schema_and_effort(prices: Prices) -> None:
    messages = FakeMessages(make_response(Answer(text="hello")))
    provider = make_provider(prices, messages)

    provider.complete("instructions", "page text", Answer, "fake-large", "medium")

    assert messages.requests == [
        {
            "model": "fake-large",
            "max_tokens": MAX_TOKENS,
            "system": "instructions",
            "messages": [{"role": "user", "content": "page text"}],
            "output_format": Answer,
            "output_config": {"effort": "medium"},
        }
    ]


def test_complete_without_effort_sends_no_output_config(prices: Prices) -> None:
    messages = FakeMessages(make_response(Answer(text="hello")))
    provider = make_provider(prices, messages)

    provider.complete("instructions", "page text", Answer, "fake-large", None)

    assert "output_config" not in messages.requests[0]


def test_usage_counts_prompt_cache_tokens_as_input(prices: Prices) -> None:
    response = make_response(
        Answer(text="hello"), input_tokens=100, cache_creation=200, cache_read=300
    )
    provider = make_provider(prices, FakeMessages(response))

    _, usage = provider.complete("instructions", "page text", Answer, "fake-large", None)

    assert usage.input_tokens == 600


@pytest.mark.parametrize(
    ("stop_reason", "message"),
    [("refusal", "refused the request"), ("max_tokens", "was cut off")],
)
def test_unusable_answer_raises_with_usage(prices: Prices, stop_reason: str, message: str) -> None:
    response = make_response(Answer(text="partial"), stop_reason=stop_reason)
    provider = make_provider(prices, FakeMessages(response))

    with pytest.raises(LLMError, match=message) as raised:
        provider.complete("instructions", "page text", Answer, "fake-large", None)

    assert raised.value.usage.calls == 1
    assert raised.value.usage.input_tokens == 1000
    assert raised.value.usage.cost_usd > 0.0


def test_missing_parsed_answer_raises(prices: Prices) -> None:
    provider = make_provider(prices, FakeMessages(make_response(parsed=None)))

    with pytest.raises(LLMError, match="no parsed answer"):
        provider.complete("instructions", "page text", Answer, "fake-large", None)


def test_answer_that_does_not_fit_the_schema_raises(prices: Prices) -> None:
    try:
        Answer.model_validate({})
    except ValueError as error:
        validation_error = error
    provider = make_provider(prices, FakeMessages(error=validation_error))

    with pytest.raises(LLMError, match="does not fit the schema") as raised:
        provider.complete("instructions", "page text", Answer, "fake-large", None)

    assert raised.value.usage.calls == 0


def test_api_errors_are_not_caught(prices: Prices) -> None:
    provider = make_provider(prices, FakeMessages(error=RuntimeError("authentication failed")))

    with pytest.raises(RuntimeError, match="authentication failed"):
        provider.complete("instructions", "page text", Answer, "fake-large", None)
