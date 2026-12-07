# SpatialForge Colab Pro+ A100 Playbook

This guide explains how to get the maximum engineering and visual ROI from **Google Colab Pro+ (1,000 Compute Units · A100 40GB / L4 24GB · Background Execution)** with **$0 extra API cost**.

---

## 1. VRAM Residency Strategy (`VramBudgetManager`)

Running `Spatial-LLM` + `FLUX.1-schnell` + `Hunyuan3D-2` simultaneously would exceed 40 GB VRAM. SpatialForge enforces **exclusive model residency** via `cloud/spatial_forge/vram_manager.py`:

| Pipeline Stage | Active Open-Source Model | Peak VRAM (Est.) | Optimization |
| :--- | :--- | :---: | :--- |
| Stage 1 · Layout Planning | `Qwen2.5-3B-Instruct` (4-bit + QLoRA `r=32`) | ~3.2 GB | Unloaded to CPU + `empty_cache()` after JSON validation |
| Stage 2 · Concept Art | `FLUX.1-schnell` (4 steps, 768×768) | ~14.8 GB | `enable_model_cpu_offload()` + `bfloat16` |
| Stage 3 · 3D Mesh + PBR | `tencent/Hunyuan3D-2` (DiT + Paint) | ~18.5 GB | Per-object Drive checkpointing (resumable on disconnect) |
| Stage 4 · Multi-LOD Bake | `fast-simplification` (QEM) + `gltf-transform draco` | CPU (~1.2 GB RAM) | Parallel High/Mid/Low `.glb` + Chamfer fidelity check |

---

## 2. Recommended Compute Unit Allocation (Out of 1,000 Units)

| Workflow | Notebook | Recommended GPU | Runtime | Est. Compute Units | Output Artifact |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **QLoRA Fine-Tuning + GGUF** | `colab/01_finetune_spatial_llm.ipynb` | A100 (40GB) | ~25 min | ~3–5 units | LoRA adapter + `Q4_K_M` GGUF + eval JSON |
| **Neural 3D Batch Baking** | `colab/02_neural_3d_lod_pipeline.ipynb` | A100 (40GB) | ~35 min | ~5–8 units | Photorealistic PBR `.glb` (High/Mid/Low) |
| **Live Client Pairing Demo** | `colab/03_realtime_gpu_worker.ipynb` | L4 (24GB) or A100 | On-demand | ~2–5 units/hr | Live `https://*.trycloudflare.com` SSE API |
| **3DGS Room Scan** | `colab/04_3dgs_hybrid_fusion.ipynb` | A100 (40GB) | ~12 min | ~2 units | Real-world `.ply` / `.splat` scene |

> **Tip**: Always debug code changes on a **CPU / T4** runtime first, then switch to **A100** only when running training or neural baking. Enable **Tools → Background Execution** in Colab Pro+ so long batch baking continues even if you close your browser tab.

---

## 3. Upgrading Pre-Baked GitHub Pages Scenes with Neural Hunyuan3D-2 Models

1. Run `colab/02_neural_3d_lod_pipeline.ipynb` on A100 — it saves `scene.json` + `*_high.glb`, `*_mid.glb`, `*_low.glb` into `/MyDrive/SpatialForge/baked_scenes/<scene_id>/`.
2. Download or sync those folders into `docs/scenes/<scene_id>/` in this repository.
3. Commit with `perf(scenes): upgrade showcase scenes with A100 Hunyuan3D-2 PBR models` and push — your **GitHub Pages**, **Tauri PC**, **Android Filament**, and **iOS RealityKit** clients automatically render the upgraded neural PBR assets with zero code changes!
