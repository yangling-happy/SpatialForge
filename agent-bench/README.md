# SpatialForge Agent Bench

**English** · [简体中文](README.zh-CN.md)

[![Interactive Workbench](https://img.shields.io/badge/Interactive%20Workbench-GitHub%20Pages-2563eb?style=flat-square)](https://yangling-happy.github.io/SpatialForge/bench/)
[![Dataset](https://img.shields.io/badge/Dataset-v1.0.0%20%7C%20117%20Views%20%7C%208%20Tasks-18181b?style=flat-square)](../docs/bench/datasets/v1.0.0/dataset_manifest.json)
[![Zero-Key Demo](https://img.shields.io/badge/Offline%20Demo-Zero%20API%20Keys-059669?style=flat-square)](scripts/reproduce_offline_demo.sh)

**SpatialForge Agent Bench** is a standalone, reproducible evaluation suite for **multimodal spatial reasoning and GUI/navigation agents**, built directly on top of [SpatialForge](../README.md)'s 6 Three.js 3D store scenes (210 Draco/WebP `.glb` assets across `HIGH` / `MID` / `LOW` LOD tiers, semantic object annotations, and real rider navigation waypoint graphs).

> **Scientific Integrity & Scope Statement**
> 1. **Simulated vs. Live Separation**: Built-in offline baseline runs (`mock_oracle_noisy`, `mock_loop_prone`, `mock_center_bias`) are strictly tagged `is_simulated: true` (`SIMULATED OFFLINE BASELINE`). They exist exclusively for zero-key pipeline validation and interactive UI exploration and **must never be reported as real VLM benchmark scores**.
> 2. **Sim-to-Real Boundary**: Dataset `v1.0.0` renders SpatialForge's 6 reconstructed/synthetic 3D store environments. Scores measure spatial understanding and agent behavior within this structured 3D domain and **cannot be extrapolated directly to unrestricted real-world camera footage or open-world generalization**.

---

## Core Capabilities

- **Real Three.js Multi-View & Multi-LOD Capture (`capture/capture_threejs_views.mjs` + `docs/bench/capture.html`)**: Controllable camera position/look-at/FOV, real WebGL2 PBR screenshots across `HIGH` / `MID` / `LOW` LODs, multi-ray `THREE.Raycaster` occlusion checking, exact 3D-to-2D screen bounding boxes, and strict admission filters (`visible_ratio >= 0.45`, `area_ratio in [0.008, 0.72]`, `min_side >= 18px`) so hidden, out-of-frustum, or microscopic objects are never falsely labeled.
- **Anti-Leakage by Construction (`spatialforge_bench/anti_leakage.py`)**: All observation images use opaque content-hashed names (`obs_<12hex>.png`) with PNG text/EXIF chunks stripped; prompts use neutral visual descriptions audited against internal scene IDs, object IDs, `.glb` names, and LOD tags.
- **All 8 Evaluation Task Families (`v1.0.0`: 180 static samples + 12 closed-loop episodes)**:
  1. `object_localization` — 2D normalized bounding box prediction
  2. `spatial_relation` — Camera-frame left/right and front/back relations (ambiguous pairs rejected)
  3. `multiview_consistency` — Cross-view object correspondence + negative occlusion/out-of-view detection
  4. `navigation_next_step` — Single-step discrete navigation action decision
  5. `click_grounding` — GUI-style normalized target click coordinate `(x, y)` prediction
  6. `multistep_navigation` — Closed-loop interactive waypoint-graph navigation (`StoreNavigationEnv`)
  7. `repeated_action_detection` — Trajectory loop/oscillation diagnosis + live runtime repeated-action tracking
  8. `lod_robustness` — Paired `HIGH` vs `MID` vs `LOW` evaluation measuring exact compression degradation `Δ(LOW − HIGH)`
- **Unified `ModelProvider` Interface + Strict Budget Guardrails**: Supports OpenAI-compatible APIs, Zhipu GLM Vision (`open.bigmodel.cn/api/paas/v4`), MiniMax Multimodal (`api.minimax.io/v1`), Alibaba Qwen-VL (`dashscope.aliyuncs.com/compatible-mode/v1`), Local vLLM/Ollama, and zero-key offline mocks. Live calls require explicit `--allow-live-api` opt-in plus hard caps on requests, concurrency, tokens, and USD cost.
- **10 Standardized Metrics**: Accuracy, Grounding IoU (`mIoU` & `IoU@0.5`), Click Success Rate, Navigation Success Rate, SPL (Anderson et al. 2018), Average Steps, Repeated Action Rate, streaming TTFT, Total Inference Latency, and Token Usage / Est. Cost.
- **Interactive WebGL2 Workbench (`docs/bench/index.html`)**: Live Three.js 3D viewport synced to the exact model input camera, GT vs Prediction canvas overlays, step-by-step trajectory replay with red loop alerts, multi-model comparison (with custom `report.json` import), failure taxonomy filters, side-by-side `HIGH`/`MID`/`LOW` LOD visual diff, and JSON/CSV export.

---

## Documentation

| Document | Purpose |
| :--- | :--- |
| [Technical Survey (`docs/SURVEY.md`)](docs/SURVEY.md) | Literature & repo analysis of AndroidWorld, OSWorld, WebArena, VisualWebArena, Habitat 3.0, Embodied AI, GUI Agent benchmarks (ScreenSpot / Mind2Web / OS-Atlas / UI-TARS / ShowUI), and Spatial VLMs (SpatialVLM / VSI-Bench / BLINK / CV-Bench / MindCube) |
| [Metrics Specification (`docs/METRICS.md`)](docs/METRICS.md) | Exact mathematical formulas, preconditions, and limitations for all 10 metrics + LOD robustness deltas |
| [Technical Design (`docs/TECHNICAL_DESIGN.md`)](docs/TECHNICAL_DESIGN.md) | System architecture, pinhole projection & occlusion math, anti-leakage protocol, provider/budget design |

---

## Quick Start (Zero API Keys Required)

```bash
# 1. Verify dataset v1.0.0 SHA-256 checksums, anti-leakage, and reproduce the offline simulated demo
bash agent-bench/scripts/reproduce_offline_demo.sh

# 2. Run the automated test suite & linter
cd agent-bench && PYTHONPATH=. ../cloud/.venv/bin/pytest -v

# 3. Open the interactive 3D workbench locally (via SpatialForge Go Edge Gateway)
cd .. && make run
# Visit http://127.0.0.1:8080/bench/
```

### Running a Live Multimodal Model (Explicit Opt-In + Budget Caps)

```bash
# Example: Zhipu GLM Vision
ZHIPU_API_KEY="your-key" bash agent-bench/scripts/run_live_model_example.sh zhipu_glm glm-4v-plus

# Example: Qwen-VL (DashScope Compatible Mode)
DASHSCOPE_API_KEY="your-key" bash agent-bench/scripts/run_live_model_example.sh qwen_vl qwen2.5-vl-72b-instruct

# Example: MiniMax Multimodal
MINIMAX_API_KEY="your-key" bash agent-bench/scripts/run_live_model_example.sh minimax MiniMax-Text-01

# Example: Local vLLM / Ollama (still requires --allow-live-api via script)
bash agent-bench/scripts/run_live_model_example.sh local_vllm Qwen/Qwen2.5-VL-7B-Instruct
```

### Re-Capturing Dataset Views from Three.js (Optional)

Dataset `v1.0.0` is locked and SHA-256 verified in [`docs/bench/datasets/v1.0.0/`](../docs/bench/datasets/v1.0.0/dataset_manifest.json). To regenerate captures locally with Chrome + Three.js:

```bash
cd agent-bench
PYTHONPATH=. ../cloud/.venv/bin/python -m spatialforge_bench.cli plan-cameras --docs-dir ../docs --out /tmp/camera_plan.json
node capture/capture_threejs_views.mjs --docs-dir ../docs --plan /tmp/camera_plan.json --out-dir /tmp/raw_cap
PYTHONPATH=. ../cloud/.venv/bin/python -m spatialforge_bench.cli build-dataset --docs-dir ../docs --capture-dir /tmp/raw_cap --out-dir /tmp/new_ds
```
