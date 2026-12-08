"""3D AABB collision detection, surface grounding, and iterative layout solver.

Prevents typical LLM 3D layout failure modes:
1. Interpenetrating / clipping objects (AABB overlap on same elevation)
2. Floating or sinking objects (support surface grounding)
3. Out-of-room or off-table placements (bounds clamping)
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .schemas import PlannedObject, PlannedScene


@dataclass(frozen=True)
class AABB:
    min_x: float
    max_x: float
    min_y: float
    max_y: float
    min_z: float
    max_z: float

    @property
    def center_x(self) -> float:
        return 0.5 * (self.min_x + self.max_x)

    @property
    def center_z(self) -> float:
        return 0.5 * (self.min_z + self.max_z)

    def overlaps(self, other: AABB, eps: float = 1e-3) -> bool:
        return (
            self.min_x < other.max_x - eps
            and self.max_x > other.min_x + eps
            and self.min_y < other.max_y - eps
            and self.max_y > other.min_y + eps
            and self.min_z < other.max_z - eps
            and self.max_z > other.min_z + eps
        )

    def xz_penetration(self, other: AABB) -> tuple[float, float]:
        overlap_x = min(self.max_x, other.max_x) - max(self.min_x, other.min_x)
        overlap_z = min(self.max_z, other.max_z) - max(self.min_z, other.min_z)
        return overlap_x, overlap_z


@dataclass
class LayoutDiagnostics:
    collision_pairs: list[tuple[str, str]]
    floating_objects: list[str]
    out_of_bounds_objects: list[str]

    @property
    def collision_count(self) -> int:
        return len(self.collision_pairs)

    @property
    def validity_score(self) -> float:
        penalties = (
            self.collision_count * 0.25
            + len(self.floating_objects) * 0.20
            + len(self.out_of_bounds_objects) * 0.15
        )
        return round(max(0.0, 1.0 - penalties), 4)


def compute_object_aabb(obj: PlannedObject) -> AABB:
    """Compute world-space AABB assuming local origin sits at bottom-center (y=0)."""
    rad = math.radians(obj.transform.rotation_deg.y)
    cos_a = abs(math.cos(rad))
    sin_a = abs(math.sin(rad))

    sx = obj.bbox.width * abs(obj.transform.scale.x)
    sy = obj.bbox.height * abs(obj.transform.scale.y)
    sz = obj.bbox.depth * abs(obj.transform.scale.z)

    half_x = 0.5 * (sx * cos_a + sz * sin_a)
    half_z = 0.5 * (sx * sin_a + sz * cos_a)

    px = obj.transform.position.x
    py = obj.transform.position.y
    pz = obj.transform.position.z

    return AABB(
        min_x=px - half_x,
        max_x=px + half_x,
        min_y=py,
        max_y=py + sy,
        min_z=pz - half_z,
        max_z=pz + half_z,
    )


def diagnose_layout(scene: PlannedScene, eps: float = 0.015) -> LayoutDiagnostics:
    """Inspect a scene for AABB overlaps, floating objects, and room overflow."""
    aabbs: dict[str, AABB] = {obj.id: compute_object_aabb(obj) for obj in scene.objects}

    collisions: list[tuple[str, str]] = []
    floating: list[str] = []
    out_of_bounds: list[str] = []

    half_room_x = scene.room_bounds.width * 0.5
    half_room_z = scene.room_bounds.depth * 0.5

    for obj in scene.objects:
        box = aabbs[obj.id]
        # Grounding check
        if obj.support_surface == "floor":
            expected_y = 0.0
        elif obj.support_surface in aabbs:
            expected_y = aabbs[obj.support_surface].max_y
        else:
            expected_y = 0.0

        if abs(box.min_y - expected_y) > eps:
            floating.append(obj.id)

        # Bounds check
        if (
            box.min_x < -half_room_x - eps
            or box.max_x > half_room_x + eps
            or box.min_z < -half_room_z - eps
            or box.max_z > half_room_z + eps
            or box.max_y > scene.room_bounds.height + eps
        ):
            out_of_bounds.append(obj.id)

    objs = scene.objects
    for i in range(len(objs)):
        for j in range(i + 1, len(objs)):
            a, b = objs[i], objs[j]
            # Parent-child contact is allowed along the resting plane
            if a.support_surface == b.id or b.support_surface == a.id:
                continue
            if aabbs[a.id].overlaps(aabbs[b.id], eps=eps):
                collisions.append((a.id, b.id))

    return LayoutDiagnostics(
        collision_pairs=collisions,
        floating_objects=floating,
        out_of_bounds_objects=out_of_bounds,
    )


def _clamp_to_bounds(
    obj: PlannedObject,
    min_x: float,
    max_x: float,
    min_z: float,
    max_z: float,
    margin: float = 0.03,
) -> None:
    box = compute_object_aabb(obj)
    half_x = 0.5 * (box.max_x - box.min_x)
    half_z = 0.5 * (box.max_z - box.min_z)

    lo_x = min_x + half_x + margin
    hi_x = max_x - half_x - margin
    if lo_x <= hi_x:
        obj.transform.position.x = max(lo_x, min(hi_x, obj.transform.position.x))
    else:
        obj.transform.position.x = 0.5 * (min_x + max_x)

    lo_z = min_z + half_z + margin
    hi_z = max_z - half_z - margin
    if lo_z <= hi_z:
        obj.transform.position.z = max(lo_z, min(hi_z, obj.transform.position.z))
    else:
        obj.transform.position.z = 0.5 * (min_z + max_z)


def _topological_support_levels(objects: list[PlannedObject]) -> list[list[PlannedObject]]:
    """Group objects by support depth (0=floor, 1=on floor obj, 2=on riser/tray, ...)."""
    obj_by_id = {o.id: o for o in objects}
    depth_cache: dict[str, int] = {}

    def compute_depth(oid: str, visiting: set[str]) -> int:
        if oid in depth_cache:
            return depth_cache[oid]
        obj = obj_by_id[oid]
        parent = obj.support_surface
        if parent == "floor" or parent not in obj_by_id or parent in visiting:
            depth_cache[oid] = 0
            return 0
        visiting.add(oid)
        d = 1 + compute_depth(parent, visiting)
        visiting.discard(oid)
        depth_cache[oid] = d
        return d

    max_depth = 0
    for o in objects:
        d = compute_depth(o.id, set())
        max_depth = max(max_depth, d)

    levels: list[list[PlannedObject]] = [[] for _ in range(max_depth + 1)]
    for o in objects:
        levels[depth_cache[o.id]].append(o)
    return levels


def resolve_layout_collisions(
    scene: PlannedScene,
    max_iterations: int = 32,
    clearance: float = 0.04,
) -> tuple[PlannedScene, LayoutDiagnostics, LayoutDiagnostics]:
    """Resolve multi-tier nested grounding, bounds clamping, and AABB collisions.

    Supports arbitrary support DAG depths (e.g. floor -> workbench -> riser -> hero_asset).
    Returns (resolved_scene, diagnostics_before, diagnostics_after).
    """
    before = diagnose_layout(scene)
    resolved = scene.model_copy(deep=True)

    half_room_x = resolved.room_bounds.width * 0.5
    half_room_z = resolved.room_bounds.depth * 0.5

    obj_by_id: dict[str, PlannedObject] = {o.id: o for o in resolved.objects}
    levels = _topological_support_levels(resolved.objects)

    for depth, level_objs in enumerate(levels):
        if depth == 0:
            for obj in level_objs:
                obj.support_surface = "floor"
                obj.transform.position.y = 0.0
                _clamp_to_bounds(obj, -half_room_x, half_room_x, -half_room_z, half_room_z)
            _separate_group(
                level_objs,
                bounds=(-half_room_x, half_room_x, -half_room_z, half_room_z),
                max_iterations=max_iterations,
                clearance=clearance,
            )
            continue

        by_parent: dict[str, list[PlannedObject]] = {}
        for child in level_objs:
            by_parent.setdefault(child.support_surface, []).append(child)

        for parent_id, children in by_parent.items():
            parent = obj_by_id.get(parent_id)
            if parent is None:
                continue
            parent_box = compute_object_aabb(parent)
            for c in children:
                c.transform.position.y = round(parent_box.max_y, 4)
                _clamp_to_bounds(
                    c,
                    parent_box.min_x,
                    parent_box.max_x,
                    parent_box.min_z,
                    parent_box.max_z,
                    margin=0.02,
                )
            _separate_group(
                children,
                bounds=(
                    parent_box.min_x,
                    parent_box.max_x,
                    parent_box.min_z,
                    parent_box.max_z,
                ),
                max_iterations=max_iterations,
                clearance=clearance,
                margin=0.02,
            )

    # Round coordinates cleanly for reproducible JSON manifests
    for obj in resolved.objects:
        obj.transform.position.x = round(obj.transform.position.x, 4)
        obj.transform.position.y = round(obj.transform.position.y, 4)
        obj.transform.position.z = round(obj.transform.position.z, 4)

    after = diagnose_layout(resolved)
    return resolved, before, after


def _separate_group(
    objs: list[PlannedObject],
    bounds: tuple[float, float, float, float],
    max_iterations: int,
    clearance: float,
    margin: float = 0.03,
) -> None:
    min_x, max_x, min_z, max_z = bounds
    for _ in range(max_iterations):
        moved = False
        for i in range(len(objs)):
            for j in range(i + 1, len(objs)):
                a, b = objs[i], objs[j]
                box_a = compute_object_aabb(a)
                box_b = compute_object_aabb(b)
                if not box_a.overlaps(box_b, eps=1e-4):
                    continue

                ox, oz = box_a.xz_penetration(box_b)
                if ox <= 0 or oz <= 0:
                    continue

                # Push along the minimum penetration axis
                if ox <= oz:
                    sign = -1.0 if box_a.center_x <= box_b.center_x else 1.0
                    shift = 0.5 * (ox + clearance)
                    a.transform.position.x += sign * shift
                    b.transform.position.x -= sign * shift
                else:
                    sign = -1.0 if box_a.center_z <= box_b.center_z else 1.0
                    shift = 0.5 * (oz + clearance)
                    a.transform.position.z += sign * shift
                    b.transform.position.z -= sign * shift

                _clamp_to_bounds(a, min_x, max_x, min_z, max_z, margin=margin)
                _clamp_to_bounds(b, min_x, max_x, min_z, max_z, margin=margin)
                moved = True
        if not moved:
            break
