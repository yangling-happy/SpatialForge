"""Feed-forward Depth-to-3D Textured Spatial Slice Builder for Discontinuous UGC Videos.

Converts a single representative keyframe (RGB) + Depth-Anything-V2 relative/metric depth map
into a clean, UV-textured, flying-pixel-culled `.glb` 3D spatial slice that renders cleanly
in Three.js / Filament / RealityKit and compresses well with glTF-Transform.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageFilter


@dataclass(frozen=True)
class DepthMeshResult:
    glb_path: str
    vertices: int
    triangles: int
    culled_flying_triangles: int
    size_bytes: int


def _smooth_depth_box(depth: np.ndarray, passes: int = 2) -> np.ndarray:
    """Fast pure-NumPy 3x3 smoothing to remove micro-staircasing before 3D unprojection."""
    d = depth.astype(np.float32).copy()
    for _ in range(passes):
        p = np.pad(d, 1, mode="edge")
        d = (
            p[:-2, :-2]
            + p[:-2, 1:-1]
            + p[:-2, 2:]
            + p[1:-1, :-2]
            + 2.0 * p[1:-1, 1:-1]
            + p[1:-1, 2:]
            + p[2:, :-2]
            + p[2:, 1:-1]
            + p[2:, 2:]
        ) / 10.0
    return d


def build_textured_depth_glb(
    rgb_image: Image.Image,
    depth_map: np.ndarray,
    output_glb: Path,
    *,
    grid_max_dim: int = 220,
    texture_max_dim: int = 1024,
    fov_deg: float = 58.0,
    z_near: float = 1.35,
    z_far: float = 5.4,
    higher_is_closer: bool = True,
    depth_jump_ratio: float = 0.068,
    crop_bottom_pct: float = 0.0,
) -> DepthMeshResult:
    """Unproject RGB + depth map into a flying-pixel-culled, UV-textured `.glb` spatial slice."""
    rgb = rgb_image.convert("RGB")
    d_arr = np.asarray(depth_map, dtype=np.float32)
    if d_arr.ndim == 3:
        d_arr = d_arr[:, :, 0]

    # Optional bottom subtitle trim for Bilibili/UGC clips
    if crop_bottom_pct > 0.0:
        keep_h_rgb = int(rgb.height * (1.0 - crop_bottom_pct))
        keep_h_d = int(d_arr.shape[0] * (1.0 - crop_bottom_pct))
        rgb = rgb.crop((0, 0, rgb.width, max(16, keep_h_rgb)))
        d_arr = d_arr[: max(16, keep_h_d), :]

    w0, h0 = rgb.size
    scale = grid_max_dim / max(w0, h0)
    gw = max(24, int(round(w0 * scale)))
    gh = max(24, int(round(h0 * scale)))

    # Resize depth to vertex grid & normalize robustly (p2..p98) with mild gamma to prevent outlier crushing
    d_min_raw, d_max_raw = float(np.percentile(d_arr, 2)), float(np.percentile(d_arr, 98))
    d_norm = np.clip((d_arr - d_min_raw) / max(d_max_raw - d_min_raw, 1e-6), 0.0, 1.0)
    d_norm = np.power(d_norm, 0.82)
    d_grid_im = Image.fromarray((d_norm * 65535.0).astype(np.uint16)).resize(
        (gw, gh), Image.Resampling.BILINEAR
    )
    d_grid = np.asarray(d_grid_im, dtype=np.float32) / 65535.0
    d_grid = _smooth_depth_box(d_grid, passes=2)

    # Convert relative depth (higher_is_closer -> inverse depth/disparity) into smooth metric Z
    inv_near = 1.0 / z_near
    inv_far = 1.0 / z_far
    if higher_is_closer:
        inv_z = inv_far + d_grid * (inv_near - inv_far)
    else:
        inv_z = inv_near - d_grid * (inv_near - inv_far)
    z_m = 1.0 / np.clip(inv_z, 1e-4, 1e4)

    # Perspective unprojection (OpenGL / glTF right-handed: +X right, +Y up, -Z forward)
    focal = (gw * 0.5) / math.tan(math.radians(fov_deg * 0.5))
    cx = (gw - 1) * 0.5
    cy = (gh - 1) * 0.5
    uu, vv = np.meshgrid(np.arange(gw, dtype=np.float32), np.arange(gh, dtype=np.float32))

    x_m = (uu - cx) * z_m / focal
    y_m = -(vv - cy) * z_m / focal
    verts = np.stack([x_m, y_m, -z_m], axis=-1).reshape(-1, 3)

    # Center X/Z around median and ground lowest 5% near y=0 for intuitive orbit camera
    med_x = float(np.median(verts[:, 0]))
    med_z = float(np.median(verts[:, 2]))
    floor_y = float(np.percentile(verts[:, 1], 5))
    verts[:, 0] -= med_x
    verts[:, 1] -= floor_y
    verts[:, 2] -= med_z

    # Normalize scale so major span fits ~3.8m nicely inside our 3D viewer
    span = max(float(np.ptp(verts[:, 0])), float(np.ptp(verts[:, 1])), 1e-3)
    norm_scale = 3.2 / span
    verts *= norm_scale

    # UV coordinates matching glTF convention (v=1 at top of image, v=0 at bottom)
    u_coord = uu / max(gw - 1, 1)
    v_coord = 1.0 - (vv / max(gh - 1, 1))
    uvs = np.stack([u_coord, v_coord], axis=-1).reshape(-1, 2)

    # Build grid quad triangles (CCW front-facing toward +Z camera)
    idx_grid = np.arange(gh * gw, dtype=np.int32).reshape(gh, gw)
    tl = idx_grid[:-1, :-1].ravel()
    tr = idx_grid[:-1, 1:].ravel()
    bl = idx_grid[1:, :-1].ravel()
    br = idx_grid[1:, 1:].ravel()
    t1 = np.stack([tl, bl, tr], axis=-1)
    t2 = np.stack([tr, bl, br], axis=-1)
    faces_all = np.concatenate([t1, t2], axis=0)

    # Flying-pixel edge culling: drop triangles bridging steep depth discontinuities
    z_flat = z_m.ravel()
    zf = z_flat[faces_all]
    z_max_tri = np.max(zf, axis=1)
    z_min_tri = np.maximum(np.min(zf, axis=1), 1e-4)
    rel_jump = (z_max_tri - z_min_tri) / z_min_tri
    keep_mask = rel_jump <= depth_jump_ratio
    faces = faces_all[keep_mask]
    culled = int(len(faces_all) - len(faces))

    # Crisp resized RGB texture baked into PBR material (matte roughness=0.88 for faithful photo color)
    tex_scale = min(1.0, texture_max_dim / max(w0, h0))
    tex_im = rgb.resize(
        (max(16, int(w0 * tex_scale)), max(16, int(h0 * tex_scale))),
        Image.Resampling.LANCZOS,
    )
    material = trimesh.visual.material.PBRMaterial(
        name="RealScanSliceMat",
        baseColorTexture=tex_im,
        metallicFactor=0.0,
        roughnessFactor=0.92,
        doubleSided=True,
    )
    mesh = trimesh.Trimesh(
        vertices=verts,
        faces=faces,
        visual=trimesh.visual.TextureVisuals(uv=uvs, material=material),
        process=False,
    )

    output_glb.parent.mkdir(parents=True, exist_ok=True)
    glb_bytes = mesh.export(file_type="glb")
    output_glb.write_bytes(glb_bytes)

    return DepthMeshResult(
        glb_path=str(output_glb),
        vertices=int(len(mesh.vertices)),
        triangles=int(len(mesh.faces)),
        culled_flying_triangles=culled,
        size_bytes=len(glb_bytes),
    )


def render_depth_colormap(depth_map: np.ndarray, output_png: Path, higher_is_closer: bool = True) -> None:
    """Save a crisp architectural depth visualization PNG (deep slate -> steel blue -> teal -> warm amber -> ivory)."""
    d = np.asarray(depth_map, dtype=np.float32)
    if d.ndim == 3:
        d = d[:, :, 0]
    lo, hi = float(np.percentile(d, 2)), float(np.percentile(d, 98))
    norm = np.clip((d - lo) / max(hi - lo, 1e-6), 0.0, 1.0)
    if not higher_is_closer:
        norm = 1.0 - norm
    # Lift mid-tones so urban alleys & deep interiors remain clearly stratified
    norm = np.power(norm, 0.72)
    stops = np.array([0.0, 0.25, 0.55, 0.82, 1.0], dtype=np.float32)
    colors = np.array(
        [
            [17, 24, 39],     # #111827 far background
            [37, 99, 235],    # #2563eb mid-far architecture
            [20, 184, 166],   # #14b8a6 mid-plane
            [245, 158, 11],   # #f59e0b near subject
            [250, 250, 249],  # #fafaf9 foreground highlight
        ],
        dtype=np.float32,
    )
    r = np.interp(norm, stops, colors[:, 0]).astype(np.uint8)
    g = np.interp(norm, stops, colors[:, 1]).astype(np.uint8)
    b = np.interp(norm, stops, colors[:, 2]).astype(np.uint8)
    rgb = np.stack([r, g, b], axis=-1)
    im = Image.fromarray(rgb).filter(ImageFilter.SMOOTH)
    output_png.parent.mkdir(parents=True, exist_ok=True)
    im.save(output_png, optimize=True)
