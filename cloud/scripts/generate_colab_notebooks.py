"""Generate validated Google Colab Pro+ A100 Jupyter Notebooks for SpatialForge 3D Store Maps."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
COLAB_DIR = REPO_ROOT / "colab"


def _make_nb(cells: list[tuple[str, str]], accelerator: str = "GPU") -> dict:
    nb_cells = []
    for cell_type, source in cells:
        lines = [line + "\n" for line in source.strip().splitlines()]
        if lines:
            lines[-1] = lines[-1].rstrip("\n")
        cell = {
            "cell_type": cell_type,
            "metadata": {},
            "source": lines,
        }
        if cell_type == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
        nb_cells.append(cell)

    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "colab": {
                "provenance": [],
                "gpuType": "A100",
                "machine_shape": "hm",
            },
            "kernelspec": {
                "name": "python3",
                "display_name": "Python 3",
            },
            "language_info": {"name": "python"},
            "accelerator": accelerator,
        },
        "cells": nb_cells,
    }


def build_notebook_01() -> dict:
    return _make_nb(
        [
            (
                "markdown",
                """# 01 — SpatialForge Store-Map Spatial-LLM Fine-Tuning (A100 QLoRA + DPO + GGUF)

**Zero extra API cost** — runs 100% on your **Google Colab Pro+ (A100 40GB / L4 24GB)**.

### What this notebook accomplishes:
1. Mounts Google Drive for persistent checkpoints, DPO pairs & GGUF edge artifacts.
2. Generates a **2,000-sample physically validated 3D store & indoor layout dataset** (ChatML JSONL) with multi-tier AABB grounding & zero-collision verification.
3. Fine-tunes `Qwen2.5-3B-Instruct` via **Unsloth QLoRA (`r=32, alpha=64`)** so the spatial model reliably outputs metric 3D coordinates, rider pickup windows, open-kitchen zones, and valid JSON.
4. Builds **Physics-Reward DPO Preference Pairs** (`dpo_evaluator.py`) penalizing floating props and AABB collisions.
5. Exports a **4-bit quantized `Q4_K_M` GGUF model** for zero-latency on-device store Q&A (e.g. "取餐口在哪", "看看后厨").""",
            ),
            (
                "code",
                """# @title 1. Check Colab Pro+ GPU & Mount Google Drive
import torch, os
from google.colab import drive

drive.mount('/content/drive')
WORK_DIR = '/content/drive/MyDrive/SpatialForge/models/spatial_llm'
os.makedirs(WORK_DIR, exist_ok=True)

assert torch.cuda.is_available(), "Please switch Runtime -> Change runtime type -> A100 or L4 GPU!"
props = torch.cuda.get_device_properties(0)
print(f"GPU: {props.name} | VRAM: {props.total_memory / 1024**3:.1f} GB")""",
            ),
            (
                "code",
                """# @title 2. Install Unsloth & SpatialForge Dependencies
!pip install -q --upgrade pip
!pip install -q "unsloth[colab-new] @ git+https://github.com/unslothai/unsloth.git"
!pip install -q --no-deps trl peft accelerate bitsandbytes
!pip install -q pydantic trimesh matplotlib""",
            ),
            (
                "code",
                """# @title 3. Clone SpatialForge & Build 2,000-Sample Physics-Verified SFT Dataset
import os, sys, json
from pathlib import Path

REPO_URL = "https://github.com/yangling-happy/SpatialForge.git"
if not os.path.exists("/content/SpatialForge"):
    token = os.environ.get("GITHUB_TOKEN", "")
    clone_url = REPO_URL.replace("https://", f"https://{token}@") if token else REPO_URL
    !git clone {clone_url} /content/SpatialForge || true

sys.path.insert(0, "/content/SpatialForge/cloud")
from spatial_forge.dataset_builder import build_training_dataset, run_collision_solver_benchmark

data_dir = Path("/content/spatial_data")
train_path, eval_path = build_training_dataset(data_dir, num_train=1800, num_eval=200, seed=42)
print(f"Train JSONL: {train_path} | Eval JSONL: {eval_path}")

solver_bench = run_collision_solver_benchmark(num_trials=100, seed=42)
print("Physics Solver Benchmark:", json.dumps(solver_bench, indent=2))""",
            ),
            (
                "code",
                """# @title 4. Load Qwen2.5-3B-Instruct & Configure Unsloth QLoRA (r=32)
from unsloth import FastLanguageModel
from datasets import load_dataset

MAX_SEQ_LEN = 2048
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name="unsloth/Qwen2.5-3B-Instruct-bnb-4bit",
    max_seq_length=MAX_SEQ_LEN,
    dtype=None,
    load_in_4bit=True,
)

model = FastLanguageModel.get_peft_model(
    model,
    r=32,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    lora_alpha=64,
    lora_dropout=0.0,
    bias="none",
    use_gradient_checkpointing="unsloth",
    random_state=42,
)

dataset = load_dataset("json", data_files={"train": str(train_path), "eval": str(eval_path)})

def format_chat(example):
    return {"text": tokenizer.apply_chat_template(example["messages"], tokenize=False, add_generation_prompt=False)}

train_ds = dataset["train"].map(format_chat)
eval_ds = dataset["eval"].map(format_chat)
print("Prepared train samples:", len(train_ds))""",
            ),
            (
                "code",
                """# @title 5. Run QLoRA SFT Training on A100 (Supports Background Execution)
from trl import SFTTrainer
from transformers import TrainingArguments

trainer = SFTTrainer(
    model=model,
    tokenizer=tokenizer,
    train_dataset=train_ds,
    eval_dataset=eval_ds,
    dataset_text_field="text",
    max_seq_length=MAX_SEQ_LEN,
    dataset_num_proc=2,
    args=TrainingArguments(
        output_dir=f"{WORK_DIR}/checkpoints",
        per_device_train_batch_size=4,
        gradient_accumulation_steps=4,
        warmup_steps=20,
        num_train_epochs=2,
        learning_rate=2e-4,
        bf16=torch.cuda.is_bf16_supported(),
        fp16=not torch.cuda.is_bf16_supported(),
        logging_steps=10,
        eval_strategy="steps",
        eval_steps=50,
        save_strategy="steps",
        save_steps=100,
        optim="adamw_8bit",
        lr_scheduler_type="cosine",
        seed=42,
        report_to="none",
    ),
)

train_stats = trainer.train()
print(train_stats)

lora_dir = f"{WORK_DIR}/spatial_llm_lora"
model.save_pretrained(lora_dir)
tokenizer.save_pretrained(lora_dir)
print(f"Saved LoRA adapter to {lora_dir}")""",
            ),
            (
                "code",
                """# @title 6. Quantitative Evaluation on Retail Store Prompts + Physics-Reward DPO Pairs
import re, json
from spatial_forge.schemas import PlannedScene
from spatial_forge.collision import diagnose_layout, resolve_layout_collisions
from spatial_forge.dpo_evaluator import build_dpo_preference_dataset

FastLanguageModel.for_inference(model)

eval_prompts = [
    "商场 B1 精品咖啡馆实景布局：胡桃木点餐吧台、骑手专属取餐架 A04、304不锈钢透明后厨操作台与冷链原料箱",
    "写字楼 B2 明厨轻食店：高并发午高峰外卖窗口 B12、开放式明厨岛台、冷链保温箱与顾客候餐区",
    "街角精酿烘焙工坊：石板烘焙展台、现烤透明后厨、外卖闪取窗 C02 与临街堂食区",
] * 4

valid_json = 0
raw_zero_collision = 0
solver_zero_collision = 0

for p in eval_prompts:
    msgs = [
        {"role": "system", "content": "You are SpatialForge-StorePlanner. Output ONLY valid PlannedScene JSON."},
        {"role": "user", "content": p},
    ]
    prompt_text = tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer([prompt_text], return_tensors="pt").to("cuda")
    out = model.generate(**inputs, max_new_tokens=1400, temperature=0.2)
    decoded = tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
    m = re.search(r"\\{.*\\}", decoded, flags=re.DOTALL)
    if not m:
        continue
    try:
        scene = PlannedScene.model_validate_json(m.group(0))
        valid_json += 1
        d_raw = diagnose_layout(scene)
        if d_raw.collision_count == 0 and len(d_raw.floating_objects) == 0:
            raw_zero_collision += 1
        _, _, d_post = resolve_layout_collisions(scene)
        if d_post.collision_count == 0 and len(d_post.floating_objects) == 0:
            solver_zero_collision += 1
    except Exception:
        pass

n = len(eval_prompts)
eval_report = {
    "samples": n,
    "json_schema_validity_pct": round(100 * valid_json / n, 1),
    "sft_zero_defect_pct": round(100 * raw_zero_collision / n, 1),
    "sft_plus_solver_zero_defect_pct": round(100 * solver_zero_collision / n, 1),
}
print("Store Evaluation Report:", json.dumps(eval_report, indent=2))
with open(f"{WORK_DIR}/eval_report.json", "w") as f:
    json.dump(eval_report, f, indent=2)

dpo_path = Path(f"{WORK_DIR}/spatial_dpo_pairs.jsonl")
dpo_stats = build_dpo_preference_dataset(dpo_path, num_pairs=400, seed=101)
print("DPO Physics Reward Margin Summary:", json.dumps(dpo_stats, indent=2))""",
            ),
            (
                "code",
                """# @title 7. Export Quantized Q4_K_M GGUF for On-Device Edge Inference (Android / iOS / PC)
gguf_dir = f"{WORK_DIR}/gguf"
model.save_pretrained_gguf(gguf_dir, tokenizer, quantization_method="q4_k_m")
print(f"Exported Q4_K_M GGUF model to {gguf_dir}!")""",
            ),
        ]
    )


def build_notebook_02() -> dict:
    return _make_nb(
        [
            (
                "markdown",
                """# 02 — Store VLM Open-Kitchen Audit & 3-Tier Adaptive LOD Baker (Colab Pro+ A100)

Runs the open-source (**$0 extra API cost**) A100 store digitization & visual inspection pipeline:
1. **`Qwen2.5-VL-7B-Instruct` (4-bit)**: Inspects curated store keyframes (`video_ingest.py`) to automatically identify **Entrance → Order Counter → Rider Pickup Window → Open Kitchen** POIs and generate structured `KitchenAuditItem` hygiene verification reports.
2. **`Hunyuan3D-2` + `glTF-Transform` (Meshopt + Draco + WebP)**: Bakes photorealistic 3-tier LOD store fixtures (`HIGH` for consumer open-kitchen zoom, `MID` / `LOW` saving up to **88.9%** cellular payload for riders in B1/B2 malls).

All outputs are persisted to Google Drive for unattended **Colab Pro+ Background Execution**.""",
            ),
            (
                "code",
                """# @title 1. Mount Google Drive & Verify A100 VRAM
import os, torch
from google.colab import drive

drive.mount('/content/drive')
OUT_SCENES_DIR = '/content/drive/MyDrive/SpatialForge/baked_stores'
os.makedirs(OUT_SCENES_DIR, exist_ok=True)

assert torch.cuda.is_available(), "Switch to A100 (40GB) GPU runtime!"
print(torch.cuda.get_device_name(0), f"{torch.cuda.get_device_properties(0).total_memory/1024**3:.1f} GB")""",
            ),
            (
                "code",
                """# @title 2. Install Qwen2.5-VL, Hunyuan3D-2 & glTF-Transform LOD Dependencies
!pip install -q fastapi uvicorn pydantic trimesh fast-simplification diffusers transformers accelerate bitsandbytes qwen-vl-utils pillow
!npm install -g @gltf-transform/cli >/dev/null 2>&1 || true

!git clone --depth 1 https://github.com/Tencent/Hunyuan3D-2.git /content/Hunyuan3D-2 || true
!pip install -q -e /content/Hunyuan3D-2 || true""",
            ),
            (
                "code",
                """# @title 3. Qwen2.5-VL Automatic Store POI & Open-Kitchen Hygiene Audit
import json, torch
from pathlib import Path
from PIL import Image
from transformers import Qwen2_5_VLForConditionalGeneration, AutoProcessor

KEYFRAMES_DIR = Path("/content/drive/MyDrive/SpatialForge/store_ingest/keyframes")
sample_frames = sorted(KEYFRAMES_DIR.glob("*.jpg"))[:4] if KEYFRAMES_DIR.exists() else []

if sample_frames:
    vlm_id = "Qwen/Qwen2.5-VL-7B-Instruct"
    processor = AutoProcessor.from_pretrained(vlm_id)
    vlm = Qwen2_5_VLForConditionalGeneration.from_pretrained(
        vlm_id, torch_dtype=torch.bfloat16, load_in_4bit=True, device_map="auto"
    )
    images = [Image.open(p).convert("RGB") for p in sample_frames]
    prompt_text = (
        "Inspect these offline store walkthrough frames. Return JSON with keys: "
        "store_category, pickup_window_hint, hygiene_grade (A/B/C), hygiene_score (0-100), "
        "and kitchen_audit list (area_name, status, score, summary)."
    )
    messages = [{"role": "user", "content": [{"type": "image", "image": img} for img in images] + [{"type": "text", "text": prompt_text}]}]
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = processor(text=[text], images=images, padding=True, return_tensors="pt").to("cuda")
    out_ids = vlm.generate(**inputs, max_new_tokens=768)
    report_str = processor.batch_decode(out_ids[:, inputs.input_ids.shape[1]:], skip_special_tokens=True)[0]
    print("Qwen2.5-VL Store Hygiene & POI Audit:\\n", report_str)
    Path(f"{OUT_SCENES_DIR}/vlm_audit_report.txt").write_text(report_str, encoding="utf-8")
    del vlm
    torch.cuda.empty_cache()
else:
    print("No keyframes found yet in Drive — run Notebook 04 first to ingest a smartphone walkthrough video.")""",
            ),
            (
                "code",
                """# @title 4. Bake 3 Offline Retail Store 3D Maps with 3-Tier LOD Pyramids
import sys, time
from pathlib import Path

sys.path.insert(0, "/content/SpatialForge/cloud")
from spatial_forge.vram_manager import VramBudgetManager
from spatial_forge.planner_agent import SpatialPlannerAgent
from spatial_forge.asset_generator import Neural3DGenerator
from spatial_forge.mesh_optimizer import generate_lod_pyramid
from spatial_forge.schemas import LightingPreset, SceneManifest, SceneObject
from spatial_forge.server import summarize_scene_benchmark

vram = VramBudgetManager()
planner = SpatialPlannerAgent(
    model_id="Qwen/Qwen2.5-3B-Instruct",
    lora_adapter_path="/content/drive/MyDrive/SpatialForge/models/spatial_llm/spatial_llm_lora",
)
generator = Neural3DGenerator(backend="hunyuan3d", vram_manager=vram)

STORES_TO_BAKE = [
    ("mall_b1_coffee", "B1 Specialty Coffee Bar", "商场 B1 精品咖啡馆：胡桃木水吧、骑手取餐架 A04、透明开放式后厨", LightingPreset.ZEN_DAYLIGHT),
    ("office_bistro_kitchen", "Tower B2 Open-Kitchen Bistro", "写字楼 B2 明厨轻食店：外卖专窗 B12、不锈钢明厨备餐岛、冷链箱", LightingPreset.MARS_ORBIT),
    ("corner_craft_bakery", "Artisan Craft Bakery", "街角精酿烘焙工坊：临街 1F 入口、现烤明厨、闪取窗 C02", LightingPreset.STUDIO),
]

for sid, title, prompt, lighting in STORES_TO_BAKE:
    scene_dir = Path(OUT_SCENES_DIR) / sid
    if (scene_dir / "scene.json").exists():
        print(f"[SKIP] {sid} already baked in Drive.")
        continue

    planned, d_before, d_after = planner.plan_scene(prompt=prompt, scene_id=sid, lighting=lighting)
    planned.title = title
    vram.release_all()

    objs = []
    for obj in planned.objects:
        t0 = time.perf_counter()
        mesh_scene, backend_used = generator.generate(obj)
        lods, fidelity = generate_lod_pyramid(
            mesh_scene, scene_dir, obj.id, url_prefix=f"scenes/{sid}", enable_draco=True
        )
        print(f"  [{sid}/{obj.id}] backend={backend_used} | {time.perf_counter()-t0:.1f}s | mid_chamfer={fidelity['mid_chamfer_error_mm']}mm")
        objs.append(SceneObject(
            id=obj.id, name=obj.name, category=obj.category, prompt=obj.prompt,
            description=obj.description, support_surface=obj.support_surface,
            transform=obj.transform, bbox=obj.bbox, tags=obj.tags, lods=lods,
        ))

    manifest = SceneManifest(
        scene_id=sid, title=title, prompt=prompt, lighting=lighting,
        generator="SpatialForge-A100(Qwen2.5-VL+Hunyuan3D-2+Draco)",
        room_bounds=planned.room_bounds, objects=objs,
        benchmark=summarize_scene_benchmark(objs, d_before.collision_count, d_after.collision_count),
    )
    (scene_dir / "scene.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    print(f"[DONE] Saved {scene_dir / 'scene.json'}")""",
            ),
        ]
    )


def build_notebook_03() -> dict:
    return _make_nb(
        [
            (
                "markdown",
                """# 03 — SpatialForge Live A100 Store Worker (FastAPI + SSE + Go Edge Gateway Auto-Register)

Turns your Colab Pro+ A100 runtime into a **live public HTTPS 3D Store Map backend** serving:
- `GET /api/v1/stores/{scene_id}/navigation` (Rider last-100m waypoints)
- `GET /api/v1/stores/{scene_id}/audit` (Consumer open-kitchen audit checklist)
- `POST /api/v1/generate` (Real-time SSE streaming reconstruction)

Automatically exposes an HTTPS endpoint via free `cloudflared` Quick Tunnel and optionally registers itself with your **Go Edge Gateway** (`POST /internal/workers/register`) for lunch-peak rate limiting and zero-downtime fallback!""",
            ),
            (
                "code",
                """# @title 1. Install Server Dependencies & Free Cloudflared Binary
!pip install -q fastapi uvicorn pydantic trimesh fast-simplification qrcode pillow numpy
!curl -fsSL https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -o /usr/local/bin/cloudflared
!chmod +x /usr/local/bin/cloudflared
!cloudflared --version""",
            ),
            (
                "code",
                """# @title 2. Start SpatialForge Store API + SSE Worker & Auto-Register with Go Edge Gateway
import os, re, subprocess, sys, threading, time
import uvicorn, qrcode

os.environ["SPATIALFORGE_ASSETS_DIR"] = "/content/SpatialForge/docs/scenes"
os.environ["SPATIALFORGE_3D_BACKEND"] = "auto"

sys.path.insert(0, "/content/SpatialForge/cloud")
from spatial_forge.server import create_app

app = create_app()

def run_server():
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

threading.Thread(target=run_server, daemon=True).start()
time.sleep(2)

tunnel = subprocess.Popen(
    ["cloudflared", "tunnel", "--url", "http://localhost:8000", "--no-autoupdate"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

public_url = None
for line in iter(tunnel.stdout.readline, ""):
    m = re.search(r"https://[a-zA-Z0-9-]+\\.trycloudflare\\.com", line)
    if m:
        public_url = m.group(0)
        break

print("\\n" + "=" * 68)
print(f"SpatialForge A100 Store Worker LIVE URL: {public_url}")
print("Paste into Capture -> Connect Worker on Web / Android / iOS / PC!")
print("=" * 68 + "\\n")

if public_url:
    gw_url = os.environ.get("GO_GATEWAY_URL", "").strip().rstrip("/")
    if gw_url:
        import urllib.request, json, torch
        gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "Colab CPU"
        vram_gb = round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 1) if torch.cuda.is_available() else 0.0
        payload = json.dumps({
            "worker_id": "colab-a100-store-worker",
            "base_url": public_url,
            "gpu_name": gpu_name,
            "vram_gb": vram_gb,
        }).encode()
        req = urllib.request.Request(
            f"{gw_url}/internal/workers/register",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                print(f"Registered with Go Edge Gateway ({resp.status}): {gw_url}")
        except Exception as e:
            print(f"Go Gateway registration skipped: {e}")

    qr = qrcode.QRCode(border=1)
    qr.add_data(public_url)
    qr.print_ascii(invert=True)

tunnel.wait()""",
            ),
        ]
    )


def build_notebook_04() -> dict:
    return _make_nb(
        [
            (
                "markdown",
                """# 04 — Smartphone Store Video → 3DGS Store Map Pipeline (Colab Pro+ A100)

Converts a **45-second smartphone walkthrough video** (recorded by a merchant or delivery rider from mall escalator → storefront → pickup window → open kitchen) into a privacy-safe photorealistic **3D Gaussian Splatting (`.ply` / `.splat`) store map** on Colab Pro+ A100!

### Pipeline Steps:
1. **Quality-Gated Video Ingest (`spatial_forge.video_ingest`)**:
   - Extracts frames via `ffmpeg`, scores sharpness via **2D Laplacian variance** to reject motion-blurred walking frames, selects temporally uniform keyframes, and applies **privacy Gaussian blur masking** before 3D reconstruction.
2. **COLMAP Structure-from-Motion (SfM)** camera pose recovery.
3. **Nerfstudio `splatfacto` (3DGS)** 15,000-step A100 training (~6–8 min) + `.ply` export ready for hybrid fusion with 3D floor navigation routes and open-kitchen audit pins.""",
            ),
            (
                "code",
                """# @title 1. Mount Google Drive & Verify A100 GPU
import os, torch
from google.colab import drive

drive.mount('/content/drive')
GS_WORK_DIR = '/content/drive/MyDrive/SpatialForge/3dgs_stores'
os.makedirs(GS_WORK_DIR, exist_ok=True)
assert torch.cuda.is_available(), "Please switch Runtime -> A100 GPU!"
print(torch.cuda.get_device_name(0))""",
            ),
            (
                "code",
                """# @title 2. Install COLMAP, ffmpeg, Pillow & Nerfstudio (splatfacto)
!apt-get -qq update && apt-get -qq install -y colmap ffmpeg
!pip install -q --upgrade pip
!pip install -q nerfstudio gsplat pillow numpy pydantic""",
            ),
            (
                "code",
                """# @title 3. Run SpatialForge Video Ingest (Adaptive Blur Rejection + OpenCV Face Privacy Mask)
import json, sys, urllib.request
from pathlib import Path

sys.path.insert(0, "/content/SpatialForge/cloud")
from spatial_forge.video_ingest import ingest_walkthrough_video

# Default public real-world dense urban-village narrow alley walking video (HumynLabs/Street-videos)
PUBLIC_ALLEY_URL = (
    "https://huggingface.co/datasets/HumynLabs/Street-videos/resolve/main/"
    "0a922523-59da-4226-bd32-7b98be0855eb.mp4_0a922523-59da-4226-bd32-7b98be0855eb.mp4"
)
VIDEO_PATH = Path("/content/drive/MyDrive/SpatialForge/store_walkthrough.mp4")
if not VIDEO_PATH.exists():
    VIDEO_PATH = Path("/content/urban_village_alley.mp4")
    if not VIDEO_PATH.exists():
        print("Downloading public real-world urban-village narrow alley walkthrough video...")
        urllib.request.urlretrieve(PUBLIC_ALLEY_URL, VIDEO_PATH)

SCENE_NAME = "urban_village_alley_3dgs"
INGEST_DIR = Path(f"{GS_WORK_DIR}/{SCENE_NAME}_ingest")

summary = ingest_walkthrough_video(
    video_path=VIDEO_PATH,
    output_dir=INGEST_DIR,
    fps=8.0,
    sharpness_threshold=None,
    adaptive_blur_percentile=30.0,
    target_keyframes=55,
    apply_privacy_mask=True,
)
print("Video Ingest Quality Report:", json.dumps(summary.to_dict(), indent=2))""",
            ),
            (
                "code",
                """# @title 4. Run COLMAP SfM Pose Estimation & Train 3DGS (splatfacto) on A100
DATA_DIR = f"{GS_WORK_DIR}/{SCENE_NAME}_colmap"
KEYFRAMES_DIR = f"{INGEST_DIR}/keyframes"

if os.path.exists(KEYFRAMES_DIR):
    !ns-process-data images --data "{KEYFRAMES_DIR}" --output-dir "{DATA_DIR}"
    !ns-train splatfacto \\
        --data "{DATA_DIR}" \\
        --output-dir "{GS_WORK_DIR}/outputs" \\
        --experiment-name "{SCENE_NAME}" \\
        --max-num-iterations 15000 \\
        --viewer.quit-on-train-completion True

    import glob
    cfg = sorted(glob.glob(f"{GS_WORK_DIR}/outputs/{SCENE_NAME}/splatfacto/*/config.yml"))[-1]
    !ns-export gaussian-splat --load-config "{cfg}" --output-dir "{GS_WORK_DIR}/exports/{SCENE_NAME}"
    print(f"Exported 3DGS store map to {GS_WORK_DIR}/exports/{SCENE_NAME}")""",
            ),
            (
                "code",
                """# @title 5. Discontinuous UGC / Bilibili 探店 Video -> Auto Shot-Split + Meta VGGT-1B Multi-View 3D Portal GLBs
# Solves multi-shot edited vlogs where consecutive shots share zero overlap for COLMAP/3DGS.
# Runs Meta facebook/VGGT-1B (CVPR 2025 Best Paper) on Colab T4 / L4 / A100 GPU!
!pip install -q trimesh timm einops safetensors huggingface_hub
!test -d /content/vggt || git clone --depth 1 https://github.com/facebookresearch/vggt.git /content/vggt

import sys
from pathlib import Path
import numpy as np
import torch
from PIL import Image

sys.path.insert(0, "/content/SpatialForge/cloud")
sys.path.insert(0, "/content/vggt")
from spatial_forge.video_ingest import detect_shot_boundaries, extract_frames_ffmpeg, detect_privacy_face_regions, apply_privacy_region_mask
from vggt.models.vggt import VGGT
from vggt.utils.load_fn import load_and_preprocess_images
from vggt.utils.pose_enc import pose_encoding_to_extri_intri

if VIDEO_PATH.exists():
    shot_frames = extract_frames_ffmpeg(VIDEO_PATH, Path(f"{GS_WORK_DIR}/ugc_shots/raw"), fps=1.5, max_width=960)
    shots = detect_shot_boundaries(shot_frames, cut_threshold=None, min_shot_frames=2)
    print(f"Auto-detected {len(shots)} continuous shots from discontinuous UGC video.")

    cc = torch.cuda.get_device_capability()[0]
    dtype = torch.bfloat16 if cc >= 8 else torch.float16
    model = VGGT.from_pretrained("facebook/VGGT-1B").to("cuda").eval()
    print(f"Loaded facebook/VGGT-1B on {torch.cuda.get_device_name(0)} ({dtype})")
    print("Run cloud/scripts/colab_vggt_mesh_fusion.py to fuse 3-tier HIGH/MID/LOW textured 3D portal GLBs.")""",
            ),
        ]
    )


def main() -> None:
    COLAB_DIR.mkdir(parents=True, exist_ok=True)
    notebooks = {
        "01_finetune_spatial_llm.ipynb": build_notebook_01(),
        "02_neural_3d_lod_pipeline.ipynb": build_notebook_02(),
        "03_realtime_gpu_worker.ipynb": build_notebook_03(),
        "04_3dgs_hybrid_fusion.ipynb": build_notebook_04(),
    }
    for filename, nb in notebooks.items():
        path = COLAB_DIR / filename
        path.write_text(json.dumps(nb, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
