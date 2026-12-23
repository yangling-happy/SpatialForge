"""Tests for SpatialForge Agent Bench Hybrid (Vision + SpatialForge MCP) evaluation mode."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from spatialforge_bench.env import MCP_SCHEMA_TOKENS_PER_EPISODE, StoreNavigationEnv
from spatialforge_bench.providers import create_provider
from spatialforge_bench.runner import (
    export_comparison_bundle,
    export_report_artifacts,
    load_dataset,
    run_benchmark,
)
from spatialforge_bench.schemas import BudgetPolicy, EvalActionMode

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET_DIR = REPO_ROOT / "docs" / "bench" / "datasets" / "v1.0.0"


def test_mcp_spatial_tool_is_anti_leakage() -> None:
    """MCP spatial helper inside navigation env must never leak raw scene_id."""
    _, views_by_id, _, episodes = load_dataset(DATASET_DIR)
    nav_views = {vid: (cv.image_filename, cv.camera) for vid, cv in views_by_id.items()}
    ep = episodes[0]
    env = StoreNavigationEnv(ep, nav_views, action_mode=EvalActionMode.HYBRID_MCP)

    for tool_name in ("plan_last100m_route", "inspect_store_spatial"):
        payload, tok = env.query_mcp_spatial_tool(tool_name, {"step": 1})
        serialized = json.dumps(payload, ensure_ascii=False)
        assert ep.scene_id not in serialized
        assert ep.episode_id not in serialized
        assert tok > 0
        assert payload["tool"] == tool_name


def test_hybrid_mcp_vs_vision_only_metrics_and_comparison(tmp_path: Path) -> None:
    """Running paired Vision-Only and Hybrid Vision+MCP simulated baselines computes all hybrid metrics."""
    policy = BudgetPolicy(enable_live_api=False, max_requests=200)

    vis_provider, vis_budget = create_provider("mock_oracle_noisy", policy, seed=20261219)
    vis_report = run_benchmark(
        DATASET_DIR,
        vis_provider,
        vis_budget,
        run_seed=20261219,
        action_mode=EvalActionMode.VISION_ONLY,
        max_samples=12,
        max_episodes=4,
    )

    hyb_provider, hyb_budget = create_provider("mock_hybrid_mcp", policy, seed=20261219)
    hyb_report = run_benchmark(
        DATASET_DIR,
        hyb_provider,
        hyb_budget,
        run_seed=20261219,
        action_mode=EvalActionMode.HYBRID_MCP,
        baseline_vision_spl=vis_report.metrics.spl,
        max_samples=12,
        max_episodes=4,
    )

    assert vis_report.is_simulated is True
    assert hyb_report.is_simulated is True
    assert vis_report.action_mode == EvalActionMode.VISION_ONLY
    assert hyb_report.action_mode == EvalActionMode.HYBRID_MCP

    hm = hyb_report.metrics.hybrid_mcp
    assert hm.action_mode == EvalActionMode.HYBRID_MCP
    assert hm.tool_call_rate > 0.0
    assert hm.avg_tool_calls > 0.0
    assert hm.schema_tokens_overhead == 4 * MCP_SCHEMA_TOKENS_PER_EPISODE
    assert hm.tool_response_tokens_total > 0
    assert hm.context_token_overhead == hm.schema_tokens_overhead + hm.tool_response_tokens_total
    assert hm.hybrid_gain_spl == round(hyb_report.metrics.spl - vis_report.metrics.spl, 4)

    # Vision-only baseline should report zero MCP tool usage
    assert vis_report.metrics.hybrid_mcp.tool_call_rate == 0.0
    assert vis_report.metrics.hybrid_mcp.context_token_overhead == 0

    # At least one navigation step trace must record MCP tool metadata
    all_steps = [st for ep in hyb_report.episode_results for st in ep.trace]
    mcp_steps = [st for st in all_steps if st.mcp_tool_called]
    assert len(mcp_steps) >= 4
    assert all(st.mcp_tool_response_summary for st in mcp_steps)
    assert all(st.mcp_context_tokens > 0 for st in mcp_steps)

    # Export individual reports and comparison bundle
    vis_art = export_report_artifacts(vis_report, tmp_path)
    hyb_art = export_report_artifacts(hyb_report, tmp_path)
    bundle = export_comparison_bundle([hyb_art["report_json"], vis_art["report_json"]], tmp_path)

    assert bundle["contains_simulated_runs"] is True
    assert bundle["contains_live_runs"] is False
    assert len(bundle["hybrid_vs_vision"]) == 1
    hv = bundle["hybrid_vs_vision"][0]
    assert hv["hybrid_provider_id"] == "mock_hybrid_mcp"
    assert hv["vision_provider_id"] == "mock_oracle_noisy"
    assert hv["hybrid_gain_spl"] == round(hyb_report.metrics.spl - vis_report.metrics.spl, 4)
    assert hv["context_token_overhead"] == hm.context_token_overhead

    with (tmp_path / "comparison.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2
    assert {"action_mode", "tool_call_rate", "avg_tool_calls", "hybrid_gain_spl", "context_token_overhead"} <= set(
        rows[0].keys()
    )
