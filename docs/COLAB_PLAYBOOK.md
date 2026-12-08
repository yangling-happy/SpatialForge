# SpatialForge Colab Pro+ A100 Playbook (Offline Store 3D Map Factory)

This playbook documents how **SpatialForge** turns a single **Google Colab Pro+ subscription (1,000 Compute Units · A100 40GB / L4 24GB · Background Execution)** into a **$0 extra API cost** factory for onboarding real offline retail & F&B stores into 3D maps (Last-100m Rider Navigation + Transparent Open-Kitchen Inspection).

---

## 1. End-to-End Store Digitization Pipeline (`VramBudgetManager`)

Running `Qwen2.5-VL` + `Spatial-LLM` + `Hunyuan3D-2` simultaneously would exceed 40 GB VRAM. SpatialForge enforces **exclusive model residency** via `cloud/spatial_forge/vram_manager.py`:

| Stage | Active Open-Source Model / Tool | Peak VRAM | Engineering Optimization |
| :--- | :--- | :---: | :--- |
| Stage 0 · Smartphone Video Ingest | `spatial_forge/video_ingest.py` (`ffmpeg` + NumPy Laplacian) | CPU (~0.8 GB RAM) | Rejects motion-blurred walking frames + applies face/plate privacy blur |
| Stage 1 · Store 3DGS Reconstruction | `COLMAP` + Nerfstudio `splatfacto` | ~16.2 GB | 15,000-step A100 training (~6–8 min per store), Drive checkpointed |
| Stage 2 · POI & Open-Kitchen VLM Audit | `Qwen2.5-VL-7B-Instruct` (4-bit `bfloat16`) | ~7.4 GB | Extracts pickup window code, hygiene grade (`A`), and audit pin summaries |
| Stage 3 · Spatial-LLM & Collision Solver | `Qwen2.5-3B-Instruct` (Unsloth QLoRA `r=32` + DPO) | ~3.2 GB | Unloaded after multi-tier AABB solver guarantees 0 overlapping fixtures |
| Stage 4 · 3D Asset & 3-Tier LOD Baker | `tencent/Hunyuan3D-2` + `@gltf-transform` (Meshopt + Draco + WebP) | ~18.5 GB → CPU | Produces `HIGH` (consumer audit) + `MID` (-71%) + `LOW` (-88.9% rider B1 cellular) |

---

## 2. Compute Unit Economics (1,000 Colab Pro+ Units = 150+ Onboarded Stores)

| Workflow | Notebook | Recommended GPU | Wall Time | Est. Compute Units | Output Artifact |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Smartphone Video → 3DGS Store Scan** | `colab/04_3dgs_hybrid_fusion.ipynb` | A100 (40GB) | ~8–10 min | ~2.0 units / store | Curated privacy-masked keyframes + `.ply` 3DGS store map |
| **VLM Hygiene Audit + 3-Tier LOD Bake** | `colab/02_neural_3d_lod_pipeline.ipynb` | A100 (40GB) | ~15–20 min | ~3.5 units / store | `scene.json` + `KitchenAuditItem` + High/Mid/Low `.glb` |
| **Store Spatial-LLM QLoRA + DPO + GGUF** | `colab/01_finetune_spatial_llm.ipynb` | A100 (40GB) | ~25 min (one-time) | ~4.5 units | LoRA adapter + `Q4_K_M` GGUF edge model + eval JSON |
| **Live Worker + Go Gateway Registration** | `colab/03_realtime_gpu_worker.ipynb` | L4 (24GB) or A100 | On-demand | ~2–5 units / hr | Live `https://*.trycloudflare.com` SSE API registered to Go Gateway |

> **Cost Advantage**: Instead of spending $500+/mo on proprietary 3D/VLM APIs or paying idle GPU servers during off-peak hours, a merchant or platform scans a store once on Colab A100 (~5.5 compute units) and publishes immutable 3-tier `.glb` + `scene.json` packages to the **Go Edge Gateway** (`gateway-go/`) to serve tens of thousands of lunch-peak riders at ~0 compute cost.

---

## 3. Lunch-Peak Go Edge Gateway Pairing

1. Start the standalone Go Edge Gateway locally or on a tiny $5/mo VPS:
   ```bash
   ./dist/spatialforge-gateway --addr :8080 --docs ./docs --rps 120 --burst 240
   ```
2. When onboarding a new store or demonstrating live generation, set `GO_GATEWAY_URL=https://your-gateway` in `colab/03_realtime_gpu_worker.ipynb` — the Colab worker automatically calls `POST /internal/workers/register`.
3. When the Colab notebook shuts down to save compute units, the Go gateway's circuit breaker transparently falls back to pre-baked store manifests (`X-SpatialForge-Source: offline-fallback`) so riders and consumers experience **zero downtime**.
