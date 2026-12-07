<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Hero Banner" width="100%" />

<br />

[![CI Status](https://img.shields.io/github/actions/workflow/status/yangling-happy/SpatialForge/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/yangling-happy/SpatialForge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-22d3ee?style=for-the-badge)](LICENSE)
[![Kotlin Multiplatform](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JS%20%7C%20JVM-7F52FF?style=for-the-badge&logo=kotlin&logoColor=white)](shared/)
[![Three.js WebGL2](https://img.shields.io/badge/WebGL2-Three.js%20%2B%20UnrealBloom-000000?style=for-the-badge&logo=threedotjs&logoColor=white)](docs/)
[![Tauri v2](https://img.shields.io/badge/PC%20Desktop-Tauri%20v2-FFC131?style=for-the-badge&logo=tauri&logoColor=black)](desktop/)
[![Colab A100](https://img.shields.io/badge/Colab%20Pro%2B-A100%20%240%20API%20Cost-F9AB00?style=for-the-badge&logo=googlecolab&logoColor=white)](colab/)

<h3>
  <a href="#-live-showcase--aaa-visual-gallery">Showcase</a>
  <span> · </span>
  <a href="#-colab-pro-a100-workflows-0-extra-api-cost">Colab A100</a>
  <span> · </span>
  <a href="#-measured-benchmarks">Benchmarks</a>
  <span> · </span>
  <a href="#-architecture">Architecture</a>
  <span> · </span>
  <a href="#-quick-start-out-of-the-box">Quick Start</a>
  <span> · </span>
  <a href="#-engineering-governance">Quality Gates</a>
</h3>

<p>
  <b>SpatialForge</b> is an end-to-cloud AI 3D spatial creation &amp; adaptive LOD rendering engine.<br />
  Fine-tunes a physics-aware <b>Spatial-LLM (Qwen2.5-3B QLoRA)</b> on <b>Colab Pro+ A100</b>, synthesizes PBR 3D assets with <b>FLUX.1 + Hunyuan3D-2</b>, bakes <b>3-tier Meshoptimizer + Draco + WebP LOD pyramids</b> (up to <b>-89.5%</b> payload reduction), and streams them through a unified <b>Kotlin Multiplatform (KMP)</b> core to native <b>Android (Filament)</b>, <b>iOS (RealityKit / ARKit)</b>, <b>PC (Tauri v2)</b>, and <b>Web (Three.js)</b> clients.
</p>

<br />

<img src="docs/media/demo-walkthrough.gif" alt="SpatialForge AAA Interactive 3D Walkthrough" width="94%" />

<p><sub><i>Live capture from SpatialForge WebGL2 AAA PBR Engine (UnrealBloom + Studio HDRI IBL + Wet Concrete PBR + Adaptive 3-Tier LOD @ 120 FPS).</i></sub></p>

</div>

---

## ✨ Live Showcase & AAA Visual Gallery

> **Zero-GPU Out-of-the-Box Experience**: Run `./scripts/launch_showcase.sh` locally (or enable **GitHub Pages → `/docs`**) to explore all pre-baked AAA PBR scenes at **120 FPS**, toggle **HIGH / MID / LOW LODs** live, inspect real SHA-256 checksums, download `.glb` assets, or trigger bilingual natural-language **Spatial Focus**.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/media/scene-cyberpunk-armory.png" alt="Cyberpunk Tactical Workbench" width="100%" />
      <br />
      <b>Cyberpunk Tactical Workbench (HIGH LOD)</b>
      <br />
      <sub>31,512 tris · 1,219.8 KB · 120 FPS · UnrealBloom + Volumetric Rim</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/media/scene-spatial-focus-mid-lod.png" alt="Spatial Focus Close-Up at MID LOD" width="100%" />
      <br />
      <b>Spatial Focus ("放大看看头盔") @ MID LOD</b>
      <br />
      <sub>13,402 tris · 332.5 KB (<b>-72.7%</b>) · <b>21 ms load</b> · Draco + WebP PBR</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/media/scene-noir-atelier.png" alt="Noir Collector's Atelier" width="100%" />
      <br />
      <b>Noir Collector's Atelier (HIGH LOD)</b>
      <br />
      <sub>70,026 tris · 1,925.4 KB · Brass/Leather PBR + Velvet <code>KHR_materials_sheen</code></sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/media/scene-orbital-recon.png" alt="Orbital Recon Command Bay" width="100%" />
      <br />
      <b>Orbital Recon Command Bay (HIGH LOD)</b>
      <br />
      <sub>81,610 tris · 2,223.9 KB · <b>65 ms load</b> @ 120 FPS · Mars Atmosphere</sub>
    </td>
  </tr>
</table>

---

## ⚡ Colab Pro+ A100 Workflows ($0 Extra API Cost)

Every AI model in SpatialForge uses **100% open-source weights** managed by [`VramBudgetManager`](cloud/spatial_forge/vram_manager.py) to prevent OOM on a single 40 GB A100 / 24 GB L4 runtime. See the full compute-unit allocation guide in [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md).

| # | Notebook | Purpose | Open-Source Stack | Launch |
| :-: | :--- | :--- | :--- | :---: |
| **01** | [`01_finetune_spatial_llm.ipynb`](colab/01_finetune_spatial_llm.ipynb) | Fine-tune Spatial-LLM + GGUF Edge Export | `Unsloth QLoRA (r=32)` · `Qwen2.5-3B-Instruct` · `Q4_K_M GGUF` | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/01_finetune_spatial_llm.ipynb) |
| **02** | [`02_neural_3d_lod_pipeline.ipynb`](colab/02_neural_3d_lod_pipeline.ipynb) | Batch Neural 3D PBR & 3-Tier LOD Baking | `FLUX.1-schnell` · `Hunyuan3D-2` · `Meshoptimizer + Draco + WebP` | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/02_neural_3d_lod_pipeline.ipynb) |
| **03** | [`03_realtime_gpu_worker.ipynb`](colab/03_realtime_gpu_worker.ipynb) | Live HTTPS/SSE Worker for All Clients | `FastAPI SSE` · Free `cloudflared` Tunnel · Terminal QR Pairing | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/03_realtime_gpu_worker.ipynb) |
| **04** | [`04_3dgs_hybrid_fusion.ipynb`](colab/04_3dgs_hybrid_fusion.ipynb) | Real-Room 3D Gaussian Splatting Scan | `COLMAP SfM` · `Nerfstudio splatfacto` · `.ply/.splat` Export | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/04_3dgs_hybrid_fusion.ipynb) |

---

## 📊 Measured Benchmarks

All metrics below are reproduced directly from [`benchmarks/lod_benchmark.json`](benchmarks/lod_benchmark.json) and [`benchmarks/collision_benchmark.json`](benchmarks/collision_benchmark.json).

<div align="center">
  <img src="docs/media/benchmark-lod.svg" alt="Adaptive 3-Tier LOD Pyramid Benchmark" width="96%" />
  <br /><br />
  <img src="docs/media/benchmark-collision.svg" alt="3D AABB Physics & Grounding Solver Benchmark" width="96%" />
</div>

---

## 🏗️ Architecture

```mermaid
flowchart LR
    subgraph Cloud["Colab Pro+ A100 GPU Worker ($0 API Cost)"]
        direction TB
        LLM["Spatial-LLM<br/>Qwen2.5-3B QLoRA + GGUF"] --> SOLVER["3D AABB Collision &<br/>Grounding Solver"]
        SOLVER --> GEN["Neural 3D PBR Synthesis<br/>FLUX.1-schnell -> Hunyuan3D-2"]
        GEN --> LOD["glTF-Transform 3-Tier LOD<br/>Meshopt + Draco + WebP"]
        LOD --> API["FastAPI SSE Stream<br/>+ VramBudgetManager"]
    end

    API -- "HTTPS / SSE (cloudflared)<br/>or Offline Pre-baked Fallback" --> KMP

    subgraph KMP["Kotlin Multiplatform Core (:shared — Android / iOS / JS / JVM)"]
        direction TB
        NET["Ktor SSE Client &<br/>Offline Showcase Fallback"]
        POL["AdaptiveLodPolicy +<br/>FrameProfiler Thermal Guard"]
        CACHE["LruAssetCache +<br/>Pure-Kotlin FIPS SHA-256"]
        MATH["Math3D + BVH Raycast +<br/>Undo/Redo Command Stack"]
        FOCUS["SpatialFocusEngine<br/>Bilingual NL -> 3D Orbit"]
    end

    KMP --> AND["Android App<br/>Compose + Google Filament"]
    KMP --> IOS["iOS App<br/>SwiftUI + RealityKit / ARKit"]
    KMP --> PC["PC Desktop & GitHub Pages<br/>Tauri v2 + Three.js UnrealBloom"]
```

### All-Platform Capability Matrix

| Surface | Tech Stack | KMP Shared Core | Rendering & Key Capabilities |
| :--- | :--- | :---: | :--- |
| **Web (GitHub Pages)** | Three.js WebGL2 · ESM (Zero-Build) | JS / TS Contract | `UnrealBloomPass`, Procedural Studio HDRI, Wet Concrete PBR, Live LOD & SSE Pairing |
| **PC Desktop** | Tauri v2 (Rust) + Three.js | JS / Rust Profile | Native macOS/Windows app wrapping `docs/`, Rust hardware profiler (`get_desktop_hardware_profile`) |
| **Android** | Kotlin · Jetpack Compose · SceneView | Direct `:shared` | Native **Google Filament** PBR `.glb` rendering, LRU byte cache, ARCore-ready manifest |
| **iOS** | Swift · SwiftUI · RealityKit / ARKit | `SpatialForgeShared` XCFramework | Studio 3D viewport + one-tap **ARKit Horizontal Tabletop Placement** |
| **Cloud / Colab** | Python · FastAPI · PyTorch · glTF-Transform | Shared JSON Schema | QLoRA fine-tuning, AABB solver, VRAM residency manager, Meshopt+Draco+WebP baker |

---

## 🚀 Quick Start (Out-of-the-Box)

### 1. Launch the Browsable 3D Showcase in 1 Command (No GPU Needed)
```bash
git clone https://github.com/yangling-happy/SpatialForge.git
cd SpatialForge
./scripts/launch_showcase.sh
# Opens http://localhost:8080 automatically — switch AAA scenes, toggle HIGH/MID/LOW LODs, or run Spatial Focus!
```

### 2. Build Portable Deliverable Packages (`dist/`)
```bash
./gradlew :shared:jvmJar --no-daemon
./scripts/package_deliverables.sh
# Outputs: dist/SpatialForge-Web-Showcase-v0.1.0.zip & dist/SpatialForge-Shared-Core-v0.1.0.jar
```

<details>
<summary><b>3. Run Cloud Pipeline, KMP Multi-Target Tests, Desktop, Android &amp; iOS</b></summary>

#### Cloud AI Pipeline & Tests
```bash
cd cloud
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt ruff
ruff check .
PYTHONPATH=. pytest -v tests/test_pipeline.py
PYTHONPATH=. uvicorn spatial_forge.server:app --reload --port 8000
```

#### Kotlin Multiplatform Core & Android Build
```bash
./gradlew :shared:jvmTest :shared:compileKotlinJs :shared:compileKotlinIosSimulatorArm64 :androidApp:compileDebugKotlin --no-daemon
```

#### PC Desktop (Tauri v2) & iOS (Xcode)
```bash
# PC Desktop
cd desktop && npm install && npm run tauri dev

# iOS Swift syntax verification (macOS)
swiftc -parse iosApp/SpatialForgeApp/*.swift
```
</details>

---

## 🛡️ Engineering Governance & Code Quality Gates

SpatialForge enforces automated quality constraints across every language in the monorepo (see [`CONTRIBUTING.md`](CONTRIBUTING.md)):

- **Commit Hygiene**: Enforced via [`.githooks/commit-msg`](.githooks/commit-msg) and CI `commit-lint` job (`Conventional Commits` regex + atomic granularity).
- **Python Quality Gate**: [`cloud/pyproject.toml`](cloud/pyproject.toml) enforces `ruff check` (`E, F, I, B, UP, SIM`) with 0 warnings + `pytest` SSE & physics integration suite.
- **Kotlin Multiplatform Gate**: `:shared` compiles with `allWarningsAsErrors = true` across JVM, JS(IR), iOS Native (`iosSimulatorArm64`), and Android targets + unit tests covering `Math3D`, `BvhSpatialIndex`, `SceneCommandStack`, `FrameProfiler`, `Sha256`, `LruAssetCache`, `AdaptiveLodPolicy`, and `SpatialFocusEngine`.
- **Binary Asset Gate**: CI validates `docs/scenes/catalog.json` and verifies `glTF` binary headers for every HIGH/MID/LOW `.glb` asset on every push.

---

## 🗺️ Roadmap

- [x] **v0.1 · AAA End-to-Cloud Foundation**: Colab Pro+ A100 notebooks (QLoRA + FLUX/Hunyuan3D-2 + Live SSE Worker + 3DGS), glTF-Transform Meshopt+Draco+WebP 3-tier LOD pipeline, KMP core (`Math3D`, `BVH`, `Undo/Redo`, `FrameProfiler`, `SHA-256 LRU`, `AdaptiveLOD`), Three.js AAA UnrealBloom showcase, Tauri PC, Android Filament & iOS RealityKit apps.
- [ ] **v0.2 · Multi-Module KMP SDK & Edge Inference**: Split `:shared` into modular artifacts (`:core-math`, `:core-physics`, `:core-scene`, `:core-cache`, `:core-edge-llm`) + `llama.cpp` / `GGUF` on-device Spatial-LLM runner.
- [ ] **v0.3 · Full Web/PC Studio Editor**: Interactive Transform Gizmos, PBR Material Graph Inspector, Split-Screen LOD Diff Viewer, and Timeline WebM Camera Recorder.
- [ ] **v1.0 · Collaborative Real-Time Multi-Device AR**: WebSocket CRDT scene sync so edits on PC Studio reflect instantaneously in iOS ARKit & Android Filament.

---

<div align="center">
  <sub>Built with ❤️ for cross-platform 3D graphics &amp; AI systems engineering · Licensed under <a href="LICENSE">MIT</a></sub>
</div>
