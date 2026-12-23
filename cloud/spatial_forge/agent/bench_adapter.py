"""Decoupled adapter bridging optional `agent-bench` package without polluting core domain modules.

Uses an explicit protocol port + clean scoped import fallback (or pre-baked offline report
fallback when `agent-bench` is not co-located), avoiding hardcoded `sys.path` mutations inside
store/routing/blueprint modules.
"""

from __future__ import annotations

import importlib
import json
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from spatial_forge.contracts_loader import resolve_repo_root

from .store_repo import PAGES_BASE_URL, SpatialForgeAPIError, resolve_docs_dir

BenchRunnerFn = Callable[..., dict[str, Any]]


@contextmanager
def _scoped_sys_path(entry: Path) -> Iterator[None]:
    entry_str = str(entry)
    added = entry_str not in sys.path
    if added:
        sys.path.insert(0, entry_str)
    try:
        yield
    finally:
        if added and entry_str in sys.path:
            sys.path.remove(entry_str)


def _read_offline_demo_fallback(root_docs: Path, provider: str) -> dict[str, Any]:
    path = root_docs / "bench" / "reports" / "offline_demo" / f"{provider}_report.json"
    if not path.exists():
        raise SpatialForgeAPIError(f"Offline Agent Bench report not found for provider '{provider}'.")
    raw = json.loads(path.read_text(encoding="utf-8"))
    m = raw.get("metrics", {})
    return {
        "report_id": raw.get("report_id"),
        "dataset_version": raw.get("dataset_version"),
        "provider_id": raw.get("provider", {}).get("provider_id", provider),
        "model_name": raw.get("provider", {}).get("model_name", ""),
        "is_simulated": raw.get("is_simulated", True),
        "result_badge": raw.get("result_badge", "SIMULATED OFFLINE BASELINE"),
        "action_mode": raw.get("action_mode", "vision_only"),
        "disclaimer": raw.get("disclaimer", ""),
        "samples_evaluated": len(raw.get("sample_results", [])),
        "episodes_evaluated": len(raw.get("episode_results", [])),
        "metrics": {
            "overall_accuracy": m.get("overall_accuracy", 0.0),
            "grounding_mean_iou": m.get("grounding_mean_iou", 0.0),
            "click_success_rate": m.get("click_success_rate", 0.0),
            "navigation_success_rate": m.get("navigation_success_rate", 0.0),
            "spl": m.get("spl", 0.0),
            "average_steps_all": m.get("average_steps_all", 0.0),
            "repeated_action_rate": m.get("repeated_action_rate", 0.0),
            "total_tokens": m.get("total_tokens", 0),
        },
        "hybrid_mcp": m.get("hybrid_mcp"),
        "workbench_url": f"{PAGES_BASE_URL}/bench/",
    }


def run_spatial_bench_action(
    docs_dir: Path | str | None = None,
    *,
    provider: str = "mock_hybrid_mcp",
    mode: str | None = None,
    max_samples: int = 24,
    max_episodes: int = 6,
    seed: int = 20261219,
    runner_override: BenchRunnerFn | None = None,
) -> dict[str, Any]:
    """Execute deterministic zero-key offline SpatialForge Agent Bench via isolated adapter."""
    if not provider.startswith("mock_"):
        raise SpatialForgeAPIError(
            "MCP/CLI offline bench tool only allows deterministic zero-key 'mock_*' providers "
            "(mock_hybrid_mcp, mock_oracle_noisy, mock_loop_prone, mock_center_bias). "
            "For paid live API runs, invoke spatialforge-bench CLI directly with --allow-live-api."
        )

    if runner_override is not None:
        return runner_override(
            docs_dir=docs_dir,
            provider=provider,
            mode=mode,
            max_samples=max_samples,
            max_episodes=max_episodes,
            seed=seed,
        )

    root_docs = resolve_docs_dir(docs_dir)
    repo_root = resolve_repo_root(root_docs)
    bench_pkg_root = repo_root / "agent-bench"
    dataset_dir = root_docs / "bench" / "datasets" / "v1.0.0"

    if not dataset_dir.exists():
        raise SpatialForgeAPIError(f"Agent Bench dataset v1.0.0 not found at {dataset_dir}")

    if not bench_pkg_root.exists():
        return _read_offline_demo_fallback(root_docs, provider)

    with _scoped_sys_path(bench_pkg_root):
        providers_mod = importlib.import_module("spatialforge_bench.providers")
        runner_mod = importlib.import_module("spatialforge_bench.runner")
        schemas_mod = importlib.import_module("spatialforge_bench.schemas")

    eval_mode = (
        schemas_mod.EvalActionMode(mode)
        if mode
        else (
            schemas_mod.EvalActionMode.HYBRID_MCP
            if provider == "mock_hybrid_mcp"
            else schemas_mod.EvalActionMode.VISION_ONLY
        )
    )
    policy = schemas_mod.BudgetPolicy(
        enable_live_api=False,
        max_requests=max(50, max_samples + max_episodes * 15),
    )
    prov, budget = providers_mod.create_provider(provider, policy, seed=seed)
    report = runner_mod.run_benchmark(
        dataset_dir,
        prov,
        budget,
        run_seed=seed,
        max_samples=max_samples,
        max_episodes=max_episodes,
        action_mode=eval_mode,
    )
    m = report.metrics
    out: dict[str, Any] = {
        "report_id": report.report_id,
        "dataset_version": report.dataset_version,
        "provider_id": report.provider.provider_id,
        "model_name": report.provider.model_name,
        "is_simulated": report.is_simulated,
        "result_badge": report.result_badge,
        "action_mode": eval_mode.value,
        "disclaimer": report.disclaimer,
        "samples_evaluated": len(report.sample_results),
        "episodes_evaluated": len(report.episode_results),
        "metrics": {
            "overall_accuracy": m.overall_accuracy,
            "grounding_mean_iou": m.grounding_mean_iou,
            "click_success_rate": m.click_success_rate,
            "navigation_success_rate": m.navigation_success_rate,
            "spl": m.spl,
            "average_steps_all": m.average_steps_all,
            "repeated_action_rate": m.repeated_action_rate,
            "total_tokens": m.total_tokens,
        },
        "workbench_url": f"{PAGES_BASE_URL}/bench/",
    }
    if m.hybrid_mcp is not None:
        out["hybrid_mcp"] = m.hybrid_mcp.model_dump(mode="json")
    return out
