# 02 · VLM 空间理解与真 3D 重建

## 1. 大众一句话看懂

为什么把网上下载的探店视频直接交给普通“深度图转 3D”工具，结果会变成一堆支离破碎的黑洞和拉丝碎片？因为剪辑视频镜头跳来跳去、画面上还有大字特效和走来走去的人。SpatialForge 改用“大脑+工匠”分工：先让视觉大模型（Qwen2.5-VL）看懂视频里店在哪、招牌写了什么、路线怎么走，再让真 3D 生成模型（Hunyuan3D-2）单独把石狮、竹蒸笼、咖啡机这些复杂物件塑成带贴图的 3D 模型，最后拼成完整干净的建筑。

---

## 2. 独立前置知识（脱离本仓库也能看懂）

### 2.1 视觉语言模型（VLM）与结构化抽取

现代多模态大模型（如 Qwen2.5-VL）把图像帧切分为视觉 Token，连同文本指令送入 Transformer。在空间构建流程中，工程重点是通过强约束的 JSON Prompt 让模型稳定抽取**确定性事实**，而非泛泛描述画面：门店招牌 OCR、所处楼层、视觉地标锚点（如地铁出口编号、消防通道网格）、明厨卫生观察项以及骑手寻店步骤。

### 2.2 运动恢复结构（SfM：Structure from Motion）

SfM 是传统多视角几何重建的基石。它的标准管线分为三步：
1. 在每张照片上提取对尺度与旋转不变的局部特征点（如 SIFT）；
2. 在多张图像之间做特征匹配并剔除误匹配（RANSAC 对极几何约束）；
3. 通过光束法平差（Bundle Adjustment）联合优化每帧相机的内参、6DoF 位姿以及稀疏三维点云坐标，使得三维点投影回相机像素平面的**重投影误差（Reprojection Error）**最小化。

**局限**：SfM 强依赖相机连续平移和充足的视角重叠（通常要求相邻帧 60% 以上重合）。在只往前走、动态行人密集的窄巷或有跳切剪辑的 UGC 视频里，特征点容易断链，可成功注册的相机比例会明显下降。

### 2.3 为什么“单目深度反投影”会在剪辑视频上崩坏？

单目深度估计模型（如 Depth Anything V2）能预测单张照片每个像素的相对深度，然后按针孔相机公式反投影成三维点并连成三角网格：

$$
X = \frac{(u - c_x) \cdot Z}{f}, \quad Y = -\frac{(v - c_y) \cdot Z}{f}
$$

这套方法在单帧静态风景里能看到微弱立体感，但面对探店视频有三个硬伤：
1. **深度突变处产生“飞点拉伸”（Flying Pixels）**：前景桌角与后景墙壁深度相差很大，若网格强行把相邻像素连成三角形，就会拉出极长的诡异斜条面片；即便剔除大梯度三角形（Edge Culling），也会留下黑色空洞。
2. **盲区永久缺失**：被行人、柱子或字幕挡住的区域没有像素数据，只要旋转视角到 45° 或 180°，背面立刻变成空壳或黑洞。
3. **硬字幕贴上三维表面**：视频自带的底部花字和贴纸会被当成墙面或空气中的纹理直接贴进 3D 网格。

### 2.4 生成式 3D（Hunyuan3D-2）与 3D 高斯泼溅（3DGS）

- **单图/多视角生成 3D（如 Tencent Hunyuan3D-2）**：采用两阶段扩散生成架构——第一阶段由流匹配模型生成干净、封闭的几何网格（Shape Generation）；第二阶段根据几何法线与多视角一致性生成高清 UV 贴图（Texture Synthesis，可达 2K 分辨率）。即使某件物体在原视频里只露出一半侧面，模型也能凭借先验补全背面结构。
- **3D 高斯泼溅（3D Gaussian Splatting, 3DGS）**：用数以十万计带位置、协方差（形状旋转）、透明度和球谐函数颜色的 3D 高斯椭球表示场景，通过可微光栅化实现高写实新视角渲染，适合连续扫拍场景；但在强剪辑探店视频与百 KB 级移动端弱网传输场景中，体积和结构洁净度不如“封闭语义建筑 + 生成式 3D 资产”组合。

---

## 3. 一手权威资料与官方文档

- [Qwen2.5-VL Technical Report (arXiv:2502.13923)](https://arxiv.org/abs/2502.13923) 与 [QwenLM/Qwen2.5-VL 官方仓库](https://github.com/QwenLM/Qwen2.5-VL)：原生动态分辨率视觉理解、长视频时序定位与精准 OCR 能力说明。
- [Hunyuan3D 2.0: Scaling Diffusion Models for High Resolution Textured 3D Assets Generation (arXiv:2501.12202)](https://arxiv.org/abs/2501.12202) 与 [Tencent-Hunyuan/Hunyuan3D-2 官方仓库](https://github.com/Tencent-Hunyuan/Hunyuan3D-2)：两阶段高分辨率几何与 UV 纹理 3D 生成官方实现与论文。
- [COLMAP Official Documentation](https://colmap.github.io/) 与 Schönberger, J. L., & Frahm, J.-M. (2016), *Structure-from-Motion Revisited* ([CVPR 2016 Paper PDF](https://demuc.de/papers/schoenberger2016sfm.pdf))：增量式 SfM 与光束法平差的工业级标准与原始论文。
- [3D Gaussian Splatting for Real-Time Radiance Field Rendering (SIGGRAPH 2023)](https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/)：Inria 原版 3DGS 项目主页与可微光栅化论文资料。

---

## 4. 在 SpatialForge 中的落地实现

| 阶段与技术选型 | 仓库源码 / Notebook | 实测数据与结论 |
| :--- | :--- | :--- |
| VLM 语义提取与空间蓝图 | [`colab/02_neural_3d_lod_pipeline.ipynb`](../../colab/02_neural_3d_lod_pipeline.ipynb) 与 [`benchmarks/real_video_cases.json`](../../benchmarks/real_video_cases.json) | `Qwen2.5-VL-7B` 耗时 `9.4s–17.1s` 提取招牌、明厨卫生评分（`95–97`）与 3 步寻店动线 |
| A100 真 3D 主体与 UV 纹理 | [`cloud/scripts/colab_hunyuan3d_heroes.py`](../../cloud/scripts/colab_hunyuan3d_heroes.py) | 在 Colab A100 上用 `Hunyuan3D-2` 生成 10 件 2K UV 写实主体（竹蒸笼、电动车、红叠凳、菜单架、潮玩展示柜、绿植盆栽、青石狮、覆雪冬树、咖啡机） |
| 深度飞点剔除对比基线 | [`cloud/spatial_forge/depth_mesh_builder.py`](../../cloud/spatial_forge/depth_mesh_builder.py) | 实现 `build_textured_depth_glb`，包含梯度跳变阈值 `depth_jump_ratio=0.068` 与底部字幕裁剪 |
| COLMAP SfM & 3DGS 管线 | [`colab/04_3dgs_hybrid_fusion.ipynb`](../../colab/04_3dgs_hybrid_fusion.ipynb) | 4K 连续街拍成功注册 `16/35` 相机（重投影误差 `0.0054px`）；城中村窄巷输出 `541` 个稀疏三维点（误差 `0.74px`） |

---

## 5. 吃透自检问题

1. 对比深度图反投影（`depth_mesh_builder.py`）、COLMAP SfM 与“VLM 语义架构 + Hunyuan3D-2 主体”三条路线，为什么连续 4K 街拍适合跑 COLMAP，而 B 站剪辑探店视频必须走混合抽象方案？
2. `Hunyuan3D-2` 为什么要把“几何形状生成”和“UV 纹理合成”拆成两个阶段，而不是一步同时吐出带贴图的网格？
3. 在实际部署中，为什么要让 VLM 输出严格匹配的 JSON 字段，而不是自然语言描述？
