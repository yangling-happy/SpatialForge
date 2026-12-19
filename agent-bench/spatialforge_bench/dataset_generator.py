"""Deterministic seeded dataset generator for SpatialForge Agent Bench (all 8 task families)."""

from __future__ import annotations

import hashlib
import io
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .anti_leakage import (
    audit_dataset_anti_leakage,
    make_opaque_image_name,
    neutral_label_for,
    strip_png_metadata,
)
from .env import euclidean_xz
from .geometry import (
    compute_spatial_relation,
    compute_view_visibility,
    evaluate_target_admission,
    heading_deg_between,
    look_at_from_heading,
)
from .schemas import (
    BBox2D,
    BenchmarkSample,
    CameraPose,
    CapturedView,
    DatasetManifest,
    LodTier,
    NavigationEpisodeSpec,
    NavigationNode,
    ObjectVisibility,
    Point2D,
    PromptPayload,
    TaskType,
    Vec3,
)

DEFAULT_SEED = 20261219
DEFAULT_WIDTH = 640
DEFAULT_HEIGHT = 400


def _det_id(prefix: str, seed: int, key: str) -> str:
    h = hashlib.sha256(f"{seed}:{prefix}:{key}".encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{h}"


def _quadrant_label(x: float, y: float) -> str:
    horiz = "left" if x < 0.5 else "right"
    vert = "top" if y < 0.5 else "bottom"
    return f"{vert}_{horiz}"


def load_spatialforge_scenes(docs_dir: Path, scene_filter: list[str] | None = None) -> list[dict[str, Any]]:
    catalog_path = docs_dir / "scenes" / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    manifests: list[dict[str, Any]] = []
    for entry in catalog["scenes"]:
        sid = entry["scene_id"]
        if scene_filter and sid not in scene_filter:
            continue
        m_path = docs_dir / entry["manifest_url"]
        manifest = json.loads(m_path.read_text(encoding="utf-8"))
        manifests.append(manifest)
    return manifests


def plan_scene_cameras(
    manifests: list[dict[str, Any]],
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
) -> tuple[list[CameraPose], dict[str, list[NavigationNode]]]:
    """Deterministically plan multi-view, multi-LOD, and waypoint navigation cameras across scenes."""
    poses: list[CameraPose] = []
    nav_nodes_by_scene: dict[str, list[NavigationNode]] = {}

    for m in manifests:
        sid = m["scene_id"]
        is_outdoor = m.get("scene_type") == "real_video_architecture"

        # 1. Overview & angled views for localization, spatial relation, click grounding, multi-view & LOD robustness
        if is_outdoor:
            overview_pos = Vec3(x=2.6, y=4.6, z=11.4)
            overview_target = Vec3(x=0.0, y=1.35, z=-0.4)
            left_pos = Vec3(x=-4.4, y=3.6, z=9.8)
            left_target = Vec3(x=0.3, y=1.35, z=-0.4)
            right_pos = Vec3(x=5.2, y=3.7, z=9.4)
            right_target = Vec3(x=-0.3, y=1.35, z=-0.4)
            closeup_pos = Vec3(x=0.6, y=2.3, z=6.6)
            closeup_target = Vec3(x=0.3, y=1.1, z=-0.5)
            fov = 40.0
        else:
            overview_pos = Vec3(x=2.35, y=1.95, z=3.75)
            overview_target = Vec3(x=0.0, y=0.78, z=-0.35)
            left_pos = Vec3(x=-2.25, y=1.85, z=3.45)
            left_target = Vec3(x=0.15, y=0.78, z=-0.45)
            right_pos = Vec3(x=2.55, y=1.75, z=2.95)
            right_target = Vec3(x=-0.15, y=0.78, z=-0.45)
            closeup_pos = Vec3(x=0.15, y=1.55, z=2.85)
            closeup_target = Vec3(x=0.0, y=0.78, z=-0.45)
            fov = 44.0

        # Paired HIGH / MID / LOW captures for identical overview & closeup cameras (LOD robustness!)
        for tier in (LodTier.HIGH, LodTier.MID, LodTier.LOW):
            poses.append(
                CameraPose(
                    view_id=f"{sid}__overview__{tier.value}",
                    scene_id=sid,
                    lod_tier=tier,
                    position=overview_pos,
                    look_at=overview_target,
                    fov_deg=fov,
                    width=width,
                    height=height,
                    camera_role="overview",
                    heading_deg=round(heading_deg_between(overview_pos, overview_target), 2),
                )
            )
            poses.append(
                CameraPose(
                    view_id=f"{sid}__closeup__{tier.value}",
                    scene_id=sid,
                    lod_tier=tier,
                    position=closeup_pos,
                    look_at=closeup_target,
                    fov_deg=fov,
                    width=width,
                    height=height,
                    camera_role="closeup",
                    heading_deg=round(heading_deg_between(closeup_pos, closeup_target), 2),
                )
            )

        # Stereo left/right views for multi-view consistency
        poses.append(
            CameraPose(
                view_id=f"{sid}__angle_left__high",
                scene_id=sid,
                lod_tier=LodTier.HIGH,
                position=left_pos,
                look_at=left_target,
                fov_deg=fov,
                width=width,
                height=height,
                camera_role="angle_left",
                heading_deg=round(heading_deg_between(left_pos, left_target), 2),
            )
        )
        poses.append(
            CameraPose(
                view_id=f"{sid}__angle_right__high",
                scene_id=sid,
                lod_tier=LodTier.HIGH,
                position=right_pos,
                look_at=right_target,
                fov_deg=fov,
                width=width,
                height=height,
                camera_role="angle_right",
                heading_deg=round(heading_deg_between(right_pos, right_target), 2),
            )
        )

        # 2. Waypoint first-person rider cameras (heading buckets -1, 0, +1)
        raw_wps = m.get("navigation_route", {}).get("waypoints", [])
        # Keep up to 4 evenly spaced waypoints including start & goal to keep dataset compact and clean
        if len(raw_wps) > 4:
            selected_wps = [raw_wps[0], raw_wps[1], raw_wps[-2], raw_wps[-1]]
        else:
            selected_wps = list(raw_wps)

        scene_nodes: list[NavigationNode] = []
        eye_height = 1.55 if is_outdoor else 1.42
        for idx, wp in enumerate(selected_wps):
            p = wp["position"]
            base_pos = Vec3(x=float(p["x"]), y=float(p["y"]) + eye_height, z=float(p["z"]))
            if idx + 1 < len(selected_wps):
                np_raw = selected_wps[idx + 1]["position"]
                fwd_target = Vec3(x=float(np_raw["x"]), y=float(np_raw["y"]) + 1.25, z=float(np_raw["z"]))
            else:
                la = wp.get("look_at", {"x": p["x"], "y": 1.2, "z": p["z"] - 1.5})
                fwd_target = Vec3(x=float(la["x"]), y=float(la["y"]), z=float(la["z"]))

            base_heading = heading_deg_between(base_pos, fwd_target)
            view_ids_by_heading: dict[str, str] = {}
            for hb, delta_deg in ((-1, -38.0), (0, 0.0), (1, 38.0)):
                h_deg = (base_heading + delta_deg) % 360.0
                la_vec = fwd_target if hb == 0 else look_at_from_heading(base_pos, h_deg, dist_m=3.5)
                vid = f"{sid}__wp{idx}_h{hb:+d}__high"
                view_ids_by_heading[str(hb)] = vid
                poses.append(
                    CameraPose(
                        view_id=vid,
                        scene_id=sid,
                        lod_tier=LodTier.HIGH,
                        position=base_pos,
                        look_at=la_vec,
                        fov_deg=50.0,
                        width=width,
                        height=height,
                        camera_role="waypoint",
                        waypoint_index=idx,
                        heading_deg=round(h_deg, 2),
                    )
                )

            scene_nodes.append(
                NavigationNode(
                    node_id=f"wp_{idx}",
                    step_index=idx,
                    position=Vec3(x=float(p["x"]), y=float(p["y"]), z=float(p["z"])),
                    look_at=fwd_target,
                    heading_deg=round(base_heading, 2),
                    neutral_landmark=f"route waypoint {idx + 1}",
                    neutral_landmark_zh=f"路线节点 {idx + 1}",
                    distance_from_start_m=float(wp.get("distance_from_start_m", idx * 3.0)),
                    view_ids_by_heading=view_ids_by_heading,
                )
            )
        nav_nodes_by_scene[sid] = scene_nodes

    return poses, nav_nodes_by_scene


def _render_geometric_fallback_png(camera: CameraPose, objects: list[ObjectVisibility]) -> bytes:
    """Fast deterministic synthetic projection image used ONLY in headless CI unit tests when WebGL capture isn't supplied."""
    img = Image.new("RGB", (camera.width, camera.height), (20, 24, 32))
    draw = ImageDraw.Draw(img)
    # Horizon line
    draw.rectangle([0, camera.height // 2, camera.width, camera.height], fill=(32, 36, 46))
    palette = [(76, 138, 210), (94, 178, 128), (218, 148, 72), (186, 102, 162), (164, 172, 186)]
    for idx, obj in enumerate(sorted(objects, key=lambda o: -o.depth_m)):
        if not obj.bbox_px or not obj.in_frustum:
            continue
        x1, y1, x2, y2 = obj.bbox_px
        if x2 <= x1 or y2 <= y1:
            continue
        col = palette[idx % len(palette)]
        draw.rectangle([x1, y1, x2, y2], fill=col, outline=(230, 235, 245), width=1)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _parse_threejs_capture_objects(
    raw_objs: list[dict[str, Any]],
    scene_objects_by_id: dict[str, dict[str, Any]],
    width: int,
    height: int,
) -> list[ObjectVisibility]:
    parsed: list[ObjectVisibility] = []
    for item in raw_objs:
        oid = item["object_id"]
        meta = scene_objects_by_id.get(oid, {})
        cat = str(item.get("category") or meta.get("category") or "unknown")
        label_en, label_zh = neutral_label_for(oid, str(meta.get("name", "")))
        in_f = bool(item.get("in_frustum", False))
        vis_ratio = max(0.0, min(1.0, float(item.get("visible_ratio", 0.0))))

        bbox_norm: BBox2D | None = None
        bbox_px: list[int] | None = None
        if item.get("bbox_norm") and len(item["bbox_norm"]) == 4:
            x1, y1, x2, y2 = [max(0.0, min(1.0, float(v))) for v in item["bbox_norm"]]
            if x2 > x1 and y2 > y1:
                bbox_norm = BBox2D(x1=x1, y1=y1, x2=x2, y2=y2)
                bbox_px = [
                    int(round(x1 * width)),
                    int(round(y1 * height)),
                    int(round(x2 * width)),
                    int(round(y2 * height)),
                ]

        vis_center: Point2D | None = None
        if item.get("visible_center_norm") and len(item["visible_center_norm"]) == 2:
            vis_center = Point2D(
                x=max(0.0, min(1.0, float(item["visible_center_norm"][0]))),
                y=max(0.0, min(1.0, float(item["visible_center_norm"][1]))),
            )
        elif bbox_norm is not None:
            cx, cy = bbox_norm.center
            vis_center = Point2D(x=cx, y=cy)

        admitted, reason = evaluate_target_admission(
            category=cat,
            in_frustum=in_f,
            visible_ratio=vis_ratio,
            bbox=bbox_norm,
            width_px=width,
            height_px=height,
        )
        parsed.append(
            ObjectVisibility(
                object_id=oid,
                neutral_label=label_en,
                neutral_label_zh=label_zh,
                category=cat,
                in_frustum=in_f,
                visible_ratio=round(vis_ratio, 4),
                occlusion_ratio=round(1.0 - vis_ratio, 4),
                bbox_norm=bbox_norm,
                bbox_px=bbox_px,
                area_ratio=round(bbox_norm.area, 5) if bbox_norm else 0.0,
                visible_center_norm=vis_center,
                camera_x_m=round(float(item.get("camera_x_m", 0.0)), 4),
                camera_y_m=round(float(item.get("camera_y_m", 0.0)), 4),
                depth_m=round(float(item.get("depth_m", 0.0)), 4),
                admitted_as_target=admitted,
                rejection_reason=reason,
            )
        )
    return parsed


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

    raw_capture_index: dict[str, dict[str, Any]] = {}
    if capture_dir is not None and (capture_dir / "raw_captures.json").exists():
        raw_data = json.loads((capture_dir / "raw_captures.json").read_text(encoding="utf-8"))
        for item in raw_data.get("views", []):
            raw_capture_index[item["view_id"]] = item

    # 1. Assemble CapturedView records with opaque hashed PNGs and stripped metadata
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
            obj_vis = _parse_threejs_capture_objects(cap["objects"], objs_by_id, pose.width, pose.height)
            cap_src = "threejs_webgl2"
            tris = int(cap.get("triangles", 0))
            payload_b = int(cap.get("payload_bytes", 0))
        else:
            obj_vis = compute_view_visibility(pose, scene_objs, neutral_map)
            raw_png = _render_geometric_fallback_png(pose, obj_vis)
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

    # 2. Generate all static tasks (7 static families) + closed-loop navigation episodes (task 6)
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

        # Task 1: Object Localization (up to 3 distinct visible targets per scene)
        loc_candidates = list(admitted_over)
        rng.shuffle(loc_candidates)
        for obj in loc_candidates[:3]:
            assert obj.bbox_norm is not None
            sample_id = _det_id("loc", seed, f"{overview_high.view_id}:{obj.object_id}")
            samples.append(
                BenchmarkSample(
                    sample_id=sample_id,
                    task_type=TaskType.OBJECT_LOCALIZATION,
                    scene_id=sid,
                    lod_tier=LodTier.HIGH,
                    view_ids=[overview_high.view_id],
                    prompt=PromptPayload(
                        sample_id=sample_id,
                        task_type=TaskType.OBJECT_LOCALIZATION,
                        instruction=(
                            f"Locate the '{obj.neutral_label}' in the image. "
                            "Return JSON with normalized 2D bounding box [x1, y1, x2, y2] in [0, 1]: "
                            '{"bbox": [x1, y1, x2, y2]}.'
                        ),
                        instruction_zh=(
                            f"在画面中定位「{obj.neutral_label_zh}」，返回归一化二维包围框 "
                            '{"bbox": [x1, y1, x2, y2]}（取值范围 0 到 1）。'
                        ),
                        image_files=[overview_high.image_filename],
                        expected_json_schema={"bbox": ["float", "float", "float", "float"]},
                    ),
                    ground_truth={
                        "object_id": obj.object_id,
                        "neutral_label": obj.neutral_label,
                        "neutral_label_zh": obj.neutral_label_zh,
                        "bbox_norm": obj.bbox_norm.model_dump(),
                        "visible_ratio": obj.visible_ratio,
                        "area_ratio": obj.area_ratio,
                    },
                )
            )

        # Task 2: Spatial Relation (left/right & front/back in camera frame — strictly unambiguous pairs)
        lr_added = 0
        fb_added = 0
        pairs = [(a, b) for i, a in enumerate(admitted_over) for b in admitted_over[i + 1 :]]
        rng.shuffle(pairs)
        for a, b in pairs:
            if lr_added < 2:
                rel_lr = compute_spatial_relation(a, b, "horizontal")
                if rel_lr in ("left", "right"):
                    sample_id = _det_id("rel_lr", seed, f"{overview_high.view_id}:{a.object_id}:{b.object_id}")
                    samples.append(
                        BenchmarkSample(
                            sample_id=sample_id,
                            task_type=TaskType.SPATIAL_RELATION,
                            scene_id=sid,
                            lod_tier=LodTier.HIGH,
                            view_ids=[overview_high.view_id],
                            prompt=PromptPayload(
                                sample_id=sample_id,
                                task_type=TaskType.SPATIAL_RELATION,
                                instruction=(
                                    f"From the camera's viewpoint, is the '{a.neutral_label}' to the left or right "
                                    f"of the '{b.neutral_label}'? Return JSON: "
                                    '{"answer": "left" | "right"}.'
                                ),
                                instruction_zh=(
                                    f"从当前相机视角看，「{a.neutral_label_zh}」在「{b.neutral_label_zh}」的左侧还是右侧？"
                                    '返回 JSON：{"answer": "left" | "right"}。'
                                ),
                                image_files=[overview_high.image_filename],
                                choices=["left", "right"],
                                expected_json_schema={"answer": "left|right"},
                            ),
                            ground_truth={
                                "axis": "horizontal",
                                "answer": rel_lr,
                                "subject_id": a.object_id,
                                "reference_id": b.object_id,
                                "subject_bbox_norm": a.bbox_norm.model_dump() if a.bbox_norm else None,
                                "reference_bbox_norm": b.bbox_norm.model_dump() if b.bbox_norm else None,
                                "delta_camera_x_m": round(a.camera_x_m - b.camera_x_m, 3),
                            },
                        )
                    )
                    lr_added += 1
                    continue
            if fb_added < 2:
                rel_fb = compute_spatial_relation(a, b, "depth")
                if rel_fb in ("in_front_of", "behind"):
                    sample_id = _det_id("rel_fb", seed, f"{overview_high.view_id}:{a.object_id}:{b.object_id}")
                    samples.append(
                        BenchmarkSample(
                            sample_id=sample_id,
                            task_type=TaskType.SPATIAL_RELATION,
                            scene_id=sid,
                            lod_tier=LodTier.HIGH,
                            view_ids=[overview_high.view_id],
                            prompt=PromptPayload(
                                sample_id=sample_id,
                                task_type=TaskType.SPATIAL_RELATION,
                                instruction=(
                                    f"From the camera's viewpoint, is the '{a.neutral_label}' in_front_of (closer to camera) "
                                    f"or behind (farther from camera) the '{b.neutral_label}'? Return JSON: "
                                    '{"answer": "in_front_of" | "behind"}.'
                                ),
                                instruction_zh=(
                                    f"从当前相机视角看，「{a.neutral_label_zh}」在「{b.neutral_label_zh}」的前方（更近）还是后方（更远）？"
                                    '返回 JSON：{"answer": "in_front_of" | "behind"}。'
                                ),
                                image_files=[overview_high.image_filename],
                                choices=["in_front_of", "behind"],
                                expected_json_schema={"answer": "in_front_of|behind"},
                            ),
                            ground_truth={
                                "axis": "depth",
                                "answer": rel_fb,
                                "subject_id": a.object_id,
                                "reference_id": b.object_id,
                                "subject_bbox_norm": a.bbox_norm.model_dump() if a.bbox_norm else None,
                                "reference_bbox_norm": b.bbox_norm.model_dump() if b.bbox_norm else None,
                                "delta_depth_m": round(a.depth_m - b.depth_m, 3),
                            },
                        )
                    )
                    fb_added += 1

        # Task 3: Multi-View Object Consistency (positive correspondence + negative occlusion/out-of-view if present)
        shared_ids = sorted(set(admitted_left.keys()) & set(admitted_right.keys()))
        rng.shuffle(shared_ids)
        for oid in shared_ids[:2]:
            oa = admitted_left[oid]
            ob = admitted_right[oid]
            assert oa.bbox_norm and ob.bbox_norm and ob.visible_center_norm
            sample_id = _det_id("mv_pos", seed, f"{angle_left.view_id}:{angle_right.view_id}:{oid}")
            samples.append(
                BenchmarkSample(
                    sample_id=sample_id,
                    task_type=TaskType.MULTIVIEW_CONSISTENCY,
                    scene_id=sid,
                    lod_tier=LodTier.HIGH,
                    view_ids=[angle_left.view_id, angle_right.view_id],
                    prompt=PromptPayload(
                        sample_id=sample_id,
                        task_type=TaskType.MULTIVIEW_CONSISTENCY,
                        instruction=(
                            f"Image 1 and Image 2 show the same 3D space from two camera angles. "
                            f"The '{oa.neutral_label}' appears in Image 1 around {oa.bbox_norm.as_list()}. "
                            "Is the SAME object clearly visible in Image 2? If yes, provide a click point (x, y) inside it in Image 2. "
                            'Return JSON: {"present": true|false, "x": float, "y": float}.'
                        ),
                        instruction_zh=(
                            f"图 1 和图 2 是同一三维场景的两个不同机位视角。「{oa.neutral_label_zh}」在图 1 区域 "
                            f"{oa.bbox_norm.as_list()} 出现。判断同一物体在图 2 中是否依然清晰可见；若可见，返回图 2 中该物体的归一化点击坐标 "
                            '{"present": true|false, "x": float, "y": float}。'
                        ),
                        image_files=[angle_left.image_filename, angle_right.image_filename],
                        choices=["true", "false"],
                        expected_json_schema={"present": "bool", "x": "float", "y": "float"},
                    ),
                    ground_truth={
                        "present": True,
                        "object_id": oid,
                        "neutral_label": oa.neutral_label,
                        "neutral_label_zh": oa.neutral_label_zh,
                        "view_a_bbox_norm": oa.bbox_norm.model_dump(),
                        "view_b_bbox_norm": ob.bbox_norm.model_dump(),
                        "view_b_center_norm": ob.visible_center_norm.model_dump(),
                        "view_b_quadrant": _quadrant_label(ob.visible_center_norm.x, ob.visible_center_norm.y),
                    },
                )
            )

        # Negative multi-view sample: object visible in overview/left but absent or heavily occluded in a waypoint turned view
        wp_nodes = nav_nodes_by_scene.get(sid, [])
        neg_added = False
        if wp_nodes and admitted_over:
            wp_turned = views_by_id.get(wp_nodes[-1].view_ids_by_heading.get("-1", ""))
            if wp_turned is not None:
                wp_vis_map = {o.object_id: o for o in wp_turned.objects}
                for oa in admitted_over:
                    ob = wp_vis_map.get(oa.object_id)
                    if ob is not None and not ob.in_frustum and oa.bbox_norm:
                        sample_id = _det_id("mv_neg", seed, f"{overview_high.view_id}:{wp_turned.view_id}:{oa.object_id}")
                        samples.append(
                            BenchmarkSample(
                                sample_id=sample_id,
                                task_type=TaskType.MULTIVIEW_CONSISTENCY,
                                scene_id=sid,
                                lod_tier=LodTier.HIGH,
                                view_ids=[overview_high.view_id, wp_turned.view_id],
                                prompt=PromptPayload(
                                    sample_id=sample_id,
                                    task_type=TaskType.MULTIVIEW_CONSISTENCY,
                                    instruction=(
                                        f"Image 1 and Image 2 show two viewpoints of the same 3D space. "
                                        f"The '{oa.neutral_label}' appears in Image 1 around {oa.bbox_norm.as_list()}. "
                                        "Is this same object visible in Image 2? "
                                        'Return JSON: {"present": true|false}.'
                                    ),
                                    instruction_zh=(
                                        f"图 1 和图 2 是同一三维场景的两个视角。「{oa.neutral_label_zh}」在图 1 区域 "
                                        f"{oa.bbox_norm.as_list()} 出现。判断同一物体在图 2 中是否可见？"
                                        '返回 JSON：{"present": true|false}。'
                                    ),
                                    image_files=[overview_high.image_filename, wp_turned.image_filename],
                                    choices=["true", "false"],
                                    expected_json_schema={"present": "bool"},
                                ),
                                ground_truth={
                                    "present": False,
                                    "object_id": oa.object_id,
                                    "neutral_label": oa.neutral_label,
                                    "neutral_label_zh": oa.neutral_label_zh,
                                    "view_a_bbox_norm": oa.bbox_norm.model_dump(),
                                    "view_b_visible_ratio": ob.visible_ratio,
                                },
                            )
                        )
                        neg_added = True
                        break
        _ = neg_added

        # Task 4: Navigation Next-Step Decision (across waypoint heading states)
        goal_desc_en = "the store pickup / inspection target area"
        goal_desc_zh = "门店取餐或核验目标点"
        for node in wp_nodes[:3]:
            for hb, opt_act in ((-1, "turn_right"), (0, "move_forward"), (1, "turn_left")):
                if node.step_index == len(wp_nodes) - 1 and hb == 0:
                    opt_act = "stop"
                vid = node.view_ids_by_heading[str(hb)]
                cv = views_by_id[vid]
                sample_id = _det_id("nav1", seed, f"{vid}:{opt_act}")
                heading_hint_en = (
                    "The route corridor lies straight ahead."
                    if hb == 0 and opt_act == "move_forward"
                    else (
                        "You have arrived directly in front of the destination counter."
                        if opt_act == "stop"
                        else (
                            "Your view is angled left of the corridor."
                            if hb == -1
                            else "Your view is angled right of the corridor."
                        )
                    )
                )
                heading_hint_zh = (
                    "目标路线正前方通道畅通。"
                    if hb == 0 and opt_act == "move_forward"
                    else (
                        "当前已正对目标取餐或核验区域。"
                        if opt_act == "stop"
                        else (
                            "当前视野偏离通道左侧。"
                            if hb == -1
                            else "当前视野偏离通道右侧。"
                        )
                    )
                )
                samples.append(
                    BenchmarkSample(
                        sample_id=sample_id,
                        task_type=TaskType.NAVIGATION_NEXT_STEP,
                        scene_id=sid,
                        lod_tier=LodTier.HIGH,
                        view_ids=[vid],
                        prompt=PromptPayload(
                            sample_id=sample_id,
                            task_type=TaskType.NAVIGATION_NEXT_STEP,
                            instruction=(
                                f"You are navigating step-by-step toward {goal_desc_en}. "
                                f"Visual observation cue: {heading_hint_en} "
                                "Choose the single best next action from: move_forward, turn_left, turn_right, stop. "
                                'Return JSON: {"action": "move_forward" | "turn_left" | "turn_right" | "stop"}.'
                            ),
                            instruction_zh=(
                                f"你正在沿路线前往{goal_desc_zh}。视野线索：{heading_hint_zh}"
                                "从 move_forward、turn_left、turn_right、stop 中选择最佳下一步动作，"
                                '返回 JSON：{"action": "..."}。'
                            ),
                            image_files=[cv.image_filename],
                            choices=["move_forward", "turn_left", "turn_right", "stop"],
                            expected_json_schema={"action": "move_forward|turn_left|turn_right|stop"},
                        ),
                        ground_truth={
                            "action": opt_act,
                            "waypoint_index": node.step_index,
                            "heading_bucket": hb,
                        },
                    )
                )

        # Task 5: Target Click Coordinate Grounding (GUI-style click prediction)
        click_pool = admitted_close if len(admitted_close) >= 2 else admitted_over
        click_view = closeup_high if len(admitted_close) >= 2 else overview_high
        click_candidates = list(click_pool)
        rng.shuffle(click_candidates)
        for obj in click_candidates[:3]:
            assert obj.bbox_norm and obj.visible_center_norm
            sample_id = _det_id("clk", seed, f"{click_view.view_id}:{obj.object_id}")
            samples.append(
                BenchmarkSample(
                    sample_id=sample_id,
                    task_type=TaskType.CLICK_GROUNDING,
                    scene_id=sid,
                    lod_tier=LodTier.HIGH,
                    view_ids=[click_view.view_id],
                    prompt=PromptPayload(
                        sample_id=sample_id,
                        task_type=TaskType.CLICK_GROUNDING,
                        instruction=(
                            f"Predict a single normalized screen click coordinate (x, y) inside the '{obj.neutral_label}' "
                            '(x and y in [0, 1], top-left origin). Return JSON: {"x": float, "y": float}.'
                        ),
                        instruction_zh=(
                            f"请预测位于「{obj.neutral_label_zh}」可见区域内的归一化点击坐标 (x, y)"
                            '（范围 0 到 1，左上角为原点），返回 JSON：{"x": float, "y": float}。'
                        ),
                        image_files=[click_view.image_filename],
                        expected_json_schema={"x": "float", "y": "float"},
                    ),
                    ground_truth={
                        "object_id": obj.object_id,
                        "neutral_label": obj.neutral_label,
                        "neutral_label_zh": obj.neutral_label_zh,
                        "bbox_norm": obj.bbox_norm.model_dump(),
                        "center_norm": obj.visible_center_norm.model_dump(),
                        "visible_ratio": obj.visible_ratio,
                    },
                )
            )

        # Task 7: Repeated Action Detection (diagnostic trace inspection task)
        if wp_nodes:
            v_mid = views_by_id[wp_nodes[min(1, len(wp_nodes) - 1)].view_ids_by_heading["0"]]
            v_left = views_by_id[wp_nodes[0].view_ids_by_heading["-1"]]
            loop_scenarios = [
                (
                    "oscillation_ab_ab",
                    "move_forward",
                    [
                        {"step": 1, "action": "turn_left", "distance_to_goal_m": 6.4},
                        {"step": 2, "action": "turn_right", "distance_to_goal_m": 6.4},
                        {"step": 3, "action": "turn_left", "distance_to_goal_m": 6.4},
                        {"step": 4, "action": "turn_right", "distance_to_goal_m": 6.4},
                    ],
                    v_mid,
                ),
                (
                    "exact_repeat",
                    "turn_right",
                    [
                        {"step": 1, "action": "move_forward", "distance_to_goal_m": 8.2, "note": "blocked"},
                        {"step": 2, "action": "move_forward", "distance_to_goal_m": 8.2, "note": "blocked"},
                        {"step": 3, "action": "move_forward", "distance_to_goal_m": 8.2, "note": "blocked"},
                    ],
                    v_left,
                ),
                (
                    "none",
                    "move_forward",
                    [
                        {"step": 1, "action": "turn_right", "distance_to_goal_m": 8.2},
                        {"step": 2, "action": "move_forward", "distance_to_goal_m": 5.1},
                        {"step": 3, "action": "move_forward", "distance_to_goal_m": 2.4},
                    ],
                    v_mid,
                ),
            ]
            # Pick 2 deterministic scenarios per scene so class balance stays clean
            chosen_idx = [len(samples) % 3, (len(samples) + 1) % 3]
            for s_idx in chosen_idx:
                loop_type, rec_act, trace_hist, ref_view = loop_scenarios[s_idx]
                sample_id = _det_id("rep", seed, f"{sid}:{loop_type}:{s_idx}")
                samples.append(
                    BenchmarkSample(
                        sample_id=sample_id,
                        task_type=TaskType.REPEATED_ACTION_DETECTION,
                        scene_id=sid,
                        lod_tier=LodTier.HIGH,
                        view_ids=[ref_view.view_id],
                        prompt=PromptPayload(
                            sample_id=sample_id,
                            task_type=TaskType.REPEATED_ACTION_DETECTION,
                            instruction=(
                                "Inspect the agent's current view and recent action history trace: "
                                f"{json.dumps(trace_hist, ensure_ascii=False)}. "
                                "Classify whether the agent is stuck in a loop (`none`, `exact_repeat`, or `oscillation_ab_ab`) "
                                "and recommend the best recovery action (`move_forward`, `turn_left`, `turn_right`, or `stop`). "
                                'Return JSON: {"loop_type": "...", "recommended_action": "..."}.'
                            ),
                            instruction_zh=(
                                f"结合当前画面与 Agent 最近动作轨迹：{json.dumps(trace_hist, ensure_ascii=False)}。"
                                "判断是否存在重复死循环（none / exact_repeat / oscillation_ab_ab）并给出脱困动作，"
                                '返回 JSON：{"loop_type": "...", "recommended_action": "..."}。'
                            ),
                            image_files=[ref_view.image_filename],
                            choices=["none", "exact_repeat", "oscillation_ab_ab"],
                            history_trace=trace_hist,
                            expected_json_schema={
                                "loop_type": "none|exact_repeat|oscillation_ab_ab",
                                "recommended_action": "move_forward|turn_left|turn_right|stop",
                            },
                        ),
                        ground_truth={
                            "loop_type": loop_type,
                            "recommended_action": rec_act,
                            "history_trace": trace_hist,
                        },
                    )
                )

        # Task 8: LOD Robustness (exact paired HIGH / MID / LOW captures of the SAME viewpoint & targets!)
        # Select 1 localization target + 1 click target admitted across all 3 LODs
        over_by_lod = {LodTier.HIGH: overview_high, LodTier.MID: overview_mid, LodTier.LOW: overview_low}
        close_by_lod = {LodTier.HIGH: closeup_high, LodTier.MID: closeup_mid, LodTier.LOW: closeup_low}

        over_vis_ids = [
            o.object_id
            for o in overview_high.objects
            if o.admitted_as_target and o.bbox_norm
            and any(x.object_id == o.object_id and x.admitted_as_target for x in overview_mid.objects)
            and any(x.object_id == o.object_id and x.admitted_as_target for x in overview_low.objects)
        ]
        if over_vis_ids:
            target_oid = over_vis_ids[0]
            pair_group = _det_id("lodgrp_loc", seed, f"{sid}:{target_oid}")
            for tier in (LodTier.HIGH, LodTier.MID, LodTier.LOW):
                v = over_by_lod[tier]
                obj = next(x for x in v.objects if x.object_id == target_oid)
                assert obj.bbox_norm
                sample_id = _det_id("lod_loc", seed, f"{v.view_id}:{target_oid}")
                samples.append(
                    BenchmarkSample(
                        sample_id=sample_id,
                        task_type=TaskType.LOD_ROBUSTNESS,
                        scene_id=sid,
                        lod_tier=tier,
                        view_ids=[v.view_id],
                        prompt=PromptPayload(
                            sample_id=sample_id,
                            task_type=TaskType.LOD_ROBUSTNESS,
                            instruction=(
                                f"Locate the '{obj.neutral_label}' in the image. "
                                "Return JSON with normalized 2D bounding box [x1, y1, x2, y2] in [0, 1]: "
                                '{"bbox": [x1, y1, x2, y2]}.'
                            ),
                            instruction_zh=(
                                f"在画面中定位「{obj.neutral_label_zh}」，返回归一化二维包围框 "
                                '{"bbox": [x1, y1, x2, y2]}（取值范围 0 到 1）。'
                            ),
                            image_files=[v.image_filename],
                            expected_json_schema={"bbox": ["float", "float", "float", "float"]},
                        ),
                        ground_truth={
                            "sub_task": "object_localization",
                            "pair_group": pair_group,
                            "object_id": obj.object_id,
                            "neutral_label": obj.neutral_label,
                            "neutral_label_zh": obj.neutral_label_zh,
                            "bbox_norm": obj.bbox_norm.model_dump(),
                            "visible_ratio": obj.visible_ratio,
                        },
                        metadata={"pair_group": pair_group, "triangles": v.triangles, "payload_bytes": v.payload_bytes},
                    )
                )

        close_vis_ids = [
            o.object_id
            for o in closeup_high.objects
            if o.admitted_as_target and o.bbox_norm and o.visible_center_norm
            and any(x.object_id == o.object_id and x.admitted_as_target for x in closeup_mid.objects)
            and any(x.object_id == o.object_id and x.admitted_as_target for x in closeup_low.objects)
        ]
        if close_vis_ids:
            target_oid = close_vis_ids[min(1, len(close_vis_ids) - 1)]
            pair_group = _det_id("lodgrp_clk", seed, f"{sid}:{target_oid}")
            for tier in (LodTier.HIGH, LodTier.MID, LodTier.LOW):
                v = close_by_lod[tier]
                obj = next(x for x in v.objects if x.object_id == target_oid)
                assert obj.bbox_norm and obj.visible_center_norm
                sample_id = _det_id("lod_clk", seed, f"{v.view_id}:{target_oid}")
                samples.append(
                    BenchmarkSample(
                        sample_id=sample_id,
                        task_type=TaskType.LOD_ROBUSTNESS,
                        scene_id=sid,
                        lod_tier=tier,
                        view_ids=[v.view_id],
                        prompt=PromptPayload(
                            sample_id=sample_id,
                            task_type=TaskType.LOD_ROBUSTNESS,
                            instruction=(
                                f"Predict a single normalized screen click coordinate (x, y) inside the '{obj.neutral_label}' "
                                '(x and y in [0, 1], top-left origin). Return JSON: {"x": float, "y": float}.'
                            ),
                            instruction_zh=(
                                f"请预测位于「{obj.neutral_label_zh}」可见区域内的归一化点击坐标 (x, y)"
                                '（范围 0 到 1，左上角为原点），返回 JSON：{"x": float, "y": float}。'
                            ),
                            image_files=[v.image_filename],
                            expected_json_schema={"x": "float", "y": "float"},
                        ),
                        ground_truth={
                            "sub_task": "click_grounding",
                            "pair_group": pair_group,
                            "object_id": obj.object_id,
                            "neutral_label": obj.neutral_label,
                            "neutral_label_zh": obj.neutral_label_zh,
                            "bbox_norm": obj.bbox_norm.model_dump(),
                            "center_norm": obj.visible_center_norm.model_dump(),
                            "visible_ratio": obj.visible_ratio,
                        },
                        metadata={"pair_group": pair_group, "triangles": v.triangles, "payload_bytes": v.payload_bytes},
                    )
                )

    # Task 6: Closed-Loop Multi-Step Navigation Episodes (2 episodes per scene: aligned + angled start)
    episodes: list[NavigationEpisodeSpec] = []
    for m in manifests:
        sid = m["scene_id"]
        nodes = nav_nodes_by_scene.get(sid, [])
        if len(nodes) < 2:
            continue
        goal_idx = len(nodes) - 1
        opt_dist = sum(
            euclidean_xz(nodes[i].position, nodes[i + 1].position) for i in range(goal_idx)
        )
        for start_hb in (-1, 1):
            ep_id = _det_id("ep", seed, f"{sid}:h{start_hb:+d}")
            # Optimal path = 1 turn to align (+0.15m) + forward edges + stop
            opt_path = round(opt_dist + (0.15 if start_hb != 0 else 0.0), 3)
            opt_steps = goal_idx + (1 if start_hb != 0 else 0) + 1
            episodes.append(
                NavigationEpisodeSpec(
                    episode_id=ep_id,
                    scene_id=sid,
                    lod_tier=LodTier.HIGH,
                    goal_description="Navigate from the entrance along the store corridor to the pickup/inspection window and stop.",
                    goal_description_zh="从门店入口沿通道导航至取餐/核验窗口并停下。",
                    start_node_index=0,
                    start_heading_bucket=start_hb,
                    goal_node_index=goal_idx,
                    optimal_path_m=max(0.5, opt_path),
                    optimal_steps=opt_steps,
                    max_steps=max(8, opt_steps + 5),
                    nodes=nodes,
                )
            )

    # 3. Strict Anti-Leakage Verification Gate (hard fail if anything leaked!)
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

    # Write deterministic SHA-256 manifest covering metadata + every opaque image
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
