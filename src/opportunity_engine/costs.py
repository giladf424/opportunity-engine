"""Cost of single calls, usage tracking per stage and the budget check."""

import threading
import time
from collections.abc import Generator
from contextlib import contextmanager

from opportunity_engine.config import Prices
from opportunity_engine.models import RunUsage, StageUsage, Usage

_TOKENS_PER_MTOK = 1_000_000


class BudgetExceededError(Exception):
    """The estimated spend of a run passed its limit."""


def llm_cost(prices: Prices, model: str, input_tokens: int, output_tokens: int) -> float:
    """Return the cost in USD of one LLM call. An unknown model raises KeyError."""
    price = prices.llm[model]
    input_rate = price.input_per_mtok
    output_rate = price.output_per_mtok
    if (
        price.long_prompt_tokens is not None
        and price.long_input_per_mtok is not None
        and price.long_output_per_mtok is not None
        and input_tokens > price.long_prompt_tokens
    ):
        input_rate = price.long_input_per_mtok
        output_rate = price.long_output_per_mtok
    return (input_tokens * input_rate + output_tokens * output_rate) / _TOKENS_PER_MTOK


def search_cost(prices: Prices, provider: str, requests: int = 1) -> float:
    """Return the cost in USD of search requests. An unknown provider raises KeyError."""
    return prices.search[provider] * requests


class UsageTracker:
    """Collects usage and wall time per stage. Safe to use from several threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._usage: dict[str, Usage] = {}
        self._wall: dict[str, float] = {}

    def add(self, stage: str, usage: Usage) -> None:
        """Add the usage of one call to a stage."""
        with self._lock:
            self._usage[stage] = self._usage.get(stage, Usage()) + usage
            self._wall.setdefault(stage, 0.0)

    @contextmanager
    def stage(self, name: str) -> Generator[None]:
        """Measure the wall time of a stage, also when the stage raises."""
        with self._lock:
            self._usage.setdefault(name, Usage())
            self._wall.setdefault(name, 0.0)
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            with self._lock:
                self._wall[name] += elapsed

    def total_cost(self) -> float:
        """Return the estimated spend so far in USD."""
        with self._lock:
            return sum(usage.cost_usd for usage in self._usage.values())

    def check_budget(self, max_cost_usd: float) -> None:
        """Raise BudgetExceededError when the estimated spend is above the limit."""
        spent = self.total_cost()
        if spent > max_cost_usd:
            raise BudgetExceededError(
                f"estimated spend ${spent:.2f} passed the limit of ${max_cost_usd:.2f}"
            )

    def snapshot(self) -> RunUsage:
        """Return the usage per stage, in the order the stages first appeared, and the total."""
        with self._lock:
            stages = {
                name: StageUsage(usage=usage, wall_seconds=self._wall[name])
                for name, usage in self._usage.items()
            }
        total = StageUsage()
        for stage in stages.values():
            total = StageUsage(
                usage=total.usage + stage.usage,
                wall_seconds=total.wall_seconds + stage.wall_seconds,
            )
        return RunUsage(stages=stages, total=total)
