# 多平台引流与开源传播实战手册

> 核心传播公式：**真实寻店痛点 + 强烈的「撕裂碎片 → 微缩 3D 建筑」视觉反差 + 浏览器点开即玩的零门槛在线演示**。

推广开源项目时，泛大众和多数开发者第一眼不会去读一串技术栈缩写，而是先看**画面炫不炫、痛点准不准、点开链接能不能立刻体验**。本手册把对外发布拆成 6 个独立平台包，各自匹配受众语言和分发节奏。

---

## 1. 统一转化入口（所有平台共同指向）

- **零安装在线 3D 体验页（优先放首屏 / 置顶评论 / 简介）**：`https://yangling-happy.github.io/SpatialForge/`
- **GitHub 开源仓库**：`https://github.com/yangling-happy/SpatialForge`

---

## 2. 按平台分包导航

| 平台手册 | 目标受众 | 核心打法 | 预期转化动作 |
| :--- | :--- | :--- | :--- |
| [B 站（Bilibili）](bilibili.md) | 数码科技泛大众、AI/独立开发者 | 3–4 分钟“翻车对比 + 实机演练 + 征集下期建图点位” | 三连、评论区点菜、进站试玩、GitHub Star |
| [抖音 / 视频号 / 快手](short-video.md) | 泛流量用户、骑手/探店受众 | 45–60 秒高节奏竖屏对比 + 地铁找店痛点共鸣 | 完播转发、评论区领在线链接 |
| [小红书](xiaohongshu.md) | 设计感/微缩建筑爱好者、科技图文读者 | 5–6 张实机渲染图卡 + 短句视觉笔记 | 收藏点赞、私信/评论求体验地址 |
| [知乎 / 掘金 / 公众号](tech-articles.md) | AI/图形学/移动端/Go 工程师 | 长文复盘“为什么直接深度投影必翻车”与完整架构 | 深度阅读、转发技术群、长期 GitHub Star |
| [即刻 / V2EX / 少数派](communities-cn.md) | 独立开发圈、极客产品用户 | 坦诚讲清痛点、成本与在线可玩版本，不硬广 | 高质量反馈、真实 Star 与体验分享 |
| [海外 X / Reddit / Hacker News](global.md) | 国际前端 3D、开源 AI 与 KMP 社区 | 动态 GIF + 实测数据对比 + `Show HN` 一手实践帖 | 海外高权重 Star 与跨区讨论 |

---

## 3. 仓内可复用高清素材清单一览

制作视频、封面或图卡时无需重新录屏渲染，直接复用 `docs/media/` 下已验收的实机素材：

| 仓内素材路径 | 内容描述 | 最适合平台 |
| :--- | :--- | :--- |
| [`docs/media/real-video-3d-buildings.gif`](../media/real-video-3d-buildings.gif) | 3 套 B 站实拍 3D 建筑 WebGL2 连续切换旋转动图 | X / Reddit / 知乎 / 掘金 |
| [`docs/media/real_cases/real-to-3d-architecture.png`](../media/real_cases/real-to-3d-architecture.png) | 三行横排对比长图（脱敏原帧 → A100 主体 → 3D 建筑） | 小红书 / 公众号 / 知乎 / B 站封面 |
| [`docs/media/real_cases/colab-a100-hunyuan3d-heroes.png`](../media/real_cases/colab-a100-hunyuan3d-heroes.png) | Colab A100 `Hunyuan3D-2` 生成的 10 件 2K UV 写实主体展板 | 小红书 / 技术文章 / B 站口播插图 |
| [`docs/media/real_cases/arch-bj-hutong-3d.png`](../media/real_cases/arch-bj-hutong-3d.png) | 北京姚江胡同雪景+暖光红灯笼 3D 建筑全景 | 小红书首图 / B 站封面右半边 |
| [`docs/media/real_cases/arch-sz-baozi-kitchen-closeup.png`](../media/real_cases/arch-sz-baozi-kitchen-closeup.png) | 深圳手工包玻璃明厨与竹蒸笼特写 | 小红书 / 公众号明厨核验插图 |
| [`docs/media/real_cases/arch-sh-mall-closeup.png`](../media/real_cases/arch-sh-mall-closeup.png) | 上海华盛街 B1 扶梯与潮玩橱窗特写 | B 站 / 掘金地下街寻路插图 |
| [`docs/media/mobile-android-ios-demo.png`](../media/mobile-android-ios-demo.png) | Web 顶栏一键预览 iOS & Android 双端移动视图 | 知乎 / 少数派 / 小红书 |
| [`docs/media/spatialforge-demo.mp4`](../media/spatialforge-demo.mp4) | 高清 H.264 实机演示录屏 | B 站 / 短视频 / X |
| [`docs/media/product-user-flow.gif`](../media/product-user-flow.gif) | 三语切换、收起侧栏、飞镜与骑手漫游全流程动图 | GitHub / 知乎 / Reddit |

---

## 4. 对外发布版权标注红线（必看）

凡在视频、图文、封面或评论区使用深圳包子铺、上海华盛街、北京姚江胡同 3 条 B 站探店原视频或衍生帧对比时，必须遵守以下三条规则（完整条款见 [`COPYRIGHT_AND_ATTRIBUTION.md`](../legal/COPYRIGHT_AND_ATTRIBUTION.md)）：

1. **显式标注原视频 BV 号**：在正文、简介或置顶评论标明来源 `BV1Vkk9zaEwy`、`BV1F6kDzTE9n`、`BV1tqCMzwE81`，注明“原视频版权归原作者及哔哩哔哩平台所有”。
2. **仅作技术研究展示**：不剪辑原 UP 主配音做二次商业推广，所有带人物画面仅使用仓内已自动人脸模糊脱敏的衍生帧。
3. **预留侵权联系通道**：明确声明如原作者或出镜人员认为存在版权、肖像权或不当使用，联系 `yamber0302@qq.com` 或 GitHub Issues 将第一时间核实删除。

---

## 5. 推荐两周分发节奏

1. **第 1–2 天（主阵地引爆）**：先发 B 站完整视频 + 同步铺知乎/掘金长文承接搜项目名进来的开发者。
2. **第 3–5 天（视觉破圈与极客讨论）**：截取 3 个最惊艳的高清镜头发小红书与抖音/视频号；同步发 V2EX、即刻与少数派收集真实互动反馈。
3. **第 7–10 天（海外放量）**：结合首周收到的 Star 与反馈，在 X、Reddit、Hacker News 发布 `Show HN` 与动图推文串。
