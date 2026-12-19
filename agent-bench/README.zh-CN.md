# SpatialForge Agent Bench

[English](README.md) · **简体中文**

[![在线交互评测台](https://img.shields.io/badge/在线交互评测台-GitHub%20Pages-2563eb?style=flat-square)](https://yangling-happy.github.io/SpatialForge/bench/)
[![固定数据集](https://img.shields.io/badge/Dataset-v1.0.0%20%7C%20117%20视角%20%7C%208%20类任务-18181b?style=flat-square)](../docs/bench/datasets/v1.0.0/dataset_manifest.json)
[![零密钥离线演示](https://img.shields.io/badge/离线演示-无需%20API%20Key-059669?style=flat-square)](scripts/reproduce_offline_demo.sh)

**SpatialForge Agent Bench** 是基于 [SpatialForge](../README.zh-CN.md) 已有 6 套三维门店场景（210 个 `HIGH` / `MID` / `LOW` 三档 `.glb` 资产、语义物体坐标与骑手真实导航路线）构建的**独立、可复现、可交互的多模态空间理解与 GUI Agent 自动评测模块**，零侵入、不破坏主工程任何现有能力。

> **科研诚信与评测边界声明**
> 1. **严格区分模拟基线与真实模型结果**：内置零密钥离线基线（`mock_oracle_noisy`、`mock_loop_prone`、`mock_center_bias`）在所有 JSON/CSV 报告与 Web 界面中均显式标注 `is_simulated: true`（`SIMULATED OFFLINE BASELINE`），仅用于无密钥端到端验证与界面演示，**绝不冒充真实大模型实测分数**。
> 2. **Sim-to-Real 泛化边界**：`v1.0.0` 数据集基于 SpatialForge 的 6 套重构/模板化三维门店场景渲染，评测分数仅反映该结构化三维环境内的空间理解与交互决策表现，**不得直接推广为无约束真实世界泛化能力**。

---

## 核心能力

- **复用 Three.js 真实渲染与射线遮挡标注（`capture/capture_threejs_views.mjs` + `docs/bench/capture.html`）**：
  - 确定性相机位姿与随机种子（`seed=20261219`），自动渲染 6 套场景的 `HIGH`/`MID`/`LOW` 多视角与多画质画面；
  - 在 WebGL2 内直接运行多射线 `THREE.Raycaster` 遮挡检测与精确顶点 3D→2D 投影，强制过滤被遮挡（`visible_ratio < 0.45`）、离开视锥、面积过小（`< 0.8%` 或 `< 18px`）及背景地坪，避免错误 Ground Truth；
  - 严格防泄露：截图采用 SHA-256 内容哈希匿名文件名（`obs_<12hex>.png`）并清除 PNG 文本/EXIF 元数据，Prompt 自动审计杜绝泄露 `scene_id`、`object_id`、`.glb` 或 LOD 档位。
- **8 类完整评测任务（`v1.0.0`：180 道静态样本 + 12 条闭环多步导航轨迹）**：
  1. 目标物体定位（`object_localization`）
  2. 相机坐标系左右/前后空间关系判断（`spatial_relation`，自动剔除模糊边界对）
  3. 多视角物体一致性与跨视角消失/遮挡判别（`multiview_consistency`）
  4. 导航下一步离散决策（`navigation_next_step`）
  5. GUI 风格目标点击坐标预测（`click_grounding`）
  6. 闭环多步交互导航（`multistep_navigation`，基于 `StoreNavigationEnv`）
  7. Agent 重复动作/震荡死循环检测（`repeated_action_detection` + 闭环运行期实时统计）
  8. `HIGH` / `MID` / `LOW` 不同画质档位识别鲁棒性对照（`lod_robustness`）
- **统一 `ModelProvider` 接口与硬预算门禁**：支持 OpenAI-compatible API、智谱 GLM 视觉模型（`open.bigmodel.cn/api/paas/v4`）、MiniMax 多模态（`api.minimax.io/v1`）、通义千问 Qwen-VL（`dashscope.aliyuncs.com/compatible-mode/v1`）、本地 vLLM / Ollama 与离线 Mock Provider。真实模型必须显式传入 `--allow-live-api`，并强制受 `max_requests`、`max_concurrency`、`max_tokens`、`max_cost_usd` 限制。
- **10 项标准化评测指标**：Accuracy、Grounding IoU（`mIoU` & `IoU@0.5`）、Click Success Rate、Navigation Success Rate、SPL、Average Steps、Repeated Action Rate、流式首 Token 延迟（TTFT）、总推理延迟、Token 消耗与估算费用。
- **交互式 WebGL2 评测工作台（`docs/bench/index.html`）**：3D 场景与模型视觉输入相机实时同步、Ground Truth 与预测框/点击误差叠加对比、多步轨迹逐步回放与红色死循环高亮、多模型对比（支持拖入/导入自定义真实模型报告 JSON）、失败案例分类筛选、三档 LOD 同视角画质对照及一键 JSON/CSV 导出。

---

## 技术文档

| 文档 | 内容说明 |
| :--- | :--- |
| [技术调研报告（`docs/SURVEY.md`）](docs/SURVEY.md) | 深度调研 AndroidWorld、OSWorld、WebArena、VisualWebArena、Habitat 3.0、Embodied AI、GUI Agent Benchmark（ScreenSpot / Mind2Web / OS-Atlas / UI-TARS / ShowUI）与多模态空间推理评测（SpatialVLM / VSI-Bench / BLINK / CV-Bench / MindCube），阐明本项目独特价值与边界 |
| [评测指标规范（`docs/METRICS.md`）](docs/METRICS.md) | 全部 10 项指标的数学公式、适用条件、边界案例与局限性说明 |
| [架构与技术设计（`docs/TECHNICAL_DESIGN.md`）](docs/TECHNICAL_DESIGN.md) | 整体架构、针孔投影与射线遮挡算法、防泄露协议、Provider 与预算控制机制 |

---

## 快速上手（无需任何 API Key）

```bash
# 1. 校验固定版本 v1.0.0 数据集 SHA-256 与防泄露，并复现零密钥离线模拟基线报告
bash agent-bench/scripts/reproduce_offline_demo.sh

# 2. 运行完整自动化测试
cd agent-bench && PYTHONPATH=. ../cloud/.venv/bin/pytest -v

# 3. 启动本地 Go 边缘网关并打开交互式 3D 评测台
cd .. && make run
# 浏览器访问 http://127.0.0.1:8080/bench/
```

### 显式启用真实多模态模型评测（含请求/并发/Token/费用预算上限）

```bash
# 智谱 GLM 视觉模型
ZHIPU_API_KEY="你的Key" bash agent-bench/scripts/run_live_model_example.sh zhipu_glm glm-4v-plus

# 通义千问 Qwen-VL（DashScope 兼容接口）
DASHSCOPE_API_KEY="你的Key" bash agent-bench/scripts/run_live_model_example.sh qwen_vl qwen2.5-vl-72b-instruct

# MiniMax 多模态模型
MINIMAX_API_KEY="你的Key" bash agent-bench/scripts/run_live_model_example.sh minimax MiniMax-Text-01

# OpenAI-Compatible 或本地 vLLM / Ollama
OPENAI_API_KEY="你的Key" bash agent-bench/scripts/run_live_model_example.sh openai gpt-4o-mini
bash agent-bench/scripts/run_live_model_example.sh local_vllm Qwen/Qwen2.5-VL-7B-Instruct
```
