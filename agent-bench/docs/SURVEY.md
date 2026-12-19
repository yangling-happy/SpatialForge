# Related Work & Technical Survey: Multimodal Spatial Reasoning, Embodied AI, and GUI Agent Benchmarks

> **Scope Notice**: This survey grounds the design of **SpatialForge Agent Bench** in primary peer-reviewed literature and open-source benchmark repositories. All quantitative claims about external benchmarks refer strictly to published definitions; SpatialForge Agent Bench never extrapolates synthetic or abstracted 3D store benchmark scores to real-world generalization.

---

## 1. Landscape Overview

Evaluating multimodal Vision-Language Models (VLMs) as interactive spatial and GUI agents sits at the intersection of **three traditionally separate research tracks**:

1. **OS / Web / Mobile GUI Agent Benchmarks** (AndroidWorld, OSWorld, WebArena, VisualWebArena, ScreenSpot / SeeClick, Mind2Web, OS-Atlas, UI-TARS, ShowUI) — test action execution and 2D screen grounding on real or containerized apps, but operate on flat 2D UI layouts without 3D camera geometry, viewpoint shifts, or physical occlusion.
2. **Embodied AI Simulators** (AI Habitat 1.0/2.0/3.0, Gibson, Matterport3D, AI2-THOR) — provide physically grounded 3D navigation and standardized metrics such as SPL, but require heavy C++/OpenGL/Vulkan simulator stacks, large private/gated scan datasets, and do not evaluate GUI-style screen-space click grounding or adaptive mesh/texture LOD degradation.
3. **Multimodal Spatial Reasoning Benchmarks** (SpatialVLM, VSI-Bench, BLINK, CV-Bench, MindCube) — reveal severe weaknesses in VLMs' 3D metric, relational, and multi-view reasoning, yet are predominantly **static open-loop VQA datasets** without closed-loop action feedback, trajectory loop detection, or programmatic camera/LOD control.

---

## 2. Detailed Benchmark & Literature Review

### 2.1 Mobile, Desktop, and Web GUI Agent Benchmarks

| Benchmark / System | Primary Reference | Environment & Modality | Ground Truth & Scoring | Strengths | Limitations Relative to 3D Spatial Agents |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **AndroidWorld** | Rawles et al., *AndroidWorld: A Dynamic Benchmarking Environment for Autonomous Agents* ([arXiv:2405.14573](https://arxiv.org/abs/2405.14573), [google-research/android_world](https://github.com/google-research/android_world)) | Live Android emulator, 116 programmatic tasks across 20 real apps | Programmatic OS/app state verification | Parameterized dynamic tasks prevent static memorization; realistic mobile UI execution | Heavy Android AVD runtime; strictly 2D app UIs, no 3D camera geometry or spatial navigation |
| **OSWorld** | Xie et al., *OSWorld: Benchmarking Multimodal Agents for Open-Ended Tasks in Real Computer Environments* ([arXiv:2404.07972](https://arxiv.org/abs/2404.07972), [xlang-ai/OSWorld](https://github.com/xlang-ai/OSWorld)) | Real Ubuntu/Windows/macOS VM environments, 369+ open-ended tasks | Execution-based VM state scripts | Full desktop realism across arbitrary real software (browser, IDE, Office, terminal) | Expensive VM orchestration; non-trivial flakiness across OS updates; no 3D spatial grounding |
| **WebArena** | Zhou et al., *WebArena: A Realistic Web Environment for Building Autonomous Agents* ([arXiv:2307.13854](https://arxiv.org/abs/2307.13854), [web-arena-x/webarena](https://github.com/web-arena-x/webarena)) | Self-hosted Docker web apps (e-commerce, forum, GitLab, map, CMS) | Functional correctness via DOM/DB/URL checks | Reproducible self-hosted web sandbox; realistic multi-step web workflows | Primarily DOM/accessibility-tree driven; limited visual spatial perception |
| **VisualWebArena** | Koh et al., *VisualWebArena: Evaluating Multimodal Agents on Realistic Visual Web Tasks* ([arXiv:2401.13649](https://arxiv.org/abs/2401.13649), [web-arena-x/visualwebarena](https://github.com/web-arena-x/visualwebarena)) | Multimodal extension of WebArena (910 visual web tasks) | Programmatic visual & state evaluators | Forces visual perception (image-grounded shopping, classifieds, Reddit) | Still 2D webpage layout; lacks 3D viewpoint consistency, depth occlusion, and metric navigation |
| **Mind2Web** | Deng et al., *Mind2Web: Towards a Generalist Agent for the Web* ([arXiv:2306.06070](https://arxiv.org/abs/2306.06070)) | 2,000+ open-ended tasks across 137 real websites | Element accuracy, operation F1, step/task SR | Broad real-world website diversity | Offline trace replay (non-interactive live environment in base split); 2D HTML elements |
| **ScreenSpot / SeeClick / ScreenSpot-Pro** | Cheng et al., *SeeClick: Harnessing GUI Grounding for Advanced Visual GUI Agents* ([arXiv:2401.10935](https://arxiv.org/abs/2401.10935)); Li et al., *ScreenSpot-Pro* (ICLR) | Cross-platform screenshots (mobile, desktop, web, high-res pro CAD/IDEs) | Click-point inside GT bbox & IoU | Pure visual grounding without accessibility trees; clean coordinate benchmark | Single-turn static screenshots; no 3D camera geometry, occlusion reasoning, or closed-loop action trace |
| **OS-Atlas / UI-TARS / ShowUI** | Wu et al., *OS-Atlas* (foundation GUI action model); *UI-TARS*; *ShowUI* | Vision-native GUI action/grounding foundation models | Click accuracy, bbox IoU, downstream OSWorld/AndroidWorld SR | Demonstrates strong 2D pixel-to-action transfer when trained on large grounding corpora | Training/evaluation remains focused on 2D UI widgets rather than 3D camera-projected world objects |

### 2.2 Embodied AI Simulators & Navigation Evaluation

| Framework / Paper | Primary Reference | Core Contribution | Strengths | Limitations Relative to Lightweight Web VLM Bench |
| :--- | :--- | :--- | :--- | :--- |
| **Embodied Navigation Protocol (SPL)** | Anderson et al., *On Evaluation of Embodied Navigation Agents* ([arXiv:1807.06757](https://arxiv.org/abs/1807.06757)) | Standardized PointNav / ObjectNav definitions and **SPL** (Success weighted by Path Length) | Mathematically principled trade-off between task completion and path optimality | Does not capture loop/oscillation pathology explicitly or VLM latency/token economics |
| **AI Habitat / Habitat 3.0** | Puig et al., *Habitat 3.0: A Co-Habitat for Humans, Avatars and Robots* ([arXiv:2310.13724](https://arxiv.org/abs/2310.13724)) | High-speed 3D indoor simulator with deformable human avatars and social navigation/rearrangement | Photorealistic indoor scans, physics simulation, 1,000+ FPS headless RL | Requires C++/EGL/Vulkan builds and multi-GB gated 3D scan downloads; difficult to inspect interactively in a browser or run in lightweight CI |

### 2.3 Multimodal Spatial Reasoning Benchmarks

| Benchmark / Paper | Primary Reference | Focus | Key Findings from Literature | Limitations |
| :--- | :--- | :--- | :--- | :--- |
| **SpatialVLM** | Chen et al., *SpatialVLM: Endowing Vision-Language Models with Spatial Reasoning Capabilities* ([arXiv:2401.12168](https://arxiv.org/abs/2401.12168)) | Metric 3D spatial VQA (distances, relative left/right/above/behind) synthesized from 3D lifting | Off-the-shelf VLMs struggle severely with quantitative 3D geometry without spatial data | Static image QA; relies on noisy monocular depth/metric lifting rather than exact known 3D scene meshes |
| **BLINK** | Fu et al., *BLINK: Multimodal Large Language Models Can See but Not Perceive* ([arXiv:2404.12390](https://arxiv.org/abs/2404.12390)) | 14 classic CV tasks reformulated as VQA (relative depth, multi-view correspondence, spatial relations, visual similarity) | Frontier VLMs often score close to chance on perceptual tasks humans solve in milliseconds | Open-loop multiple-choice QA; no controllable camera viewpoints or agent loop |
| **VSI-Bench** | Yang et al., *Thinking in Space: How Multimodal Large Language Models See, Remember, and Recall Spaces* ([arXiv:2412.14171](https://arxiv.org/abs/2412.14171)) | 5,000+ QA pairs over real indoor RGB videos (ScanNet/ARKitScenes) testing cognitive maps & spatial memory | VLMs struggle to form consistent allocentric cognitive maps across video frames | Fixed pre-recorded videos; cannot actively move camera, test interactive navigation, or vary geometry/texture LOD |
| **CV-Bench & MindCube** | Tong et al. (*Cambrian-1 / CV-Bench*); Yin et al. (*MindCube*) | 2D/3D spatial relations, mental rotation, and multi-view mental modeling | Highlights sharp degradation when perspective changes across viewpoints | Static question sets; no GUI click grounding or closed-loop action evaluation |

---

## 3. Research Gaps & Unique Value of SpatialForge Agent Bench

By reusing SpatialForge's existing 3D store assets (`docs/scenes/*`, 6 scenes, 210 Draco/WebP `.glb` binaries across HIGH/MID/LOW LODs, exact semantic manifests, and real rider waypoint graphs), **SpatialForge Agent Bench** fills a distinct niche across the three tracks above:

1. **Exact 3D-to-2D Ground Truth Without Noisy Monocular Lifting**
   - Unlike VQA benchmarks built by lifting 2D photos with noisy depth estimators, SpatialForge owns the exact Three.js scene graph, camera intrinsics/extrinsics, mesh triangles, and semantic tags.
   - 2D bounding boxes, click targets, camera-frame left/right & front/back relations, and occlusion visibility ratios are derived directly from **3D raycasting and exact perspective projection** — eliminating label noise from hidden, truncated, or tiny objects.
2. **Bridging 3D Spatial Understanding and GUI Click Grounding**
   - Modern multimodal agents (e.g., on-device delivery assistants, 3D map UIs, AR overlays) must simultaneously understand **3D spatial relationships** (left/right, nearer/farther, multi-view identity), **2D screen coordinates** (clicking a visible landmark or pickup counter), and **multi-step navigation** (following waypoints without looping).
   - SpatialForge Agent Bench unifies all 8 task families under one versioned dataset (`v1.0.0`) and one scoring harness.
3. **First-Class Adaptive LOD Robustness Dimension**
   - Real edge applications (underground malls, weak cellular networks) serve compressed 3D assets (e.g., SpatialForge's LOW tier cuts payload by 73.3%–88.9%, down to 220 KB).
   - Existing benchmarks rarely measure how VLM localization, click grounding, and spatial reasoning degrade across **paired HIGH / MID / LOW mesh & texture LODs** under identical camera poses.
4. **Browser-Native, Zero-Secret, Fully Reproducible Engineering Stack**
   - No multi-GB Docker images, Android AVDs, or gated C++ simulators needed to inspect results or verify pipelines.
   - Runs an end-to-end deterministic offline demo with zero API keys, enforces strict anti-leakage (opaque SHA-256 image names, stripped metadata, prompt auditing), gates live API calls behind explicit opt-in & token/cost budgets, and ships a live synchronized Three.js visual workbench on GitHub Pages.

---

## 4. Explicit Limitations & Non-Goals (Scientific Honesty)

To avoid overclaiming, **SpatialForge Agent Bench** enforces the following scope boundaries:

- **Abstracted / Reconstructed Store Domain ≠ Open-World Photorealism**: The 6 scenes comprise 3 abstracted real-video 3D buildings (`real_sz_baozi`, `real_sh_mall`, `real_bj_hutong`) and 3 structured synthetic store interiors (`mall_b1_coffee`, `office_bistro_kitchen`, `corner_craft_bakery`). Strong performance on this benchmark **cannot** be extrapolated directly to unrestricted real-world camera footage with dynamic crowds, weather, motion blur, or arbitrary unseen architecture.
- **Discrete Waypoint Graph Navigation vs Continuous Physics**: Multi-step navigation operates over a deterministic discrete waypoint-and-heading graph derived from each store's navigation route. It cleanly isolates visual-spatial decision making and loop pathology, but does not replace continuous rigid-body robotic control (as in Habitat / Isaac Sim).
- **Simulated Baselines vs Live Model Results**: Any result generated by built-in offline providers (`mock_oracle_noisy`, `mock_center_bias`, `mock_loop_prone`) is explicitly labeled `is_simulated: true`. They exist solely to validate the harness, verify metric sensitivity, and power the zero-key interactive demo — **never** to represent real VLM capabilities.
