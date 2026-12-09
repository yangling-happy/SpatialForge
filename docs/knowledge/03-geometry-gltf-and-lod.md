# 03 · 计算几何、glTF 2.0 与三档 LOD 压缩

## 1. 大众一句话看懂

大模型“猜”出来的 3D 摆件经常把桌子插进墙里，或者让咖啡杯悬空漂浮；而直接导出高清 3D 模型动辄几兆，外卖员在地下一层电梯口根本加载不出来。这一层负责两件事：用精确数学公式把穿模和悬空全纠正归零，再把 3D 模型压缩出高中低三档——电脑看全细节，地下室手机弱网用只有 200 多 KB 的轻量版瞬间打开。

---

## 2. 独立前置知识（脱离本仓库也能看懂）

### 2.1 轴对齐包围盒（AABB）碰撞检测与支撑层级求解

为了快速判断场景里几十件建筑与道具是否互相穿透，工程上常先用最小/最大 $(x, y, z)$ 边界构建每个物体的**轴对齐包围盒（Axis-Aligned Bounding Box, AABB）**。两个长方体在三维空间不相交，等价于至少在一个坐标轴上完全分离（分离轴定理的极简特例）。

仅检测冲突还不够，还需解决**物理合理性**：
1. **支撑地面锚定（Support Grounding）**：区分直接落在地板（`floor`）的底座和放在台面/桌面上的子物体（父 ID 树），让子物体的 `min_y` 精准贴齐父级支撑面的 `max_y`，消除悬空或下沉；
2. **最小穿透推离与边界钳位（Iterative Separation & Bounds Clamping）**：发生水平重叠时，计算 `overlap_x` 和 `overlap_z`，沿着穿透量更小的那个轴向双向或单向推开，同时锁死在房间或沙盘外轮廓内，并限制最大迭代次数保证收敛。

### 2.2 基于物理的渲染材质（PBR Metallic-Roughness）

传统渲染凭经验调“漫反射+高光强度”，换一套灯光材质就失真。现代工业标准（glTF 2.0）统一采用基于微表面理论的 PBR 金属度-粗糙度工作流，核心贴图有三类：
- **Albedo / Base Color**：物体本身的固有反照率颜色，不含假阴影；
- **Normal Map**：法线贴图，不用增加真实三角面片，就能让砖缝、木纹、瓦楞呈现凹凸光影；
- **Roughness / Metallic**：控制表面是像抛光不锈钢那样镜面反光，还是像青砖和竹编那样漫反射。

### 2.3 glTF 2.0 / GLB 标准与网格压缩

**glTF 2.0（GL Transmission Format）** 由 Khronos 制定，被称为“3D 领域的 JPEG”，`.glb` 则是把 JSON 场景树、二进制顶点缓冲和贴图打进同一个文件的自包含容器。

减小 `.glb` 传输体积的三个主流手段：
1. **LOD（Level of Detail，多细节层次）**：为同一个物体准备高、中、低三套面数的模型，远距离或弱网直接加载低模。
2. **二次误差度量减面（QEM, Garland & Heckbert 1997）**：通过折叠边来减少三角形数量，每次折叠选择使点到周边平面距离平方和（二次误差）增量最小的边，从而最大程度保住建筑外轮廓；工程实现上还可用体素顶点聚类（Vertex Clustering）作为确定性兜底。
3. **几何与贴图熵编码**：用 **Draco** 对顶点位置、法线和 UV 做量化压缩，用 **WebP** 替代未压缩 PNG 贴图；最后常通过**倒角距离（Chamfer Distance）**衡量减面后的几何形变（毫米级误差）。

---

## 3. 一手权威资料与官方文档

- [Khronos glTF 2.0 Specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)：glTF 2.0 坐标系（右手坐标系 +Y 向上）、二进制 `.glb` 布局与 PBR Metallic-Roughness 材质模型完整规范。
- [Google Draco 3D Graphics Compression](https://google.github.io/draco/)：三维几何网格与点云量化压缩库官方文档。
- [glTF-Transform Documentation](https://gltf-transform.dev/)：JavaScript / CLI 生态下最完整的 glTF 2.0 优化工具链文档（Meshopt、Draco、WebP 贴图重编码、Welding）。
- [trimesh Documentation](https://trimesh.org/)：Python 三维三角网格加载、包围盒计算与 GLB 导出核心库文档。
- Garland, M., & Heckbert, P. S. (1997). *Surface Simplification Using Quadric Error Metrics*. SIGGRAPH '97 ([CMU Official Paper PDF](https://www.cs.cmu.edu/~./garland/Papers/quadrics.pdf))：经典 QEM 网格简化算法原始论文。
- [LearnOpenGL — PBR Theory](https://learnopengl.com/PBR/Theory)：微表面双向反射分布函数（BRDF）、能量守恒与金属度工作流的经典技术教程。

---

## 4. 在 SpatialForge 中的落地实现

| 能力模块 | 仓库源码与基准文件 | 具体策略与实测数字 |
| :--- | :--- | :--- |
| AABB 碰撞求解器 | [`cloud/spatial_forge/collision.py`](../../cloud/spatial_forge/collision.py) | 实现 `AABB`、`LayoutDiagnostics`、`compute_object_aabb` 与 `resolve_layout_collisions` |
| 0 穿模基准实测 | [`benchmarks/collision_benchmark.json`](../../benchmarks/collision_benchmark.json) | 60 组模拟随机布局共 `407` 次碰撞、`400` 个悬空物体，经过求解器后均降至 **`0` 碰撞、`0` 悬空**（`100%` 零缺陷） |
| 三档 LOD 烘焙与校验 | [`cloud/spatial_forge/mesh_optimizer.py`](../../cloud/spatial_forge/mesh_optimizer.py) | 定义 `LOD_SPECS`（HIGH `1.00`、MID `0.35`、LOW `0.12`），计算文件 `SHA-256`、减面后三角形数与近似 Chamfer 误差 |
| 实拍与商业门店 LOD 数据 | [`benchmarks/lod_benchmark.json`](../../benchmarks/lod_benchmark.json) 与 [`benchmarks/real_video_cases.json`](../../benchmarks/real_video_cases.json) | 3 套实拍 3D 建筑 LOW 档缩至 `220 KB–615 KB`（压缩率 **`73.3%–81.0%`**）；3 套商业门店 LOW 档压缩 **`87.9%–88.9%`**，MID 平均 Chamfer 误差 **`3.6 mm`**、LOW 为 **`10.2 mm`** |
| PBR 程序化资产合成 | [`cloud/spatial_forge/asset_generator.py`](../../cloud/spatial_forge/asset_generator.py) 与 [`cloud/scripts/bake_real_video_buildings.py`](../../cloud/scripts/bake_real_video_buildings.py) | 为建筑体生成封闭倒角底座、坡屋顶瓦片、半透明明厨玻璃及法线/粗糙度贴图，全仓共产出 `210` 个通过完整性校验的 `.glb` |

---

## 5. 吃透自检问题

1. 为什么在 [`collision.py`](../../cloud/spatial_forge/collision.py) 里要先按支撑层级把物体高度 `min_y` 落地，再去解决水平方向的 XZ 碰撞，而不是反过来？
2. Draco 压缩减小的是网络下载和磁盘存储体积，在 GPU 渲染时它还需要解码成顶点缓冲——那除了 Draco 之外，真正降低手机 GPU 顶点着色器压力靠的是什么技术？
3. Chamfer Distance `3.6 mm` 在 1:1 真实尺度门店里代表什么级别的几何保真度？
