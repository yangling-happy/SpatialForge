# Architecture Decision Records (ADR)

本目录记录 SpatialForge 演进过程中的 6 项核心架构决策，每份文档按 **背景 → 备选方案对比 → 最终决策 → 量化后果与代价** 结构编写，方便后续维护者与贡献者快速理解“为什么这么做，而不那样做”。

| ID | 决策标题 | 状态 | 关键量化结果 |
| --- | --- | :---: | --- |
| [ADR-001](./ADR-001-hybrid-semantic-plus-generative-3d.md) | 弃用纯像素深度反投影/COLMAP，采用「语义建筑 + Hunyuan3D-2」混合建图管线 | Accepted | 彻底消除撕裂黑洞与硬字幕；3 套实拍门店 `0` 穿模、脱敏 `42` 人脸 |
| [ADR-002](./ADR-002-three-tier-lod-draco-webp.md) | 采用三档静态 LOD + Draco/WebP 烘焙，而非运行时流式切片 | Accepted | 弱网 LOW 档压降至 `220–615 KB`（`-73.3%` 至 `-88.9%`），首屏 `40–124 ms` |
| [ADR-003](./ADR-003-kmp-shared-spatial-kernel.md) | 使用 Kotlin Multiplatform 复用空间索引与业务内核，而非 C++ JNI / Flutter | Accepted | 一份 `shared/` 内核供 JVM / JS / iOS / Android 复用，保留原生 Filament / RealityKit |
| [ADR-004](./ADR-004-go-single-binary-edge-gateway.md) | 使用 `6.6 MB` Go 单二进制边缘网关做限流、SSE 代理与离线兜底 | Accepted | 零运行时依赖、单进程低内存、Colab 休眠自动无感切离线静态资产 |
| [ADR-005](./ADR-005-offline-first-pwa-and-pure-js-qr.md) | 采用 Service Worker 离线优先缓存 + 纯 JS ISO/IEC 18004 二维码海报 | Accepted | 地下室彻底断网实测 `44 ms` 恢复、120 FPS，零第三方外链依赖 |
| [ADR-006](./ADR-006-cross-stack-ssot-and-modular-boundaries.md) | 建立跨栈 JSON SSOT 契约并拆分 Python / Go / Agent Bench / Web 耦合模块 | Accepted | 消除 3 端原型预算与 2 端 MCP Schema 漂移；4 个超长上帝文件全部解耦并接入 CI 强一致门禁 |
