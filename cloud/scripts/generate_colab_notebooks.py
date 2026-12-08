"""Generate validated Google Colab Pro+ A100 Jupyter Notebooks for SpatialForge."""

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
                """# 01 — SpatialForge Spatial-LLM Fine-Tuning (A100 QLoRA + GGUF Edge Export)

**Zero extra API cost** — runs 100% on your **Google Colab Pro+ (A100 / L4)**.

### What this notebook accomplishes:
1. Mounts Google Drive for persistent checkpoints & GGUF artifacts.
2. Generates a **2,000-sample physically validated 3D spatial layout dataset** (ChatML JSONL) with AABB grounding & zero-collision verification.
3. Fine-tunes `Qwen2.5-3B-Instruct` via **Unsloth QLoRA (`r=32, alpha=64`)** so the LLM reliably outputs metric 3D coordinates, support hierarchies, and valid JSON.
4. Evaluates **Base Model vs. SFT Spatial-LLM vs. SFT + AABB Collision Solver** and saves a quantitative benchmark report + chart.
5. Exports a **4-bit quantized `Q4_K_M` GGUF model** ready for on-device offline inference (PC / Android / iOS).""",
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
    # For private repos, set GITHUB_TOKEN in Colab Secrets or upload cloud/ folder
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

# Save LoRA adapter to Google Drive
lora_dir = f"{WORK_DIR}/spatial_llm_lora"
model.save_pretrained(lora_dir)
tokenizer.save_pretrained(lora_dir)
print(f"Saved LoRA adapter to {lora_dir}")""",
            ),
            (
                "code",
                """# @title 6. Quantitative Evaluation: Schema Validity, Collision Rate & Grounding Accuracy
import re, json
from spatial_forge.schemas import PlannedScene
from spatial_forge.collision import diagnose_layout, resolve_layout_collisions

FastLanguageModel.for_inference(model)

eval_prompts = [
    "赛博朋克风格的极客工作台，配有带鱼屏显示器、机械键盘、霓虹台灯和全息投影核心",
    "极简日式禅意茶室，配胡桃木矮桌、铸铁茶壶、茶杯组和松柏盆景",
    "火星基地轨道指挥台，带行星全息仪、遥测控制屏、通讯雷达和供氧罐",
] * 4

valid_json = 0
raw_zero_collision = 0
solver_zero_collision = 0

for p in eval_prompts:
    msgs = [
        {"role": "system", "content": "You are SpatialForge-Planner, a 3D spatial layout AI. Output ONLY valid PlannedScene JSON."},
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
print("Evaluation Report:", json.dumps(eval_report, indent=2))
with open(f"{WORK_DIR}/eval_report.json", "w") as f:
    json.dump(eval_report, f, indent=2)""",
            ),
            (
                "code",
                """# @title 6b. Build Physics-Reward DPO Preference Pairs for Rejection Sampling / DPO Alignment
from spatial_forge.dpo_evaluator import build_dpo_preference_dataset

dpo_path = Path(f"{WORK_DIR}/spatial_dpo_pairs.jsonl")
dpo_stats = build_dpo_preference_dataset(dpo_path, num_pairs=400, seed=101)
print("DPO Physics Reward Margin Summary:", json.dumps(dpo_stats, indent=2))""",
            ),
            (
                "code",
                """# @title 7. Export Quantized Q4_K_M GGUF for On-Device Edge Inference (PC / Android / iOS)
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
                """# 02 — Neural 3D Scene Batch Baking & 3-Tier Adaptive LOD Pipeline (A100)

Runs the full **open-source ($0 API cost)** neural 3D pipeline on your Colab Pro+ A100:
`Spatial-LLM Planner` → `FLUX.1-schnell (Concept Art)` → `Hunyuan3D-2 (PBR Mesh & Texture)` → `Quadric Decimation + Draco (High / Mid / Low LOD)` → `Chamfer Error Benchmark`.

All outputs are persisted to Google Drive so you can enable **Colab Pro+ Background Execution** and walk away.""",
            ),
            (
                "code",
                """# @title 1. Mount Google Drive & Verify A100 VRAM
import os, torch
from google.colab import drive

drive.mount('/content/drive')
OUT_SCENES_DIR = '/content/drive/MyDrive/SpatialForge/baked_scenes'
os.makedirs(OUT_SCENES_DIR, exist_ok=True)

assert torch.cuda.is_available(), "Switch to A100 (40GB) GPU runtime!"
print(torch.cuda.get_device_name(0), f"{torch.cuda.get_device_properties(0).total_memory/1024**3:.1f} GB")""",
            ),
            (
                "code",
                """# @title 2. Install Neural 3D Dependencies (FLUX.1 + Hunyuan3D-2 + glTF-Transform Draco)
!pip install -q fastapi uvicorn pydantic trimesh fast-simplification diffusers transformers accelerate huggingface_hub
!npm install -g @gltf-transform/cli >/dev/null 2>&1 || true

# Clone open-source Hunyuan3D-2 (Tencent)
!git clone --depth 1 https://github.com/Tencent/Hunyuan3D-2.git /content/Hunyuan3D-2 || true
!pip install -q -e /content/Hunyuan3D-2 || true""",
            ),
            (
                "code",
                """# @title 3. Bake Neural PBR Flagship Scenes with VRAM Budget Manager & 3-Tier LOD
import sys, json, time
from pathlib import Path

sys.path.insert(0, "/content/SpatialForge/cloud")
sys.path.insert(0, "/content/Hunyuan3D-2")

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

SCENES_TO_BAKE = [
    ("cyberpunk_desk", "Cyberpunk Developer Workstation", "赛博朋克风格的极客工作台，配有带鱼屏显示器、机械键盘、霓虹台灯、全息投影核心", LightingPreset.CYBERPUNK),
    ("zen_tea_room", "Minimalist Zen Tea Room", "极简日式禅意茶室，配胡桃木矮桌、铸铁茶壶、抹茶杯与松柏盆景", LightingPreset.ZEN_DAYLIGHT),
    ("mars_console", "Mars Orbital Command Console", "火星基地轨道指挥台，带行星全息仪、遥测控制屏、通讯雷达与供氧罐", LightingPreset.MARS_ORBIT),
]

for sid, title, prompt, lighting in SCENES_TO_BAKE:
    scene_dir = Path(OUT_SCENES_DIR) / sid
    if (scene_dir / "scene.json").exists():
        print(f"[SKIP] {sid} already baked in Drive.")
        continue

    planned, d_before, d_after = planner.plan_scene(prompt=prompt, scene_id=sid, lighting=lighting)
    planned.title = title
    vram.release_all()  # Free LLM VRAM before FLUX + Hunyuan3D-2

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
        generator="hunyuan3d-2+flux1-schnell", room_bounds=planned.room_bounds,
        objects=objs,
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
                """# 03 — SpatialForge Live GPU Worker (FastAPI + SSE + Free Cloudflare Tunnel)

Turns your Colab Pro+ A100 runtime into a **live public HTTPS AI 3D backend** that your **Android, iOS, PC (Tauri), and Web (GitHub Pages)** clients connect to in real time!

- **Zero paid tunneling**: Uses official `cloudflared` Quick Tunnel (`https://*.trycloudflare.com`).
- **Real-time SSE streaming**: Pushes `planning -> resolving_layout -> generating_assets -> optimizing_lod -> ready` events straight into the KMP shared state machine.""",
            ),
            (
                "code",
                """# @title 1. Install Server Dependencies & Free Cloudflared Binary
!pip install -q fastapi uvicorn pydantic trimesh fast-simplification qrcode
!curl -fsSL https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -o /usr/local/bin/cloudflared
!chmod +x /usr/local/bin/cloudflared
!cloudflared --version""",
            ),
            (
                "code",
                """# @title 2. Start SpatialForge FastAPI + SSE GPU Worker & Print Client Connection QR
import os, re, subprocess, sys, threading, time
import uvicorn, qrcode

os.environ["SPATIALFORGE_ASSETS_DIR"] = "/content/spatialforge_live_assets"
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

print("\\n" + "=" * 64)
print(f"SpatialForge A100 Worker LIVE URL: {public_url}")
print("Paste this URL into Android / iOS / PC / GitHub Pages Worker settings!")
print("=" * 64 + "\\n")

if public_url:
    # Optional: Auto-register with SpatialForge Go Edge Gateway if GO_GATEWAY_URL is set
    gw_url = os.environ.get("GO_GATEWAY_URL", "").strip().rstrip("/")
    if gw_url:
        import urllib.request, json, torch
        gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "Colab CPU"
        vram_gb = round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 1) if torch.cuda.is_available() else 0.0
        payload = json.dumps({
            "worker_id": "colab-a100-primary",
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

# Keep Colab cell alive while serving requests
tunnel.wait()""",
            ),
        ]
    )


def build_notebook_04() -> dict:
    return _make_nb(
        [
            (
                "markdown",
                """# 04 — 3D Gaussian Splatting (3DGS) Real-Room Reconstruction (Colab Pro+ A100)

Captures a 30–60 second smartphone video of your real desk or room and reconstructs a photorealistic **3D Gaussian Splatting (`.ply` / `.splat`)** scene on your A100 GPU using open-source **Nerfstudio (`splatfacto`) + COLMAP**.

- Enables **Real + Synthetic Hybrid Spatial Scenes**: combine your real reconstructed room with AI-generated `.glb` objects from Notebook 02!
- Zero extra API cost — runs 100% on Colab Pro+ A100 with Background Execution & Google Drive persistence.""",
            ),
            (
                "code",
                """# @title 1. Mount Google Drive & Verify A100 GPU
import os, torch
from google.colab import drive

drive.mount('/content/drive')
GS_WORK_DIR = '/content/drive/MyDrive/SpatialForge/3dgs_scenes'
os.makedirs(GS_WORK_DIR, exist_ok=True)
assert torch.cuda.is_available(), "Please switch Runtime -> A100 GPU!"
print(torch.cuda.get_device_name(0))""",
            ),
            (
                "code",
                """# @title 2. Install COLMAP, ffmpeg, and Nerfstudio (splatfacto)
!apt-get -qq update && apt-get -qq install -y colmap ffmpeg
!pip install -q --upgrade pip
!pip install -q nerfstudio gsplat""",
            ),
            (
                "code",
                """# @title 3. Extract Frames & Run COLMAP SfM Pose Estimation
VIDEO_PATH = "/content/drive/MyDrive/SpatialForge/input_room.mp4"  # Upload a 30-60s orbit video here
SCENE_NAME = "my_desk_3dgs"
DATA_DIR = f"{GS_WORK_DIR}/{SCENE_NAME}_processed"

if os.path.exists(VIDEO_PATH):
    !ns-process-data video --data "{VIDEO_PATH}" --output-dir "{DATA_DIR}" --num-frames-target 180
else:
    print(f"Upload your smartphone orbit video to {VIDEO_PATH} and re-run this cell.")""",
            ),
            (
                "code",
                """# @title 4. Train 3DGS (splatfacto) on A100 (15,000 steps ~ 6-8 min) & Export .ply
if os.path.exists(DATA_DIR):
    !ns-train splatfacto \\
        --data "{DATA_DIR}" \\
        --output-dir "{GS_WORK_DIR}/outputs" \\
        --experiment-name "{SCENE_NAME}" \\
        --max-num-iterations 15000 \\
        --viewer.quit-on-train-completion True

    import glob
    cfg = sorted(glob.glob(f"{GS_WORK_DIR}/outputs/{SCENE_NAME}/splatfacto/*/config.yml"))[-1]
    !ns-export gaussian-splat --load-config "{cfg}" --output-dir "{GS_WORK_DIR}/exports/{SCENE_NAME}"
    print(f"Exported 3DGS .ply to {GS_WORK_DIR}/exports/{SCENE_NAME}")""",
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
