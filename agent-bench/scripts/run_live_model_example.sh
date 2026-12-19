#!/usr/bin/env bash
set -euo pipefail

# Explicit opt-in live model evaluation template with strict request, concurrency, token, and USD cost limits.
# Usage examples:
#   ZHIPU_API_KEY=...     ./scripts/run_live_model_example.sh zhipu_glm glm-4v-plus
#   DASHSCOPE_API_KEY=... ./scripts/run_live_model_example.sh qwen_vl qwen2.5-vl-72b-instruct
#   MINIMAX_API_KEY=...   ./scripts/run_live_model_example.sh minimax MiniMax-Text-01
#   OPENAI_API_KEY=...    ./scripts/run_live_model_example.sh openai gpt-4o-mini
#   ./scripts/run_live_model_example.sh local_vllm Qwen/Qwen2.5-VL-7B-Instruct

PROVIDER="${1:-}"
MODEL="${2:-}"

if [[ -z "$PROVIDER" ]]; then
  echo "Usage: $0 <openai|zhipu_glm|minimax|qwen_vl|local_vllm|local_ollama> [model_name]"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd "$BENCH_DIR/.." && pwd)"
DATASET_DIR="$REPO_ROOT/docs/bench/datasets/v1.0.0"
OUT_DIR="$BENCH_DIR/reports/live_${PROVIDER}"

PY_BIN="python3"
[[ -x "$REPO_ROOT/cloud/.venv/bin/python" ]] && PY_BIN="$REPO_ROOT/cloud/.venv/bin/python"

cd "$BENCH_DIR"

EXTRA_ARGS=()
[[ -n "$MODEL" ]] && EXTRA_ARGS+=(--model "$MODEL")

echo "Running LIVE model evaluation: provider=$PROVIDER model=${MODEL:-<default>} (strict budget caps enabled)"
PYTHONPATH=. "$PY_BIN" -m spatialforge_bench.cli run \
  --dataset-dir "$DATASET_DIR" \
  --provider "$PROVIDER" \
  "${EXTRA_ARGS[@]}" \
  --allow-live-api \
  --max-requests "${MAX_REQUESTS:-60}" \
  --max-concurrency "${MAX_CONCURRENCY:-2}" \
  --max-tokens "${MAX_TOKENS:-120000}" \
  --max-cost-usd "${MAX_COST_USD:-1.00}" \
  --input-cost-per-1m "${INPUT_COST_PER_1M:-0.50}" \
  --output-cost-per-1m "${OUTPUT_COST_PER_1M:-1.50}" \
  --max-samples "${MAX_SAMPLES:-40}" \
  --max-episodes "${MAX_EPISODES:-4}" \
  --out-dir "$OUT_DIR"

echo "Live report written to $OUT_DIR. Import ${PROVIDER}_report.json in /bench/ UI to compare."
