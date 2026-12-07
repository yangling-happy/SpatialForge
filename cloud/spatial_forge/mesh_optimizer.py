"""Automated 3D Mesh Multi-LOD Optimizer & Geometric Fidelity Evaluator.

Produces High / Mid / Low .glb assets for adaptive multi-platform rendering:
- PC / Desktop: HIGH (full fidelity PBR mesh)
- Flagship Mobile (iOS / Android): MID (~35% triangles)
- Low-RAM Mobile / Cellular / Quick Preview: LOW (~12% triangles)

Computes exact SHA-256 checksums, triangle/vertex counts, byte reduction ratios,
and approximate Chamfer geometric error between HIGH and simplified LODs.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import trimesh

from .schemas import LodAsset, LodTier


@dataclass(frozen=True)
class LodSpec:
    tier: LodTier
    target_ratio: float
    min_faces: int
    voxel_bins: int  # Used by deterministic vertex-clustering fallback


LOD_SPECS: Dict[LodTier, LodSpec] = {
    LodTier.HIGH: LodSpec(LodTier.HIGH, target_ratio=1.00, min_faces=48, voxel_bins=0),
    LodTier.MID: LodSpec(LodTier.MID, target_ratio=0.35, min_faces=24, voxel_bins=14),
    LodTier.LOW: LodSpec(LodTier.LOW, target_ratio=0.12, min_faces=12, voxel_bins=6),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _simplify_trimesh(mesh: trimesh.Trimesh, spec: LodSpec) -> trimesh.Trimesh:
    """Simplify a single Trimesh via quadric decimation or vertex clustering."""
    if spec.tier == LodTier.HIGH or len(mesh.faces) <= spec.min_faces:
        return mesh.copy()

    target_faces = max(spec.min_faces, int(len(mesh.faces) * spec.target_ratio))

    # 1. Preferred: fast-simplification (true Quadric Error Metrics)
    try:
        import fast_simplification

        v_out, f_out = fast_simplification.simplify(
            np.asarray(mesh.vertices, dtype=np.float32),
            np.asarray(mesh.faces, dtype=np.int32),
            target_count=target_faces,
        )
        if len(f_out) >= 12:
            simplified = trimesh.Trimesh(vertices=v_out, faces=f_out, process=True)
            _transfer_material(mesh, simplified)
            return simplified
    except Exception:
        pass

    # 2. Secondary: trimesh built-in quadric decimation (if open3d/fast_simplification hooked)
    try:
        simplified = mesh.simplify_quadric_decimation(face_count=target_faces)
        if isinstance(simplified, trimesh.Trimesh) and len(simplified.faces) >= 12:
            _transfer_material(mesh, simplified)
            return simplified
    except Exception:
        pass

    # 3. Deterministic pure-NumPy adaptive Rossignac-Borrel Vertex Clustering fallback
    return _adaptive_vertex_cluster_decimate(
        mesh, target_faces=target_faces, min_faces=spec.min_faces
    )


def _transfer_material(src: trimesh.Trimesh, dst: trimesh.Trimesh) -> None:
    """Preserve PBR material properties across decimation."""
    try:
        if hasattr(src.visual, "material") and src.visual.material is not None:
            dst.visual = trimesh.visual.TextureVisuals(material=src.visual.material.copy())
        elif hasattr(src.visual, "face_colors") and len(src.visual.face_colors) > 0:
            avg_rgba = np.mean(src.visual.face_colors, axis=0).astype(np.uint8)
            dst.visual.face_colors = np.tile(avg_rgba, (len(dst.faces), 1))
    except Exception:
        pass


def _adaptive_vertex_cluster_decimate(
    mesh: trimesh.Trimesh, target_faces: int, min_faces: int
) -> trimesh.Trimesh:
    """Binary-search spatial voxel resolution to reliably hit target face budget."""
    lo, hi = 3, 48
    best = mesh.copy()
    best_diff = abs(len(mesh.faces) - target_faces)

    for _ in range(7):
        mid = (lo + hi) // 2
        cand = _vertex_cluster_decimate(mesh, bins=mid)
        fcount = len(cand.faces)
        if fcount >= min_faces:
            diff = abs(fcount - target_faces)
            if diff < best_diff:
                best = cand
                best_diff = diff
        if fcount > target_faces:
            hi = mid - 1
        else:
            lo = mid + 1
        if lo > hi:
            break
    return best


def _vertex_cluster_decimate(mesh: trimesh.Trimesh, bins: int) -> trimesh.Trimesh:
    """Fast, guaranteed Rossignac-Borrel spatial grid vertex clustering."""
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int64)
    if len(verts) == 0 or len(faces) == 0 or bins <= 2:
        return mesh.copy()

    vmin = verts.min(axis=0)
    vmax = verts.max(axis=0)
    extent = np.maximum(vmax - vmin, 1e-6)
    normalized = (verts - vmin) / extent
    grid = np.floor(normalized * (bins - 1)).astype(np.int64)

    # Hash 3D cell coords -> unique representative vertex index
    keys = grid[:, 0] * (bins * bins) + grid[:, 1] * bins + grid[:, 2]
    unique_keys, inverse = np.unique(keys, return_inverse=True)

    # Average vertex coordinates within each spatial cell
    new_verts = np.zeros((len(unique_keys), 3), dtype=np.float64)
    counts = np.bincount(inverse, minlength=len(unique_keys)).astype(np.float64)
    for axis in range(3):
        new_verts[:, axis] = (
            np.bincount(inverse, weights=verts[:, axis], minlength=len(unique_keys))
            / np.maximum(counts, 1.0)
        )

    remapped_faces = inverse[faces]
    # Drop degenerate triangles where two or more vertices collapsed to the same cell
    valid_mask = (
        (remapped_faces[:, 0] != remapped_faces[:, 1])
        & (remapped_faces[:, 1] != remapped_faces[:, 2])
        & (remapped_faces[:, 0] != remapped_faces[:, 2])
    )
    new_faces = remapped_faces[valid_mask]
    if len(new_faces) < 12:
        return mesh.copy()

    # Deduplicate identical triangle sets
    sorted_tri = np.sort(new_faces, axis=1)
    _, unique_tri_idx = np.unique(sorted_tri, axis=0, return_index=True)
    new_faces = new_faces[np.sort(unique_tri_idx)]

    simplified = trimesh.Trimesh(vertices=new_verts, faces=new_faces, process=True)
    _transfer_material(mesh, simplified)
    return simplified


def _scene_geometry_stats(scene_or_mesh: trimesh.Scene | trimesh.Trimesh) -> Tuple[int, int]:
    if isinstance(scene_or_mesh, trimesh.Trimesh):
        return int(len(scene_or_mesh.vertices)), int(len(scene_or_mesh.faces))
    total_v = 0
    total_f = 0
    for geom in scene_or_mesh.geometry.values():
        if isinstance(geom, trimesh.Trimesh):
            total_v += len(geom.vertices)
            total_f += len(geom.faces)
    return int(total_v), int(total_f)


def compute_chamfer_error_mm(
    ref_scene: trimesh.Scene | trimesh.Trimesh,
    cand_scene: trimesh.Scene | trimesh.Trimesh,
    num_samples: int = 512,
    seed: int = 42,
) -> float:
    """Compute symmetric surface Chamfer distance (in millimeters) between two meshes."""
    rng = np.random.default_rng(seed)

    def sample_pts(obj: trimesh.Scene | trimesh.Trimesh) -> np.ndarray:
        if isinstance(obj, trimesh.Scene):
            meshes = [g for g in obj.geometry.values() if isinstance(g, trimesh.Trimesh) and len(g.faces) > 0]
            if not meshes:
                return np.zeros((1, 3))
            combined = trimesh.util.concatenate(meshes)
        else:
            combined = obj
        pts, _ = trimesh.sample.sample_surface(combined, num_samples, seed=int(rng.integers(1, 10000)))
        return np.asarray(pts, dtype=np.float32)

    p1 = sample_pts(ref_scene)
    p2 = sample_pts(cand_scene)
    # Pairwise squared Euclidean distance matrix
    diff = p1[:, None, :] - p2[None, :, :]
    dists = np.sqrt(np.maximum(np.sum(diff * diff, axis=-1), 0.0))
    d12 = float(np.mean(np.min(dists, axis=1)))
    d21 = float(np.mean(np.min(dists, axis=0)))
    return round(0.5 * (d12 + d21) * 1000.0, 2)


def _try_draco_compress(glb_path: Path) -> bool:
    """Apply glTF-Transform Draco compression if CLI is installed."""
    cli = shutil.which("gltf-transform")
    if not cli:
        return False
    tmp_out = glb_path.with_suffix(".draco.glb")
    try:
        res = subprocess.run(
            [cli, "draco", str(glb_path), str(tmp_out), "--method", "edgebreaker"],
            capture_output=True,
            timeout=30,
            check=False,
        )
        if res.returncode == 0 and tmp_out.exists() and tmp_out.stat().st_size > 0:
            tmp_out.replace(glb_path)
            return True
    except Exception:
        pass
    finally:
        if tmp_out.exists():
            tmp_out.unlink(missing_ok=True)
    return False


def generate_lod_pyramid(
    source_scene: trimesh.Scene | trimesh.Trimesh,
    output_dir: Path,
    object_id: str,
    url_prefix: str,
    enable_draco: bool = True,
) -> Tuple[Dict[LodTier, LodAsset], Dict[str, float]]:
    """Export High / Mid / Low .glb files and return LodAssets + geometric fidelity metrics."""
    output_dir.mkdir(parents=True, exist_ok=True)
    lods: Dict[LodTier, LodAsset] = {}
    exported_scenes: Dict[LodTier, trimesh.Scene] = {}

    for tier, spec in LOD_SPECS.items():
        if isinstance(source_scene, trimesh.Scene):
            lod_scene = trimesh.Scene()
            for name, geom in source_scene.geometry.items():
                if isinstance(geom, trimesh.Trimesh):
                    lod_scene.add_geometry(
                        _simplify_trimesh(geom, spec), node_name=name, geom_name=name
                    )
        else:
            lod_scene = trimesh.Scene()
            lod_scene.add_geometry(_simplify_trimesh(source_scene, spec), node_name=object_id)

        out_file = output_dir / f"{object_id}_{tier.value}.glb"
        glb_bytes = lod_scene.export(file_type="glb")
        out_file.write_bytes(glb_bytes)

        draco_applied = False
        if enable_draco and tier != LodTier.HIGH:
            draco_applied = _try_draco_compress(out_file)

        verts, tris = _scene_geometry_stats(lod_scene)
        lods[tier] = LodAsset(
            tier=tier,
            url=f"{url_prefix.rstrip('/')}/{out_file.name}",
            triangles=tris,
            vertices=verts,
            size_bytes=out_file.stat().st_size,
            sha256=sha256_file(out_file),
            draco_compressed=draco_applied,
        )
        exported_scenes[tier] = lod_scene

    fidelity = {
        "mid_chamfer_error_mm": compute_chamfer_error_mm(
            exported_scenes[LodTier.HIGH], exported_scenes[LodTier.MID]
        ),
        "low_chamfer_error_mm": compute_chamfer_error_mm(
            exported_scenes[LodTier.HIGH], exported_scenes[LodTier.LOW]
        ),
    }
    return lods, fidelity
