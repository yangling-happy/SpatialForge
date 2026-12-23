"""Named provider presets for OpenAI, Zhipu GLM, MiniMax, Qwen-VL, Local Models, and Offline Mocks."""

from __future__ import annotations

import os
from typing import Any

import httpx

from ..schemas import BudgetPolicy, ProviderConfig, ProviderKind
from .base import BudgetController, ModelProvider
from .mock import (
    CenterBiasHeuristicProvider,
    HybridMcpSimulatedProvider,
    LoopProneSimulatedProvider,
    NoisySpatialSimulatedProvider,
)
from .openai_compat import OpenAICompatibleVisionProvider

PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    # --- Offline Zero-Key Simulated Baselines (is_simulated = True) ---
    "mock_hybrid_mcp": {
        "display_name": "[SIMULATED] Hybrid Vision + MCP Agent",
        "provider_kind": ProviderKind.SIMULATED_OFFLINE,
        "model_name": "sim-hybrid-vision-mcp-v1",
        "base_url": None,
        "api_key_env": None,
        "stream": False,
        "class": HybridMcpSimulatedProvider,
    },
    "mock_oracle_noisy": {
        "display_name": "[SIMULATED] Perturbed Spatial Baseline",
        "provider_kind": ProviderKind.SIMULATED_OFFLINE,
        "model_name": "sim-spatial-perturbed-v1",
        "base_url": None,
        "api_key_env": None,
        "stream": False,
        "class": NoisySpatialSimulatedProvider,
    },
    "mock_loop_prone": {
        "display_name": "[SIMULATED] Loop-Prone Agent Baseline",
        "provider_kind": ProviderKind.SIMULATED_OFFLINE,
        "model_name": "sim-loop-prone-v1",
        "base_url": None,
        "api_key_env": None,
        "stream": False,
        "class": LoopProneSimulatedProvider,
    },
    "mock_center_bias": {
        "display_name": "[SIMULATED] Center-Bias Blind Heuristic",
        "provider_kind": ProviderKind.SIMULATED_OFFLINE,
        "model_name": "sim-center-heuristic-v1",
        "base_url": None,
        "api_key_env": None,
        "stream": False,
        "class": CenterBiasHeuristicProvider,
    },
    # --- Live Multimodal Model Providers (Explicit --allow-live-api Required) ---
    "openai": {
        "display_name": "OpenAI-Compatible Vision API",
        "provider_kind": ProviderKind.LIVE_API,
        "model_name": "gpt-4o-mini",
        "base_url": "https://api.openai.com/v1",
        "api_key_env": "OPENAI_API_KEY",
        "stream": True,
        "class": OpenAICompatibleVisionProvider,
    },
    "zhipu_glm": {
        "display_name": "Zhipu GLM Vision (BigModel)",
        "provider_kind": ProviderKind.LIVE_API,
        "model_name": "glm-4v-plus",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "api_key_env": "ZHIPU_API_KEY",
        "stream": True,
        "class": OpenAICompatibleVisionProvider,
    },
    "minimax": {
        "display_name": "MiniMax Multimodal API",
        "provider_kind": ProviderKind.LIVE_API,
        "model_name": "MiniMax-Text-01",
        "base_url": "https://api.minimax.io/v1",
        "api_key_env": "MINIMAX_API_KEY",
        "stream": True,
        "class": OpenAICompatibleVisionProvider,
    },
    "qwen_vl": {
        "display_name": "Alibaba Qwen-VL (DashScope Compatible)",
        "provider_kind": ProviderKind.LIVE_API,
        "model_name": "qwen2.5-vl-72b-instruct",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key_env": "DASHSCOPE_API_KEY",
        "stream": True,
        "class": OpenAICompatibleVisionProvider,
    },
    "local_vllm": {
        "display_name": "Local OpenAI-Compatible Server (vLLM / llama.cpp)",
        "provider_kind": ProviderKind.LOCAL_MODEL,
        "model_name": "Qwen/Qwen2.5-VL-7B-Instruct",
        "base_url": "http://127.0.0.1:8000/v1",
        "api_key_env": "LOCAL_VLM_API_KEY",
        "stream": True,
        "class": OpenAICompatibleVisionProvider,
    },
    "local_ollama": {
        "display_name": "Local Ollama Vision Server",
        "provider_kind": ProviderKind.LOCAL_MODEL,
        "model_name": "qwen2.5vl:7b",
        "base_url": "http://127.0.0.1:11434/v1",
        "api_key_env": None,
        "stream": True,
        "class": OpenAICompatibleVisionProvider,
    },
}


def list_provider_presets() -> list[dict[str, Any]]:
    rows = []
    for key, spec in PROVIDER_PRESETS.items():
        rows.append(
            {
                "provider_id": key,
                "display_name": spec["display_name"],
                "provider_kind": spec["provider_kind"].value,
                "default_model": spec["model_name"],
                "default_base_url": spec["base_url"],
                "api_key_env": spec["api_key_env"],
            }
        )
    return rows


def create_provider(
    provider_id: str,
    budget_policy: BudgetPolicy | None = None,
    *,
    model_name: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    stream: bool | None = None,
    seed: int = 20261219,
    transport: httpx.BaseTransport | None = None,
) -> tuple[ModelProvider, BudgetController]:
    if provider_id not in PROVIDER_PRESETS:
        raise ValueError(f"Unknown provider '{provider_id}'. Available: {', '.join(PROVIDER_PRESETS)}")

    spec = PROVIDER_PRESETS[provider_id]
    policy = budget_policy or BudgetPolicy()
    controller = BudgetController(policy)

    env_base_override = os.environ.get(f"{provider_id.upper()}_BASE_URL")
    resolved_base = base_url or env_base_override or spec["base_url"]
    cfg = ProviderConfig(
        provider_id=provider_id,
        display_name=spec["display_name"],
        provider_kind=spec["provider_kind"],
        model_name=model_name or spec["model_name"],
        base_url=resolved_base,
        api_key_env=spec["api_key_env"],
        stream=spec["stream"] if stream is None else stream,
        seed=seed,
    )
    cls = spec["class"]
    if cls is OpenAICompatibleVisionProvider:
        provider: ModelProvider = cls(cfg, controller, api_key=api_key, transport=transport)
    else:
        provider = cls(cfg, controller)
    return provider, controller
