# 06 · 云端 GPU 调度、后训练与 Go 边缘网关

## 1. 大众一句话看懂

AI 生成 3D 模型离不开显卡，但让一台昂贵的 GPU 服务器 24 小时干等着太烧钱，而且显卡停机时网页绝对不能跟着报错崩溃。这一层采用“潮汐分工”：平时把生成好的 3D 门店交给只有 6.6 MB 的 Go 轻量级边缘网关静态秒开，哪怕后面一台 GPU 都没有也能正常使用；需要处理新视频时再临时连上 Colab GPU，通过流式进度条实时传回，显存不够时按先后顺序自动清理加载，保证单卡稳稳跑完。

---

## 2. 独立前置知识（脱离本仓库也能看懂）

### 2.1 单卡多模型显存编排与 SSE 流式接口

在 24 GB L4 或 40 GB / 80 GB A100 单张显卡上连续执行多个大模型（视觉语言模型 + 空间布局 LLM + 3D 扩散生成模型），同时驻留一定会显存溢出（OOM）。工程解法是**互斥槽位生命周期管理（Exclusive Residency）**：一次只允许一个重模型常驻显存，切换阶段前先调用模型卸载钩子、执行 Python `gc.collect()` 与 `torch.cuda.empty_cache()` 释放缓存。

由于 3D 生成通常耗时数十秒，普通短连接 HTTP 请求容易超时。**Server-Sent Events（SSE）** 是 W3C/WHATWG 标准的单向 HTTP 长连接文本流协议（`Content-Type: text/event-stream`），服务端可按阶段持续往外推进度事件，客户端通过原生浏览器 API 实时更新进度条。

### 2.2 空间布局后训练：QLoRA 与物理奖励 DPO

让轻量级语言模型（如 3B 参数级别）稳定输出合法三维 JSON 坐标时，直接零样本生成很容易出现穿模和悬空：
- **QLoRA（Dettmers et al., 2023）**：把冻结的基础模型权重量化为 4-bit NormalFloat（NF4），只训练附加的低秩适配器（LoRA），从而把微调显存需求压进单卡甚至消费级显卡范围。
- **DPO（Direct Preference Optimization, Rafailov et al., 2023）**：不需要额外训练独立强化学习价值网络，直接用成对的 `(chosen, rejected)` 偏好数据优化策略。在 3D 空间布局里，偏好对甚至不必靠人工盲标——可以直接用确定性几何函数计算碰撞次数、悬空物体数和边界溢出作为**物理奖励（Physics Reward）**，自动构建高质量正负样本对。

### 2.3 Go 单二进制边缘网关与容灾降级

Go 语言编译产出的静态链接单一可执行文件不依赖 Python 运行时或动态库，非常适合做前置边缘接入层，核心承担三项职责：
1. **无缓冲 SSE 反向代理**：收到上游生成流后每读一行立即 `Flush()` 给前端，避免代理层缓冲卡死进度条；
2. **令牌桶限流（Token Bucket Rate Limiting）**：按客户端 IP 以固定速率补充令牌、允许短时突发（Burst），挡住恶意高频刷接口保护昂贵的 GPU 节点；
3. **熔断与离线兜底（Circuit Breaker + Fallback）**：定时探测后端 Colab 节点心跳，一旦连续失败达到阈值自动摘除，随后把请求无缝降级到本地预烘焙的场景清单和 `.glb` 资产，并在响应头标明来源，对外做到**零停机（Zero Downtime）**。

---

## 3. 一手权威资料与官方文档

- [FastAPI Official Documentation](https://fastapi.tiangolo.com/)：异步路由、`StreamingResponse` 流式响应与 Pydantic 强类型校验文档。
- [WHATWG HTML Living Standard — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html)：SSE 协议帧格式（`event:`、`data:`、`keep-alive`）与断线重连标准。
- [PyTorch Documentation — CUDA Semantics](https://pytorch.org/docs/stable/notes/cuda.html)：PyTorch GPU 张量内存分配器原理与显存管理官方说明。
- [Go Standard Library — `net/http`](https://pkg.go.dev/net/http)：Go 原生 HTTP 服务、`ServeMux` 路由、反向流式刷写（`http.Flusher`）文档。
- [Prometheus Exposition Formats](https://prometheus.io/docs/instrumenting/exposition_formats/)：监控指标文本暴露规范（Counter / Gauge 格式）。
- Dettmers, T. et al. (2023). *QLoRA: Efficient Finetuning of Quantized LLMs* ([arXiv:2305.14314](https://arxiv.org/abs/2305.14314))：4-bit NF4 量化与低秩微调原始论文。
- Rafailov, R. et al. (2023). *Direct Preference Optimization: Your Language Model is Secretly a Reward Model* ([arXiv:2305.18290](https://arxiv.org/abs/2305.18290))：DPO 偏好对齐算法原始论文。

---

## 4. 在 SpatialForge 中的落地实现

| 架构模块 | 仓库源码路径 | 关键实现与工程指标 |
| :--- | :--- | :--- |
| FastAPI Worker 与 SSE | [`cloud/spatial_forge/server.py`](../../cloud/spatial_forge/server.py) | 暴露 `/health`、`/api/v1/scenes`、`/api/v1/generate`（SSE 推流）与 `/api/v1/focus` |
| 单卡互斥显存管理 | [`cloud/spatial_forge/vram_manager.py`](../../cloud/spatial_forge/vram_manager.py) | `VramBudgetManager.acquire_exclusive()` 确保 `Qwen2.5-VL`（~7.4 GB）、`Spatial-LLM`（~3.2 GB）与 `Hunyuan3D-2`（~18.5 GB）不撞爆单卡 |
| SQLite 任务持久化 | [`cloud/spatial_forge/job_queue.py`](../../cloud/spatial_forge/job_queue.py) | `GenerationJobStore` 基于 Prompt SHA-256 哈希去重缓存并记录作业生命周期 |
| QLoRA + 物理奖励 DPO | [`dataset_builder.py`](../../cloud/spatial_forge/dataset_builder.py) 与 [`dpo_evaluator.py`](../../cloud/spatial_forge/dpo_evaluator.py) | 用确定性 AABB 零穿模、接地贴合与空间分布得分自动构造 `chosen/rejected` 偏好样本 |
| Go 边缘网关主服务 | [`gateway-go/internal/server/router.go`](../../gateway-go/internal/server/router.go) | 单二进制约 `6.6 MB`，无 GPU 时 `make run` 自动降级返回 `X-SpatialForge-Source: offline-fallback` |
| 无缓冲 SSE 代理、限流与熔断 | [`sse_proxy.go`](../../gateway-go/internal/proxy/sse_proxy.go)、[`ratelimit.go`](../../gateway-go/internal/middleware/ratelimit.go)、[`registry.go`](../../gateway-go/internal/registry/registry.go) | `Timeout: 0` 长连接透传 + 每 IP 令牌桶（默认 `120 rps / burst 240`）+ 连续失败阈值摘除与 `/metrics` 指标 |

---

## 5. 吃透自检问题

1. 为什么在 [`sse_proxy.go`](../../gateway-go/internal/proxy/sse_proxy.go) 中代理上游 GPU Worker 时，每写入一行就要立刻调用一次 `flusher.Flush()`，且把客户端超时设置为 `0`？
2. 为什么在 3D 空间布局任务里可以用规则引擎自动构建 DPO 偏好样本对，而不用像聊天场景那样完全依赖人工标注？
3. 如果在线上演示期间 Colab GPU 实例突然断开连接，Go 边缘网关和客户端分别会发生什么，用户侧看得到报错吗？
