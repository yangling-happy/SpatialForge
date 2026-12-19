"""Unified ModelProvider abstractions and budget/concurrency guardrails."""

from .base import BudgetController, BudgetExceededError, LiveAPIOptInError, ModelProvider
from .mock import CenterBiasHeuristicProvider, LoopProneSimulatedProvider, NoisySpatialSimulatedProvider
from .openai_compat import OpenAICompatibleVisionProvider
from .presets import PROVIDER_PRESETS, create_provider, list_provider_presets

__all__ = [
    "BudgetController",
    "BudgetExceededError",
    "LiveAPIOptInError",
    "ModelProvider",
    "OpenAICompatibleVisionProvider",
    "NoisySpatialSimulatedProvider",
    "CenterBiasHeuristicProvider",
    "LoopProneSimulatedProvider",
    "PROVIDER_PRESETS",
    "create_provider",
    "list_provider_presets",
]
