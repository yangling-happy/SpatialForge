# 05 · KMP 跨端架构、空间索引与原生渲染

## 1. 大众一句话看懂

同一个门店 3D 地图引擎，既要在电脑浏览器里打开，又要在外卖骑手的安卓手机、消费者的 iPhone 上跑得飞快。如果把空间算法、缓存规则和网络状态机在各个平台重写四遍，很快就会出现“安卓能算对、iOS 算错”的灾难。Kotlin Multiplatform（KMP）把最核心的数学、空间加速树和调度大脑写一份共用，各端只负责调用自己的原生 3D 画笔去画出来。

---

## 2. 独立前置知识（脱离本仓库也能看懂）

### 2.1 Kotlin Multiplatform（KMP）代码共享边界

KMP **只共享纯业务逻辑、算法、网络模型与状态管理（放在 `commonMain`）**，并将其直接编译为各端原生目标产物：
- Android / 服务端编译成 JVM 字节码；
- iOS 编译成原生框架（Apple Silicon 模拟器/真机 Framework），供 Swift/SwiftUI 直接调用；
- Web 编译成 JS 模块，打通前端生态。
渲染层依然留在各端最强的原生图形引擎上：Android 用 Jetpack Compose + Google Filament，iOS 用 SwiftUI + RealityKit / ARKit，桌面端可用 Tauri v2（Rust + 系统 WebView）。

### 2.2 三维空间加速结构（BVH、八叉树、视锥剔除）

当一个门店、街区甚至整座商场有成百上千个物体时，每次鼠标点选、碰撞判断或相机渲染都遍历全部物体（$O(N)$）会拖慢帧率，需要空间加速结构把开销降到对数级：
1. **层次包围盒（BVH, Bounding Volume Hierarchy）**：把场景物体的包围盒按空间划分递归包进一棵二叉树（Branch 节点记录左右子节点外包盒，Leaf 节点存具体物体）。做射线拾取（Raycasting）时，只要射线没打中父节点的大盒子，整棵子树直接跳过，平均复杂度降至 $O(\log N)$。
2. **八叉树（Octree）**：把整个三维世界立方体均匀八等分（沿 $X, Y, Z$ 中点切分），当某个区域内物体超过阈值且未达最大深度时继续细分成 8 个子象限，擅长动态增删物体与局部邻近范围查询（`queryRange`）。
3. **相机视锥剔除（Frustum Culling）**：相机视野是一个四棱台（6 个裁剪平面：左、右、下、上、近、远）。每帧先根据 Gribb-Hartmann 算法从视图投影矩阵抽出 6 个平面，再用每个物体包围盒沿平面法线最正方向的顶点（p-vertex）测试——只要该点落在任一平面的外侧，整个物体就完全在屏幕外，无需提交给 GPU 绘制。

### 2.3 自适应 LOD 策略与 MVI 状态管理

- **多维退避策略**：移动端渲染必须在画质、发热、内存和蜂窝网络流量之间折中。策略引擎综合考虑设备平台、可用内存（RAM）、是否处于计费蜂窝网络以及是否触发温控降频（Thermal Throttling），自动在 `HIGH / MID / LOW` 三档之间选型并允许手动覆盖。
- **单向数据流（MVI / UDF）与命令模式（Command Pattern）**：全端共用 `StateFlow` 暴露不可变 UI 状态；场景修改操作封装成实现 `apply()` 与 `revert()` 的命令对象入栈，天然获得多端一致的撤销/重做（Undo/Redo）与增量 Diff 同步能力。

---

## 3. 一手权威资料与官方文档

- [JetBrains Kotlin Multiplatform Documentation](https://www.jetbrains.com/help/kotlin-multiplatform-dev/get-started.html)：KMP 跨端工程结构、多目标编译（JVM / JS / iOS Native / Android）与测试官方指南。
- [Physically Based Rendering (4th ed.) — Bounding Volume Hierarchies](https://pbr-book.org/4ed/Primitives_and_Intersection_Acceleration/Bounding_Volume_Hierarchies)：BVH 树构建与射线求交遍历的权威图形学教材章节。
- [Google Filament Documentation](https://google.github.io/filament/Filament.html)：Google 开源跨平台实时物理渲染引擎（Android 高性能 `.glb` / PBR 首选内核）官方设计文档。
- [Apple Developer — RealityKit](https://developer.apple.com/documentation/realitykit/) 与 [Apple Developer — ARKit](https://developer.apple.com/documentation/arkit/)：iOS / visionOS 原生三维渲染框架与空间增强现实官方 API 文档。
- [Tauri v2 Documentation](https://v2.tauri.app/)：基于 Rust 的轻量级跨平台桌面端应用构建框架官方文档。

---

## 4. 在 SpatialForge 中的落地实现

| 共享模块 / 原生壳 | 仓库源码路径 | 具体实现内容 |
| :--- | :--- | :--- |
| BVH 射线与范围查询 | [`shared/src/commonMain/kotlin/io/spatialforge/core/spatial/BvhSpatialIndex.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/spatial/BvhSpatialIndex.kt) | 实现 $O(\log N)$ `raycast` 与包围盒相交查询 |
| 动态八叉树索引 | [`shared/src/commonMain/kotlin/io/spatialforge/core/spatial/OctreeIndex.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/spatial/OctreeIndex.kt) | 支持动态插入、局部区域更新失效与范围检索（`maxEntriesPerNode=4`、`maxDepth=6`） |
| 6 平面视锥剔除 | [`shared/src/commonMain/kotlin/io/spatialforge/core/spatial/FrustumCulling.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/spatial/FrustumCulling.kt) | 实现 `Frustum.fromViewProjection` 与基于 p-vertex 的 `intersectsAabb` |
| 自适应 LOD 与导航引擎 | [`AdaptiveLodPolicy.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/lod/AdaptiveLodPolicy.kt) 与 [`RouteWalkthroughEngine.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/navigation/RouteWalkthroughEngine.kt) | 依设备内存、温控与蜂窝网络决定 LOD 档位并计算相对 HIGH 档省流百分比 |
| MVI 状态机与撤销栈 | [`SpatialForgeStore.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/state/SpatialForgeStore.kt) 与 [`SceneCommandStack.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/editor/SceneCommandStack.kt) | 驱动全端一致状态流与 `maxDepth=64` 的场景编辑撤销/重做 |
| 原生四端壳层 | [`androidApp/`](../../androidApp/) · [`iosApp/`](../../iosApp/) · [`desktop/`](../../desktop/) · [`SpatialForgeJsBridge.kt`](../../shared/src/jsMain/kotlin/io/spatialforge/core/js/SpatialForgeJsBridge.kt) | 分别接入 Android Compose、iOS SwiftUI + RealityKit、Tauri v2 与 Web JS 桥接，并在 CI 中以 `allWarningsAsErrors=true` 编译校验 |

---

## 5. 吃透自检问题

1. BVH 和 Octree 同为三维空间索引，为什么一个擅长静态/半静态物体射线拾取，另一个更适合支持实时插入和局部区域查询？
2. 在 [`FrustumCulling.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/spatial/FrustumCulling.kt) 中，判断一个 AABB 是否落在平面内侧为什么要挑沿着法线方向最大的顶点（p-vertex），而不是遍历盒子的全部 8 个角点？
3. 在网络条件很差但硬件算力很强的手机上（例如 iPhone 站在地下二层电梯厅），[`AdaptiveLodPolicy.kt`](../../shared/src/commonMain/kotlin/io/spatialforge/core/lod/AdaptiveLodPolicy.kt) 会推荐哪一档 LOD，依据是什么？
