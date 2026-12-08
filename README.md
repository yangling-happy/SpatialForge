<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Hero Banner" width="100%" />

<p>
  <b>English</b> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a>
</p>

[![CI](https://img.shields.io/github/actions/workflow/status/yangling-happy/SpatialForge/ci.yml?branch=main&style=flat-square&color=18181b&labelColor=09090b&label=CI)](https://github.com/yangling-happy/SpatialForge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square&labelColor=09090b)](LICENSE)
[![Go Gateway](https://img.shields.io/badge/Go%20Edge%20Gateway-1.24%2B-18181b?style=flat-square&labelColor=09090b&logo=go&logoColor=white)](gateway-go/)
[![KMP](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JS%20%7C%20JVM-18181b?style=flat-square&labelColor=09090b&logo=kotlin&logoColor=white)](shared/)
[![Three.js](https://img.shields.io/badge/WebGL2-AgX%20%2B%2032--bit%20HDRI-18181b?style=flat-square&labelColor=09090b&logo=threedotjs&logoColor=white)](docs/)
[![Colab Pro+](https://img.shields.io/badge/Colab%20Pro%2B-A100%20%240%20API%20Cost-18181b?style=flat-square&labelColor=09090b&logo=googlecolab&logoColor=white)](colab/)

<p>
  <a href="#-demo-video--3a-showcase">Demo Video</a> ·
  <a href="#-architecture">Architecture</a> ·
  <a href="#-colab-pro-a100-notebooks">Colab A100</a> ·
  <a href="#-measured-benchmarks">Benchmarks</a> ·
  <a href="#-quick-start-out-of-the-box">Quick Start</a> ·
  <a href="#-engineering-governance">Quality Gates</a>
</p>

</div>

---

## 🎬 Demo Video & 3A Showcase

> **Edited Showcase Reel (`1280×800`, H.264 MP4 · 2.7 MB)** — watch directly below or download [`docs/media/spatialforge-demo.mp4`](docs/media/spatialforge-demo.mp4):

https://github.com/yangling-happy/SpatialForge/raw/main/docs/media/spatialforge-demo.mp4

<div align="center">
  <details open>
    <summary><b>Instant Auto-Play Preview (GIF Fallback)</b></summary>
    <br />
    <img src="docs/media/demo-walkthrough.gif" alt="SpatialForge 3A Interactive Walkthrough" width="92%" />
  </details>
</div>

<br />

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/media/scene-milanese-atelier.png" alt="Milanese Design Atelier" width="100%" />
      <br />
      <b>Milanese Design Atelier · Studio Dark</b>
      <br />
      <sub>10 PBR assets · 121,654 tris @ 120 FPS · Walnut Grain + 32-bit Atelier HDRI</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/media/scene-tactical-foundry.png" alt="Tactical Armory Foundry" width="100%" />
      <br />
      <b>Tactical Armory Foundry · Studio Dark</b>
      <br />
      <sub>11 PBR assets · 107,772 tris @ 120 FPS · Brushed Gunmetal + Foundry HDRI</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/media/scene-spatial-focus-mid.png" alt="Spatial Focus MID LOD" width="100%" />
      <br />
      <b>Spatial Focus ("战术头盔") · MID LOD</b>
      <br />
      <sub>45,553 tris · 778.4 KB (<b>-70.4%</b>) · <b>83 ms</b> Draco load · 0 Collisions</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/media/scene-curator-light.png" alt="Curator Studio Gallery Light Theme" width="100%" />
      <br />
      <b>Curator Studio Gallery · Gallery Light</b>
      <br />
      <sub>11 PBR assets · 107,164 tris · Apple / Vercel Light UI · <b>144 ms</b> load</sub>
    </td>
  </tr>
</table>

---

## 🏗️ Architecture

```mermaid
flowchart LR
    subgraph Cloud["Colab Pro+ A100 Python Worker ($0 API Cost)"]
        direction TB
        LLM["Spatial-LLM<br/>Qwen2.5-3B QLoRA + DPO + GGUF"] --> SOLVER["N-Level Nested AABB<br/>Physics & Grounding Solver"]
        SOLVER --> GEN["Neural 3D PBR Pipeline<br/>FLUX.1-schnell -> Hunyuan3D-2"]
        GEN --> LOD["glTF-Transform 3-Tier LOD<br/>Meshopt + Draco + Sharp WebP"]
        LOD --> PYAPI["FastAPI SSE Worker<br/>+ SQLite Job Store + VRAM Manager"]
    end

    PYAPI <-->|"Auto-Register & Heartbeat<br/>Zero-Buffering SSE Proxy"| GO

    subgraph GO["Go Edge Gateway (gateway-go/)"]
        direction TB
        REG["Worker Registry &<br/>Circuit Breaker"]
        RL["Token-Bucket Limiter &<br/>Prometheus /metrics"]
        FB["Offline Pre-Baked Fallback &<br/>Static 3D Asset Server"]
    end

    GO --> KMP

    subgraph KMP["Kotlin Multiplatform Core (:shared — Android / iOS / JS / JVM)"]
        direction TB
        NET["Ktor SSE Client & Fallback"]
        SPATIAL["Math3D + BVH + Frustum + Octree"]
        CACHE["LruAssetCache + FIPS SHA-256"]
        SYNC["SceneDiffEngine + Undo/Redo + EdgeLLM"]
    end

    KMP --> AND["Android App<br/>Compose + Google Filament"]
    KMP --> IOS["iOS App<br/>SwiftUI + RealityKit / ARKit"]
    KMP --> PC["PC Desktop & Web Showcase<br/>Tauri v2 + Modular Three.js AgX"]
```

### Multi-Platform Capability Matrix

| Layer | Stack | Engineering Highlights |
| :--- | :--- | :--- |
| **Go Edge Gateway** (`gateway-go/`) | Go 1.24+ stdlib (`net/http`) | Colab GPU worker pool registry, heartbeat circuit breaker, zero-buffering SSE reverse proxy, per-IP token-bucket limiter, Prometheus `/metrics`, single-binary static showcase host (`go test -race` verified) |
| **Colab A100 Cloud** (`cloud/`, `colab/`) | Python · FastAPI · PyTorch · glTF-Transform | Unsloth QLoRA + DPO physics reward builder + `Q4_K_M` GGUF export, N-level nested AABB solver, SQLite persistent job queue, `VramBudgetManager`, Meshoptimizer + Draco + WebP 3-tier LOD baker |
| **KMP Shared Core** (`shared/`) | Kotlin 2.1 Multiplatform (`allWarningsAsErrors`) | `Math3D` (Quat/Mat4/Ray), `BvhSpatialIndex`, `Frustum` 6-plane culler, `OctreeIndex`, `SceneDiffEngine`, `SceneCommandStack`, `FrameProfiler`, `AdaptiveLodPolicy`, pure-Kotlin `Sha256` LRU cache, `EdgeSpatialLlmEngine` |
| **Web & PC Desktop** (`docs/`, `desktop/`) | Modular ES Three.js WebGL2 + Tauri v2 (Rust) | `AgXToneMapping`, real 32-bit Poly Haven HDRIs, procedural walnut/gunmetal/marble PBR enhancer, architectural room shell, Catmull-Rom `CameraSequencer`, Apple/Vercel Dark & Light UI, Cinema mode (`H`) |
| **Android & iOS** (`androidApp/`, `iosApp/`) | Jetpack Compose + Filament / SwiftUI + RealityKit ARKit | Native `.glb` PBR rendering, AR tabletop horizontal plane anchoring, neutral minimalist Studio UI synced with KMP core |

---

## ⚡ Colab Pro+ A100 Notebooks

All generative models use **100% open-source weights ($0 extra API cost)**. See [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md) for VRAM residency and compute-unit budgeting.

| # | Notebook | Capabilities | Launch |
| :-: | :--- | :--- | :---: |
| **01** | [`01_finetune_spatial_llm.ipynb`](colab/01_finetune_spatial_llm.ipynb) | Unsloth QLoRA (`Qwen2.5-3B`) + Physics Reward DPO Pairs + `Q4_K_M` GGUF Edge Export | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/01_finetune_spatial_llm.ipynb) |
| **02** | [`02_neural_3d_lod_pipeline.ipynb`](colab/02_neural_3d_lod_pipeline.ipynb) | `FLUX.1-schnell` + `Hunyuan3D-2` Batch PBR Baking + 3-Tier Meshopt/Draco/WebP LODs | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/02_neural_3d_lod_pipeline.ipynb) |
| **03** | [`03_realtime_gpu_worker.ipynb`](colab/03_realtime_gpu_worker.ipynb) | Live FastAPI SSE Worker + Free `cloudflared` Tunnel + Auto-Register to Go Edge Gateway | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/03_realtime_gpu_worker.ipynb) |
| **04** | [`04_3dgs_hybrid_fusion.ipynb`](colab/04_3dgs_hybrid_fusion.ipynb) | Smartphone Video → COLMAP + Nerfstudio `splatfacto` 3DGS Reconstruction | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/04_3dgs_hybrid_fusion.ipynb) |

---

## 📊 Measured Benchmarks

<div align="center">
  <img src="docs/media/benchmark-lod.svg" alt="Adaptive 3-Tier LOD Benchmark" width="94%" />
  <br /><br />
  <img src="docs/media/benchmark-collision.svg" alt="AABB Physics Solver Benchmark" width="94%" />
</div>

---

## 🚀 Quick Start (Out-of-the-Box)

### Option A · Single-Command Go Edge Gateway + Browsable 3D Website (Recommended)
```bash
git clone https://github.com/yangling-happy/SpatialForge.git
cd SpatialForge
cd gateway-go && go run ./cmd/spatialforge-gateway --addr :8080 --docs ../docs
# Open http://localhost:8080 (Web 3A Showcase + /healthz + /metrics + /api/v1/scenes)
```

### Option B · Zero-Dependency Static Showcase Launcher
```bash
./scripts/launch_showcase.sh
# Automatically serves docs/ and opens http://localhost:8080
```

### Option C · Build All Portable Deliverable Packages (`dist/`)
```bash
./gradlew :shared:jvmJar --no-daemon
./scripts/package_deliverables.sh
# Produces:
#   dist/spatialforge-gateway                   (standalone native Go gateway binary)
#   dist/SpatialForge-OutOfTheBox-v0.2.0.zip    (portable offline 3D website bundle)
#   dist/SpatialForge-Shared-Core-v0.2.0.jar    (compiled KMP core library)
```

<details>
<summary><b>Build &amp; Test Commands (Cloud · Go · KMP · Android · iOS · Tauri)</b></summary>

```bash
# 1. Go Edge Gateway (vet + race tests)
cd gateway-go && go vet ./... && go test -v -race ./...

# 2. Cloud AI Pipeline (Ruff lint + Pytest integration suite)
cd cloud && ruff check . && PYTHONPATH=. pytest -v

# 3. Kotlin Multiplatform Core + Android Filament App
./gradlew :shared:jvmTest :shared:compileKotlinJs :shared:compileKotlinIosSimulatorArm64 :androidApp:compileDebugKotlin --no-daemon

# 4. iOS SwiftUI + RealityKit syntax verification (macOS)
swiftc -parse iosApp/SpatialForgeApp/*.swift

# 5. PC Desktop Tauri v2
cd desktop && npm install && npm run tauri dev
```
</details>

---

## 🛡️ Engineering Governance

- **CI Quality Gates** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)): Enforces Conventional Commits regex, Python `ruff` + `pytest`, Go `go vet` + `go test -race`, KMP `allWarningsAsErrors` + multi-target builds, modular JS syntax verification, and binary `.glb` header validation on every push.
- **GitHub Pages & Release Packaging**: Automated deployment via [`pages.yml`](.github/workflows/pages.yml) and [`release.yml`](.github/workflows/release.yml). See [`CONTRIBUTING.md`](CONTRIBUTING.md).

---

<div align="center">
  <sub>Licensed under <a href="LICENSE">MIT</a> · SpatialForge</sub>
</div>
