# Evaluation Metrics Specification — SpatialForge Agent Bench

All 10 metrics below are computed deterministically by [`spatialforge_bench/metrics.py`](../spatialforge_bench/metrics.py) from raw per-sample predictions and per-episode trajectories. Simulated runs (`is_simulated: true`) and live API runs (`is_simulated: false`) are never mixed in aggregate leaderboards.

---

## Summary Table

| # | Metric | Applicable Tasks | Range / Unit | Direction |
| :-: | :--- | :--- | :---: | :---: |
| 1 | **Accuracy** | `spatial_relation`, `multiview_consistency`, `navigation_next_step`, `repeated_action_detection`, `lod_robustness` | $[0, 1]$ (%) | Higher is better |
| 2 | **Grounding IoU** | `object_localization`, `lod_robustness` (bbox subset) | $[0, 1]$ | Higher is better |
| 3 | **Click Success Rate (CSR)** | `click_grounding`, `lod_robustness` (click subset) | $[0, 1]$ (%) | Higher is better |
| 4 | **Navigation Success Rate (SR)** | `multistep_navigation` | $[0, 1]$ (%) | Higher is better |
| 5 | **SPL** (Success weighted by Path Length) | `multistep_navigation` | $[0, 1]$ | Higher is better |
| 6 | **Average Steps** | `multistep_navigation` | $[1, T_{\max}]$ steps | Lower (among successes) |
| 7 | **Repeated Action Rate (RAR)** | `multistep_navigation` (runtime trajectory metric) | $[0, 1]$ (%) | Lower is better |
| 8 | **Time to First Token (TTFT)** | All tasks (live streaming APIs) | ms (`null` for non-streaming/mock) | Lower is better |
| 9 | **Total Inference Latency** | All tasks | ms (mean / p50 / p95) | Lower is better |
| 10 | **Token Usage & Est. Cost** | All tasks | prompt / completion / total tokens & USD | Lower is better |

---

## Detailed Definitions, Preconditions & Limitations

### 1. Accuracy

$$\text{Accuracy} = \frac{1}{N} \sum_{i=1}^{N} \mathbb{I}\!\left[\hat{y}_i = y_i\right]$$

- **Applicable Conditions**: Discrete single-label classification or exact structured decision tasks (`spatial_relation` normalized label, `multiview_consistency` binary/target match, `navigation_next_step` discrete action, `repeated_action_detection` loop class).
- **Limitations**: Treats all errors equally (e.g., turning `left` instead of `right` is penalized identically to premature `stop`); sensitive to class imbalance unless paired with balanced datasets and per-task breakdowns.

---

### 2. Grounding IoU (Intersection over Union)

Given predicted 2D bounding box $\hat{B}_i = [\hat{x}_1, \hat{y}_1, \hat{x}_2, \hat{y}_2]$ and ground-truth projected 2D bounding box $B_i = [x_1, y_1, x_2, y_2]$ in normalized screen coordinates $[0, 1]^4$:

$$\text{IoU}(\hat{B}_i, B_i) = \frac{\text{Area}(\hat{B}_i \cap B_i)}{\text{Area}(\hat{B}_i \cup B_i)}, \qquad \text{mIoU} = \frac{1}{N}\sum_{i=1}^{N} \text{IoU}(\hat{B}_i, B_i)$$

We also report **$\text{IoU}@0.5$** $= \frac{1}{N}\sum_{i=1}^{N}\mathbb{I}[\text{IoU}(\hat{B}_i, B_i) \ge 0.5]$.

- **Applicable Conditions**: Single-object 2D localization where the target passes visibility (`visible_ratio >= 0.35`), frustum containment, and minimum screen area (`area_ratio >= 0.008`, `min_side >= 18px`) filters.
- **Limitations**: Axis-aligned 2D bounding boxes over-estimate tight silhouettes for diagonal or L-shaped 3D architecture; small objects experience harsher IoU drops for identical pixel jitter than large objects.

---

### 3. Click Success Rate (CSR)

Given predicted screen click coordinate $\hat{p}_i = (\hat{x}_i, \hat{y}_i) \in [0, 1]^2$ and ground-truth visible target box $B_i = [x_1, y_1, x_2, y_2]$:

$$\text{CSR} = \frac{1}{N} \sum_{i=1}^{N} \mathbb{I}\!\left[x_1 \le \hat{x}_i \le x_2 \;\wedge\; y_1 \le \hat{y}_i \le y_2\right]$$

We additionally track **Normalized Center Distance** $d_i = \|\hat{p}_i - c_i\|_2$ (where $c_i$ is the target visible centroid) for fine-grained diagnostic ranking.

- **Applicable Conditions**: GUI-style click grounding (aligned with ScreenSpot / OS-Atlas protocols) on clearly visible targets.
- **Limitations**: A box-based hit test can count clicks that land on a background corner inside the axis-aligned bounding box of a concave 3D mesh (e.g., an archway). For non-convex props, tight visible-point hulls or raycast-hit checks are strictly tighter; our capture pipeline records visible sample points alongside bboxes to minimize corner false positives.

---

### 4. Navigation Success Rate (SR)

Across $E$ closed-loop multi-step navigation episodes, let $S_e \in \{0, 1\}$ indicate whether the agent reached the target waypoint/node and issued `stop` (or arrived within the goal tolerance radius) before exceeding the step budget $T_{\max}$:

$$\text{SR} = \frac{1}{E} \sum_{e=1}^{E} S_e$$

- **Applicable Conditions**: Multi-step interactive navigation episodes (`multistep_navigation`) over a deterministic store navigation graph.
- **Limitations**: Ignores path efficiency — an agent wandering randomly for 11 steps before stumbling onto the goal receives the same $S_e = 1$ as a direct 3-step trajectory. Always pair with **SPL** and **Repeated Action Rate**.

---

### 5. SPL (Success weighted by Path Length)

Following Anderson et al., *On Evaluation of Embodied Navigation Agents* ([arXiv:1807.06757](https://arxiv.org/abs/1807.06757)):

$$\text{SPL} = \frac{1}{E} \sum_{e=1}^{E} S_e \cdot \frac{\ell_e}{\max(p_e, \ell_e)}$$

where:
- $S_e \in \{0, 1\}$ is binary episode success,
- $\ell_e > 0$ is the shortest geodesic/graph path distance from start node to goal node (in meters, or discrete edge cost when geodesic distance is unavailable),
- $p_e$ is the actual path distance traversed by the agent during episode $e$.

- **Applicable Conditions**: Closed-loop navigation episodes with a well-defined shortest path $\ell_e > 0$.
- **Limitations**: Gives zero partial credit for near-misses ($S_e = 0 \Rightarrow \text{SPL}_e = 0$); in-place rotations (`turn_left` / `turn_right`) add zero translational distance to $p_e$ unless weighted by step/turn cost — therefore we pair SPL with **Average Steps** and **Repeated Action Rate**.

---

### 6. Average Steps

$$\text{AvgSteps}_{\text{all}} = \frac{1}{E} \sum_{e=1}^{E} T_e, \qquad \text{AvgSteps}_{\text{succ}} = \frac{\sum_{e=1}^{E} S_e T_e}{\max\!\left(1, \sum_{e=1}^{E} S_e\right)}$$

- **Applicable Conditions**: Closed-loop episodes bounded by $T_{\max}$.
- **Limitations**: $\text{AvgSteps}_{\text{all}}$ can look deceptively low if an agent fails immediately by issuing `stop` on step 1! Always interpret alongside $\text{SR}$ and $\text{AvgSteps}_{\text{succ}}$.

---

### 7. Repeated Action Rate (RAR)

Measures pathological agent loops during closed-loop navigation. For an episode with state-action trajectory $\{(s_t, a_t)\}_{t=1}^{T_e}$ (where $s_t$ is the discrete `(node_id, heading_bucket)` state):

$$\text{loop\_flag}_t = \mathbb{I}\!\left[(s_t, a_t) = (s_{t-1}, a_{t-1}) \;\vee\; (t \ge 3 \wedge a_t = a_{t-2} \wedge a_{t-1} = \text{inverse}(a_t) \wedge s_t = s_{t-2}) \;\vee\; s_t \in \{s_1, \dots, s_{t-1}\}\right]$$

$$\text{RAR} = \frac{\sum_{e=1}^{E} \sum_{t=2}^{T_e} \text{loop\_flag}_{e,t}}{\max\!\left(1, \sum_{e=1}^{E} \max(0, T_e - 1)\right)}$$

- **Applicable Conditions**: Multi-step episodes with $T_e \ge 2$ and observable discrete state transitions.
- **Limitations**: Legitimate backtracking out of a dead-end corridor can temporarily revisit a prior state; in our store waypoint graphs (which are monotonic entry-to-pickup paths), revisiting states or oscillating `turn_left <-> turn_right` directly signals planning failure.

---

### 8. Time to First Token (TTFT)

$$\text{TTFT}_i = t_{\text{first\_delta}, i} - t_{\text{request\_sent}, i} \quad (\text{ms})$$

Reported as mean, p50, and p95 across streaming requests.

- **Applicable Conditions**: Live API providers invoked with `stream=True` (SSE chunk arrival timestamp minus HTTP send timestamp).
- **Limitations**: Unavailable (`null`) for non-streaming HTTP calls and meaningless for deterministic offline mocks (which explicitly mark latency fields as simulated / zero-network). Influenced by image upload bandwidth, prompt caching, and server queue congestion in addition to model prefill speed.

---

### 9. Total Inference Latency

$$L_i = t_{\text{response\_complete}, i} - t_{\text{request\_sent}, i} \quad (\text{ms})$$

Reported as mean, p50, and p95.

- **Applicable Conditions**: All requests (both streaming and non-streaming).
- **Limitations**: Network RTT, provider rate-limit backoff, and verbose chain-of-thought output tokens all inflate total latency; compare alongside `completion_tokens` to separate decode length from throughput.

---

### 10. Token Usage & Estimated Cost

$$\text{TotalTokens} = \sum_{i=1}^{N} \left(\text{prompt\_tokens}_i + \text{completion\_tokens}_i\right), \qquad \widehat{\text{Cost}} = \frac{\sum \text{prompt\_tokens}_i}{10^6} c_{\text{in}} + \frac{\sum \text{completion\_tokens}_i}{10^6} c_{\text{out}}$$

- **Applicable Conditions**: Providers returning standard `usage` fields (or fallback character-based token estimate when an endpoint omits `usage`, explicitly flagged `usage_estimated: true`).
- **Limitations**: Multimodal vision token billing varies across vendors (tile-based vs patch-based tokenization for OpenAI, GLM-4V, MiniMax, and Qwen-VL); cost estimates depend on user-supplied pricing config and should be cross-checked against vendor billing statements.

---

## Paired LOD Robustness Metrics (`lod_robustness`)

For identical camera views and targets rendered at `high`, `mid`, and `low` LODs:

$$\Delta_{\text{LOD}}(\text{metric}) = \text{metric}_{\text{LOW}} - \text{metric}_{\text{HIGH}}, \qquad \text{Retention}_{\text{LOW/HIGH}} = \frac{\text{metric}_{\text{LOW}}}{\max(\epsilon, \text{metric}_{\text{HIGH}})}$$

This directly measures whether a model remains reliable when SpatialForge's adaptive LOD compresses geometry and textures by 73%–89% for weak-signal underground corridors.
