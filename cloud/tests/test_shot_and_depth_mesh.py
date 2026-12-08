"""Unit tests for discontinuous video shot-boundary detection and depth-to-3D GLB meshing."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from spatial_forge.depth_mesh_builder import build_textured_depth_glb, render_depth_colormap
from spatial_forge.video_ingest import detect_shot_boundaries


def _save_scene(path: Path, bg: tuple[int, int, int], accent: tuple[int, int, int], shift: int) -> None:
    im = Image.new("RGB", (240, 160), bg)
    draw = ImageDraw.Draw(im)
    draw.rectangle([20 + shift, 20, 110 + shift, 140], fill=accent, outline=(10, 10, 10), width=3)
    draw.line([(0, 80), (240, 80)], fill=(245, 245, 245), width=2)
    im.save(path, quality=92)


def test_detect_shot_boundaries_splits_discontinuous_ugc_clips(tmp_path: Path) -> None:
    frames: list[Path] = []
    # Shot 0: Warm alley (3 frames)
    for i in range(3):
        p = tmp_path / f"f_{i:02d}.jpg"
        _save_scene(p, (205, 170, 130), (40, 90, 50), i * 3)
        frames.append(p)
    # Shot 1: Cool underground mall (3 frames — hard cut!)
    for i in range(3, 6):
        p = tmp_path / f"f_{i:02d}.jpg"
        _save_scene(p, (28, 42, 72), (220, 230, 245), (i - 3) * 3)
        frames.append(p)
    # Shot 2: Bright stainless kitchen (3 frames — hard cut!)
    for i in range(6, 9):
        p = tmp_path / f"f_{i:02d}.jpg"
        _save_scene(p, (235, 235, 238), (160, 45, 45), (i - 6) * 3)
        frames.append(p)

    shots = detect_shot_boundaries(frames, cut_threshold=0.35, min_shot_frames=2)
    assert len(shots) == 3
    assert [(s.start_frame, s.end_frame) for s in shots] == [(0, 2), (3, 5), (6, 8)]
    assert all(Path(s.representative_frame).exists() for s in shots)


def test_depth_mesh_builder_culls_flying_pixels_and_exports_valid_glb(tmp_path: Path) -> None:
    rgb = Image.new("RGB", (320, 240), (190, 185, 175))
    draw = ImageDraw.Draw(rgb)
    draw.rectangle([90, 50, 230, 200], fill=(140, 60, 50))

    # Depth map with a sharp foreground object (0.95) in front of background wall (0.15)
    depth = np.full((240, 320), 0.15, dtype=np.float32)
    depth[50:200, 90:230] = 0.95

    out_glb = tmp_path / "slice.glb"
    res = build_textured_depth_glb(rgb, depth, out_glb, grid_max_dim=80, depth_jump_ratio=0.06)

    assert out_glb.exists()
    assert out_glb.read_bytes()[:4] == b"glTF"
    assert res.triangles > 500
    assert res.culled_flying_triangles > 40, "Expected flying-pixel triangles along sharp depth boundary to be culled"

    depth_png = tmp_path / "depth.png"
    render_depth_colormap(depth, depth_png)
    assert depth_png.exists() and depth_png.stat().st_size > 200
