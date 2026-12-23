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

MCP_PROTOCOL_VERSION = "2025-06-18"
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

_VIEWER_META = {
    "ui": {
        "resourceUri": MCP_APP_RESOURCE_URI,
    },
    "ui/resourceUri": MCP_APP_RESOURCE_URI,
}

# Strictly 7 cohesive tools — compact schemas keep context overhead minimal (~1.1k tokens total)
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "list_stores",
        "title": "List 3D Stores",
        "description": "List registered 3D stores with LOD sizes (KB), hygiene scores, pickup codes, and deep links.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scene_type": {
                    "type": "string",
                    "enum": ["real_video_architecture", "synthetic_store"],
                    "description": "Optional filter by store source type.",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "inspect_store_spatial",
        "title": "Inspect Store 3D Spatial Layout",
        "description": "Inspect a store's 3D room bounds, landmarks, open-kitchen audit items, and privacy-masked keyframes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scene_id": {"type": "string", "description": "Store scene ID (e.g. real_sh_mall, real_bj_hutong, real_sz_baozi)."},
            },
            "required": ["scene_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "plan_last100m_route",
        "title": "Plan Last-100m Route",
        "description": "Plan step-by-step last-100m indoor/alley route with 3D turn hints, distance, walking seconds, and interactive 3D card.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scene_id": {"type": "string", "description": "Target store scene ID."},
                "start_step": {"type": "integer", "minimum": 1, "default": 1, "description": "Starting waypoint index (1-based)."},
                "lod": {"type": "string", "enum": ["high", "mid", "low"], "default": "low"},
                "mode": {"type": "string", "enum": ["rider", "consumer"], "default": "rider"},
            },
            "required": ["scene_id"],
            "additionalProperties": False,
        },
        "_meta": _VIEWER_META,
    },
    {
        "name": "validate_store_blueprint",
        "title": "Validate Store Blueprint",
        "description": "Validate a new store StoreBlueprint JSON against contracts, run AABB collision pre-check, and estimate 3-tier LOD sizes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "blueprint": {"type": "object", "description": "StoreBlueprint payload matching contracts/store-blueprint.schema.json."},
            },
            "required": ["blueprint"],
            "additionalProperties": False,
        },
    },
    {
        "name": "onboard_store",
        "title": "Onboard Store to 3D",
        "description": "Dry-run validate (default) or bake a new 3-tier LOD 3D store from a StoreBlueprint or smartphone walkthrough video.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "blueprint": {"type": "object", "description": "Optional StoreBlueprint JSON object."},
                "video_path": {"type": "string", "description": "Optional local walkthrough video path."},
                "name": {"type": "string", "description": "Store display name."},
                "archetype": {
                    "type": "string",
                    "enum": ["urban_village_street", "underground_mall_b1", "hutong_courtyard", "mall_open_kitchen"],
                    "default": "urban_village_street",
                },
                "signage": {"type": "string", "description": "Front fascia signage text."},
                "floor": {"type": "string", "description": "Floor tag (e.g. B1-12)."},
                "pickup": {"type": "string", "default": "A01", "description": "Rider pickup code."},
                "dry_run": {"type": "boolean", "default": True, "description": "Validate without writing files (default: true)."},
                "out_docs_dir": {"type": "string", "description": "Optional isolated output directory when dry_run=false."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_store_viewer",
        "title": "Open Interactive 3D Store Viewer",
        "description": "Return camera pose, deep link, and interactive MCP App 3D store viewer for any store, mode, and LOD tier.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "scene_id": {"type": "string", "default": "real_sh_mall", "description": "Store scene ID (defaults to real_sh_mall)."},
                "mode": {"type": "string", "enum": ["rider", "consumer"], "default": "rider"},
                "lod": {"type": "string", "enum": ["high", "mid", "low"], "default": "low"},
                "lang": {"type": "string", "enum": ["zh-CN", "en", "ja"], "default": "zh-CN"},
                "focus_target": {"type": "string", "description": "Optional landmark, waypoint, or kitchen area keyword to focus camera on."},
            },
            "additionalProperties": False,
        },
        "_meta": _VIEWER_META,
    },
    {
        "name": "run_spatial_bench",
        "title": "Run SpatialForge Agent Bench",
        "description": "Execute reproducible zero-key offline SpatialForge Agent Bench (Vision-Only or Hybrid Vision+MCP) and return metrics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "provider": {
                    "type": "string",
                    "enum": ["mock_hybrid_mcp", "mock_oracle_noisy", "mock_loop_prone", "mock_center_bias"],
                    "default": "mock_hybrid_mcp",
                },
                "mode": {"type": "string", "enum": ["vision_only", "hybrid_mcp"], "description": "Action space mode."},
                "max_samples": {"type": "integer", "minimum": 1, "maximum": 180, "default": 24},
                "max_episodes": {"type": "integer", "minimum": 1, "maximum": 12, "default": 6},
                "seed": {"type": "integer", "default": 20261219},
            },
            "additionalProperties": False,
        },
    },
]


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
