# 知乎 / 掘金 / 微信公众号长文复盘模板

技术图文平台适合承接对原理和架构细节感兴趣的中高级读者，把“为什么直接拿深度图反投影会翻车”作为故事主线，再用实测表与可打开的在线 Demo 完成转化。

---

## 1. 推荐标题

1. **知乎问题自答 / 专栏主标题**：
   `把手机探店视频变成 220KB 秒开的 3D 离线建筑：从“深度撕裂碎片”踩坑到全栈开源复盘`
2. **掘金 / InfoQ 技术文章标题**：
   `Qwen2.5-VL + Hunyuan3D-2 + KMP + Go：如何用非连续 UGC 视频构建 0 穿模 3D 门店引擎`
3. **微信公众号标题**：
   `不想再做塑料感 Demo：我用三条 B 站探店视频，开源了一套 220KB 秒开的 3D 门店地图引擎`

---

## 2. 长文完整结构与嵌图指引

1. **开篇直接给在线地址与效果 GIF**（嵌入 [`docs/media/real-video-3d-buildings.gif`](../media/real-video-3d-buildings.gif)）：先让读者看到 3 个 B 站实拍重构的 360° 建筑、加载耗时（`40–124 ms`）与帧率（`60–120 FPS`），附上 [GitHub Pages 在线体验站](https://yangling-happy.github.io/SpatialForge/)。
2. **为什么第一版“单目深度图投影”彻底翻车**：对比 `depth_mesh_builder.py` 的实验与 COLMAP SfM 在不同视频上的分界线（连续 4K 街拍 `0.0054px` 误差 vs 剪辑跳切视频出现飞点撕裂、黑洞与底部硬字幕残留）。
3. **破局架构：语义抽象 + A100 写实主体 + 程序化封闭建筑**（嵌入 [`real-to-3d-architecture.png`](../media/real_cases/real-to-3d-architecture.png) 与 [`colab-a100-hunyuan3d-heroes.png`](../media/real_cases/colab-a100-hunyuan3d-heroes.png)）：
   - 本地抽帧：切镜检测 + 拉普拉斯方差 `p30` 自适应筛选 + 人脸高斯模糊脱敏（5 组测试集共脱敏 `218` 张人脸）；
   - Colab A100 推理：`VramBudgetManager` 互斥调度 `Qwen2.5-VL-7B`（10–17 秒抽取结构）与 `Hunyuan3D-2`（生成 10 件 2K UV 写实主体）；
   - 几何合法性与弱网压降：AABB 支撑与碰撞求解让 60 组随机布局从 `407` 碰撞 / `400` 悬空压到 **`0 / 0`**；三档 Draco/WebP LOD 将 LOW 档压至 `220–615 KB`（`-73.3%` 至 `-88.9%`）。
4. **跨端共享与边缘零停机**（嵌入 [`mobile-android-ios-demo.png`](../media/mobile-android-ios-demo.png)）：讲解 KMP `shared/` 收口 BVH / 八叉树 / 6 平面视锥剔除与 MVI 状态机的取舍，以及 `6.6 MB` Go 边缘网关如何无缓冲代理 SSE 并在 Colab 休眠时无缝切回离线预烘焙场景。
5. **开源地址、一键本地跑起来与版权致谢**：附上 `make run` 命令行与第三方视频引用声明。

---

## 3. 可直接发布的开篇与结尾成稿

### 开篇两段示例（直接可贴）
```markdown
进地下 B1 商业街找一家藏在角落的小店，或者送外卖拐进城中村窄巷，手机地图的二维定位圆点大概率已经原地转圈。相比静态平面图，如果能用门店门口拍一段 30 秒的手机视频，直接生成一套 200 多 KB、在地下室弱网也能百毫秒打开的 3D 立体导览地图，问题就会简单得多。

过去几周我断断续续把这套想法做成了一个 MIT 开源项目 SpatialForge（GitHub Pages 在线体验：https://yangling-happy.github.io/SpatialForge/ ）。文章不吹“一行模型颠覆世界”，如实聊聊我从最初生成一堆“诡异撕裂碎片”的失败版本，是怎么一步步重构出 0 穿模、三档 LOD、覆盖 Web / Android / iOS / Go 的全栈流水线。
```

### 文末开源导航与版权声明（必填）
```markdown
- 在线 3D 演示站（免安装）：https://yangling-happy.github.io/SpatialForge/
- GitHub 开源仓库（MIT License）：https://github.com/yangling-happy/SpatialForge

**第三方素材出处与版权声明**：本文与仓内演示案例参考了 B 站公开实拍视频（`BV1Vkk9zaEwy`、`BV1F6kDzTE9n`、`BV1tqCMzwE81`）及公开数据集 `HumynLabs/Street-videos`。原视频全部版权归原作者及对应平台所有，本项目仅将其用于非商业开源算法验证与三维重构对比演示，并对画面人物执行了自动人脸模糊脱敏。如原视频作者或出镜人员认为存在版权、肖像权或其他争议，请通过 GitHub Issues 或邮件 `yamber0302@qq.com` 联系，我们会在核实后第一时间配合下架处理。
```
