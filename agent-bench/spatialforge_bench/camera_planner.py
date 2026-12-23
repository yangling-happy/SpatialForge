"""Deterministic camera planning, scene manifest loading, and visibility parsing for Agent Bench."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .anti_leakage import neutral_label_for
from .geometry import (
    evaluate_target_admission,
    heading_deg_between,
    look_at_from_heading,
)
from .schemas import (
    BBox2D,
    CameraPose,
    LodTier,
    NavigationNode,
    ObjectVisibility,
    Point2D,
    Vec3,
)

DEFAULT_WIDTH = 640
DEFAULT_HEIGHT = 400


def load_spatialforge_scenes(docs_dir: Path, scene_filter: list[str] | None = None) -> list[dict[str, Any]]:
    """Load SpatialForge store manifests from `docs/scenes/catalog.json`."""
    catalog_path = docs_dir / "scenes" / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    manifests: list[dict[str, Any]] = []
    for entry in catalog["scenes"]:
        sid = entry["scene_id"]
        if scene_filter and sid not in scene_filter:
            continue
        m_path = docs_dir / entry["manifest_url"]
        manifests.append(json.loads(m_path.read_text(encoding="utf-8")))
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

        raw_wps = m.get("navigation_route", {}).get("waypoints", [])
        selected_wps = [raw_wps[0], raw_wps[1], raw_wps[-2], raw_wps[-1]] if len(raw_wps) > 4 else list(raw_wps)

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


def render_geometric_fallback_png(camera: CameraPose, objects: list[ObjectVisibility]) -> bytes:
    """Fast deterministic synthetic projection image used ONLY when WebGL capture isn't supplied."""
    img = Image.new("RGB", (camera.width, camera.height), (20, 24, 32))
    draw = ImageDraw.Draw(img)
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


def parse_threejs_capture_objects(
    raw_objs: list[dict[str, Any]],
    scene_objects_by_id: dict[str, dict[str, Any]],
    width: int,
    height: int,
) -> list[ObjectVisibility]:
    """Convert raw Three.js raycast capture metadata into strictly admitted ObjectVisibility records."""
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
