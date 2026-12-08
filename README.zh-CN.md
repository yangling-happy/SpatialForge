<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Hero Banner" width="100%" />

<p>
  <a href="README.md">English</a> · <b>简体中文</b> · <a href="README.ja.md">日本語</a>
</p>

[![CI](https://img.shields.io/github/actions/workflow/status/yangling-happy/SpatialForge/ci.yml?branch=main&style=flat-square&color=18181b&labelColor=09090b&label=CI)](https://github.com/yangling-happy/SpatialForge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square&labelColor=09090b)](LICENSE)
[![Go Gateway](https://img.shields.io/badge/Go%20边缘网关-1.24%2B-18181b?style=flat-square&labelColor=09090b&logo=go&logoColor=white)](gateway-go/)
[![KMP](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JS%20%7C%20JVM-18181b?style=flat-square&labelColor=09090b&logo=kotlin&logoColor=white)](shared/)
[![Three.js](https://img.shields.io/badge/WebGL2-AgX%20%2B%2032--bit%20HDRI-18181b?style=flat-square&labelColor=09090b&logo=threedotjs&logoColor=white)](docs/)
[![Colab Pro+](https://img.shields.io/badge/Colab%20Pro%2B-A100%20零额外付费-18181b?style=flat-square&labelColor=09090b&logo=googlecolab&logoColor=white)](colab/)

<p>
  <a href="#-演示视频与-3a-写实画廊">演示视频</a> ·
  <a href="#-系统架构">系统架构</a> ·
  <a href="#-colab-pro-a100-全套算力管线">Colab A100</a> ·
  <a href="#-实测量化-benchmark">Benchmark</a> ·
  <a href="#-开箱即用快速启动">开箱即用</a> ·
  <a href="#-工程化质量约束">质量门禁</a>
</p>

</div>

---

## 🎬 演示视频与 3A 写实画廊

> **剪辑版高清演示视频（`1280×800` H.264 MP4 · 2.7 MB）** — 可直接在线播放或下载 [`docs/media/spatialforge-demo.mp4`](docs/media/spatialforge-demo.mp4)：

https://github.com/yangling-happy/SpatialForge/raw/main/docs/media/spatialforge-demo.mp4

<div align="center">
  <details open>
    <summary><b>自动播放动态预览（GIF 回退）</b></summary>
    <br />
    <img src="docs/media/demo-walkthrough.gif" alt="SpatialForge 3A 实机演示动图" width="92%" />
  </details>
</div>

<br />

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/media/scene-milanese-atelier.png" alt="米兰建筑设计工作室" width="100%" />
      <br />
      <b>Milanese Design Atelier · 深色极简工作室</b>
      <br />
      <sub>10 件 PBR 资产 · 121,654 面 @ 120 FPS · 胡桃木纹 + 32-bit 实景 HDRI</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/media/scene-tactical-foundry.png" alt="战术整备车间" width="100%" />
      <br />
      <b>Tactical Armory Foundry · 深色工业车间</b>
      <br />
      <sub>11 件 PBR 资产 · 107,772 面 @ 120 FPS · 拉丝碳钢 + 工业车间 HDRI</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/media/scene-spatial-focus-mid.png" alt="自然语言空间聚焦 MID LOD" width="100%" />
      <br />
      <b>自然语言空间聚焦（"战术头盔"）· MID LOD</b>
      <br />
      <sub>45,553 面 · 778.4 KB（<b>体积减少 70.4%</b>）· <b>83 ms</b> Draco 秒载</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/media/scene-curator-light.png" alt="浅色画廊主题" width="100%" />
      <br />
      <b>Curator Studio Gallery · Apple/Google 浅色画廊</b>
      <br />
      <sub>11 件 PBR 资产 · 107,164 面 · 浅灰磨砂极简 UI · <b>144 ms</b> 加载</sub>
    </td>
  </tr>
</table>

---

## 🏗️ 系统架构

SpatialForge 采用 **“Colab Pro+ A100 算力生产 + Go 高并发边缘网关调度 + KMP 全端共享内核 + 三端原生 PBR 渲染”** 的工业级端云协同架构：

```mermaid
flowchart LR
    subgraph Cloud["Colab Pro+ A100 Python 算力节点（零额外 API 费用）"]
        direction TB
        LLM["Spatial-LLM<br/>Qwen2.5-3B QLoRA + DPO + GGUF"] --> SOLVER["多层嵌套 AABB<br/>物理防穿模与贴地求解器"]
        SOLVER --> GEN["神经 3D PBR 合成管线<br/>FLUX.1-schnell -> Hunyuan3D-2"]
        GEN --> LOD["glTF-Transform 三档 LOD<br/>Meshopt + Draco + WebP"]
        LOD --> PYAPI["FastAPI SSE 服务<br/>+ SQLite 任务队列 + 显存调度器"]
    end

    PYAPI <-->|"自动注册与心跳探活<br/>零缓冲 SSE 反向代理"| GO

    subgraph GO["Go 边缘网关与调度层 (gateway-go/)"]
        direction TB
        REG["Colab 节点注册表与熔断器"]
        RL["令牌桶限流与 Prometheus /metrics"]
        FB["离线预烘焙场景自动降级与静态托管"]
    end

    GO --> KMP

    subgraph KMP["Kotlin Multiplatform 共享内核 (:shared — Android / iOS / JS / JVM)"]
        direction TB
        NET["Ktor SSE 状态机与容灾回退"]
        SPATIAL["Math3D + BVH + 视锥剔除 + 八叉树"]
        CACHE["LRU 字节预算缓存 + 纯 Kotlin SHA-256"]
        SYNC["SceneDiff 增量同步 + Undo/Redo + 端侧 LLM"]
    end

    KMP --> AND["Android 客户端<br/>Compose + Google Filament"]
    KMP --> IOS["iOS 客户端<br/>SwiftUI + RealityKit / ARKit"]
    KMP --> PC["PC 桌面端 & Web 展厅<br/>Tauri v2 + 模块化 Three.js AgX"]
```

---

## ⚡ Colab Pro+ A100 全套算力管线

所有模型均为 **100% 开源权重（0 额外 API 费用）**，并内置 [`VramBudgetManager`](cloud/spatial_forge/vram_manager.py) 避免单卡 OOM。完整显存与计算单元预算参见 [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md)。

| 编号 | Notebook | 核心能力 | 一键运行 |
| :-: | :--- | :--- | :---: |
| **01** | [`01_finetune_spatial_llm.ipynb`](colab/01_finetune_spatial_llm.ipynb) | Unsloth QLoRA 微调 `Qwen2.5-3B` + 物理奖励 DPO 偏好对构建 + `Q4_K_M` GGUF 端侧导出 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/01_finetune_spatial_llm.ipynb) |
| **02** | [`02_neural_3d_lod_pipeline.ipynb`](colab/02_neural_3d_lod_pipeline.ipynb) | `FLUX.1-schnell` + `Hunyuan3D-2` 批量烘焙 PBR 资产 + 三档 Meshopt/Draco/WebP LOD | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/02_neural_3d_lod_pipeline.ipynb) |
| **03** | [`03_realtime_gpu_worker.ipynb`](colab/03_realtime_gpu_worker.ipynb) | FastAPI SSE 实时节点 + 免费 `cloudflared` 公网隧道 + 自动注册到 Go 边缘网关 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/03_realtime_gpu_worker.ipynb) |
| **04** | [`04_3dgs_hybrid_fusion.ipynb`](colab/04_3dgs_hybrid_fusion.ipynb) | 手机视频 → COLMAP + Nerfstudio `splatfacto` 3DGS 实景空间重建 | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yangling-happy/SpatialForge/blob/main/colab/04_3dgs_hybrid_fusion.ipynb) |

---

## 📊 实测量化 Benchmark

以下数据直接来自 [`benchmarks/lod_benchmark.json`](benchmarks/lod_benchmark.json) 与 [`benchmarks/collision_benchmark.json`](benchmarks/collision_benchmark.json)：

<div align="center">
  <img src="docs/media/benchmark-lod.svg" alt="三档自适应 LOD 压缩实测图" width="94%" />
  <br /><br />
  <img src="docs/media/benchmark-collision.svg" alt="多层 AABB 物理求解器实测图" width="94%" />
</div>

---

## 🚀 开箱即用快速启动

### 方式一：一键运行 Go 边缘网关 + 3A 写实网页展厅（推荐）
```bash
git clone https://github.com/yangling-happy/SpatialForge.git
cd SpatialForge
cd gateway-go && go run ./cmd/spatialforge-gateway --addr :8080 --docs ../docs
# 浏览器打开 http://localhost:8080（同时提供 /healthz、/metrics、/api/v1/scenes）
```

### 方式二：零依赖静态预览脚本
```bash
./scripts/launch_showcase.sh
```

### 方式三：一键构建全套可交付成品包（`dist/`）
```bash
./gradlew :shared:jvmJar --no-daemon
./scripts/package_deliverables.sh
# 产出：
#   dist/spatialforge-gateway                 （独立 Go 边缘网关可执行文件）
#   dist/SpatialForge-OutOfTheBox-v0.2.0.zip  （免环境可离线浏览 3D 网站压缩包）
#   dist/SpatialForge-Shared-Core-v0.2.0.jar  （KMP 共享核心 JAR）
```

---

## 🛡️ 工程化质量约束

- **多语言 CI 自动化门禁**（[`.github/workflows/ci.yml`](.github/workflows/ci.yml)）：每次推送自动校验 Conventional Commits 规范、Python `ruff` + `pytest`、Go `go vet` + `go test -race`、KMP `allWarningsAsErrors` 全目标编译与单测、模块化 JS 语法与全部 `.glb` 二进制文件头完整性。
- **GitHub Pages 与 Release 自动构建**：内置 [`pages.yml`](.github/workflows/pages.yml) 与 [`release.yml`](.github/workflows/release.yml)。协作规范详见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。
