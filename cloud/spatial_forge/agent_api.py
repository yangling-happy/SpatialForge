"""Backward-compatible facade over modular `spatial_forge.agent` domain services."""

from __future__ import annotations

from spatial_forge.agent import (
    MCP_APP_RESOURCE_URI,
    PAGES_BASE_URL,
    BenchRunnerFn,
    SpatialForgeAPIError,
    build_mcp_app_url,
    build_store_deep_link,
    get_store_viewer,
    inspect_store_spatial,
    list_stores,
    onboard_store_action,
    plan_last100m_route,
    resolve_docs_dir,
    run_spatial_bench_action,
    validate_store_blueprint,
)
from spatial_forge.contracts_loader import resolve_repo_root

__all__ = [
    "BenchRunnerFn",
    "MCP_APP_RESOURCE_URI",
    "PAGES_BASE_URL",
    "SpatialForgeAPIError",
    "build_mcp_app_url",
    "build_store_deep_link",
    "get_store_viewer",
    "inspect_store_spatial",
    "list_stores",
    "onboard_store_action",
    "plan_last100m_route",
    "resolve_docs_dir",
    "resolve_repo_root",
    "run_spatial_bench_action",
    "validate_store_blueprint",
]
