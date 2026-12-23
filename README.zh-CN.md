<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

[English](README.md) · **简体中文** · [日本語](README.ja.md)

[![在线 3D 体验](https://img.shields.io/badge/在线%203D%20体验-GitHub%20Pages-2563eb?style=flat-square)](https://yangling-happy.github.io/SpatialForge/)
[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ GPU](https://img.shields.io/badge/Colab%20Pro%2B-A100--80GB%20Hunyuan3D--2%20%2B%20Qwen2.5--VL-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20边缘网关-6.6MB%20单二进制-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square)](LICENSE)

</div>

**SpatialForge** 是一套端云协同的 3D 离线门店地图引擎，可将任意手机实拍视频转为轻量 3D 门店地图，用于地下商场与城中村的**骑手最后 100 米寻店**与消费者的**明厨 3D 巡检**。内置**任意新店一键建图 CLI**、支持**地下室断网秒开的离线优先 PWA 与单店二维码海报**，云端推理跑在 Google Colab Pro+（无额外 API 费用），服务端为独立 **Go 边缘网关**，客户端共享 **Kotlin Multiplatform** 内核，并配套 **SpatialForge Agent Bench** 多模态空间评测场。

<div align="center">
  <a href="https://yangling-happy.github.io/SpatialForge/media/spatialforge-film-50s.mp4">
    <img src="docs/media/spatialforge-film-50s-poster.png" alt="观看 SpatialForge 50 秒产品宣传片（1080p 有声）" width="96%"/>
  </a>
  <br/><sub>50 秒产品宣传片（1080p 有声）　<a href="https://yangling-happy.github.io/SpatialForge/media/spatialforge-film-50s.mp4">浏览器直接观看</a>　<a href="docs/media/spatialforge-film-50s.mp4">仓内 MP4</a>　<a href="https://yangling-happy.github.io/SpatialForge/">在线 3D 体验</a>　<a href="https://yangling-happy.github.io/SpatialForge/mcp-app/store-viewer.html">MCP App 3D 卡片</a>　<a href="https://yangling-happy.github.io/SpatialForge/bench/">Agent Bench</a></sub>
</div>

---

## 实拍视频 → 3D 建筑

剪辑过的探店视频常带跳切、人流遮挡和硬字幕，直接用深度图投影会出现撕裂和黑洞。SpatialForge 先做切镜与人脸脱敏，由 **Qwen2.5-VL** 提取立面、招牌、动线和明厨信息，在 **Colab A100** 上用 **Hunyuan3D-2** 生成 10 件带 2K UV 贴图的写实主体，最后烘焙为封闭的 360° PBR 3D 建筑（三档 Draco/WebP LOD，0 穿模）。

<div align="center">
  <img src="docs/media/real-video-3d-buildings.gif" alt="3 条 2026 年 12 月 B 站实拍探店视频重构 3D 建筑实机渲染" width="94%"/>
  <br/><sub>3 条 2026 年 12 月 B 站实拍视频的 WebGL2 实机渲染（0 穿模 · 加载 40–124 ms · 60–120 FPS）。</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/real-to-3d-architecture.png" alt="B 站实拍原帧到 Colab A100 Hunyuan3D-2 UV 主体再到 3D 建筑实景对比" width="96%"/>
  <br/><sub>脱敏实拍原帧 → Colab A100 <code>Hunyuan3D-2</code> 2K UV 主体 → 360° PBR 3D 建筑。</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/colab-a100-hunyuan3d-heroes.png" alt="Colab A100 Hunyuan3D-2 全套 10 件 2K UV 写实 3D 主体展板" width="92%"/>
  <br/><sub>Colab A100 <code>Hunyuan3D-2</code> 生成的 10 件 2K UV 写实主体（WebGL2 实机渲染）。</sub>
</div>

| 3D 建筑（共 96 个 `.glb`） | 来源（2026-12） | A100 2K UV 主体 | HIGH 档 | LOW 档（弱网） | 穿模 | 核验 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **深圳城中村手工包子明厨** | [`BV1Vkk9zaEwy`](https://www.bilibili.com/video/BV1Vkk9zaEwy) | 竹蒸笼 + 2 辆电瓶车 + 红叠凳 + 菜单架 | 99.5K 面 (2,097 KB) | 19.4K 面 (398 KB，**-81.0%**) | `0` | **A · 95**（脱敏 15 人脸） |
| **上海华盛街 B1 地下商业街** | [`BV1F6kDzTE9n`](https://www.bilibili.com/video/BV1F6kDzTE9n) | 潮玩扭蛋柜 + 2 组绿植盆栽 | 68.0K 面 (998 KB) | 11.9K 面 (220 KB，**-78.0%**) | `0` | **A · 96**（脱敏 17 人脸） |
| **北京姚江胡同咖啡馆院落** | [`BV1tqCMzwE81`](https://www.bilibili.com/video/BV1tqCMzwE81) | 双青石狮 + 雪树 + 红灯笼 + 意式咖啡机 | 145.4K 面 (2,306 KB) | 33.0K 面 (615 KB，**-73.3%**) | `0` | **A · 97**（脱敏 10 人脸） |

---

## 实拍视频验证

以下 5 组实拍视频均跑通 `video_ingest.py`（模糊帧剔除与人脸脱敏）及 Colab GPU 上的 `Qwen2.5-VL-7B`、`COLMAP SfM`。原始数据见 [`benchmarks/real_video_cases.json`](benchmarks/real_video_cases.json)。

<table>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case1-sz-baozi.gif" alt="深圳城中村手工包子明厨探店（2026-12-07）" width="240"/>
      <br/><strong>案例 1 · 深圳手工包子明厨</strong>（<a href="docs/media/real_cases/case1-sz-baozi.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1Vkk9zaEwy">B站</a>）
      <br/><sub>70 → 36 关键帧 · <strong>脱敏 15 人脸</strong> · Qwen2.5-VL（17.0s）：卫生评分 <strong>95/100</strong>，提取消防通道与竹蒸笼地标。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case2-sh-underground-mall.gif" alt="上海华盛街地下商业街探店（2026-12-07）" width="100%"/>
      <br/><strong>案例 2 · 上海华盛街地下商业街</strong>（<a href="docs/media/real_cases/case2-sh-underground-mall.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1F6kDzTE9n">B站</a>）
      <br/><sub>71 → 36 关键帧 · <strong>脱敏 17 人脸</strong> · Qwen2.5-VL（10.4s）：提取 <code>人民广场站7号口</code>、<code>华盛小亭</code> 与扶梯寻路。</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case3-bj-hutong-coffee.gif" alt="北京姚江胡同咖啡馆探店（2026-12-06）" width="100%"/>
      <br/><strong>案例 3 · 北京姚江胡同咖啡馆</strong>（<a href="docs/media/real_cases/case3-bj-hutong-coffee.mp4">MP4</a> · <a href="https://www.bilibili.com/video/BV1tqCMzwE81">B站</a>）
      <br/><sub>70 → 36 关键帧 · <strong>脱敏 10 人脸</strong> · Qwen2.5-VL（17.1s）：锚定 <code>姚江胡同</code> 院门与导览牌地标。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case4-urban-alley.gif" alt="城中村密集窄巷实拍" width="240"/>
      <br/><strong>案例 4 · 城中村窄巷</strong>（<a href="docs/media/real_cases/case4-urban-alley.mp4">MP4</a> · <code>HumynLabs/Street-videos</code>）
      <br/><sub>71 → 50 关键帧 · <strong>脱敏 163 人脸</strong> · COLMAP SfM（207s）：重建 <strong>541 个稀疏三维点</strong>（误差 0.74px）。</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="docs/media/real_cases/case4-4k-storefront-colmap.png" alt="4K 沿街商铺连续实拍 COLMAP 三维重建" width="96%"/>
  <br/><sub><strong>案例 5 · 4K 沿街商铺实拍：</strong>脱敏 13 人脸 · COLMAP SfM（注册 <code>16/35</code> 相机，误差 <code>0.0054px</code>）· Qwen2.5-VL 识别店招 <code>SOL COFFEE</code>（9.4s）。</sub>
</div>

---

## 交互式 3D 门店演示

<div align="center">
  <img src="docs/media/product-user-flow.gif" alt="SpatialForge 产品使用流程动图" width="92%"/>
  <br/><sub>支持实时三语切换（中文 / EN / 日本語）、可收起侧边栏，另附 <a href="docs/media/spatialforge-film-50s.mp4">50 秒产品宣传片</a>、<a href="docs/media/spatialforge-commercial-20s.mp4">20 秒 1080p60 快剪</a> 与 <a href="docs/media/spatialforge-demo.mp4">演示视频</a>。</sub>
</div>

<div align="center">
  <img src="docs/media/mobile-android-ios-demo.png" alt="SpatialForge iOS 与 Android 移动端演示视图" width="94%"/>
  <br/><sub><strong>iOS 与 Android 移动视图：</strong>可在 Web 顶栏一键预览（<code>移动端</code>），或直接运行原生 RealityKit（<code>iosApp/</code>）与 Filament（<code>androidApp/</code>）。</sub>
</div>

| 预烘焙门店（全仓共 210 个校验 `.glb`） | 楼层 · 取餐口 | 明厨评分 | HIGH | MID（4G/5G） | LOW（B1 弱网） | 穿模 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **商场 B1 精品咖啡馆** | `B1-W14 · A04` | **A · 98** | 3,211 KB (119K 面) | 916 KB (**-71.5%**) | 358 KB (**-88.9%**) | `3 → 0` |
| **写字楼 B2 明厨轻食店** | `B2-08 · B12` | **A · 97** | 3,137 KB (133K 面) | 974 KB (**-69.0%**) | 380 KB (**-87.9%**) | `1 → 0` |
| **街角精酿烘焙工坊** | `1F-03 · C02` | **A · 99** | 3,059 KB (126K 面) | 887 KB (**-71.0%**) | 355 KB (**-88.4%**) | `3 → 0` |

---

## Agent-Native CLI、精简 MCP Server 与 MCP App

SpatialForge 现已面向 AI Agent 开放统一空间基础设施：提供低 Token 成本的结构化 CLI（`--json`）、仅暴露 7 个核心工具的 **MCP Server**（Python `stdio` 与 Go 边缘网关 Streamable HTTP `/mcp`）、对话内嵌的 **MCP App 交互式 3D 门店卡片**（[在线预览](https://yangling-happy.github.io/SpatialForge/mcp-app/store-viewer.html)）、跨宿主 [`SKILL.md`](skills/spatialforge/SKILL.md)，以及 `SpatialForge Agent Bench` 中的**纯视觉 vs 视觉与 MCP 混合动作空间评测**（[在线工作台](https://yangling-happy.github.io/SpatialForge/bench/)）。

```bash
./scripts/spatialforge stores list --json                         # 查询 3D 门店列表、LOD 体积与深链
./scripts/spatialforge route plan real_sh_mall --lod low --json   # 规划最后 100 米室内动线与转向提示
./scripts/spatialforge bench run --provider mock_hybrid_mcp --json # 运行离线模拟混合动作空间基准评测
```

直接粘贴至 Claude Desktop 或 Cursor MCP 配置（完整接入说明见 [`docs/MCP_AND_CLI.md`](docs/MCP_AND_CLI.md)）：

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

## 目录结构

```text
SpatialForge/
├── Makefile          # lint / test / build / run / verify / onboard / mcp-test / cli-test / bench-demo
├── agent-bench/      # SpatialForge Agent Bench（纯视觉与视觉+MCP 混合空间评测模块）
├── cloud/            # 视频抽帧脱敏、插件化门店原型、AABB 求解、Agent CLI 与 7 工具 MCP Server
├── colab/            # 4 份 Colab Pro+ Notebook（微调、VLM/LOD、实时节点、3DGS）
├── contracts/        # 四端统一 JSON Schema 数据契约（场景清单 / 门店蓝图 / 校验响应）
├── gateway-go/       # 6.6MB Go 边缘网关（熔断、限流、SSE 代理、Streamable HTTP /mcp）
├── skills/           # 跨宿主标准 Agent Skill（skills/spatialforge/SKILL.md）
├── shared/           # Kotlin Multiplatform 共享内核（Android / iOS / JVM / JS）
├── androidApp/       # Android Compose + Google Filament
├── iosApp/           # iOS SwiftUI + RealityKit / ARKit
├── desktop/          # Tauri v2 Rust 桌面端
├── docs/             # Three.js WebGL2 PWA、MCP App（/mcp-app/）、Agent Bench（/bench/）与 .glb 场景
├── benchmarks/       # LOD、AABB 碰撞与真实视频实测 JSON
└── scripts/          # spatialforge CLI 入口、verify_all.sh、package_deliverables.sh
```

文档导航：架构与接口 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)，MCP 与 CLI 接入 [`docs/MCP_AND_CLI.md`](docs/MCP_AND_CLI.md)，Agent Skill [`skills/spatialforge/SKILL.md`](skills/spatialforge/SKILL.md)，多模态评测 [`agent-bench/`](agent-bench/README.zh-CN.md)（[在线评测工作台](https://yangling-happy.github.io/SpatialForge/bench/)），架构决策 [`docs/adr/`](docs/adr/README.md)，数据契约 [`contracts/`](contracts/README.md)，Colab 算力说明 [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md)，前置知识库 [`docs/knowledge/`](docs/knowledge/README.md)，项目亮点 [`docs/highlights/`](docs/highlights/README.md)，版权声明 [`COPYRIGHT_AND_ATTRIBUTION.md`](docs/legal/COPYRIGHT_AND_ATTRIBUTION.md)。

---

## 快速启动

```bash
make run                                                                              # 启动 Go 网关与离线 PWA 3D 界面 http://127.0.0.1:8080（无需 GPU）
make onboard VIDEO=path/to/store.mp4 NAME="我的 B1 门店" ARCHETYPE=underground_mall_b1 # 任意新店视频一键抽帧脱敏并生成三档 LOD 3D 门店
make ingest VIDEO=path/to/store.mp4 OUT=tmp/out                                       # 单独对手机实拍视频抽帧、去模糊并做人脸脱敏
make verify                                                                           # 执行 Python / Go / KMP / Android / iOS / Web 全量校验
```

---

## 开源协议

MIT License，详见 [LICENSE](LICENSE)。维护者：[`yangling-happy`](https://github.com/yangling-happy/SpatialForge)。

> **第三方素材版权声明**：仓内实拍对比参考源自 B 站公开视频（`BV1Vkk9zaEwy`、`BV1F6kDzTE9n`、`BV1tqCMzwE81`）及公开数据集 `HumynLabs/Street-videos`，原版权归原作者及对应平台所有，仅用于非商业开源技术研究且已对人物做自动人脸模糊脱敏。如权利人认为存在侵权或需要移除，请通过 GitHub Issues 或联系 `yamber0302@qq.com` 第一时间配合处理，详见 [`docs/legal/COPYRIGHT_AND_ATTRIBUTION.md`](docs/legal/COPYRIGHT_AND_ATTRIBUTION.md)。
