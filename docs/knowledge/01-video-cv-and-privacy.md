# 01 · 视频预处理、清晰度筛选与隐私脱敏

## 1. 大众一句话看懂

拿手机一边走路一边拍探店视频，画面往往带着拖影、频繁剪辑切镜，还容易拍到路人正脸。这一层像“安检扫描仪”：先把视频按每秒拆成静帧，自动切开不同镜头、扔掉晃糊的废片，再把画面里的人脸自动打码，只留下干净、清晰的关键帧送去建 3D。

---

## 2. 独立前置知识（脱离本仓库也能看懂）

### 2.1 视频抽帧（Frame Extraction）与像素格式

视频文件本质上是按时间编码的图像序列（GOP 帧组）加音轨。3D 重建与视觉大模型通常不直接吃压缩码流，而是先用解码器（如 `ffmpeg`）按固定采样率（例如 `1–2 fps`）解码为无压缩或轻量编码的 RGB 图像。采样率过低会丢失视角重叠，过高则会把大量相似帧塞进后续管线拖慢推理。

### 2.2 切镜检测（Shot Boundary Detection）

短视频和探店视频常把“门外街道”“门头”“后厨特写”剪在一起，镜头之间相机位置发生跳变。如果把两个不连续的镜头混进同一组三维三角测量（SfM），特征点匹配会彻底紊乱。常见的工程做法是计算相邻两帧在缩略灰度图或颜色直方图上的差异（例如平均绝对误差或卡方距离），超过阈值时切断为一个新的镜头段（Shot）。

### 2.3 拉普拉斯方差清晰度检测（Laplacian Variance Focus Measure）

人眼看一张照片糊不糊，看的是边缘是否锐利。在数学和图像处理里，二阶导数算子（拉普拉斯算子 $\nabla^2 I$）专门用来响应图像中的高频边缘：

$$
L(x, y) = \frac{\partial^2 I}{\partial x^2} + \frac{\partial^2 I}{\partial y^2}
$$

常用离散 3×3 卷积核为 `[[0, 1, 0], [1, -4, 1], [0, 1, 0]]`。如果图像很糊，边缘平缓，卷积后的数值大多接近 `0`，整体方差 $\operatorname{Var}(L)$ 很小；如果图像清晰锐利，边缘处会出现很大的正负跳变，$\operatorname{Var}(L)$ 就很高。实际视频拍摄在阴天、室内、暗光场景下边缘绝对对比度不同，因此工程上常结合直方图百分位（例如剔除当前视频清晰度最低的 30% 帧，即 `p30` 自适应阈值），避免一刀切的绝对阈值把整段暗光视频全拒掉。

### 2.4 局部隐私脱敏（Face Detection + Gaussian Blur）

街拍和探店视频涉及路人与店员肖像权。工程预处理通常使用轻量级人脸检测器（如 OpenCV Haar Cascade 或 YuNet）定位人脸矩形框，随后对每个边界框内区域单独做半径较大的高斯模糊（Gaussian Blur）或椭圆平滑融合，只在像素层面抹除可识别面部特征，保留店铺门头、货架和走廊空间结构。

---

## 3. 一手权威资料与官方文档

- [FFmpeg Documentation](https://ffmpeg.org/documentation.html)：视频解码、滤镜链（`fps`、`scale`）与抽帧命令的官方权威文档。
- [OpenCV Documentation (4.x)](https://docs.opencv.org/4.x/)：图像滤波、`cv::Laplacian` 算子、色彩空间与计算机视觉核心 API 参考。
- [OpenCV Cascade Classifier Tutorial](https://docs.opencv.org/4.x/db/d28/tutorial_cascade_classifier.html)：Viola-Jones Haar 级联分类器用于实时人脸边界框检测的官方原理与代码说明。
- [Pillow (PIL Fork) Documentation](https://pillow.readthedocs.io/en/stable/)：Python 端图像读写、裁剪与 `ImageFilter.GaussianBlur` 滤镜官方手册。
- Pech-Pacheco, J. L., Cristobal, G., Chamorro-Martinez, J., & Fernandez-Valdivia, J. (2000). *Diatom autofocusing in brightfield microscopy: a comparative study*. Proceedings 15th International Conference on Pattern Recognition (ICPR), [IEEE Xplore Record 903548](https://ieeexplore.ieee.org/document/903548)：拉普拉斯方差作为经典无参考对焦清晰度指标的原始文献。

---

## 4. 在 SpatialForge 中的落地实现

| 概念 | 仓库源码位置 | 具体职责与实测表现 |
| :--- | :--- | :--- |
| 数据结构与流程入口 | [`cloud/spatial_forge/video_ingest.py`](../../cloud/spatial_forge/video_ingest.py) | 定义 `FrameQualityReport`、`ShotSegment` 与 `VideoIngestSummary`，串联抽帧、切镜与质检 |
| 清晰度与脱敏命令行 | [`cloud/spatial_forge/cli.py`](../../cloud/spatial_forge/cli.py) | 通过 `make ingest` 调用，输出关键帧清单与脱敏统计 JSON |
| 真实视频实测指标 | [`benchmarks/real_video_cases.json`](../../benchmarks/real_video_cases.json) | 5 条真实视频全量跑通：深圳 `70→36` 帧（脱敏 `15` 人脸）、上海 `71→36` 帧（`17` 人脸）、北京 `70→36` 帧（`10` 人脸）、城中村窄巷 `71→50` 帧（`163` 人脸）、4K 商铺 `50→35` 帧（`13` 人脸） |
| 单元测试覆盖 | [`cloud/tests/test_video_ingest.py`](../../cloud/tests/test_video_ingest.py) 与 [`cloud/tests/test_shot_and_depth_mesh.py`](../../cloud/tests/test_shot_and_depth_mesh.py) | 验证拉普拉斯清晰度区分、自适应低对比度阈值、局部隐私模糊后边缘方差下降及切镜分割逻辑 |

---

## 5. 吃透自检问题

1. 为什么在手机探店视频里直接用固定的拉普拉斯方差阈值（例如 `100.0`）会误杀暗光室内走廊画面，`p30` 自适应百分位是如何解决的？
2. 为什么剪辑过的视频必须先跑切镜检测（Shot Split），再送去几何重建？如果不拆镜头会引发什么具体后果？
3. 高斯模糊为什么只作用在检测出的人脸局部区域，而不是直接压低整张图的分辨率？
