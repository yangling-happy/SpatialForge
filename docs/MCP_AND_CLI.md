# SpatialForge Agent-Native CLI, Slim MCP Server & MCP App

SpatialForge exposes a single shared domain kernel (`cloud/spatial_forge/agent_api.py` + `gateway-go/internal/server/mcp.go`) through three complementary interfaces designed for 2026 AI Agent workflows:

1. **Agent-Native CLI (`./scripts/spatialforge --json`)**: Zero schema overhead for local coding agents, shell pipelines, and CI automation.
2. **Slim 7-Tool MCP Server**: JSON-RPC 2.0 over **stdio** (Python) and **Streamable HTTP `/mcp`** (6.6 MB Go edge gateway). Strictly capped at 7 cohesive tools (~1.1k tokens total schema) to avoid context-window bloat.
3. **Interactive 3D MCP App (`ui://spatialforge/store-viewer`)**: SEP-1865 (`@modelcontextprotocol/ext-apps`) Three.js 3D store card rendered inline inside MCP App hosts or standalone in any browser at [`docs/mcp-app/store-viewer.html`](https://yangling-happy.github.io/SpatialForge/mcp-app/store-viewer.html).

---

## Quick Start: Agent-Native CLI

No GPU or external API key is needed:

```bash
# List all 3D stores with 3-tier LOD budgets and hygiene grades
./scripts/spatialforge stores list --json

# Inspect a store's 3D bounds, landmarks, open-kitchen audit, and masked keyframes
./scripts/spatialforge stores inspect real_sh_mall --json

# Plan a last-100m indoor/alley delivery route
./scripts/spatialforge route plan real_sh_mall --lod low --mode rider --json

# Validate a StoreBlueprint JSON from a file or stdin pipe
./scripts/spatialforge blueprint validate blueprint.json --json
cat blueprint.json | ./scripts/spatialforge blueprint validate - --json

# Dry-run onboarding a new store (no files written)
./scripts/spatialforge onboard --name "人民广场 B1 手作茶" --archetype underground_mall_b1 --pickup T16 --dry-run --json

# Open/resolve camera pose and MCP App URL
./scripts/spatialforge viewer real_bj_hutong --mode consumer --lod high --json

# Run reproducible offline SpatialForge Agent Bench (Hybrid Vision+MCP vs Vision-Only)
./scripts/spatialforge bench run --provider mock_hybrid_mcp --mode hybrid_mcp --json
```

Exit codes follow standard Unix conventions: `0` success, `2` invalid input or failed blueprint validation, `1` runtime error.

---

## Slim 7-Tool MCP Surface

| # | Tool Name | Purpose | MCP App UI |
| :-: | :--- | :--- | :---: |
| 1 | `list_stores` | List registered 3D stores, LOD sizes (KB), hygiene scores, deep links | — |
| 2 | `inspect_store_spatial` | Return 3D bounds, objects, open-kitchen audit pins, masked keyframes | — |
| 3 | `plan_last100m_route` | Compute step-by-step last-100m route, 3D turn hints, distance, walk seconds | `ui://spatialforge/store-viewer` |
| 4 | `validate_store_blueprint` | Validate `StoreBlueprint` contract, AABB collision pre-check, LOD estimate | — |
| 5 | `onboard_store` | Dry-run (default) or bake 3-tier LOD `.glb` store from blueprint/video | — |
| 6 | `get_store_viewer` | Resolve 3D camera pose, deep link, and interactive MCP App card payload | `ui://spatialforge/store-viewer` |
| 7 | `run_spatial_bench` | Run zero-key offline `SpatialForge Agent Bench` (`vision_only` / `hybrid_mcp`) | — |

### Standard MCP Resources

- `spatialforge://stores` — JSON store catalog (`application/json`)
- `spatialforge://store/{scene_id}` — JSON 3D spatial manifest (`application/json`)
- `ui://spatialforge/store-viewer` — Interactive Three.js 3D store viewer (`text/html;profile=mcp-app`)

---

## Copy-Paste MCP Client Configs

Replace `/ABSOLUTE/PATH/TO/SpatialForge` with your local clone path.

### 1. Claude Desktop (`claude_desktop_config.json`)

```json
{
  "mcpServers": {
    "spatialforge": {
      "command": "/ABSOLUTE/PATH/TO/SpatialForge/scripts/spatialforge",
      "args": ["mcp", "serve"]
    }
  }
}
```

### 2. Cursor (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "spatialforge": {
      "command": "/ABSOLUTE/PATH/TO/SpatialForge/scripts/spatialforge",
      "args": ["mcp", "serve"]
    }
  }
}
```

### 3. Claude Code

```bash
claude mcp add spatialforge -- /ABSOLUTE/PATH/TO/SpatialForge/scripts/spatialforge mcp serve
```

### 4. Antigravity / Remote Streamable HTTP (Go Edge Gateway `/mcp`)

Start the 6.6 MB Go edge gateway (`make run`, listens on `127.0.0.1:8080`), then connect any Streamable HTTP MCP client:

```json
{
  "mcpServers": {
    "spatialforge-http": {
      "url": "http://127.0.0.1:8080/mcp"
    }
  }
}
```

Quick protocol smoke test against the Go gateway:

```bash
curl -s http://127.0.0.1:8080/mcp \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | jq '.result.tools[].name'
```

---

## Interactive 3D MCP App Card

`docs/mcp-app/store-viewer.html` implements the SEP-1865 JSON-RPC `postMessage` bridge (`ui/initialize`, `ui/notifications/tool-input`, `ui/notifications/tool-result`, `ui/notifications/host-context-changed`) and also opens directly in any browser:

- Live GitHub Pages preview: <https://yangling-happy.github.io/SpatialForge/mcp-app/store-viewer.html?scene=real_sh_mall&mode=rider&lod=low>
- Supports 360° orbit drag, rider route / open-kitchen mode toggle, HIGH / LOW LOD switching, dark / light theme sync, and automatic dynamic store switching when an MCP Host injects `ui/notifications/tool-result`.

---

## Cross-Host Agent Skill

Copy or link [`skills/spatialforge/SKILL.md`](../skills/spatialforge/SKILL.md) into your coding agent's skills directory (`.agents/skills/spatialforge/`, `.claude/skills/spatialforge/`, or `.cursor/skills/spatialforge/`) for progressive-disclosure guidance on CLI vs MCP usage.
