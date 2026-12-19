# Technical Design — SpatialForge Agent Bench

## 1. Design Principles

1. **Zero Regression to Core SpatialForge**: The benchmark lives cleanly under `agent-bench/` (Python/Node engine, datasets, reports, docs, tests) and `docs/bench/` (standalone WebGL2 interactive workbench + capture harness). Existing SpatialForge 3D Store Map routes, KMP core, Go gateway, Android/iOS apps, and 210 `.glb` files remain completely untouched.
2. **Reuse Existing Engineering Assets**:
   - Reuses all 6 SpatialForge 3D scenes (`docs/scenes/*/scene.json` + HIGH/MID/LOW `.glb` meshes), real rider navigation waypoints, and store metadata.
   - Reuses `docs/src/engine/RendererCore.js` directly in both the headless WebGL2 capture harness (`docs/bench/capture.html`) and the interactive workbench (`docs/bench/index.html`).
3. **Exact Geometric Ground Truth & Visibility Discipline**:
   - Never emits bounding boxes for occluded, out-of-frustum, or sub-threshold tiny objects.
   - Combines **Three.js multi-ray mesh raycasting** (capture time) with **deterministic pinhole projection & AABB ray-occlusion verification** (Python test/validation time).
4. **Anti-Leakage by Construction**:
   - Every visual observation image is stored under an opaque content hash (`obs_<sha256[:12]>.png`) with PNG text chunks stripped.
   - Model prompts use neutral natural-language descriptions (never leaking `scene_id`, `object_id`, `.glb` filenames, or camera coordinates).
   - Automated anti-leakage audits fail the build if any forbidden metadata token appears in exported task prompts or filenames.
5. **Scientific Honesty & Safe Live-API Execution**:
   - Offline demo runs are strictly labeled `is_simulated: true` (`provider_kind: "simulated_offline"`).
   - Live VLM endpoints require explicit `--allow-live-api` opt-in plus hard caps on `max_requests`, `max_concurrency`, `max_total_tokens`, and `max_cost_usd`.

---

## 2. System Architecture

```mermaid
flowchart TB
    subgraph SF["Existing SpatialForge Assets (Read-Only Reuse)"]
        SC["docs/scenes/*/scene.json\n6 Scenes · 210 Draco/WebP .glb (HIGH/MID/LOW)\nWaypoints + Semantic Metadata"]
        RC["docs/src/engine/RendererCore.js\nThree.js WebGL2 PBR Renderer"]
    end

    subgraph CAP["Data Generation & Anti-Leakage Pipeline"]
        CH["docs/bench/capture.html\nControllable Camera + Multi-Ray Raycaster"]
        CDP["agent-bench/capture/capture_threejs_views.mjs\nHeadless Chrome CDP Driver (Zero NPM Deps)"]
        DG["spatialforge_bench/dataset_generator.py\nVisibility Filter + 8 Task Families + Opaque Hash"]
        DS["agent-bench/datasets/v1.0.0/\nFixed Versioned Dataset + SHA-256 Checksums"]
    end

    subgraph EVAL["Evaluation & Provider Runtime"]
        ENV["spatialforge_bench/env.py\nClosed-Loop 3D Navigation Graph Env"]
        PRV["spatialforge_bench/providers/\nOpenAI / Zhipu GLM / MiniMax / Qwen-VL / Local / Offline Mock"]
        BDG["BudgetPolicy & Concurrency Guard\nmax_requests · max_tokens · max_cost_usd · --allow-live-api"]
        RUN["spatialforge_bench/runner.py + metrics.py\n10 Metrics + JSON/CSV Report Exporter"]
    end

    subgraph UI["Interactive Web Workbench (docs/bench/)"]
        WB["docs/bench/index.html\nLive Synced 3D View + Visual Input + GT/Pred Overlay\nTrajectory Replay + Model Compare + LOD Diff + Failures"]
    end

    SC --> CH
    RC --> CH
    CH <--> CDP
    CDP --> DG
    DG --> DS
    DS --> RUN
    ENV <--> RUN
    PRV <--> BDG
    BDG <--> RUN
    RUN --> WB
    DS --> WB
    RC --> WB
```

---

## 3. Camera Projection, Visibility & Occlusion Model

### 3.1 Coordinate Convention (Three.js Parity)
SpatialForge uses a right-handed Y-up world coordinate system (`+X` right, `+Y` up, `+Z` toward viewer). Given camera eye $\mathbf{e}$, look-at target $\mathbf{t}$, world up $\mathbf{u} = (0, 1, 0)$, vertical FOV $\theta_v$, and viewport $(W, H)$:

1. Orthonormal camera basis:
   - Forward $\mathbf{f} = \text{normalize}(\mathbf{t} - \mathbf{e})$
   - Right $\mathbf{r} = \text{normalize}(\mathbf{f} \times \mathbf{u})$
   - True up $\mathbf{u}' = \mathbf{r} \times \mathbf{f}$
2. Camera-space point $\mathbf{p}_c = (x_c, y_c, z_c)$ for world point $\mathbf{p}$:
   - $x_c = (\mathbf{p} - \mathbf{e}) \cdot \mathbf{r}$
   - $y_c = (\mathbf{p} - \mathbf{e}) \cdot \mathbf{u}'$
   - $z_c = (\mathbf{p} - \mathbf{e}) \cdot \mathbf{f}$ (positive in front of camera; equivalent to $-z_{\text{GL}}$)
3. Perspective screen projection $(u, v) \in [0, 1]^2$:
   - $f_y = \frac{1}{\tan(\theta_v / 2)}, \quad f_x = \frac{f_y}{W / H}$
   - $x_{\text{ndc}} = \frac{x_c}{z_c} f_x, \quad y_{\text{ndc}} = \frac{y_c}{z_c} f_y$
   - $u = \frac{x_{\text{ndc}} + 1}{2}, \quad v = \frac{1 - y_{\text{ndc}}}{2}$ (top-left pixel origin)

### 3.2 Multi-Ray Occlusion & Visibility Filtering
To prevent false annotations of occluded, off-screen, or microscopic objects:

1. **In-Frustum Check**: At least 25% of sampled object points must satisfy $z_c \in [z_{\text{near}}, z_{\text{far}}]$ and $u, v \in [0, 1]$.
2. **Multi-Ray Occlusion Check**:
   - In **Three.js capture (`capture.html`)**: For each candidate object, sample deterministic surface/bbox points (27-point 3D grid + sampled mesh vertices). Cast `THREE.Raycaster` from camera eye $\mathbf{e}$ toward each sample point against all opaque meshes (`!isGlass`). A sample point is *visible* if the first opaque hit belongs to the target object (or reaches within tolerance $\epsilon = 0.12\text{m}$ of the point).
   - In **Python geometric fallback / verification (`geometry.py`)**: Slab-method Ray-AABB intersection checks all sibling objects' world AABBs along each ray to guarantee exact unit-testable parity in headless CI without WebGL.
3. **Hard Ground-Truth Admission Thresholds**:
   - `visible_ratio >= 0.35` (rejects objects >65% occluded)
   - `bbox_area_ratio >= 0.008` and `min(bbox_w_px, bbox_h_px) >= 18` (rejects tiny unreadable objects)
   - `bbox_area_ratio <= 0.72` (rejects background floors/envelopes that fill the entire frame)
   - Non-background semantic category (`architecture` ground slabs excluded from foreground localization/click targets)

### 3.3 Egocentric Spatial Relations
For ordered visible pairs $(A, B)$ in the same view:
- **Left / Right**: Compute camera-space horizontal separation $\Delta x_c = x_{c,A} - x_{c,B}$ and screen horizontal center delta $\Delta u = u_A - u_B$. Only emit a `left` / `right` question when $|\Delta u| \ge 0.14$ and $|\Delta x_c| \ge 0.45\text{m}$ so ambiguous overlaps are excluded.
- **Front / Back (Nearer / Farther)**: Compute camera-space depth difference $\Delta z_c = z_{c,A} - z_{c,B}$. Only emit `in_front_of` / `behind` when $|\Delta z_c| \ge 0.70\text{m}$ and $\frac{|\Delta z_c|}{\min(z_{c,A}, z_{c,B})} \ge 0.12$.

---

## 4. Anti-Leakage Protocol

| Potential Leakage Vector | Mitigation Implemented | Automated Verification |
| :--- | :--- | :--- |
| Image filename reveals scene/object/LOD (`real_sz_baozi_steamer_low.png`) | SHA-256 content-hashed filenames `obs_<12hex>.png` in flat `images/` directory | `test_anti_leakage.py` checks every image filename against `^obs_[0-9a-f]{12}\.png$` |
| PNG metadata / EXIF stores scene title or generator prompt | PIL clean re-encode stripping `PngInfo` / EXIF / ICC text chunks | `audit_png_metadata()` asserts zero text chunks |
| Prompt text leaks internal `scene_id`, `object_id`, `.glb`, or `low`/`mid`/`high` LOD tags | Prompts use curated neutral visual descriptors (`"a multi-tier bamboo steamer stand"`) and opaque `sample_id` | `audit_dataset_anti_leakage()` scans every prompt & option against all internal IDs/filenames |
| Multi-step episode IDs leak optimal action sequence | Opaque deterministic hash IDs (`ep_<seed>_<idx>`) | Verified by unit test |

---

## 5. Unified Model Provider & Budget Control

- **Base Abstraction**: `ModelProvider.infer(ModelRequest) -> ModelResponse`
- **Unified OpenAI-Compatible Multimodal Transport**: Uses `httpx` directly (already in `cloud/requirements.txt` — zero extra pip dependencies!) with base64 data-URI images and optional SSE streaming (`stream=True`) to measure exact client-side **TTFT** and **total latency**.
- **Built-in Provider Presets**:
  - `openai` (`https://api.openai.com/v1`)
  - `zhipu_glm` (`https://open.bigmodel.cn/api/paas/v4`, e.g. `glm-4v-plus`)
  - `minimax` (`https://api.minimax.io/v1`, configurable CN endpoint)
  - `qwen_vl` (`https://dashscope.aliyuncs.com/compatible-mode/v1`, e.g. `qwen2.5-vl-72b-instruct`)
  - `local_vllm` (`http://127.0.0.1:8000/v1`) & `local_ollama` (`http://127.0.0.1:11434/v1`)
  - Offline Simulated Baselines: `mock_oracle_noisy`, `mock_center_bias`, `mock_loop_prone`
- **Budget & Safety Guardrails**:
  - Live remote providers fail fast with `LiveAPIOptInError` unless `enable_live_api=True` / `--allow-live-api` is explicitly passed.
  - `BudgetController` enforces `max_requests`, `max_concurrency` (`BoundedSemaphore`), `max_total_tokens`, and `max_cost_usd` with thread-safe accounting.

---

## 6. Interactive Visualization Workbench (`docs/bench/`)

Served statically alongside SpatialForge on GitHub Pages (`/SpatialForge/bench/`) and locally via the Go Edge Gateway (`http://127.0.0.1:8080/bench/`):
- **Synced 3D Viewport + Model Input Panel**: Selecting any sample or replay step teleports the live Three.js `RendererCore` to the exact benchmark camera pose & LOD while displaying the exact opaque PNG input on the right.
- **GT vs Prediction Canvas Overlay**: Draws normalized GT bbox, predicted bbox, click hit/miss crosshairs, IoU badge, and error vector.
- **Trajectory Replay**: Play/pause/step through multi-step navigation episodes with live 3D camera motion, waypoint graph trace, and red loop-warning flags when repeated actions occur.
- **Multi-Model Comparison, Failure Taxonomy, LOD Matrix & Export**: Compare loaded reports side-by-side (with explicit `SIMULATED` vs `LIVE API` badges), upload custom user JSON reports locally in-browser, inspect filtered failures, compare HIGH/MID/LOW visuals side-by-side, and export `.json` / `.csv`.
