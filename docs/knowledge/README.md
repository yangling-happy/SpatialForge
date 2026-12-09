# 前置知识与技术原理库

> 不想安装环境也能先体验最终效果：[打开 GitHub Pages 在线 3D 演示站](https://yangling-happy.github.io/SpatialForge/)

本目录把 SpatialForge 涉及的工程原理按领域拆成 6 份独立文档。每份文档不依赖其余章节，先用通俗的话讲清“这是什么、解决什么问题”，再列出不绑定本仓库的通用前置知识与一手官方文档，最后落到仓库里的真实源码与实测数字。

## 1. 六大技术域索引

| 模块 | 核心内容 | 一手标准与主要工具 | 仓库对应目录 |
| :--- | :--- | :--- | :--- |
| [01 · 视频预处理、清晰度筛选与隐私脱敏](01-video-cv-and-privacy.md) | 抽帧、切镜检测、拉普拉斯方差去模糊、人脸模糊脱敏 | FFmpeg · OpenCV · Pillow | [`cloud/spatial_forge/video_ingest.py`](../../cloud/spatial_forge/video_ingest.py) |
| [02 · VLM 空间理解与真 3D 重建](02-vlm-and-3d-reconstruction.md) | 视觉语言模型结构化抽取、COLMAP SfM、单目深度局限、Hunyuan3D-2 | Qwen2.5-VL · Hunyuan3D-2 · COLMAP · 3DGS | [`cloud/spatial_forge/depth_mesh_builder.py`](../../cloud/spatial_forge/depth_mesh_builder.py) |
| [03 · 计算几何、glTF 2.0 与三档 LOD 压缩](03-geometry-gltf-and-lod.md) | AABB 碰撞求解、支撑关系、QEM 减面、PBR 材质、Draco/WebP | Khronos glTF 2.0 · Draco · glTF-Transform · trimesh | [`cloud/spatial_forge/collision.py`](../../cloud/spatial_forge/collision.py) |
| [04 · WebGL2 实时渲染与前端交互](04-webgl2-and-realtime-rendering.md) | WebGL2 管线、HDRI 环境光、AgX 色调映射、运镜与屏幕标注、三语方案 | Khronos WebGL 2.0 · MDN · Three.js · Blender AgX | [`docs/src/engine/RendererCore.js`](../../docs/src/engine/RendererCore.js) |
| [05 · KMP 跨端架构、空间索引与原生渲染](05-kmp-spatial-algorithms-and-native.md) | Kotlin 跨平台、BVH、八叉树、视锥剔除、自适应 LOD、MVI/命令栈 | JetBrains KMP · Filament · RealityKit · Tauri v2 | [`shared/src/commonMain/kotlin/io/spatialforge/core/`](../../shared/src/commonMain/kotlin/io/spatialforge/core/) |
| [06 · 云端 GPU 调度、后训练与 Go 边缘网关](06-cloud-gpu-and-go-edge-gateway.md) | FastAPI SSE、单卡显存调度、QLoRA/DPO 布局对齐、Go 限流熔断与兜底 | FastAPI · WHATWG SSE · PyTorch CUDA · Go `net/http` | [`gateway-go/`](../../gateway-go/) |

## 2. 按读者背景推荐阅读路线

1. **大众读者、产品或设计同学**：先读 [项目亮点与演进复盘](../highlights/README.md)，再读各篇开头的“一句话看懂”与 [04 · WebGL2 实时渲染与前端交互](04-webgl2-and-realtime-rendering.md)，重点理解“手机视频为什么不能直接变 3D”以及“220 KB 弱网怎么看清门店”。
2. **AI / 计算机视觉方向**：依次阅读 [01 · 视频预处理、清晰度筛选与隐私脱敏](01-video-cv-and-privacy.md) → [02 · VLM 空间理解与真 3D 重建](02-vlm-and-3d-reconstruction.md) → [06 · 云端 GPU 调度、后训练与 Go 边缘网关](06-cloud-gpu-and-go-edge-gateway.md) 中的 QLoRA / DPO 与显存编排章节。
3. **图形学与客户端（Android / iOS / Web）**：重点阅读 [03 · 计算几何、glTF 2.0 与三档 LOD 压缩](03-geometry-gltf-and-lod.md) → [04 · WebGL2 实时渲染与前端交互](04-webgl2-and-realtime-rendering.md) → [05 · KMP 跨端架构、空间索引与原生渲染](05-kmp-spatial-algorithms-and-native.md)。
4. **后端与架构工程**：重点阅读 [06 · 云端 GPU 调度、后训练与 Go 边缘网关](06-cloud-gpu-and-go-edge-gateway.md)，结合 [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md) 与 [`docs/COLAB_PLAYBOOK.md`](../COLAB_PLAYBOOK.md) 核对接口契约与算力成本模型。
