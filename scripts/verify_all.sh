#!/usr/bin/env bash
set -euo pipefail

# Single-command full-stack quality gate matching .github/workflows/ci.yml & pages.yml
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

echo "[1/7] Python Ruff & Pytest (cloud/)"
(
  cd cloud
  if [[ -x .venv/bin/ruff ]]; then
    .venv/bin/ruff check .
    PYTHONPATH=. .venv/bin/pytest -v
  else
    ruff check .
    PYTHONPATH=. pytest -v
  fi
)

echo "[2/7] SpatialForge Agent Bench Ruff, Dataset Integrity & Pytest (agent-bench/)"
(
  cd agent-bench
  if [[ -x ../cloud/.venv/bin/ruff ]]; then
    ../cloud/.venv/bin/ruff check .
    PYTHONPATH=. ../cloud/.venv/bin/pytest -v
  else
    ruff check .
    PYTHONPATH=. pytest -v
  fi
)

echo "[3/7] Go Vet & Race-Checked Tests (gateway-go/)"
(
  cd gateway-go
  go vet ./...
  go test -v -race ./...
)

echo "[4/7] Kotlin Multiplatform Core & Android Compose"
./gradlew :shared:jvmJar :shared:jvmTest :shared:compileKotlinJs :shared:compileKotlinIosSimulatorArm64 :androidApp:compileDebugKotlin --no-daemon

echo "[5/7] iOS SwiftUI Syntax Check (iosApp/)"
if command -v swiftc >/dev/null 2>&1; then
  swiftc -parse iosApp/SpatialForgeApp/*.swift
  echo "SwiftUI syntax OK"
else
  echo "swiftc not present on this OS; skipped"
fi

echo "[6/7] Web ES Modules & Agent Bench JS Syntax Check + Node Native Tests (docs/)"
for f in docs/src/*.js docs/src/app/*.js docs/src/engine/*.js docs/src/ui/*.js docs/src/ui/locales/*.js docs/sw.js docs/bench/src/*.js agent-bench/capture/*.mjs; do
  node --check "$f"
done
node --test docs/tests/*.test.mjs

echo "[7/7] Static Store Maps, Contracts, Agent Bench Dataset & All .glb Integrity Check"
PY_BIN="python3"
[[ -x cloud/.venv/bin/python ]] && PY_BIN="cloud/.venv/bin/python"
"$PY_BIN" - <<'PY'
import json
from pathlib import Path

required = [
    "docs/index.html",
    "docs/mcp-app/store-viewer.html",
    "docs/MCP_AND_CLI.md",
    "skills/spatialforge/SKILL.md",
    "scripts/spatialforge",
    "docs/scenes/catalog.json",
    "docs/media/product-user-flow.gif",
    "docs/media/spatialforge-demo.mp4",
    "contracts/scene-manifest.schema.json",
    "contracts/store-blueprint.schema.json",
    "contracts/blueprint-validation.schema.json",
    "contracts/archetype-specs.json",
    "contracts/mcp-tools.json",
    "benchmarks/lod_benchmark.json",
    "benchmarks/collision_benchmark.json",
    "benchmarks/real_video_cases.json",
]
for req in required:
    assert Path(req).exists(), f"Missing required deliverable: {req}"

catalog = json.loads(Path("docs/scenes/catalog.json").read_text(encoding="utf-8"))
assert len(catalog["scenes"]) >= 6
glb_count = 0
real_arch_stores = 0
for s in catalog["scenes"]:
    m = json.loads((Path("docs") / s["manifest_url"]).read_text(encoding="utf-8"))
    assert m["store_meta"]["pickup_window_code"]
    assert len(m["navigation_route"]["waypoints"]) >= 3
    assert len(m["kitchen_audit"]) >= 3
    assert len(m["objects"]) >= 8, f"Too few 3D objects in {s['scene_id']}"
    if m.get("scene_type") == "real_video_architecture":
        real_arch_stores += 1
        assert len(m.get("source_keyframes", [])) >= 3
        for kf in m["source_keyframes"]:
            assert (Path("docs") / kf["image_url"]).exists(), f"Missing source keyframe: {kf['image_url']}"
    for obj in m["objects"]:
        for tier in ("high", "mid", "low"):
            p = Path("docs") / obj["lods"][tier]["url"]
            assert p.exists() and p.read_bytes()[:4] == b"glTF", f"Invalid GLB: {p}"
            glb_count += 1

real_bench = json.loads(Path("benchmarks/real_video_cases.json").read_text(encoding="utf-8"))
assert len(real_bench["cases"]) >= 4
print(f"Verified {len(catalog['scenes'])} scenes ({real_arch_stores} real-video 3D buildings), {glb_count} GLBs, and {len(real_bench['cases'])} real-video benchmarks.")
PY

echo "ALL SPATIALFORGE VERIFICATION GATES PASSED."
