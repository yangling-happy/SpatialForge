"""Unit tests for 3D-to-2D camera projection, occlusion/frustum/area filtering, and spatial relations."""

from __future__ import annotations

import numpy as np
import pytest

from spatialforge_bench.geometry import (
    compute_iou,
    compute_spatial_relation,
    compute_view_visibility,
    evaluate_target_admission,
    point_in_bbox,
    project_point_world_to_screen,
)
from spatialforge_bench.schemas import BBox2D, CameraPose, LodTier, ObjectVisibility, Point2D, Vec3


def _make_obj(oid: str, x: float, y: float, z: float, w: float, h: float, d: float, cat: str = "pickup") -> dict:
    return {
        "id": oid,
        "name": oid,
        "category": cat,
        "transform": {
            "position": {"x": x, "y": y, "z": z},
            "rotation_deg": {"x": 0.0, "y": 0.0, "z": 0.0},
            "scale": {"x": 1.0, "y": 1.0, "z": 1.0},
        },
        "bbox": {"width": w, "height": h, "depth": d},
    }


def test_pinhole_projection_left_center_right_and_behind_camera() -> None:
    cam = CameraPose(
        view_id="v0",
        scene_id="s0",
        lod_tier=LodTier.HIGH,
        position=Vec3(x=0.0, y=1.5, z=5.0),
        look_at=Vec3(x=0.0, y=1.5, z=0.0),
        fov_deg=50.0,
        width=640,
        height=400,
    )
    u_c, v_c, depth_c, in_c = project_point_world_to_screen(np.array([0.0, 1.5, 0.0]), cam)
    assert in_c
    assert abs(u_c - 0.5) < 1e-4
    assert abs(v_c - 0.5) < 1e-4
    assert abs(depth_c - 5.0) < 1e-4

    u_l, _, _, in_l = project_point_world_to_screen(np.array([-1.5, 1.5, 0.0]), cam)
    u_r, _, _, in_r = project_point_world_to_screen(np.array([1.5, 1.5, 0.0]), cam)
    assert in_l and in_r
    assert u_l < 0.5 < u_r

    _, _, depth_b, in_b = project_point_world_to_screen(np.array([0.0, 1.5, 8.0]), cam)
    assert not in_b and depth_b < 0


def test_occlusion_frustum_and_small_area_targets_are_rejected() -> None:
    cam = CameraPose(
        view_id="occ_test",
        scene_id="s0",
        lod_tier=LodTier.HIGH,
        position=Vec3(x=0.0, y=1.5, z=6.0),
        look_at=Vec3(x=0.0, y=1.0, z=0.0),
        fov_deg=45.0,
        width=640,
        height=400,
    )
    objs = [
        # Large opaque blocker directly in front of hidden_target
        _make_obj("front_wall", 0.0, 0.0, 2.0, 2.5, 2.6, 0.3, cat="storefront"),
        # Small target completely hidden behind front_wall
        _make_obj("hidden_target", 0.0, 0.2, 0.0, 0.8, 0.8, 0.5, cat="pickup"),
        # Clearly visible target to the right
        _make_obj("clear_target", 2.1, 0.0, 0.5, 1.0, 1.2, 0.8, cat="pickup"),
        # Target completely outside frustum (behind camera)
        _make_obj("behind_cam", 0.0, 0.0, 12.0, 1.0, 1.0, 1.0, cat="pickup"),
        # Tiny faraway target (< 18px / < 0.008 area), placed to the left of front_wall so it's unoccluded
        _make_obj("tiny_target", -3.8, 1.0, -5.0, 0.12, 0.12, 0.12, cat="signage"),
    ]
    vis = {o.object_id: o for o in compute_view_visibility(cam, objs, {})}

    assert vis["clear_target"].admitted_as_target
    assert vis["clear_target"].visible_ratio >= 0.6

    assert not vis["hidden_target"].admitted_as_target
    assert vis["hidden_target"].visible_ratio == 0.0
    assert vis["hidden_target"].occlusion_ratio == 1.0
    assert (vis["hidden_target"].rejection_reason or "").startswith("occluded")

    assert not vis["behind_cam"].admitted_as_target
    assert not vis["behind_cam"].in_frustum

    assert not vis["tiny_target"].admitted_as_target
    assert (vis["tiny_target"].rejection_reason or "").startswith(("area_too_small", "min_side"))


def test_spatial_relation_rejects_ambiguous_pairs_and_solves_clear_pairs() -> None:
    obj_left_near = ObjectVisibility(
        object_id="a",
        neutral_label="A",
        neutral_label_zh="A",
        category="pickup",
        in_frustum=True,
        visible_ratio=0.9,
        occlusion_ratio=0.1,
        bbox_norm=BBox2D(x1=0.1, y1=0.3, x2=0.3, y2=0.7),
        visible_center_norm=Point2D(x=0.2, y=0.5),
        camera_x_m=-1.8,
        depth_m=3.0,
        admitted_as_target=True,
    )
    obj_right_far = ObjectVisibility(
        object_id="b",
        neutral_label="B",
        neutral_label_zh="B",
        category="pickup",
        in_frustum=True,
        visible_ratio=0.9,
        occlusion_ratio=0.1,
        bbox_norm=BBox2D(x1=0.65, y1=0.3, x2=0.85, y2=0.7),
        visible_center_norm=Point2D(x=0.75, y=0.5),
        camera_x_m=1.9,
        depth_m=5.2,
        admitted_as_target=True,
    )
    obj_ambiguous = obj_left_near.model_copy(
        update={
            "object_id": "c",
            "visible_center_norm": Point2D(x=0.24, y=0.5),
            "camera_x_m": -1.6,
            "depth_m": 3.2,
        }
    )

    assert compute_spatial_relation(obj_left_near, obj_right_far, "horizontal") == "left"
    assert compute_spatial_relation(obj_right_far, obj_left_near, "horizontal") == "right"
    assert compute_spatial_relation(obj_left_near, obj_right_far, "depth") == "in_front_of"
    assert compute_spatial_relation(obj_right_far, obj_left_near, "depth") == "behind"

    assert compute_spatial_relation(obj_left_near, obj_ambiguous, "horizontal") is None
    assert compute_spatial_relation(obj_left_near, obj_ambiguous, "depth") is None


def test_iou_click_hit_and_admission_thresholds() -> None:
    box = BBox2D(x1=0.2, y1=0.2, x2=0.6, y2=0.6)
    assert compute_iou(box, box) == pytest.approx(1.0)
    assert compute_iou(box, BBox2D(x1=0.7, y1=0.7, x2=0.9, y2=0.9)) == 0.0
    assert compute_iou(box, BBox2D(x1=0.4, y1=0.2, x2=0.8, y2=0.6)) == pytest.approx(1.0 / 3.0, abs=1e-4)
    assert point_in_bbox(Point2D(x=0.4, y=0.4), box)
    assert not point_in_bbox(Point2D(x=0.1, y=0.4), box)

    admitted_bg, reason_bg = evaluate_target_admission("architecture", True, 0.9, box, 640, 400)
    assert not admitted_bg and reason_bg == "background_architecture_slab"
