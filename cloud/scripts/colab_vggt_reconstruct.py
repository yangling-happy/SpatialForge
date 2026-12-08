#!/usr/bin/env python3
"""Colab GPU Multi-View 3D Reconstruction Pipeline (Meta VGGT-1B).

Runs on Google Colab Pro+ GPU (T4 / L4 / A100) to reconstruct discontinuous
Bilibili/UGC store-tour videos (pre-split into continuous multi-frame shots)
into true multi-view aligned 3D Point-Splat `.glb` spatial portals (3 LOD tiers)
plus reconstructed multi-view camera trajectories and architectural depth maps.
"""

from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def ensure_deps() -> None:
    """Install VGGT-1B dependencies cleanly on Colab GPU."""
    vggt_dir = Path("/content/vggt")
    if not vggt_dir.exists():
        subprocess.run(
            ["git", "clone", "--depth", "1", "https://github.com/facebookresearch/vggt.git", str(vggt_dir)],
            check=True,
        )
    if str(vggt_dir) not in sys.path:
        sys.path.insert(0, str(vggt_dir))
    # Install lightweight runtime deps if missing
    try:
        import huggingface_hub  # noqa: F401
        import timm  # noqa: F401
    except ImportError:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "huggingface_hub", "timm", "einops", "safetensors"],
            check=True,
        )


def write_point_splat_glb(points: np.ndarray, colors_u8: np.ndarray, out_path: Path) -> dict:
    """Write a compact, 100% spec-compliant glTF 2.0 `.glb` POINTS asset (15 B/pt).

    Uses FLOAT32 POSITION + UNSIGNED_BYTE normalized COLOR_0 (stride 3 -> padded to 4)
    so Three.js GLTFLoader decodes instantaneously with zero decompression stalls.
    """
    pts = np.ascontiguousarray(points, dtype=np.float32)
    n = int(pts.shape[0])
    assert n > 0, "Cannot write empty point cloud GLB"

    # Pad RGB to RGBA (4-byte aligned for glTF spec compliance)
    rgb = np.ascontiguousarray(colors_u8, dtype=np.uint8)
    rgba = np.empty((n, 4), dtype=np.uint8)
    rgba[:, :3] = rgb[:, :3]
    rgba[:, 3] = 255

    pos_bytes = pts.tobytes()
    col_bytes = rgba.tobytes()
    pos_offset = 0
    col_offset = len(pos_bytes)
    bin_blob = pos_bytes + col_bytes
    while len(bin_blob) % 4 != 0:
        bin_blob += b"\x00"

    p_min = pts.min(axis=0).astype(float).tolist()
    p_max = pts.max(axis=0).astype(float).tolist()

    gltf = {
        "asset": {"version": "2.0", "generator": "SpatialForge-VGGT1B-Colab"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "vggt_multiview_splats", "mesh": 0}],
        "materials": [
            {
                "name": "RealWorldSurfelMat",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 1.0,
                },
            }
        ],
        "meshes": [
            {
                "name": "vggt_points",
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "COLOR_0": 1},
                        "mode": 0,  # POINTS
                        "material": 0,
                    }
                ],
            }
        ],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": pos_offset, "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": col_offset, "byteLength": len(col_bytes), "target": 34962},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,  # FLOAT
                "count": n,
                "type": "VEC3",
                "min": p_min,
                "max": p_max,
            },
            {
                "bufferView": 1,
                "componentType": 5121,  # UNSIGNED_BYTE
                "normalized": True,
                "count": n,
                "type": "VEC4",
            },
        ],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    chunk0 = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
    chunk1 = struct.pack("<II", len(bin_blob), 0x004E4942) + bin_blob
    glb_data = header + chunk0 + chunk1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(glb_data)
    return {
        "vertices": n,
        "triangles": n,  # Surfel count mapped to telemetry field for unified LOD schema
        "size_bytes": len(glb_data),
        "sha256": hashlib.sha256(glb_data).hexdigest(),
        "draco_compressed": False,
        "primitive_mode": "POINTS",
    }


def voxel_downsample_colored(
    points: np.ndarray, colors: np.ndarray, target_count: int
) -> tuple[np.ndarray, np.ndarray]:
    """Fast pure-NumPy spatially uniform voxel downsampling with averaged RGB."""
    n = len(points)
    if n <= target_count:
        return points, colors

    # Estimate voxel size from 3D bounding extent & target density
    lo = np.percentile(points, 2, axis=0)
    hi = np.percentile(points, 98, axis=0)
    span = np.maximum(hi - lo, 1e-3)
    # Surface area proxy -> 2D manifold in 3D space scales as (span / voxel)^2 ~ target_count
    area_proxy = float(span[0] * span[1] + span[1] * span[2] + span[0] * span[2])
    voxel = max(float(np.sqrt(area_proxy / max(target_count * 1.45, 1.0))), 1e-4)

    for _ in range(3):
        keys = np.floor((points - lo) / voxel).astype(np.int64)
        # Hash 3D integer keys into unique 1D keys
        k_min = keys.min(axis=0)
        k_shift = keys - k_min
        stride_y = int(k_shift[:, 2].max()) + 2
        stride_x = (int(k_shift[:, 1].max()) + 2) * stride_y
        flat_key = k_shift[:, 0] * stride_x + k_shift[:, 1] * stride_y + k_shift[:, 2]
        uniq, inv, counts = np.unique(flat_key, return_inverse=True, return_counts=True)
        if len(uniq) <= target_count * 1.15 and len(uniq) >= target_count * 0.65:
            break
        ratio = float(len(uniq)) / max(target_count, 1)
        voxel *= float(np.sqrt(ratio))

    # Average positions & colors per voxel
    out_pts = np.zeros((len(uniq), 3), dtype=np.float32)
    out_col = np.zeros((len(uniq), 3), dtype=np.float32)
    for c in range(3):
        out_pts[:, c] = np.bincount(inv, weights=points[:, c]) / counts
        out_col[:, c] = np.bincount(inv, weights=colors[:, c].astype(np.float32)) / counts

    # If still slightly above target_count, stride-subsample deterministically
    if len(out_pts) > target_count:
        idx = np.linspace(0, len(out_pts) - 1, target_count, dtype=np.int64)
        out_pts = out_pts[idx]
        out_col = out_col[idx]

    return out_pts, np.clip(np.round(out_col), 0, 255).astype(np.uint8)


def render_depth_colormap(depth_map: np.ndarray, out_png: Path) -> None:
    """Render architectural multi-view depth map (slate -> blue -> teal -> amber -> ivory)."""
    d = np.asarray(depth_map, dtype=np.float32)
    if d.ndim == 3:
        d = d[:, :, 0]
    # VGGT depth_map is metric/relative Z (smaller = closer) -> invert for near-bright colormap
    valid = np.isfinite(d) & (d > 1e-4)
    if not np.any(valid):
        inv = np.zeros_like(d)
    else:
        inv = np.zeros_like(d)
        inv[valid] = 1.0 / d[valid]
    lo, hi = float(np.percentile(inv[valid], 2)), float(np.percentile(inv[valid], 98))
    norm = np.clip((inv - lo) / max(hi - lo, 1e-6), 0.0, 1.0)
    norm = np.power(norm, 0.72)

    stops = np.array([0.0, 0.25, 0.55, 0.82, 1.0], dtype=np.float32)
    palette = np.array(
        [
            [17, 24, 39],
            [37, 99, 235],
            [20, 184, 166],
            [245, 158, 11],
            [250, 250, 249],
        ],
        dtype=np.float32,
    )
    r = np.interp(norm, stops, palette[:, 0]).astype(np.uint8)
    g = np.interp(norm, stops, palette[:, 1]).astype(np.uint8)
    b = np.interp(norm, stops, palette[:, 2]).astype(np.uint8)
    im = Image.fromarray(np.stack([r, g, b], axis=-1)).filter(ImageFilter.SMOOTH)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_png, optimize=True)


def main() -> None:
    ensure_deps()
    import torch
    from vggt.models.vggt import VGGT
    from vggt.utils.load_fn import load_and_preprocess_images
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri

    zip_in = Path("/content/real_shots_multiview.zip")
    assert zip_in.exists(), f"Missing {zip_in} — please upload real_shots_multiview.zip to /content/"

    shots_dir = Path("/content/shots_extracted")
    out_dir = Path("/content/vggt_out")
    shots_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_in, "r") as zf:
        zf.extractall(shots_dir)

    manifest = json.loads((shots_dir / "manifest.json").read_text(encoding="utf-8"))

    assert torch.cuda.is_available(), "CUDA GPU is required on Colab!"
    device = "cuda"
    cc_major = torch.cuda.get_device_capability()[0]
    dtype = torch.bfloat16 if cc_major >= 8 else torch.float16
    gpu_name = torch.cuda.get_device_name(0)
    print(f"Using Colab GPU: {gpu_name} (sm_{cc_major}x, dtype={dtype})")

    t0 = time.perf_counter()
    model = VGGT.from_pretrained("facebook/VGGT-1B").to(device)
    model.eval()
    print(f"Loaded facebook/VGGT-1B in {time.perf_counter() - t0:.1f}s")

    summary = {
        "gpu": gpu_name,
        "dtype": str(dtype),
        "model": "facebook/VGGT-1B",
        "scenes": {},
    }

    # On T4 (15GB), 8 multi-view frames per shot runs cleanly in ~6.5GB VRAM
    max_frames_per_shot = 10 if cc_major >= 8 else 8

    for sid, stations in manifest.items():
        summary["scenes"][sid] = []
        for st in stations:
            st_idx = st["station"]
            all_paths = [str(shots_dir / rel) for rel in st["frames"]]
            if len(all_paths) > max_frames_per_shot:
                pick = np.linspace(0, len(all_paths) - 1, max_frames_per_shot, dtype=int)
                frame_paths = [all_paths[i] for i in pick]
            else:
                frame_paths = all_paths

            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            t_inf = time.perf_counter()

            images = load_and_preprocess_images(frame_paths).to(device)  # (S, 3, H, W)
            with torch.no_grad(), torch.amp.autocast("cuda", dtype=dtype):
                preds = model(images)

            inf_ms = round((time.perf_counter() - t_inf) * 1000.0, 1)
            peak_gb = round(torch.cuda.max_memory_allocated() / (1024**3), 2)

            # Extract multi-view consistent world points, confidences & exact camera extrinsics
            wp_t = preds["world_points"]
            wc_t = preds["world_points_conf"]
            dm_t = preds["depth"]
            world_pts = (wp_t[0] if wp_t.ndim == 5 else wp_t).float().cpu().numpy()
            world_conf = (wc_t[0] if wc_t.ndim == 4 else wc_t).float().cpu().numpy()
            depth_map = (dm_t[0] if dm_t.ndim == 5 else dm_t).float().cpu().numpy()
            extrinsic, intrinsic = pose_encoding_to_extri_intri(
                preds["pose_enc"], images.shape[-2:]
            )
            ext_np = (extrinsic[0] if extrinsic.ndim == 4 else extrinsic).float().cpu().numpy()

            # Extract RGB colors aligned to preprocessed (S, H, W, 3) tensor
            imgs_np = (images.permute(0, 2, 3, 1).float().cpu().numpy() * 255.0).clip(0, 255).astype(np.uint8)

            # Align entire multi-view 3D scene to frame-0 upright OpenGL coordinates (+X right, +Y up, -Z forward)
            # Frame 0 camera pose: X_cam0 = R0 @ X_world + t0
            R0 = ext_np[0, :, :3]
            t0_vec = ext_np[0, :, 3]

            S, H, W, _ = world_pts.shape
            pts_flat = world_pts.reshape(-1, 3)
            col_flat = imgs_np.reshape(-1, 3)
            conf_flat = world_conf.reshape(-1)

            # Confidence filtering: keep top 68% highest-confidence multi-view points
            finite_mask = np.isfinite(pts_flat).all(axis=1) & np.isfinite(conf_flat)
            conf_thresh = float(np.percentile(conf_flat[finite_mask], 32))
            keep = finite_mask & (conf_flat >= conf_thresh)
            pts_f = pts_flat[keep]
            col_f = col_flat[keep]

            # Transform into frame-0 camera space then flip OpenCV (+Y down, +Z fwd) -> OpenGL (+Y up, -Z fwd)
            pts_cam0 = (pts_f @ R0.T) + t0_vec[None, :]
            pts_gl = np.stack([pts_cam0[:, 0], -pts_cam0[:, 1], -pts_cam0[:, 2]], axis=-1)

            # Remove extreme far/sky outlier points (beyond p96 radius from median)
            med = np.median(pts_gl, axis=0)
            dist = np.linalg.norm(pts_gl - med[None, :], axis=1)
            rad_max = float(np.percentile(dist, 96.5))
            inlier = dist <= rad_max
            pts_gl = pts_gl[inlier]
            col_f = col_f[inlier]

            # Recompute camera centers in OpenGL frame-0 space for trajectory visualization
            cam_centers_gl = []
            for s_i in range(S):
                Rs = ext_np[s_i, :, :3]
                ts = ext_np[s_i, :, 3]
                c_world = -Rs.T @ ts
                c_cam0 = (R0 @ c_world) + t0_vec
                c_gl = np.array([c_cam0[0], -c_cam0[1], -c_cam0[2]], dtype=np.float32)
                cam_centers_gl.append(c_gl)
            cam_centers_gl = np.stack(cam_centers_gl, axis=0)

            # Normalize scale so primary spatial span is ~4.8m, grounded near y=0, centered in X/Z
            p5 = np.percentile(pts_gl, 5, axis=0)
            p95 = np.percentile(pts_gl, 95, axis=0)
            span = max(float(p95[0] - p5[0]), float(p95[1] - p5[1]), float(p95[2] - p5[2]), 1e-3)
            scale = 4.8 / span
            cx = float(np.median(pts_gl[:, 0]))
            cz = float(np.median(pts_gl[:, 2]))
            floor_y = float(np.percentile(pts_gl[:, 1], 4))

            pts_norm = np.empty_like(pts_gl)
            pts_norm[:, 0] = (pts_gl[:, 0] - cx) * scale
            pts_norm[:, 1] = (pts_gl[:, 1] - floor_y) * scale
            pts_norm[:, 2] = (pts_gl[:, 2] - cz) * scale

            cams_norm = np.empty_like(cam_centers_gl)
            cams_norm[:, 0] = (cam_centers_gl[:, 0] - cx) * scale
            cams_norm[:, 1] = (cam_centers_gl[:, 1] - floor_y) * scale
            cams_norm[:, 2] = (cam_centers_gl[:, 2] - cz) * scale

            scene_out = out_dir / sid
            scene_out.mkdir(parents=True, exist_ok=True)

            # Save representative clean frame & VGGT multi-view depth visualization
            rep_idx = S // 2
            Image.open(frame_paths[rep_idx]).convert("RGB").save(
                scene_out / f"station_{st_idx}_rgb.jpg", quality=88, optimize=True
            )
            render_depth_colormap(depth_map[rep_idx], scene_out / f"station_{st_idx}_depth.png")

            # Export 3-tier multi-view 3D Point-Splat `.glb` pyramid
            lods = {}
            for tier, tgt_pts in [("high", 160_000), ("mid", 65_000), ("low", 25_000)]:
                vp, vc = voxel_downsample_colored(pts_norm, col_f, tgt_pts)
                glb_name = f"station_{st_idx}_{tier}.glb"
                info = write_point_splat_glb(vp, vc, scene_out / glb_name)
                info["tier"] = tier
                info["url"] = f"scenes/{sid}/{glb_name}"
                lods[tier] = info

            cam0 = cams_norm[0].tolist()
            center_pt = np.median(pts_norm, axis=0).tolist()
            rec = {
                "station": st_idx,
                "num_input_frames": S,
                "raw_points": int(len(pts_flat)),
                "filtered_points": int(len(pts_norm)),
                "vggt_inference_ms": inf_ms,
                "peak_vram_gb": peak_gb,
                "camera_trajectory": [[round(float(x), 3) for x in row] for row in cams_norm],
                "camera_position": {
                    "x": round(float(cam0[0]) + 0.35, 3),
                    "y": round(float(max(cam0[1], 0.9)), 3),
                    "z": round(float(cam0[2]) + 0.65, 3),
                },
                "camera_target": {
                    "x": round(float(center_pt[0]), 3),
                    "y": round(float(center_pt[1]), 3),
                    "z": round(float(center_pt[2]), 3),
                },
                "lods": lods,
            }
            summary["scenes"][sid].append(rec)
            print(
                f"[{sid} st={st_idx}] frames={S} | VGGT-1B={inf_ms}ms ({peak_gb}GB) | "
                f"raw={len(pts_flat):,} -> clean={len(pts_norm):,} -> "
                f"HIGH {lods['high']['vertices']:,} pts ({lods['high']['size_bytes']/1024:.0f}KB) / "
                f"LOW {lods['low']['vertices']:,} pts ({lods['low']['size_bytes']/1024:.0f}KB)"
            )

    (out_dir / "vggt_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    out_zip = Path("/content/vggt_real_portals_out.zip")
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(out_dir.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(out_dir))

    print(f"\nDONE! Packed {out_zip} ({out_zip.stat().st_size / (1024 * 1024):.2f} MB)")
    if os.environ.get("UPLOAD_EPHEMERAL_OUT") == "1":
        up = subprocess.run(
            [
                "curl",
                "-sS",
                "-F",
                "reqtype=fileupload",
                "-F",
                "time=1h",
                "-F",
                f"fileToUpload=@{out_zip}",
                "https://litterbox.catbox.moe/resources/internals/api.php",
            ],
            capture_output=True,
            text=True,
        )
        print("RESULT_DOWNLOAD_URL=" + up.stdout.strip())


if __name__ == "__main__":
    main()
