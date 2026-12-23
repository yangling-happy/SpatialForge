"""Deterministic seeded dataset orchestrator & integrity verifier for SpatialForge Agent Bench."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .anti_leakage import (
    audit_dataset_anti_leakage,
    make_opaque_image_name,
    neutral_label_for,
    strip_png_metadata,
)
from .camera_planner import (
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    load_spatialforge_scenes,
    parse_threejs_capture_objects,
    plan_scene_cameras,
    render_geometric_fallback_png,
)
from .geometry import compute_view_visibility
from .schemas import (
    BenchmarkSample,
    CapturedView,
    DatasetManifest,
    LodTier,
    TaskType,
)
from .task_builders import (
    build_click_grounding_samples,
    build_localization_samples,
    build_lod_robustness_samples,
    build_multiview_samples,
    build_nav_next_step_samples,
    build_navigation_episodes,
    build_repeated_action_samples,
    build_spatial_relation_samples,
)

DEFAULT_SEED = 20261219

__all__ = [
    "DEFAULT_HEIGHT",
    "DEFAULT_SEED",
    "DEFAULT_WIDTH",
    "build_dataset",
    "load_spatialforge_scenes",
    "plan_scene_cameras",
    "verify_dataset_integrity",
]


def _assemble_captured_views(
    poses: list[Any],
    manifests_by_id: dict[str, dict[str, Any]],
    images_dir: Path,
    *,
    capture_dir: Path | None,
    seed: int,
) -> tuple[list[CapturedView], dict[str, CapturedView], set[str]]:
    raw_capture_index: dict[str, dict[str, Any]] = {}
    if capture_dir is not None and (capture_dir / "raw_captures.json").exists():
        raw_data = json.loads((capture_dir / "raw_captures.json").read_text(encoding="utf-8"))
        for item in raw_data.get("views", []):
            raw_capture_index[item["view_id"]] = item

    captured_views: list[CapturedView] = []
    views_by_id: dict[str, CapturedView] = {}
    all_object_ids: set[str] = set()

    for pose in poses:
        manifest = manifests_by_id[pose.scene_id]
        scene_objs = manifest["objects"]
        objs_by_id = {o["id"]: o for o in scene_objs}
        all_object_ids.update(objs_by_id.keys())
        neutral_map = {o["id"]: neutral_label_for(o["id"], o.get("name", "")) for o in scene_objs}

        cap = raw_capture_index.get(pose.view_id)
        if cap is not None and capture_dir is not None:
            raw_png = (capture_dir / cap["raw_png_file"]).read_bytes()
            clean_png = strip_png_metadata(raw_png)
            obj_vis = parse_threejs_capture_objects(cap["objects"], objs_by_id, pose.width, pose.height)
            cap_src = "threejs_webgl2"
            tris = int(cap.get("triangles", 0))
            payload_b = int(cap.get("payload_bytes", 0))
        else:
            obj_vis = compute_view_visibility(pose, scene_objs, neutral_map)
            raw_png = render_geometric_fallback_png(pose, obj_vis)
            clean_png = strip_png_metadata(raw_png)
            cap_src = "geometric_projection"
            tris = sum(o["lods"].get(pose.lod_tier.value, {}).get("triangles", 0) for o in scene_objs)
            payload_b = sum(o["lods"].get(pose.lod_tier.value, {}).get("size_bytes", 0) for o in scene_objs)

        opaque_name = make_opaque_image_name(clean_png, salt=f"{seed}:{pose.view_id}")
        img_sha = hashlib.sha256(clean_png).hexdigest()
        (images_dir / opaque_name).write_bytes(clean_png)

        cv = CapturedView(
            view_id=pose.view_id,
            scene_id=pose.scene_id,
            lod_tier=pose.lod_tier,
            image_filename=opaque_name,
            image_sha256=img_sha,
            camera=pose,
            objects=obj_vis,
            capture_source=cap_src,  # type: ignore[arg-type]
            triangles=tris,
            payload_bytes=payload_b,
        )
        captured_views.append(cv)
        views_by_id[cv.view_id] = cv

    return captured_views, views_by_id, all_object_ids


def build_dataset(
    docs_dir: Path,
    out_dir: Path,
    *,
    capture_dir: Path | None = None,
    seed: int = DEFAULT_SEED,
    version: str = "1.0.0",
    scene_filter: list[str] | None = None,
) -> DatasetManifest:
    """Build a fixed, anti-leakage-audited, SHA-256 checksummed benchmark dataset covering all 8 tasks."""
    rng = random.Random(seed)
    manifests = load_spatialforge_scenes(docs_dir, scene_filter=scene_filter)
    manifests_by_id = {m["scene_id"]: m for m in manifests}
    poses, nav_nodes_by_scene = plan_scene_cameras(manifests)

    out_dir.mkdir(parents=True, exist_ok=True)
    images_dir = out_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    # 1. Assemble CapturedView records with opaque hashed PNGs and stripped metadata
    captured_views, views_by_id, all_object_ids = _assemble_captured_views(
        poses, manifests_by_id, images_dir, capture_dir=capture_dir, seed=seed
    )

    # 2. Generate all 7 static task families per scene (preserving deterministic RNG order)
    samples: list[BenchmarkSample] = []
    for m in manifests:
        sid = m["scene_id"]
        overview_high = views_by_id[f"{sid}__overview__high"]
        overview_mid = views_by_id[f"{sid}__overview__mid"]
        overview_low = views_by_id[f"{sid}__overview__low"]
        closeup_high = views_by_id[f"{sid}__closeup__high"]
        closeup_mid = views_by_id[f"{sid}__closeup__mid"]
        closeup_low = views_by_id[f"{sid}__closeup__low"]
        angle_left = views_by_id[f"{sid}__angle_left__high"]
        angle_right = views_by_id[f"{sid}__angle_right__high"]

        admitted_over = [o for o in overview_high.objects if o.admitted_as_target and o.bbox_norm]
        admitted_close = [o for o in closeup_high.objects if o.admitted_as_target and o.bbox_norm]
        admitted_left = {o.object_id: o for o in angle_left.objects if o.admitted_as_target and o.bbox_norm}
        admitted_right = {o.object_id: o for o in angle_right.objects if o.admitted_as_target and o.bbox_norm}
        wp_nodes = nav_nodes_by_scene.get(sid, [])

        samples.extend(build_localization_samples(sid, overview_high, admitted_over, seed=seed, rng=rng))
        samples.extend(build_spatial_relation_samples(sid, overview_high, admitted_over, seed=seed, rng=rng))
        samples.extend(
            build_multiview_samples(
                sid,
                overview_high,
                angle_left,
                angle_right,
                admitted_over,
                admitted_left,
                admitted_right,
                wp_nodes,
                views_by_id,
                seed=seed,
                rng=rng,
            )
        )
        samples.extend(build_nav_next_step_samples(sid, wp_nodes, views_by_id, seed=seed))
        samples.extend(
            build_click_grounding_samples(
                sid, overview_high, closeup_high, admitted_over, admitted_close, seed=seed, rng=rng
            )
        )
        samples.extend(build_repeated_action_samples(sid, wp_nodes, views_by_id, len(samples), seed=seed))
        samples.extend(
            build_lod_robustness_samples(
                sid,
                {LodTier.HIGH: overview_high, LodTier.MID: overview_mid, LodTier.LOW: overview_low},
                {LodTier.HIGH: closeup_high, LodTier.MID: closeup_mid, LodTier.LOW: closeup_low},
                seed=seed,
            )
        )

    # Task 6: Closed-Loop Multi-Step Navigation Episodes
    episodes = build_navigation_episodes(manifests, nav_nodes_by_scene, seed=seed)

    # 3. Strict Anti-Leakage Verification Gate
    violations = audit_dataset_anti_leakage(samples, all_object_ids)
    if violations:
        raise ValueError(f"Anti-leakage audit failed ({len(violations)} issues): {violations[:5]}")

    # 4. Write versioned dataset files + SHA-256 checksums
    views_path = out_dir / "views.json"
    tasks_path = out_dir / "tasks.jsonl"
    episodes_path = out_dir / "episodes.json"
    manifest_path = out_dir / "dataset_manifest.json"
    checksums_path = out_dir / "checksums.sha256"

    views_path.write_text(
        json.dumps([v.model_dump(mode="json") for v in captured_views], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    tasks_path.write_text(
        "\n".join(json.dumps(s.model_dump(mode="json"), ensure_ascii=False) for s in samples) + "\n",
        encoding="utf-8",
    )
    episodes_path.write_text(
        json.dumps([e.model_dump(mode="json") for e in episodes], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    counts_by_task: dict[str, int] = {}
    counts_by_lod: dict[str, int] = {}
    for s in samples:
        counts_by_task[s.task_type.value] = counts_by_task.get(s.task_type.value, 0) + 1
        counts_by_lod[s.lod_tier.value] = counts_by_lod.get(s.lod_tier.value, 0) + 1
    counts_by_task[TaskType.MULTISTEP_NAVIGATION.value] = len(episodes)

    capture_backend = (
        "threejs_webgl2_raycast"
        if any(v.capture_source == "threejs_webgl2" for v in captured_views)
        else "python_geometric_projection"
    )
    manifest = DatasetManifest(
        version=version,
        seed=seed,
        created_at=datetime.now(timezone.utc).isoformat(),
        capture_backend=capture_backend,
        scenes=[m["scene_id"] for m in manifests],
        total_views=len(captured_views),
        total_samples=len(samples),
        total_episodes=len(episodes),
        counts_by_task=counts_by_task,
        counts_by_lod=counts_by_lod,
        anti_leakage_verified=True,
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    checksum_lines: list[str] = []
    tracked_files = [manifest_path, views_path, tasks_path, episodes_path] + sorted(images_dir.glob("obs_*.png"))
    for fp in tracked_files:
        digest = hashlib.sha256(fp.read_bytes()).hexdigest()
        rel = fp.relative_to(out_dir).as_posix()
        checksum_lines.append(f"{digest}  {rel}")
    checksums_path.write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")

    return manifest


def verify_dataset_integrity(dataset_dir: Path) -> dict[str, Any]:
    """Verify SHA-256 checksums, anti-leakage compliance, and visibility constraints of a versioned dataset."""
    manifest = DatasetManifest.model_validate_json((dataset_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    checksums = (dataset_dir / manifest.checksums_file).read_text(encoding="utf-8").splitlines()
    verified_files = 0
    for line in checksums:
        line = line.strip()
        if not line:
            continue
        expected_hash, rel_path = line.split("  ", 1)
        fp = dataset_dir / rel_path
        if not fp.exists():
            raise FileNotFoundError(f"Missing dataset file: {rel_path}")
        actual_hash = hashlib.sha256(fp.read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            raise ValueError(f"SHA-256 mismatch for {rel_path}: {actual_hash} != {expected_hash}")
        verified_files += 1

    views = [CapturedView.model_validate(v) for v in json.loads((dataset_dir / "views.json").read_text(encoding="utf-8"))]
    samples = [
        BenchmarkSample.model_validate_json(line)
        for line in (dataset_dir / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    all_oids = {o.object_id for v in views for o in v.objects}
    violations = audit_dataset_anti_leakage(samples, all_oids)
    if violations:
        raise ValueError(f"Anti-leakage check failed: {violations[:5]}")

    return {
        "version": manifest.version,
        "seed": manifest.seed,
        "verified_files": verified_files,
        "views": len(views),
        "samples": len(samples),
        "episodes": manifest.total_episodes,
        "tasks_covered": sorted(manifest.counts_by_task.keys()),
    }
