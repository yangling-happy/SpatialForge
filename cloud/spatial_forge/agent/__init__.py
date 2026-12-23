"""Modular agent-facing SpatialForge domain services."""

from .bench_adapter import BenchRunnerFn, run_spatial_bench_action
from .blueprint_validator import onboard_store_action, validate_store_blueprint
from .route_planner import plan_last100m_route
from .store_repo import (
    MCP_APP_RESOURCE_URI,
    PAGES_BASE_URL,
    SpatialForgeAPIError,
    build_mcp_app_url,
    build_store_deep_link,
    inspect_store_spatial,
    list_stores,
    resolve_docs_dir,
)
from .viewer_resolver import get_store_viewer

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
    "run_spatial_bench_action",
    "validate_store_blueprint",
]
