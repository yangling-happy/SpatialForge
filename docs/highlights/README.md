# 项目核心亮点与演进复盘

> 在线实机体验（零安装、手机/电脑直接 360° 旋转）：[SpatialForge GitHub Pages 演示站](https://yangling-happy.github.io/SpatialForge/)

这份文档从**大众理解、产品路演与技术面试**三个视角，梳理 SpatialForge 解决了什么真问题、为什么没有走“直接深度投影”的弯路，以及仓内每一组可复现指标背后的工程依据。

---

## 1. 解决两个高频但一直缺工具的痛点

1. **地下商场与城中村的“骑手最后 100 米寻店”**：GPS 一进地下 B1/B2 商业街或高楼夹缝的城中村窄巷就会漂移失效，平面地图只给门牌号，看不出“人民广场 7 号口下行扶梯旁拐弯”“黄色网格消防通道旁的绿门头”。SpatialForge 为骑手提供 `1.52–1.55m` 眼高第一人称 3D 动线演练和节点锚点，哪怕弱网只有 `220–615 KB` 流量也能秒开看清地标。
2. **消费者的“明厨 3D 巡检”**：外卖平台上的商家后厨图常是静态精修照。SpatialForge 从真实探店视频抽取明厨台面、抽油烟机、蒸笼区与卫生评分（`A · 95–99`），并让左侧实拍原帧与右侧 3D 模型联动——点一下任意一张脱敏实拍截图，3D 镜头自动飞到对应的厨房或店面立面，直观对照虚实结构。

---

## 2. 真实演进路径：从“深度撕裂碎片”到“360° 封闭 PBR 建筑”

<div align="center">
  <img src="../media/real_cases/real-to-3d-architecture.png" alt="B 站实拍原帧到 Colab A100 Hunyuan3D-2 UV 主体再到 3D 建筑实景对比" width="94%"/>
  <br/><sub>图 1：脱敏实拍原帧 → Colab A100 <code>Hunyuan3D-2</code> 2K UV 主体 → 封闭 360° PBR 3D 建筑。</sub>
</div>

项目早期走过一条最直观也最容易踩坑的路：**拿剪辑过的探店视频直接跑单目深度估计，再按针孔相机公式反投影生成网格**（逻辑保留在 [`depth_mesh_builder.py`](../../cloud/spatial_forge/depth_mesh_builder.py) 中作为对比基线）。实际在 B 站探店视频上跑出来的结果非常糟糕——画面边缘出现长条形“飞点撕裂”，转到侧面全是黑色空洞，底部花字字幕还直接贴进了 3D 网格里。

为了彻底解决这些缺陷，管线演进为**「视频清洗 → 语义抽象 → AI 写实主体 → 封闭建筑装配」**四步混合架构：

| 环节 | 为什么这样做 | 对应源码与工具链 |
| :--- | :--- | :--- |
| **切镜与隐私脱敏** | 防止剪辑跳帧破坏几何一致性，同时自动对路人和店员人脸做局部高斯模糊 | [`cloud/spatial_forge/video_ingest.py`](../../cloud/spatial_forge/video_ingest.py) |
| **VLM 空间结构抽提** | 用 `Qwen2.5-VL-7B` 读懂门头招牌、消防通道、扶梯、明厨区并输出结构化蓝图 | [`colab/02_neural_3d_lod_pipeline.ipynb`](../../colab/02_neural_3d_lod_pipeline.ipynb) |
| **A100 真 3D 写实主体** | 在 Colab A100 上运行 `Hunyuan3D-2`，把青石狮、竹蒸笼、电动车、咖啡机等高频地标塑成完整封闭、带 2K UV 贴图的 3D 主体 | [`cloud/scripts/colab_hunyuan3d_heroes.py`](../../cloud/scripts/colab_hunyuan3d_heroes.py) |
| **封闭 PBR 建筑装配** | 为握手楼瓦檐、B1 玻璃橱窗、胡同院门生成程序化法线/粗糙度材质，通过 AABB 碰撞求解消除穿模后烘焙三档 LOD | [`cloud/spatial_forge/collision.py`](../../cloud/spatial_forge/collision.py) 与 [`mesh_optimizer.py`](../../cloud/spatial_forge/mesh_optimizer.py) |

<div align="center">
  <img src="../media/real_cases/colab-a100-hunyuan3d-heroes.png" alt="Colab A100 Hunyuan3D-2 全套 10 件 2K UV 写实 3D 主体展板" width="90%"/>
  <br/><sub>图 2：Colab A100 <code>Hunyuan3D-2</code> 生成的 10 件 2K UV 写实主体（WebGL2 实机渲染）。</sub>
</div>

---

## 3. 五个可复现的工程亮点（全部有仓内数据支撑）

| 亮点维度 | 实测指标 | 数据出处 |
| :--- | :--- | :--- |
| **真实视频全链路跑通** | 3 条 2026 年 12 月 B 站实拍探店重构出深圳包子铺、上海华盛街 B1、北京姚江胡同 3 套 3A 建筑，另有 2 条公开街道视频跑通 `COLMAP SfM`（最低重投影误差 `0.0054px`），累计脱敏人脸 `218` 次 | [`benchmarks/real_video_cases.json`](../../benchmarks/real_video_cases.json) |
| **弱网极速压降与加载** | 三档 Draco/WebP LOD 把实拍建筑 LOW 档压至 `220–615 KB`（压缩率 `-73.3%` 至 `-81.0%`）；商业门店压至 `355–380 KB`（`-87.9%` 至 `-88.9%`），MID 档平均 Chamfer 几何误差仅 `3.6 mm`；WebGL2 实机加载 `40–124 ms`，稳定 `60–120 FPS` | [`benchmarks/lod_benchmark.json`](../../benchmarks/lod_benchmark.json) |
| **物理 0 穿模门禁** | 60 组模拟原始布局共出现 `407` 次穿模与 `400` 个悬空物体，经过迭代 AABB 与支撑层级求解器后归零（`100%` 零缺陷）；全仓 6 套场景共 `210` 个 `.glb` 均通过二进制校验 | [`benchmarks/collision_benchmark.json`](../../benchmarks/collision_benchmark.json) 与 [`scripts/verify_all.sh`](../../scripts/verify_all.sh) |
| **零商业 API 成本与零停机兜底** | 模型训练与推理全部跑在 Colab Pro+ 开源权重上；线上服务端由仅 `6.6 MB` 的 Go 单二进制网关承载限流与 SSE 代理，GPU 休眠时自动切到离线预烘焙兜底，无 GPU 本机 `make run` 也能秒起 | [`docs/COLAB_PLAYBOOK.md`](../COLAB_PLAYBOOK.md) 与 [`gateway-go/`](../../gateway-go/) |
| **KMP 一核四端复用** | BVH 射线拾取、八叉树空间查询、6 平面视锥剔除、自适应 LOD、`DeepLinkRouter` 与 `OfflineStorePack` 收口在 `shared/`，同时服务 Web（离线优先 PWA + 三语 + 移动端预览）、Android（Compose + Filament）、iOS（SwiftUI + RealityKit）与 Tauri v2 桌面端 | [`shared/`](../../shared/) |
| **任意新店自助建图与地下室真断网可用** | 通过 `make onboard` 与 `StoreBlueprint` 参数化生成器支持 4 种建筑原型一键产出 0 穿模三档 `.glb`；Web 端接入 Service Worker（`docs/sw.js`）、零依赖可扫码二维码海报（`QrPoster.js`）、骑手分步到达打卡/语音播报与 Go 蓝图预检接口 `POST /api/v1/blueprints/validate` | [`cloud/spatial_forge/blueprint_builder.py`](../../cloud/spatial_forge/blueprint_builder.py) 与 [`docs/sw.js`](../sw.js) |

<div align="center">
  <img src="../media/mobile-android-ios-demo.png" alt="SpatialForge iOS 与 Android 移动端演示视图" width="90%"/>
  <br/><sub>图 3：Web 端内置 iOS / Android 响应式预览与原生客户端协同展示。</sub>
</div>

---

## 4. 如果你是面试官或架构审阅者，最值得深挖的三处设计

1. **VLM 语义抽象与生成式 3D 的混合边界**（详见 [02 · VLM 空间理解与真 3D 重建](../knowledge/02-vlm-and-3d-reconstruction.md)）：什么时候能用 `COLMAP SfM`，什么时候必须放弃点云反投影而转向“几何约束+局部 3D 主体生成”。
2. **用确定性几何指标驱动 DPO 偏好对齐**（详见 [06 · 云端 GPU 调度、后训练与 Go 边缘网关](../knowledge/06-cloud-gpu-and-go-edge-gateway.md)）：不依赖昂贵人工标注，直接以 AABB 穿模数、贴地率与边界合法性打分构建 `chosen/rejected` 偏好样本对。
3. **潮汐算力与边缘容灾**（详见 [`gateway-go/internal/server/router.go`](../../gateway-go/internal/server/router.go)）：单卡 `VramBudgetManager` 如何排程 3 个大模型防 OOM，以及 Go 网关如何在 Colab 断连瞬间无感回落到不可变 `.glb` 缓存。
