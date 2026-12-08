<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

**English** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ A100](https://img.shields.io/badge/Colab%20Pro%2B-A100%20%240%20API%20Cost-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20Edge%20Gateway-SSE%20%2B%20Fallback-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/Kotlin%20Multiplatform-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square)](LICENSE)

<h3>Turn a 45-second smartphone walkthrough video into an interactive 3D offline store map:<br/>Last-100m Delivery Rider Navigation &amp; Consumer Transparent 3D Open-Kitchen Audit.</h3>

</div>

---

## Product Walkthrough (End-to-End User Flow)

> **Product Perspective**: ① Merchant / rider uploads a 45s phone walkthrough video → ② Delivery rider opens **Rider Mode** (`MID/LOW` LOD saves **71%–88.9%** cellular data in B1/B2 malls) and follows the **3D floor route** at 1.55m eye height straight to the pickup shelf → ③ Consumer switches to **Consumer Mode** (`HIGH` LOD) to inspect verified **3D Open-Kitchen Audit** zones (Grade A · 98/100) → ④ Instant **Dark Studio / Apple Light Gallery** theme switching across Web, Android, and iOS.

<div align="center">
  <img src="docs/media/product-user-flow.gif" alt="SpatialForge Product User Flow" width="94%"/>
  <br/>
  <sub>
    <strong>Edited 1280×800 H.264 Demo Reel (25.7s, 30 FPS):</strong>
    <a href="docs/media/spatialforge-demo.mp4">Watch / Download <code>docs/media/spatialforge-demo.mp4</code></a>
  </sub>
</div>

---

## Why SpatialForge? (Real End-to-Cloud Pain Points)

| Real-World Problem | Why Existing 2D Apps Fail | How SpatialForge Solves It (End-Cloud Synergy) |
| :--- | :--- | :--- |
| **Delivery Rider Last-100m Lost in B1/B2 Malls** | Flat 2D maps lack indoor floor landmarks, escalators, and hidden rider pickup windows — costing riders 3–5 minutes per order during lunch peak under weak B1/B2 cellular signal. | **Edge**: KMP `RouteWalkthroughEngine` loads `LOW`/`MID` LOD (**355 KB, -88.9%**) and plays a 1.55m first-person 3D floor-ribbon walkthrough straight to Pickup Shelf `A04` / `B12` / `C02`. |
| **Consumer Open-Kitchen Trust Deficit** | Static storefront photos can be staged or outdated; live RTSP cameras are blurry, high-bandwidth, and hard to orient spatially. | **Cloud + Edge**: Colab Pro+ A100 runs `Qwen2.5-VL` on privacy-masked walkthrough keyframes to anchor verified `KitchenAuditItem` pins (`304 Stainless Prep Bench`, `4°C Cold-Chain Storage`) inspectable in full `HIGH` LOD 3D. |
| **Expensive 3D Mapping & Idle GPU Costs** | Proprietary 3D APIs and 24/7 cloud GPUs burn $500+/mo even when no stores are being onboarded. | **Colab A100 + Go Edge Gateway**: Scan & bake a store once on Colab Pro+ A100 (~5.5 compute units, **$0 extra API cost**); serve tens of thousands of lunch-peak riders via a 6.6 MB zero-dependency **Go Edge Gateway** with automatic offline fallback. |

---

## Live 3A Store Map Gallery (Real Browser Captures · 0 Console Errors)

<table>
  <tr>
    <td width="50%">
      <img src="docs/media/store-02-rider-route.png" alt="B1 Specialty Coffee Bar Rider 3D Floor Route"/>
      <br/><sub><strong>B1 Specialty Coffee Bar (Rider Mode · MID LOD · 98 FPS)</strong><br/>3D floor ribbon &amp; numbered spatial pins guiding from B1 escalator to Pickup Shelf A04 (-71.5% cellular payload).</sub>
    </td>
    <td width="50%">
      <img src="docs/media/store-03-rider-walkthrough.png" alt="Rider First-Person 1.55m Walkthrough"/>
      <br/><sub><strong>First-Person 1.55m Rider Walkthrough (STEP 4/5 · 5.5m left)</strong><br/>Catmull-Rom eye-height walkthrough with floating Apple-minimalist step navigation banner.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/media/store-04-consumer-kitchen.png" alt="Consumer Open-Kitchen 3D Hygiene Audit"/>
      <br/><sub><strong>Consumer Open-Kitchen 3D Audit (HIGH LOD · 120 FPS)</strong><br/>Click any verified 3D audit pin (Grade A · 98/100) to inspect the 304 brushed stainless prep bench &amp; sanitized tools.</sub>
    </td>
    <td width="50%">
      <img src="docs/media/store-06-bakery-light.png" alt="Artisan Craft Bakery Light Gallery Theme"/>
      <br/><sub><strong>Artisan Craft Bakery (Light Gallery Theme · 113 FPS)</strong><br/>Neutral Apple / Vercel Light &amp; Dark UI with 32-bit Poly Haven HDRI, AgX tone mapping &amp; 0 AABB collisions.</sub>
    </td>
  </tr>
</table>

---

## End-to-Cloud Architecture

```mermaid
flowchart LR
    subgraph CAPTURE["1. Edge Video Capture (Merchant / Rider Phone)"]
        V["45s 1080p Walkthrough Video"] --> VI["video_ingest.py\nLaplacian Blur Reject + Face Privacy Mask"]
    end

    subgraph COLAB["2. Cloud Factory — Google Colab Pro+ A100 ($0 Extra API)"]
        VI --> GS["COLMAP + Nerfstudio 3DGS\n(Notebook 04)"]
        VI --> VLM["Qwen2.5-VL-7B (4-bit)\nPOI & Kitchen Audit (Notebook 02)"]
        VLM --> LLM["Spatial-LLM QLoRA+DPO\n+ Multi-Tier AABB Solver (Notebook 01)"]
        LLM --> LOD["glTF-Transform 3-Tier LOD\nMeshopt + Draco + WebP (High/Mid/Low)"]
        LOD --> WORKER["FastAPI SSE Worker\ncloudflared Tunnel (Notebook 03)"]
    end

    subgraph GATEWAY["3. Go Edge Gateway (Lunch-Peak Serving)"]
        WORKER -->|POST /internal/workers/register| GO["gateway-go (6.6 MB Binary)\nCircuit Breaker · Token Bucket · /metrics"]
        GO -->|Fallback: offline-fallback| BAKED["Immutable Store Bundles\nscene.json + 3-Tier .glb"]
    end

    subgraph CLIENTS["4. Cross-Platform Clients (Kotlin Multiplatform Core)"]
        GO --> KMP["shared/ KMP Core\nRouteWalkthroughEngine · AdaptiveLodPolicy\nSpatialFocusEngine · LruAssetCache"]
        KMP --> WEB["WebGL2 Three.js\n(docs/ · Dark & Light)"]
        KMP --> AND["Android Compose\n+ Google Filament"]
        KMP --> IOS["iOS SwiftUI\n+ RealityKit / ARKit"]
        KMP --> PC["Desktop Tauri v2\n(Rust Shell)"]
    end
```

---

## Google Colab Pro+ A100 Playbook ($0 Extra API Cost)

All 4 Jupyter notebooks under [`colab/`](colab/) are tailored for **Google Colab Pro+ (A100 40GB · 1,000 Compute Units)** with Google Drive persistence and Background Execution. Full VRAM residency strategy in [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md).

| Notebook | Role in Store Map Pipeline | GPU | Est. Compute Units | Output |
| :--- | :--- | :---: | :---: | :--- |
| [`04_3dgs_hybrid_fusion.ipynb`](colab/04_3dgs_hybrid_fusion.ipynb) | `video_ingest.py` blur rejection & privacy mask → COLMAP + 3DGS | A100 | ~2.0 / store | Privacy-safe keyframes + `.ply` 3DGS |
| [`02_neural_3d_lod_pipeline.ipynb`](colab/02_neural_3d_lod_pipeline.ipynb) | `Qwen2.5-VL` open-kitchen hygiene audit + Hunyuan3D-2 + 3-tier LOD | A100 | ~3.5 / store | `scene.json` + High/Mid/Low `.glb` |
| [`01_finetune_spatial_llm.ipynb`](colab/01_finetune_spatial_llm.ipynb) | Unsloth QLoRA (`Qwen2.5-3B`) + Physics-Reward DPO + `Q4_K_M` GGUF | A100 | ~4.5 (one-time) | LoRA adapter + edge GGUF |
| [`03_realtime_gpu_worker.ipynb`](colab/03_realtime_gpu_worker.ipynb) | Live FastAPI + SSE Store API + `cloudflared` + Go Gateway registration | L4/A100 | ~2–5 / hr | Live HTTPS tunnel + QR code |

---

## Measured Benchmarks (3 Offline Store Maps · 114 Verified `.glb` Files)

<div align="center">
  <img src="docs/media/benchmark-lod.svg" alt="Adaptive 3-Tier LOD Pyramid Benchmark" width="90%"/>
  <br/><br/>
  <img src="docs/media/benchmark-collision.svg" alt="Multi-Tier 3D AABB Physics Solver Benchmark" width="90%"/>
</div>

| Store Map | Floor · Pickup | Hygiene Grade | Objects / Waypoints / Audit Pins | HIGH (Consumer) | MID (Rider 4G/5G) | LOW (B1 Weak Signal) | Collisions |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1 Specialty Coffee Bar** | `B1-W14` · `A04` | **A · 98** | 13 / 5 / 4 | 3,210.6 KB (119K tris) | 915.9 KB (**-71.5%**) | 357.8 KB (**-88.9%**) | `3 → 0` |
| **Tower B2 Open-Kitchen Bistro** | `B2-08` · `B12` | **A · 97** | 13 / 4 / 4 | 3,136.9 KB (133K tris) | 973.6 KB (**-69.0%**) | 379.6 KB (**-87.9%**) | `1 → 0` |
| **Artisan Craft Bakery** | `1F-03` · `C02` | **A · 99** | 12 / 3 / 3 | 3,058.8 KB (126K tris) | 886.7 KB (**-71.0%**) | 355.0 KB (**-88.4%**) | `3 → 0` |

---

## Out-of-the-Box Quick Start (Zero GPU Required)

### Option 1: Standalone Go Edge Gateway (Recommended)
Run the pre-compiled single binary (`dist/spatialforge-gateway`) to serve the interactive 3D Store Map UI, Rider Navigation API, Open-Kitchen Audit API, and Prometheus `/metrics`:

```bash
./dist/spatialforge-gateway --addr :8080 --docs ./docs --rps 120 --burst 240
# Open http://127.0.0.1:8080 in your browser
# Rider Navigation API:  curl http://127.0.0.1:8080/api/v1/stores/mall_b1_coffee/navigation
# Open-Kitchen Audit:    curl http://127.0.0.1:8080/api/v1/stores/mall_b1_coffee/audit
```

### Option 2: Portable Zero-Dependency Launcher
```bash
bash scripts/launch_showcase.sh
```

### Option 3: Publish to GitHub Pages (Private-Safe CI Ready)
`.github/workflows/pages.yml` validates all static 3D store manifests, JS modules, media files, and `.glb` headers automatically. When you switch the repository from Private to Public, trigger **Actions → Deploy GitHub Pages 3D Store Map → Run workflow** for one-click static deployment.

---

## Multi-Language Verification Gates

```bash
# 1. Python Cloud + Video Ingest + SSE Tests
cd cloud && ruff check . && PYTHONPATH=. pytest -v

# 2. Go Edge Gateway (Vet + Race Detector)
cd gateway-go && go vet ./... && go test -v -race ./...

# 3. Kotlin Multiplatform Shared Core + Android Compose
./gradlew :shared:jvmTest :shared:compileKotlinJs :shared:compileKotlinIosSimulatorArm64 :androidApp:compileDebugKotlin --no-daemon

# 4. iOS SwiftUI Syntax Check
swiftc -parse iosApp/SpatialForgeApp/*.swift
```

---

## License

MIT License — see [LICENSE](LICENSE). Built by [`yangling-happy`](https://github.com/yangling-happy/SpatialForge).
