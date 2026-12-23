<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

**English** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

[![Live 3D Demo](https://img.shields.io/badge/Live%203D%20Demo-GitHub%20Pages-2563eb?style=flat-square)](https://yangling-happy.github.io/SpatialForge/)
[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ GPU](https://img.shields.io/badge/Colab%20Pro%2B-A100--80GB%20Hunyuan3D--2%20%2B%20Qwen2.5--VL-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20Gateway-6.6MB%20Binary-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)

</div>

**SpatialForge** turns smartphone walkthrough videos into lightweight offline 3D store maps for **last-100m delivery navigation** (underground malls, dense alleys) and **3D open-kitchen inspection**. Includes a **self-serve video/blueprint onboarding CLI**, **offline-first PWA** with scannable store QR posters, Google Colab Pro+ GPU inference ($0 extra API cost), a standalone **Go Edge Gateway**, a **Kotlin Multiplatform** core, and **SpatialForge Agent Bench**.

<div align="center">
  <a href="https://yangling-happy.github.io/SpatialForge/media/spatialforge-film-50s.mp4">
    <img src="docs/media/spatialforge-film-50s-poster.png" alt="Watch the 50s SpatialForge Launch Film (1080p, Sound On)" width="96%"/>
  </a>
  <br/><sub>50s Launch Film (1080p, Sound On) &nbsp;&nbsp; <a href="https://yangling-happy.github.io/SpatialForge/media/spatialforge-film-50s.mp4">Watch in Browser</a> &nbsp;&nbsp; <a href="docs/media/spatialforge-film-50s.mp4">Download MP4</a> &nbsp;&nbsp; <a href="https://yangling-happy.github.io/SpatialForge/">Live 3D Store Map</a> &nbsp;&nbsp; <a href="https://yangling-happy.github.io/SpatialForge/mcp-app/store-viewer.html">MCP App 3D Card</a> &nbsp;&nbsp; <a href="https://yangling-happy.github.io/SpatialForge/bench/">Agent Bench</a></sub>
</div>

---

## Real Video → 3D Buildings

Raw depth projection breaks on edited store-tour clips with jump cuts, crowds, and burned-in subtitles. SpatialForge splits shots, blurs faces, extracts layout/signage/hygiene data with **Qwen2.5-VL**, generates **10 2K-UV hero props** on **Colab A100 (`Hunyuan3D-2` + `Hunyuan3DPaint`)**, and bakes watertight 360° PBR buildings with 3-tier Draco/WebP LOD and 0 AABB collisions.

<div align="center">
  <img src="docs/media/real-video-3d-buildings.gif" alt="Real Bilibili Videos Abstracted into 360-deg PBR 3D Buildings" width="94%"/>
  <br/><sub>Live WebGL2 renders of 3 Dec-2026 Bilibili store clips (0 collisions · 40–124 ms load · 60–120 FPS).</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/real-to-3d-architecture.png" alt="Real Frame to Colab A100 Hunyuan3D-2 UV Props to 3D Building" width="96%"/>
  <br/><sub>Privacy-masked Bilibili frame → Colab A100 <code>Hunyuan3D-2</code> 2K UV props → 360° PBR 3D building.</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/colab-a100-hunyuan3d-heroes.png" alt="10 Colab A100 Hunyuan3D-2 2K UV Hero Assets" width="92%"/>
  <br/><sub>All 10 Colab A100 <code>Hunyuan3D-2</code> 2K UV hero assets rendered in WebGL2.</sub>
</div>

| Building (96 `.glb`) | Source (Dec 2026) | A100 2K UV Heroes | HIGH | LOW (Weak Signal) | Collisions | Audit |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Shenzhen Urban-Village Baozi** | [`BV1Vkk9zaEwy`](https://www.bilibili.com/video/BV1Vkk9zaEwy) | Steamer + 2 E-Scooters + Stools + A-Frame | 99.5K tris (2,097 KB) | 19.4K tris (398 KB, **-81.0%**) | `0` | **A · 95** (15 faces) |
| **Shanghai Huasheng St B1 Mall** | [`BV1F6kDzTE9n`](https://www.bilibili.com/video/BV1F6kDzTE9n) | Gashapon Cabinet + 2 Planters | 68.0K tris (998 KB) | 11.9K tris (220 KB, **-78.0%**) | `0` | **A · 96** (17 faces) |
| **Beijing Yaojiang Hutong Cafe** | [`BV1tqCMzwE81`](https://www.bilibili.com/video/BV1tqCMzwE81) | 2 Stone Lions + Snow Tree + Lanterns + Espresso | 145.4K tris (2,306 KB) | 33.0K tris (615 KB, **-73.3%**) | `0` | **A · 97** (10 faces) |

---

## Real-World Video Validation

Tested end-to-end across 5 clips (`video_ingest.py` blur filtering + face blur + Colab GPU `Qwen2.5-VL-7B` & `COLMAP SfM`). Raw logs: [`benchmarks/real_video_cases.json`](benchmarks/real_video_cases.json).

<table>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case1-sz-baozi.gif" alt="Shenzhen Urban Village Baozi Shop (2026-12-07)" width="240"/>
      <br/><strong>Case 1 · Shenzhen Baozi Open Kitchen</strong> (<a href="docs/media/real_cases/case1-sz-baozi.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1Vkk9zaEwy">Bilibili</a>)
      <br/><sub>70 → 36 keyframes · <strong>15 faces blurred</strong> · Qwen2.5-VL (17.0s): hygiene <strong>95/100</strong>, fire-lane &amp; steamer landmarks.</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case2-sh-underground-mall.gif" alt="Shanghai Underground Mall Corridor (2026-12-07)" width="100%"/>
      <br/><strong>Case 2 · Shanghai Huasheng B1 Mall</strong> (<a href="docs/media/real_cases/case2-sh-underground-mall.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1F6kDzTE9n">Bilibili</a>)
      <br/><sub>71 → 36 keyframes · <strong>17 faces blurred</strong> · Qwen2.5-VL (10.4s): <code>People's Square Exit 7</code> &amp; escalator routing.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case3-bj-hutong-coffee.gif" alt="Beijing Hutong Coffee Alley (2026-12-06)" width="100%"/>
      <br/><strong>Case 3 · Beijing Yaojiang Hutong Cafe</strong> (<a href="docs/media/real_cases/case3-bj-hutong-coffee.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1tqCMzwE81">Bilibili</a>)
      <br/><sub>70 → 36 keyframes · <strong>10 faces blurred</strong> · Qwen2.5-VL (17.1s): snowy archway &amp; directory board anchors.</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case4-urban-alley.gif" alt="Dense Urban Village Narrow Alley (2025-2026)" width="240"/>
      <br/><strong>Case 4 · Dense Urban-Village Alley</strong> (<a href="docs/media/real_cases/case4-urban-alley.mp4">MP4</a> · <code>HumynLabs/Street-videos</code>)
      <br/><sub>71 → 50 keyframes · <strong>163 faces blurred</strong> · COLMAP SfM (207s): <strong>541 sparse 3D points</strong> (0.74px error).</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="docs/media/real_cases/case4-4k-storefront-colmap.png" alt="Real 4K Storefront Street COLMAP 3D Reconstruction" width="96%"/>
  <br/><sub><strong>Case 5 · 4K Storefront Walk:</strong> 13 faces blurred · COLMAP Exhaustive SfM (<code>16/35</code> cameras, <code>0.0054px</code> error) · Qwen2.5-VL OCR (<code>SOL COFFEE</code>, 9.4s).</sub>
</div>

---

## Interactive 3D Store Demo

<div align="center">
  <img src="docs/media/product-user-flow.gif" alt="SpatialForge Interactive 3D Store Map Flow" width="92%"/>
  <br/><sub>WebGL2 UI with live EN / 中文 / 日本語 switching, collapsible sidebars, <a href="docs/media/spatialforge-film-50s.mp4">50s launch film</a>, <a href="docs/media/spatialforge-commercial-20s.mp4">20s 1080p60 teaser</a>, and <a href="docs/media/spatialforge-demo.mp4">demo reel</a>.</sub>
</div>

<div align="center">
  <img src="docs/media/mobile-android-ios-demo.png" alt="SpatialForge Mobile Views on iOS and Android" width="94%"/>
  <br/><sub><strong>iOS &amp; Android Views:</strong> Switch interactively in the Web topbar (<code>Mobile</code>) or run native RealityKit (<code>iosApp/</code>) &amp; Filament (<code>androidApp/</code>).</sub>
</div>

| Store Scene (210 Verified `.glb` Total) | Floor · Pickup | Hygiene | HIGH | MID (4G/5G) | LOW (B1 Weak Signal) | Collisions |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1 Specialty Coffee Bar** | `B1-W14 · A04` | **A · 98** | 3,211 KB (119K tris) | 916 KB (**-71.5%**) | 358 KB (**-88.9%**) | `3 → 0` |
| **Tower B2 Open-Kitchen Bistro** | `B2-08 · B12` | **A · 97** | 3,137 KB (133K tris) | 974 KB (**-69.0%**) | 380 KB (**-87.9%**) | `1 → 0` |
| **Artisan Craft Bakery** | `1F-03 · C02` | **A · 99** | 3,059 KB (126K tris) | 887 KB (**-71.0%**) | 355 KB (**-88.4%**) | `3 → 0` |

---

## Agent-Native CLI, Slim MCP Server & MCP App

SpatialForge exposes a shared spatial kernel for AI agents via a zero-overhead CLI (`--json`), a **7-tool MCP Server** (Python `stdio` + Go Streamable HTTP `/mcp`), an embeddable **MCP App 3D store card** ([live preview](https://yangling-happy.github.io/SpatialForge/mcp-app/store-viewer.html)), a cross-host [`SKILL.md`](skills/spatialforge/SKILL.md), and **Hybrid Vision+MCP** evaluation inside [`SpatialForge Agent Bench`](https://yangling-happy.github.io/SpatialForge/bench/).

```bash
./scripts/spatialforge stores list --json                      # List 3D stores, LOD KB budgets & links
./scripts/spatialforge route plan real_sh_mall --lod low --json # Last-100m indoor route + turn hints
./scripts/spatialforge bench run --provider mock_hybrid_mcp --json # Offline Vision+MCP benchmark (simulated)
```

Paste into Claude Desktop or Cursor MCP config (full guide: [`docs/MCP_AND_CLI.md`](docs/MCP_AND_CLI.md)):

```json
{
  "mcpServers": {
    "spatialforge": {
      "command": "/ABSOLUTE/PATH/TO/SpatialForge/scripts/spatialforge",
      "args": ["mcp", "serve"]
    }
  }
}
```

---

## Project Structure

```text
SpatialForge/
├── Makefile          # lint / test / build / run / verify / onboard / mcp-test / cli-test / bench-demo
├── agent-bench/      # SpatialForge Agent Bench (Vision-Only vs Hybrid Vision+MCP evaluation suite)
├── cloud/            # Video ingest, OCP archetypes, AABB solver, Agent-Native CLI & 7-tool MCP Server
├── colab/            # 4 Colab Pro+ notebooks (SFT, VLM/LOD, Worker, 3DGS)
├── contracts/        # Cross-stack JSON Schema SSOT (scene manifest, blueprint & validation)
├── gateway-go/       # 6.6MB Go edge gateway (circuit breaker, rate limit, SSE, Streamable HTTP /mcp)
├── skills/           # Cross-host Agent Skill (skills/spatialforge/SKILL.md)
├── shared/           # Kotlin Multiplatform core (Android / iOS / JVM / JS)
├── androidApp/       # Android Compose + Google Filament
├── iosApp/           # iOS SwiftUI + RealityKit / ARKit
├── desktop/          # Tauri v2 Rust desktop shell
├── docs/             # Three.js WebGL2 PWA, MCP App (/mcp-app/), Agent Bench (/bench/) & .glb scenes
├── benchmarks/       # LOD, collision & real-video GPU JSON benchmarks
└── scripts/          # spatialforge CLI wrapper, verify_all.sh, package_deliverables.sh
```

Architecture & API: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · **MCP & CLI**: [`docs/MCP_AND_CLI.md`](docs/MCP_AND_CLI.md) · **Agent Skill**: [`skills/spatialforge/SKILL.md`](skills/spatialforge/SKILL.md) · **Agent Bench**: [`agent-bench/`](agent-bench/README.md) ([Live Workbench](https://yangling-happy.github.io/SpatialForge/bench/)) · ADRs: [`docs/adr/`](docs/adr/README.md) · Contracts (SSOT): [`contracts/`](contracts/README.md) · Colab guide: [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md) · Knowledge base: [`docs/knowledge/`](docs/knowledge/README.md) · Highlights: [`docs/highlights/`](docs/highlights/README.md) · Copyright: [`COPYRIGHT_AND_ATTRIBUTION.md`](docs/legal/COPYRIGHT_AND_ATTRIBUTION.md).

---

## Quick Start

```bash
make run                                                                            # Start Go gateway + PWA 3D UI at http://127.0.0.1:8080 (no GPU)
make onboard VIDEO=path/to/store.mp4 NAME="My B1 Cafe" ARCHETYPE=underground_mall_b1 # Onboard any new video into 3-tier LOD 3D store + catalog.json
make ingest VIDEO=path/to/store.mp4 OUT=tmp/out                                     # Extract sharp, face-blurred keyframes from a walkthrough clip
make verify                                                                         # Run Python, Go, KMP, Android, iOS, Web & .glb checks
```

---

## License

MIT License — see [LICENSE](LICENSE). Maintained by [`yangling-happy`](https://github.com/yangling-happy/SpatialForge).

> **Third-Party Media & Copyright Notice**: Reference store-tour clips (`BV1Vkk9zaEwy`, `BV1F6kDzTE9n`, `BV1tqCMzwE81`) and `HumynLabs/Street-videos` are used solely for non-commercial open-source research with automated face blurring; copyrights remain with their respective creators and platforms. For attribution details or immediate takedown requests, see [`docs/legal/COPYRIGHT_AND_ATTRIBUTION.md`](docs/legal/COPYRIGHT_AND_ATTRIBUTION.md) or contact GitHub Issues / `yamber0302@qq.com`.
