"""Last-100m indoor/alley delivery route planner with 3D turn hints."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from spatial_forge.contracts_loader import load_archetype_specs

from .store_repo import (
    MCP_APP_RESOURCE_URI,
    SpatialForgeAPIError,
    build_mcp_app_url,
    build_store_deep_link,
    load_scene_manifest,
    resolve_docs_dir,
)


def _turn_hint(prev_pos: dict[str, float], cur_pos: dict[str, float], next_pos: dict[str, float]) -> str:
    dx1 = cur_pos.get("x", 0.0) - prev_pos.get("x", 0.0)
    dz1 = cur_pos.get("z", 0.0) - prev_pos.get("z", 0.0)
    dx2 = next_pos.get("x", 0.0) - cur_pos.get("x", 0.0)
    dz2 = next_pos.get("z", 0.0) - cur_pos.get("z", 0.0)
    n1 = math.hypot(dx1, dz1)
    n2 = math.hypot(dx2, dz2)
    if n1 < 1e-4 or n2 < 1e-4:
        return "straight"
    dot = max(-1.0, min(1.0, (dx1 * dx2 + dz1 * dz2) / (n1 * n2)))
    ang = math.degrees(math.acos(dot))
    if ang < 22.0:
        return "straight"
    cross = dx1 * dz2 - dz1 * dx2
    return "turn_right" if cross > 0 else "turn_left"


def plan_last100m_route(
    scene_id: str,
    docs_dir: Path | str | None = None,
    *,
    start_step: int = 1,
    lod: str = "low",
    mode: str = "rider",
) -> dict[str, Any]:
    """Plan step-by-step last-100m indoor/alley route with 3D turn hints and payload budgets."""
    root_docs = resolve_docs_dir(docs_dir)
    manifest = load_scene_manifest(root_docs, scene_id)
    if lod not in ("high", "mid", "low"):
        raise SpatialForgeAPIError(f"Invalid lod '{lod}'. Expected high, mid, or low.")
    if mode not in ("rider", "consumer"):
        raise SpatialForgeAPIError(f"Invalid mode '{mode}'. Expected rider or consumer.")

    route = manifest.get("navigation_route", {})
    waypoints = sorted(route.get("waypoints", []), key=lambda w: int(w.get("step_index", 0)))
    if not waypoints:
        raise SpatialForgeAPIError(f"Store '{scene_id}' has no navigation waypoints.")

    start_idx = max(0, min(len(waypoints) - 1, int(start_step) - 1))
    sliced = waypoints[start_idx:]
    start_dist = float(sliced[0].get("distance_from_start_m", 0.0))
    total_dist = float(waypoints[-1].get("distance_from_start_m", 0.0))
    remaining_m = round(max(0.0, total_dist - start_dist), 2)
    est_walk_sec = max(5, round(remaining_m / 1.15))

    steps: list[dict[str, Any]] = []
    for idx, wp in enumerate(sliced):
        abs_idx = start_idx + idx
        if abs_idx == 0 or abs_idx >= len(waypoints) - 1:
            maneuver = "arrive_pickup" if abs_idx == len(waypoints) - 1 else "enter"
        else:
            maneuver = _turn_hint(
                waypoints[abs_idx - 1].get("position", {}),
                wp.get("position", {}),
                waypoints[abs_idx + 1].get("position", {}),
            )
        steps.append(
            {
                "step_index": wp.get("step_index", abs_idx + 1),
                "id": wp.get("id", f"wp_{abs_idx + 1}"),
                "label": wp.get("label", ""),
                "instruction": wp.get("instruction", ""),
                "zone": wp.get("zone", "corridor"),
                "maneuver": maneuver,
                "distance_from_start_m": wp.get("distance_from_start_m", 0.0),
                "position": wp.get("position", {}),
                "look_at": wp.get("look_at", {}),
            }
        )

    low_bytes = sum(
        int(o.get("lods", {}).get(lod, {}).get("size_bytes", 0)) for o in manifest.get("objects", [])
    )
    weak_max_kb = float(load_archetype_specs()["weak_signal_max_low_kb"])
    meta = manifest.get("store_meta", {})
    return {
        "scene_id": manifest["scene_id"],
        "store_name": meta.get("store_name_zh") or meta.get("store_name") or manifest.get("title", ""),
        "floor_tag": meta.get("floor_tag", ""),
        "pickup_window_code": meta.get("pickup_window_code", ""),
        "mode": mode,
        "lod": lod,
        "payload_kb": round(low_bytes / 1024.0, 1),
        "weak_signal_safe": (low_bytes / 1024.0) <= weak_max_kb,
        "start_step": start_idx + 1,
        "total_steps": len(waypoints),
        "remaining_distance_m": remaining_m,
        "estimated_walk_sec": est_walk_sec,
        "steps": steps,
        "deep_link": build_store_deep_link(manifest["scene_id"], mode=mode, lod=lod),
        "mcp_app_url": build_mcp_app_url(manifest["scene_id"], mode=mode, lod=lod),
        "viewer_resource_uri": MCP_APP_RESOURCE_URI,
    }
