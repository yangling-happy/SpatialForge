# 第三方素材来源、版权声明与侵权响应机制

SpatialForge 为纯技术研究与非商业开源项目（代码部分采用 [MIT License](../../LICENSE) 开源）。项目演示与算法基准测试中使用了若干来自公开平台、开源数据集及 CC0 协议的第三方音视频与环境资产。本文件旨在完整透明地标明所有来源，并建立快速响应的版权及肖像权保护通道。

---

## 1. 第三方公开视频与数据集清单

### 1.1 B 站（Bilibili）公开实拍探店视频引用

以下 3 条视频均用于验证「非连续剪辑手机视频 → 抽帧脱敏 → VLM 空间结构抽提 → 360° 抽象 3D 建筑重构」管线。原视频、原画面及原创作意图的**全部著作权与相关权益均归原 UP 主及哔哩哔哩平台所有**：

| 仓内示例场景 ID | 视频主题 | 公开来源链接与发布日期 | 仓内衍生位置与脱敏处理 |
| :--- | :--- | :--- | :--- |
| `real_sz_baozi` | 深圳城中村手工包子明厨探店 | [`BV1Vkk9zaEwy`](https://www.bilibili.com/video/BV1Vkk9zaEwy)（2026-12-07） | [`docs/media/real_cases/case1-sz-baozi.mp4`](../media/real_cases/case1-sz-baozi.mp4) / `.gif`、[`docs/scenes/real_sz_baozi/`](../scenes/real_sz_baozi/)；已自动检测并模糊处理 **15 处人脸** |
| `real_sh_mall` | 上海华盛街 B1 地下商业街探店 | [`BV1F6kDzTE9n`](https://www.bilibili.com/video/BV1F6kDzTE9n)（2026-12-07） | [`docs/media/real_cases/case2-sh-underground-mall.mp4`](../media/real_cases/case2-sh-underground-mall.mp4) / `.gif`、[`docs/scenes/real_sh_mall/`](../scenes/real_sh_mall/)；已自动检测并模糊处理 **17 处人脸** |
| `real_bj_hutong` | 北京姚江胡同咖啡馆探店 | [`BV1tqCMzwE81`](https://www.bilibili.com/video/BV1tqCMzwE81)（2026-12-06） | [`docs/media/real_cases/case3-bj-hutong-coffee.mp4`](../media/real_cases/case3-bj-hutong-coffee.mp4) / `.gif`、[`docs/scenes/real_bj_hutong/`](../scenes/real_bj_hutong/)；已自动检测并模糊处理 **10 处人脸** |

### 1.2 公开街道视频数据集（Hugging Face）

| 仓内基准案例 | 来源数据集 | 仓内衍生位置与脱敏处理 |
| :--- | :--- | :--- |
| `urban_village_narrow_alley` | [`HumynLabs/Street-videos`](https://huggingface.co/datasets/HumynLabs/Street-videos) | [`docs/media/real_cases/case4-urban-alley.mp4`](../media/real_cases/case4-urban-alley.mp4) / `.gif`；已模糊处理 **163 处人脸** |
| `cafe_storefront_street_4k` | [`HumynLabs/Street-videos`](https://huggingface.co/datasets/HumynLabs/Street-videos) | [`docs/media/real_cases/case4-4k-storefront-colmap.png`](../media/real_cases/case4-4k-storefront-colmap.png)；已模糊处理 **13 处人脸** |

### 1.3 CC0 环境光贴图与上游开源模型说明

- **32 位 HDRI 环境光探针**（[`docs/env/`](../env/)）：`brown_photostudio_02_1k.hdr`、`industrial_workshop_foundry_1k.hdr`、`studio_small_08_1k.hdr` 均源自 [Poly Haven](https://polyhaven.com/hdris) 并遵循 **CC0 1.0 Public Domain** 协议。
- **上游 AI 模型与工具（仓内不分发权重）**：本项目的 Colab Notebook 调用了 `Qwen/Qwen2.5-VL-7B-Instruct`（Apache-2.0）、`tencent/Hunyuan3D-2`（Tencent Hunyuan3D 2.0 Community License）与 `COLMAP`（BSD-3-Clause），使用或商用时请分别遵守各自上游开源协议。

---

## 2. 非商业研究定位与隐私保护措施

1. **非商业技术研究声明**：上述 B 站实拍片段与脱敏关键帧仅用于计算机视觉/三维空间重构算法验证、学术与工程交流展示，**不用于任何商业盈利、付费分发、广告投放或冒充原门店官方宣传**。
2. **隐私脱敏前置处理**：项目内置 [`video_ingest.py`](../../cloud/spatial_forge/video_ingest.py) 在抽帧环节默认执行人脸边界框定位与高强度高斯模糊，尽可能消除画面中路人、食客与店员的生物特征可识别性。

---

## 3. 版权与肖像权争议处理及快速下架通道

我们充分尊重每一位视频创作者、商家及入镜人员的合法权益。如果您是原视频作者、版权方、出镜人员或门店相关权利人，**认为仓库中的任何参考片段、脱敏截图、对比素材或衍生 3D 场景存在版权、肖像权或其他合法权益争议**，请通过以下任一渠道联系我们：

- **维护者邮箱**：`yamber0302@qq.com`（建议邮件标题注明：`[SpatialForge 版权/移除申请]` 及具体链接或 BV 号）
- **GitHub Issue 通道**：前往 [SpatialForge Issues](https://github.com/yangling-happy/SpatialForge/issues) 提交说明（无需繁琐公证流程，附带原作品权属页面或对应视频链接即可）

**处理承诺**：收到联系后，维护者将在第一时间核实并在 **24–48 小时内**从主分支及历史展示物料中移除对应原视频片段、衍生关键帧及外链（必要时彻底替换为纯合成或完全自有授权素材）。

---

## 4. 对外发布与 README 简明版权声明模板（三语可复用）

在 B 站、小红书、技术文章或 GitHub 镜像页引用相关案例时，请附带对应语言的简明出处与免责声明：

### 简体中文版
> **第三方素材版权声明**：本演示中所引用的实拍探店对比素材源自公开网络视频（B 站 `BV1Vkk9zaEwy`、`BV1F6kDzTE9n`、`BV1tqCMzwE81`）及公开数据集 `HumynLabs/Street-videos`，原画面版权归原作者及原平台所有，本页面仅作非商业开源技术研究与三维重构可视化展示，并对画面人物做了自动人脸模糊脱敏处理。如权利人认为存在侵权或不当使用，请通过 GitHub Issues 或联系 `yamber0302@qq.com`，我们将第一时间核实并配合移除。详见 [`docs/legal/COPYRIGHT_AND_ATTRIBUTION.md`](COPYRIGHT_AND_ATTRIBUTION.md)。

### English
> **Third-Party Media & Copyright Notice**: Reference video clips and masked frames shown in this project are sourced from public Bilibili creator videos (`BV1Vkk9zaEwy`, `BV1F6kDzTE9n`, `BV1tqCMzwE81`) and `HumynLabs/Street-videos`. Original copyrights remain strictly with their respective creators and platforms. These excerpts are used solely for non-commercial open-source R&D and 3D reconstruction benchmarking with automated face-blurring applied. If you are a rightsholder or featured individual and request removal, please open a GitHub Issue or email `yamber0302@qq.com` for immediate takedown. See [`docs/legal/COPYRIGHT_AND_ATTRIBUTION.md`](COPYRIGHT_AND_ATTRIBUTION.md).

### 日本語
> **第三者素材の著作権・削除要請について**：本デモで参照している実写動画フレームは公開動画（Bilibili `BV1Vkk9zaEwy`・`BV1F6kDzTE9n`・`BV1tqCMzwE81`）および公開データセット `HumynLabs/Street-videos` に基づいており、元動画の著作権は原著作者および各プラットフォームに帰属します。非営利のオープンソース技術検証・3D 再構築デモ目的のみで使用し、人物には自動顔ぼかし処理を実施しています。権利者様より削除等のご要望がある場合は、GitHub Issues または `yamber0302@qq.com` までご連絡いただければ速やかに対応・削除いたします。詳細は [`docs/legal/COPYRIGHT_AND_ATTRIBUTION.md`](COPYRIGHT_AND_ATTRIBUTION.md) をご覧ください。
