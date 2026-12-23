# SpatialForge Cross-Stack Contracts (Single Source of Truth)

This directory holds standard [JSON Schema (Draft 2020-12)](https://json-schema.org/draft/2020-12/schema) contracts shared across **Python (`cloud/`)**, **Go (`gateway-go/`)**, **Kotlin Multiplatform (`shared/`)**, and **Web (`docs/src/`)**.

| Schema | Scope | Verified Producers & Consumers |
| --- | --- | --- |
| [`scene-manifest.schema.json`](./scene-manifest.schema.json) | 3D store manifest (`scene.json`) with 3-tier LOD `.glb` checksums, rider route, and open-kitchen audits | All 6 `docs/scenes/*/scene.json`, Python `SceneManifest` / `onboard_store`, Web `RendererCore`, KMP `SceneManifest` |
| [`store-blueprint.schema.json`](./store-blueprint.schema.json) | Self-serve merchant onboarding specification (`blueprint.json`) | Python `StoreBlueprint`, Web `BlueprintStudio.js` presets, Go `POST /api/v1/blueprints/validate` input |
| [`blueprint-validation.schema.json`](./blueprint-validation.schema.json) | Pre-flight collision & LOD budget response from `/api/v1/blueprints/validate` | Go `handleValidateBlueprint`, Python `validate_store_blueprint`, Web `validateBlueprintWithGateway` |
| [`archetype-specs.json`](./archetype-specs.json) | Shared LOD triangle/KB budgets, weak-signal threshold, and core fixture AABBs | Python `contracts_loader.py`, Go `specs_embed.go` (byte-parity tested), Web `contracts.test.mjs` |
| [`mcp-tools.json`](./mcp-tools.json) | Canonical MCP protocol version, MCP App URI, and slim 7-tool JSON Schemas | Python `mcp_server.py`, Go `specs_embed.go` / `mcp_protocol.go` (byte-parity tested) |

## Running Contract Parity Checks

Every contract check runs automatically inside `make verify` and GitHub Actions CI:

- **Python**: `cd cloud && PYTHONPATH=. .venv/bin/pytest tests/test_contracts_ssot.py -v`
- **Go**: `cd gateway-go && go test -v -run TestContract ./...`
- **Web (Node)**: `node --test docs/tests/contracts.test.mjs`
