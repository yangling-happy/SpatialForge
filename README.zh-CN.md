<div align="center">

<img src="docs/media/hero-banner.svg" alt="SpatialForge Banner" width="100%"/>

[English](README.md) · **简体中文** · [日本語](README.ja.md)

[![CI](https://img.shields.io/badge/CI-Python%20%7C%20Go%20%7C%20KMP%20%7C%20Web-18181b?style=flat-square)](.github/workflows/ci.yml)
[![Colab Pro+ GPU](https://img.shields.io/badge/Colab%20Pro%2B-A100--80GB%20Hunyuan3D--2%20%2B%20Qwen2.5--VL-18181b?style=flat-square)](docs/COLAB_PLAYBOOK.md)
[![Go Edge Gateway](https://img.shields.io/badge/Go%20边缘网关-6.6MB%20单二进制-18181b?style=flat-square)](gateway-go/)
[![KMP Core](https://img.shields.io/badge/KMP-Android%20%7C%20iOS%20%7C%20JVM%20%7C%20JS-18181b?style=flat-square)](shared/)
[![License: MIT](https://img.shields.io/badge/License-MIT-18181b?style=flat-square)](LICENSE)

</div>

**SpatialForge** 是面向本地生活真实痛点的端云协同 **3D 实景门店地图引擎**：把手机拍的实景视频转化为轻量三维地图，解决地下商场 / 城中村 **外卖骑手最后 100 米找店难** 与 **消费者明厨亮灶 3D 巡检** 问题。云端依托 **Google Colab Pro+（0 额外 API 费用）**，服务端采用 **Go 边缘网关**，端侧采用 **Kotlin Multiplatform** 共享内核。

---

## 真实探店视频 → 微缩沙盘级 3A PBR 3D 建筑数字孪生（Colab A100-80GB · Qwen2.5-VL + Hunyuan3D-2 2K UV）

真实 B 站/抖音探店视频存在频繁跳切、人流遮挡与硬字幕，直接拿深度图硬拼只会得到锯齿黑洞碎片。**SpatialForge** 采用「**微缩建筑语义重构 + AI 2K UV 写实主体融合**」路线：先自动切镜与人脸脱敏，由 **Colab GPU `Qwen2.5-VL`** 提取建筑立面、透明内景、中文招牌与动线；在 **Colab `NVIDIA A100-SXM4-80GB`** 上运行 **Tencent `Hunyuan3D-2` + 多视角 `Hunyuan3DPaint`** 生成 **10 件 2K UV 纹理 PBR 写实主体**；再合成倒角沙盘底座、程序化凹凸材质（青砖/筒瓦/瓷砖/盲道）、中式吻兽坡顶、通透开放明厨与轻微实景动态（蒸笼热气/扶梯光流/胡同飘雪），实现 **0 穿模、零标注重叠（纯净建筑一键开关）、点击实拍原帧直飞对照**（**60–120 FPS**）。

<div align="center">
  <img src="docs/media/real-video-3d-buildings.gif" alt="3 条 2026 年 12 月 B 站实拍探店视频精雕重构 3D 建筑实机渲染" width="94%"/>
  <br/><sub>3 条 2026 年 12 月 B 站实拍视频经 Colab A100 <code>Qwen2.5-VL + Hunyuan3D-2 2K UV</code> 重构为 3 座微缩沙盘级 3A 建筑实景（0 穿模 · 加载 40–124 ms · 60–120 FPS）。</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/real-to-3d-architecture.png" alt="B 站实拍原帧到 Colab A100 Hunyuan3D-2 UV 主体再到 360 度 3A 建筑实景对比" width="96%"/>
  <br/><sub><strong>视频 → 3D 建筑对照：</strong>B 站实拍原帧（自动人脸脱敏）→ Colab A100 <code>Hunyuan3D-2</code> 2K UV 主体 → 360° 3A PBR 建筑数字孪生实景。</sub>
</div>

<div align="center">
  <img src="docs/media/real_cases/colab-a100-hunyuan3d-heroes.png" alt="Colab A100 Hunyuan3D-2 全套 10 件 2K UV PBR 写实 3D 主体展板" width="92%"/>
  <br/><sub><strong>Colab A100-80GB <code>Hunyuan3D-2</code> Shape + Paint：</strong>10 件多视角 2K UV 贴图写实 <code>.glb</code> 资产 WebGL2 实机渲染对照。</sub>
</div>

| 实拍抽象 3D 建筑（共 96 个 `.glb`） | 实拍来源（2026-12） | Colab A100 2K UV 主体（`Hunyuan3D-2`） | HIGH 档 | LOW 档（地下弱网） | 物理穿模 | Qwen2.5-VL 核验 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **深圳城中村手工包子明厨** | [`BV1Vkk9zaEwy`](https://www.bilibili.com/video/BV1Vkk9zaEwy) | 竹蒸笼塔 + 2 辆电瓶车 + 红叠凳 + 菜单架 | 99.5K 面 (2,097 KB) | 19.4K 面 (398 KB, **-81.0%**) | `0` | **A · 95**（脱敏 15 人脸） |
| **上海华盛街 B1 地下商业街** | [`BV1F6kDzTE9n`](https://www.bilibili.com/video/BV1F6kDzTE9n) | 潮玩扭蛋展示柜 + 2 组观赏绿植盆栽 | 68.0K 面 (998 KB) | 11.9K 面 (220 KB, **-78.0%**) | `0` | **A · 96**（脱敏 17 人脸） |
| **北京姚江胡同咖啡馆院落** | [`BV1tqCMzwE81`](https://www.bilibili.com/video/BV1tqCMzwE81) | 双青石狮 + 覆雪冬树 + 雕花红灯笼 + 意式咖啡机 | 145.4K 面 (2,306 KB) | 33.0K 面 (615 KB, **-73.3%**) | `0` | **A · 97**（脱敏 10 人脸） |

---

## 真实视频实测案例（2025–2026 最新探店与城中村素材 · Colab GPU 真机跑通）

以下 5 组真实视频均完整跑通 `video_ingest.py`（自适应模糊帧剔除 + OpenCV 人脸脱敏）及 **Colab Pro+ NVIDIA L4 GPU** 上的 `Qwen2.5-VL-7B-Instruct` 与 `COLMAP SfM` 实测。完整原始数据见 [`benchmarks/real_video_cases.json`](benchmarks/real_video_cases.json)。

<table>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case1-sz-baozi.gif" alt="深圳城中村手工包子明厨探店（2026-12-07）" width="240"/>
      <br/><strong>案例 1 · 深圳城中村手工包子明厨</strong>（<a href="docs/media/real_cases/case1-sz-baozi.mp4">MP4 实拍片段</a> · <a href="https://www.bilibili.com/video/BV1Vkk9zaEwy">B站 2026-12-07</a>）
      <br/><sub>抽帧 70 → 剔除模糊 21 → 保留 36 帧 · <strong>自动脱敏 15 处人脸</strong> · Qwen2.5-VL（17.0s）识别消防通道排队、绿色「手工包」门头、统一围裙口罩与竹蒸笼，给出 <strong>明厨卫生评分 95/100</strong> 与 3 步骑手寻店指引。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case2-sh-underground-mall.gif" alt="上海华盛街地下商业街探店（2026-12-07）" width="100%"/>
      <br/><strong>案例 2 · 上海华盛街地下商业街</strong>（<a href="docs/media/real_cases/case2-sh-underground-mall.mp4">MP4 实拍片段</a> · <a href="https://www.bilibili.com/video/BV1F6kDzTE9n">B站 2026-12-07</a>）
      <br/><sub>抽帧 71 → 剔除模糊 21 → 保留 36 帧 · <strong>自动脱敏 17 处人脸</strong> · Qwen2.5-VL（10.4s）准确提取 <code>人民广场站7号口</code>、<code>华盛小亭</code> 招牌与地下扶梯无 GPS 寻路步骤。</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/media/real_cases/case3-bj-hutong-coffee.gif" alt="北京姚江胡同咖啡馆探店（2026-12-06）" width="100%"/>
      <br/><strong>案例 3 · 北京姚江胡同咖啡馆</strong>（<a href="docs/media/real_cases/case3-bj-hutong-coffee.mp4">MP4 实拍片段</a> · <a href="https://www.bilibili.com/video/BV1tqCMzwE81">B站 2026-12-06</a>）
      <br/><sub>抽帧 70 → 剔除模糊 21 → 保留 36 帧 · <strong>自动脱敏 10 处人脸</strong> · Qwen2.5-VL（17.1s）锚定雪后 <code>姚江胡同</code> 门头与红色导览牌地标。</sub>
    </td>
    <td width="50%">
      <img src="docs/media/real_cases/case4-urban-alley.gif" alt="城中村密集窄巷实拍" width="240"/>
      <br/><strong>案例 4 · 高楼遮挡城中村窄巷</strong>（<a href="docs/media/real_cases/case4-urban-alley.mp4">MP4 实拍片段</a> · <code>HumynLabs/Street-videos</code>）
      <br/><sub>抽帧 71 → 剔除模糊 21 → 保留 50 帧 · <strong>自动脱敏 163 处人脸</strong> · COLMAP SfM（207s）重建 <strong>541 个稀疏三维点</strong>（重投影误差 0.74px）。</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="docs/media/real_cases/case4-4k-storefront-colmap.png" alt="4K 沿街商铺连续实拍 COLMAP 三维重建" width="96%"/>
  <br/><sub><strong>案例 5 · 4K 沿街商铺连续实拍：</strong>自适应模糊过滤 + 13 处人脸脱敏 + COLMAP Exhaustive SfM（注册 <code>16/35</code> 相机位姿，重投影误差 <code>0.0054px</code>）+ Qwen2.5-VL（9.4s）识别店招 <code>SOL COFFEE</code>。</sub>
</div>

---

## 交互式 3D 门店地图演示（骑手找店 & 明厨探店双视角）

<div align="center">
  <img src="docs/media/product-user-flow.gif" alt="SpatialForge 产品使用流程动图" width="92%"/>
  <br/><sub><strong>剪辑版 1280×800 高清 H.264 演示视频（25.7s）：</strong><a href="docs/media/spatialforge-demo.mp4"><code>docs/media/spatialforge-demo.mp4</code></a></sub>
</div>

| 预烘焙 3D 门店（全仓共 204 个校验 `.glb`） | 楼层 · 取餐口 | 明厨评分 | HIGH（消费者） | MID（骑手 4G/5G） | LOW（B1 弱网） | 物理穿模 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **商场 B1 精品咖啡馆** | `B1-W14 · A04` | **A · 98** | 3,211 KB (119K 面) | 916 KB (**-71.5%**) | 358 KB (**-88.9%**) | `3 → 0` |
| **写字楼 B2 明厨轻食店** | `B2-08 · B12` | **A · 97** | 3,137 KB (133K 面) | 974 KB (**-69.0%**) | 380 KB (**-87.9%**) | `1 → 0` |
| **街角精酿烘焙工坊** | `1F-03 · C02` | **A · 99** | 3,059 KB (126K 面) | 887 KB (**-71.0%**) | 355 KB (**-88.4%**) | `3 → 0` |

---

## 工程目录结构

```text
SpatialForge/
├── Makefile                # 统一工程入口（lint / test / build / run / verify / ingest / package）
├── cloud/                  # Python 视频质检与脱敏 CLI、AABB 碰撞求解、QLoRA/DPO、LOD 烘焙与 SSE 服务
├── colab/                  # 4 份 Colab Pro+ GPU Notebook（01 微调/GGUF、02 VLM/LOD、03 实时节点、04 3DGS）
├── gateway-go/             # 独立 Go 边缘网关（熔断器、令牌桶限流、SSE 代理、门店离线兜底）
├── shared/                 # Kotlin Multiplatform 共享内核（Android / iOS / JVM / JS）
├── androidApp/             # Android Compose + Google Filament 原生端
├── iosApp/                 # iOS SwiftUI + RealityKit / ARKit 原生端
├── desktop/                # Tauri v2 Rust 桌面端
├── docs/                   # Three.js WebGL2 前端、三档 .glb 资产、演示素材与 ARCHITECTURE.md
├── benchmarks/             # 可复现实测 JSON（LOD、AABB 碰撞、5 组真实视频 GPU 实测记录）
└── scripts/                # verify_all.sh 全量门禁、package_deliverables.sh 成品打包、launch_showcase.sh
```

架构设计与接口协议详见 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)，Colab 算力成本说明详见 [`docs/COLAB_PLAYBOOK.md`](docs/COLAB_PLAYBOOK.md)。

---

## 快速启动

```bash
# 1. 一键启动 Go 边缘网关 + 3D 门店地图界面（无需本地 GPU）
make run                          # 浏览器打开 http://127.0.0.1:8080

# 2. 对任意手机实拍走店视频执行抽帧、去模糊与人脸隐私脱敏
make ingest VIDEO=path/to/store.mp4 OUT=tmp/ingest_out

# 3. 执行全栈多语言质量门禁（Python + Go + KMP/Android + iOS + Web/.glb）
make verify
```

---

## 开源协议

MIT License — 详见 [LICENSE](LICENSE)。维护者：[`yangling-happy`](https://github.com/yangling-happy/SpatialForge)。
