# ADR-003：采用 Kotlin Multiplatform (KMP) 复用空间算法与业务内核

- **状态**：Accepted（2026-12）
- **关联源码**：
  - 共享空间与业务内核：[`shared/src/commonMain/kotlin/io/spatialforge/core/`](../../shared/src/commonMain/kotlin/io/spatialforge/core/)
  - 共享单测：[`shared/src/commonTest/kotlin/io/spatialforge/core/`](../../shared/src/commonTest/kotlin/io/spatialforge/core/)
  - Android / iOS 宿主壳层：[`androidApp/`](../../androidApp/)、[`iosApp/`](../../iosApp/)

## 1. 背景与问题

SpatialForge 需要同时覆盖 **Android（骑手端主力）、iOS（消费者与商户端主力）、Web（免安装扫码/GitHub Pages）与桌面端**。四端共享大量纯计算与状态逻辑：
- 3D 空间索引与拾取（`BvhSpatialIndex`、`OctreeIndex`、`FrustumCulling`）；
- 语义聚焦与骑手寻路状态机（`SpatialFocusEngine`、`RouteWalkthroughEngine`）；
- 自适应画质与资源缓存（`AdaptiveLodPolicy`、`LruAssetCache`、`OfflineStorePack`）；
- 深链协议与命令栈（`DeepLinkRouter`、`SceneCommandStack`、`SceneDiffEngine`）。

如果在 Android（Kotlin）、iOS（Swift）、Web（JS）各手写一遍，极易出现各端算法行为漂移（例如同一套门店在不同端选出不同 LOD 档位或射线拾取结果不一致）。

## 2. 备选方案对比

| 方案 | 优点 | 缺点 |
| --- | --- | --- |
| **A. 各端独立手写逻辑** | 零跨端构建配置 | 维护 3 份重复算法代码，回归成本翻倍 |
| **B. C++ Core + JNI / ObjC++ / Emscripten WASM** | 极致计算性能 | JNI 胶水代码与内存生命周期复杂；iOS/Android/Web 三套桥接和调试门槛高，校招/小团队迭代慢 |
| **C. Flutter / Unity 全量接管渲染** | UI 与逻辑全共享 | 包体积膨胀明显（Unity 运行时数十 MB），难以轻量嵌入外卖 App 详情页；且无法直接复用系统原生 Filament / RealityKit / SwiftUI / Jetpack Compose 生态 |
| **D. KMP 共享非 UI 内核 + 各端原生渲染（最终选型）** | 零 JNI 胶水直接编译为 Android JVM 字节码、iOS Native Framework、Web JS；保留各端最原生渲染引擎（Filament / RealityKit / WebGL2） | KMP iOS 编译依赖 macOS 宿主，JS 互操作需注意导出注解与数据序列化边界 |

## 3. 最终决策

采用 **方案 D（KMP 共享逻辑内核 + 原生渲染壳层）**：

- 将全部无平台依赖的空间算法、状态容器、深链路由和离线包校验沉淀在 `shared/src/commonMain`（纯 Kotlin，零平台 IO 依赖）；
- 渲染层严格解耦，由各端最擅长的引擎负责：Android 使用 Jetpack Compose + Filament、iOS 使用 SwiftUI + RealityKit、Web 使用原生 WebGL2/Three.js；
- 每次提交通过 Gradle 同时编译校验 `:shared:jvmJar`、`:shared:jvmTest`、`:shared:compileKotlinJs`、`:shared:compileKotlinIosSimulatorArm64` 与 `:androidApp:compileDebugKotlin`。

## 4. 量化后果与代价

- **收益**：18 个核心空间与业务模块实现单份代码四端复用，配合 5 套 `commonTest` 单测一次验证四端逻辑一致性，零额外 C++/Unity 包体负担。
- **代价与缓解**：Web 侧为了极致免构建和 GitHub Pages 零打包部署，保留了轻量纯 ES Module 镜像实现，并通过 `contracts/` JSON Schema + Node 单测保障与 KMP 行为对齐。
