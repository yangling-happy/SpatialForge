#!/usr/bin/env python3
"""Import Colab GPU VGGT-1B multi-view 3D reconstruction outputs into docs/scenes/ and benchmarks/.

Zero local model inference — strictly unpacks the `.glb` point-splat pyramids,
multi-view depth visualizations, and exact Colab GPU telemetry produced by
`colab_vggt_reconstruct.py`.
"""

from __future__ import annotations

import json
import shutil
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = REPO_ROOT / "docs"
SCENES_DIR = DOCS_DIR / "scenes"
BENCH_JSON = REPO_ROOT / "benchmarks" / "real_video_cases.json"


def import_vggt_zip(zip_path: Path) -> None:
    assert zip_path.exists(), f"Missing Colab output zip: {zip_path}"
    tmp_dir = REPO_ROOT / "real_video_test" / "colab_vggt_import"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(tmp_dir)

    summary = json.loads((tmp_dir / "vggt_summary.json").read_text(encoding="utf-8"))
    gpu_name = summary.get("gpu", "Colab GPU")
    model_name = summary.get("model", "facebook/VGGT-1B")
    print(f"Importing Colab {gpu_name} ({model_name}) multi-view 3D reconstructions...")

    bench_summary = {}

    for sid, stations in summary["scenes"].items():
        scene_dir = SCENES_DIR / sid
        manifest_path = scene_dir / "scene.json"
        assert manifest_path.exists(), f"Missing base scene manifest: {manifest_path}"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        # Copy all newly reconstructed multi-view GLBs, RGB frames, and VGGT depth PNGs
        src_scene_dir = tmp_dir / sid
        for f in sorted(src_scene_dir.iterdir()):
            if f.is_file():
                shutil.copy2(f, scene_dir / f.name)

        hi_pts = mi_pts = lo_pts = 0
        hi_bytes = mi_bytes = lo_bytes = 0

        st_by_idx = {int(s["station"]): s for s in stations}
        for portal in manifest.get("portals", []):
            idx = int(portal["step_index"])
            rec = st_by_idx[idx]
            lods = rec["lods"]
            portal["num_input_frames"] = rec["num_input_frames"]
            portal["fused_views"] = rec.get("fused_views", 3)
            portal["culled_flying_triangles"] = rec.get("culled_flying_triangles", 0)
            portal["raw_points"] = rec["raw_points"]
            portal["filtered_points"] = rec["filtered_points"]
            portal["depth_inference_ms"] = rec["vggt_inference_ms"]
            portal["peak_vram_gb"] = rec["peak_vram_gb"]
            portal["camera_trajectory"] = rec["camera_trajectory"]
            portal["camera_position"] = rec["camera_position"]
            portal["camera_target"] = rec["camera_target"]
            portal["source_frame_url"] = f"scenes/{sid}/station_{idx}_rgb.jpg"
            portal["depth_map_url"] = f"scenes/{sid}/station_{idx}_depth.png"
            portal["lods"] = lods

            hi_pts += lods["high"]["triangles"]
            mi_pts += lods["mid"]["triangles"]
            lo_pts += lods["low"]["triangles"]
            hi_bytes += lods["high"]["size_bytes"]
            mi_bytes += lods["mid"]["size_bytes"]
            lo_bytes += lods["low"]["size_bytes"]

        manifest["benchmark"] = {
            **manifest.get("benchmark", {}),
            "gpu": gpu_name,
            "reconstruction_model": model_name,
            "dtype": summary.get("dtype", "torch.float16"),
            "high_triangles": hi_pts,
            "mid_triangles": mi_pts,
            "low_triangles": lo_pts,
            "high_bytes": hi_bytes,
            "mid_bytes": mi_bytes,
            "low_bytes": lo_bytes,
            "mid_bandwidth_savings_pct": round((1 - mi_bytes / max(hi_bytes, 1)) * 100, 1),
            "low_bandwidth_savings_pct": round((1 - lo_bytes / max(hi_bytes, 1)) * 100, 1),
        }

        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        bench_summary[sid] = {
            "source_bvid": manifest.get("source_bvid", ""),
            "upload_date": manifest.get("upload_date", ""),
            "gpu": gpu_name,
            "reconstruction_model": model_name,
            "portals_reconstructed": len(manifest.get("portals", [])),
            "high_surfels_total": hi_pts,
            "low_surfels_total": lo_pts,
            "high_kb_total": round(hi_bytes / 1024, 1),
            "low_kb_total": round(lo_bytes / 1024, 1),
            "avg_vggt_ms": round(
                sum(s["vggt_inference_ms"] for s in stations) / max(len(stations), 1), 1
            ),
            "max_vram_gb": max(s["peak_vram_gb"] for s in stations),
        }
        print(
            f"  [{sid}] updated 3 multi-view VGGT-1B portals | "
            f"HIGH {hi_pts:,} surfels ({hi_bytes/1024:.0f}KB) -> "
            f"LOW {lo_pts:,} surfels ({lo_bytes/1024:.0f}KB) | "
            f"avg {bench_summary[sid]['avg_vggt_ms']}ms on {gpu_name}"
        )

    # Update benchmarks/real_video_cases.json
    if BENCH_JSON.exists():
        bench = json.loads(BENCH_JSON.read_text(encoding="utf-8"))
        bench["real_3d_portal_reconstruction"] = {
            "device": f"Google Colab Pro+ ({gpu_name})",
            "depth_model": model_name,
            "reconstruction_pipeline": "Shot Boundary Detection -> OpenCV Privacy Blur -> Meta VGGT-1B Multi-View 3D Fusion -> 3-Tier Voxel Surfel-Splat GLB",
            "stores": bench_summary,
        }
        BENCH_JSON.write_text(json.dumps(bench, indent=2, ensure_ascii=False), encoding="utf-8")

    # Update catalog.json description
    catalog_path = SCENES_DIR / "catalog.json"
    if catalog_path.exists():
        cat = json.loads(catalog_path.read_text(encoding="utf-8"))
        for entry in cat.get("scenes", []):
            sid = entry.get("scene_id")
            if sid in bench_summary:
                entry["high_triangles"] = bench_summary[sid]["high_surfels_total"]
                entry["low_triangles"] = bench_summary[sid]["low_surfels_total"]
        catalog_path.write_text(json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\nALL COLAB VGGT-1B MULTI-VIEW 3D PORTALS IMPORTED SUCCESSFULLY!")


if __name__ == "__main__":
    assert len(sys.argv) >= 2, "Usage: import_colab_vggt_portals.py <vggt_real_portals_out.zip>"
    import_vggt_zip(Path(sys.argv[1]))
