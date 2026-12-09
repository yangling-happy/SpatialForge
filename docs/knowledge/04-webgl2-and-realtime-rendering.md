# 04 · WebGL2 实时渲染与前端交互

## 1. 大众一句话看懂

不用装任何 App、点开网页就能直接转着看 3D 建筑，靠的是浏览器内置的 WebGL2 硬件加速画图能力。为了让胡同雪景、地下灯箱和明厨不锈钢台面在网页里看着像真实微缩沙盘，同时保持每秒 60 帧以上的跟手流畅度，前端需要搞定物理光照、平滑运镜、不挡建筑的屏幕标注，以及零硬编码的多语言界面。

---

## 2. 独立前置知识（脱离本仓库也能看懂）

### 2.1 WebGL2 渲染管线与后处理

WebGL2 是浏览器里基于 OpenGL ES 3.0 的底层图形接口，允许 JavaScript 通过着色器（GLSL ES 3.00）直接调度 GPU 渲染管线。Three.js 在其之上封装了场景图、相机、材质与渲染循环：
- **抗锯齿与物理像素比限制**：高分屏（如 Retina `devicePixelRatio=3`）全分辨率渲染会让片段着色器算力暴涨 9 倍，工程上通常用 `Math.min(window.devicePixelRatio, 2)` 平衡清晰度与帧率；
- **基于图像的光照（IBL）与 PMREM**：直接打三盏平行光会让金属和玻璃显得很塑料。加载 32 位浮点 HDRI 全景环境贴图，通过 **PMREM（预过滤多级渐远辐射环境贴图）**生成柔和的环境反射与漫反射照度，才能让不锈钢、瓷砖和木纹呈现真实质感；
- **AgX 电影级色调映射（Tone Mapping）**：HDR 光照下高光亮度会超过屏幕显示的 `[0, 1]` 范围。传统硬截断或旧曲线容易在高亮霓虹灯箱处出现颜色偏移或过曝死白，**AgX**（最初由 Blender 生态推广）能平滑压缩高光动态范围，既保住灯笼/霓虹的暖光高光，又不会让白色招牌文字泛灰或发紫。

### 2.2 平滑运镜、3D 标注投影与零遮挡交互

- **Catmull-Rom 样条曲线运镜**：让相机在多个空间路径点之间按 `CatmullRomCurve3` 平滑插值飞行，避免直线折线切换带来的晕眩感。骑手第一人称演练通常把视角高度固定在成年人眼高（约 `1.52–1.55m`）。
- **3D 世界坐标到 2D 屏幕标注（World-to-Screen Projection）**：把场景中需要标注的路线节点与核验点乘以视图投影矩阵（`vector.project(camera)`），映射成屏幕像素坐标定位 DOM 气泡。若默认展开大段文字卡片，十几个标签会在屏幕上叠成一团遮死建筑；因此需要仅展示紧凑编号锚点，在悬停、选中或触发巡检时再展开详情，同时对左右侧边栏留白区域做安全边界裁剪。

### 2.3 资产缓存与前端工程化

- **浏览器端 LRU 缓冲缓存**：切换 LOD 档位或反复对比几家门店时，用按容量淘汰最近最少使用数据的 `ArrayBuffer` 缓存（LRU Cache）避免重复发起网络请求，让已访问过的 `.glb` 切换耗时降到毫秒级。
- **零硬编码三语国际化（i18n）**：把所有标题、按钮、状态标签与提示词收口到集中词典模块，动态监听语言切换刷新 DOM 属性与文本，支持网页首屏自适应不同语言排版宽度。

---

## 3. 一手权威资料与官方文档

- [Khronos WebGL 2.0 Specification](https://registry.khronos.org/webgl/specs/latest/2.0/)：WebGL 2.0（OpenGL ES 3.0 Web 映射）官方完整规范。
- [MDN Web Docs — WebGL API](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API)：WebGL 上下文管理、着色器编译、帧缓冲（Framebuffer）与纹理格式权威手册。
- [Three.js Official Documentation](https://threejs.org/docs/)：`WebGLRenderer`、`PMREMGenerator`、`EffectComposer`、`UnrealBloomPass`、`GLTFLoader`、`DRACOLoader` 与 `CatmullRomCurve3` 官方 API 文档。
- [Blender Manual — Color Management (AgX)](https://docs.blender.org/manual/en/latest/render/color_management.html)：线性色彩空间与 AgX 视图变换（View Transform）原理官方说明。
- [Poly Haven HDRIs (CC0)](https://polyhaven.com/hdris)：免费 CC0 授权高动态范围环境贴图开源资产库。

---

## 4. 在 SpatialForge 中的落地实现

| 功能模块 | 仓库源码路径 | 核心实现与参数细节 |
| :--- | :--- | :--- |
| 3A PBR 渲染核心 | [`docs/src/engine/RendererCore.js`](../../docs/src/engine/RendererCore.js) | `THREE.AgXToneMapping`、`PCFSoftShadowMap`、`EffectComposer` + `UnrealBloomPass`（`threshold=0.94` 保住白色店招锐利不糊） |
| 32 位 HDRI 环境光 | [`docs/src/engine/EnvironmentRig.js`](../../docs/src/engine/EnvironmentRig.js) | 从 `docs/env/` 加载 3 张 Poly Haven CC0 1K HDRI 经 `PMREMGenerator` 烘焙环境照明 |
| 轻量级实景微动态 | [`docs/src/engine/AmbientEffectsEngine.js`](../../docs/src/engine/AmbientEffectsEngine.js) | 仅用极少量软粒子与局部暖点光源实现蒸笼白气、胡同飘雪+灯笼呼吸光、扶梯光流，保持 `60–120 FPS` |
| 运镜与实拍帧联动 | [`docs/src/engine/CameraSequencer.js`](../../docs/src/engine/CameraSequencer.js) | 支持轨道环绕、骑手 `1.52m` 第一人称沿 `navigation_route` 漫游，以及点击左侧 B 站原帧自动飞镜聚焦 |
| 3D 路线与零遮挡锚点 | [`docs/src/engine/StoreOverlayEngine.js`](../../docs/src/engine/StoreOverlayEngine.js) | 渲染地面三维导航管带，按侧边栏安全边距计算屏幕投影，支持顶部一键「纯净 / 标注」切换 |
| 资产缓存与多语言 UI | [`docs/src/engine/LruCache.js`](../../docs/src/engine/LruCache.js) 与 [`docs/src/ui/i18n.js`](../../docs/src/ui/i18n.js) | `LruBufferCache` 缓存二进制 `.glb`；`i18n.js` 驱动 `zh-CN` / `en` / `ja` 实时切换与响应式移动端预览 |

---

## 5. 吃透自检问题

1. 在 [`RendererCore.js`](../../docs/src/engine/RendererCore.js) 中，为什么既启用了 `UnrealBloomPass` 让暖色灯箱发光，又要把阈值设高到 `0.94` 并搭配 `AgXToneMapping`？
2. 为什么屏幕上的 3D 锚点卡片默认收起为编号圆点、并且要传 `panelMargins` 给 [`StoreOverlayEngine.js`](../../docs/src/engine/StoreOverlayEngine.js)？
3. 在浏览器切换同一门店的不同 LOD（HIGH → LOW）再切回来时，如何做到几乎无等待？
