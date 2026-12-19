#!/usr/bin/env bash
set -euo pipefail

# Fully reproducible zero-key offline demo for SpatialForge Agent Bench v1.0.0.
# Runs strictly deterministic simulated baselines (`is_simulated: true`) — NO API keys needed.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd "$BENCH_DIR/.." && pwd)"
DATASET_DIR="$REPO_ROOT/docs/bench/datasets/v1.0.0"
OUT_DIR="${1:-$REPO_ROOT/docs/bench/reports/offline_demo}"
SEED="${SEED:-20261219}"

PY_BIN="python3"
[[ -x "$REPO_ROOT/cloud/.venv/bin/python" ]] && PY_BIN="$REPO_ROOT/cloud/.venv/bin/python"

cd "$BENCH_DIR"

echo "[1/3] Verifying fixed dataset v1.0.0 SHA-256 checksums & anti-leakage..."
PYTHONPATH=. "$PY_BIN" -m spatialforge_bench.cli verify-dataset --dataset-dir "$DATASET_DIR"

echo "[2/3] Running 3 deterministic zero-key offline simulated baselines (seed=$SEED)..."
for provider in mock_oracle_noisy mock_loop_prone mock_center_bias; do
  PYTHONPATH=. "$PY_BIN" -m spatialforge_bench.cli run \
    --dataset-dir "$DATASET_DIR" \
    --provider "$provider" \
    --out-dir "$OUT_DIR" \
    --seed "$SEED" \
    --max-requests 400
done

echo "[3/3] Exporting multi-baseline comparison JSON & CSV..."
PYTHONPATH=. "$PY_BIN" -m spatialforge_bench.cli compare \
  --reports "$OUT_DIR/mock_oracle_noisy_report.json" \
            "$OUT_DIR/mock_loop_prone_report.json" \
            "$OUT_DIR/mock_center_bias_report.json" \
  --out-dir "$OUT_DIR"

echo "Done! Reports saved to $OUT_DIR (explicitly flagged is_simulated=true)."
echo "Start interactive workbench via: make run  ->  http://127.0.0.1:8080/bench/"
