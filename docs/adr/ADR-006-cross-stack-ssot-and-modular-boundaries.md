# ADR-006: Cross-Stack SSOT Contracts & Modular Domain Boundaries

- **状态**：Accepted
- **日期**：2026-12-23

## 1. 背景与自查发现

随着 SpatialForge 扩展到 Python 云端管线、Go 边缘网关（REST + Streamable HTTP `/mcp`）、Web PWA、MCP App 与 Agent Bench 五条业务线，架构耦合自查暴露出 5 类高风险维护债：

1. **三端预算与碰撞盒漂移风险**：4 类门店原型的 LOD 体积预算与 6 个核心设施 AABB 碰撞盒被手工复制在 `cloud/spatial_forge/agent_api.py`、`gateway-go/internal/server/blueprint.go` 和 `docs/src/ui/BlueprintStudio.js` 三处。
2. **双端 MCP 工具定义漂移风险**：7 个 MCP 工具的 JSON Schema 与 SEP-1865 `_meta` 在 `cloud/spatial_forge/mcp_server.py` 与 `gateway-go/internal/server/mcp.go` 中各自硬编码，任何字段更新都可能造成 Python stdio 与 Go `/mcp` 行为不一致。
3. **跨顶层目录的全局 `sys.path` 侵入**：`cloud/spatial_forge/agent_api.py`（705 行）既聚合 6 种不相关领域，又直接通过 `sys.path.insert` 耦合进同级模块 `agent-bench/`。
4. **单文件上帝模块**：`gateway-go/internal/server/mcp.go`（759 行）、`agent-bench/spatialforge_bench/dataset_generator.py`（1,064 行，单个 `build_dataset` 函数占 705 行）和 `docs/bench/src/bench_main.js`（752 行）将协议传输、业务领域、任务生成和四套前端视图混在一个文件内，阅读与局部单测成本高。
5. **Go REST 路由重复样板**：`gateway-go/internal/server/router.go` 中 4 个门店端点重复编写了相同的 `scene_id` 清洗、Worker 代理与离线降级逻辑。

## 2. 备选方案对比

| 方案 | 优点 | 缺点 |
| --- | --- | --- |
| A. 仅靠文档约定手工同步 | 短期零改动 | 每次新增门店原型或 MCP 参数必然产生静默漂移 |
| B. 引入代码生成器（OpenAPI / Protobuf + buf） | 强类型生成 | 引入重型构建工具链，提高个人与社区贡献门槛 |
| **C. `contracts/` JSON SSOT + `go:embed` + 自动化跨端一致校验 + 模块解耦（采用）** | 零新增外部构建依赖；Go 维持 6.6 MB 单二进制独立运行；CI 对任意 1 字节漂移立即失败 | 变更 `contracts/*.json` 需同步更新 `gateway-go/internal/server/specs/`（由单测自动提醒并拦截） |

## 3. 最终决策

1. **提升跨栈数据契约为唯一真源（SSOT）**：
   - 新增 [`contracts/archetype-specs.json`](../../contracts/archetype-specs.json)（门店原型 LOD 预算、核心设施 AABB、弱网阈值）与 [`contracts/mcp-tools.json`](../../contracts/mcp-tools.json)（MCP 协议版本、MCP App URI 及 7 工具完整 Schema）。
   - Python 通过 `cloud/spatial_forge/contracts_loader.py` 运行时直接加载；Go 通过 `//go:embed specs/*.json`（`specs_embed.go`）保留零外部文件依赖的单二进制能力，并由 `TestContractEmbeddedSpecsExactParityWithRepoContracts` 强制 100% 字节一致；Web 由 `docs/tests/contracts.test.mjs` 校验本地降级计算与 SSOT 完全对齐。
2. **拆分上帝模块并隔离边界**：
   - Python：`agent_api.py`（705 行 → 32 行兼容门面）拆分为 `cloud/spatial_forge/agent/` 下 5 个单一职责子模块（`store_repo.py`、`route_planner.py`、`blueprint_validator.py`、`viewer_resolver.py`、`bench_adapter.py`），通过可注入 `runner_override` 与作用域化导入隔离 `agent-bench` 依赖。
   - Go：删除 759 行 `mcp.go`，拆分为 `specs_embed.go`、`store_service.go`、`mcp_protocol.go`、`mcp_tools.go`，并在 `router.go` 抽离 `handleSceneProxyOrLocal` 消除 4 处重复样板。
   - Agent Bench：`dataset_generator.py`（1,064 行 → ~230 行编排层）拆分为 `camera_planner.py` + `task_builders.py`（8 类任务独立可测函数，严格保持确定性随机种子序列）。
   - Agent Bench Web UI：`docs/bench/src/bench_main.js`（752 行 → ~195 行薄装配层）拆分为 `bench_store.js`、`overview_view.js`、`inspector_view.js`、`replay_view.js`、`lod_view.js`。

## 4. 量化后果与代价

- **零重复漂移**：Python / Go / Web 三端预算、AABB 与 7 个 MCP 工具 Schema 受 CI 自动化一致门禁保护。
- **单文件复杂度大幅下降**：4 个超长上帝文件全部压缩至 ~200–350 行以内的清晰边界，且对外公开导出接口与 CLI/HTTP/MCP 协议 100% 向后兼容。
- **代价**：新增或修改 `contracts/archetype-specs.json` / `contracts/mcp-tools.json` 后需同步复制到 `gateway-go/internal/server/specs/`，若遗漏则 `go test` 会直接报错提示精确命令。
