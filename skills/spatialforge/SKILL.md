---
name: spatialforge
description: Query SpatialForge 3D store maps, plan last-100m indoor/alley delivery routes, validate or onboard StoreBlueprint JSONs, open the interactive MCP App 3D store viewer, and run reproducible SpatialForge Agent Bench evaluations via low-token CLI or slim 7-tool MCP Server.
---

# SpatialForge Agent Skill

SpatialForge turns smartphone walkthrough videos into lightweight 3-tier LOD 3D store maps (as small as 220 KB in LOW tier for underground weak-signal navigation and open-kitchen inspection) plus an interactive multimodal evaluation benchmark (`SpatialForge Agent Bench`).

## 1. Choose the Right Interface (Progressive Disclosure)

Follow this rule to minimize context-window token usage:

1. **Prefer the Agent-Native CLI (`./scripts/spatialforge ... --json`)** during local coding, batch checks, CI scripts, or Unix piping. Zero schema overhead (~0 tokens in system prompt), deterministic JSON output, standard exit codes (`0` = ok, `2` = validation/input error, `1` = runtime error).
2. **Use the Slim 7-Tool MCP Server** (`./scripts/spatialforge mcp serve` over stdio, or `POST /mcp` on the Go edge gateway) when working inside an outer-loop chat client (Claude Desktop, Cursor, Claude Code, Antigravity) or when you want to render the **interactive 3D MCP App card** (`ui://spatialforge/store-viewer`) inline in chat.

## 2. Core CLI Recipes (Lowest Token Cost)

Run from the SpatialForge repository root (no GPU or API key required):

```bash
# Discover registered 3D stores, LOD sizes, hygiene scores, and deep links
./scripts/spatialforge stores list --json
./scripts/spatialforge stores list --type real_video_architecture --json

# Inspect a store's 3D bounds, landmarks, open-kitchen audit pins, and masked keyframes
./scripts/spatialforge stores inspect real_sh_mall --json

# Plan a last-100m indoor/alley route with turn hints and walking seconds
./scripts/spatialforge route plan real_sh_mall --lod low --mode rider --json

# Validate a StoreBlueprint JSON (from file or stdin pipe) with AABB collision pre-check
./scripts/spatialforge blueprint validate path/to/blueprint.json --json
cat blueprint.json | ./scripts/spatialforge blueprint validate - --json

# Dry-run new store onboarding (validates without writing files)
./scripts/spatialforge onboard --name "B1 Matcha Bar" --archetype underground_mall_b1 --pickup B12 --dry-run --json

# Resolve camera pose, deep link, and interactive MCP App URL
./scripts/spatialforge viewer real_bj_hutong --mode consumer --lod high --json

# Run reproducible offline SpatialForge Agent Bench (Vision-Only vs Hybrid Vision+MCP)
./scripts/spatialforge bench run --provider mock_hybrid_mcp --mode hybrid_mcp --json
```

## 3. Slim 7-Tool MCP Surface

Both Python stdio (`spatialforge mcp serve`) and Go Streamable HTTP (`POST /mcp`) expose the exact same 7 tools and 3 resources:

| Tool | Purpose | Interactive UI |
| :--- | :--- | :---: |
| `list_stores` | List registered 3D stores, LOD KB budgets, hygiene grades, links | — |
| `inspect_store_spatial` | Inspect 3D bounds, objects, open-kitchen audit, masked keyframes | — |
| `plan_last100m_route` | Step-by-step last-100m route, turn hints, distance, walking seconds | `ui://spatialforge/store-viewer` |
| `validate_store_blueprint` | Contract validation, AABB collision pre-check, LOD size estimate | — |
| `onboard_store` | Dry-run (default) or bake 3-tier LOD `.glb` assets from blueprint/video | — |
| `get_store_viewer` | Resolve 3D camera pose, deep link, and open interactive 3D store card | `ui://spatialforge/store-viewer` |
| `run_spatial_bench` | Run zero-key offline `SpatialForge Agent Bench` (`vision_only` / `hybrid_mcp`) | — |

Resources:
- `spatialforge://stores` (JSON catalog)
- `spatialforge://store/{scene_id}` (JSON spatial manifest)
- `ui://spatialforge/store-viewer` (`text/html;profile=mcp-app` Three.js 3D card)

## 4. Guardrails

- **Dry-run before baking**: Keep `dry_run: true` on `onboard_store` until blueprint validation passes with `valid: true` and `collisions_detected: 0`. When writing test artifacts, pass an isolated `out_docs_dir` instead of polluting `docs/scenes/`.
- **Benchmark integrity**: `run_spatial_bench` only runs deterministic zero-key `mock_*` baselines (`is_simulated: true`). Never present simulated offline numbers as real VLM model accuracy. For live API runs, invoke `spatialforge-bench run --allow-live-api` explicitly with budget caps.
- **Full setup & client configs**: See [`docs/MCP_AND_CLI.md`](../../docs/MCP_AND_CLI.md).
