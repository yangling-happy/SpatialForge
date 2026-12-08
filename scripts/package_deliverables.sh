#!/usr/bin/env bash
set -euo pipefail

# Build portable out-of-the-box deliverable packages in dist/
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DIST_DIR="$REPO_ROOT/dist"

mkdir -p "$DIST_DIR"

echo "[1/3] Building standalone Go Edge Gateway binary..."
if command -v go >/dev/null 2>&1; then
  (cd "$REPO_ROOT/gateway-go" && go build -trimpath -ldflags="-s -w" -o "$DIST_DIR/spatialforge-gateway" ./cmd/spatialforge-gateway)
fi

echo "[2/3] Packaging portable Zero-GPU 3D Store Map Showcase zip..."
rm -f "$DIST_DIR/SpatialForge-OutOfTheBox-v0.2.0.zip"
(cd "$REPO_ROOT" && zip -qr "$DIST_DIR/SpatialForge-OutOfTheBox-v0.2.0.zip" docs scripts/launch_showcase.sh README.md README.zh-CN.md README.ja.md)

echo "[3/3] Packaging KMP Shared Core JVM JAR..."
if [[ -f "$REPO_ROOT/shared/build/libs/shared-jvm.jar" ]]; then
  cp "$REPO_ROOT/shared/build/libs/shared-jvm.jar" "$DIST_DIR/SpatialForge-Shared-Core-v0.2.0.jar"
fi

ls -lh "$DIST_DIR"
