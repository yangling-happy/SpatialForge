# SpatialForge Architecture & Engineering Conventions

## 1. End-to-Cloud System Overview

```mermaid
flowchart LR
    subgraph EDGE_IN["1. Edge Video Ingest"]
        V["Smartphone Video (.mp4/.mkv)"] --> VI["cloud/spatial_forge/video_ingest.py\nffmpeg · Adaptive Laplacian Blur · OpenCV Face Blur"]
    end

    subgraph COLAB["2. Colab Pro+ GPU Factory ($0 Extra API)"]
        VI --> SFM["COLMAP SfM / 3DGS\n(colab/04_3dgs_hybrid_fusion.ipynb)"]
        VI --> VLM["Qwen2.5-VL-7B (4-bit)\nLandmarks & Kitchen Hygiene (colab/02)"]
        VLM --> LLM["Spatial-LLM QLoRA+DPO\n+ Multi-Tier AABB Solver (colab/01)"]
        LLM --> LOD["glTF-Transform 3-Tier LOD\nMeshopt + Draco + WebP"]
        LOD --> SSE["FastAPI SSE Worker\ncloudflared Tunnel (colab/03)"]
    end

    subgraph GATEWAY["3. Go Edge Gateway & Agent MCP"]
        SSE -->|POST /internal/workers/register| GO["gateway-go/\nCircuit Breaker · Token Bucket · /mcp · /metrics"]
        GO -->|Zero-GPU Fallback| STATIC["docs/scenes/\nImmutable Store Manifests & 3-Tier .glb"]
        GO --> MCPAPP["MCP Clients & CLI\n7-Tool MCP Server + ui://store-viewer"]
    end

    subgraph CLIENTS["4. Cross-Platform Clients (KMP Core)"]
        GO --> KMP["shared/ (Kotlin Multiplatform)\nRouteWalkthroughEngine · AdaptiveLodPolicy\nSpatialFocusEngine · LruAssetCache"]
        KMP --> WEB["docs/ (Three.js WebGL2)"]
        KMP --> AND["androidApp/ (Compose + Filament)"]
        KMP --> IOS["iosApp/ (SwiftUI + RealityKit)"]
        KMP --> PC["desktop/ (Tauri v2 Rust)"]
    end
```

## 2. Repository Layout

| Directory | Responsibility | Primary Verification |
| :--- | :--- | :--- |
| `cloud/` | Python ingest, generic `StoreBlueprint` 3D onboarding (`blueprint_builder.py`), AABB solver, Agent-Native CLI (`cli.py`) & 7-tool stdio MCP Server (`mcp_server.py`) | `ruff check .` + `pytest -v` |
| `colab/` | 4 self-contained Google Colab Pro+ GPU notebooks (01 SFT/DPO/GGUF, 02 VLM/LOD, 03 Live Worker, 04 Video→3DGS) | Validated JSON nbformat v4 |
| `gateway-go/` | Standalone Go edge gateway with circuit breaker, token-bucket rate limiter, SSE proxy, Streamable HTTP `/mcp` & offline store fallback | `go vet ./...` + `go test -v -race ./...` |
| `skills/` | Cross-host Agent Skill (`skills/spatialforge/SKILL.md`) for Claude Code, Cursor, Codex & Antigravity | Verified by `scripts/verify_all.sh` |
| `agent-bench/` | Multimodal spatial understanding & GUI agent evaluation suite (Vision-Only vs Hybrid Vision+MCP OSWorld-MCP mode) | `ruff check .` + `pytest -v` |
| `shared/` | Kotlin Multiplatform shared core (`DeepLinkRouter`, `OfflineStorePack`, `BvhSpatialIndex`, `AdaptiveLodPolicy`) with `allWarningsAsErrors=true` | `./gradlew :shared:jvmTest :shared:compileKotlinJs :shared:compileKotlinIosSimulatorArm64` |
| `androidApp/` | Native Android Jetpack Compose + Google Filament 3D viewport | `./gradlew :androidApp:compileDebugKotlin` |
| `iosApp/` | Native iOS SwiftUI + RealityKit / ARKit 3D viewport | `swiftc -parse iosApp/SpatialForgeApp/*.swift` |
| `desktop/` | Tauri v2 Rust desktop shell wrapping the web viewport | `Cargo.toml` + `tauri.conf.json` |
| `docs/` | Offline-first PWA (`sw.js`, `manifest.webmanifest`), Three.js WebGL2 app, offline QR poster, Blueprint Studio & baked `.glb` scenes | `node --check` + `.glb` binary checks |
| `benchmarks/` | Reproducible JSON benchmarks (`lod_benchmark.json`, `collision_benchmark.json`, `real_video_cases.json`) | Verified by `scripts/verify_all.sh` |
| `scripts/` | Automation helpers (`verify_all.sh`, `package_deliverables.sh`, `launch_showcase.sh`) | Executable bash with `set -euo pipefail` |

## 3. Store API Contract (`gateway-go/` & `cloud/spatial_forge/server.py`)

| Endpoint | Purpose | Fallback Behavior |
| :--- | :--- | :--- |
| `GET /healthz` | Runtime & active Colab GPU telemetry | Reports `offline-showcase` when no worker is attached |
| `GET /api/v1/scenes` | Store catalog (`catalog.json`) | Serves `docs/scenes/catalog.json` |
| `GET /api/v1/scenes/{sceneId}` | Full 3D store manifest (`objects`, `store_meta`, `navigation_route`, `kitchen_audit`) | Serves `docs/scenes/{sceneId}/scene.json` |
| `GET /api/v1/stores/{sceneId}/navigation` | Rider last-100m waypoints & pickup metadata | Projected from local `scene.json` with `X-SpatialForge-Source: offline-fallback` |
| `GET /api/v1/stores/{sceneId}/audit` | Consumer open-kitchen hygiene audit pins | Projected from local `scene.json` |
| `POST /api/v1/blueprints/validate` | Validate `StoreBlueprint` JSON, pre-check AABB overlaps & estimate 3-tier LOD budget | Always handled directly by Go gateway (zero GPU required) |
| `POST /api/v1/generate` | Live SSE streaming reconstruction via Colab GPU | Structured SSE offline notice when GPU worker is asleep |
| `POST /mcp` (`GET /mcp`) | Streamable HTTP JSON-RPC 2.0 MCP Server (7 tools + 3 resources incl. `ui://spatialforge/store-viewer`) | Served natively from Go gateway with zero GPU required |
| `GET /metrics` | Prometheus text exposition format | Always served from Go gateway memory counters |
