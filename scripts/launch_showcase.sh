#!/usr/bin/env bash
set -euo pipefail

# SpatialForge — One-Click Out-of-the-Box Local 3D Showcase Launcher
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOCS_DIR="$(cd "$SCRIPT_DIR/../docs" && pwd)"
PORT="${1:-8080}"

echo "============================================================"
echo "  SpatialForge 3D Showcase (Zero-GPU Out-of-the-Box Mode)"
echo "  URL: http://localhost:${PORT}"
echo "  Press Ctrl+C to stop."
echo "============================================================"

(sleep 1 && (open "http://localhost:${PORT}" 2>/dev/null || xdg-open "http://localhost:${PORT}" 2>/dev/null || true)) &
cd "$DOCS_DIR"
exec python3 -m http.server "$PORT"
