# ADR-005：采用 Service Worker 离线优先缓存 + 零依赖纯 JS 二维码海报

- **状态**：Accepted（2026-12）
- **关联源码**：
  - Service Worker：[`docs/sw.js`](../../docs/sw.js)
  - 离线包管理器：[`docs/src/ui/OfflinePwa.js`](../../docs/src/ui/OfflinePwa.js)
  - 纯 JS 二维码编码器与海报渲染：[`docs/src/ui/QrPoster.js`](../../docs/src/ui/QrPoster.js)
  - 应用清单：[`docs/manifest.webmanifest`](../../docs/manifest.webmanifest)

## 1. 背景与问题

地下商业街 B1/B2 与电梯井存在真实的「信号黑洞」：即使我们把上海华盛街 LOW 档压到 `220 KB`，只要用户在负二层刷新页面或网络完全中断，普通 Web 应用依然会直接白屏。同时，商户要把 3D 门店地图贴在门口或放进订单详情页，需要离线可用的单店直达链接与可打印二维码海报——如果依赖第三方在线二维码 API（如 `api.qrserver.com`），断网环境下连分享二维码都生成不了，还会产生外部隐私泄露。

## 2. 备选方案对比

| 方案 | 优点 | 缺点 |
| --- | --- | --- |
| **A. 仅靠 HTTP `Cache-Control` 浏览器默认缓存** | 无需编写 Service Worker | 缓存淘汰不可控；带不同查询参数（`?scene=...&lod=low`）的 Deep Link 断网刷新必白屏；无法展示“已缓存多少 KB / 手动清理”状态 |
| **B. 引入 Workbox + 第三方二维码 CDN/NPM 包** | 开发省事 | 破坏仓库 Web 端零构建、直接托管 GitHub Pages 的极简部署模型；第三方二维码接口断网失效 |
| **C. 原生 Service Worker 分层缓存 + 纯 JS ISO/IEC 18004 二维码（最终选型）** | 零打包依赖、离线 100% 自足、按门店精准控制缓存生命周期与容量统计 | 需手写并严格测试 Reed-Solomon GF(256) 纠错编码与 SW 缓存版本淘汰逻辑 |

## 3. 最终决策

采用 **方案 C（原生离线优先 PWA + 自研零依赖 QR 编码器）**：

1. **三桶分层缓存（`docs/sw.js`）**：
   - `APP_SHELL_CACHE`（带版本号，如 `spatialforge-shell-v7`，`activate` 阶段自动清理旧壳层）：托管 HTML/CSS/ES Modules，采用 **Network-First + 离线回退**（且 `ignoreSearch: true` 保证任意 `?scene=...` 深链断网刷新都能命中 `./index.html`）；
   - `STORE_PACK_CACHE`（`spatialforge-offline-stores-v1`）：由用户主动点击「缓存本门店」按需写入 `scene.json`、LOW/MID 档 `.glb` 与实拍参考帧，支持实时统计已占 KB 并一键清理；
   - `RUNTIME_CACHE`：对 `.glb` / `.hdr` / `.wasm` / 图片等不可变资产采用 **Cache-First**。
2. **纯 JS ISO/IEC 18004 二维码（`QrPoster.js`）**：实现字节模式 Versions 1–12、ECC Level M（`GF(256)` Reed-Solomon 纠错 + 8 掩码惩罚评分优选），直接在 Canvas 绘制带门头名称、取餐口与卫生评级的门店海报 PNG。

## 4. 量化后果与代价

- **收益**：实机关闭本地 Go 网关进程模拟负二层彻底断网后刷新页面，上海华盛地下街 `219.7 KB` 3D 场景 **`44 ms` 从本地缓存恢复、稳态 `120 FPS`、0 报错**；Canvas 生成的二维码海报经 OpenCV `QRCodeDetector` 100% 实测解码还原完整深链，并纳入 `docs/tests/qrposter.test.mjs` 自动化单测。
- **代价与缓解**：每次新增前端 JS 模块需同步更新 `docs/sw.js` 的 `APP_SHELL_URLS` 并递增壳层版本号；同时 `index.html` 采用 Network-First 策略确保在线用户第一时间拿到新版代码，不会长期滞留旧缓存。
