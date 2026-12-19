"""Abstract ModelProvider contract and thread-safe BudgetController."""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import Any, Iterator

from ..schemas import BudgetPolicy, ModelRequest, ModelResponse, ProviderConfig, ProviderKind


class LiveAPIOptInError(RuntimeError):
    """Raised when a live external/local model is invoked without explicit opt-in."""


class BudgetExceededError(RuntimeError):
    """Raised when request, token, or USD cost limits would be exceeded."""


class BudgetController:
    """Thread-safe concurrency limiter and request/token/cost budget enforcer."""

    def __init__(self, policy: BudgetPolicy) -> None:
        self.policy = policy
        self._lock = threading.Lock()
        self._sem = threading.BoundedSemaphore(policy.max_concurrency)
        self.requests_used = 0
        self.prompt_tokens_used = 0
        self.completion_tokens_used = 0
        self.total_tokens_used = 0
        self.cost_used_usd = 0.0

    @contextmanager
    def acquire_slot(self, provider_kind: ProviderKind) -> Iterator[None]:
        if provider_kind in (ProviderKind.LIVE_API, ProviderKind.LOCAL_MODEL) and not self.policy.enable_live_api:
            raise LiveAPIOptInError(
                f"Provider kind '{provider_kind.value}' requires explicit live-model opt-in "
                "(--allow-live-api / BudgetPolicy(enable_live_api=True)). "
                "Default mode runs offline zero-key simulated baselines only."
            )

        with self._lock:
            if self.requests_used >= self.policy.max_requests:
                raise BudgetExceededError(
                    f"Request budget exceeded: {self.requests_used}/{self.policy.max_requests}"
                )
            if self.total_tokens_used >= self.policy.max_total_tokens:
                raise BudgetExceededError(
                    f"Token budget exceeded: {self.total_tokens_used}/{self.policy.max_total_tokens}"
                )
            if self.policy.max_cost_usd > 0 and self.cost_used_usd >= self.policy.max_cost_usd:
                raise BudgetExceededError(
                    f"Cost budget exceeded: ${self.cost_used_usd:.4f}/${self.policy.max_cost_usd:.4f}"
                )
            self.requests_used += 1

        self._sem.acquire()
        try:
            yield
        finally:
            self._sem.release()

    def record_usage(self, prompt_tokens: int, completion_tokens: int) -> float:
        total = max(0, int(prompt_tokens)) + max(0, int(completion_tokens))
        cost = (
            (max(0, int(prompt_tokens)) / 1_000_000.0) * self.policy.input_cost_per_1m_usd
            + (max(0, int(completion_tokens)) / 1_000_000.0) * self.policy.output_cost_per_1m_usd
        )
        with self._lock:
            self.prompt_tokens_used += max(0, int(prompt_tokens))
            self.completion_tokens_used += max(0, int(completion_tokens))
            self.total_tokens_used += total
            self.cost_used_usd += cost
        return cost

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "requests_used": self.requests_used,
                "max_requests": self.policy.max_requests,
                "max_concurrency": self.policy.max_concurrency,
                "prompt_tokens_used": self.prompt_tokens_used,
                "completion_tokens_used": self.completion_tokens_used,
                "total_tokens_used": self.total_tokens_used,
                "max_total_tokens": self.policy.max_total_tokens,
                "cost_used_usd": round(self.cost_used_usd, 6),
                "max_cost_usd": self.policy.max_cost_usd,
                "live_api_enabled": self.policy.enable_live_api,
            }


class ModelProvider(ABC):
    """Unified interface for all VLM and offline baseline providers."""

    def __init__(self, config: ProviderConfig, budget: BudgetController) -> None:
        self.config = config
        self.budget = budget

    @property
    def is_simulated(self) -> bool:
        return self.config.provider_kind == ProviderKind.SIMULATED_OFFLINE

    def infer(self, request: ModelRequest) -> ModelResponse:
        with self.budget.acquire_slot(self.config.provider_kind):
            resp = self._call(request)
            cost = self.budget.record_usage(resp.prompt_tokens, resp.completion_tokens)
            if resp.estimated_cost_usd == 0.0 and cost > 0.0:
                resp.estimated_cost_usd = round(cost, 6)
            return resp

    @abstractmethod
    def _call(self, request: ModelRequest) -> ModelResponse:
        """Execute a single inference call under an acquired budget/concurrency slot."""
