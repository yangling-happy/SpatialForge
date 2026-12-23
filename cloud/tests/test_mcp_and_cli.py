"""Protocol-level tests for SpatialForge Slim 7-Tool MCP Server and Agent-Native CLI."""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path

import pytest

from spatial_forge.cli import main as cli_main
from spatial_forge.mcp_server import MCP_PROTOCOL_VERSION, TOOL_DEFINITIONS, SpatialForgeMCPServer

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = REPO_ROOT / "docs"

EXPECTED_7_TOOLS = {
    "list_stores",
    "inspect_store_spatial",
    "plan_last100m_route",
    "validate_store_blueprint",
    "onboard_store",
    "get_store_viewer",
    "run_spatial_bench",
}


def _sample_blueprint(scene_id: str = "cli_mcp_tea_shop") -> dict:
    return {
        "scene_id": scene_id,
        "store_name": "People Square B1 Tea Bar",
        "store_name_zh": "人民广场 B1 手作茶",
        "signage_text": "人民广场 B1 手作茶",
        "archetype": "underground_mall_b1",
        "floor_tag": "B1-T16",
        "pickup_window_code": "T16",
        "primary_color": "#167644",
        "waypoints": [
            {"label": "Metro Exit 7", "instruction": "Walk down the escalator to B1.", "zone": "entrance"},
            {"label": "Mall Atrium", "instruction": "Turn right past the info kiosk.", "zone": "corridor"},
            {"label": "Pickup T16", "instruction": "Collect order at window T16.", "zone": "pickup"},
        ],
        "audit_items": [
            {"area_name": "Tea Brewing Counter", "score": 97, "summary": "Visible stainless counter"},
        ],
    }


def test_mcp_stdio_handshake_tools_and_resources() -> None:
    """Full JSON-RPC 2.0 round-trip over stdio covering initialize, ping, 7 tools, resources, and errors."""
    server = SpatialForgeMCPServer(docs_dir=DOCS_DIR)
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": MCP_PROTOCOL_VERSION}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 4, "method": "resources/list"},
        {"jsonrpc": "2.0", "id": 5, "method": "resources/templates/list"},
        {"jsonrpc": "2.0", "id": 6, "method": "resources/read", "params": {"uri": "spatialforge://stores"}},
        {"jsonrpc": "2.0", "id": 7, "method": "resources/read", "params": {"uri": "spatialforge://store/real_sh_mall"}},
        {"jsonrpc": "2.0", "id": 8, "method": "resources/read", "params": {"uri": "ui://spatialforge/store-viewer"}},
        {"jsonrpc": "2.0", "id": 9, "method": "unknown/method"},
        {"jsonrpc": "2.0", "id": 10, "method": "resources/read", "params": {"uri": "spatialforge://store/../../etc/passwd"}},
    ]
    in_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n{bad json\n")
    out_buf = io.StringIO()
    server.serve_stdio(in_buf, out_buf)

    lines = [json.loads(line) for line in out_buf.getvalue().splitlines() if line.strip()]
    # Notification emits no response, so 10 requests + 1 parse error = 11 responses
    assert len(lines) == 11
    by_id = {r["id"]: r for r in lines if r["id"] is not None}

    # 1. initialize
    init_res = by_id[1]["result"]
    assert init_res["protocolVersion"] == MCP_PROTOCOL_VERSION
    assert init_res["serverInfo"]["name"] == "spatialforge-mcp"

    # 2. ping
    assert by_id[2]["result"] == {}

    # 3. tools/list — strictly 7 tools, compact schema, SEP-1865 MCP App metadata
    tools = by_id[3]["result"]["tools"]
    assert len(tools) == 7
    assert {t["name"] for t in tools} == EXPECTED_7_TOOLS
    schema_bytes = len(json.dumps(tools).encode("utf-8"))
    assert schema_bytes < 12_000, f"Tool definitions bloated to {schema_bytes} bytes"
    by_name = {t["name"]: t for t in tools}
    assert by_name["get_store_viewer"]["_meta"]["ui"]["resourceUri"] == "ui://spatialforge/store-viewer"
    assert by_name["plan_last100m_route"]["_meta"]["ui"]["resourceUri"] == "ui://spatialforge/store-viewer"

    # 4 & 5. resources/list & templates
    uris = {r["uri"] for r in by_id[4]["result"]["resources"]}
    assert "spatialforge://stores" in uris
    assert "ui://spatialforge/store-viewer" in uris
    assert "spatialforge://store/real_sh_mall" in uris
    assert by_id[5]["result"]["resourceTemplates"][0]["uriTemplate"] == "spatialforge://store/{scene_id}"

    # 6, 7, 8. resources/read
    stores_doc = json.loads(by_id[6]["result"]["contents"][0]["text"])
    assert stores_doc["total"] >= 6
    sh_doc = json.loads(by_id[7]["result"]["contents"][0]["text"])
    assert sh_doc["scene_id"] == "real_sh_mall"
    assert sh_doc["object_count"] >= 10
    app_content = by_id[8]["result"]["contents"][0]
    assert app_content["mimeType"] == "text/html;profile=mcp-app"
    assert "ui/notifications/tool-result" in app_content["text"]

    # 9, 10, parse error
    assert by_id[9]["error"]["code"] == -32601
    assert by_id[10]["error"]["code"] == -32002
    parse_err = [r for r in lines if r["id"] is None][0]
    assert parse_err["error"]["code"] == -32700


def test_mcp_all_7_tool_calls(tmp_path: Path) -> None:
    """Invoke every single one of the 7 MCP tools and validate structuredContent and error paths."""
    server = SpatialForgeMCPServer(docs_dir=DOCS_DIR)
    assert len(TOOL_DEFINITIONS) == 7

    # 1. list_stores
    r1 = server.call_tool("list_stores", {"scene_type": "real_video_architecture"})
    assert r1["isError"] is False
    assert r1["structuredContent"]["total"] == 3

    # 2. inspect_store_spatial
    r2 = server.call_tool("inspect_store_spatial", {"scene_id": "real_bj_hutong"})
    assert r2["isError"] is False
    assert r2["structuredContent"]["scene_id"] == "real_bj_hutong"
    assert len(r2["structuredContent"]["source_keyframes"]) >= 3

    # 3. plan_last100m_route
    r3 = server.call_tool("plan_last100m_route", {"scene_id": "real_sh_mall", "start_step": 1, "lod": "low"})
    assert r3["isError"] is False
    route = r3["structuredContent"]
    assert route["weak_signal_safe"] is True
    assert route["payload_kb"] < 300.0
    assert len(route["steps"]) >= 4
    assert route["viewer_resource_uri"] == "ui://spatialforge/store-viewer"

    # 4. validate_store_blueprint (valid + invalid)
    r4_ok = server.call_tool("validate_store_blueprint", {"blueprint": _sample_blueprint()})
    assert r4_ok["isError"] is False
    assert r4_ok["structuredContent"]["valid"] is True
    assert r4_ok["structuredContent"]["collisions_detected"] == 0

    r4_bad = server.call_tool("validate_store_blueprint", {"blueprint": {"archetype": "invalid_type"}})
    assert r4_bad["isError"] is False
    assert r4_bad["structuredContent"]["valid"] is False
    assert len(r4_bad["structuredContent"]["errors"]) >= 3

    # 5. onboard_store (dry_run=True + real isolated bake into tmp_path)
    r5_dry = server.call_tool("onboard_store", {"blueprint": _sample_blueprint(), "dry_run": True})
    assert r5_dry["isError"] is False
    assert r5_dry["structuredContent"]["status"] == "ready_to_onboard"

    iso_docs = tmp_path / "docs"
    (iso_docs / "scenes").mkdir(parents=True)
    r5_real = server.call_tool(
        "onboard_store",
        {
            "blueprint": _sample_blueprint("mcp_baked_tea"),
            "dry_run": False,
            "out_docs_dir": str(iso_docs),
        },
    )
    assert r5_real["isError"] is False
    assert r5_real["structuredContent"]["status"] == "completed"
    assert (iso_docs / "scenes" / "mcp_baked_tea" / "scene.json").exists()

    # 6. get_store_viewer (including empty {} call)
    r6_default = server.call_tool("get_store_viewer", {})
    assert r6_default["isError"] is False
    assert r6_default["structuredContent"]["scene_id"] == "real_sh_mall"
    assert r6_default["structuredContent"]["resource_uri"] == "ui://spatialforge/store-viewer"

    r6_focus = server.call_tool(
        "get_store_viewer",
        {"scene_id": "real_sz_baozi", "mode": "consumer", "lod": "high", "focus_target": "蒸"},
    )
    assert r6_focus["isError"] is False
    assert r6_focus["structuredContent"]["mode"] == "consumer"
    assert r6_focus["structuredContent"]["camera"]["position"]

    # 7. run_spatial_bench (Hybrid Vision+MCP offline simulated)
    r7 = server.call_tool(
        "run_spatial_bench",
        {"provider": "mock_hybrid_mcp", "mode": "hybrid_mcp", "max_samples": 6, "max_episodes": 2},
    )
    assert r7["isError"] is False
    bench = r7["structuredContent"]
    assert bench["is_simulated"] is True
    assert bench["action_mode"] == "hybrid_mcp"
    assert bench["hybrid_mcp"]["tool_call_rate"] > 0.0

    # Error paths: unknown tool + bad scene_id + live provider blocked
    unknown_resp = server.handle_request(
        {"jsonrpc": "2.0", "id": 99, "method": "tools/call", "params": {"name": "no_such_tool"}}
    )
    assert unknown_resp is not None and unknown_resp["error"]["code"] == -32601

    bad_scene = server.call_tool("inspect_store_spatial", {"scene_id": "../etc/passwd"})
    assert bad_scene["isError"] is True

    live_blocked = server.call_tool("run_spatial_bench", {"provider": "openai_gpt4o"})
    assert live_blocked["isError"] is True


def test_agent_native_cli_commands_and_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Agent-Native CLI JSON output, stdin piping, and Unix exit codes."""
    # stores list --json
    rc = cli_main(["--docs-dir", str(DOCS_DIR), "stores", "list", "--json"])
    assert rc == 0
    stores_out = json.loads(capsys.readouterr().out)
    assert stores_out["total"] >= 6

    # stores inspect --json
    rc = cli_main(["--docs-dir", str(DOCS_DIR), "stores", "inspect", "real_sh_mall", "--json"])
    assert rc == 0
    insp = json.loads(capsys.readouterr().out)
    assert insp["scene_id"] == "real_sh_mall"

    # route plan --json
    rc = cli_main(["--docs-dir", str(DOCS_DIR), "route", "plan", "real_sh_mall", "--lod", "low", "--json"])
    assert rc == 0
    route = json.loads(capsys.readouterr().out)
    assert route["remaining_distance_m"] > 0

    # blueprint validate (file valid -> 0, invalid -> 2, stdin '-' -> 0)
    bp_file = tmp_path / "bp.json"
    bp_file.write_text(json.dumps(_sample_blueprint(), ensure_ascii=False), encoding="utf-8")
    rc = cli_main(["blueprint", "validate", str(bp_file), "--json"])
    assert rc == 0
    val_ok = json.loads(capsys.readouterr().out)
    assert val_ok["valid"] is True

    bad_file = tmp_path / "bad.json"
    bad_file.write_text(json.dumps({"archetype": "wrong"}), encoding="utf-8")
    rc = cli_main(["blueprint", "validate", str(bad_file), "--json"])
    assert rc == 2
    val_bad = json.loads(capsys.readouterr().out)
    assert val_bad["valid"] is False

    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(_sample_blueprint())))
    rc = cli_main(["blueprint", "validate", "-", "--json"])
    assert rc == 0
    assert json.loads(capsys.readouterr().out)["valid"] is True

    # viewer --json
    rc = cli_main(["--docs-dir", str(DOCS_DIR), "viewer", "real_bj_hutong", "--mode", "consumer", "--json"])
    assert rc == 0
    v = json.loads(capsys.readouterr().out)
    assert v["resource_uri"] == "ui://spatialforge/store-viewer"

    # onboard --dry-run --json
    rc = cli_main(
        [
            "--docs-dir",
            str(DOCS_DIR),
            "onboard",
            "--name",
            "B1 Ramen Bar",
            "--archetype",
            "underground_mall_b1",
            "--pickup",
            "R08",
            "--dry-run",
            "--json",
        ]
    )
    assert rc == 0
    dry = json.loads(capsys.readouterr().out)
    assert dry["status"] == "ready_to_onboard"

    # bench run --json
    rc = cli_main(
        [
            "--docs-dir",
            str(DOCS_DIR),
            "bench",
            "run",
            "--provider",
            "mock_hybrid_mcp",
            "--max-samples",
            "6",
            "--max-episodes",
            "2",
            "--json",
        ]
    )
    assert rc == 0
    b = json.loads(capsys.readouterr().out)
    assert b["is_simulated"] is True
    assert b["action_mode"] == "hybrid_mcp"

    # invalid scene_id -> exit 2
    rc = cli_main(["--docs-dir", str(DOCS_DIR), "stores", "inspect", "nonexistent_scene", "--json"])
    assert rc == 2
    capsys.readouterr()


def test_repo_root_cli_wrapper_subprocess() -> None:
    """Ensure ./scripts/spatialforge works zero-install from repository root."""
    wrapper = REPO_ROOT / "scripts" / "spatialforge"
    proc = subprocess.run(
        [str(wrapper), "stores", "list", "--json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    assert data["total"] >= 6
