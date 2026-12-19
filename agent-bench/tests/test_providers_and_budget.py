"""Tests for ModelProvider presets, explicit live-API opt-in gate, budget/concurrency limits, and HTTP/SSE transport."""

from __future__ import annotations

import json
import threading
import time

import httpx
import pytest

from spatialforge_bench.providers import (
    BudgetExceededError,
    LiveAPIOptInError,
    create_provider,
    list_provider_presets,
)
from spatialforge_bench.schemas import BudgetPolicy, ModelRequest, TaskType


def test_all_required_provider_presets_exist() -> None:
    ids = {p["provider_id"] for p in list_provider_presets()}
    for required in (
        "openai",
        "zhipu_glm",
        "minimax",
        "qwen_vl",
        "local_vllm",
        "local_ollama",
        "mock_oracle_noisy",
        "mock_loop_prone",
        "mock_center_bias",
    ):
        assert required in ids


@pytest.mark.parametrize("provider_id", ["openai", "zhipu_glm", "minimax", "qwen_vl", "local_vllm"])
def test_live_providers_blocked_without_explicit_opt_in(provider_id: str) -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"choices": []}))
    provider, _ = create_provider(
        provider_id,
        BudgetPolicy(enable_live_api=False),
        api_key="test-key",
        transport=transport,
    )
    req = ModelRequest(sample_id="s0", task_type=TaskType.SPATIAL_RELATION, prompt_text="test")
    with pytest.raises(LiveAPIOptInError):
        provider.infer(req)


def test_openai_compatible_streaming_measures_ttft_usage_and_cost() -> None:
    captured_headers = {}
    captured_body = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(request.headers))
        captured_body.update(json.loads(request.content.decode("utf-8")))
        sse = (
            'data: {"choices":[{"delta":{"content":"{\\"action\\": "}}]}\n\n'
            'data: {"choices":[{"delta":{"content":"\\"turn_right\\"}"}}]}\n\n'
            'data: {"choices":[],"usage":{"prompt_tokens":420,"completion_tokens":12,"total_tokens":432}}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, text=sse, headers={"content-type": "text/event-stream"})

    policy = BudgetPolicy(
        enable_live_api=True,
        max_requests=5,
        max_total_tokens=10_000,
        max_cost_usd=1.0,
        input_cost_per_1m_usd=1.0,
        output_cost_per_1m_usd=2.0,
    )
    provider, budget = create_provider(
        "zhipu_glm",
        policy,
        api_key="zhipu-demo-key",
        stream=True,
        transport=httpx.MockTransport(handler),
    )
    resp = provider.infer(
        ModelRequest(sample_id="s1", task_type=TaskType.NAVIGATION_NEXT_STEP, prompt_text="Next action?")
    )

    assert not resp.is_simulated
    assert resp.error is None
    assert resp.parsed == {"action": "turn_right"}
    assert resp.ttft_ms is not None and resp.ttft_ms >= 0.0
    assert resp.total_tokens == 432
    assert resp.estimated_cost_usd > 0.0
    assert captured_headers.get("authorization") == "Bearer zhipu-demo-key"
    assert captured_body["model"] == "glm-4v-plus"
    assert budget.snapshot()["requests_used"] == 1
    assert budget.snapshot()["total_tokens_used"] == 432


def test_budget_controller_enforces_request_token_cost_and_concurrency_caps() -> None:
    # 1. Request cap
    p_req, _ = create_provider("mock_center_bias", BudgetPolicy(max_requests=2))
    r = ModelRequest(sample_id="s", task_type=TaskType.SPATIAL_RELATION, prompt_text="q", choices=["left", "right"])
    p_req.infer(r)
    p_req.infer(r)
    with pytest.raises(BudgetExceededError):
        p_req.infer(r)

    # 2. Token cap on live provider
    def tok_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"answer": "left"}'}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 20, "total_tokens": 140},
            },
        )

    p_tok, _ = create_provider(
        "qwen_vl",
        BudgetPolicy(enable_live_api=True, max_requests=10, max_total_tokens=120),
        api_key="test",
        stream=False,
        transport=httpx.MockTransport(tok_handler),
    )
    p_tok.infer(r)  # consumes 140 >= 120
    with pytest.raises(BudgetExceededError):
        p_tok.infer(r)

    # 3. Concurrency cap
    active = 0
    max_seen = 0
    lock = threading.Lock()

    def slow_handler(_req: httpx.Request) -> httpx.Response:
        nonlocal active, max_seen
        with lock:
            active += 1
            max_seen = max(max_seen, active)
        time.sleep(0.03)
        with lock:
            active -= 1
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"answer": "left"}'}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            },
        )

    p_conc, _ = create_provider(
        "minimax",
        BudgetPolicy(enable_live_api=True, max_requests=10, max_concurrency=2),
        api_key="test",
        stream=False,
        transport=httpx.MockTransport(slow_handler),
    )
    threads = [threading.Thread(target=p_conc.infer, args=(r,)) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert max_seen <= 2
