"""Deterministic 3D-to-2D camera projection, ray-AABB occlusion, visibility filtering, and spatial relations.

Uses exact Three.js right-handed Y-up camera conventions (+X right, +Y up, +Z toward viewer)
so headless Python calculations match WebGL2 Three.js captures cleanly.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from .schemas import BBox2D, CameraPose, ObjectVisibility, Point2D, Vec3

# Strict visibility & quality thresholds to prevent annotating occluded, truncated, or tiny targets
MIN_VISIBLE_RATIO = 0.45
MIN_BBOX_AREA_RATIO = 0.008
MAX_BBOX_AREA_RATIO = 0.72
MIN_BBOX_SIDE_PX = 18.0
NEAR_CLIP_M = 0.12
FAR_CLIP_M = 60.0

# Egocentric spatial relation separation margins (reject ambiguous borderline pairs)
MIN_LR_SCREEN_DELTA = 0.14
MIN_LR_CAM_X_M = 0.45
MIN_FB_DEPTH_DELTA_M = 0.70
MIN_FB_DEPTH_RATIO = 0.12

BACKGROUND_CATEGORIES = frozenset({"architecture"})


@dataclass(frozen=True)
class WorldAABB:
    object_id: str
    category: str
    min_pt: np.ndarray  # (3,)
    max_pt: np.ndarray  # (3,)
    is_transparent: bool = False

    @property
    def center(self) -> np.ndarray:
        return (self.min_pt + self.max_pt) * 0.5

    @property
    def size(self) -> np.ndarray:
        return self.max_pt - self.min_pt


def build_world_aabb(obj: dict[str, Any]) -> WorldAABB:
    """Compute world-space AABB matching SpatialForge scene.json bottom-centered convention."""
    pos = obj["transform"]["position"]
    rot = obj["transform"].get("rotation_deg", {"x": 0.0, "y": 0.0, "z": 0.0})
    scl = obj["transform"].get("scale", {"x": 1.0, "y": 1.0, "z": 1.0})
    bbox = obj["bbox"]

    hw = float(bbox["width"]) * abs(float(scl.get("x", 1.0))) * 0.5
    h = float(bbox["height"]) * abs(float(scl.get("y", 1.0)))
    hd = float(bbox["depth"]) * abs(float(scl.get("z", 1.0))) * 0.5

    # Local 8 corners (bottom-centered: y in [0, h])
    local_corners = np.array(
        [
            [-hw, 0.0, -hd],
            [hw, 0.0, -hd],
            [-hw, h, -hd],
            [hw, h, -hd],
            [-hw, 0.0, hd],
            [hw, 0.0, hd],
            [-hw, h, hd],
            [hw, h, hd],
        ],
        dtype=np.float64,
    )

    # Apply XYZ Euler rotation matching Three.js default 'XYZ' order
    rx = math.radians(float(rot.get("x", 0.0)))
    ry = math.radians(float(rot.get("y", 0.0)))
    rz = math.radians(float(rot.get("z", 0.0)))
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    mat_x = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    mat_y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    mat_z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    rot_mat = mat_x @ mat_y @ mat_z

    world_corners = (local_corners @ rot_mat.T) + np.array(
        [float(pos["x"]), float(pos["y"]), float(pos["z"])], dtype=np.float64
    )
    return WorldAABB(
        object_id=obj["id"],
        category=obj.get("category", "unknown"),
        min_pt=world_corners.min(axis=0),
        max_pt=world_corners.max(axis=0),
        is_transparent="glass" in str(obj.get("name", "")).lower(),
    )


def camera_basis(camera: CameraPose) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (eye, right, true_up, forward) orthonormal basis matching Three.js lookAt."""
    eye = np.array([camera.position.x, camera.position.y, camera.position.z], dtype=np.float64)
    target = np.array([camera.look_at.x, camera.look_at.y, camera.look_at.z], dtype=np.float64)
    forward = target - eye
    norm_f = float(np.linalg.norm(forward))
    if norm_f < 1e-8:
        forward = np.array([0.0, 0.0, -1.0], dtype=np.float64)
    else:
        forward = forward / norm_f

    world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    right = np.cross(forward, world_up)
    norm_r = float(np.linalg.norm(right))
    if norm_r < 1e-6:
        right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    else:
        right = right / norm_r
    true_up = np.cross(right, forward)
    return eye, right, true_up, forward


def world_to_camera(point: np.ndarray, camera: CameraPose) -> tuple[float, float, float]:
    """Transform a 3D world point to camera space (x_right, y_up, z_forward > 0 in front)."""
    eye, right, true_up, forward = camera_basis(camera)
    rel = point - eye
    return (
        float(np.dot(rel, right)),
        float(np.dot(rel, true_up)),
        float(np.dot(rel, forward)),
    )


def project_point_world_to_screen(
    point: np.ndarray, camera: CameraPose
) -> tuple[float, float, float, bool]:
    """Project a 3D world point into normalized screen space (u, v in [0,1], depth_m, in_frustum)."""
    xc, yc, zc = world_to_camera(point, camera)
    if zc <= NEAR_CLIP_M or zc >= FAR_CLIP_M:
        return (0.0, 0.0, zc, False)

    aspect = float(camera.width) / max(1.0, float(camera.height))
    fy = 1.0 / math.tan(math.radians(camera.fov_deg) * 0.5)
    fx = fy / aspect

    x_ndc = (xc / zc) * fx
    y_ndc = (yc / zc) * fy
    u = (x_ndc + 1.0) * 0.5
    v = (1.0 - y_ndc) * 0.5
    in_frustum = 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0
    return (u, v, zc, in_frustum)


def ray_aabb_intersect(
    origin: np.ndarray,
    direction: np.ndarray,
    aabb: WorldAABB,
    t_max: float,
) -> float | None:
    """Slab-method ray-AABB intersection; returns hit distance t in (1e-4, t_max) or None."""
    tmin = 1e-4
    tmax = t_max
    for axis in range(3):
        d = float(direction[axis])
        o = float(origin[axis])
        bmin = float(aabb.min_pt[axis])
        bmax = float(aabb.max_pt[axis])
        if abs(d) < 1e-9:
            if o < bmin or o > bmax:
                return None
        else:
            inv_d = 1.0 / d
            t1 = (bmin - o) * inv_d
            t2 = (bmax - o) * inv_d
            if t1 > t2:
                t1, t2 = t2, t1
            tmin = max(tmin, t1)
            tmax = min(tmax, t2)
            if tmin > tmax:
                return None
    if tmin < t_max:
        return tmin
    return None


def sample_aabb_surface_points(aabb: WorldAABB) -> np.ndarray:
    """Deterministic 27-point (3x3x3) grid on the object's world AABB (26 shell + center)."""
    xs = np.linspace(aabb.min_pt[0], aabb.max_pt[0], 3)
    ys = np.linspace(aabb.min_pt[1], aabb.max_pt[1], 3)
    zs = np.linspace(aabb.min_pt[2], aabb.max_pt[2], 3)
    grid = np.array([(x, y, z) for x in xs for y in ys for z in zs], dtype=np.float64)
    return grid


def evaluate_target_admission(
    category: str,
    in_frustum: bool,
    visible_ratio: float,
    bbox: BBox2D | None,
    width_px: int,
    height_px: int,
    allow_architecture: bool = False,
) -> tuple[bool, str | None]:
    """Apply strict visibility, frustum, occlusion, and area guardrails to prevent bad GT labels."""
    if not allow_architecture and category in BACKGROUND_CATEGORIES:
        return False, "background_architecture_slab"
    if not in_frustum:
        return False, "outside_camera_frustum"
    if visible_ratio < MIN_VISIBLE_RATIO:
        return False, f"occluded_visible_ratio_{visible_ratio:.2f}"
    if bbox is None:
        return False, "no_visible_projected_bbox"
    area = bbox.area
    if area < MIN_BBOX_AREA_RATIO:
        return False, f"area_too_small_{area:.4f}"
    if area > MAX_BBOX_AREA_RATIO:
        return False, f"area_too_large_{area:.4f}"
    w_px = bbox.width * width_px
    h_px = bbox.height * height_px
    if min(w_px, h_px) < MIN_BBOX_SIDE_PX:
        return False, f"min_side_too_small_{min(w_px, h_px):.1f}px"
    return True, None


def compute_view_visibility(
    camera: CameraPose,
    scene_objects: list[dict[str, Any]],
    neutral_labels: dict[str, tuple[str, str]],
) -> list[ObjectVisibility]:
    """Pure-Python deterministic projection & Ray-AABB occlusion check for all scene objects."""
    aabbs = [build_world_aabb(o) for o in scene_objects]
    eye = np.array([camera.position.x, camera.position.y, camera.position.z], dtype=np.float64)
    results: list[ObjectVisibility] = []

    for obj, aabb in zip(scene_objects, aabbs):
        oid = obj["id"]
        label_en, label_zh = neutral_labels.get(oid, (obj.get("name", oid), obj.get("name", oid)))
        samples = sample_aabb_surface_points(aabb)
        xc, yc, zc = world_to_camera(aabb.center, camera)

        in_frustum_pts: list[tuple[float, float]] = []
        visible_pts: list[tuple[float, float]] = []

        for pt in samples:
            u, v, depth_m, in_f = project_point_world_to_screen(pt, camera)
            if not in_f:
                continue
            in_frustum_pts.append((u, v))
            ray_vec = pt - eye
            dist = float(np.linalg.norm(ray_vec))
            if dist < 1e-6:
                continue
            ray_dir = ray_vec / dist

            occluded = False
            for other in aabbs:
                if other.object_id == oid or other.is_transparent:
                    continue
                # Floor slab sits below objects and shouldn't self-occlude objects resting on top
                if other.category == "architecture" and other.size[1] < 0.45:
                    continue
                hit_t = ray_aabb_intersect(eye, ray_dir, other, t_max=dist - 0.08)
                if hit_t is not None:
                    occluded = True
                    break
            if not occluded:
                visible_pts.append((u, v))

        total_pts = len(samples)
        in_frustum_ratio = len(in_frustum_pts) / max(1, total_pts)
        in_frustum = in_frustum_ratio >= 0.25 and zc > NEAR_CLIP_M
        visible_ratio = len(visible_pts) / max(1, total_pts) if in_frustum else 0.0

        bbox_norm: BBox2D | None = None
        bbox_px: list[int] | None = None
        visible_center: Point2D | None = None
        if visible_pts:
            us = [p[0] for p in visible_pts]
            vs = [p[1] for p in visible_pts]
            x1 = max(0.0, min(1.0, min(us)))
            y1 = max(0.0, min(1.0, min(vs)))
            x2 = max(0.0, min(1.0, max(us)))
            y2 = max(0.0, min(1.0, max(vs)))
            bbox_norm = BBox2D(x1=x1, y1=y1, x2=x2, y2=y2)
            bbox_px = [
                int(round(x1 * camera.width)),
                int(round(y1 * camera.height)),
                int(round(x2 * camera.width)),
                int(round(y2 * camera.height)),
            ]
            visible_center = Point2D(
                x=float(np.mean(us)),
                y=float(np.mean(vs)),
            )

        admitted, reason = evaluate_target_admission(
            category=obj.get("category", "unknown"),
            in_frustum=in_frustum,
            visible_ratio=visible_ratio,
            bbox=bbox_norm,
            width_px=camera.width,
            height_px=camera.height,
        )

        results.append(
            ObjectVisibility(
                object_id=oid,
                neutral_label=label_en,
                neutral_label_zh=label_zh,
                category=obj.get("category", "unknown"),
                in_frustum=in_frustum,
                visible_ratio=round(visible_ratio, 4),
                occlusion_ratio=round(1.0 - visible_ratio, 4),
                bbox_norm=bbox_norm,
                bbox_px=bbox_px,
                area_ratio=round(bbox_norm.area, 5) if bbox_norm else 0.0,
                visible_center_norm=visible_center,
                camera_x_m=round(xc, 4),
                camera_y_m=round(yc, 4),
                depth_m=round(zc, 4),
                admitted_as_target=admitted,
                rejection_reason=reason,
            )
        )
    return results


def compute_spatial_relation(
    obj_a: ObjectVisibility,
    obj_b: ObjectVisibility,
    axis: str,
) -> str | None:
    """Compute unambiguous egocentric spatial relation of obj_a relative to obj_b.

    axis == 'horizontal': returns 'left' or 'right' (None if ambiguous).
    axis == 'depth': returns 'in_front_of' (nearer to camera) or 'behind' (farther), or None.
    """
    if not (obj_a.admitted_as_target and obj_b.admitted_as_target):
        return None
    if obj_a.visible_center_norm is None or obj_b.visible_center_norm is None:
        return None

    if axis == "horizontal":
        du = obj_a.visible_center_norm.x - obj_b.visible_center_norm.x
        dx = obj_a.camera_x_m - obj_b.camera_x_m
        if abs(du) < MIN_LR_SCREEN_DELTA or abs(dx) < MIN_LR_CAM_X_M:
            return None
        # Ensure screen horizontal direction agrees with 3D camera-X direction
        if du < 0 and dx < 0:
            return "left"
        if du > 0 and dx > 0:
            return "right"
        return None

    if axis == "depth":
        dz = obj_a.depth_m - obj_b.depth_m
        min_d = max(0.25, min(obj_a.depth_m, obj_b.depth_m))
        if abs(dz) < MIN_FB_DEPTH_DELTA_M or (abs(dz) / min_d) < MIN_FB_DEPTH_RATIO:
            return None
        return "in_front_of" if dz < 0 else "behind"

    raise ValueError(f"Unsupported spatial axis: {axis}")


def compute_iou(box_a: BBox2D | list[float], box_b: BBox2D | list[float]) -> float:
    """Compute exact 2D Intersection over Union in [0, 1]."""
    ax1, ay1, ax2, ay2 = (box_a.x1, box_a.y1, box_a.x2, box_a.y2) if isinstance(box_a, BBox2D) else box_a
    bx1, by1, bx2, by2 = (box_b.x1, box_b.y1, box_b.x2, box_b.y2) if isinstance(box_b, BBox2D) else box_b

    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    if union <= 1e-12:
        return 0.0
    return max(0.0, min(1.0, inter / union))


def point_in_bbox(point: Point2D | tuple[float, float], bbox: BBox2D | list[float]) -> bool:
    px, py = (point.x, point.y) if isinstance(point, Point2D) else point
    x1, y1, x2, y2 = (bbox.x1, bbox.y1, bbox.x2, bbox.y2) if isinstance(bbox, BBox2D) else bbox
    return x1 <= px <= x2 and y1 <= py <= y2


def point_distance(p1: Point2D | tuple[float, float], p2: Point2D | tuple[float, float]) -> float:
    x1, y1 = (p1.x, p1.y) if isinstance(p1, Point2D) else p1
    x2, y2 = (p2.x, p2.y) if isinstance(p2, Point2D) else p2
    return math.hypot(x1 - x2, y1 - y2)


def heading_deg_between(pos: Vec3, target: Vec3) -> float:
    """Yaw angle in degrees in XZ plane (0 deg = -Z forward, +90 = +X right)."""
    dx = target.x - pos.x
    dz = target.z - pos.z
    return math.degrees(math.atan2(dx, -dz)) % 360.0


def look_at_from_heading(pos: Vec3, heading_deg: float, dist_m: float = 4.0, look_y_offset: float = -0.18) -> Vec3:
    rad = math.radians(heading_deg)
    return Vec3(
        x=round(pos.x + math.sin(rad) * dist_m, 4),
        y=round(max(0.2, pos.y + look_y_offset), 4),
        z=round(pos.z - math.cos(rad) * dist_m, 4),
    )
