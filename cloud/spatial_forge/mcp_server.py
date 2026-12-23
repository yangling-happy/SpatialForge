#!/usr/bin/env python3
"""SpatialForge Slim MCP Server (Model Context Protocol JSON-RPC 2.0 over stdio).

Exposes exactly 7 high-cohesion spatial tools + 3 standard MCP Resources (including the
SEP-1865 MCP App interactive 3D store viewer `ui://spatialforge/store-viewer`) so agents
get full 3D store spatial intelligence without context-window schema bloat.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, TextIO

from spatial_forge.agent_api import (
    MCP_APP_RESOURCE_URI,
    PAGES_BASE_URL,
    SpatialForgeAPIError,
    get_store_viewer,
    inspect_store_spatial,
    list_stores,
    onboard_store_action,
    plan_last100m_route,
    resolve_docs_dir,
    run_spatial_bench_action,
    validate_store_blueprint,
)
from spatial_forge.contracts_loader import load_mcp_tools_spec

_MCP_SPEC = load_mcp_tools_spec()
MCP_PROTOCOL_VERSION: str = str(_MCP_SPEC["protocol_version"])
SERVER_INFO = {
    "name": "spatialforge-mcp",
    "version": "0.3.0",
}
SERVER_INSTRUCTIONS = (
    "SpatialForge provides 3D indoor/alley store maps, last-100m rider route planning, "
    "open-kitchen inspection, StoreBlueprint validation/onboarding, and SpatialForge Agent Bench. "
    "Call list_stores first to discover available scene_ids; call get_store_viewer or "
    "plan_last100m_route to render an interactive 3D store card via MCP Apps."
)

# Loaded directly from canonical SSOT `contracts/mcp-tools.json` (strictly 7 cohesive tools)
TOOL_DEFINITIONS: list[dict[str, Any]] = list(_MCP_SPEC["tools"])


class SpatialForgeMCPServer:
    """Protocol-compliant MCP JSON-RPC 2.0 server backed by shared SpatialForge domain API."""

    def __init__(self, docs_dir: Path | str | None = None) -> None:
        self.docs_dir = resolve_docs_dir(docs_dir)

    def list_resources(self) -> list[dict[str, Any]]:
        resources: list[dict[str, Any]] = [
            {
                "uri": "spatialforge://stores",
                "name": "SpatialForge 3D Store Catalog",
                "description": "Complete index of registered 3D stores with LOD budgets and hygiene scores.",
                "mimeType": "application/json",
            },
            {
                "uri": MCP_APP_RESOURCE_URI,
                "name": "SpatialForge Interactive 3D Store Viewer",
                "description": "Lightweight Three.js MCP App card for interactive 360-degree store exploration.",
                "mimeType": "text/html;profile=mcp-app",
                "_meta": {
                    "ui": {
                        "prefersBorder": False,
                        "csp": {
                            "connectDomains": [PAGES_BASE_URL],
                            "resourceDomains": ["https://cdn.jsdelivr.net", PAGES_BASE_URL],
                        },
                    },
                },
            },
        ]
        try:
            stores = list_stores(self.docs_dir).get("stores", [])
            for st in stores:
                resources.append(
                    {
                        "uri": f"spatialforge://store/{st['scene_id']}",
                        "name": st.get("store_name_zh") or st["scene_id"],
                        "description": f"3D spatial manifest summary for {st['scene_id']} ({st.get('floor_tag', '')}).",
                        "mimeType": "application/json",
                    }
                )
        except SpatialForgeAPIError:
            pass
        return resources

    def list_resource_templates(self) -> list[dict[str, Any]]:
        return [
            {
                "uriTemplate": "spatialforge://store/{scene_id}",
                "name": "SpatialForge Store Spatial Manifest",
                "description": "3D bounds, objects, open-kitchen audit, and keyframes for a specific scene_id.",
                "mimeType": "application/json",
            }
        ]

    def read_resource(self, uri: str) -> dict[str, Any]:
        if uri == "spatialforge://stores":
            payload = list_stores(self.docs_dir)
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "application/json",
                        "text": json.dumps(payload, indent=2, ensure_ascii=False),
                    }
                ]
            }
        if uri.startswith("spatialforge://store/"):
            sid = uri[len("spatialforge://store/") :].strip("/")
            payload = inspect_store_spatial(sid, self.docs_dir)
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "application/json",
                        "text": json.dumps(payload, indent=2, ensure_ascii=False),
                    }
                ]
            }
        if uri == MCP_APP_RESOURCE_URI:
            html_path = self.docs_dir / "mcp-app" / "store-viewer.html"
            if not html_path.exists():
                raise SpatialForgeAPIError(f"MCP App HTML not found at {html_path}")
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "text/html;profile=mcp-app",
                        "text": html_path.read_text(encoding="utf-8"),
                    }
                ]
            }
        raise SpatialForgeAPIError(f"Unknown resource URI: {uri}")

    def call_tool(self, name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
        args = arguments if isinstance(arguments, dict) else {}
        try:
            if name == "list_stores":
                data = list_stores(self.docs_dir, scene_type=args.get("scene_type"))
            elif name == "inspect_store_spatial":
                if "scene_id" not in args:
                    raise SpatialForgeAPIError("Missing required parameter: scene_id")
                data = inspect_store_spatial(str(args["scene_id"]), self.docs_dir)
            elif name == "plan_last100m_route":
                if "scene_id" not in args:
                    raise SpatialForgeAPIError("Missing required parameter: scene_id")
                data = plan_last100m_route(
                    str(args["scene_id"]),
                    self.docs_dir,
                    start_step=int(args.get("start_step", 1)),
                    lod=str(args.get("lod", "low")),
                    mode=str(args.get("mode", "rider")),
                )
            elif name == "validate_store_blueprint":
                if "blueprint" not in args:
                    raise SpatialForgeAPIError("Missing required parameter: blueprint")
                data = validate_store_blueprint(args["blueprint"])
            elif name == "onboard_store":
                data = onboard_store_action(
                    self.docs_dir,
                    blueprint=args.get("blueprint"),
                    video_path=args.get("video_path"),
                    name=args.get("name"),
                    archetype=str(args.get("archetype", "urban_village_street")),
                    signage=args.get("signage"),
                    floor=args.get("floor"),
                    pickup=str(args.get("pickup", "A01")),
                    dry_run=bool(args.get("dry_run", True)),
                    out_docs_dir=args.get("out_docs_dir"),
                )
            elif name == "get_store_viewer":
                data = get_store_viewer(
                    str(args.get("scene_id", "real_sh_mall")),
                    self.docs_dir,
                    mode=str(args.get("mode", "rider")),
                    lod=str(args.get("lod", "low")),
                    lang=str(args.get("lang", "zh-CN")),
                    focus_target=args.get("focus_target"),
                )
            elif name == "run_spatial_bench":
                data = run_spatial_bench_action(
                    self.docs_dir,
                    provider=str(args.get("provider", "mock_hybrid_mcp")),
                    mode=args.get("mode"),
                    max_samples=int(args.get("max_samples", 24)),
                    max_episodes=int(args.get("max_episodes", 6)),
                    seed=int(args.get("seed", 20261219)),
                )
            else:
                raise KeyError(name)
        except KeyError:
            raise
        except (SpatialForgeAPIError, ValueError, TypeError) as exc:
            return {
                "content": [{"type": "text", "text": json.dumps({"error": str(exc)}, ensure_ascii=False)}],
                "isError": True,
            }

        return {
            "content": [{"type": "text", "text": json.dumps(data, indent=2, ensure_ascii=False)}],
            "structuredContent": data,
            "isError": False,
        }

    def handle_request(self, message: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return {
                "jsonrpc": "2.0",
                "id": message.get("id") if isinstance(message, dict) else None,
                "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0 request"},
            }

        req_id = message.get("id")
        method = message.get("method", "")
        params = message.get("params") or {}

        # Notifications (no id) require no response
        if method in ("notifications/initialized", "notifications/cancelled") or (
            req_id is None and str(method).startswith("notifications/")
        ):
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": SERVER_INFO,
                    "instructions": SERVER_INSTRUCTIONS,
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOL_DEFINITIONS}}

        if method == "tools/call":
            tool_name = params.get("name")
            if not tool_name:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Missing tool name"},
                }
            try:
                result = self.call_tool(str(tool_name), params.get("arguments"))
            except KeyError:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
                }
            return {"jsonrpc": "2.0", "id": req_id, "result": result}

        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": self.list_resources()}}

        if method == "resources/templates/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"resourceTemplates": self.list_resource_templates()},
            }

        if method == "resources/read":
            uri = params.get("uri")
            if not uri:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Missing resource uri"},
                }
            try:
                res = self.read_resource(str(uri))
            except SpatialForgeAPIError as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32002, "message": str(exc)},
                }
            return {"jsonrpc": "2.0", "id": req_id, "result": res}

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def serve_stdio(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
        in_stream = stdin or sys.stdin
        out_stream = stdout or sys.stdout
        for raw_line in in_stream:
            line = raw_line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError as exc:
                resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                out_stream.write(json.dumps(resp, ensure_ascii=False) + "\n")
                out_stream.flush()
                continue
            resp = self.handle_request(req)
            if resp is not None:
                out_stream.write(json.dumps(resp, ensure_ascii=False) + "\n")
                out_stream.flush()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="spatialforge-mcp",
        description="SpatialForge Slim 7-Tool MCP Server (stdio JSON-RPC 2.0)",
    )
    parser.add_argument("--docs-dir", type=Path, default=None, help="Path to SpatialForge docs/ directory")
    args = parser.parse_args(argv)
    server = SpatialForgeMCPServer(docs_dir=args.docs_dir)
    server.serve_stdio()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
