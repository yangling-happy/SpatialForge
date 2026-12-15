# ADR-004：采用 `6.6 MB` Go 单二进制边缘网关做限流、SSE 代理与离线兜底

- **状态**：Accepted（2026-12）
- **关联源码**：
  - 入口与路由：[`gateway-go/cmd/spatialforge-gateway/main.go`](../../gateway-go/cmd/spatialforge-gateway/main.go)、[`gateway-go/internal/server/router.go`](../../gateway-go/internal/server/router.go)
  - 令牌桶限流：[`gateway-go/internal/middleware/ratelimit.go`](../../gateway-go/internal/middleware/ratelimit.go)
  - Worker 注册与熔断：[`gateway-go/internal/registry/registry.go`](../../gateway-go/internal/registry/registry.go)
  - SSE 流式代理：[`gateway-go/internal/proxy/sse_proxy.go`](../../gateway-go/internal/proxy/sse_proxy.go)
  - 蓝图预检接口：[`gateway-go/internal/server/blueprint.go`](../../gateway-go/internal/server/blueprint.go)

## 1. 背景与问题

端云架构中，Python FastAPI Worker 运行在按需开关的 Google Colab GPU 实例上，存在四个工程痛点：
1. **Colab 实例随时会休眠或断连**，不能直接把公网流量打到不稳定的隧道上；
2. **Python 单进程处理大量静态 `.glb` 分发与并发 SSE 长连接开销偏高**；
3. 缺少统一的 **IP 令牌桶限流、健康探活、熔断摘除与 Prometheus 监控指标**；
4. 开发者本地试跑项目不应被迫配置 Nginx + Redis + Python GPU 环境。

## 2. 备选方案对比

| 方案 | 优点 | 缺点 |
| --- | --- | --- |
| **A. 直接暴露 Python FastAPI** | 少维护一门语言 | Colab 休眠后全站 502；缺少边缘静态兜底与低内存高并发 SSE 代理 |
| **B. Nginx + Node.js BFF** | 生态成熟 | 需要两套进程与配置文件；本地一键 `make run` 依赖 Node 版本与 Nginx 安装 |
| **C. 单二进制 Go 边缘网关（最终选型）** | 编译后仅 `6.6 MB` 单文件零依赖；goroutine 原生擅长 SSE 流式转发与并发静态分发；内置限流、熔断、蓝图校验与 `/metrics` | 需维护一套与 Python 对齐的 JSON 契约（已通过 `contracts/` 自动化校验解决） |

## 3. 最终决策

引入 **独立 Go 边缘网关（`gateway-go/`）** 承接全部端侧流量：

1. **三层降级链路**：有健康 Colab GPU Worker 时透传 `/api/v1/generate` SSE 流；连续失败达到阈值由 `registry` 触发熔断摘除；无在线 GPU 时自动无缝降级为本地预烘焙静态门店资产（`X-SpatialForge-Source: offline-fallback`），保证全站永远可用；
2. **边缘前置校验**：在 Go 层实现 `POST /api/v1/blueprints/validate`，在无 GPU 环境下也能毫秒级完成蓝图字段校验、AABB 碰撞预检与三档 LOD 体积估算；
3. **可观测性与安全**：内置按 IP 令牌桶限流（超限返回 `429`）、Prometheus `/metrics` 指标暴露以及全套 `go test -race` 并发竞态检测。

## 4. 量化后果与代价

- **收益**：成品二进制仅 **`6.6 MB`**（`-trimpath -ldflags="-s -w"`），启动毫秒级、内存占用极低；开发者克隆仓库执行 `make run` 即可获得完整端云体验，彻底消除“演示到一半 Colab 显卡休眠翻车”的风险。
- **代价与缓解**：多引入一个 Go 构建目标；通过 `Makefile` 和 GitHub Actions `go-edge-gateway` 流水线统一管理，并由 `gateway-go/internal/server/contract_test.go` 强制锁定与 `contracts/` 的字段一致性。
