# Global Promotion Playbook (X / Reddit / Hacker News)

International developer communities (`r/threejs`, `r/LocalLLaMA`, `r/Kotlin`, `Show HN`) respond best to **concrete engineering trade-offs, verified benchmarks, zero-install live WebGL2 links, and concise media demos**—avoid hype adjectives.

- **Live 3D Demo**: `https://yangling-happy.github.io/SpatialForge/`
- **GitHub Repository**: `https://github.com/yangling-happy/SpatialForge`
- **Recommended media attachment**: [`docs/media/real-video-3d-buildings.gif`](../media/real-video-3d-buildings.gif) or [`docs/media/real_cases/real-to-3d-architecture.png`](../media/real_cases/real-to-3d-architecture.png)

---

## 1. X (Twitter) 5-Tweet Thread Template

**Tweet 1 (Hook + Live Demo + GIF)**
> I open-sourced **SpatialForge**: an engine that turns handheld street-food & mall walkthrough clips into 220 KB offline 3D store maps for last-100m navigation & open-kitchen inspection.
>
> Live 3D demo (WebGL2, no install): https://yangling-happy.github.io/SpatialForge/
> Repo (MIT): https://github.com/yangling-happy/SpatialForge
>
> [Attach: `docs/media/real-video-3d-buildings.gif`]

**Tweet 2 (What broke & the hybrid architecture)**
> Raw monocular depth unprojection failed badly on edited UGC videos—jump cuts, moving pedestrians, and burned-in subtitles created floating artifacts and back-face holes.
>
> Instead of naive depth meshes, the pipeline separates semantics from hero geometry:
> 1. Shot split + Laplacian blur filtering + automatic OpenCV face blurring
> 2. `Qwen2.5-VL-7B` extracts signage, routes, and kitchen hygiene anchors
> 3. `Hunyuan3D-2` generates 10 2K-UV hero props on Colab A100
> 4. Watertight PBR architecture assembly + AABB collision solver (`0` overlaps)
>
> [Attach: `docs/media/real_cases/real-to-3d-architecture.png`]

**Tweet 3 (Numbers & weak-signal compression)**
> Built for basement malls where cellular signal drops:
> - 3-tier Draco/WebP LOD shrinks real buildings down to **220–615 KB** (-73.3% to -81.0% on real scenes, up to -88.9% on commercial interiors)
> - 40–124 ms WebGL2 load, 60–120 FPS with restrained AgX bloom & ambient particles
> - 210 verified `.glb` assets across 6 scenes with SHA-256 checksums

**Tweet 4 (Cross-platform KMP + 6.6MB Go Gateway)**
> Shared spatial core in Kotlin Multiplatform (`BVH`, `Octree`, 6-plane `FrustumCulling`, `AdaptiveLodPolicy`, MVI store) powers Web, Android (Compose + Filament), iOS (SwiftUI + RealityKit), and Tauri v2.
>
> Served by a standalone **6.6 MB Go edge gateway** with token-bucket rate limiting, unbuffered SSE proxying, and automatic offline fallback when Colab GPUs are asleep ($0 idle cost).

**Tweet 5 (Attribution & call for feedback)**
> Reference walkthroughs in the showcase use public Bilibili clips (`BV1Vkk9zaEwy`, `BV1F6kDzTE9n`, `BV1tqCMzwE81`) and `HumynLabs/Street-videos` strictly for non-commercial R&D, with automated face blurring applied. Takedown requests anytime via GitHub Issues or `yamber0302@qq.com`.
>
> Try clicking any masked real frame in the left inspector to fly the 3D camera straight to that architectural zone. Feedback & PRs welcome!

---

## 2. Reddit Posts by Subreddit

### A. `r/threejs`
- **Title**: `Showoff Saturday: I built a WebGL2 interactive 3D store-map showcase (220 KB Draco/WebP LOD, AgX tone mapping, click-real-frame camera fly-to)`
- **Body**: Highlight Three.js WebGL2 choices (`AgXToneMapping`, `UnrealBloomPass` threshold `0.94` to avoid signage bloom washout, `PMREMGenerator` CC0 HDRIs, panel-margin-aware screen-projected overlay pins, `LruBufferCache` for instant LOD switching, EN/ZH/JA i18n, and mobile viewport switcher). Include `real-video-3d-buildings.gif`, live Pages URL, repo link, and third-party attribution line.

### B. `r/LocalLLaMA`
- **Title**: `Using Qwen2.5-VL + Hunyuan3D-2 + Physics-Reward DPO on a single Colab Pro+ GPU to turn edited walkthrough videos into zero-collision 3D store maps`
- **Body**: Focus on `VramBudgetManager` exclusive residency (preventing OOM across `Qwen2.5-VL-7B`, `Spatial-LLM QLoRA`, and `Hunyuan3D-2`), why VLM semantic extraction + generative props beat depth unprojection on discontinuous video, deterministic AABB/support-grounding reward scoring (`407 -> 0` collisions across 60 trials) for `trl.DPOTrainer`, and offline Go fallback (`$0` API cost). Include repo & attribution note.

### C. `r/Kotlin`
- **Title**: `Sharing BVH raycasting, Octree indexing, 6-plane Frustum Culling, and Adaptive LOD across Android, iOS, WebGL2, and Tauri via Kotlin Multiplatform`
- **Body**: Highlight keeping rendering engines native (`Three.js` WebGL2, Android Filament, iOS RealityKit) while consolidating 3D math, `BvhSpatialIndex`, `OctreeIndex`, `Frustum`, `SceneCommandStack` (Undo/Redo), and `AdaptiveLodPolicy` inside `shared/commonMain` compiled with `allWarningsAsErrors=true`. Include repo link & live web demo.

---

## 3. Hacker News (`Show HN`)

- **Title**: `Show HN: SpatialForge – Turn walkthrough videos into 220KB offline 3D store maps`
- **URL**: `https://github.com/yangling-happy/SpatialForge` (or link Pages directly with repo in first comment; linking the live WebGL2 demo or GitHub README with prominent demo works well—keep title under 80 chars).
- **First Comment Template**:
```text
Hi HN! I built SpatialForge to tackle two specific problems: delivery riders losing GPS in basement malls/dense alleys during the last 100 meters, and consumers inspecting open-kitchen hygiene in 3D before ordering.

Live zero-install WebGL2 demo: https://yangling-happy.github.io/SpatialForge/

A few engineering notes from building it:
1. Why not plain depth projection or pure NeRF/3DGS? Edited store-tour clips have jump cuts, moving crowds, and burned-in subtitles. Monocular depth projection left flying-pixel tears and missing back-faces. So the pipeline splits shots, blurs faces (15–163 per clip), uses Qwen2.5-VL-7B for structured landmarks/routes, runs Hunyuan3D-2 on Colab A100 for 10 2K-UV hero props, and snaps everything into watertight PBR buildings with deterministic AABB collision solving (0 collisions across 210 verified .glb assets).
2. Bandwidth budget: Basement B1 signals break large scenes. Our 3-tier Draco/WebP LOD pyramid shrinks real-scene LOW builds down to 220–615 KB (-73% to -81%, and up to -88.9% on commercial interiors), loading in 40–124 ms at 60–120 FPS.
3. Architecture: Spatial indexes (BVH, Octree, 6-plane Frustum culling), adaptive LOD policy, and MVI state sit in Kotlin Multiplatform (`shared/`). Live GPU bursts run on Colab notebooks, fronted by a 6.6 MB standalone Go edge gateway with rate limiting, unbuffered SSE proxying, and automatic offline fallback (`$0` idle GPU cost).

Third-party reference clips (Bilibili `BV1Vkk9zaEwy`, `BV1F6kDzTE9n`, `BV1tqCMzwE81` and `HumynLabs/Street-videos`) are used purely for non-commercial open-source R&D with face-blurring enabled and documented takedown contacts (`yamber0302@qq.com` / GitHub Issues). Curious to hear your feedback!
```
