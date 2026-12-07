# SpatialForge · End-to-Cloud AI 3D Spatial Creation & Adaptive LOD Engine

[![Open In Colab — 01 Spatial-LLM Fine-Tune](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/01_finetune_spatial_llm.ipynb)
[![Open In Colab — 02 Neural 3D LOD Baking](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/02_neural_3d_lod_pipeline.ipynb)
[![Open In Colab — 03 Live A100 Worker](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/03_realtime_gpu_worker.ipynb)
[![Open In Colab — 04 3DGS Room Scan](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/04_3dgs_hybrid_fusion.ipynb)

> **Natural Language → Fine-Tuned Spatial-LLM (`Qwen2.5-3B` QLoRA) → AABB Physics Solver → Neural 3D PBR Generation (`FLUX.1` + `Hunyuan3D-2`) → 3-Tier Adaptive LOD Pyramid → Kotlin Multiplatform Core → Native Android (Filament), iOS (RealityKit/ARKit), PC (Tauri) & Web (Three.js)**
>
> **100% Open-Source Weights ($0 Extra API Cost)** — Designed to extract maximum value from **Google Colab Pro+ (A100 / L4)** while staying **out-of-the-box playable offline** via pre-baked multi-LOD scenes on GitHub Pages.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Cloud["Colab Pro+ A100 GPU Worker ($0 API Cost)"]
        direction TB
        LLM["Spatial-LLM<br/>Qwen2.5-3B QLoRA + GGUF"] --> SOLVER["3D AABB Collision &<br/>Grounding Solver"]
        SOLVER --> GEN["Neural 3D Pipeline<br/>FLUX.1-schnell -> Hunyuan3D-2"]
        GEN --> LOD["3-Tier LOD Optimizer<br/>High / Mid / Low + Draco + Chamfer"]
        LOD --> API["FastAPI + SSE Stream<br/>+ VRAM Budget Manager"]
    end

    API -- "HTTPS / SSE (cloudflared)<br/>or Offline Pre-baked Fallback" --> KMP

    subgraph KMP["KMP Shared Core (:shared — Android / iOS / JS / JVM)"]
        direction TB
        NET["Ktor SSE Client &<br/>Offline Fallback"]
        POL["AdaptiveLodPolicy<br/>RAM / Thermal / Network"]
        CACHE["LruAssetCache +<br/>Pure-Kotlin SHA-256"]
        FOCUS["SpatialFocusEngine<br/>Bilingual NL -> 3D Orbit"]
    end

    KMP --> AND["Android App<br/>Compose + Google Filament"]
    KMP --> IOS["iOS App<br/>SwiftUI + RealityKit / ARKit"]
    KMP --> PC["PC Desktop & GitHub Pages<br/>Tauri v2 + Three.js WebGL2"]
```

---

## Measured Quantitative Benchmarks

### 1. 3D AABB Physics & Grounding Solver (`benchmarks/collision_benchmark.json`)
Simulated across **60 noisy un-tuned LLM layouts** (with overlapping XZ coordinates & floating/sinking Y offsets):

| Metric | Un-tuned Raw LLM Layout | After SpatialForge AABB Solver | Improvement |
| :--- | :---: | :---: | :---: |
| Total AABB Collisions (60 scenes) | `407` (`6.78 / scene`) | **`0`** (`0.0 / scene`) | **-100%** |
| Floating / Sinking Objects | `400` | **`0`** | **-100%** |
| Zero-Defect Physical Validity Rate | `0.0%` | **`100.0%`** | **+100 pp** |

### 2. Multi-Platform Adaptive 3-Tier LOD Pyramid (`benchmarks/lod_benchmark.json`)
Real measured binary `.glb` payloads shipped in `docs/scenes/`:

| Flagship Scene | Objects | HIGH LOD (PC) | MID LOD (Mobile AR) | LOW LOD (Cellular) | Mid Savings | Low Savings | Mid Chamfer Error |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Cyberpunk Developer Workstation** | 8 | `29,968` tris · `467.1 KB` | `10,960` tris · `210.2 KB` | `4,574` tris · `116.2 KB` | **-55.0%** | **-75.1%** | `20.77 mm` |
| **Minimalist Zen Tea Room** | 8 | `29,808` tris · `496.7 KB` | `10,386` tris · `197.4 KB` | `4,091` tris · `83.9 KB` | **-60.3%** | **-83.1%** | `16.63 mm` |
| **Mars Orbital Command Console** | 7 | `34,144` tris · `554.6 KB` | `12,243` tris · `246.8 KB` | `5,118` tris · `125.3 KB` | **-55.5%** | **-77.4%** | `23.51 mm` |

---

## Key Engineering Highlights

1. **Colab Pro+ A100 Compute Maximizer (`colab/` & `cloud/`)**
   - **QLoRA Fine-Tuning + Edge GGUF (`01_finetune_spatial_llm.ipynb`)**: Trains `Qwen2.5-3B-Instruct` via Unsloth QLoRA (`r=32`) on a 2,000-sample physics-verified 3D layout dataset, evaluates Schema Validity & Collision Rate, and exports `Q4_K_M` GGUF for on-device offline inference.
   - **VRAM Budget Manager (`cloud/spatial_forge/vram_manager.py`)**: Exclusively schedules `Spatial-LLM` → `FLUX.1-schnell` → `Hunyuan3D-2` inside a single 40GB A100/24GB L4 without OOM.
   - **Live GPU Worker (`03_realtime_gpu_worker.ipynb`)**: FastAPI + SSE progress streaming + free `cloudflared` Quick Tunnel with terminal QR code for instant mobile/PC pairing.
   - **3DGS Real-Scene Scanning (`04_3dgs_hybrid_fusion.ipynb`)**: Video → COLMAP → Nerfstudio `splatfacto` `.ply`/`.splat` reconstruction on A100. Full compute budget & VRAM playbook in [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md).

2. **True Multiplatform KMP Core (`shared/`)**
   - Targets **`androidTarget`**, **`iosArm64 / iosSimulatorArm64 / iosX64` (XCFramework)**, **`jvm`**, and **`js(IR)`** (with generated TypeScript definitions).
   - **`AdaptiveLodPolicy`**: Automatically chooses `HIGH / MID / LOW` based on platform, physical RAM, thermal throttling, metered cellular network, and AR 60fps budgets.
   - **`LruAssetCache` + Pure-Kotlin `Sha256`**: Byte-budgeted LRU cache rejecting corrupted `.glb` downloads across every platform without native crypto glue.
   - **`SpatialFocusEngine`**: Zero-latency bilingual (CN/EN) natural-language 3D camera targeting (e.g., *"放大看看机械键盘"* / *"zoom to mars globe"*).
   - **Graceful Offline Fallback**: Automatically falls back to pre-baked showcase scenes whenever the Colab GPU runtime sleeps.

3. **All-Platform Native Rendering**
   - **Web & GitHub Pages (`docs/`)**: Zero-build Three.js WebGL2 PBR showcase with real-time LOD switcher, FPS & cache telemetry HUD, raycast inspector, `.glb` export, and live SSE Colab pairing.
   - **PC Desktop (`desktop/`)**: Tauri v2 native desktop shell wrapping `docs/` with native Rust hardware profile detection (`get_desktop_hardware_profile`).
   - **Android (`androidApp/`)**: Jetpack Compose + Material 3 + **Google Filament (`SceneView`)** native `.glb` rendering wired directly to `:shared`.
   - **iOS (`iosApp/`)**: SwiftUI + **RealityKit / ARKit** Studio & one-tap **AR Tabletop Placement** mode.

---

## Quick Start (Out-of-the-Box)

### 1. Instant Web 3D Showcase (0 GPU Required)
```bash
cd docs && python3 -m http.server 8080
# Open http://localhost:8080 — switch scenes, toggle HIGH/MID/LOW LODs, or run Spatial Focus!
```
*(Or enable **GitHub Pages → Deploy from `main` branch `/docs` folder** for a permanent public Live Demo URL.)*

### 2. Cloud AI Pipeline & Tests (Local CPU or Colab A100)
```bash
cd cloud
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. pytest -v tests/test_pipeline.py
PYTHONPATH=. uvicorn spatial_forge.server:app --reload --port 8000
```

### 3. Kotlin Multiplatform Shared Core Tests & Targets
```bash
./gradlew :shared:jvmTest
# Build iOS XCFramework (on macOS):
./gradlew :shared:assembleSpatialForgeSharedXCFramework
# Build JS/TS library for Web/PC:
./gradlew :shared:jsBrowserProductionLibraryDistribution
```

### 4. PC Desktop (Tauri v2), Android & iOS
- **PC Desktop**: `cd desktop && npm install && npm run tauri dev`
- **Android**: Open root project in Android Studio and run `:androidApp`
- **iOS**: Open `iosApp/` in Xcode (iOS 17+, physical iPhone recommended for ARKit tabletop mode)

---

## Repository Layout

```text
SpatialForge/
├── colab/                  # 3 one-click Colab Pro+ A100 notebooks (QLoRA, 3D Baking, Live Worker)
├── cloud/                  # Python Spatial-LLM, AABB solver, VRAM manager, LOD optimizer, FastAPI SSE
├── shared/                 # Kotlin Multiplatform core (Android, iOS XCFramework, JVM, JS/TS)
├── androidApp/             # Android Jetpack Compose + Google Filament (SceneView) 3D client
├── iosApp/                 # iOS SwiftUI + RealityKit / ARKit tabletop AR client
├── desktop/                # PC Desktop Tauri v2 (Rust) shell
├── docs/                   # GitHub Pages Three.js showcase + 3 pre-baked multi-LOD scenes
├── benchmarks/             # Reproducible JSON benchmarks (collision solver & 3-tier LOD metrics)
└── .github/workflows/      # CI verifying Python pytest, KMP tests, and binary .glb integrity
```
