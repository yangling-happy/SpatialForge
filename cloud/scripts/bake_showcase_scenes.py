"""Pre-bake flagship SpatialForge 3D showcase scenes & real benchmark metrics.

Produces:
- docs/scenes/<scene_id>/*.glb   (High / Mid / Low LOD glTF 2.0 binary assets)
- docs/scenes/<scene_id>/scene.json
- docs/scenes/catalog.json
- benchmarks/lod_benchmark.json
- benchmarks/collision_benchmark.json
- cloud/data/spatial_layout_train.jsonl & spatial_layout_eval.jsonl
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

CLOUD_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = CLOUD_ROOT.parent
sys.path.insert(0, str(CLOUD_ROOT))

from spatial_forge.asset_generator import Neural3DGenerator
from spatial_forge.dataset_builder import (
    build_training_dataset,
    run_collision_solver_benchmark,
)
from spatial_forge.mesh_optimizer import generate_lod_pyramid
from spatial_forge.planner_agent import SpatialPlannerAgent
from spatial_forge.schemas import LightingPreset, LodTier, SceneManifest, SceneObject
from spatial_forge.server import summarize_scene_benchmark

SHOWCASE_PROMPTS = [
    (
        "cyberpunk_desk",
        "Cyberpunk Developer Workstation",
        "赛博朋克风格的极客工作台，配有带鱼屏显示器、机械键盘、霓虹台灯、全息投影核心与AI计算主机",
        LightingPreset.CYBERPUNK,
    ),
    (
        "zen_tea_room",
        "Minimalist Zen Tea Room",
        "极简日式禅意茶室，配胡桃木矮桌、铸铁茶壶、抹茶杯、纸艺台灯与松柏盆景",
        LightingPreset.ZEN_DAYLIGHT,
    ),
    (
        "mars_console",
        "Mars Orbital Command Console",
        "火星基地轨道指挥台，带行星全息仪、遥测控制屏、通讯雷达、飞控键盘与供氧罐",
        LightingPreset.MARS_ORBIT,
    ),
]


def main() -> None:
    scenes_root = REPO_ROOT / "docs" / "scenes"
    benchmarks_root = REPO_ROOT / "benchmarks"
    data_root = CLOUD_ROOT / "data"
    scenes_root.mkdir(parents=True, exist_ok=True)
    benchmarks_root.mkdir(parents=True, exist_ok=True)

    # 1. Generate Spatial-LLM SFT train/eval JSONL dataset & collision benchmark
    print("[1/3] Building Spatial-LLM QLoRA dataset & collision solver benchmark...")
    train_path, eval_path = build_training_dataset(data_root, num_train=240, num_eval=40)
    collision_bench = run_collision_solver_benchmark(num_trials=60, seed=42)
    (benchmarks_root / "collision_benchmark.json").write_text(
        json.dumps(collision_bench, indent=2), encoding="utf-8"
    )
    print(f"  -> Dataset: {train_path.name} (240), {eval_path.name} (40)")
    print(
        f"  -> Solver benchmark: collisions {collision_bench['raw_llm_simulated']['total_collisions']} -> "
        f"{collision_bench['after_spatial_solver']['total_collisions']} "
        f"(zero-defect rate {collision_bench['raw_llm_simulated']['zero_defect_rate_pct']}% -> "
        f"{collision_bench['after_spatial_solver']['zero_defect_rate_pct']}%)"
    )

    # 2. Bake 3 flagship scenes with High/Mid/Low LOD .glb files
    print("[2/3] Baking flagship 3D scenes with 3-tier adaptive LOD pyramids...")
    planner = SpatialPlannerAgent()
    generator = Neural3DGenerator(backend="auto")

    catalog_entries = []
    lod_benchmark_rows = []

    for scene_id, title, prompt, lighting in SHOWCASE_PROMPTS:
        t0 = time.perf_counter()
        planned, diag_before, diag_after = planner.plan_scene(
            prompt=prompt, scene_id=scene_id, lighting=lighting
        )
        planned.title = title

        scene_dir = scenes_root / scene_id
        scene_dir.mkdir(parents=True, exist_ok=True)

        scene_objects = []
        chamfer_mid_list = []
        chamfer_low_list = []
        used_backends = set()

        for obj in planned.objects:
            mesh_scene, backend_name = generator.generate(obj)
            used_backends.add(backend_name)
            lods, fidelity = generate_lod_pyramid(
                mesh_scene,
                output_dir=scene_dir,
                object_id=obj.id,
                url_prefix=f"scenes/{scene_id}",
                enable_draco=True,
            )
            chamfer_mid_list.append(fidelity["mid_chamfer_error_mm"])
            chamfer_low_list.append(fidelity["low_chamfer_error_mm"])

            scene_objects.append(
                SceneObject(
                    id=obj.id,
                    name=obj.name,
                    category=obj.category,
                    prompt=obj.prompt,
                    description=obj.description,
                    support_surface=obj.support_surface,
                    transform=obj.transform,
                    bbox=obj.bbox,
                    tags=obj.tags,
                    lods=lods,
                )
            )

        summary = summarize_scene_benchmark(
            scene_objects,
            collisions_before=diag_before.collision_count,
            collisions_after=diag_after.collision_count,
        )
        manifest = SceneManifest(
            scene_id=scene_id,
            title=title,
            prompt=prompt,
            lighting=lighting,
            generator=",".join(sorted(used_backends)),
            room_bounds=planned.room_bounds,
            objects=scene_objects,
            benchmark=summary,
        )
        (scene_dir / "scene.json").write_text(
            manifest.model_dump_json(indent=2), encoding="utf-8"
        )

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
        avg_mid_mm = round(sum(chamfer_mid_list) / max(1, len(chamfer_mid_list)), 2)
        avg_low_mm = round(sum(chamfer_low_list) / max(1, len(chamfer_low_list)), 2)

        catalog_entries.append(
            {
                "scene_id": scene_id,
                "title": title,
                "prompt": prompt,
                "lighting": lighting.value,
                "manifest_url": f"scenes/{scene_id}/scene.json",
                "object_count": len(scene_objects),
                "benchmark": summary.model_dump(),
            }
        )
        lod_benchmark_rows.append(
            {
                "scene_id": scene_id,
                "title": title,
                "objects": len(scene_objects),
                "bake_time_ms": elapsed_ms,
                "high_triangles": summary.high_total_triangles,
                "mid_triangles": summary.mid_total_triangles,
                "low_triangles": summary.low_total_triangles,
                "high_kb": round(summary.high_total_bytes / 1024, 1),
                "mid_kb": round(summary.mid_total_bytes / 1024, 1),
                "low_kb": round(summary.low_total_bytes / 1024, 1),
                "mid_size_reduction_pct": summary.mid_size_reduction_pct,
                "low_size_reduction_pct": summary.low_size_reduction_pct,
                "avg_mid_chamfer_mm": avg_mid_mm,
                "avg_low_chamfer_mm": avg_low_mm,
            }
        )
        print(
            f"  -> Baked '{scene_id}': {len(scene_objects)} objs | "
            f"Tris {summary.high_total_triangles:,} -> {summary.mid_total_triangles:,} -> {summary.low_total_triangles:,} | "
            f"Size {summary.high_total_bytes/1024:.1f}KB -> {summary.low_total_bytes/1024:.1f}KB "
            f"(-{summary.low_size_reduction_pct}%) | Chamfer(mid)={avg_mid_mm}mm"
        )

    # 3. Write catalog & LOD benchmark report
    (scenes_root / "catalog.json").write_text(
        json.dumps({"scenes": catalog_entries}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (benchmarks_root / "lod_benchmark.json").write_text(
        json.dumps({"scenes": lod_benchmark_rows}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("[3/3] Showcase scenes and benchmark reports generated successfully.")


if __name__ == "__main__":
    main()
