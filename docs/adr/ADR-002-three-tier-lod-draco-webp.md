# ADR-002：采用三档静态 LOD + Draco/WebP 烘焙，而非运行时流式切片

- **状态**：Accepted（2026-12）
- **关联源码**：
  - Python 轻量化管线：[`cloud/spatial_forge/mesh_optimizer.py`](../../cloud/spatial_forge/mesh_optimizer.py)
  - Node glTF-Transform 烘焙器：[`cloud/tools/lod_pipeline.mjs`](../../cloud/tools/lod_pipeline.mjs)
  - 跨端自适应档位策略：[`shared/src/commonMain/kotlin/io/spatialforge/core/lod/AdaptiveLodPolicy.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/lod/AdaptiveLodPolicy.kt)
  - 实测基准：[`benchmarks/lod_benchmark.json`](../../benchmarks/lod_benchmark.json)、[`benchmarks/real_video_cases.json`](../../benchmarks/real_video_cases.json)

## 1. 背景与问题

本项目的核心用户有两个截然相反的网络与画质诉求：
- **外卖骑手（地下 B1/B2 弱网）**：经常处于 2G/弱 4G 甚至电梯间边缘，只关心入口、扶梯、拐角与取餐窗编号，要求 **< 400 KB、百毫秒内可交互**；
- **消费者（Wi-Fi/5G 明厨巡检）**：希望放大细看后厨操作台、抽油烟机、招牌细节与 2K UV 主体，对画质敏感。

原始未压缩的高精 3D 建筑 + 10 件 A100 主体体积高达数 MB，在地下弱网环境首屏加载超过 5 秒，导致业务不可用。

## 2. 备选方案对比

| 方案 | 优点 | 缺点 |
| --- | --- | --- |
| **A. 单一全精度 `.glb`** | 链路最简单 | 地下弱网首屏动辄 2–5 MB，加载失败率高 |
| **B. 3D Tiles / 运行时按视锥动态流式切片** | 适合城市级超大地图 | 需额外切片服务端、多轮小文件 RTT 握手，在地下高丢包网络反而更慢，且不利于离线 PWA 一键打包 |
| **C. 离线预烘焙三档静态 LOD（High / Mid / Low）+ Meshopt + Draco + WebP（最终选型）** | CDN 强缓存友好、每个物件带 SHA-256 校验、离线包体积可控、零服务端运行时开销 | 构建期多存储 3 份 `.glb`（单门店总占用仅约 3–4 MB，极低） |

## 3. 最终决策

采用 **方案 C（三档预烘焙静态 LOD 金字塔）**：

1. **构建期离线烘焙**：每个门店物件在建图结束时通过 `glTF-Transform` 统一生成 `high`（全精 PBR + 2K/1K WebP）、`mid`（约 45% 面数 + 512px WebP + Draco）和 `low`（约 15–18% 面数 + 256px WebP + Draco），全部写入 `scene.json` 并附带 `sha256` 校验和；
2. **端侧自适应选择**：KMP `AdaptiveLodPolicy` 依据设备角色（骑手默认 `mid`/`low`、明厨默认 `high`）、网络离线状态与帧率预算自动选档；
3. **零运行时转码成本**：所有 `.glb` 都是纯静态不可变文件，可直接托管在 GitHub Pages、对象存储或任意 CDN 边缘节点。

## 4. 量化后果与代价

- **收益**：
  - 3 套实拍建筑 LOW 档分别压至 **398 KB（-81.0%）**、**220 KB（-78.0%）**、**615 KB（-73.3%）**；
  - 全仓 6 套门店 210 个 `.glb` 最大体积降幅达 **88.9%**，浏览器实测加载 `40–124 ms`，帧率稳态 `60–120 FPS`。
- **代价与缓解**：Draco 量化在高倍放大极细小部件时可能出现轻微接缝误差，通过保持 `high` 档高精度量化位宽与 `14-bit` 位置量化、仅在 `low` 档激进减面来平衡。
