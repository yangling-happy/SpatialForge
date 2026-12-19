"""Unified OpenAI-compatible Multimodal Vision Provider (OpenAI, Zhipu GLM, MiniMax, Qwen-VL, Local vLLM/Ollama)."""

from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx

from ..schemas import ModelRequest, ModelResponse, ProviderConfig, ProviderKind
from ..tasks import parse_model_json
from .base import BudgetController, ModelProvider

SYSTEM_PROMPT = (
    "You are a precise visual-spatial reasoning and GUI grounding assistant. "
    "Analyze ONLY the provided image(s) and return strictly valid JSON matching the requested schema. "
    "Do not wrap explanations outside JSON."
)


def _encode_image_data_uri(image_path: str) -> str:
    raw = Path(image_path).read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _estimate_tokens(text: str, image_count: int = 0) -> int:
    # Conservative fallback estimate when an OpenAI-compatible endpoint omits `usage`
    return max(1, len(text) // 4) + image_count * 256


class OpenAICompatibleVisionProvider(ModelProvider):
    """HTTP/SSE client for OpenAI-compatible multimodal chat completions endpoints.

    Works seamlessly with:
    - OpenAI (`https://api.openai.com/v1`)
    - Zhipu GLM Vision (`https://open.bigmodel.cn/api/paas/v4`)
    - MiniMax Multimodal (`https://api.minimax.io/v1`)
    - Alibaba DashScope Qwen-VL (`https://dashscope.aliyuncs.com/compatible-mode/v1`)
    - Local vLLM / Ollama / llama.cpp (`http://127.0.0.1:8000/v1`, `http://127.0.0.1:11434/v1`)
    """

    def __init__(
        self,
        config: ProviderConfig,
        budget: BudgetController,
        api_key: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        super().__init__(config, budget)
        self.base_url = (config.base_url or "https://api.openai.com/v1").rstrip("/")
        self.api_key = api_key or (os.environ.get(config.api_key_env, "") if config.api_key_env else "")
        if config.provider_kind == ProviderKind.LIVE_API and not self.api_key and transport is None:
            env_hint = config.api_key_env or "OPENAI_API_KEY"
            raise ValueError(
                f"API key missing for live provider '{config.provider_id}'. "
                f"Set environment variable {env_hint} or pass api_key explicitly."
            )
        self._transport = transport

    def _build_payload(self, request: ModelRequest) -> dict[str, Any]:
        content: list[dict[str, Any]] = [{"type": "text", "text": request.prompt_text}]
        for img_path in request.image_paths:
            if Path(img_path).exists():
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": _encode_image_data_uri(img_path)},
                    }
                )
        payload: dict[str, Any] = {
            "model": self.config.model_name,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "stream": self.config.stream,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": content},
            ],
        }
        if self.config.stream and self.config.extra_params.get("include_usage", True):
            payload["stream_options"] = {"include_usage": True}
        for k, v in self.config.extra_params.items():
            if k not in {"include_usage"}:
                payload[k] = v
        return payload

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _call(self, request: ModelRequest) -> ModelResponse:
        url = f"{self.base_url}/chat/completions"
        payload = self._build_payload(request)
        t0 = time.perf_counter()

        try:
            with httpx.Client(
                timeout=self.budget.policy.timeout_sec,
                transport=self._transport,
            ) as client:
                if self.config.stream:
                    return self._call_streaming(client, url, payload, request, t0)
                return self._call_non_streaming(client, url, payload, request, t0)
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return ModelResponse(
                raw_text="",
                parsed={},
                ttft_ms=None,
                latency_ms=round(elapsed_ms, 2),
                is_simulated=False,
                error=f"{type(exc).__name__}: {exc}",
            )

    def _call_streaming(
        self,
        client: httpx.Client,
        url: str,
        payload: dict[str, Any],
        request: ModelRequest,
        t0: float,
    ) -> ModelResponse:
        chunks: list[str] = []
        ttft_ms: float | None = None
        prompt_tokens = 0
        completion_tokens = 0
        total_tokens = 0

        with client.stream("POST", url, headers=self._headers(), json=payload) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line:
                    continue
                if line.startswith("data:"):
                    data_str = line[5:].strip()
                else:
                    continue
                if data_str == "[DONE]":
                    break
                try:
                    event = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                if isinstance(event.get("usage"), dict):
                    usage = event["usage"]
                    prompt_tokens = int(usage.get("prompt_tokens", prompt_tokens) or 0)
                    completion_tokens = int(usage.get("completion_tokens", completion_tokens) or 0)
                    total_tokens = int(usage.get("total_tokens", prompt_tokens + completion_tokens) or 0)
                choices = event.get("choices") or []
                if choices:
                    delta = choices[0].get("delta") or {}
                    piece = delta.get("content")
                    if piece:
                        if ttft_ms is None:
                            ttft_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        chunks.append(str(piece))

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        raw_text = "".join(chunks).strip()
        usage_est = False
        if total_tokens == 0:
            usage_est = True
            prompt_tokens = _estimate_tokens(request.prompt_text, len(request.image_paths))
            completion_tokens = _estimate_tokens(raw_text, 0)
            total_tokens = prompt_tokens + completion_tokens

        return ModelResponse(
            raw_text=raw_text,
            parsed=parse_model_json(raw_text),
            ttft_ms=ttft_ms,
            latency_ms=elapsed_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            usage_estimated=usage_est,
            is_simulated=False,
        )

    def _call_non_streaming(
        self,
        client: httpx.Client,
        url: str,
        payload: dict[str, Any],
        request: ModelRequest,
        t0: float,
    ) -> ModelResponse:
        resp = client.post(url, headers=self._headers(), json=payload)
        resp.raise_for_status()
        data = resp.json()
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        choices = data.get("choices") or []
        raw_text = ""
        if choices:
            msg = choices[0].get("message") or {}
            content = msg.get("content")
            if isinstance(content, str):
                raw_text = content.strip()
            elif isinstance(content, list):
                raw_text = "".join(
                    str(part.get("text", "")) for part in content if isinstance(part, dict)
                ).strip()

        usage = data.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens", 0) or 0)
        completion_tokens = int(usage.get("completion_tokens", 0) or 0)
        total_tokens = int(usage.get("total_tokens", prompt_tokens + completion_tokens) or 0)
        usage_est = False
        if total_tokens == 0:
            usage_est = True
            prompt_tokens = _estimate_tokens(request.prompt_text, len(request.image_paths))
            completion_tokens = _estimate_tokens(raw_text, 0)
            total_tokens = prompt_tokens + completion_tokens

        return ModelResponse(
            raw_text=raw_text,
            parsed=parse_model_json(raw_text),
            ttft_ms=None,
            latency_ms=elapsed_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            usage_estimated=usage_est,
            is_simulated=False,
        )
