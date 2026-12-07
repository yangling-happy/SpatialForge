#!/usr/bin/env bash
set -euo pipefail

# Build portable out-of-the-box deliverable packages in dist/
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DIST_DIR="$REPO_ROOT/dist"

mkdir -p "$DIST_DIR"

echo "[1/2] Packaging portable Zero-GPU Web 3D Showcase zip..."
(cd "$REPO_ROOT" && zip -qr "$DIST_DIR/SpatialForge-Web-Showcase-v0.1.0.zip" docs scripts/launch_showcase.sh README.md)

echo "[2/2] Packaging KMP Shared Core JVM JAR..."
if [[ -f "$REPO_ROOT/shared/build/libs/shared-jvm.jar" ]]; then
  cp "$REPO_ROOT/shared/build/libs/shared-jvm.jar" "$DIST_DIR/SpatialForge-Shared-Core-v0.1.0.jar"
fi

ls -lh "$DIST_DIR"
