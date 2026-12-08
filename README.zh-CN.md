<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

[English](README.md) · **简体中文** · [日本語](README.ja.md)

[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ A100](https://img.shields.io/badge/Colab%20Pro%2B-A100%20零额外API成本-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20边缘网关-午高峰限流%20%2B%20离线兜底-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/Kotlin%20Multiplatform-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square)](LICENSE)

<h3>手机拍 45 秒走店视频 → 3D 实景门店地图引擎：<br/>解决外卖骑手「最后 100 米室内找店」与消费者「明厨亮灶 3D 云探店」真实痛点。</h3>

</div>

---

## 产品使用流程演示（用户视角完整闭环）

> **端到端产品体验**：① 商家或众包骑手拍摄 45 秒门店走廊到后厨视频并经隐私脱敏上传 → ② 外卖骑手开启 **骑手找店模式（Rider Mode）**，弱网自动切省流 `MID/LOW` LOD（最高节省 **88.9%** 流量），沿 **3D 地面导航路径** 以 1.55m 第一人称视角直达取餐架 → ③ 消费者切换 **明厨探店模式（Consumer Mode）**，高精 `HIGH` LOD 逐项核验 **明厨不锈钢操作台、冷链储存区、堂食环境**（A 级 · 98 分）→ ④ Web / Android / iOS 统一支持 Dark Studio 与 Apple Light 极简双主题。

<div align="center">
  <img src="docs/media/product-user-flow.gif" alt="SpatialForge 产品视角完整使用流程" width="94%"/>
  <br/>
  <sub>
    <strong>剪辑版 1280×800 高清 H.264 演示视频（25.7 秒 · 30 FPS）：</strong>
    <a href="docs/media/spatialforge-demo.mp4">观看 / 下载 <code>docs/media/spatialforge-demo.mp4</code></a>
  </sub>
</div>

---

## 为什么是真实端云协同痛点？

| 真实线下业务痛点 | 现有 2D 地图 / 静态图文为什么不好用 | SpatialForge 端云协同如何彻底解决 |
| :--- | :--- | :--- |
| **地下商场 B1/B2 骑手“最后 100 米”难找店** | 平面 2D 地图没有扶梯朝向、门头实景与隐藏的骑手专属取餐口；午高峰 B1/B2 地下弱网加载重图卡顿，单均多耗 3–5 分钟。 | **端侧极致省流**：KMP `RouteWalkthroughEngine` 自动选 `LOW/MID` LOD（最低仅 **355 KB，减重 88.9%**），以 1.55m 第一人称沿 3D 地面路径直达取餐窗 `A04` / `B12` / `C02`。 |
| **消费者点外卖“看不到真实后厨”信任焦虑** | 商家精修静态图容易失真或过期；传统实时监控画质糊、流量贵、难以理解空间布局。 | **云端 VLM + 端侧 3D 巡检**：Colab Pro+ A100 使用 `Qwen2.5-VL` 自动审核关键帧并锚定可点击的 `KitchenAuditItem` 核验点，消费者 `HIGH` LOD 自由旋转检查 304 不锈钢操作台与 4°C 冷链区。 |
| **三维建图贵 & 24 小时常驻 GPU 烧钱** | 商业三维 API 或常驻云 GPU 月成本数千元，闲时算力严重浪费。 | **Colab A100 工厂 + Go 边缘网关**：单店建图与 VLM 质检在 Colab Pro+ A100 一次烘焙仅耗约 **5.5 计算单元（0 额外 API 费用）**；午高峰由 6.6 MB 独立 **Go 边缘网关**高并发静态分发并自带离线熔断兜底。 |

---

## 3A 写实门店实机画面画廊（真实浏览器采集 · 0 控制台报错）

<table>
  <tr>
    <td width="50%">
      <img src="docs/media/store-02-rider-route.png" alt="商场 B1 精品咖啡馆 骑手 3D 地面导航"/>
      <br/><sub><strong>商场 B1 精品咖啡馆（骑手模式 · MID LOD · 98 FPS）</strong><br/>3D 地面路径丝带与编号空间锚点，从 B1 西区扶梯口直指骑手取餐架 A04（省流 71.5%）。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/store-03-rider-walkthrough.png" alt="骑手第一人称 1.55m 到店路线演练"/>
      <br/><sub><strong>第一人称 1.55m 骑手演练（STEP 4/5 · 剩余 5.5m）</strong><br/>Catmull-Rom 真实人眼视角平顺穿行吧台外侧，顶部浮层实时播报转向提示。</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/media/store-04-consumer-kitchen.png" alt="消费者明厨亮灶 3D 卫生核验特写"/>
      <br/><sub><strong>消费者明厨 3D 核验特写（HIGH LOD · 120 FPS）</strong><br/>点击「明厨不锈钢操作台 · 98/100」自动飞镜，近距检查 304 拉丝不锈钢台面与消毒奶缸。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/store-06-bakery-light.png" alt="街角精酿烘焙工坊 浅色极简画廊主题"/>
      <br/><sub><strong>街角精酿烘焙工坊（Light Gallery 浅色主题 · 113 FPS）</strong><br/>克制中性的 Apple / Vercel / Google 极简设计，真实 32-bit HDRI + AgX 色调映射，0 物理穿模。</sub>
    </td>
  </tr>
</table>

---

## 端云协同全栈架构

```mermaid
flowchart LR
    subgraph CAPTURE["1. 端侧视频采集（商家 / 骑手手机）"]
        V["45 秒 1080p 走店视频"] --> VI["video_ingest.py\nLaplacian 模糊帧剔除 + 人脸隐私脱敏"]
    end

    subgraph COLAB["2. 云端算力工厂 — Google Colab Pro+ A100（$0 额外 API）"]
        VI --> GS["COLMAP + Nerfstudio 3DGS\n(Notebook 04)"]
        VI --> VLM["Qwen2.5-VL-7B (4-bit)\nPOI 路标与明厨质检 (Notebook 02)"]
        VLM --> LLM["Spatial-LLM QLoRA+DPO\n+ 多层 AABB 碰撞求解 (Notebook 01)"]
        LLM --> LOD["glTF-Transform 三档 LOD 烘焙\nMeshopt + Draco + WebP"]
        LOD --> WORKER["FastAPI SSE 推理节点\ncloudflared 隧道 (Notebook 03)"]
    end

    subgraph GATEWAY["3. Go 边缘网关（午高峰高并发承载）"]
        WORKER -->|POST /internal/workers/register| GO["gateway-go (6.6 MB 单二进制)\n熔断器 · 令牌桶限流 · /metrics"]
        GO -->|无 GPU 时离线兜底| BAKED["预烘焙门店三维资产包\nscene.json + 三档 .glb"]
    end

    subgraph CLIENTS["4. 全端客户端（Kotlin Multiplatform 共享内核）"]
        GO --> KMP["shared/ KMP 核心引擎\nRouteWalkthroughEngine · AdaptiveLodPolicy\nSpatialFocusEngine · LruAssetCache"]
        KMP --> WEB["WebGL2 Three.js\n(docs/ · 深浅双主题)"]
        KMP --> AND["Android Compose\n+ Google Filament"]
        KMP --> IOS["iOS SwiftUI\n+ RealityKit / ARKit"]
        KMP --> PC["Desktop Tauri v2\n(Rust 原生壳)"]
    end
```

---

## Google Colab Pro+ A100 算力账单（1,000 计算单元可建图 150+ 真实门店）

项目 [`colab/`](colab/) 下提供 4 份开箱即用的 A100 Notebook，完整显存驻留调度与成本说明见 [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md)：

| Notebook | 在门店建图链路中的职责 | 推荐 GPU | 预计消耗单元 | 核心产出 |
| :--- | :--- | :---: | :---: | :--- |
| [`04_3dgs_hybrid_fusion.ipynb`](colab/04_3dgs_hybrid_fusion.ipynb) | `video_ingest.py` 抽帧去模糊+隐私脱敏 → COLMAP + 3DGS | A100 | ~2.0 / 店 | 脱敏关键帧 + 实景 `.ply` |
| [`02_neural_3d_lod_pipeline.ipynb`](colab/02_neural_3d_lod_pipeline.ipynb) | `Qwen2.5-VL` 明厨打分与路标识别 + Hunyuan3D-2 + 三档 LOD | A100 | ~3.5 / 店 | `scene.json` + 高/中/低 `.glb` |
| [`01_finetune_spatial_llm.ipynb`](colab/01_finetune_spatial_llm.ipynb) | Unsloth QLoRA (`Qwen2.5-3B`) + 物理奖励 DPO + `Q4_K_M` GGUF | A100 | ~4.5（一次性） | LoRA 权重 + 端侧量化 GGUF |
| [`03_realtime_gpu_worker.ipynb`](colab/03_realtime_gpu_worker.ipynb) | 启动 FastAPI + SSE 门店服务并自动注册到 Go 边缘网关 | L4/A100 | ~2–5 / 小时 | 公网 HTTPS 隧道 + 二维码 |

---

## 实测性能指标（3 套写实门店 · 114 个校验 `.glb` 资产）

<div align="center">
  <img src="docs/media/benchmark-lod.svg" alt="三档自适应 LOD 体积与面数实测对比" width="90%"/>
  <br/><br/>
  <img src="docs/media/benchmark-collision.svg" alt="多层 3D AABB 物理碰撞求解器实测" width="90%"/>
</div>

| 门店三维实景地图 | 楼层 · 取餐窗 | 明厨等级 | 物体 / 路标 / 核验点 | HIGH（消费者探店） | MID（骑手 4G/5G） | LOW（B1/B2 弱网） | 物理穿模 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **商场 B1 精品咖啡馆** | `B1-W14` · `A04` | **A · 98** | 13 / 5 / 4 | 3,210.6 KB (119K 面) | 915.9 KB (**-71.5%**) | 357.8 KB (**-88.9%**) | `3 → 0` |
| **写字楼 B2 明厨轻食店** | `B2-08` · `B12` | **A · 97** | 13 / 4 / 4 | 3,136.9 KB (133K 面) | 973.6 KB (**-69.0%**) | 379.6 KB (**-87.9%**) | `1 → 0` |
| **街角精酿烘焙工坊** | `1F-03` · `C02` | **A · 99** | 12 / 3 / 3 | 3,058.8 KB (126K 面) | 886.7 KB (**-71.0%**) | 355.0 KB (**-88.4%**) | `3 → 0` |

---

## 开箱即用一键启动（无需本地 GPU）

### 方式一：运行预编译独立 Go 边缘网关（推荐）
无需安装 Go 或 Python 环境，直接运行 `dist/spatialforge-gateway` 即可启动完整 3D 门店前端、骑手导航接口、明厨核验接口与 Prometheus `/metrics`：

```bash
./dist/spatialforge-gateway --addr :8080 --docs ./docs --rps 120 --burst 240
# 浏览器打开 http://127.0.0.1:8080
# 骑手导航路线接口：curl http://127.0.0.1:8080/api/v1/stores/mall_b1_coffee/navigation
# 明厨亮灶核验接口：curl http://127.0.0.1:8080/api/v1/stores/mall_b1_coffee/audit
```

### 方式二：便携静态启动脚本
```bash
bash scripts/launch_showcase.sh
```

### 方式三：GitHub Pages 静态发布就绪（保持私密仓安全）
[`.github/workflows/pages.yml`](.github/workflows/pages.yml) 已集成完整的静态门店包与 `.glb` 校验门禁。仓库当前保持 **Private**；待你后续切换为 Public 后，在 GitHub Actions 手动点击 **Deploy GitHub Pages 3D Store Map → Run workflow** 即可一键上线。

---

## 开源协议

MIT License — 详见 [LICENSE](LICENSE)。作者：[`yangling-happy`](https://github.com/yangling-happy/SpatialForge)。
