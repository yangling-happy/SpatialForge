#!/usr/bin/env python3
"""Colab GPU Hero 3D Asset Generator (SDXL-Turbo -> Hunyuan3D-2 Shape + Multi-View UV Paint).

Runs strictly on Google Colab GPU (NVIDIA A100-SXM4-80GB preferred; auto-tunes for L4 / T4 15GB)
to generate 10 clean, watertight, UV-textured hero 3D `.glb` assets abstracted from our 3 real
Dec-2026 Bilibili store-tour videos:
  1. hero_sz_bamboo_steamer.glb  (Shenzhen multi-tier woven bamboo steamer + pleated baozi buns)
  2. hero_sz_ebike.glb           (Shenzhen urban-village delivery e-scooter w/ yellow box)
  3. hero_sz_red_stool.glb       (Shenzhen urban-village stacked red plastic stools)
  4. hero_sz_menu_stand.glb      (Shenzhen brushed stainless A-frame sidewalk menu rack)
  5. hero_sh_planter_tree.glb    (Shanghai mall sculpted tropical ornamental planter)
  6. hero_sh_gacha_showcase.glb  (Shanghai B1 anime gashapon & illuminated blind-box cabinet)
  7. hero_bj_stone_lion.glb      (Beijing Liulichang carved stone lion w/ winter snow)
  8. hero_bj_snow_tree.glb       (Beijing courtyard tall gnarled branchy winter snow tree)
  9. hero_bj_red_lantern.glb     (Beijing carved rosewood palace red lantern)
 10. hero_bj_espresso_machine.glb(Beijing Yaojiang Cafe dual-group commercial espresso machine)

Outputs all UV-textured `.glb` files, studio reference PNGs, a multi-row visual audit contact
sheet (`colab_heroes_preview.png`), and `colab_heroes_manifest.json` packed into
`/content/colab_hero_3d_assets.zip`.
"""

from __future__ import annotations

import contextlib
import gc
import json
import math
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image, ImageDraw

HERO_SPECS = [
    {
        "id": "hero_sz_bamboo_steamer",
        "title": "Shenzhen Bamboo Steamer & Steamed Baozi",
        "source_bvid": "BV1Vkk9zaEwy",
        "prompt": (
            "A tall commercial stainless steel steam pot topped with five stacked woven natural bamboo "
            "dim sum steamer tiers, top basket open revealing plump white pleated pork baozi buns inside, "
            "clean 3D game asset studio render, three-quarter front view, centered full object on pure "
            "solid white background, soft studio lighting, no text, no watermark"
        ),
        "shader_style": "bamboo_steamer",
        "roughness": 0.62,
        "metallic": 0.08,
        "target_faces": 20000,
    },
    {
        "id": "hero_sz_ebike",
        "title": "Shenzhen Delivery E-Scooter w/ Thermal Box",
        "source_bvid": "BV1Vkk9zaEwy",
        "prompt": (
            "Modern Chinese urban electric delivery scooter moped with pearl white body, charcoal black "
            "wheels, handlebars, and a bright yellow square insulated food delivery box mounted cleanly "
            "on the rear rack, three-quarter side view, centered full vehicle on pure solid white "
            "background, crisp industrial studio lighting, no text, no watermark"
        ),
        "shader_style": "delivery_ebike",
        "roughness": 0.42,
        "metallic": 0.22,
        "target_faces": 24000,
    },
    {
        "id": "hero_sz_red_stool",
        "title": "Shenzhen Stacked Red Plastic Street Stools",
        "source_bvid": "BV1Vkk9zaEwy",
        "prompt": (
            "A neat vertical stack of four classic bright red square glossy plastic Chinese street-food "
            "stools with rounded corners and center grip hole, clean 3D prop studio photography, "
            "three-quarter view, centered full stack on pure solid white background, no text, no watermark"
        ),
        "shader_style": "red_plastic",
        "roughness": 0.36,
        "metallic": 0.04,
        "target_faces": 12000,
    },
    {
        "id": "hero_sz_menu_stand",
        "title": "Shenzhen Stainless A-Frame Menu Stand",
        "source_bvid": "BV1Vkk9zaEwy",
        "prompt": (
            "A freestanding brushed stainless steel A-frame sidewalk sandwich board menu stand holding a "
            "clean warm cream and emerald green menu panel, crisp geometric 3D architectural prop, "
            "three-quarter front view, centered full object on pure solid white background, no watermark"
        ),
        "shader_style": "stainless_prop",
        "roughness": 0.32,
        "metallic": 0.68,
        "target_faces": 14000,
    },
    {
        "id": "hero_sh_planter_tree",
        "title": "Shanghai Mall Ornamental Botanical Planter",
        "source_bvid": "BV1F6kDzTE9n",
        "prompt": (
            "A lush indoor tropical ornamental fiddle-leaf fig and monstera botanical plant arranged "
            "neatly in a minimalist rectangular matte dark grey granite mall planter box, detailed "
            "layered green leaves, three-quarter view, centered full planter on pure solid white "
            "background, studio product photography, no text, no watermark"
        ),
        "shader_style": "botanical_planter",
        "roughness": 0.58,
        "metallic": 0.04,
        "target_faces": 22000,
    },
    {
        "id": "hero_sh_gacha_showcase",
        "title": "Shanghai B1 Anime Gashapon & Blind-Box Cabinet",
        "source_bvid": "BV1F6kDzTE9n",
        "prompt": (
            "A cute pastel pink and cream Japanese anime gashapon capsule vending machine beside an "
            "illuminated glass collectible blind-box toy display case filled with colorful miniature "
            "figurines, clean 3D arcade prop render, three-quarter front view, centered full cabinet on "
            "pure solid white background, soft even lighting, no text, no watermark"
        ),
        "shader_style": "anime_arcade",
        "roughness": 0.34,
        "metallic": 0.16,
        "target_faces": 22000,
    },
    {
        "id": "hero_bj_stone_lion",
        "title": "Beijing Liulichang Carved Stone Lion (Snow)",
        "source_bvid": "BV1tqCMzwE81",
        "prompt": (
            "Traditional Chinese Beijing carved grey granite guardian stone lion statue seated upright on "
            "a carved stone pedestal, intricate curly mane and paw details, light natural dusting of "
            "crisp white winter snow, three-quarter front view, centered full sculpture on pure solid "
            "white background, soft studio lighting, no text, no watermark"
        ),
        "shader_style": "stone_lion_snow",
        "roughness": 0.72,
        "metallic": 0.05,
        "target_faces": 24000,
    },
    {
        "id": "hero_bj_snow_tree",
        "title": "Beijing Courtyard Tall Winter Snow Tree",
        "source_bvid": "BV1tqCMzwE81",
        "prompt": (
            "A tall graceful leafless winter Chinese scholar tree with dark brown gnarled ascending trunk "
            "and open outstretched branching limbs dusted cleanly with white snow on top of the branches, "
            "tall botanical 3D architectural tree sculpture, full height centered on pure solid white "
            "background, soft diffused studio lighting, no dense blob canopy, no text"
        ),
        "shader_style": "snow_tree",
        "roughness": 0.78,
        "metallic": 0.02,
        "target_faces": 24000,
    },
    {
        "id": "hero_bj_red_lantern",
        "title": "Beijing Carved Rosewood Palace Red Lantern",
        "source_bvid": "BV1tqCMzwE81",
        "prompt": (
            "A traditional ornate Chinese crimson red palace hexagonal lantern crafted with dark carved "
            "rosewood frame, glowing warm red silk panels, brass finial caps and hanging silk tassel, "
            "clean 3D architectural asset, centered full lantern on pure solid white background, no text"
        ),
        "shader_style": "red_lantern",
        "roughness": 0.38,
        "metallic": 0.25,
        "target_faces": 16000,
    },
    {
        "id": "hero_bj_espresso_machine",
        "title": "Beijing Commercial Dual-Group Espresso Machine",
        "source_bvid": "BV1tqCMzwE81",
        "prompt": (
            "Commercial two-group brushed stainless steel and warm walnut wood specialty espresso coffee "
            "machine with dual brass portafilters, steam wands, rotary pressure dial and cup tray on top, "
            "three-quarter front view, centered full machine on pure solid white background, no text"
        ),
        "shader_style": "espresso_machine",
        "roughness": 0.26,
        "metallic": 0.78,
        "target_faces": 18000,
    },
]


def ensure_environment() -> bool:
    """Ensure Hunyuan3D-2 repository, core Python deps, and compiled texgen CUDA extensions exist.

    Returns True if native Hunyuan3D-2 UV painting extensions are ready.
    """
    hy_dir = Path("/content/Hunyuan3D-2")
    if not hy_dir.exists():
        subprocess.run(
            ["git", "clone", "--depth", "1", "https://github.com/Tencent/Hunyuan3D-2.git", str(hy_dir)],
            check=True,
        )
    if str(hy_dir) not in sys.path:
        sys.path.insert(0, str(hy_dir))

    os.environ["PYTHONPATH"] = f"{hy_dir}:{os.environ.get('PYTHONPATH', '')}"

    def _can_import_texgen() -> bool:
        try:
            import torch  # noqa: F401, I001

            import custom_rasterizer  # noqa: F401
            import xatlas  # noqa: F401
            from hy3dgen.texgen import Hunyuan3DPaintPipeline  # noqa: F401
            return True
        except Exception as err:
            print(f"[TexGen probe] not ready yet: {err}")
            return False

    # Fast-path check FIRST if already installed & compiled (avoids redundant pip/nvcc rebuild)
    if _can_import_texgen():
        print("Hunyuan3D-2 custom_rasterizer + Hunyuan3DPaintPipeline already ready!")
        return True

    if os.environ.get("SKIP_PIP") != "1":
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "-q",
                "diffusers==0.32.2",
                "transformers==4.49.0",
                "huggingface-hub==0.36.2",
                "accelerate",
                "einops",
                "omegaconf",
                "trimesh",
                "scikit-image",
                "fast-simplification",
                "rembg",
                "onnxruntime",
                "pymeshlab",
                "pygltflib",
                "xatlas",
                "pybind11",
                "opencv-python-headless",
                "scipy",
            ],
            check=True,
        )

    # Compile Hunyuan3D-2 UV rasterizer & differentiable mesh renderer if not already built
    texgen_ready = False
    if _can_import_texgen():
        texgen_ready = True
        print("Hunyuan3D-2 custom_rasterizer + Hunyuan3DPaintPipeline already ready!")
    else:
        print("Building Hunyuan3D-2 texgen C++/CUDA extensions (custom_rasterizer + differentiable_renderer)...")
        try:
            cr_dir = hy_dir / "hy3dgen" / "texgen" / "custom_rasterizer"
            dr_dir = hy_dir / "hy3dgen" / "texgen" / "differentiable_renderer"
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q", "--no-build-isolation", "-e", str(cr_dir)],
                check=True,
            )
            subprocess.run(
                [sys.executable, "setup.py", "build_ext", "--inplace"],
                cwd=str(dr_dir),
                check=True,
            )
            texgen_ready = _can_import_texgen()
            if texgen_ready:
                print("Compiled Hunyuan3D-2 UV Paint extensions successfully!")
        except Exception as exc:
            print(f"[WARN] TexGen extension build failed ({exc}); will bake fallback PBR textures.")

    return texgen_ready


def generate_studio_references(out_dir: Path, force_regen: bool = False) -> dict[str, Path]:
    """Generate clean, centered, white-background studio reference photos on Colab GPU."""
    existing = {spec["id"]: out_dir / f"{spec['id']}_ref_rgba.png" for spec in HERO_SPECS}
    missing = [spec for spec in HERO_SPECS if force_regen or not existing[spec["id"]].exists()]
    if not missing:
        print(f"\n[Stage 1/4] Reusing all {len(HERO_SPECS)} cached studio reference photos.")
        return existing

    from diffusers import AutoPipelineForText2Image
    from rembg import remove

    print(f"\n[Stage 1/4] Loading stabilityai/sdxl-turbo on Colab GPU for {len(missing)} studio reference photos...")
    t0 = time.perf_counter()
    pipe = AutoPipelineForText2Image.from_pretrained(
        "stabilityai/sdxl-turbo",
        torch_dtype=torch.float16,
        variant="fp16",
    ).to("cuda")
    print(f"Loaded sdxl-turbo in {time.perf_counter() - t0:.1f}s")

    for idx, spec in enumerate(HERO_SPECS):
        aid = spec["id"]
        rgba_path = existing[aid]
        if rgba_path.exists() and not force_regen:
            continue
        gen = torch.Generator(device="cuda").manual_seed(20261209 + idx * 131)
        t_i = time.perf_counter()
        raw_im = pipe(
            prompt=spec["prompt"],
            num_inference_steps=4,
            guidance_scale=0.0,
            width=512,
            height=512,
            generator=gen,
        ).images[0]

        rgba = remove(raw_im).convert("RGBA")
        alpha = np.asarray(rgba)[:, :, 3]
        ys, xs = np.where(alpha > 20)
        if len(xs) > 100 and len(ys) > 100:
            x0, x1 = int(xs.min()), int(xs.max())
            y0, y1 = int(ys.min()), int(ys.max())
            crop = rgba.crop((x0, y0, x1 + 1, y1 + 1))
            side = int(max(crop.width, crop.height) * 1.18)
            canvas = Image.new("RGBA", (side, side), (255, 255, 255, 0))
            canvas.paste(crop, ((side - crop.width) // 2, (side - crop.height) // 2), crop)
            rgba = canvas.resize((512, 512), Image.Resampling.LANCZOS)

        rgba.save(rgba_path)
        white_bg = Image.new("RGBA", rgba.size, (248, 249, 250, 255))
        white_bg.alpha_composite(rgba)
        white_bg.convert("RGB").save(out_dir / f"{aid}_ref.png")
        print(f"  Ref [{aid}] generated + matted in {time.perf_counter() - t_i:.1f}s")

    del pipe
    gc.collect()
    torch.cuda.empty_cache()
    return existing


def normalize_mesh_bottom_origin(mesh: Any, target_faces: int | None = None) -> Any:
    """Normalize mesh center-X/Z, bottom at Y=0, max span = 1.0, preserving UVs & PBR textures!"""
    import trimesh

    # Ensure single Trimesh if wrapped in a Scene
    if isinstance(mesh, trimesh.Scene):
        geoms = list(mesh.geometry.values())
        if len(geoms) == 1:
            mesh = geoms[0]

    if target_faces and len(mesh.faces) > target_faces and not hasattr(mesh.visual, "uv"):
        with contextlib.suppress(Exception):
            mesh = mesh.simplify_quadric_decimation(face_count=target_faces)

    bounds = mesh.bounds
    size = np.maximum(bounds[1] - bounds[0], 1e-4)
    scale = 1.0 / float(size.max())
    cx = 0.5 * (bounds[0, 0] + bounds[1, 0])
    min_y = bounds[0, 1]
    cz = 0.5 * (bounds[0, 2] + bounds[1, 2])
    mesh.apply_translation([-cx, -min_y, -cz])
    mesh.apply_scale(scale)

    # Ensure textured meshes carry crisp roughness/metallic PBR tuning
    if hasattr(mesh.visual, "material") and mesh.visual.material is not None:
        with contextlib.suppress(Exception):
            mesh.visual.material.doubleSided = True
    return mesh


def apply_fallback_vertex_colors(
    mesh: Any,
    style: str,
) -> Any:
    """Fallback sculpted vertex coloring only if multi-view UV diffusion fails on a mesh."""
    import trimesh

    mesh = normalize_mesh_bottom_origin(mesh)
    verts = np.asarray(mesh.vertices, dtype=np.float32)
    norms = np.asarray(mesh.vertex_normals, dtype=np.float32)
    v_min = verts.min(axis=0)
    v_max = verts.max(axis=0)
    v_span = np.maximum(v_max - v_min, 1e-4)
    yn = (verts[:, 1] - v_min[1]) / v_span[1]
    xn = (verts[:, 0] - v_min[0]) / v_span[0]
    zn = (verts[:, 2] - v_min[2]) / v_span[2]
    ny = norms[:, 1]
    ao = np.clip(0.84 + 0.16 * np.clip(ny * 0.5 + 0.5, 0.0, 1.0), 0.78, 1.04)[:, None]

    palettes = {
        "stone_lion_snow": (np.array([138.0, 144.0, 152.0]), np.array([236.0, 241.0, 247.0])),
        "bamboo_steamer": (np.array([196.0, 150.0, 92.0]), np.array([242.0, 238.0, 228.0])),
        "delivery_ebike": (np.array([218.0, 222.0, 228.0]), np.array([236.0, 182.0, 38.0])),
        "snow_tree": (np.array([76.0, 58.0, 46.0]), np.array([238.0, 243.0, 249.0])),
        "red_plastic": (np.array([196.0, 42.0, 38.0]), np.array([214.0, 62.0, 56.0])),
        "stainless_prop": (np.array([186.0, 192.0, 199.0]), np.array([238.0, 228.0, 206.0])),
        "botanical_planter": (np.array([48.0, 108.0, 56.0]), np.array([92.0, 96.0, 102.0])),
        "anime_arcade": (np.array([224.0, 134.0, 202.0]), np.array([245.0, 238.0, 244.0])),
        "red_lantern": (np.array([196.0, 36.0, 32.0]), np.array([218.0, 178.0, 68.0])),
        "espresso_machine": (np.array([188.0, 194.0, 202.0]), np.array([96.0, 64.0, 44.0])),
    }
    c0, c1 = palettes.get(style, palettes["stone_lion_snow"])
    if style == "delivery_ebike":
        long_ax = xn if v_span[0] >= v_span[2] else zn
        rgb = np.tile(c0, (len(verts), 1))
        rgb[yn < 0.28] = np.array([38.0, 41.0, 46.0])
        rgb[(yn > 0.48) & (long_ax < 0.34)] = c1
    else:
        w = np.clip((ny - 0.35) / 0.45, 0.0, 1.0)[:, None]
        rgb = (c0 * (1.0 - w) + c1 * w)
    rgb = rgb.astype(np.float32) * ao
    rgb_lin = np.clip(np.power(np.clip(rgb / 255.0, 0.0, 1.0), 1.85) * 255.0, 0, 255).astype(np.uint8)
    rgba = np.concatenate([rgb_lin, np.full((len(verts), 1), 255, dtype=np.uint8)], axis=1)
    mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh, vertex_colors=rgba)
    return mesh


def _sample_uv_colors(mesh: Any) -> np.ndarray | None:
    """Sample RGB colors directly from UV baseColorTexture for preview contact sheet."""
    vis = getattr(mesh, "visual", None)
    if vis is None or not hasattr(vis, "uv") or vis.uv is None:
        return None
    mat = getattr(vis, "material", None)
    tex = getattr(mat, "baseColorTexture", None) if mat is not None else None
    if tex is None:
        return None
    tex_arr = np.asarray(tex.convert("RGB"), dtype=np.float32) / 255.0
    th, tw = tex_arr.shape[:2]
    uv = np.asarray(vis.uv, dtype=np.float32)
    u = np.clip((uv[:, 0] % 1.0) * (tw - 1), 0, tw - 1).astype(np.int32)
    v = np.clip((1.0 - (uv[:, 1] % 1.0)) * (th - 1), 0, th - 1).astype(np.int32)
    return tex_arr[v, u]


def render_software_preview(mesh: Any, size: int = 384) -> Image.Image:
    """Fast pure-NumPy 3/4 shaded software preview supporting both UV textures and vertex colors."""
    verts = np.asarray(mesh.vertices, dtype=np.float32)
    norms = np.asarray(mesh.vertex_normals, dtype=np.float32)

    cols_srgb = _sample_uv_colors(mesh)
    if cols_srgb is None:
        if hasattr(mesh.visual, "vertex_colors") and mesh.visual.vertex_colors is not None:
            cols = np.asarray(mesh.visual.vertex_colors[:, :3], dtype=np.float32) / 255.0
            cols_srgb = np.power(np.clip(cols, 0.0, 1.0), 1.0 / 1.85)
        else:
            cols_srgb = np.full((len(verts), 3), 0.72, dtype=np.float32)

    ay, ax = math.radians(32), math.radians(-18)
    Ry = np.array([[math.cos(ay), 0, math.sin(ay)], [0, 1, 0], [-math.sin(ay), 0, math.cos(ay)]], dtype=np.float32)
    Rx = np.array([[1, 0, 0], [0, math.cos(ax), -math.sin(ax)], [0, math.sin(ax), math.cos(ax)]], dtype=np.float32)
    R = Rx @ Ry
    ctr = np.array([0.0, 0.5 * float(verts[:, 1].max()), 0.0], dtype=np.float32)
    vr = (verts - ctr) @ R.T
    nr = norms @ R.T

    l1 = np.array([0.45, 0.72, 0.52], dtype=np.float32)
    l1 /= np.linalg.norm(l1)
    shade = 0.48 + 0.52 * np.clip(nr @ l1, 0.0, 1.0)
    lit = np.clip(cols_srgb * shade[:, None] * 255.0, 0, 255).astype(np.uint8)

    img = np.full((size, size, 3), [22, 24, 29], dtype=np.uint8)
    span = max(float(np.abs(vr[:, 0]).max()), float(np.abs(vr[:, 1]).max()), 0.35) * 2.25
    px = np.clip(((vr[:, 0] / span + 0.5) * (size - 1)).astype(np.int32), 1, size - 2)
    py = np.clip(((0.5 - vr[:, 1] / span) * (size - 1)).astype(np.int32), 1, size - 2)
    order = np.argsort(vr[:, 2])
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            img[py[order] + dy, px[order] + dx] = lit[order]
    return Image.fromarray(img)


def main() -> None:
    texgen_ready = ensure_environment()
    import trimesh

    assert torch.cuda.is_available(), "Colab CUDA GPU is required!"
    gpu_name = torch.cuda.get_device_name(0)
    cc = torch.cuda.get_device_capability()[0]
    dtype = torch.bfloat16 if cc >= 8 else torch.float16
    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    print(f"Colab GPU: {gpu_name} (sm_{cc}x, {vram_gb:.1f}GB VRAM, dtype={dtype})")

    out_dir = Path("/content/colab_heroes_out")
    shapes_dir = out_dir / "raw_shapes"
    out_dir.mkdir(parents=True, exist_ok=True)
    shapes_dir.mkdir(parents=True, exist_ok=True)

    ref_paths = generate_studio_references(out_dir)

    # [Stage 2/4] 3D Shape Generation (Hunyuan3D-2 flagship on A100 >= 24GB; 2mini fallback on T4)
    use_flagship = vram_gb >= 24.0
    repo_id = "tencent/Hunyuan3D-2" if use_flagship else "tencent/Hunyuan3D-2mini"
    sub_dir = "hunyuan3d-dit-v2-0" if use_flagship else "hunyuan3d-dit-v2-mini"
    octree_res = 320 if use_flagship else 256

    need_shape = [s for s in HERO_SPECS if not (shapes_dir / f"{s['id']}_shape.glb").exists()]
    shape_times: dict[str, tuple[float, float]] = {}
    if need_shape:
        print(f"\n[Stage 2/4] Loading {repo_id} ({sub_dir}, octree={octree_res}) for {len(need_shape)} shapes...")
        from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline

        t_load = time.perf_counter()
        shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
            repo_id,
            subfolder=sub_dir,
            use_safetensors=True,
            device="cuda",
        )
        print(f"Loaded {repo_id} in {time.perf_counter() - t_load:.1f}s")

        for spec in need_shape:
            aid = spec["id"]
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            t_g = time.perf_counter()
            ref_im = Image.open(ref_paths[aid]).convert("RGBA")
            mesh = shape_pipe(
                image=ref_im,
                num_inference_steps=32,
                octree_resolution=octree_res,
                num_chunks=25000,
            )[0]
            # Decimate gracefully before UV unwrapping so multi-view texture baking stays crisp & fast
            if len(mesh.faces) > spec["target_faces"]:
                with contextlib.suppress(Exception):
                    mesh = mesh.simplify_quadric_decimation(face_count=spec["target_faces"])
            shape_glb = shapes_dir / f"{aid}_shape.glb"
            shape_glb.write_bytes(mesh.export(file_type="glb"))
            gen_s = round(time.perf_counter() - t_g, 2)
            peak_gb = round(torch.cuda.max_memory_allocated() / (1024**3), 2)
            shape_times[aid] = (gen_s, peak_gb)
            print(f"  [SHAPE] {aid}: {len(mesh.faces):,} tris | {gen_s}s ({peak_gb} GB VRAM)")

        del shape_pipe
        gc.collect()
        torch.cuda.empty_cache()
    else:
        print(f"\n[Stage 2/4] Reusing all {len(HERO_SPECS)} cached raw shapes.")

    # [Stage 3/4] Hunyuan3D-2 Multi-View UV Texture Synthesis (Hunyuan3DPaintPipeline)
    tex_pipe = None
    uv_count = 0
    if texgen_ready:
        try:
            print(f"\n[Stage 3/4] Loading tencent/Hunyuan3D-2 UV Paint Pipeline on {gpu_name}...")
            from hy3dgen.texgen import Hunyuan3DPaintPipeline

            paint_sub = "hunyuan3d-paint-v2-0-turbo"
            tex_pipe = Hunyuan3DPaintPipeline.from_pretrained("tencent/Hunyuan3D-2", subfolder=paint_sub)
            if vram_gb < 22.0:
                tex_pipe.enable_model_cpu_offload()
            print("Loaded Hunyuan3DPaintPipeline successfully!")
        except Exception as exc:
            print(f"[WARN] Could not initialize Hunyuan3DPaintPipeline ({exc}); falling back to vertex PBR.")
            tex_pipe = None

    manifest = {
        "gpu": gpu_name,
        "vram_gb": round(vram_gb, 1),
        "dtype": str(dtype),
        "reference_model": "stabilityai/sdxl-turbo",
        "shape_model": repo_id,
        "texture_model": "tencent/Hunyuan3D-2/hunyuan3d-paint-v2-0-turbo" if tex_pipe else "vertex-pbr-fallback",
        "octree_resolution": octree_res,
        "assets": [],
    }
    preview_tiles: list[tuple[str, Image.Image, Image.Image, bool]] = []

    for spec in HERO_SPECS:
        aid = spec["id"]
        out_glb = out_dir / f"{aid}.glb"
        shape_mesh = trimesh.load(shapes_dir / f"{aid}_shape.glb", force="mesh")
        ref_im = Image.open(ref_paths[aid]).convert("RGBA")

        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        t_tex = time.perf_counter()
        used_uv_paint = False

        if tex_pipe is not None:
            try:
                painted = tex_pipe(shape_mesh, image=ref_im)
                mesh_clean = normalize_mesh_bottom_origin(painted)
                if hasattr(mesh_clean.visual, "uv") and mesh_clean.visual.uv is not None:
                    # Tune PBR dielectric vs metallic sheen while preserving true painted albedo
                    mat = getattr(mesh_clean.visual, "material", None)
                    if mat is not None:
                        with contextlib.suppress(Exception):
                            mat.roughnessFactor = float(spec["roughness"])
                            mat.metallicFactor = float(spec["metallic"])
                    used_uv_paint = True
                    uv_count += 1
            except Exception as exc:
                print(f"  [WARN] UV paint failed for {aid} ({exc}); applying vertex PBR fallback.")
                mesh_clean = apply_fallback_vertex_colors(shape_mesh, spec["shader_style"])
        else:
            mesh_clean = apply_fallback_vertex_colors(shape_mesh, spec["shader_style"])

        paint_s = round(time.perf_counter() - t_tex, 2)
        paint_peak = round(torch.cuda.max_memory_allocated() / (1024**3), 2)
        glb_bytes = mesh_clean.export(file_type="glb")
        out_glb.write_bytes(glb_bytes)

        prev_3d = render_software_preview(mesh_clean, size=384)
        prev_ref = Image.open(out_dir / f"{aid}_ref.png").resize((384, 384), Image.Resampling.LANCZOS)
        preview_tiles.append((spec["title"], prev_ref, prev_3d, used_uv_paint))

        gen_s, shape_peak = shape_times.get(aid, (0.0, 0.0))
        rec = {
            "id": aid,
            "title": spec["title"],
            "source_bvid": spec["source_bvid"],
            "uv_textured": used_uv_paint,
            "vertices": int(len(mesh_clean.vertices)),
            "triangles": int(len(mesh_clean.faces)),
            "size_bytes": len(glb_bytes),
            "shape_seconds": gen_s,
            "paint_seconds": paint_s,
            "peak_vram_gb": max(shape_peak, paint_peak),
        }
        manifest["assets"].append(rec)
        tag = "UV-PAINTED" if used_uv_paint else "VERTEX-PBR"
        print(
            f"  [{tag}] {aid}: {rec['triangles']:,} tris | {rec['size_bytes']/1024:.0f} KB | "
            f"paint={paint_s}s (peak {rec['peak_vram_gb']} GB)"
        )

    # [Stage 4/4] Save crisp 2-column grid visual audit sheet (5 rows x 2 pairs = 10 heroes!)
    cols_per_row = 2
    rows = (len(preview_tiles) + cols_per_row - 1) // cols_per_row
    tile_w = 320
    pair_w = tile_w * 2 + 12
    cell_w = pair_w + 28
    cell_h = tile_w + 48
    sheet = Image.new("RGB", (cols_per_row * cell_w + 24, rows * cell_h + 64), (14, 16, 20))
    draw = ImageDraw.Draw(sheet)
    draw.text(
        (20, 16),
        f"SpatialForge Colab {gpu_name} — {len(preview_tiles)}x Hunyuan3D-2 + Multi-View UV Texture Heroes ({uv_count}/{len(preview_tiles)} UV)",
        fill=(242, 244, 248),
    )
    for idx, (title, im_ref, im_3d, is_uv) in enumerate(preview_tiles):
        r = idx // cols_per_row
        c = idx % cols_per_row
        x0 = 16 + c * cell_w
        y0 = 52 + r * cell_h
        mode_lbl = "Hunyuan3D-2 UV" if is_uv else "Hunyuan3D-2 PBR"
        draw.text((x0 + 4, y0), f"{idx+1}. {title} [{mode_lbl}]", fill=(228, 232, 238))
        sheet.paste(im_ref.resize((tile_w, tile_w), Image.Resampling.LANCZOS), (x0, y0 + 22))
        sheet.paste(im_3d.resize((tile_w, tile_w), Image.Resampling.LANCZOS), (x0 + tile_w + 12, y0 + 22))
    sheet.save(out_dir / "colab_heroes_preview.png", optimize=True)

    (out_dir / "colab_heroes_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    out_zip = Path("/content/colab_hero_3d_assets.zip")
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(out_dir.iterdir()):
            if p.is_file():
                zf.write(p, p.name)
    print(f"\nDONE! Packed {out_zip} ({out_zip.stat().st_size / (1024 * 1024):.2f} MB) with {uv_count}/{len(preview_tiles)} UV-textured GLBs!")


if __name__ == "__main__":
    main()
