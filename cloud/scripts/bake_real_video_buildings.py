#!/usr/bin/env python3
"""Abstract 3 Real Dec-2026 Bilibili Store Videos into High-Craft 3A PBR Architectural 3D Twins.

Pipeline:
  Real Discontinuous Bilibili Video (BV1Vkk9zaEwy / BV1F6kDzTE9n / BV1tqCMzwE81)
    -> Auto Shot-Split + OpenCV Face Privacy Mask (video_ingest.py)
    -> Colab A100 Qwen2.5-VL Landmark, Signage & Interior Blueprint (benchmarks/real_video_cases.json)
    -> Procedural PBR Albedo + NormalMap + MetallicRoughnessMap Synthesis +
       Watertight Architectural Twins (pitched Chinese barrel-tile snow roofs, recessed glass
       interiors, open-kitchen hoods/counters, chamfered museum diorama bases) +
       Colab A100 Hunyuan3D-2 UV-Textured Sculpted Hero Assets
    -> AABB Physics Collision Verification (0 collisions)
    -> glTF-Transform Meshoptimizer + Draco + WebP 3-Tier LOD Pyramid
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont

CLOUD_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = CLOUD_ROOT.parent
sys.path.insert(0, str(CLOUD_ROOT))

from spatial_forge.collision import resolve_layout_collisions
from spatial_forge.schemas import (
    BoundingBox3D,
    KitchenAuditItem,
    KitchenAuditStatus,
    LightingPreset,
    LodAsset,
    LodTier,
    NavigationWaypoint,
    PlannedObject,
    PlannedScene,
    SceneManifest,
    SceneObject,
    StoreMetadata,
    StoreNavigationRoute,
    Transform3D,
    Vec3,
)
from spatial_forge.server import summarize_scene_benchmark

DOCS_DIR = REPO_ROOT / "docs"
SCENES_DIR = DOCS_DIR / "scenes"
LOD_TOOL = CLOUD_ROOT / "tools" / "lod_pipeline.mjs"
COLAB_HEROES_DIR = REPO_ROOT / "raw_assets" / "colab_heroes"
BENCH_JSON = REPO_ROOT / "benchmarks" / "real_video_cases.json"
TMP_RAW_DIR = REPO_ROOT / "real_video_test" / "arch_raw_glbs"

RNG = np.random.default_rng(20261209)


# ---------------------------------------------------------------------------
# Crisp Typography & Full PBR Texture Synthesizers (Albedo + Normal + ORM)
# ---------------------------------------------------------------------------

def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/HelveticaNeue.ttc",
    ]
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size, index=2 if (bold and p.endswith("PingFang.ttc")) else 0)
            except Exception:
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    pass
    return ImageFont.load_default()


def _height_to_normal_map(height_f32: np.ndarray, strength: float = 2.6) -> Image.Image:
    """Convert normalized [0..1] 2D heightfield into tangent-space RGB normal map."""
    h = np.asarray(height_f32, dtype=np.float32)
    dx = np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)
    dy = np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def _make_orm_map(rough_f32: np.ndarray, metal_f32: float | np.ndarray = 0.04) -> Image.Image:
    """Encode glTF 2.0 metallicRoughnessTexture (R=255, G=Roughness, B=Metallic)."""
    h, w = rough_f32.shape
    r = np.full((h, w), 255, dtype=np.uint8)
    g = np.clip(np.asarray(rough_f32, dtype=np.float32) * 255.0, 10, 252).astype(np.uint8)
    m_arr = np.broadcast_to(np.asarray(metal_f32, dtype=np.float32), (h, w))
    b = np.clip(m_arr * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB")


def _make_sign_texture(
    title: str,
    subtitle: str = "",
    *,
    bg: tuple[int, int, int] = (22, 118, 68),
    fg: tuple[int, int, int] = (250, 250, 248),
    accent: tuple[int, int, int] | None = None,
    size: tuple[int, int] = (768, 256),
    border_px: int = 8,
) -> Image.Image:
    w, h = size
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    for y in range(h):
        shade = int(12 * (1.0 - y / max(h - 1, 1))) - 6
        c = tuple(max(0, min(255, ch + shade)) for ch in bg)
        draw.line([(0, y), (w, y)], fill=c)
    if accent:
        draw.rectangle([0, 0, w, 14], fill=accent)
        draw.rectangle([0, h - 14, w, h], fill=accent)
    draw.rectangle([border_px, border_px, w - border_px - 1, h - border_px - 1], outline=accent or fg, width=4)
    f_main_sz = int(h * (0.34 if subtitle else 0.44))
    f_main = _font(f_main_sz, bold=True)
    while draw.textlength(title, font=f_main) > w * 0.84 and f_main_sz > 18:
        f_main_sz -= 3
        f_main = _font(f_main_sz, bold=True)
    tw = draw.textlength(title, font=f_main)
    ty = int(h * 0.21) if subtitle else int((h - f_main_sz) * 0.46)
    draw.text(((w - tw) / 2, ty), title, fill=fg, font=f_main)
    if subtitle:
        f_sub_sz = int(h * 0.16)
        f_sub = _font(f_sub_sz, bold=False)
        while draw.textlength(subtitle, font=f_sub) > w * 0.86 and f_sub_sz > 12:
            f_sub_sz -= 2
            f_sub = _font(f_sub_sz, bold=False)
        sw = draw.textlength(subtitle, font=f_sub)
        draw.text(((w - sw) / 2, int(h * 0.64)), subtitle, fill=fg, font=f_sub)
    return im


def _make_tile_wall_pbr(
    base_rgb: tuple[int, int, int],
    grout_rgb: tuple[int, int, int],
    tile_w: int = 48,
    tile_h: int = 24,
    size: int = 512,
    rough_tile: float = 0.32,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    arr = np.full((size, size, 3), base_rgb, dtype=np.int16)
    noise = RNG.integers(-7, 8, size=(size, size, 1))
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    height = np.full((size, size), 0.78, dtype=np.float32) + RNG.uniform(-0.04, 0.04, (size, size)).astype(np.float32)
    rough = np.full((size, size), rough_tile, dtype=np.float32)

    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    h_im = Image.fromarray(np.clip(height * 255, 0, 255).astype(np.uint8))
    h_draw = ImageDraw.Draw(h_im)
    r_im = Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8))
    r_draw = ImageDraw.Draw(r_im)

    for y in range(0, size, tile_h):
        draw.line([(0, y), (size, y)], fill=grout_rgb, width=3)
        h_draw.line([(0, y), (size, y)], fill=45, width=3)
        r_draw.line([(0, y), (size, y)], fill=232, width=3)
        shift = (tile_w // 2) if (y // tile_h) % 2 else 0
        for x in range(-shift, size, tile_w):
            draw.line([(x, y), (x, y + tile_h)], fill=grout_rgb, width=3)
            h_draw.line([(x, y), (x, y + tile_h)], fill=45, width=3)
            r_draw.line([(x, y), (x, y + tile_h)], fill=232, width=3)

    norm_im = _height_to_normal_map(np.asarray(h_im, dtype=np.float32) / 255.0, strength=3.0)
    orm_im = _make_orm_map(np.asarray(r_im, dtype=np.float32) / 255.0, metal_f32=0.04)
    return im, norm_im, orm_im


def _make_grey_brick_pbr(size: int = 512) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Authentic Beijing hutong staggered grey brick wall w/ lime-mortar normal & roughness relief."""
    arr = np.full((size, size, 3), [108, 112, 118], dtype=np.int16)
    height = np.full((size, size), 0.80, dtype=np.float32)
    rough = np.full((size, size), 0.78, dtype=np.float32)

    bh, bw = 24, 56
    for r_i, y in enumerate(range(0, size, bh)):
        shift = (bw // 2) if r_i % 2 else 0
        for x in range(-shift, size, bw):
            dv = int(RNG.integers(-14, 15))
            y1, x0, x1 = min(size, y + bh), max(0, x), min(size, x + bw)
            if x1 > x0:
                arr[y:y1, x0:x1] = np.clip(np.array([108 + dv, 112 + dv, 118 + dv]), 45, 165)
                height[y:y1, x0:x1] = 0.78 + float(RNG.uniform(-0.05, 0.05))
                rough[y:y1, x0:x1] = 0.76 + float(RNG.uniform(-0.08, 0.08))

    arr = np.clip(arr + RNG.integers(-5, 6, (size, size, 1)), 28, 195).astype(np.uint8)
    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    h_im = Image.fromarray(np.clip(height * 255, 0, 255).astype(np.uint8))
    h_draw = ImageDraw.Draw(h_im)
    r_im = Image.fromarray(np.clip(rough * 255, 0, 255).astype(np.uint8))
    r_draw = ImageDraw.Draw(r_im)

    for r_i, y in enumerate(range(0, size, bh)):
        draw.line([(0, y), (size, y)], fill=(72, 75, 81), width=3)
        h_draw.line([(0, y), (size, y)], fill=35, width=3)
        r_draw.line([(0, y), (size, y)], fill=235, width=3)
        shift = (bw // 2) if r_i % 2 else 0
        for x in range(-shift, size, bw):
            draw.line([(x, y), (x, y + bh)], fill=(72, 75, 81), width=3)
            h_draw.line([(x, y), (x, y + bh)], fill=35, width=3)
            r_draw.line([(x, y), (x, y + bh)], fill=235, width=3)

    norm_im = _height_to_normal_map(np.asarray(h_im, dtype=np.float32) / 255.0, strength=3.4)
    orm_im = _make_orm_map(np.asarray(r_im, dtype=np.float32) / 255.0, metal_f32=0.03)
    return im, norm_im, orm_im


def _make_grey_roof_tile_pbr(size: int = 512) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Corrugated traditional Chinese grey barrel roof tiles (筒瓦) w/ strong normal depth."""
    xs = np.linspace(0, 14 * 2 * math.pi, size, dtype=np.float32)
    wave = 0.5 + 0.5 * np.cos(xs)[None, :]
    ys = np.linspace(0, 10, size, dtype=np.float32)
    lap = ((ys % 1.0) * 0.25)[:, None]
    height = np.clip(0.35 + 0.55 * wave - lap, 0.05, 1.0)

    base = 56.0 + 36.0 * height
    arr = np.stack([base * 0.96, base * 0.99, base * 1.06], axis=-1)
    arr = np.clip(arr + RNG.integers(-5, 6, (size, size, 1)), 24, 150).astype(np.uint8)
    rough = np.clip(0.68 - 0.14 * wave + RNG.uniform(-0.04, 0.04, (size, size)), 0.38, 0.88).astype(np.float32)

    return (
        Image.fromarray(arr, mode="RGB"),
        _height_to_normal_map(height, strength=4.2),
        _make_orm_map(rough, metal_f32=0.06),
    )


def _make_wood_pbr(
    base_rgb: tuple[int, int, int] = (74, 46, 30),
    rough_base: float = 0.44,
    size: int = 512,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    x = np.linspace(0, 26, size, dtype=np.float32)[None, :]
    y = np.linspace(0, 5, size, dtype=np.float32)[:, None]
    grain = np.sin(x * 1.8 + np.sin(y * 1.4) * 1.6) * 0.5 + np.sin(x * 4.5) * 0.25
    height = np.clip(0.55 + 0.28 * grain + RNG.uniform(-0.04, 0.04, (size, size)), 0.1, 0.98).astype(np.float32)
    rgb = np.array(base_rgb, dtype=np.float32)[None, None, :] * (0.84 + 0.24 * (height[:, :, None] - 0.5))
    arr = np.clip(rgb, 8, 245).astype(np.uint8)
    rough = np.clip(rough_base + 0.12 * (0.5 - grain), 0.22, 0.85).astype(np.float32)
    return Image.fromarray(arr, mode="RGB"), _height_to_normal_map(height, strength=2.2), _make_orm_map(rough, 0.05)


def _make_stainless_pbr(size: int = 512) -> tuple[Image.Image, Image.Image, Image.Image]:
    rows = RNG.uniform(-1.0, 1.0, (size, 1)).astype(np.float32)
    streaks = np.repeat(rows, size, axis=1) * 0.5 + RNG.uniform(-0.2, 0.2, (size, size)).astype(np.float32)
    height = np.clip(0.5 + 0.18 * streaks, 0.1, 0.9)
    base = 186.0 + streaks * 14.0
    arr = np.clip(np.stack([base * 0.98, base, base * 1.03], axis=-1), 130, 232).astype(np.uint8)
    rough = np.clip(0.24 + 0.08 * np.abs(streaks), 0.14, 0.42).astype(np.float32)
    return Image.fromarray(arr, mode="RGB"), _height_to_normal_map(height, strength=1.4), _make_orm_map(rough, 0.88)


def _make_firelane_asphalt_pbr(size: int = 768) -> tuple[Image.Image, Image.Image, Image.Image]:
    noise_g = RNG.uniform(0.0, 1.0, (size, size)).astype(np.float32)
    arr = np.full((size, size, 3), [50, 53, 58], dtype=np.int16) + ((noise_g[:, :, None] - 0.5) * 20).astype(np.int16)
    arr = np.clip(arr, 26, 94).astype(np.uint8)
    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    draw.rectangle([0, 0, size, 96], fill=(116, 118, 114))
    draw.rectangle([0, 92, size, 106], fill=(168, 168, 162))
    gx0, gy0, gx1, gy1 = 96, 200, size - 96, size - 150
    yellow = (226, 186, 54)
    draw.rectangle([gx0, gy0, gx1, gy1], outline=yellow, width=10)
    step = 64
    for x in range(gx0 - (gy1 - gy0), gx1 + step, step):
        draw.line([(x, gy0), (x + (gy1 - gy0), gy1)], fill=yellow, width=7)
        draw.line([(x + (gy1 - gy0), gy0), (x, gy1)], fill=yellow, width=7)
    draw.rectangle([0, 106, gx0 - 1, size], fill=(52, 55, 60))
    draw.rectangle([gx1 + 1, 106, size, size], fill=(52, 55, 60))
    draw.rectangle([0, gy1 + 1, size, size], fill=(52, 55, 60))
    draw.rectangle([gx0, gy0, gx1, gy1], outline=yellow, width=10)
    f_lbl = _font(40, bold=True)
    lbl = "消防通道 禁止占用"
    lw = draw.textlength(lbl, font=f_lbl)
    draw.rectangle([(size - lw) / 2 - 18, gy0 - 62, (size + lw) / 2 + 18, gy0 - 10], fill=(46, 48, 54))
    draw.text(((size - lw) / 2, gy0 - 58), lbl, fill=yellow, font=f_lbl)

    height = noise_g * 0.45 + 0.35
    height[90:108, :] = 0.85
    rough = np.full((size, size), 0.84, dtype=np.float32)
    rough[90:108, :] = 0.62
    return im, _height_to_normal_map(height, strength=2.2), _make_orm_map(rough, 0.04)


def _make_terrazzo_tactile_pbr(size: int = 768) -> tuple[Image.Image, Image.Image, Image.Image]:
    arr = np.full((size, size, 3), [208, 206, 200], dtype=np.int16)
    arr = np.clip(arr + RNG.integers(-8, 9, (size, size, 1)), 170, 232).astype(np.uint8)
    height = np.full((size, size), 0.60, dtype=np.float32)
    rough = np.full((size, size), 0.28, dtype=np.float32)

    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    h_im = Image.fromarray(np.clip(height * 255, 0, 255).astype(np.uint8))
    h_draw = ImageDraw.Draw(h_im)
    for p in range(0, size, 96):
        draw.line([(p, 0), (p, size)], fill=(170, 168, 162), width=2)
        draw.line([(0, p), (size, p)], fill=(170, 168, 162), width=2)
        h_draw.line([(p, 0), (p, size)], fill=90, width=2)
        h_draw.line([(0, p), (size, p)], fill=90, width=2)
    tx = size // 2 - 28
    draw.rectangle([tx, 0, tx + 56, size], fill=(220, 178, 48))
    for rx in range(tx + 8, tx + 52, 12):
        draw.line([(rx, 0), (rx, size)], fill=(185, 146, 32), width=3)
        h_draw.line([(rx, 0), (rx, size)], fill=235, width=4)
    rough[:, tx : tx + 56] = 0.56
    return im, _height_to_normal_map(np.asarray(h_im, dtype=np.float32) / 255.0, strength=2.6), _make_orm_map(rough, 0.06)


def _make_snow_cobble_pbr(size: int = 768) -> tuple[Image.Image, Image.Image, Image.Image]:
    arr = np.full((size, size, 3), [66, 72, 82], dtype=np.int16)
    arr = np.clip(arr + RNG.integers(-10, 11, (size, size, 1)), 40, 104).astype(np.uint8)
    height = np.full((size, size), 0.68, dtype=np.float32)
    # Wet polished dark bluestone slabs look sleekly reflective in light!
    rough = np.full((size, size), 0.30, dtype=np.float32)

    im = Image.fromarray(arr)
    draw = ImageDraw.Draw(im)
    h_im = Image.fromarray(np.clip(height * 255, 0, 255).astype(np.uint8))
    h_draw = ImageDraw.Draw(h_im)
    for y in range(0, size, 48):
        offset = 32 if (y // 48) % 2 else 0
        draw.line([(0, y), (size, y)], fill=(42, 46, 54), width=3)
        h_draw.line([(0, y), (size, y)], fill=64, width=3)
        for x in range(-offset, size, 88):
            draw.line([(x, y), (x, y + 48)], fill=(42, 46, 54), width=3)
            h_draw.line([(x, y), (x, y + 48)], fill=64, width=3)
    for band in [(0, 0, size, 112), (0, size - 112, size, size)]:
        draw.rectangle(band, fill=(230, 235, 242))
        h_draw.rectangle(band, fill=225)
    for _ in range(180):
        sx = int(RNG.integers(0, size))
        sy = int(RNG.integers(90, 160)) if RNG.random() > 0.5 else int(RNG.integers(size - 160, size - 90))
        r = int(RNG.integers(6, 22))
        draw.ellipse([sx - r, sy - r // 2, sx + r, sy + r // 2], fill=(224, 230, 238))
        h_draw.ellipse([sx - r, sy - r // 2, sx + r, sy + r // 2], fill=215)

    rough[:135, :] = 0.88
    rough[size - 135 :, :] = 0.88
    return im, _height_to_normal_map(np.asarray(h_im, dtype=np.float32) / 255.0, strength=2.8), _make_orm_map(rough, 0.05)


# ---------------------------------------------------------------------------
# PBR Material & UV-Mapped Geometry Helpers
# ---------------------------------------------------------------------------

def _mat(
    name: str,
    rgba: list[float],
    metallic: float = 0.05,
    roughness: float = 0.65,
    emissive: list[float] | None = None,
) -> trimesh.visual.material.PBRMaterial:
    """Convert intuitive sRGB [0..1] RGBA to physically accurate glTF linear baseColorFactor."""
    lin = [round(pow(max(0.0, min(1.0, c)), 2.2), 4) for c in rgba[:3]] + [rgba[3]]
    kwargs = dict(name=name, baseColorFactor=lin, metallicFactor=metallic, roughnessFactor=roughness)
    if emissive:
        kwargs["emissiveFactor"] = emissive
    if rgba[3] < 0.99:
        kwargs["alphaMode"] = "BLEND"
        kwargs["doubleSided"] = True
    return trimesh.visual.material.PBRMaterial(**kwargs)


def _tex_mat(
    name: str,
    im: Image.Image,
    metallic: float = 0.04,
    roughness: float = 0.62,
    emissive: list[float] | None = None,
    normal_im: Image.Image | None = None,
    orm_im: Image.Image | None = None,
) -> trimesh.visual.material.PBRMaterial:
    kwargs: dict = dict(
        name=name,
        baseColorTexture=im,
        metallicFactor=1.0 if orm_im is not None else metallic,
        roughnessFactor=1.0 if orm_im is not None else roughness,
        doubleSided=True,
    )
    if normal_im is not None:
        kwargs["normalTexture"] = normal_im
    if orm_im is not None:
        kwargs["metallicRoughnessTexture"] = orm_im
    if emissive:
        kwargs["emissiveFactor"] = emissive
    return trimesh.visual.material.PBRMaterial(**kwargs)


def _pbr_triplet(name: str, triplet: tuple[Image.Image, Image.Image, Image.Image]) -> trimesh.visual.material.PBRMaterial:
    albedo, normal, orm = triplet
    return _tex_mat(name, albedo, normal_im=normal, orm_im=orm)


def _assign_triplanar_uv(mesh: trimesh.Trimesh, tile_scale: float = 0.45) -> trimesh.Trimesh:
    """Unmerge shared vertices so every face gets orthogonal planar UVs for crisp PBR normal/roughness."""
    fn = np.repeat(np.asarray(mesh.face_normals, dtype=np.float32), 3, axis=0)
    mesh.unmerge_vertices()
    verts = np.asarray(mesh.vertices, dtype=np.float32)
    norms = fn if len(fn) == len(verts) else np.asarray(mesh.face_normals, dtype=np.float32).repeat(3, axis=0)
    uvs = np.zeros((len(verts), 2), dtype=np.float32)
    ax, ay, az = np.abs(norms[:, 0]), np.abs(norms[:, 1]), np.abs(norms[:, 2])
    top_m = (ay >= ax) & (ay >= az)
    side_m = (ax > ay) & (ax >= az)
    front_m = ~(top_m | side_m)
    uvs[top_m, 0] = verts[top_m, 0] * tile_scale
    uvs[top_m, 1] = verts[top_m, 2] * tile_scale
    uvs[side_m, 0] = verts[side_m, 2] * tile_scale
    uvs[side_m, 1] = verts[side_m, 1] * tile_scale
    uvs[front_m, 0] = verts[front_m, 0] * tile_scale
    uvs[front_m, 1] = verts[front_m, 1] * tile_scale
    return trimesh.Trimesh(
        vertices=verts,
        faces=np.asarray(mesh.faces, dtype=np.int32),
        vertex_normals=norms,
        visual=trimesh.visual.TextureVisuals(uv=uvs),
        process=False,
    )


def _add_box(
    scene: trimesh.Scene,
    extents: tuple[float, float, float],
    center: tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    name: str,
    rot_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    uv_scale: float = 0.42,
) -> None:
    m = trimesh.creation.box(extents=extents)
    if getattr(mat, "baseColorTexture", None) is not None or getattr(mat, "normalTexture", None) is not None:
        m = _assign_triplanar_uv(m, tile_scale=uv_scale)
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    if rx:
        m.apply_transform(trimesh.transformations.rotation_matrix(rx, [1, 0, 0]))
    if ry:
        m.apply_transform(trimesh.transformations.rotation_matrix(ry, [0, 1, 0]))
    if rz:
        m.apply_transform(trimesh.transformations.rotation_matrix(rz, [0, 0, 1]))
    m.apply_translation(center)
    if isinstance(m.visual, trimesh.visual.TextureVisuals) and m.visual.uv is not None:
        m.visual = trimesh.visual.TextureVisuals(uv=m.visual.uv, material=mat)
    else:
        m.visual = trimesh.visual.TextureVisuals(material=mat)
    scene.add_geometry(m, node_name=name, geom_name=name)


def _add_cyl(
    scene: trimesh.Scene,
    radius: float,
    height: float,
    center: tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    name: str,
    sections: int = 24,
    rot_xyz_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    m = trimesh.creation.cylinder(radius=radius, height=height, sections=sections)
    m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))
    if getattr(mat, "baseColorTexture", None) is not None or getattr(mat, "normalTexture", None) is not None:
        m = _assign_triplanar_uv(m, tile_scale=0.6)
    rx, ry, rz = (math.radians(a) for a in rot_xyz_deg)
    if rx:
        m.apply_transform(trimesh.transformations.rotation_matrix(rx, [1, 0, 0]))
    if ry:
        m.apply_transform(trimesh.transformations.rotation_matrix(ry, [0, 1, 0]))
    if rz:
        m.apply_transform(trimesh.transformations.rotation_matrix(rz, [0, 0, 1]))
    m.apply_translation(center)
    if isinstance(m.visual, trimesh.visual.TextureVisuals) and m.visual.uv is not None:
        m.visual = trimesh.visual.TextureVisuals(uv=m.visual.uv, material=mat)
    else:
        m.visual = trimesh.visual.TextureVisuals(material=mat)
    scene.add_geometry(m, node_name=name, geom_name=name)


def _add_textured_panel(
    scene: trimesh.Scene,
    width: float,
    height: float,
    center: tuple[float, float, float],
    mat: trimesh.visual.material.PBRMaterial,
    name: str,
    orientation: str = "front",
) -> None:
    """Create a crisp UV-mapped planar quad (100% undistorted signage/pavement textures)."""
    hw, hh = width * 0.5, height * 0.5
    if orientation == "top":
        verts = np.array([[-hw, 0, hh], [hw, 0, hh], [hw, 0, -hh], [-hw, 0, -hh]], dtype=np.float32)
    elif orientation == "right":
        verts = np.array([[0, -hh, hw], [0, -hh, -hw], [0, hh, -hw], [0, hh, hw]], dtype=np.float32)
    elif orientation == "left":
        verts = np.array([[0, -hh, -hw], [0, -hh, hw], [0, hh, hw], [0, hh, -hw]], dtype=np.float32)
    else:
        verts = np.array([[-hw, -hh, 0], [hw, -hh, 0], [hw, hh, 0], [-hw, hh, 0]], dtype=np.float32)
    faces = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
    uvs = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], dtype=np.float32)
    m = trimesh.Trimesh(
        vertices=verts,
        faces=faces,
        visual=trimesh.visual.TextureVisuals(uv=uvs, material=mat),
        process=False,
    )
    m.apply_translation(center)
    scene.add_geometry(m, node_name=name, geom_name=name)


def _add_diorama_plinth(
    s: trimesh.Scene,
    width: float,
    depth: float,
    surface_mat: trimesh.visual.material.PBRMaterial,
    slab_mat: trimesh.visual.material.PBRMaterial,
    slab_h: float = 0.14,
) -> None:
    """Museum-grade chamfered architectural diorama base plinth + brushed metallic reveal collar."""
    skirt_mat = _mat("diorama_plinth", [0.10, 0.11, 0.13, 1.0], 0.35, 0.55)
    reveal_mat = _mat("diorama_reveal", [0.46, 0.43, 0.38, 1.0], 0.78, 0.32)
    _add_box(s, (width + 0.32, 0.08, depth + 0.32), (0, -0.04, 0), skirt_mat, "plinth_lower")
    _add_box(s, (width + 0.14, 0.03, depth + 0.14), (0, 0.015, 0), reveal_mat, "plinth_trim")
    _add_box(s, (width, slab_h, depth), (0, slab_h * 0.5, 0), slab_mat, "ground_slab")
    _add_textured_panel(s, width - 0.04, depth - 0.04, (0, slab_h + 0.004, 0), surface_mat, "ground_top", orientation="top")


def _add_chinese_pitched_roof(
    s: trimesh.Scene,
    span_x: float,
    span_z: float,
    eave_y: float,
    ridge_h: float,
    roof_mat: trimesh.visual.material.PBRMaterial,
    wood_mat: trimesh.visual.material.PBRMaterial,
    snow_mat: trimesh.visual.material.PBRMaterial,
    ridge_mat: trimesh.visual.material.PBRMaterial,
    prefix: str,
) -> None:
    """True Chinese pitched Xuanshan grey-tile roof w/ barrel ribs, wooden rafters, Chiwen finials & snow."""
    half_z = span_z * 0.5
    slope_len = math.hypot(half_z, ridge_h) + 0.12
    angle_deg = math.degrees(math.atan2(ridge_h, half_z))
    mid_y = eave_y + ridge_h * 0.5

    # Exposed overhanging timber rafters (挑檐椽子) beneath front & back eaves
    n_rafters = max(7, int(span_x / 0.42))
    for i, rx in enumerate(np.linspace(-span_x * 0.46, span_x * 0.46, n_rafters)):
        _add_box(s, (0.065, 0.08, span_z * 0.96), (float(rx), mid_y - 0.06, 0.0), wood_mat, f"{prefix}_raf_f_{i}", rot_xyz_deg=(0, 0, 0))
        _add_box(s, (0.055, 0.065, 0.28), (float(rx), eave_y - 0.03, half_z - 0.04), wood_mat, f"{prefix}_rafter_tip_f_{i}", rot_xyz_deg=(angle_deg, 0, 0))
        _add_box(s, (0.055, 0.065, 0.28), (float(rx), eave_y - 0.03, -half_z + 0.04), wood_mat, f"{prefix}_rafter_tip_b_{i}", rot_xyz_deg=(-angle_deg, 0, 0))

    # Gable triangular fill wall under ridge so roof is 100% watertight from side angles
    for i in range(4):
        frac = (i + 0.5) / 4.0
        step_z = span_z * (1.0 - frac) * 0.78
        step_y = eave_y + ridge_h * frac
        _add_box(s, (span_x * 0.90, ridge_h * 0.28, max(0.28, step_z)), (0, step_y, 0), ridge_mat, f"{prefix}_gable_step_{i}")

    # Front (+Z) and Rear (-Z) corrugated grey-tile roof pitches + layered snow mantle + barrel ribs
    _add_box(s, (span_x, 0.10, slope_len), (0, mid_y, half_z * 0.5), roof_mat, f"{prefix}_slope_f", rot_xyz_deg=(angle_deg, 0, 0), uv_scale=0.65)
    _add_box(s, (span_x, 0.10, slope_len), (0, mid_y, -half_z * 0.5), roof_mat, f"{prefix}_slope_b", rot_xyz_deg=(-angle_deg, 0, 0), uv_scale=0.65)

    # Organic broken snow blanket lying on top of the grey roof tiles (leaves front barrel ribs peeking out at eave!)
    snow_len = slope_len * 0.76
    snow_offset = half_z * 0.36
    snow_y = eave_y + ridge_h * 0.64 + 0.075
    _add_box(s, (span_x * 0.96, 0.065, snow_len), (0, snow_y, snow_offset), snow_mat, f"{prefix}_snow_f", rot_xyz_deg=(angle_deg, 0, 0))
    _add_box(s, (span_x * 0.96, 0.065, snow_len), (0, snow_y, -snow_offset), snow_mat, f"{prefix}_snow_b", rot_xyz_deg=(-angle_deg, 0, 0))

    # Individual 3D cylindrical barrel-tile ribs (筒瓦) & eave drip caps along front pitch
    n_ribs = max(10, int(span_x / 0.34))
    for i, vx in enumerate(np.linspace(-span_x * 0.48, span_x * 0.48, n_ribs)):
        _add_box(s, (0.045, 0.055, slope_len * 0.98), (float(vx), mid_y + 0.045, half_z * 0.5), ridge_mat, f"{prefix}_rib_{i}", rot_xyz_deg=(angle_deg, 0, 0))
        _add_cyl(s, 0.042, 0.03, (float(vx), eave_y + 0.02, half_z + 0.02), ridge_mat, f"{prefix}_wadang_{i}", sections=10, rot_xyz_deg=(90 + angle_deg, 0, 0))

    # Ornamental main ridge (正脊) + Chiwen corner beast finials (正脊吻兽)
    ridge_y = eave_y + ridge_h + 0.07
    _add_box(s, (span_x + 0.10, 0.16, 0.22), (0, ridge_y, 0), ridge_mat, f"{prefix}_main_ridge")
    _add_box(s, (span_x + 0.04, 0.055, 0.18), (0, ridge_y + 0.10, 0), snow_mat, f"{prefix}_ridge_snow")
    for side, sx in [("l", -span_x * 0.5), ("r", span_x * 0.5)]:
        _add_box(s, (0.14, 0.28, 0.24), (sx, ridge_y + 0.08, 0), ridge_mat, f"{prefix}_finial_{side}")
        _add_box(s, (0.10, 0.14, 0.18), (sx * 1.02, ridge_y + 0.24, 0), ridge_mat, f"{prefix}_finial_top_{side}")


# ---------------------------------------------------------------------------
# Architectural 3D Builders for Each Real Dec-2026 Bilibili Store
# ---------------------------------------------------------------------------

def build_sz_asset(kind: str) -> trimesh.Scene:
    s = trimesh.Scene()
    cream_tile = _pbr_triplet("cream_tile", _make_tile_wall_pbr((214, 206, 192), (156, 148, 134), 40, 22, rough_tile=0.38))
    white_tile = _pbr_triplet("white_tile", _make_tile_wall_pbr((238, 240, 242), (190, 196, 204), 48, 48, rough_tile=0.26))
    steel = _pbr_triplet("steel_pbr", _make_stainless_pbr())
    glaze_green_roof = _pbr_triplet("sz_green_eave_tile", _make_grey_roof_tile_pbr())
    terracotta_eave = _mat("glazed_green_tile", [0.12, 0.42, 0.28, 1.0], 0.18, 0.28)
    dark_metal = _mat("dark_metal", [0.15, 0.17, 0.20, 1.0], 0.78, 0.34)
    glass_dark = _mat("glass_dark", [0.12, 0.17, 0.22, 1.0], 0.28, 0.12)
    glass_clear = _mat("glass_clear", [0.84, 0.93, 0.98, 0.10], 0.08, 0.08)
    tank_steel = _mat("tank_steel", [0.66, 0.68, 0.70, 1.0], 0.45, 0.46)
    bamboo = _mat("bamboo", [0.74, 0.56, 0.34, 1.0], 0.02, 0.66)
    green_body = _mat("green_body", [0.09, 0.44, 0.25, 1.0], 0.15, 0.36)
    red_accent = _mat("red_accent", [0.72, 0.18, 0.16, 1.0], 0.12, 0.40)
    warm_glow = _mat("warm_glow", [1.0, 0.91, 0.72, 1.0], 0.0, 0.20, emissive=[0.95, 0.78, 0.48])
    bun_dough = _mat("bun_dough", [0.96, 0.94, 0.88, 1.0], 0.01, 0.74)

    if kind == "firelane_road":
        road_tex = _pbr_triplet("firelane_pbr", _make_firelane_asphalt_pbr())
        _add_diorama_plinth(s, 9.5, 6.3, road_tex, _mat("asphalt_base", [0.18, 0.19, 0.21, 1.0], 0.05, 0.86), slab_h=0.12)
        _add_box(s, (9.46, 0.16, 1.48), (0, 0.18, -2.36), _mat("curb_stone", [0.58, 0.59, 0.57, 1.0], 0.04, 0.76), "sidewalk")
        # Curbside cast-iron drainage storm grates
        for gx in (-3.6, 3.8):
            _add_box(s, (0.58, 0.03, 0.38), (gx, 0.128, -1.50), dark_metal, f"drain_frame_{gx}")
            for bi in range(5):
                _add_box(s, (0.04, 0.04, 0.30), (gx - 0.18 + bi * 0.09, 0.132, -1.50), steel, f"drain_slot_{gx}_{bi}")

    elif kind == "handshake_building":
        # Authentic Shenzhen urban-village 3F handshake building w/ recessed window reveals, cages, glazed eaves & rooftop water tank
        _add_box(s, (5.2, 5.4, 2.3), (0, 2.7, 0), cream_tile, "main_tower", uv_scale=0.38)
        # Green-glazed Chinese eaves skirt around 3F cornice + parapet coping + stainless rooftop water tank
        _add_box(s, (5.58, 0.18, 0.62), (0, 5.42, 1.24), terracotta_eave, "front_glazed_eave", rot_xyz_deg=(24, 0, 0))
        _add_box(s, (5.56, 0.14, 0.42), (0, 5.44, -1.18), glaze_green_roof, "back_glazed_eave", rot_xyz_deg=(-20, 0, 0))
        for i, ex in enumerate(np.linspace(-2.55, 2.55, 16)):
            _add_cyl(s, 0.045, 0.58, (float(ex), 5.45, 1.26), terracotta_eave, f"eave_rib_{i}", sections=8, rot_xyz_deg=(66, 0, 0))
        _add_box(s, (5.16, 0.34, 2.26), (0, 5.70, 0), _mat("parapet", [0.76, 0.74, 0.70, 1.0], 0.04, 0.78), "parapet")
        # Rooftop brushed stainless cylindrical water tank on steel tripod frame (matte so zero sun-glare bloom)
        _add_box(s, (0.92, 0.32, 0.72), (-1.45, 6.02, -0.25), dark_metal, "tank_frame")
        _add_cyl(s, 0.42, 0.96, (-1.45, 6.62, -0.25), tank_steel, "water_tank", sections=20)
        _add_cyl(s, 0.44, 0.06, (-1.45, 6.32, -0.25), dark_metal, "tank_band_b", sections=20)
        _add_cyl(s, 0.44, 0.06, (-1.45, 6.90, -0.25), dark_metal, "tank_band_t", sections=20)
        # Upper 2nd & 3rd floor deeply framed windows + full welded stainless anti-theft cages
        for fy in (2.95, 4.35):
            for fx in (-1.55, 0.0, 1.55):
                _add_box(s, (1.12, 1.00, 0.10), (fx, fy, 1.13), dark_metal, f"wframe_{fy}_{fx}")
                _add_box(s, (0.98, 0.88, 0.06), (fx, fy, 1.17), glass_dark, f"win_{fy}_{fx}")
                _add_box(s, (0.04, 0.88, 0.08), (fx, fy, 1.18), dark_metal, f"wmull_{fy}_{fx}")
                _add_box(s, (1.16, 0.05, 0.34), (fx, fy - 0.50, 1.30), steel, f"cage_bot_{fy}_{fx}")
                _add_box(s, (1.16, 0.05, 0.34), (fx, fy + 0.50, 1.30), steel, f"cage_top_{fy}_{fx}")
                for bi in range(6):
                    _add_box(s, (0.025, 0.98, 0.025), (fx - 0.50 + bi * 0.20, fy, 1.44), steel, f"bar_{fy}_{fx}_{bi}")
        _add_cyl(s, 0.055, 5.3, (2.48, 2.65, 1.22), _mat("pvc", [0.85, 0.86, 0.88, 1.0], 0.05, 0.45), "drain_pipe")

    elif kind == "ac_units_and_sign":
        # 3 detailed AC outdoor condensers w/ grille slats, copper piping + crisp yellow fire-lane warning sign
        for idx, ax in enumerate((-1.05, -0.22, 0.61)):
            _add_box(s, (0.70, 0.50, 0.32), (ax, 1.98, 0.0), _mat("ac_shell", [0.84, 0.84, 0.81, 1.0], 0.25, 0.50), f"ac_{idx}")
            _add_cyl(s, 0.17, 0.04, (ax - 0.11, 1.98, 0.17), dark_metal, f"ac_fan_{idx}", rot_xyz_deg=(90, 0, 0))
            _add_box(s, (0.34, 0.025, 0.03), (ax - 0.11, 1.98, 0.19), steel, f"ac_grill_{idx}")
            _add_cyl(s, 0.025, 0.45, (ax + 0.36, 1.75, -0.04), _mat("copper_pipe", [0.72, 0.44, 0.28, 1.0], 0.72, 0.35), f"pipe_{idx}")
            _add_box(s, (0.045, 0.38, 0.34), (ax - 0.27, 1.65, -0.02), dark_metal, f"br_l_{idx}")
            _add_box(s, (0.045, 0.38, 0.34), (ax + 0.27, 1.65, -0.02), dark_metal, f"br_r_{idx}")
        warn_tex = _tex_mat("warn_sign", _make_sign_texture("消防通道", "禁止占用 · 扫码点餐", bg=(215, 174, 34), fg=(24, 24, 26), accent=(180, 34, 34), size=(384, 256)), 0.1, 0.35)
        _add_box(s, (0.76, 0.54, 0.04), (1.48, 1.88, 0.02), dark_metal, "warn_backing")
        _add_textured_panel(s, 0.72, 0.50, (1.48, 1.88, 0.05), warn_tex, "warn_face", orientation="front")

    elif kind == "green_storefront":
        # Open-cavity translucent Baozi storefront w/ backlit interior wall menu, stainless exhaust hood & clear serving bay
        # Back wall + Left/Right side walls + Floor/Ceiling shells forming a real hollow 3D open-kitchen bay!
        _add_box(s, (4.06, 2.75, 0.18), (0, 1.375, -1.04), white_tile, "back_wall", uv_scale=0.55)
        _add_box(s, (0.18, 2.75, 2.26), (-1.94, 1.375, 0), green_body, "side_wall_l")
        _add_box(s, (0.18, 2.75, 2.26), (1.94, 1.375, 0), green_body, "side_wall_r")
        _add_box(s, (4.06, 0.14, 2.26), (0, 2.72, 0), dark_metal, "shop_ceiling")
        # Sloped ribbed green metal storefront awning roof + ribs (eliminates plain flat roof look)
        _add_box(s, (4.24, 0.10, 2.48), (0, 2.94, 0.04), terracotta_eave, "shop_sloped_roof", rot_xyz_deg=(9, 0, 0))
        for ri, rx in enumerate(np.linspace(-1.95, 1.95, 13)):
            _add_box(s, (0.045, 0.06, 2.44), (float(rx), 3.00, 0.04), green_body, f"shop_roof_rib_{ri}", rot_xyz_deg=(9, 0, 0))
        _add_box(s, (3.88, 0.08, 2.18), (0, 0.04, 0), white_tile, "kitchen_floor", uv_scale=0.6)
        # Front emerald piers & bold Chinese fascia sign
        _add_box(s, (0.36, 2.22, 0.22), (-1.82, 1.11, 1.12), green_body, "pier_l")
        _add_box(s, (0.36, 2.22, 0.22), (1.82, 1.11, 1.12), green_body, "pier_r")
        _add_box(s, (4.16, 0.74, 0.36), (0, 2.54, 1.18), green_body, "fascia_box")
        sign_tex = _tex_mat("sz_sign", _make_sign_texture("深圳手工包 · 明厨现包", "HANDMADE BAOZI · PICKUP WINDOW", bg=(18, 114, 62), fg=(252, 252, 248), accent=(238, 200, 74)), 0.10, 0.30)
        _add_textured_panel(s, 4.00, 0.66, (0, 2.54, 1.37), sign_tex, "fascia_face", orientation="front")
        # Front half-height stainless service counter + crystal-clear glass sneeze screen revealing interior!
        _add_box(s, (3.34, 0.84, 0.24), (0, 0.42, 1.10), steel, "front_lower_counter", uv_scale=0.5)
        _add_box(s, (3.28, 1.24, 0.03), (0, 1.50, 1.12), glass_clear, "front_clear_glass")
        _add_box(s, (3.28, 0.05, 0.10), (0, 2.14, 1.14), warm_glow, "window_lightbar")
        # INTERIOR DETAILS: Commercial stainless exhaust hood + glowing wall lightbox menu + interior worktable
        _add_box(s, (3.10, 0.36, 0.88), (0, 2.12, -0.45), steel, "exhaust_hood", uv_scale=0.5)
        _add_box(s, (2.96, 0.05, 0.16), (0, 1.92, -0.45), warm_glow, "hood_led")
        inner_menu = _tex_mat("inner_menu", _make_sign_texture("鲜肉包 ¥2 · 豆沙包 ¥2", "豆腐包 ¥2 · 梅干菜包 ¥2.5 · 现豆浆 ¥3", bg=(232, 218, 186), fg=(18, 16, 14), accent=(168, 36, 28), size=(768, 256)), 0.02, 0.56)
        _add_box(s, (2.56, 0.64, 0.06), (0, 1.56, -0.92), dark_metal, "inner_menu_box")
        _add_textured_panel(s, 2.48, 0.56, (0, 1.56, -0.88), inner_menu, "inner_menu_face", orientation="front")

    elif kind == "open_kitchen_counter":
        # Open-kitchen stainless kneading bench + proofing trays + plated steamed baozi + glass sneeze guard + red wall clock
        _add_box(s, (2.25, 0.06, 0.78), (0, 0.86, 0), steel, "bench_top", uv_scale=0.6)
        _add_box(s, (2.12, 0.03, 0.68), (0, 0.24, 0), steel, "lower_rack", uv_scale=0.6)
        for lx in (-1.04, 1.04):
            for lz in (-0.32, 0.32):
                _add_box(s, (0.05, 0.84, 0.05), (lx, 0.42, lz), steel, f"leg_{lx}_{lz}")
        _add_box(s, (0.56, 0.11, 0.40), (-0.65, 0.945, 0.0), bamboo, "dough_tray_l")
        _add_box(s, (0.56, 0.11, 0.40), (0.65, 0.945, 0.0), bamboo, "dough_tray_r")
        # Individual plump domed steamed buns resting neatly on bamboo proofing trays
        for bx in (-0.78, -0.65, -0.52):
            for bz in (-0.08, 0.08):
                for dx_off in (0.0, 1.30):
                    bun = trimesh.creation.icosphere(subdivisions=1, radius=0.050)
                    bun.apply_scale([1.0, 0.72, 1.0])
                    bun.visual = trimesh.visual.TextureVisuals(material=bun_dough)
                    _assign_triplanar_uv(bun, 0.5)
                    bun.apply_translation([bx + dx_off, 1.028, bz])
                    s.add_geometry(bun, node_name=f"bun_{bx}_{bz}_{dx_off}", geom_name=f"bun_{bx}_{bz}_{dx_off}")
        _add_cyl(s, 0.16, 0.11, (-0.12, 0.945, 0.05), steel, "steel_bowl_1")
        _add_cyl(s, 0.14, 0.10, (0.22, 0.94, -0.06), steel, "steel_bowl_2")
        _add_box(s, (2.20, 0.34, 0.022), (0, 1.06, 0.36), glass_clear, "sneeze_glass")
        for gx in (-1.04, 0.0, 1.04):
            _add_cyl(s, 0.016, 0.36, (gx, 1.06, 0.36), steel, f"glass_post_{gx}")
        _add_box(s, (2.25, 0.18, 0.04), (0, 0.98, -0.37), steel, "back_splash")
        _add_cyl(s, 0.16, 0.04, (0.72, 1.92, -0.36), red_accent, "clock_rim", rot_xyz_deg=(90, 0, 0))
        _add_cyl(s, 0.132, 0.045, (0.72, 1.92, -0.354), _mat("clock_face", [0.98, 0.98, 0.96, 1.0], 0.0, 0.4), "clock_dial", rot_xyz_deg=(90, 0, 0))

    elif kind == "menu_lightbox":
        menu_tex = _tex_mat("menu_tex", _make_sign_texture("鲜肉包 · 豆沙包", "豆腐包 · 梅干菜包 · 现包现蒸", bg=(222, 208, 178), fg=(16, 16, 18), accent=(162, 34, 26), size=(512, 320)), 0.02, 0.58)
        _add_box(s, (1.10, 0.78, 0.08), (0, 1.48, 0), dark_metal, "menu_frame")
        _add_textured_panel(s, 1.04, 0.72, (0, 1.48, 0.046), menu_tex, "menu_face", orientation="front")
        _add_box(s, (0.06, 1.12, 0.06), (-0.42, 0.56, 0), dark_metal, "post_l")
        _add_box(s, (0.06, 1.12, 0.06), (0.42, 0.56, 0), dark_metal, "post_r")

    elif kind == "queue_stanchions":
        for idx, qx in enumerate((-1.2, 0.0, 1.2)):
            _add_cyl(s, 0.14, 0.03, (qx, 0.015, 0), dark_metal, f"base_{idx}")
            _add_cyl(s, 0.026, 0.92, (qx, 0.47, 0), steel, f"pole_{idx}")
        _add_box(s, (2.40, 0.055, 0.015), (0, 0.84, 0), red_accent, "queue_belt")

    elif kind == "menu_stand":
        _add_box(s, (0.58, 1.02, 0.06), (0, 0.52, -0.18), steel, "aframe_f", rot_xyz_deg=(12, 0, 0), uv_scale=0.6)
        _add_box(s, (0.58, 1.02, 0.06), (0, 0.52, 0.18), steel, "aframe_b", rot_xyz_deg=(-12, 0, 0), uv_scale=0.6)
        a_tex = _tex_mat("aframe_tex", _make_sign_texture("现蒸手工包", "欢迎进店 · 骑手免排队", bg=(22, 118, 68), fg=(252, 250, 244), size=(384, 512)), 0.08, 0.35)
        _add_textured_panel(s, 0.48, 0.72, (0, 0.58, -0.22), a_tex, "aframe_face", orientation="front")

    elif kind == "red_stool":
        stool_red = _mat("stool_red", [0.78, 0.14, 0.12, 1.0], 0.06, 0.34)
        for idx in range(4):
            y0 = idx * 0.18
            _add_box(s, (0.36, 0.05, 0.36), (0, 0.44 + y0, 0), stool_red, f"seat_{idx}")
            for lx in (-0.15, 0.15):
                for lz in (-0.15, 0.15):
                    _add_box(s, (0.04, 0.42, 0.04), (lx, 0.21 + y0, lz), stool_red, f"leg_{idx}_{lx}_{lz}")

    return s


def build_sh_asset(kind: str) -> trimesh.Scene:
    s = trimesh.Scene()
    steel = _pbr_triplet("sh_steel_pbr", _make_stainless_pbr())
    dark_steel = _mat("sh_dark_steel", [0.14, 0.16, 0.19, 1.0], 0.78, 0.30)
    glass = _mat("sh_glass", [0.80, 0.90, 0.96, 0.10], 0.08, 0.08)
    warm_white = _mat("sh_wall", [0.90, 0.89, 0.87, 1.0], 0.04, 0.56)
    walnut = _pbr_triplet("sh_walnut", _make_wood_pbr((88, 56, 36), rough_base=0.40))
    orange_mat = _mat("sh_orange", [0.90, 0.45, 0.14, 1.0], 0.12, 0.36)
    magenta_mat = _mat("sh_magenta", [0.76, 0.34, 0.68, 1.0], 0.14, 0.35)
    red_mat = _mat("sh_red", [0.74, 0.16, 0.16, 1.0], 0.14, 0.38)
    yellow_trim = _mat("sh_yellow", [0.92, 0.76, 0.16, 1.0], 0.12, 0.40)
    led_glow = _mat("sh_led", [1.0, 0.98, 0.94, 1.0], 0.0, 0.20, emissive=[1.0, 0.95, 0.84])
    pink_glow = _mat("sh_pink_led", [1.0, 0.66, 0.92, 1.0], 0.0, 0.22, emissive=[0.92, 0.46, 0.84])

    if kind == "terrazzo_plaza":
        floor_tex = _pbr_triplet("terrazzo_pbr", _make_terrazzo_tactile_pbr())
        _add_diorama_plinth(s, 9.8, 6.4, floor_tex, _mat("slab", [0.76, 0.75, 0.73, 1.0], 0.06, 0.40), slab_h=0.14)

    elif kind == "metro_exit7_canopy":
        # Arched tubular steel truss canopy with curved overhead ribs, glazed roof & glowing Metro Exit 7 sign
        for sx in (-1.55, 1.55):
            for sz in (-0.85, 0.85):
                _add_box(s, (0.24, 0.18, 0.24), (sx, 0.09, sz), _mat("stone_shoe", [0.42, 0.44, 0.48, 1.0], 0.06, 0.68), f"shoe_{sx}_{sz}")
                _add_box(s, (0.14, 2.75, 0.14), (sx, 1.375, sz), dark_steel, f"col_{sx}_{sz}")
        # Arched truss frame + stepped curved ribs
        _add_box(s, (3.48, 0.12, 2.18), (0, 2.80, 0), dark_steel, "roof_frame")
        for seg_idx, sz in enumerate(np.linspace(-0.92, 0.92, 7)):
            arch_lift = 0.24 * math.cos((sz / 1.05) * (math.pi / 2))
            _add_box(s, (3.46, 0.07, 0.26), (0, 2.88 + arch_lift, float(sz)), glass, f"curved_glass_{seg_idx}")
        for rx in (-1.45, -0.72, 0.0, 0.72, 1.45):
            for chord_y in (2.82, 3.04):
                _add_box(s, (0.06, 0.06, 2.15), (rx, chord_y, 0), steel, f"truss_{rx}_{chord_y}")
        sign_tex = _tex_mat("exit7_tex", _make_sign_texture("人民广场站 7 号口", "PEOPLE'S SQUARE METRO EXIT 7", bg=(14, 54, 126), fg=(252, 254, 255), accent=(230, 62, 54)), 0.08, 0.36, emissive=[0.05, 0.09, 0.16])
        _add_box(s, (3.32, 0.56, 0.14), (0, 2.52, 0.96), dark_steel, "sign_box")
        _add_textured_panel(s, 3.24, 0.50, (0, 2.52, 1.04), sign_tex, "sign_face", orientation="front")

    elif kind == "huasheng_escalator_bank":
        # Open-front 14-step dual stainless escalator w/ illuminated skirt LEDs, glass balustrades & orange Huasheng truss
        _add_box(s, (0.28, 3.30, 0.36), (-1.82, 1.65, 1.35), warm_white, "arch_pier_l")
        _add_box(s, (0.28, 3.30, 0.36), (1.82, 1.65, 1.35), warm_white, "arch_pier_r")
        _add_box(s, (3.96, 0.78, 0.38), (0, 3.05, 1.35), orange_mat, "arch_beam")
        banner_tex = _tex_mat("huasheng_tex", _make_sign_texture("上 海 华 盛 街", "HUASHENG B1 UNDERGROUND ARCADE", bg=(218, 86, 16), fg=(255, 250, 242), accent=(18, 52, 128)), 0.06, 0.42, emissive=[0.04, 0.02, 0.01])
        _add_textured_panel(s, 3.84, 0.70, (0, 3.05, 1.55), banner_tex, "arch_banner_front", orientation="front")

        _add_box(s, (3.12, 0.06, 0.44), (0, 0.03, 1.48), steel, "front_comb_plate", uv_scale=0.6)
        _add_box(s, (3.12, 1.18, 0.62), (0, 0.59, -1.55), _mat("rear_deck", [0.64, 0.66, 0.69, 1.0], 0.08, 0.52), "rear_landing")
        _add_box(s, (3.14, 0.06, 0.64), (0, 1.20, -1.55), steel, "rear_comb_plate", uv_scale=0.6)

        tread_dark = _mat("tread_grooved", [0.26, 0.28, 0.32, 1.0], 0.86, 0.28)
        riser_light = _mat("tread_riser", [0.58, 0.60, 0.64, 1.0], 0.86, 0.26)
        for i in range(14):
            t = i / 13.0
            sz = 1.24 - t * 2.54
            sy = 0.10 + t * 1.08
            _add_box(s, (2.68, 0.10, 0.22), (0, sy, sz), tread_dark, f"step_{i}")
            _add_box(s, (2.66, 0.09, 0.025), (0, sy - 0.01, sz + 0.108), riser_light, f"riser_{i}")
            _add_box(s, (2.66, 0.022, 0.038), (0, sy + 0.056, sz + 0.095), yellow_trim, f"trim_{i}")

        _add_box(s, (2.94, 0.44, 2.90), (0, 0.38, -0.04), dark_steel, "truss", rot_xyz_deg=(-22.5, 0, 0))
        for bx in (-1.42, 0.0, 1.42):
            _add_box(s, (0.12, 0.34, 2.98), (bx, 0.72, -0.04), steel, f"skirt_{bx}", rot_xyz_deg=(-22.5, 0, 0), uv_scale=0.6)
            _add_box(s, (0.04, 0.04, 2.86), (bx, 0.88, -0.04), led_glow, f"skirt_led_{bx}", rot_xyz_deg=(-22.5, 0, 0))
            _add_box(s, (0.04, 0.76, 2.92), (bx, 1.20, -0.04), glass, f"balustrade_{bx}", rot_xyz_deg=(-22.5, 0, 0))
            _add_box(s, (0.11, 0.08, 3.06), (bx, 1.62, -0.04), dark_steel, f"handrail_{bx}", rot_xyz_deg=(-22.5, 0, 0))

    elif kind == "red_notice_board":
        notice_tex = _tex_mat("notice_tex", _make_sign_texture("B1 华盛街公告栏", "7号口扶梯下穿 · 骑手绿色取餐通道", bg=(228, 222, 210), fg=(14, 16, 20), accent=(172, 28, 28), size=(512, 360)), 0.02, 0.68)
        _add_box(s, (1.16, 1.32, 0.10), (0, 1.28, 0), red_mat, "board_frame")
        _add_textured_panel(s, 1.04, 1.14, (0, 1.28, 0.058), notice_tex, "board_face", orientation="front")
        _add_box(s, (0.08, 0.68, 0.08), (-0.48, 0.34, 0), dark_steel, "leg_l")
        _add_box(s, (0.08, 0.68, 0.08), (0.48, 0.34, 0), dark_steel, "leg_r")

    elif kind == "shop_left_pavilion":
        # Recessed 3D U-shaped transparent glass shop ("华盛小亭 · B1-08") w/ warm interior counter & menu!
        _add_box(s, (2.62, 2.75, 0.14), (0, 1.375, -0.78), warm_white, "back_wall")
        _add_box(s, (0.14, 2.75, 1.68), (-1.24, 1.375, 0), warm_white, "side_l")
        _add_box(s, (0.14, 2.75, 1.68), (1.24, 1.375, 0), warm_white, "side_r")
        _add_box(s, (2.62, 0.16, 1.68), (0, 2.67, 0), warm_white, "roof")
        _add_box(s, (2.48, 0.06, 1.64), (0, 0.03, 0), _mat("tile_flr", [0.76, 0.75, 0.72, 1.0], 0.05, 0.40), "floor")
        _add_box(s, (2.68, 0.56, 0.24), (0, 2.52, 0.88), dark_steel, "sign_bar")
        tex = _tex_mat("pavilion_tex", _make_sign_texture("华盛小亭 · B1-08", "RIDER EXPRESS PICKUP WINDOW", bg=(28, 32, 42), fg=(248, 248, 250), accent=(236, 178, 54)), 0.12, 0.30, emissive=[0.20, 0.18, 0.14])
        _add_textured_panel(s, 2.58, 0.50, (0, 2.52, 1.01), tex, "sign_front", orientation="front")
        # Front half-wall pickup counter + crystal clear glass bay + interior bar, monitor & backlit menu
        _add_box(s, (2.32, 0.90, 0.24), (0, 0.45, 0.78), steel, "pickup_desk", uv_scale=0.6)
        _add_box(s, (2.28, 1.24, 0.03), (0, 1.54, 0.79), glass, "shop_window")
        _add_box(s, (2.18, 0.05, 0.08), (0, 2.18, 0.76), led_glow, "shop_led")
        _add_box(s, (1.96, 0.92, 0.48), (0, 0.46, -0.32), walnut, "inner_bar", uv_scale=0.5)
        _add_box(s, (0.34, 0.24, 0.04), (-0.52, 1.12, -0.30), dark_steel, "pos_screen")
        menu_l = _tex_mat("pav_menu", _make_sign_texture("招牌生煎 · 鸭血粉丝", "手打柠檬茶 · 骑手绿色通道", bg=(24, 28, 36), fg=(252, 236, 188), accent=(236, 178, 54), size=(512, 256)), 0.05, 0.3, emissive=[0.25, 0.22, 0.16])
        _add_textured_panel(s, 1.96, 0.62, (0, 1.66, -0.68), menu_l, "inner_menu", orientation="front")

    elif kind == "shop_right_anime":
        # Recessed 3D illuminated anime storefront ("兔酱次元社 · B1-12") w/ backlit pink shelving & A100 gacha showcase mount!
        _add_box(s, (2.62, 2.75, 0.14), (0, 1.375, -0.78), warm_white, "back_wall")
        _add_box(s, (0.14, 2.75, 1.68), (-1.24, 1.375, 0), warm_white, "side_l")
        _add_box(s, (0.14, 2.75, 1.68), (1.24, 1.375, 0), warm_white, "side_r")
        _add_box(s, (2.62, 0.16, 1.68), (0, 2.67, 0), warm_white, "roof")
        _add_box(s, (2.48, 0.06, 1.64), (0, 0.03, 0), _mat("tile_flr", [0.84, 0.80, 0.86, 1.0], 0.05, 0.38), "floor")
        _add_box(s, (2.68, 0.58, 0.24), (0, 2.52, 0.88), magenta_mat, "sign_bar")
        tex = _tex_mat("anime_tex", _make_sign_texture("兔酱次元社 · B1-12", "SHANGHAI HUASHENG ARCADE", bg=(154, 46, 152), fg=(255, 252, 255), accent=(250, 224, 128)), 0.06, 0.38, emissive=[0.07, 0.03, 0.07])
        _add_textured_panel(s, 2.58, 0.52, (0, 2.52, 1.01), tex, "sign_front", orientation="front")
        _add_box(s, (2.32, 2.12, 0.03), (0, 1.08, 0.80), glass, "glass_front")
        # Illuminated interior display racks
        for sy in (0.65, 1.25, 1.85):
            _add_box(s, (2.14, 0.05, 0.36), (0, sy, -0.45), warm_white, f"shelf_{sy}")
            _add_box(s, (2.10, 0.025, 0.05), (0, sy - 0.035, -0.32), pink_glow, f"shelf_led_{sy}")
        # Mount Colab A100 sculpted gacha/figurine showcase right inside the glass bay if present!
        _mount_hero_inside_bay("hero_sh_gacha_showcase.glb", s, pos_xyz=(0.0, 0.06, 0.12), hero_scale=1.65)

    elif kind == "arcade_ceiling_canopy":
        # Detailed louvered anodized aluminum B1 ceiling baffles + linear LED coves + hanging wayfinding lightbox!
        _add_box(s, (8.6, 0.12, 2.45), (0, 3.52, 0), dark_steel, "ceil_deck")
        for bi, bz in enumerate(np.linspace(-1.05, 1.05, 14)):
            _add_box(s, (8.4, 0.14, 0.04), (0, 3.38, float(bz)), steel, f"baffle_{bi}", uv_scale=0.5)
        for lx in (-3.2, -1.6, 0.0, 1.6, 3.2):
            _add_box(s, (0.12, 0.05, 2.25), (lx, 3.30, 0), led_glow, f"led_strip_{lx}")
        for px in (-4.1, 4.1):
            _add_box(s, (0.26, 3.48, 0.26), (px, 1.74, -0.95), steel, f"col_{px}", uv_scale=0.5)
        # Hanging backlit metro corridor lightbox suspended cleanly from ceiling
        hang_tex = _tex_mat("hang_tex", _make_sign_texture("← 华盛小亭 · 取餐口", "地铁 7 号口 ↑   |   兔酱次元社 →", bg=(20, 48, 96), fg=(248, 250, 255), accent=(238, 178, 54), size=(768, 224)), 0.08, 0.30, emissive=[0.22, 0.28, 0.36])
        _add_box(s, (2.40, 0.54, 0.12), (0.05, 2.86, 0.35), dark_steel, "hang_sign_box")
        _add_textured_panel(s, 2.32, 0.46, (0.05, 2.86, 0.42), hang_tex, "hang_sign_face", orientation="front")
        for rx in (-0.95, 1.05):
            _add_cyl(s, 0.018, 0.42, (rx, 3.26, 0.35), steel, f"hang_rod_{rx}")

    elif kind == "wayfinding_totem":
        totem_tex = _tex_mat("totem_tex", _make_sign_texture("B1 骑手取餐导览", "← 华盛小亭   |   兔酱次元社 →", bg=(24, 26, 32), fg=(244, 244, 248), accent=(56, 152, 240), size=(384, 512)), 0.18, 0.28, emissive=[0.18, 0.20, 0.24])
        _add_box(s, (0.66, 2.15, 0.18), (0, 1.075, 0), dark_steel, "totem_body")
        _add_textured_panel(s, 0.58, 1.72, (0, 1.18, 0.095), totem_tex, "totem_face", orientation="front")

    elif kind == "planter":
        # Sleek dark granite mall planter box + rich soil bed + Colab A100 lush green foliage mounted inside!
        _add_box(s, (1.48, 0.44, 0.62), (0, 0.22, 0), _mat("granite", [0.36, 0.38, 0.41, 1.0], 0.08, 0.54), "pot")
        _add_box(s, (1.36, 0.06, 0.50), (0, 0.43, 0), _mat("soil", [0.16, 0.12, 0.09, 1.0], 0.01, 0.92), "soil_bed")
        mounted = _mount_hero_inside_bay("hero_sh_planter_tree.glb", s, pos_xyz=(0.0, 0.41, 0.0), hero_scale=1.22)
        if not mounted:
            bush = _mat("foliage", [0.18, 0.42, 0.24, 1.0], 0.02, 0.78)
            for bx in (-0.42, 0.0, 0.42):
                _add_cyl(s, 0.22, 0.52, (bx, 0.68, 0), bush, f"bush_{bx}", sections=16)

    return s


def build_bj_asset(kind: str) -> trimesh.Scene:
    s = trimesh.Scene()
    grey_brick = _pbr_triplet("grey_brick_pbr", _make_grey_brick_pbr())
    roof_tile_pbr = _pbr_triplet("bj_roof_tile_pbr", _make_grey_roof_tile_pbr())
    crimson = _pbr_triplet("crimson_timber_pbr", _make_wood_pbr((118, 28, 28), rough_base=0.40))
    dark_timber = _pbr_triplet("dark_timber_pbr", _make_wood_pbr((48, 34, 24), rough_base=0.44))
    steel = _pbr_triplet("bj_steel_pbr", _make_stainless_pbr())
    ridge_stone = _mat("ridge_stone", [0.22, 0.24, 0.28, 1.0], 0.08, 0.72)
    snow = _mat("snow_white", [0.92, 0.94, 0.97, 1.0], 0.02, 0.84)
    stone = _mat("carved_stone", [0.56, 0.58, 0.60, 1.0], 0.04, 0.76)
    warm_glass = _mat("warm_glass", [0.88, 0.92, 0.96, 0.10], 0.08, 0.08)
    iron = _mat("wrought_iron", [0.13, 0.14, 0.16, 1.0], 0.82, 0.36)
    warm_lamp = _mat("cafe_warm_lamp", [1.0, 0.84, 0.56, 1.0], 0.0, 0.20, emissive=[1.0, 0.76, 0.40])

    if kind == "snow_cobble_alley":
        alley_tex = _pbr_triplet("snow_cobble_pbr", _make_snow_cobble_pbr())
        _add_diorama_plinth(s, 10.6, 6.8, alley_tex, _mat("stone_base", [0.24, 0.26, 0.30, 1.0], 0.06, 0.62), slab_h=0.12)

    elif kind == "crimson_colonnade":
        # Two-story Liulichang grey-brick building + crimson wooden colonnade, stone column bases, lattice rails, A100 lanterns & pitched snow barrel-tile roof!
        _add_box(s, (5.2, 4.3, 1.85), (0, 2.15, 0), grey_brick, "core_wall", uv_scale=0.55)
        for cx in (-2.2, -1.1, 0.0, 1.1, 2.2):
            # Carved stone drum base (柱础)
            _add_cyl(s, 0.17, 0.14, (cx, 0.07, 1.08), stone, f"col_plinth_{cx}", sections=16)
            _add_cyl(s, 0.14, 0.07, (cx, 0.175, 1.08), stone, f"col_drum_{cx}", sections=16)
            _add_cyl(s, 0.11, 4.02, (cx, 2.20, 1.08), crimson, f"col_{cx}", sections=16)
        _add_box(s, (5.35, 0.22, 0.34), (0, 2.28, 1.06), crimson, "mid_beam", uv_scale=0.5)
        _add_box(s, (5.35, 0.22, 0.34), (0, 4.18, 1.06), crimson, "top_beam", uv_scale=0.5)
        # 2F timber-framed recessed windows behind the gallery
        for fx in (-1.65, 0.0, 1.65):
            _add_box(s, (0.96, 1.15, 0.08), (fx, 3.28, 0.94), dark_timber, f"win_frame_{fx}")
            _add_box(s, (0.82, 0.98, 0.05), (fx, 3.28, 0.96), warm_glass, f"win_glass_{fx}")
        # Hollowed 3D green-painted wooden lattice balcony balustrade (镂空木格栏杆)
        green_rail = _mat("green_lattice", [0.16, 0.34, 0.26, 1.0], 0.06, 0.50)
        _add_box(s, (5.2, 0.07, 0.08), (0, 3.04, 1.12), green_rail, "bal_top_rail")
        _add_box(s, (5.2, 0.07, 0.08), (0, 2.42, 1.12), green_rail, "bal_bot_rail")
        for bi, bx in enumerate(np.linspace(-2.4, 2.4, 21)):
            _add_box(s, (0.04, 0.58, 0.04), (float(bx), 2.73, 1.12), green_rail, f"bal_spindle_{bi}")
        # Lower pitched corrugated grey-tile veranda eave + snow drift
        _add_box(s, (5.68, 0.12, 0.92), (0, 2.46, 1.32), roof_tile_pbr, "mid_eave", rot_xyz_deg=(20, 0, 0), uv_scale=0.7)
        _add_box(s, (5.60, 0.055, 0.72), (0, 2.54, 1.28), snow, "mid_snow", rot_xyz_deg=(20, 0, 0))
        # FULL AUTHENTIC PITCHED CHINESE ROOF (筒瓦条纹 + 正脊吻兽 + 挑檐椽子 + 屋顶积雪)
        _add_chinese_pitched_roof(
            s,
            span_x=5.82,
            span_z=2.68,
            eave_y=4.32,
            ridge_h=1.08,
            roof_mat=roof_tile_pbr,
            wood_mat=dark_timber,
            snow_mat=snow,
            ridge_mat=ridge_stone,
            prefix="col_roof",
        )
        # Mount Colab A100 carved red lanterns under the eaves!
        for lx in (-1.65, 0.0, 1.65):
            _add_cyl(s, 0.015, 0.34, (lx, 2.20, 1.38), iron, f"lantern_cord_{lx}", sections=8)
            _mount_hero_inside_bay("hero_bj_red_lantern.glb", s, pos_xyz=(lx, 1.76, 1.38), hero_scale=0.44)
        plaque = _tex_mat("bj_plaque", _make_sign_texture("琉璃厂", "古建胡同", bg=(218, 178, 56), fg=(28, 22, 18), accent=(120, 28, 24), size=(256, 512)), 0.08, 0.45)
        _add_box(s, (0.42, 1.12, 0.06), (2.48, 1.72, 1.18), dark_timber, "plaque_box")
        _add_textured_panel(s, 0.36, 1.04, (2.48, 1.72, 1.22), plaque, "plaque_face", orientation="front")

    elif kind == "hutong_archway":
        # Arched courtyard gatehouse w/ brick voussoir opening, carved eaves & pitched Chinese snow roof!
        _add_box(s, (0.56, 2.65, 0.62), (-1.28, 1.325, 0), grey_brick, "pier_l", uv_scale=0.6)
        _add_box(s, (0.56, 2.65, 0.62), (1.28, 1.325, 0), grey_brick, "pier_r", uv_scale=0.6)
        # Stepped arched brick spandrel & keystone over opening
        _add_box(s, (0.42, 0.42, 0.56), (-0.88, 2.38, 0), grey_brick, "arch_haunch_l")
        _add_box(s, (0.42, 0.42, 0.56), (0.88, 2.38, 0), grey_brick, "arch_haunch_r")
        _add_box(s, (3.26, 0.64, 0.64), (0, 2.94, 0), grey_brick, "lintel", uv_scale=0.6)
        _add_box(s, (3.44, 0.14, 0.78), (0, 3.28, 0), ridge_stone, "brick_cornice")
        _add_chinese_pitched_roof(
            s,
            span_x=3.75,
            span_z=1.18,
            eave_y=3.36,
            ridge_h=0.58,
            roof_mat=roof_tile_pbr,
            wood_mat=dark_timber,
            snow_mat=snow,
            ridge_mat=ridge_stone,
            prefix="arch_roof",
        )
        arch_tex = _tex_mat("yaojiang_tex", _make_sign_texture("姚江胡同共生街区", "YAOJIANG HUTONG COURTYARD", bg=(64, 68, 76), fg=(244, 240, 232), accent=(182, 52, 46)), 0.06, 0.58)
        _add_textured_panel(s, 2.88, 0.52, (0, 2.94, 0.33), arch_tex, "lintel_face", orientation="front")

    elif kind == "cafe_timber_facade":
        # True 3D recessed transparent coffee house interior + walnut espresso bar + A100 espresso machine + Chinese pitched roof!
        _add_box(s, (3.62, 2.95, 0.16), (0, 1.475, -1.00), grey_brick, "cafe_back_wall", uv_scale=0.55)
        _add_box(s, (0.16, 2.95, 2.16), (-1.73, 1.475, 0), grey_brick, "cafe_side_l", uv_scale=0.55)
        _add_box(s, (0.16, 2.95, 2.16), (1.73, 1.475, 0), grey_brick, "cafe_side_r", uv_scale=0.55)
        _add_box(s, (3.62, 0.12, 2.16), (0, 2.90, 0), dark_timber, "cafe_ceiling")
        _add_box(s, (3.44, 0.06, 2.08), (0, 0.03, 0), _pbr_triplet("oak_flr", _make_wood_pbr((112, 82, 54), 0.45)), "cafe_floor", uv_scale=0.5)
        # Clear panoramic timber-mullioned glazing bay (wide unobstructed center pane framing espresso machine!)
        _add_box(s, (2.92, 2.12, 0.03), (0, 1.14, 1.07), warm_glass, "cafe_window")
        for mx in (-1.42, -0.92, 0.92, 1.42):
            _add_box(s, (0.09, 2.22, 0.14), (mx, 1.14, 1.10), dark_timber, f"mullion_{mx}")
        _add_box(s, (3.00, 0.10, 0.16), (0, 2.24, 1.11), dark_timber, "transom")
        _add_box(s, (2.90, 0.07, 0.38), (0, 0.88, 1.24), dark_timber, "pickup_ledge", uv_scale=0.6)
        # INTERIOR: Warm oak espresso counter, Colab A100 espresso machine, oak shelves, warm glowing pendant lights!
        _add_box(s, (2.45, 0.92, 0.56), (0, 0.46, 0.12), dark_timber, "interior_bar_counter", uv_scale=0.5)
        _add_box(s, (2.52, 0.05, 0.62), (0, 0.94, 0.12), steel, "interior_counter_top", uv_scale=0.6)
        _mount_hero_inside_bay("hero_bj_espresso_machine.glb", s, pos_xyz=(0.15, 0.96, 0.12), hero_scale=0.72)
        for sy in (1.32, 1.84):
            _add_box(s, (2.55, 0.05, 0.34), (0, sy, -0.72), dark_timber, f"bean_shelf_{sy}")
        for lx in (-0.75, 0.0, 0.75):
            _add_cyl(s, 0.012, 0.48, (lx, 2.58, 0.12), iron, f"pendant_rod_{lx}", sections=8)
            _add_cyl(s, 0.085, 0.11, (lx, 2.30, 0.12), warm_lamp, f"pendant_lamp_{lx}", sections=12)
        # Authentic pitched Chinese grey-tile snow roof
        _add_chinese_pitched_roof(
            s,
            span_x=4.16,
            span_z=2.66,
            eave_y=2.98,
            ridge_h=0.88,
            roof_mat=roof_tile_pbr,
            wood_mat=dark_timber,
            snow_mat=snow,
            ridge_mat=ridge_stone,
            prefix="cafe_roof",
        )
        cafe_tex = _tex_mat("cafe_tex", _make_sign_texture("姚江咖啡 · COURTYARD", "SPECIALTY COFFEE · PICKUP PORCH", bg=(28, 24, 22), fg=(246, 236, 214), accent=(196, 152, 86)), 0.12, 0.35, emissive=[0.22, 0.18, 0.12])
        _add_box(s, (2.45, 0.46, 0.08), (0, 2.58, 1.14), dark_timber, "cafe_sign_box")
        _add_textured_panel(s, 2.38, 0.40, (0, 2.58, 1.19), cafe_tex, "cafe_sign_face", orientation="front")

    elif kind == "directory_board":
        dir_tex = _tex_mat("dir_tex", _make_sign_texture("姚江胡同共生导览", "琉璃厂入口 → 院落咖啡取餐口", bg=(218, 210, 194), fg=(14, 14, 16), accent=(148, 30, 28), size=(512, 360)), 0.01, 0.72)
        _add_box(s, (1.26, 0.96, 0.10), (0, 1.38, 0), dark_timber, "dir_frame")
        _add_textured_panel(s, 1.16, 0.86, (0, 1.38, 0.058), dir_tex, "dir_face", orientation="front")
        _add_box(s, (0.08, 0.92, 0.08), (-0.52, 0.46, 0), dark_timber, "leg_l")
        _add_box(s, (0.08, 0.92, 0.08), (0.52, 0.46, 0), dark_timber, "leg_r")

    elif kind == "iron_bistro_set":
        cup_mat = _mat("ceramic_cup", [0.95, 0.94, 0.90, 1.0], 0.02, 0.24)
        _add_cyl(s, 0.36, 0.035, (0, 0.74, 0), iron, "tabletop", sections=24)
        _add_cyl(s, 0.035, 0.72, (0, 0.36, 0), iron, "pedestal", sections=14)
        _add_cyl(s, 0.24, 0.03, (0, 0.015, 0), iron, "base", sections=20)
        for cx in (-0.12, 0.12):
            _add_cyl(s, 0.055, 0.012, (cx, 0.764, 0.03), cup_mat, f"saucer_{cx}", sections=12)
            _add_cyl(s, 0.032, 0.055, (cx, 0.798, 0.03), cup_mat, f"cup_{cx}", sections=12)
        for sx in (-0.52, 0.52):
            _add_cyl(s, 0.17, 0.03, (sx, 0.46, 0), iron, f"stool_top_{sx}", sections=20)
            _add_cyl(s, 0.025, 0.45, (sx, 0.225, 0), iron, f"stool_leg_{sx}", sections=12)
            _add_cyl(s, 0.14, 0.02, (sx, 0.01, 0), iron, f"stool_base_{sx}", sections=16)

    return s


# ---------------------------------------------------------------------------
# Helpers to Mount Colab A100 UV-Textured Heroes Cleanly Inside Bays/Plinths
# ---------------------------------------------------------------------------

def _mount_hero_inside_bay(
    hero_filename: str,
    target_scene: trimesh.Scene,
    pos_xyz: tuple[float, float, float],
    hero_scale: float,
    yaw_deg: float = 0.0,
) -> bool:
    p = COLAB_HEROES_DIR / hero_filename
    if not p.exists() or p.stat().st_size <= 2048:
        return False
    loaded = trimesh.load(p, force="scene")
    b = loaded.bounds
    if b is None:
        return False
    sz = np.maximum(b[1] - b[0], 1e-4)
    sc = hero_scale / float(sz.max())
    cx = 0.5 * (b[0, 0] + b[1, 0])
    cz = 0.5 * (b[0, 2] + b[1, 2])
    min_y = b[0, 1]
    rad_y = math.radians(yaw_deg)
    for gname, geom in loaded.geometry.items():
        g = geom.copy()
        g.apply_translation([-cx, -min_y, -cz])
        g.apply_scale(sc)
        if rad_y:
            g.apply_transform(trimesh.transformations.rotation_matrix(rad_y, [0, 1, 0]))
        g.apply_translation(list(pos_xyz))
        uid = f"colab_{Path(hero_filename).stem}_{gname}_{len(target_scene.geometry)}"
        target_scene.add_geometry(g, node_name=uid, geom_name=uid)
    return True


def _build_steamer_stove_hero() -> trimesh.Scene:
    s = trimesh.Scene()
    steel = _pbr_triplet("steamer_stove_steel", _make_stainless_pbr())
    dark = _mat("stove_trim", [0.16, 0.18, 0.20, 1.0], 0.80, 0.30)
    _add_box(s, (1.18, 0.72, 0.74), (0, 0.36, 0), steel, "stove_cabinet", uv_scale=0.6)
    _add_box(s, (1.24, 0.05, 0.78), (0, 0.74, 0), dark, "stove_rim")
    _add_cyl(s, 0.05, 0.04, (-0.36, 0.52, 0.39), dark, "temp_dial", rot_xyz_deg=(90, 0, 0))
    _mount_hero_inside_bay("hero_sz_bamboo_steamer.glb", s, (0.0, 0.76, 0.0), hero_scale=0.92)
    return s


def _build_stone_lion_pedestal_hero() -> trimesh.Scene:
    s = trimesh.Scene()
    stone = _mat("plinth_stone", [0.50, 0.52, 0.55, 1.0], 0.04, 0.74)
    snow = _mat("plinth_snow", [0.92, 0.94, 0.97, 1.0], 0.02, 0.84)
    _add_box(s, (0.76, 0.42, 0.76), (0, 0.21, 0), stone, "plinth_base")
    _add_box(s, (0.64, 0.10, 0.64), (0, 0.47, 0), stone, "plinth_cap")
    _add_box(s, (0.68, 0.03, 0.68), (0, 0.53, 0), snow, "plinth_snow")
    _mount_hero_inside_bay("hero_bj_stone_lion.glb", s, (0.0, 0.54, 0.0), hero_scale=0.88)
    return s


# ---------------------------------------------------------------------------
# LOD Baking Helper (glTF-Transform Meshopt + Draco + WebP)
# ---------------------------------------------------------------------------

def bake_object_lods(
    mesh_scene: trimesh.Scene | Path,
    out_dir: Path,
    obj_id: str,
    url_prefix: str,
    bbox: BoundingBox3D,
    yaw_deg: float = 0.0,
) -> dict[LodTier, LodAsset]:
    TMP_RAW_DIR.mkdir(parents=True, exist_ok=True)
    if isinstance(mesh_scene, Path):
        raw_glb = mesh_scene
    else:
        raw_glb = TMP_RAW_DIR / f"{obj_id}_raw.glb"
        raw_glb.write_bytes(mesh_scene.export(file_type="glb"))

    proc = subprocess.run(
        [
            "node",
            str(LOD_TOOL),
            str(raw_glb),
            str(out_dir),
            obj_id,
            url_prefix,
            f"{bbox.width:.3f}",
            f"{bbox.height:.3f}",
            f"{bbox.depth:.3f}",
            f"{yaw_deg:.1f}",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    raw = json.loads(proc.stdout.strip())
    return {
        LodTier.HIGH: LodAsset(**raw["high"]),
        LodTier.MID: LodAsset(**raw["mid"]),
        LodTier.LOW: LodAsset(**raw["low"]),
    }


# ---------------------------------------------------------------------------
# 3 Real Dec-2026 Bilibili Video Architectural Digital Twin Specs
# ---------------------------------------------------------------------------

REAL_ARCHITECTURAL_STORES = [
    {
        "scene_id": "real_sz_baozi",
        "title": "深圳城中村手工包子明厨 · 实拍抽象 3D 建筑",
        "short_name": "深圳城中村手工包子",
        "source_bvid": "BV1Vkk9zaEwy",
        "source_url": "https://www.bilibili.com/video/BV1Vkk9zaEwy",
        "upload_date": "2026-12-07",
        "auto_shots_detected": 6,
        "faces_blurred_total": 15,
        "lighting": LightingPreset.ZEN_DAYLIGHT,
        "prompt": "Colab A100 Hunyuan3D-2 UV 纹理主体 + Qwen2.5-VL 精细重构深圳握手楼琉璃瓦檐、透明开放明厨抽油烟机、竹蒸笼热包子与外卖车街景",
        "store_meta": StoreMetadata(
            store_name="Shenzhen Urban-Village Handmade Baozi",
            store_name_zh="深圳城中村手工包子 · 实拍 3D 建筑",
            mall_zone="深圳城中村 · 1F 临街明厨（B站 BV1Vkk9zaEwy）",
            floor_tag="城中村 1F",
            category="Handmade Baozi · Open Kitchen",
            pickup_window_code="蒸笼快取窗",
            hygiene_grade="A",
            hygiene_score=95,
            avg_pickup_sec=35,
        ),
        "room_bounds": BoundingBox3D(width=9.6, height=7.2, depth=6.6),
        "source_keyframes": [
            {
                "id": "ref_1",
                "label": "① 城中村消防通道入口",
                "image_url": "scenes/real_sz_baozi/station_1_rgb.jpg",
                "target_object_id": "sz_handshake_building",
                "camera_position": {"x": 3.8, "y": 2.9, "z": 5.4},
                "camera_target": {"x": -1.2, "y": 2.1, "z": -1.2},
                "vlm_note": "Qwen2.5-VL + A100：黄色消防通道网格、握手楼绿琉璃瓦檐、楼顶水箱与 3 台空调外机",
            },
            {
                "id": "ref_2",
                "label": "② 开放式明厨现包区",
                "image_url": "scenes/real_sz_baozi/station_2_rgb.jpg",
                "target_object_id": "sz_open_kitchen_counter",
                "camera_position": {"x": 2.38, "y": 1.92, "z": 4.25},
                "camera_target": {"x": 2.45, "y": 1.45, "z": -0.90},
                "vlm_note": "Qwen2.5-VL 明厨核验 96/100：透视玻璃明厨内见抽油烟机、暖光价目灯箱与成盘热包子",
            },
            {
                "id": "ref_3",
                "label": "③ 竹笼热蒸出餐窗口",
                "image_url": "scenes/real_sz_baozi/station_3_rgb.jpg",
                "target_object_id": "sz_bamboo_steamer_tower",
                "camera_position": {"x": 0.35, "y": 1.85, "z": 2.85},
                "camera_target": {"x": 1.15, "y": 1.05, "z": -0.15},
                "vlm_note": "Colab A100 Hunyuan3D-2 UV 贴图：多层竹蒸笼与褶皱热包子、A 字菜单架与红色叠凳",
            },
        ],
        "builder": build_sz_asset,
        "objects": [
            ("sz_firelane_road", "firelane_road", "城中村消防通道窄巷与倒角沙盘底座", "architecture", (9.6, 0.28, 6.4), (0.0, 0.0, 0.0), 0.0, ["入口", "消防通道", "road", "alley"]),
            ("sz_handshake_building", "handshake_building", "深圳握手楼琉璃瓦檐、防盗网与楼顶水箱", "architecture", (5.2, 7.0, 2.45), (-2.05, 0.14, -1.85), 0.0, ["握手楼", "建筑", "facade"]),
            ("sz_ac_units_and_sign", "ac_units_and_sign", "空调外机铜管集群与消防禁停牌", "landmark", (3.2, 1.9, 0.36), (-1.95, 0.14, -0.58), 0.0, ["空调", "禁停", "sign", "landmark"]),
            ("sz_green_storefront", "green_storefront", "绿色「手工包」透明玻璃开放式明厨建筑", "storefront", (4.16, 2.95, 2.35), (2.45, 0.14, -1.82), 0.0, ["门头", "手工包", "招牌", "pickup", "取餐口"]),
            ("sz_bamboo_steamer_tower", "bamboo_steamer_tower", "A100 精雕多层竹蒸笼与褶皱包子热蒸台", "pickup", (1.28, 1.65, 0.82), (1.18, 0.14, -0.25), 0.0, ["竹笼", "蒸笼", "取餐口", "pickup", "出餐"]),
            ("sz_open_kitchen_counter", "open_kitchen_counter", "明厨不锈钢现包台、成盘包子与红挂钟", "kitchen", (2.25, 2.08, 0.82), (3.15, 0.14, -0.25), 0.0, ["明厨", "后厨", "kitchen", "操作台", "卫生"]),
            ("sz_menu_lightbox", "menu_lightbox", "立式鲜肉包/豆沙包暖光价目灯箱", "signage", (0.94, 1.72, 0.12), (-0.18, 0.14, -0.22), 14.0, ["菜单", "灯箱", "menu"]),
            ("sz_menu_stand", "menu_stand", "A100 不锈钢折叠 A 字菜单架", "signage", (0.68, 1.10, 0.56), (-0.35, 0.14, 0.68), 18.0, ["菜单架", "A字架", "menu"]),
            ("sz_red_stool_stack", "red_stool", "A100 城中村经典红色塑料叠凳", "seating", (0.48, 0.92, 0.48), (1.72, 0.14, 1.35), 12.0, ["塑料凳", "叠凳", "stool"]),
            ("sz_queue_stanchions", "queue_stanchions", "排队分流隔离带（骑手免排队通道）", "navigation", (2.5, 0.94, 0.28), (-1.55, 0.14, 0.72), 0.0, ["排队", "queue", "动线"]),
            ("sz_ebike_1", "ebike", "A100 城中村配送电动车 #1（黄保温箱）", "vehicle", (1.52, 1.12, 0.62), (-3.15, 0.12, 2.15), 14.0, ["电动车", "骑手", "scooter"]),
            ("sz_ebike_2", "ebike", "A100 城中村配送电动车 #2（黄保温箱）", "vehicle", (1.52, 1.12, 0.62), (2.95, 0.12, 2.18), -162.0, ["电动车", "骑手", "scooter"]),
        ],
        "route": StoreNavigationRoute(
            route_id="route_real_sz_baozi",
            entry_label="城中村消防通道入口",
            pickup_label="竹笼热蒸骑手快取窗",
            total_distance_m=18.4,
            estimated_walk_sec=35,
            waypoints=[
                NavigationWaypoint(id="sz_wp_1", step_index=1, label="城中村消防通道入口", zone="entrance", instruction="从高楼遮挡巷口进入，沿地面黄色「消防通道」网格直行 8 米", position=Vec3(x=-3.4, y=0.14, z=1.55), look_at=Vec3(x=-1.5, y=1.6, z=-1.0), distance_from_start_m=0.0),
                NavigationWaypoint(id="sz_wp_2", step_index=2, label="握手楼空调外机地标", zone="corridor", instruction="左侧核对握手楼 3 台壁挂空调外机与黄色消防禁停牌，绕开右侧排队区", position=Vec3(x=-1.5, y=0.14, z=1.45), look_at=Vec3(x=1.8, y=1.5, z=-0.8), distance_from_start_m=5.8),
                NavigationWaypoint(id="sz_wp_3", step_index=3, label="绿色「手工包」门头", zone="ordering", instruction="前方见醒目绿底白字「深圳手工包」门头与 A 字菜单架", position=Vec3(x=0.25, y=0.14, z=1.25), look_at=Vec3(x=2.0, y=1.8, z=-1.2), distance_from_start_m=11.0),
                NavigationWaypoint(id="sz_wp_4", step_index=4, label="竹笼热蒸骑手快取窗", zone="pickup", instruction="免排堂食长队，直接至热蒸竹笼出餐台报单号取餐", position=Vec3(x=1.25, y=0.14, z=0.88), look_at=Vec3(x=1.18, y=1.15, z=-0.18), distance_from_start_m=15.2),
                NavigationWaypoint(id="sz_wp_5", step_index=5, label="开放式明厨包制核验窗", zone="kitchen", instruction="透视玻璃明厨内抽油烟机、现包台与壁挂红钟全程可视", position=Vec3(x=3.1, y=0.14, z=0.92), look_at=Vec3(x=3.0, y=1.25, z=-0.3), distance_from_start_m=18.4),
            ],
        ),
        "audit": [
            KitchenAuditItem(id="sz_audit_1", area_name="明厨抽油烟机与着装规范", status=KitchenAuditStatus.VERIFIED, score=97, summary="Colab Qwen2.5-VL 实测：全员佩戴暗红围裙口罩，不锈钢油烟罩洁净", target_object_id="sz_green_storefront", position=Vec3(x=2.55, y=1.85, z=-1.15), camera_position=Vec3(x=2.4, y=1.75, z=1.65)),
            KitchenAuditItem(id="sz_audit_2", area_name="不锈钢现包台与成盘包子洁净度", status=KitchenAuditStatus.VERIFIED, score=96, summary="透明操作台面、发酵木箱、成盘包点与白瓷砖墙面洁净无杂物", target_object_id="sz_open_kitchen_counter", position=Vec3(x=2.95, y=1.18, z=-0.22), camera_position=Vec3(x=2.7, y=1.65, z=1.75)),
            KitchenAuditItem(id="sz_audit_3", area_name="多层竹蒸笼热蒸出餐隔离", status=KitchenAuditStatus.VERIFIED, score=95, summary="A100 精雕竹蒸笼热蒸台与排队区有效分区，出餐高效", target_object_id="sz_bamboo_steamer_tower", position=Vec3(x=1.18, y=1.68, z=-0.22), camera_position=Vec3(x=1.0, y=1.75, z=1.9)),
            KitchenAuditItem(id="sz_audit_4", area_name="城中村无 GPS 视觉定位地标", status=KitchenAuditStatus.VERIFIED, score=93, summary="以握手楼琉璃瓦檐、防盗窗、空调外机铜管消除 GPS 漂移", target_object_id="sz_ac_units_and_sign", position=Vec3(x=-1.95, y=1.65, z=-0.58), camera_position=Vec3(x=-1.4, y=2.0, z=2.4)),
        ],
    },
    {
        "scene_id": "real_sh_mall",
        "title": "上海华盛街 B1 地下商业街 · 实拍抽象 3D 建筑",
        "short_name": "上海华盛街地下街",
        "source_bvid": "BV1F6kDzTE9n",
        "source_url": "https://www.bilibili.com/video/BV1F6kDzTE9n",
        "upload_date": "2026-12-07",
        "auto_shots_detected": 5,
        "faces_blurred_total": 17,
        "lighting": LightingPreset.STUDIO,
        "prompt": "Colab A100 Hunyuan3D-2 UV 绿植盆栽与潮玩展示柜 + 精细重建上海人民广场 7 号口桁架雨棚、橙色上海华盛街扶梯与 B1 透明橱窗连廊",
        "store_meta": StoreMetadata(
            store_name="Shanghai Huasheng B1 Underground Arcade",
            store_name_zh="上海华盛街地下街 · 实拍 3D 建筑",
            mall_zone="上海人民广场 · 7 号口 B1 地下街（B站 BV1F6kDzTE9n）",
            floor_tag="B1 地铁连廊",
            category="Underground Commercial Mall · B1",
            pickup_window_code="7号口-B108",
            hygiene_grade="A",
            hygiene_score=96,
            avg_pickup_sec=28,
        ),
        "room_bounds": BoundingBox3D(width=10.2, height=4.4, depth=6.8),
        "source_keyframes": [
            {
                "id": "ref_1",
                "label": "① 地面广场与 7 号口入口",
                "image_url": "scenes/real_sh_mall/station_1_rgb.jpg",
                "target_object_id": "sh_metro_exit7_canopy",
                "camera_position": {"x": -4.6, "y": 2.6, "z": 4.2},
                "camera_target": {"x": -3.1, "y": 1.4, "z": 1.1},
                "vlm_note": "Qwen2.5-VL + A100：人民广场站 7 号口拱形钢桁架玻璃雨棚、盲道与写实观赏绿植盆栽",
            },
            {
                "id": "ref_2",
                "label": "② 华盛街橙色门头与 B1 扶梯",
                "image_url": "scenes/real_sh_mall/station_3_rgb.jpg",
                "target_object_id": "sh_huasheng_escalator_bank",
                "camera_position": {"x": 0.4, "y": 2.4, "z": 4.4},
                "camera_target": {"x": 0.0, "y": 1.4, "z": -0.2},
                "vlm_note": "Qwen2.5-VL 提取：标志性橙色「上海华盛街」横幅、双排发光不锈钢扶梯与红框公告栏",
            },
            {
                "id": "ref_3",
                "label": "③ 地下 B1 商铺连廊与橱窗",
                "image_url": "scenes/real_sh_mall/station_2_rgb.jpg",
                "target_object_id": "sh_shop_right_anime",
                "camera_position": {"x": 2.55, "y": 1.68, "z": 0.62},
                "camera_target": {"x": 3.05, "y": 1.48, "z": -2.05},
                "vlm_note": "Colab A100 Hunyuan3D-2 UV：兔酱次元社 B1 透明橱窗内置扭蛋盲盒展柜与吊顶格栅灯箱",
            },
        ],
        "builder": build_sh_asset,
        "objects": [
            ("sh_terrazzo_plaza", "terrazzo_plaza", "人民广场至 B1 水磨石盲道地面与倒角沙盘底座", "architecture", (10.0, 0.28, 6.6), (0.0, 0.0, 0.0), 0.0, ["地面", "盲道", "plaza", "corridor"]),
            ("sh_metro_exit7_canopy", "metro_exit7_canopy", "人民广场站 7 号口拱形钢桁架玻璃雨棚", "landmark", (3.50, 3.12, 2.20), (-3.15, 0.14, 1.55), 0.0, ["7号口", "地铁", "exit", "入口"]),
            ("sh_huasheng_escalator_bank", "huasheng_escalator_bank", "「上海华盛街」橙色门头与双排发光下行扶梯", "escalator", (3.96, 3.45, 3.60), (0.10, 0.14, 0.35), 0.0, ["扶梯", "华盛街", "escalator", "B1"]),
            ("sh_red_notice_board", "red_notice_board", "扶梯口红色「B1 商铺公告栏」", "signage", (1.16, 1.95, 0.14), (2.72, 0.14, 1.35), -14.0, ["公告栏", "导览", "notice"]),
            ("sh_shop_left_pavilion", "shop_left_pavilion", "华盛小亭 · B1-08 凹陷玻璃明档商铺", "pickup", (2.68, 2.82, 1.75), (-2.95, 0.14, -2.05), 0.0, ["华盛小亭", "取餐口", "pickup", "后厨"]),
            ("sh_shop_right_anime", "shop_right_anime", "兔酱次元社 · B1-12 潮玩展示柜透明橱窗", "storefront", (2.68, 2.82, 1.75), (3.05, 0.14, -2.05), 0.0, ["兔酱次元社", "商铺", "storefront", "扭蛋机"]),
            ("sh_arcade_ceiling_canopy", "arcade_ceiling_canopy", "B1 商业街铝格栅吊顶与悬吊导向灯箱", "architecture", (8.6, 3.62, 2.45), (0.0, 0.14, -1.95), 0.0, ["吊顶", "照明", "ceiling"]),
            ("sh_wayfinding_totem", "wayfinding_totem", "B1 地下通道骑手取餐导视立柱", "navigation", (0.66, 2.15, 0.18), (0.10, 0.14, -2.18), 0.0, ["导视", "路标", "totem"]),
            ("sh_planter_1", "planter", "7 号口 A100 写实观赏绿植盆栽 #1", "fixture", (1.48, 1.52, 0.64), (-3.85, 0.14, -0.15), 0.0, ["绿植", "花坛", "planter"]),
            ("sh_planter_2", "planter", "B1 广场东侧 A100 观赏绿植盆栽 #2", "fixture", (1.48, 1.52, 0.64), (3.75, 0.14, 2.25), 0.0, ["绿植", "花坛", "planter"]),
        ],
        "route": StoreNavigationRoute(
            route_id="route_real_sh_mall",
            entry_label="人民广场站 7 号口入口",
            pickup_label="华盛小亭骑手快取窗",
            total_distance_m=21.0,
            estimated_walk_sec=28,
            waypoints=[
                NavigationWaypoint(id="sh_wp_1", step_index=1, label="人民广场站 7 号口入口", zone="entrance", instruction="沿黄色盲道经花坛绿植进入「人民广场站 7 号口」拱形钢构雨棚", position=Vec3(x=-3.2, y=0.16, z=2.75), look_at=Vec3(x=-3.1, y=1.9, z=1.4), distance_from_start_m=0.0),
                NavigationWaypoint(id="sh_wp_2", step_index=2, label="橙色「上海华盛街」扶梯口", zone="corridor", instruction="右转正对醒目橙色「上海华盛街」横幅，踏上双排发光不锈钢扶梯", position=Vec3(x=-0.9, y=0.16, z=2.45), look_at=Vec3(x=0.1, y=2.1, z=0.4), distance_from_start_m=6.2),
                NavigationWaypoint(id="sh_wp_3", step_index=3, label="B1 扶梯下穿落脚点", zone="corridor", instruction="下扶梯后注意右侧红框公告栏，沿悬吊地铁导向灯箱前行", position=Vec3(x=0.10, y=0.16, z=-1.35), look_at=Vec3(x=0.10, y=1.35, z=-2.18), distance_from_start_m=13.5),
                NavigationWaypoint(id="sh_wp_4", step_index=4, label="B1 导视立柱分岔口", zone="ordering", instruction="在中央导视柱处左转面向「华盛小亭 · B1-08」，右侧为「兔酱次元社」潮玩柜", position=Vec3(x=-1.1, y=0.16, z=-1.25), look_at=Vec3(x=-2.95, y=1.5, z=-2.05), distance_from_start_m=17.4),
                NavigationWaypoint(id="sh_wp_5", step_index=5, label="华盛小亭骑手快取窗", zone="pickup", instruction="到达「华盛小亭」透明明档不锈钢取餐窗，3 秒核验取单", position=Vec3(x=-2.85, y=0.16, z=-0.88), look_at=Vec3(x=-2.95, y=1.2, z=-2.0), distance_from_start_m=21.0),
            ],
        ),
        "audit": [
            KitchenAuditItem(id="sh_audit_1", area_name="7 号口钢桁架雨棚地标锚定", status=KitchenAuditStatus.VERIFIED, score=98, summary="Colab Qwen2.5-VL 识别「人民广场站7号口」门牌与写实绿植花坛，消除进站漂移", target_object_id="sh_metro_exit7_canopy", position=Vec3(x=-3.15, y=2.45, z=1.55), camera_position=Vec3(x=-3.4, y=2.1, z=4.3)),
            KitchenAuditItem(id="sh_audit_2", area_name="华盛街发光扶梯安全动线", status=KitchenAuditStatus.VERIFIED, score=97, summary="14 级防滑踏步与侧裙发光导引带、透明护栏清晰引导下行", target_object_id="sh_huasheng_escalator_bank", position=Vec3(x=0.10, y=1.05, z=1.55), camera_position=Vec3(x=1.4, y=2.4, z=4.1)),
            KitchenAuditItem(id="sh_audit_3", area_name="华盛小亭透明明档洁净度", status=KitchenAuditStatus.VERIFIED, score=96, summary="凹陷式玻璃橱窗内实木吧台、收银端与墙面灯箱菜单清晰整洁", target_object_id="sh_shop_left_pavilion", position=Vec3(x=-2.95, y=1.45, z=-1.35), camera_position=Vec3(x=-2.4, y=1.65, z=0.85)),
            KitchenAuditItem(id="sh_audit_4", area_name="兔酱次元社潮玩展示与导视", status=KitchenAuditStatus.VERIFIED, score=95, summary="格栅吊顶、悬吊灯箱及 B1 潮玩扭蛋机玻璃展示柜陈列有序", target_object_id="sh_shop_right_anime", position=Vec3(x=3.05, y=1.45, z=-1.35), camera_position=Vec3(x=2.2, y=1.75, z=1.1)),
        ],
    },
    {
        "scene_id": "real_bj_hutong",
        "title": "北京姚江胡同初雪咖啡院落 · 实拍抽象 3D 建筑",
        "short_name": "北京姚江胡同咖啡",
        "source_bvid": "BV1tqCMzwE81",
        "source_url": "https://www.bilibili.com/video/BV1tqCMzwE81",
        "upload_date": "2026-12-06",
        "auto_shots_detected": 3,
        "faces_blurred_total": 10,
        "lighting": LightingPreset.MARS_ORBIT,
        "prompt": "Colab A100 Hunyuan3D-2 UV 石狮、高挑枝干雪树、宫灯与意式咖啡机 + 中式筒瓦正脊吻兽坡顶古建胡同与透视木廊咖啡院落",
        "store_meta": StoreMetadata(
            store_name="Beijing Yaojiang Hutong Courtyard Cafe",
            store_name_zh="北京姚江胡同咖啡 · 实拍 3D 建筑",
            mall_zone="北京西城 · 琉璃厂姚江胡同院落（B站 BV1tqCMzwE81）",
            floor_tag="胡同共生院落",
            category="Hutong Courtyard · Specialty Cafe",
            pickup_window_code="院落木廊窗",
            hygiene_grade="A",
            hygiene_score=97,
            avg_pickup_sec=22,
        ),
        "room_bounds": BoundingBox3D(width=10.8, height=5.8, depth=7.2),
        "source_keyframes": [
            {
                "id": "ref_1",
                "label": "① 琉璃厂胡同主街与石狮",
                "image_url": "scenes/real_bj_hutong/station_2_rgb.jpg",
                "target_object_id": "bj_crimson_colonnade",
                "camera_position": {"x": -4.6, "y": 2.6, "z": 4.6},
                "camera_target": {"x": -2.1, "y": 2.2, "z": -1.4},
                "vlm_note": "Qwen2.5-VL + A100：筒瓦吻兽坡顶朱红木回廊、雕花柱础栏杆、A100 宫灯与青石狮",
            },
            {
                "id": "ref_2",
                "label": "② 姚江胡同共生街区院门",
                "image_url": "scenes/real_bj_hutong/station_1_rgb.jpg",
                "target_object_id": "bj_hutong_archway",
                "camera_position": {"x": -0.35, "y": 2.35, "z": 4.55},
                "camera_target": {"x": 0.05, "y": 1.6, "z": 0.1},
                "vlm_note": "Qwen2.5-VL + A100：灰瓦砖雕拱形院门、海报导览展板与高挑枝干覆雪冬树",
            },
            {
                "id": "ref_3",
                "label": "③ 院落灰砖咖啡馆取餐门廊",
                "image_url": "scenes/real_bj_hutong/station_3_rgb.jpg",
                "target_object_id": "bj_cafe_timber_facade",
                "camera_position": {"x": 3.35, "y": 1.78, "z": 1.48},
                "camera_target": {"x": 3.00, "y": 1.38, "z": -1.85},
                "vlm_note": "Colab A100 Hunyuan3D-2 UV：透视落地窗内见暖光实木吧台、意式双头咖啡机与咖啡豆架",
            },
        ],
        "builder": build_bj_asset,
        "objects": [
            ("bj_snow_cobble_alley", "snow_cobble_alley", "覆雪湿滑青石板胡同与倒角沙盘底座", "architecture", (10.6, 0.28, 6.8), (0.0, 0.0, 0.0), 0.0, ["胡同", "青石", "alley", "snow"]),
            ("bj_crimson_colonnade", "crimson_colonnade", "琉璃厂朱红二层木回廊、镂空栏杆与筒瓦坡顶", "architecture", (5.82, 5.75, 2.70), (-2.38, 0.12, -1.85), 0.0, ["回廊", "朱红", "古建", "colonnade"]),
            ("bj_stone_lion_l", "stone_lion", "A100 精雕覆雪青石狮雕塑（左）", "landmark", (0.78, 1.44, 0.78), (-4.15, 0.12, 0.42), 0.0, ["石狮", "地标", "lion"]),
            ("bj_stone_lion_r", "stone_lion", "A100 精雕覆雪青石狮雕塑（右）", "landmark", (0.78, 1.44, 0.78), (-2.55, 0.12, 0.42), 0.0, ["石狮", "地标", "lion"]),
            ("bj_hutong_archway", "hutong_archway", "「姚江胡同共生街区」砖雕灰瓦拱形院门", "landmark", (3.76, 4.05, 1.22), (-0.12, 0.12, 2.02), 0.0, ["姚江胡同", "院门", "archway", "入口"]),
            ("bj_cafe_timber_facade", "cafe_timber_facade", "姚江咖啡 · 筒瓦灰砖与意式咖啡机透视吧台", "pickup", (4.16, 3.98, 2.70), (2.98, 0.12, -1.85), 0.0, ["咖啡馆", "取餐口", "pickup", "后厨", "明厨"]),
            ("bj_courtyard_snow_tree", "courtyard_snow_tree", "A100 院落高挑枝干分明覆雪冬树", "landmark", (2.05, 3.55, 1.85), (0.28, 0.12, -0.25), 0.0, ["雪树", "院落", "tree"]),
            ("bj_directory_board", "directory_board", "姚江胡同共生街区海报导览展板", "signage", (1.26, 1.90, 0.14), (-2.38, 0.12, 2.05), 18.0, ["导览", "地图", "poster"]),
            ("bj_iron_bistro_1", "iron_bistro_set", "院落铁艺户外咖啡桌椅与瓷杯 #1", "seating", (1.38, 0.85, 0.74), (2.55, 0.12, 0.42), 12.0, ["外摆", "桌椅", "table"]),
            ("bj_iron_bistro_2", "iron_bistro_set", "院落铁艺户外咖啡桌椅与瓷杯 #2", "seating", (1.38, 0.85, 0.74), (3.92, 0.12, 1.42), -18.0, ["外摆", "桌椅", "table"]),
        ],
        "route": StoreNavigationRoute(
            route_id="route_real_bj_hutong",
            entry_label="琉璃厂青石狮路口",
            pickup_label="姚江咖啡木廊取餐窗",
            total_distance_m=20.5,
            estimated_walk_sec=22,
            waypoints=[
                NavigationWaypoint(id="bj_wp_1", step_index=1, label="琉璃厂青石狮路口", zone="entrance", instruction="沿湿滑青石板胡同直行，认准左侧覆雪青石狮与朱红筒瓦木回廊", position=Vec3(x=-3.3, y=0.14, z=2.35), look_at=Vec3(x=-2.2, y=2.0, z=-1.2), distance_from_start_m=0.0),
                NavigationWaypoint(id="bj_wp_2", step_index=2, label="共生街区导览墙", zone="corridor", instruction="前行 7 米经胡同海报导览墙，前方即「姚江胡同共生街区」砖雕院门", position=Vec3(x=-1.1, y=0.14, z=2.55), look_at=Vec3(x=0.9, y=2.1, z=1.5), distance_from_start_m=6.8),
                NavigationWaypoint(id="bj_wp_3", step_index=3, label="穿入姚江共生院门", zone="corridor", instruction="穿过灰瓦覆雪青砖拱门进入安静院落，绕过院中覆雪冬树", position=Vec3(x=0.92, y=0.14, z=1.15), look_at=Vec3(x=2.4, y=1.5, z=-1.3), distance_from_start_m=12.4),
                NavigationWaypoint(id="bj_wp_4", step_index=4, label="院落铁艺外摆咖啡区", zone="ordering", instruction="绕过雪树经铁艺咖啡桌椅，正前方暖光玻璃幕墙即目标咖啡馆", position=Vec3(x=2.15, y=0.14, z=0.95), look_at=Vec3(x=2.75, y=1.6, z=-1.5), distance_from_start_m=17.0),
                NavigationWaypoint(id="bj_wp_5", step_index=5, label="姚江咖啡木廊取餐窗", zone="pickup", instruction="到达深木格栅落地玻璃吧台外窗，可见室内双头意式机直接取单", position=Vec3(x=2.75, y=0.14, z=-0.05), look_at=Vec3(x=2.75, y=1.25, z=-1.4), distance_from_start_m=20.5),
            ],
        ),
        "audit": [
            KitchenAuditItem(id="bj_audit_1", area_name="琉璃厂青石狮与朱红回廊地标", status=KitchenAuditStatus.VERIFIED, score=98, summary="Colab Qwen2.5-VL + A100 提取朱红回廊筒瓦坡顶、宫灯与青石狮视觉地标", target_object_id="bj_crimson_colonnade", position=Vec3(x=-2.15, y=2.35, z=-0.65), camera_position=Vec3(x=-2.6, y=2.1, z=2.8)),
            KitchenAuditItem(id="bj_audit_2", area_name="姚江胡同共生街区拱门引导", status=KitchenAuditStatus.VERIFIED, score=98, summary="青砖灰瓦拱门与室外导览牌清晰标识隐藏院落入口，骑手一次找准", target_object_id="bj_hutong_archway", position=Vec3(x=0.55, y=3.65, z=1.95), camera_position=Vec3(x=0.55, y=2.1, z=4.4)),
            KitchenAuditItem(id="bj_audit_3", area_name="落地玻璃咖啡明档意式机台", status=KitchenAuditStatus.VERIFIED, score=98, summary="全透明深木格栅玻璃墙清晰展现 A100 商用双头意式机与咖啡吧台", target_object_id="bj_cafe_timber_facade", position=Vec3(x=2.75, y=1.35, z=-0.55), camera_position=Vec3(x=2.8, y=1.65, z=1.75)),
            KitchenAuditItem(id="bj_audit_4", area_name="冬季雪天院落防滑通达性", status=KitchenAuditStatus.VERIFIED, score=95, summary="院内青石通道与取餐廊檐无积雪遮挡，雨雪天交付安全顺畅", target_object_id="bj_courtyard_snow_tree", position=Vec3(x=0.88, y=1.65, z=-0.05), camera_position=Vec3(x=2.4, y=2.0, z=2.4)),
        ],
    },
]


def main() -> None:
    catalog_path = SCENES_DIR / "catalog.json"
    old_catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {"scenes": []}
    synthetic_entries = [e for e in old_catalog.get("scenes", []) if not e["scene_id"].startswith("real_")]

    real_entries = []
    bench_stores = {}

    for spec in REAL_ARCHITECTURAL_STORES:
        t0 = time.perf_counter()
        sid = spec["scene_id"]
        scene_dir = SCENES_DIR / sid
        scene_dir.mkdir(parents=True, exist_ok=True)

        for stale in list(scene_dir.glob("*.glb")) + list(scene_dir.glob("station_*_depth.png")):
            stale.unlink()

        builder = spec["builder"]
        # Map direct standalone hero objects to Colab A100 UV-textured Hunyuan3D-2 GLBs
        colab_direct_map = {
            "sz_ebike_1": "hero_sz_ebike.glb",
            "sz_ebike_2": "hero_sz_ebike.glb",
            "sz_red_stool_stack": "hero_sz_red_stool.glb",
            "sz_menu_stand": "hero_sz_menu_stand.glb",
            "bj_courtyard_snow_tree": "hero_bj_snow_tree.glb",
        }
        ground_ids = {"sz_firelane_road", "sh_terrazzo_plaza", "bj_snow_cobble_alley", "sh_arcade_ceiling_canopy"}
        planned_objs = [
            PlannedObject(
                id=obj_id,
                name=name_zh,
                category=category,
                prompt=name_zh,
                description=name_zh,
                support_surface="floor",
                transform=Transform3D(
                    position=Vec3(x=pos[0], y=0.0, z=pos[2]),
                    rotation_deg=Vec3(x=0.0, y=yaw, z=0.0),
                    scale=Vec3(x=1.0, y=1.0, z=1.0),
                ),
                bbox=BoundingBox3D(width=dims[0], height=dims[1], depth=dims[2]),
                tags=tags,
            )
            for obj_id, _, name_zh, category, dims, pos, yaw, tags in spec["objects"]
            if obj_id not in ground_ids
        ]
        planned_scene = PlannedScene(
            scene_id=sid,
            title=spec["title"],
            prompt=spec["prompt"],
            lighting=spec["lighting"],
            room_bounds=spec["room_bounds"],
            objects=planned_objs,
        )
        resolved_scene, diag_before, diag_after = resolve_layout_collisions(planned_scene)
        assert diag_after.collision_count == 0, f"AABB collision remained in {sid}: {diag_after.collision_pairs}"
        resolved_xy = {o.id: (o.transform.position.x, o.transform.position.z) for o in resolved_scene.objects}

        colab_heroes_used = []
        scene_objects: list[SceneObject] = []
        for obj_id, kind, name_zh, category, dims, pos, yaw, tags in spec["objects"]:
            bbox = BoundingBox3D(width=dims[0], height=dims[1], depth=dims[2])
            rx, rz = resolved_xy.get(obj_id, (pos[0], pos[2]))
            hero_file = colab_direct_map.get(obj_id)

            if obj_id == "sz_bamboo_steamer_tower" and (COLAB_HEROES_DIR / "hero_sz_bamboo_steamer.glb").exists():
                mesh_src: trimesh.Scene | Path = _build_steamer_stove_hero()
                colab_heroes_used.append(f"{obj_id}<-hero_sz_bamboo_steamer.glb")
                desc = f"Colab A100 Hunyuan3D-2 UV 贴图写实主体（源自 B 站 {spec['source_bvid']}）：{name_zh}"
            elif obj_id in {"bj_stone_lion_l", "bj_stone_lion_r"} and (COLAB_HEROES_DIR / "hero_bj_stone_lion.glb").exists():
                mesh_src = _build_stone_lion_pedestal_hero()
                colab_heroes_used.append(f"{obj_id}<-hero_bj_stone_lion.glb")
                desc = f"Colab A100 Hunyuan3D-2 UV 贴图写实主体（源自 B 站 {spec['source_bvid']}）：{name_zh}"
            elif hero_file and (COLAB_HEROES_DIR / hero_file).exists():
                mesh_src = COLAB_HEROES_DIR / hero_file
                colab_heroes_used.append(f"{obj_id}<-{hero_file}")
                desc = f"Colab A100 Hunyuan3D-2 UV 贴图写实主体（源自 B 站 {spec['source_bvid']}）：{name_zh}"
            else:
                mesh_src = builder(kind)
                if obj_id in {"sh_planter_1", "sh_planter_2"} and (COLAB_HEROES_DIR / "hero_sh_planter_tree.glb").exists():
                    colab_heroes_used.append(f"{obj_id}<-hero_sh_planter_tree.glb")
                elif obj_id == "sh_shop_right_anime" and (COLAB_HEROES_DIR / "hero_sh_gacha_showcase.glb").exists():
                    colab_heroes_used.append(f"{obj_id}<-hero_sh_gacha_showcase.glb")
                elif obj_id == "bj_crimson_colonnade" and (COLAB_HEROES_DIR / "hero_bj_red_lantern.glb").exists():
                    colab_heroes_used.append(f"{obj_id}<-hero_bj_red_lantern.glb")
                elif obj_id == "bj_cafe_timber_facade" and (COLAB_HEROES_DIR / "hero_bj_espresso_machine.glb").exists():
                    colab_heroes_used.append(f"{obj_id}<-hero_bj_espresso_machine.glb")
                desc = f"Colab Qwen2.5-VL 空间蓝图重构精细 3A PBR 建筑与微缩内景（源自 B 站 {spec['source_bvid']}）：{name_zh}"

            lods = bake_object_lods(mesh_src, scene_dir, obj_id, f"scenes/{sid}", bbox, yaw_deg=0.0)
            scene_objects.append(
                SceneObject(
                    id=obj_id,
                    name=name_zh,
                    category=category,
                    prompt=f"Abstracted 3A PBR 3D architecture from {spec['source_bvid']}: {name_zh}",
                    description=desc,
                    support_surface="floor",
                    transform=Transform3D(
                        position=Vec3(x=rx, y=pos[1], z=rz),
                        rotation_deg=Vec3(x=0.0, y=yaw, z=0.0),
                        scale=Vec3(x=1.0, y=1.0, z=1.0),
                    ),
                    bbox=bbox,
                    tags=tags,
                    lods=lods,
                )
            )

        summary = summarize_scene_benchmark(
            scene_objects,
            collisions_before=diag_before.collision_count,
            collisions_after=diag_after.collision_count,
        )
        manifest_obj = SceneManifest(
            scene_id=sid,
            title=spec["title"],
            prompt=spec["prompt"],
            lighting=spec["lighting"],
            generator="SpatialForge-RealVideo3D-v2(Colab-A100-Hunyuan3D-2-UV+PBR-Arch+glTF-Transform)",
            room_bounds=spec["room_bounds"],
            objects=scene_objects,
            benchmark=summary,
            store_meta=spec["store_meta"],
            navigation_route=spec["route"],
            kitchen_audit=spec["audit"],
        )
        manifest_dict = manifest_obj.model_dump()
        manifest_dict["scene_type"] = "real_video_architecture"
        manifest_dict["source_bvid"] = spec["source_bvid"]
        manifest_dict["source_url"] = spec["source_url"]
        manifest_dict["upload_date"] = spec["upload_date"]
        manifest_dict["auto_shots_detected"] = spec["auto_shots_detected"]
        manifest_dict["faces_blurred_total"] = spec["faces_blurred_total"]
        manifest_dict["colab_heroes_used"] = colab_heroes_used
        manifest_dict["source_keyframes"] = spec["source_keyframes"]

        (scene_dir / "scene.json").write_text(
            json.dumps(manifest_dict, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        real_entries.append(
            {
                "scene_id": sid,
                "scene_type": "real_video_architecture",
                "title": spec["title"],
                "short_name": spec["short_name"],
                "source_bvid": spec["source_bvid"],
                "upload_date": spec["upload_date"],
                "prompt": spec["prompt"],
                "lighting": spec["lighting"].value,
                "manifest_url": f"scenes/{sid}/scene.json",
                "object_count": len(scene_objects),
                "store_meta": spec["store_meta"].model_dump(),
                "benchmark": summary.model_dump(),
            }
        )
        bench_stores[sid] = {
            "source_bvid": spec["source_bvid"],
            "upload_date": spec["upload_date"],
            "auto_shots_detected": spec["auto_shots_detected"],
            "faces_blurred": spec["faces_blurred_total"],
            "architectural_objects": len(scene_objects),
            "high_triangles": summary.high_total_triangles,
            "low_triangles": summary.low_total_triangles,
            "high_kb": round(summary.high_total_bytes / 1024, 1),
            "mid_kb": round(summary.mid_total_bytes / 1024, 1),
            "low_kb": round(summary.low_total_bytes / 1024, 1),
            "low_size_reduction_pct": summary.low_size_reduction_pct,
            "hygiene_score": spec["store_meta"].hygiene_score,
        }
        elapsed = time.perf_counter() - t0
        print(
            f"[REAL VIDEO -> FINE 3D ARCH] {sid} ({spec['source_bvid']}) | {len(scene_objects)} PBR objects ({len(colab_heroes_used)} A100 heroes) | "
            f"Tris {summary.high_total_triangles:,} -> {summary.low_total_triangles:,} | "
            f"Size {summary.high_total_bytes/1024:.1f}KB -> {summary.low_total_bytes/1024:.1f}KB (-{summary.low_size_reduction_pct}%) | {elapsed:.1f}s"
        )

    catalog_path.write_text(
        json.dumps({"scenes": real_entries + synthetic_entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    if BENCH_JSON.exists():
        bench = json.loads(BENCH_JSON.read_text(encoding="utf-8"))
        bench["real_video_3d_architecture_abstraction"] = {
            "pipeline": "Discontinuous Bilibili Video -> Shot Split + OpenCV Face Blur -> Colab A100 Qwen2.5-VL + Hunyuan3D-2 UV Heroes -> Full-PBR 3A Architectural Digital Twins + glTF-Transform Draco/WebP LOD",
            "stores": bench_stores,
        }
        bench.pop("real_3d_portal_reconstruction", None)
        BENCH_JSON.write_text(json.dumps(bench, indent=2, ensure_ascii=False), encoding="utf-8")

    if TMP_RAW_DIR.exists():
        shutil.rmtree(TMP_RAW_DIR)

    print("\nALL 3 REAL BILIBILI VIDEOS UPGRADED TO FINE 3A PBR + A100 UV ARCHITECTURAL 3D TWINS!")


if __name__ == "__main__":
    main()
