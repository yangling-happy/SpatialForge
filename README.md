<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

**English** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ GPU](https://img.shields.io/badge/Colab%20Pro%2B-VGGT--1B%20%2B%20Qwen2.5--VL-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20Gateway-6.6MB%20Binary-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square)](LICENSE)

</div>

**SpatialForge** is an end-to-cloud 3D offline store map engine that turns smartphone walkthrough videos into lightweight 3D store maps for **last-100m delivery rider navigation** (underground B1/B2 malls, dense urban-village alleys) and **consumer 3D open-kitchen hygiene inspection** — built with **$0 extra API cost** on Google Colab Pro+, a standalone **Go Edge Gateway**, and a **Kotlin Multiplatform** client core.

---

## Real Discontinuous Store Videos → Interactive 3D Portals (Colab GPU · Meta VGGT-1B)

Real Bilibili/Douyin store-tour clips are edited with abrupt jump cuts where traditional COLMAP/3DGS fails. **SpatialForge** automatically splits discontinuous videos into continuous sub-shots (`detect_shot_boundaries`), blurs faces for privacy, runs **Meta `facebook/VGGT-1B`** multi-view 3D fusion on **Google Colab Pro+ GPU** (`Tesla T4 / L4 / A100`) to bake 3-tier textured `.glb` spatial portals + camera trajectories, and serves them as Matterport-style clickable 3D stations at **120 FPS** in WebGL2.

<div align="center">
  <img src="docs/media/real-video-3d-portals.gif" alt="Real Bilibili Videos Reconstructed into Interactive 3D Portals via Colab VGGT-1B" width="94%"/>
  <br/><sub>Live WebGL2 browser renders of 3 Dec-2026 Bilibili store videos reconstructed into 9 interactive 3D `.glb` portals on Google Colab GPU (`0` console errors · `9–15 ms` load · `120 FPS`).</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/real-to-3d-comparison.png" alt="Real Frame to Colab VGGT-1B Multi-View Depth to Live 3D Portal" width="96%"/>
  <br/><sub><strong>Pipeline Comparison:</strong> Real Bilibili Frame (OpenCV Privacy-Masked) → Colab Tesla T4 <code>VGGT-1B</code> Multi-View Depth → Live Interactive Three.js 3D Portal.</sub>
</div>

| Reconstructed Real Store (27 `.glb` Portals) | Source (Dec 2026) | Auto Shots → 3D | Colab T4 VGGT-1B | HIGH Tier | LOW Tier (B1 Weak Signal) | Qwen2.5-VL Audit |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Shenzhen Urban-Village Baozi** | [`BV1Vkk9zaEwy`](https://www.bilibili.com/video/BV1Vkk9zaEwy) | `6 shots → 3` | `1.95–5.57s` | 265K tris (5.6 MB) | 30K tris (**-87.1%**) | **A · 95** (15 faces blurred) |
| **Shanghai Huasheng St B1 Mall** | [`BV1F6kDzTE9n`](https://www.bilibili.com/video/BV1F6kDzTE9n) | `5 shots → 3` | `1.34–1.36s` | 146K tris (3.2 MB) | 16K tris (**-86.6%**) | **A · 96** (17 faces blurred) |
| **Beijing Yaojiang Hutong Cafe** | [`BV1tqCMzwE81`](https://www.bilibili.com/video/BV1tqCMzwE81) | `3 shots → 3` | `1.34–1.42s` | 139K tris (3.2 MB) | 15K tris (**-86.6%**) | **A · 97** (10 faces blurred) |

---

## Real-World Video Validation (2025–2026 Footage · Colab Pro+ GPU Verified)

All 5 cases below were tested end-to-end on real recent footage (`video_ingest.py` adaptive Laplacian blur rejection + OpenCV Haar face privacy blur + **Colab Pro+ NVIDIA L4 GPU** `Qwen2.5-VL-7B-Instruct` & `COLMAP SfM`). Full raw JSON logs: [`benchmarks/real_video_cases.json`](benchmarks/real_video_cases.json).

<table>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case1-sz-baozi.gif" alt="Shenzhen Urban Village Baozi Shop (2026-12-07)" width="240"/>
      <br/><strong>Case 1 · Shenzhen Urban-Village Open Kitchen</strong> (<a href="docs/media/real_cases/case1-sz-baozi.mp4">MP4 clip</a> · <a href="https://www.bilibili.com/video/BV1Vkk9zaEwy">Bilibili 2026-12-07</a>)
      <br/><sub>70 frames → 21 blur rejected → 36 keyframes · <strong>15 faces blurred</strong> · Qwen2.5-VL (17.0s): detected fire-lane queue, green storefront sign, maroon aprons/masks &amp; bamboo steamers → <strong>Hygiene Score 95/100</strong>.</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case2-sh-underground-mall.gif" alt="Shanghai Underground Mall Corridor (2026-12-07)" width="100%"/>
      <br/><strong>Case 2 · Shanghai Huasheng Underground Mall</strong> (<a href="docs/media/real_cases/case2-sh-underground-mall.mp4">MP4 clip</a> · <a href="https://www.bilibili.com/video/BV1F6kDzTE9n">Bilibili 2026-12-07</a>)
      <br/><sub>71 frames → 21 blur rejected → 36 keyframes · <strong>17 faces blurred</strong> · Qwen2.5-VL (10.4s): extracted <code>People's Square Exit 7</code>, <code>Huasheng Pavilion</code> &amp; underground escalator turn steps.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case3-bj-hutong-coffee.gif" alt="Beijing Hutong Coffee Alley (2026-12-06)" width="100%"/>
      <br/><strong>Case 3 · Beijing Yaojiang Hutong Coffee Alley</strong> (<a href="docs/media/real_cases/case3-bj-hutong-coffee.mp4">MP4 clip</a> · <a href="https://www.bilibili.com/video/BV1tqCMzwE81">Bilibili 2026-12-06</a>)
      <br/><sub>70 frames → 21 blur rejected → 36 keyframes · <strong>10 faces blurred</strong> · Qwen2.5-VL (17.1s): anchored snowy hutong archway &amp; red directory board for last-100m guidance.</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case4-urban-alley.gif" alt="Dense Urban Village Narrow Alley (2025-2026)" width="240"/>
      <br/><strong>Case 4 · GPS-Denied Dense Urban-Village Alley</strong> (<a href="docs/media/real_cases/case4-urban-alley.mp4">MP4 clip</a> · <code>HumynLabs/Street-videos</code>)
      <br/><sub>71 frames → 21 blur rejected → 50 keyframes · <strong>163 faces blurred</strong> · COLMAP SfM (207s): reconstructed <strong>541 sparse 3D points</strong> (0.74px reproj error).</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="docs/media/real_cases/case4-4k-storefront-colmap.png" alt="Real 4K Storefront Street COLMAP 3D Reconstruction" width="96%"/>
  <br/><sub><strong>Case 5 · 4K Storefront Street Continuous Walk:</strong> Adaptive blur filtering + 13 faces blurred + COLMAP Exhaustive SfM (<code>16/35</code> registered cameras, <code>0.0054px</code> reprojection error) + Qwen2.5-VL (9.4s) storefront sign OCR (<code>SOL COFFEE</code>).</sub>
</div>

---

## Interactive 3D Store Map Demo (Rider Mode & Open-Kitchen Audit)

<div align="center">
  <img src="docs/media/product-user-flow.gif" alt="SpatialForge Interactive 3D Store Map Flow" width="92%"/>
  <br/><sub><strong>Edited 1280×800 H.264 Demo Reel (25.7s):</strong> <a href="docs/media/spatialforge-demo.mp4"><code>docs/media/spatialforge-demo.mp4</code></a></sub>
</div>

| Store Scene (141 Total Verified `.glb`) | Floor · Pickup | Hygiene | HIGH (Consumer) | MID (Rider 4G/5G) | LOW (B1 Weak Signal) | Collisions |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1 Specialty Coffee Bar** | `B1-W14 · A04` | **A · 98** | 3,211 KB (119K tris) | 916 KB (**-71.5%**) | 358 KB (**-88.9%**) | `3 → 0` |
| **Tower B2 Open-Kitchen Bistro** | `B2-08 · B12` | **A · 97** | 3,137 KB (133K tris) | 974 KB (**-69.0%**) | 380 KB (**-87.9%**) | `1 → 0` |
| **Artisan Craft Bakery** | `1F-03 · C02` | **A · 99** | 3,059 KB (126K tris) | 887 KB (**-71.0%**) | 355 KB (**-88.4%**) | `3 → 0` |

---

## Project Structure

```text
SpatialForge/
├── Makefile                # Unified lint / test / build / run / verify / ingest commands
├── cloud/                  # Python ingest (blur + face mask), AABB solver, QLoRA/DPO, LOD baker & CLI
├── colab/                  # 4 Colab Pro+ GPU notebooks (01 SFT/GGUF, 02 VLM/LOD, 03 Worker, 04 3DGS)
├── gateway-go/             # Standalone Go edge gateway (circuit breaker, rate limit, SSE proxy, fallback)
├── shared/                 # Kotlin Multiplatform core (Android / iOS / JVM / JS)
├── androidApp/             # Android Jetpack Compose + Google Filament 3D viewport
├── iosApp/                 # iOS SwiftUI + RealityKit / ARKit 3D viewport
├── desktop/                # Tauri v2 Rust desktop shell
├── docs/                   # Three.js WebGL2 store app, 3-tier .glb scenes, media & ARCHITECTURE.md
├── benchmarks/             # Measured LOD, AABB collision & real-video GPU JSON benchmarks
└── scripts/                # verify_all.sh, package_deliverables.sh, launch_showcase.sh
```

Deep-dive architecture & API contract: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · Colab compute budget: [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md).

---

## Quick Start

```bash
# 1. Start Go Edge Gateway + 3D Store Map UI (Zero GPU required)
make run                          # Open http://127.0.0.1:8080

# 2. Ingest your own smartphone walkthrough video (blur filter + OpenCV face privacy blur)
make ingest VIDEO=path/to/store.mp4 OUT=tmp/ingest_out

# 3. Run full multi-language verification suite (Python + Go + KMP/Android + iOS + Web)
make verify
```

---

## License

MIT License — see [LICENSE](LICENSE). Maintained by [`yangling-happy`](https://github.com/yangling-happy/SpatialForge).
