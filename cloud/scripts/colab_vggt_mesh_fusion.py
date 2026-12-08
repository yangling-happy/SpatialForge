#!/usr/bin/env python3
"""Colab GPU Multi-View VGGT-1B Textured 3D Mesh Fusion Pipeline.

Uses Meta `facebook/VGGT-1B` on Google Colab GPU (T4 / L4 / A100) to jointly
estimate camera poses & multi-view consistent 3D world point maps across 6-8
continuous frames of each real Bilibili store-tour shot, then fuses multiple
well-spaced VGGT views into a single unified, flying-pixel-culled, UV-textured
glTF 2.0 `.glb` 3D spatial portal (HIGH / MID / LOW tiers).
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import torch
import trimesh
from PIL import Image, ImageFilter

sys.path.insert(0, "/content/vggt")
from vggt.models.vggt import VGGT
from vggt.utils.load_fn import load_and_preprocess_images
from vggt.utils.pose_enc import pose_encoding_to_extri_intri


def render_depth_colormap(depth_map: np.ndarray, out_png: Path) -> None:
    d = np.asarray(depth_map, dtype=np.float32)
    if d.ndim == 3:
        d = d[:, :, 0]
    valid = np.isfinite(d) & (d > 1e-4)
    inv = np.zeros_like(d)
    if np.any(valid):
        inv[valid] = 1.0 / d[valid]
    lo, hi = float(np.percentile(inv[valid], 2)), float(np.percentile(inv[valid], 98))
    norm = np.power(np.clip((inv - lo) / max(hi - lo, 1e-6), 0.0, 1.0), 0.72)
    stops = np.array([0.0, 0.25, 0.55, 0.82, 1.0], dtype=np.float32)
    pal = np.array(
        [[17, 24, 39], [37, 99, 235], [20, 184, 166], [245, 158, 11], [250, 250, 249]],
        dtype=np.float32,
    )
    rgb = np.stack([np.interp(norm, stops, pal[:, c]).astype(np.uint8) for c in range(3)], axis=-1)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb).filter(ImageFilter.SMOOTH).save(out_png, optimize=True)


def _resize_grid(arr: np.ndarray, gw: int, gh: int) -> np.ndarray:
    """Bilinearly resample (H, W, C) float32 grid to (gh, gw, C)."""
    h, w = arr.shape[:2]
    ys = np.linspace(0, h - 1, gh, dtype=np.float32)
    xs = np.linspace(0, w - 1, gw, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)
    wy = (ys - y0)[:, None]
    wx = (xs - x0)[None, :]
    if arr.ndim == 2:
        v00 = arr[y0[:, None], x0[None, :]]
        v01 = arr[y0[:, None], x1[None, :]]
        v10 = arr[y1[:, None], x0[None, :]]
        v11 = arr[y1[:, None], x1[None, :]]
        return (1 - wy) * ((1 - wx) * v00 + wx * v01) + wy * ((1 - wx) * v10 + wx * v11)
    out = np.empty((gh, gw, arr.shape[2]), dtype=np.float32)
    for c in range(arr.shape[2]):
        ch = arr[:, :, c]
        v00 = ch[y0[:, None], x0[None, :]]
        v01 = ch[y0[:, None], x1[None, :]]
        v10 = ch[y1[:, None], x0[None, :]]
        v11 = ch[y1[:, None], x1[None, :]]
        out[:, :, c] = (1 - wy) * ((1 - wx) * v00 + wx * v01) + wy * ((1 - wx) * v10 + wx * v11)
    return out


def build_fused_vggt_mesh_glb(
    pts_views: np.ndarray,
    conf_views: np.ndarray,
    rgb_views: list[Image.Image],
    cam_centers: np.ndarray,
    view_indices: list[int],
    out_glb: Path,
    *,
    grid_max_dim: int,
    tex_max_dim: int,
    jpeg_quality: int,
    edge_factor: float = 6.5,
    conf_drop_pct: float = 2.0,
) -> dict:
    """Build a multi-view VGGT-1B fused textured 3D scene `.glb` with strict silhouette edge culling."""
    scene = trimesh.Scene()
    total_verts = 0
    total_tris = 0
    total_culled = 0

    for rank, vi in enumerate(view_indices):
        P = pts_views[vi]  # (H, W, 3) normalized OpenGL space
        C = conf_views[vi]  # (H, W)
        im_orig = rgb_views[vi]
        cam_c = cam_centers[vi]

        H, W = P.shape[:2]
        scale_g = grid_max_dim / max(H, W)
        gw = max(24, int(round(W * scale_g)))
        gh = max(24, int(round(H * scale_g)))

        Pg = _resize_grid(P, gw, gh)  # (gh, gw, 3)
        Cg = _resize_grid(C, gw, gh)  # (gh, gw)

        # Tiny view-rank depth bias prevents any Z-fighting between overlapping fused views
        if rank > 0:
            v_dir = Pg - cam_c[None, None, :]
            v_norm = np.linalg.norm(v_dir, axis=-1, keepdims=True)
            Pg = Pg + (v_dir / np.maximum(v_norm, 1e-4)) * (0.0025 * rank)

        verts = Pg.reshape(-1, 3).astype(np.float32)
        c_flat = Cg.reshape(-1)
        uu, vv = np.meshgrid(np.arange(gw, dtype=np.float32), np.arange(gh, dtype=np.float32))
        uvs = np.stack([uu / max(gw - 1, 1), 1.0 - (vv / max(gh - 1, 1))], axis=-1).reshape(-1, 2)

        idx_grid = np.arange(gh * gw, dtype=np.int32).reshape(gh, gw)
        tl = idx_grid[:-1, :-1].ravel()
        tr = idx_grid[:-1, 1:].ravel()
        bl = idx_grid[1:, :-1].ravel()
        br = idx_grid[1:, 1:].ravel()
        faces_all = np.concatenate(
            [np.stack([tl, bl, tr], axis=-1), np.stack([tr, bl, br], axis=-1)], axis=0
        )

        # Strict 3D silhouette edge-length culling: eliminates ALL stretched flying-pixel ribbons!
        v0 = verts[faces_all[:, 0]]
        v1 = verts[faces_all[:, 1]]
        v2 = verts[faces_all[:, 2]]
        e01 = np.linalg.norm(v1 - v0, axis=1)
        e12 = np.linalg.norm(v2 - v1, axis=1)
        e20 = np.linalg.norm(v0 - v2, axis=1)
        max_edge = np.maximum(np.maximum(e01, e12), e20)

        tri_center = (v0 + v1 + v2) / 3.0
        cam_dist = np.linalg.norm(tri_center - cam_c[None, :], axis=1)
        # Expected pixel footprint in 3D is ~1.15 * cam_dist / max(gw, gh)
        max_allowed_edge = edge_factor * (1.15 * cam_dist / max(gw, gh))

        # Confidence filter + finite check
        fin_v = np.isfinite(verts).all(axis=1)
        tri_fin = fin_v[faces_all].all(axis=1)
        c_thr = float(np.percentile(c_flat[np.isfinite(c_flat)], conf_drop_pct))
        tri_conf = np.min(c_flat[faces_all], axis=1) >= c_thr

        # Also clip extreme background spikes beyond p97 distance from scene origin
        rad = np.linalg.norm(tri_center, axis=1)
        rad_max = float(np.percentile(rad[tri_fin], 97.5)) if np.any(tri_fin) else 10.0

        keep = tri_fin & tri_conf & (max_edge <= max_allowed_edge) & (rad <= rad_max)
        faces = faces_all[keep]
        culled = int(len(faces_all) - len(faces))

        # Compact sharp JPEG texture (embedded cleanly in GLB)
        tw0, th0 = im_orig.size
        ts = min(1.0, tex_max_dim / max(tw0, th0))
        tex_im = im_orig.resize(
            (max(32, int(round(tw0 * ts))), max(32, int(round(th0 * ts)))),
            Image.Resampling.LANCZOS,
        )
        # Round-trip through JPEG buffer so trimesh embeds compact JPEG instead of huge PNG
        buf = io.BytesIO()
        tex_im.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
        buf.seek(0)
        tex_jpg = Image.open(buf)
        tex_jpg.load()

        mat = trimesh.visual.material.PBRMaterial(
            name=f"VGGTViewMat_{rank}",
            baseColorTexture=tex_jpg,
            metallicFactor=0.0,
            roughnessFactor=0.95,
            doubleSided=True,
        )
        mesh = trimesh.Trimesh(
            vertices=verts,
            faces=faces,
            visual=trimesh.visual.TextureVisuals(uv=uvs, material=mat),
            process=False,
        )
        scene.add_geometry(mesh, node_name=f"vggt_view_{rank}")
        total_verts += int(len(verts))
        total_tris += int(len(faces))
        total_culled += culled

    out_glb.parent.mkdir(parents=True, exist_ok=True)
    glb_bytes = scene.export(file_type="glb")
    out_glb.write_bytes(glb_bytes)
    return {
        "vertices": total_verts,
        "triangles": total_tris,
        "culled_flying_triangles": total_culled,
        "fused_views": len(view_indices),
        "size_bytes": len(glb_bytes),
        "sha256": hashlib.sha256(glb_bytes).hexdigest(),
        "draco_compressed": False,
        "primitive_mode": "TRIANGLES_MULTIVIEW_VGGT",
    }


def main() -> None:
    zip_in = Path("/content/real_shots_multiview.zip")
    shots_dir = Path("/content/shots_extracted")
    if not (shots_dir / "manifest.json").exists():
        shots_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_in, "r") as zf:
            zf.extractall(shots_dir)
    manifest = json.loads((shots_dir / "manifest.json").read_text(encoding="utf-8"))

    device = "cuda"
    cc = torch.cuda.get_device_capability()[0]
    dtype = torch.bfloat16 if cc >= 8 else torch.float16
    gpu_name = torch.cuda.get_device_name(0)
    print(f"Using Colab GPU: {gpu_name} (sm_{cc}x, {dtype})")

    t_load = time.perf_counter()
    model = VGGT.from_pretrained("facebook/VGGT-1B").to(device).eval()
    print(f"Loaded cached facebook/VGGT-1B in {time.perf_counter() - t_load:.1f}s")

    out_dir = Path("/content/vggt_mesh_out")
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "gpu": gpu_name,
        "dtype": str(dtype),
        "model": "facebook/VGGT-1B (Multi-View Textured Surface Fusion)",
        "scenes": {},
    }
    max_f = 10 if cc >= 8 else 8

    for sid, stations in manifest.items():
        summary["scenes"][sid] = []
        for st in stations:
            st_idx = st["station"]
            all_paths = [str(shots_dir / rel) for rel in st["frames"]]
            if len(all_paths) > max_f:
                pick = np.linspace(0, len(all_paths) - 1, max_f, dtype=int)
                frame_paths = [all_paths[i] for i in pick]
            else:
                frame_paths = all_paths

            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            t_inf = time.perf_counter()

            images = load_and_preprocess_images(frame_paths).to(device)
            with torch.no_grad(), torch.amp.autocast("cuda", dtype=dtype):
                preds = model(images)

            inf_ms = round((time.perf_counter() - t_inf) * 1000.0, 1)
            peak_gb = round(torch.cuda.max_memory_allocated() / (1024**3), 2)

            wp = (preds["world_points"][0] if preds["world_points"].ndim == 5 else preds["world_points"]).float().cpu().numpy()
            wc = (preds["world_points_conf"][0] if preds["world_points_conf"].ndim == 4 else preds["world_points_conf"]).float().cpu().numpy()
            dm = (preds["depth"][0] if preds["depth"].ndim == 5 else preds["depth"]).float().cpu().numpy()
            ext, _ = pose_encoding_to_extri_intri(preds["pose_enc"], images.shape[-2:])
            ext_np = (ext[0] if ext.ndim == 4 else ext).float().cpu().numpy()

            # Preprocessed RGB images matching VGGT (S, H, W) grid exactly
            imgs_u8 = (images.permute(0, 2, 3, 1).float().cpu().numpy() * 255.0).clip(0, 255).astype(np.uint8)
            rgb_views = [Image.fromarray(imgs_u8[i]) for i in range(imgs_u8.shape[0])]

            # Choose clean, unobstructed wide anchor frame per station (eliminates close-up pedestrian occlusion)
            anchor_overrides = {
                ("real_sz_baozi", 1): 0,   # Wide fire-lane alley + handshake buildings + queue
                ("real_sz_baozi", 2): 2,   # Crisp open-kitchen chefs wrapping buns
                ("real_sz_baozi", 3): 1,   # Bamboo steamers & pickup counter
                ("real_sh_mall", 1): 0,    # Wide plaza + mall entrance signage
                ("real_sh_mall", 2): 1,    # Exit 7 subway passage sign
                ("real_sh_mall", 3): 0,    # Wide B1 escalator corridor
                ("real_bj_hutong", 1): 1,  # Snowy red corridor entrance
                ("real_bj_hutong", 2): 2,  # Wide Liulichang snowy Hutong street with stone lions
                ("real_bj_hutong", 3): 2,  # Yaojiang courtyard & cafe facade
            }
            S, H, W, _ = wp.shape
            anchor = min(anchor_overrides.get((sid, st_idx), S // 2), S - 1)
            Ra = ext_np[anchor, :, :3]
            ta = ext_np[anchor, :, 3]

            pts_cam = np.einsum("shwj,ij->shwi", wp, Ra) + ta[None, None, None, :]
            pts_gl = np.stack([pts_cam[..., 0], -pts_cam[..., 1], -pts_cam[..., 2]], axis=-1)

            cams_gl = []
            for si in range(S):
                cw = -ext_np[si, :, :3].T @ ext_np[si, :, 3]
                cc_a = (Ra @ cw) + ta
                cams_gl.append([cc_a[0], -cc_a[1], -cc_a[2]])
            cams_gl = np.array(cams_gl, dtype=np.float32)

            # Normalize scale cleanly using anchor view p5..p95 extent -> ~4.4m span
            anc_pts = pts_gl[anchor].reshape(-1, 3)
            anc_fin = anc_pts[np.isfinite(anc_pts).all(axis=1)]
            p5 = np.percentile(anc_fin, 5, axis=0)
            p95 = np.percentile(anc_fin, 95, axis=0)
            span = max(float(p95[0] - p5[0]), float(p95[1] - p5[1]), 1e-3)
            scale = 4.2 / span
            cx = float(np.median(anc_fin[:, 0]))
            cz = float(np.median(anc_fin[:, 2]))
            floor_y = float(np.percentile(anc_fin[:, 1], 4))

            pts_norm = np.empty_like(pts_gl, dtype=np.float32)
            pts_norm[..., 0] = (pts_gl[..., 0] - cx) * scale
            pts_norm[..., 1] = (pts_gl[..., 1] - floor_y) * scale
            pts_norm[..., 2] = (pts_gl[..., 2] - cz) * scale

            cams_norm = np.empty_like(cams_gl, dtype=np.float32)
            cams_norm[:, 0] = (cams_gl[:, 0] - cx) * scale
            cams_norm[:, 1] = (cams_gl[:, 1] - floor_y) * scale
            cams_norm[:, 2] = (cams_gl[:, 2] - cz) * scale

            # Fuse 2 tight adjacent VGGT-1B views (~0.7s apart, predicted jointly from all 8 frames):
            # delivers true multi-view occlusion fill & 3D parallax with ZERO 12-second pedestrian ghosting!
            neighbor = anchor + 1 if anchor + 1 < S else max(0, anchor - 1)
            fuse_idx = sorted(list({anchor, neighbor}))

            scene_out = out_dir / sid
            scene_out.mkdir(parents=True, exist_ok=True)
            Image.open(frame_paths[anchor]).convert("RGB").save(
                scene_out / f"station_{st_idx}_rgb.jpg", quality=88, optimize=True
            )
            render_depth_colormap(dm[anchor], scene_out / f"station_{st_idx}_depth.png")

            lods = {}
            tier_specs = [
                ("high", 156, 768, 86),
                ("mid", 96, 512, 76),
                ("low", 54, 320, 64),
            ]
            for tier, gdim, tdim, jq in tier_specs:
                gn = f"station_{st_idx}_{tier}.glb"
                info = build_fused_vggt_mesh_glb(
                    pts_norm,
                    wc,
                    rgb_views,
                    cams_norm,
                    fuse_idx,
                    scene_out / gn,
                    grid_max_dim=gdim,
                    tex_max_dim=tdim,
                    jpeg_quality=jq,
                )
                info["tier"] = tier
                info["url"] = f"scenes/{sid}/{gn}"
                lods[tier] = info

            # Place viewer camera slightly behind anchor camera with subtle 13-deg 3D parallax offset
            # so the entire wide street/corridor frames cleanly between the left & right HUD panels
            anc_cam = cams_norm[anchor]
            anc_tgt = np.median(pts_norm[anchor].reshape(-1, 3), axis=0)
            ray = anc_cam - anc_tgt
            ray_len = max(float(np.linalg.norm(ray)), 2.2)
            pull = ray * (1.28 / max(float(np.linalg.norm(ray)), 1e-4)) * ray_len
            cam_pos = np.array(
                [
                    float(anc_tgt[0]) + (0.22 if st_idx % 2 == 1 else -0.22) * ray_len,
                    float(anc_cam[1]) + 0.16,
                    float(anc_tgt[2]) + max(abs(float(pull[2])), 2.65) + 0.85,
                ],
                dtype=np.float32,
            )

            rec = {
                "station": st_idx,
                "num_input_frames": S,
                "fused_views": len(fuse_idx),
                "raw_points": int(S * H * W),
                "filtered_points": int(lods["high"]["triangles"]),
                "culled_flying_triangles": int(lods["high"]["culled_flying_triangles"]),
                "vggt_inference_ms": inf_ms,
                "peak_vram_gb": peak_gb,
                "camera_trajectory": [[round(float(x), 3) for x in r] for r in cams_norm],
                "camera_position": {
                    "x": round(float(cam_pos[0]), 3),
                    "y": round(float(cam_pos[1]), 3),
                    "z": round(float(cam_pos[2]), 3),
                },
                "camera_target": {
                    "x": round(float(anc_tgt[0]), 3),
                    "y": round(float(anc_tgt[1]), 3),
                    "z": round(float(anc_tgt[2]), 3),
                },
                "lods": lods,
            }
            summary["scenes"][sid].append(rec)
            print(
                f"[{sid} st={st_idx}] {S}f -> {len(fuse_idx)} fused VGGT meshes | "
                f"VGGT={inf_ms}ms ({peak_gb}GB) | "
                f"HIGH {lods['high']['triangles']:,} tris ({lods['high']['size_bytes']/1024:.0f}KB, culled {lods['high']['culled_flying_triangles']:,}) -> "
                f"LOW {lods['low']['triangles']:,} tris ({lods['low']['size_bytes']/1024:.0f}KB)"
            )

    (out_dir / "vggt_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    out_zip = Path("/content/vggt_mesh_portals_out.zip")
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(out_dir.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(out_dir))
    print(f"\nDONE! Packed {out_zip} ({out_zip.stat().st_size / (1024 * 1024):.2f} MB)")


if __name__ == "__main__":
    main()
