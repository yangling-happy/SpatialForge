"""Shared agent-facing SpatialForge domain API used by both Agent-Native CLI and MCP Server.

Keeps tool schemas minimal and responses compact, deterministic, and strictly typed so
CLI inner-loop agents and MCP outer-loop hosts share a single source of truth.
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from spatial_forge.blueprint_builder import onboard_store
from spatial_forge.schemas import StoreArchetype, StoreBlueprint

PAGES_BASE_URL = "https://yangling-happy.github.io/SpatialForge"
MCP_APP_RESOURCE_URI = "ui://spatialforge/store-viewer"

_VALID_SCENE_ID_RE = re.compile(r"^[a-z0-9_]{2,48}$")
_VALID_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

# Budgets aligned with gateway-go/internal/server/blueprint.go & contracts/blueprint-validation.schema.json
_ARCHETYPE_BUDGETS: dict[str, dict[str, float]] = {
    "urban_village_street": {"high_tris": 96000, "high_kb": 1980.0, "mid_kb": 890.0, "low_kb": 380.0},
    "underground_mall_b1": {"high_tris": 68000, "high_kb": 1020.0, "mid_kb": 480.0, "low_kb": 225.0},
    "hutong_courtyard": {"high_tris": 138000, "high_kb": 2240.0, "mid_kb": 1120.0, "low_kb": 590.0},
    "mall_open_kitchen": {"high_tris": 112000, "high_kb": 1860.0, "mid_kb": 780.0, "low_kb": 345.0},
}

_CORE_FIXTURE_AABBS: tuple[tuple[str, float, float, float, float, float, float], ...] = (
    ("main_storefront", -2.32, 2.32, 0.20, 3.35, -2.22, 0.12),
    ("open_kitchen_counter", -2.04, -0.26, 0.20, 1.92, 0.36, 1.08),
    ("pickup_station", 0.64, 1.80, 0.20, 1.62, 0.41, 1.03),
    ("entry_landmark", -2.71, -1.99, 0.20, 2.02, 1.39, 1.85),
    ("culinary_equipment", -2.92, -2.12, 0.20, 1.52, 0.37, 0.99),
    ("courtyard_seating", 1.41, 2.83, 0.20, 1.28, 1.21, 1.89),
)


class SpatialForgeAPIError(ValueError):
    """Raised when an invalid scene_id, blueprint, or argument is supplied."""


def resolve_repo_root(docs_dir: Path | None = None) -> Path:
    if docs_dir is not None:
        resolved = docs_dir.resolve()
        if resolved.name == "docs":
            return resolved.parent
        return resolved
    env_root = os.environ.get("SPATIALFORGE_REPO_ROOT")
    if env_root:
        return Path(env_root).resolve()
    # cloud/spatial_forge/agent_api.py -> repo root is 3 levels up
    return Path(__file__).resolve().parents[2]


def resolve_docs_dir(docs_dir: Path | str | None = None) -> Path:
    if docs_dir is not None:
        return Path(docs_dir).resolve()
    env_docs = os.environ.get("SPATIALFORGE_DOCS_DIR")
    if env_docs:
        return Path(env_docs).resolve()
    return resolve_repo_root() / "docs"


def _validate_scene_id(scene_id: str) -> str:
    clean = str(scene_id or "").strip()
    if not clean or not _VALID_SCENE_ID_RE.match(clean):
        raise SpatialForgeAPIError(
            f"Invalid scene_id '{scene_id}'. Expected lowercase alphanumeric/underscore (2..48 chars)."
        )
    return clean


def _load_catalog(docs_dir: Path) -> dict[str, Any]:
    path = docs_dir / "scenes" / "catalog.json"
    if not path.exists():
        raise SpatialForgeAPIError(f"Store catalog not found at {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _load_scene_manifest(docs_dir: Path, scene_id: str) -> dict[str, Any]:
    clean = _validate_scene_id(scene_id)
    path = docs_dir / "scenes" / clean / "scene.json"
    if not path.exists():
        raise SpatialForgeAPIError(f"Store scene '{clean}' not found.")
    return json.loads(path.read_text(encoding="utf-8"))


def build_store_deep_link(
    scene_id: str,
    *,
    mode: str = "rider",
    lod: str = "low",
    lang: str = "zh-CN",
    base_url: str = PAGES_BASE_URL,
) -> str:
    params = urlencode({"scene": scene_id, "mode": mode, "lod": lod, "lang": lang})
    return f"{base_url.rstrip('/')}/?{params}"


def build_mcp_app_url(
    scene_id: str,
    *,
    mode: str = "rider",
    lod: str = "low",
    lang: str = "zh-CN",
    base_url: str = PAGES_BASE_URL,
) -> str:
    params = urlencode({"scene": scene_id, "mode": mode, "lod": lod, "lang": lang})
    return f"{base_url.rstrip('/')}/mcp-app/store-viewer.html?{params}"


def list_stores(
    docs_dir: Path | str | None = None,
    *,
    scene_type: str | None = None,
) -> dict[str, Any]:
    """Tool 1: List registered 3D stores with compact LOD telemetry, hygiene scores, and links."""
    root_docs = resolve_docs_dir(docs_dir)
    catalog = _load_catalog(root_docs)
    items: list[dict[str, Any]] = []
    for entry in catalog.get("scenes", []):
        stype = entry.get("scene_type", "synthetic_store")
        if scene_type and stype != scene_type:
            continue
        sid = entry["scene_id"]
        meta = entry.get("store_meta", {})
        bench = entry.get("benchmark", {})
        high_kb = round(bench.get("high_total_bytes", 0) / 1024.0, 1)
        mid_kb = round(bench.get("mid_total_bytes", 0) / 1024.0, 1)
        low_kb = round(bench.get("low_total_bytes", 0) / 1024.0, 1)
        items.append(
            {
                "scene_id": sid,
                "scene_type": stype,
                "store_name": meta.get("store_name") or entry.get("title", sid),
                "store_name_zh": meta.get("store_name_zh") or entry.get("short_name", sid),
                "floor_tag": meta.get("floor_tag", ""),
                "pickup_window_code": meta.get("pickup_window_code", ""),
                "hygiene_grade": meta.get("hygiene_grade", "A"),
                "hygiene_score": meta.get("hygiene_score", 95),
                "avg_pickup_sec": meta.get("avg_pickup_sec", 30),
                "object_count": entry.get("object_count", 0),
                "source_bvid": entry.get("source_bvid"),
                "lod_kb": {
                    "high": high_kb,
                    "mid": mid_kb,
                    "low": low_kb,
                    "low_reduction_pct": bench.get("low_size_reduction_pct", 0.0),
                },
                "collisions_after_solver": bench.get("collisions_after_solver", 0),
                "deep_link": build_store_deep_link(sid),
                "mcp_app_url": build_mcp_app_url(sid),
            }
        )
    return {
        "total": len(items),
        "stores": items,
    }


def inspect_store_spatial(
    scene_id: str,
    docs_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Tool 2: Inspect a store's 3D room bounds, landmarks/objects, open-kitchen audit, and keyframes."""
    root_docs = resolve_docs_dir(docs_dir)
    manifest = _load_scene_manifest(root_docs, scene_id)
    objects_summary = []
    for obj in manifest.get("objects", []):
        lods = obj.get("lods", {})
        objects_summary.append(
            {
                "id": obj["id"],
                "name": obj.get("name", obj["id"]),
                "category": obj.get("category", "fixture"),
                "position": obj.get("transform", {}).get("position", {"x": 0, "y": 0, "z": 0}),
                "bbox": obj.get("bbox", {}),
                "tags": obj.get("tags", []),
                "low_bytes": lods.get("low", {}).get("size_bytes", 0),
                "high_bytes": lods.get("high", {}).get("size_bytes", 0),
            }
        )

    audit_items = [
        {
            "id": a.get("id", ""),
            "area_name": a.get("area_name", ""),
            "status": a.get("status", "verified"),
            "score": a.get("score", 95),
            "summary": a.get("summary", ""),
            "target_object_id": a.get("target_object_id"),
            "camera_position": a.get("camera_position"),
        }
        for a in manifest.get("kitchen_audit", [])
    ]

    keyframes = [
        {
            "id": kf.get("id", ""),
            "label": kf.get("label", ""),
            "image_url": kf.get("image_url", ""),
            "target_object_id": kf.get("target_object_id"),
            "vlm_note": kf.get("vlm_note", ""),
        }
        for kf in manifest.get("source_keyframes", [])
    ]

    return {
        "scene_id": manifest["scene_id"],
        "scene_type": manifest.get("scene_type", "synthetic_store"),
        "title": manifest.get("title", ""),
        "lighting": manifest.get("lighting", "studio"),
        "source_bvid": manifest.get("source_bvid"),
        "faces_blurred_total": manifest.get("faces_blurred_total"),
        "room_bounds": manifest.get("room_bounds", {}),
        "store_meta": manifest.get("store_meta", {}),
        "object_count": len(objects_summary),
        "objects": objects_summary,
        "kitchen_audit": audit_items,
        "source_keyframes": keyframes,
        "deep_link": build_store_deep_link(manifest["scene_id"]),
        "mcp_app_url": build_mcp_app_url(manifest["scene_id"]),
    }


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
    """Tool 3: Plan step-by-step last-100m indoor/alley delivery route with 3D turn hints."""
    root_docs = resolve_docs_dir(docs_dir)
    manifest = _load_scene_manifest(root_docs, scene_id)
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
    walking_speed_mps = 1.15
    est_walk_sec = max(5, round(remaining_m / walking_speed_mps))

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
    meta = manifest.get("store_meta", {})
    return {
        "scene_id": manifest["scene_id"],
        "store_name": meta.get("store_name_zh") or meta.get("store_name") or manifest.get("title", ""),
        "floor_tag": meta.get("floor_tag", ""),
        "pickup_window_code": meta.get("pickup_window_code", ""),
        "mode": mode,
        "lod": lod,
        "payload_kb": round(low_bytes / 1024.0, 1),
        "weak_signal_safe": (low_bytes / 1024.0) <= 650.0,
        "start_step": start_idx + 1,
        "total_steps": len(waypoints),
        "remaining_distance_m": remaining_m,
        "estimated_walk_sec": est_walk_sec,
        "steps": steps,
        "deep_link": build_store_deep_link(manifest["scene_id"], mode=mode, lod=lod),
        "mcp_app_url": build_mcp_app_url(manifest["scene_id"], mode=mode, lod=lod),
        "viewer_resource_uri": MCP_APP_RESOURCE_URI,
    }


def _boxes_overlap(
    a: tuple[str, float, float, float, float, float, float],
    b: tuple[str, float, float, float, float, float, float],
) -> bool:
    eps = 1e-3
    return (
        a[1] < b[2] - eps
        and a[2] > b[1] + eps
        and a[3] < b[4] - eps
        and a[4] > b[3] + eps
        and a[5] < b[6] - eps
        and a[6] > b[5] + eps
    )


def validate_store_blueprint(blueprint_data: dict[str, Any]) -> dict[str, Any]:
    """Tool 4: Validate a StoreBlueprint dict against SpatialForge contracts & AABB collision rules."""
    if not isinstance(blueprint_data, dict):
        raise SpatialForgeAPIError("blueprint must be a JSON object")

    errors: list[str] = []
    archetype = str(blueprint_data.get("archetype", "")).strip()
    budget = _ARCHETYPE_BUDGETS.get(archetype)
    if budget is None:
        errors.append(
            "archetype must be one of urban_village_street, underground_mall_b1, hutong_courtyard, mall_open_kitchen"
        )

    store_name = str(blueprint_data.get("store_name", "") or "").strip()
    store_name_zh = str(blueprint_data.get("store_name_zh", "") or "").strip()
    if not store_name and not store_name_zh:
        errors.append("store_name is required")

    signage = str(blueprint_data.get("signage_text", "") or "").strip()
    if not signage:
        errors.append("signage_text is required")

    pickup = str(blueprint_data.get("pickup_window_code", "") or "").strip()
    if not pickup:
        errors.append("pickup_window_code is required")

    scene_id = str(blueprint_data.get("scene_id", "") or "").strip()
    if scene_id and not _VALID_SCENE_ID_RE.match(scene_id):
        errors.append("scene_id must match ^[a-z0-9_]{2,48}$")

    primary_color = str(blueprint_data.get("primary_color", "") or "").strip()
    if primary_color and not _VALID_HEX_COLOR_RE.match(primary_color):
        errors.append("primary_color must be a 6-digit hex color like #167644")

    waypoints = blueprint_data.get("waypoints") or []
    if not isinstance(waypoints, list) or len(waypoints) < 3:
        errors.append("at least 3 navigation waypoints are required")
    else:
        for i, wp in enumerate(waypoints):
            if not isinstance(wp, dict) or not str(wp.get("label", "")).strip() or not str(
                wp.get("instruction", "")
            ).strip():
                errors.append(f"waypoint #{i + 1} requires both label and instruction")

    audit_items = blueprint_data.get("audit_items") or []
    if isinstance(audit_items, list):
        for i, item in enumerate(audit_items):
            if not isinstance(item, dict) or not str(item.get("area_name", "")).strip():
                errors.append(f"audit item #{i + 1} requires area_name")
                continue
            score = item.get("score", 95)
            if not isinstance(score, (int, float)) or score < 0 or score > 100:
                errors.append(f"audit item #{i + 1} score must be within 0..100")

    # Deterministic AABB fixture + custom hero-prop collision pre-check
    boxes = list(_CORE_FIXTURE_AABBS)
    hero_props = blueprint_data.get("hero_props") or []
    if isinstance(hero_props, list):
        for i, hp in enumerate(hero_props):
            if not isinstance(hp, dict):
                continue
            ht = float(hp.get("target_height_m", 1.0) or 1.0)
            if ht <= 0:
                ht = 1.0
            half_w = max(0.22, ht * 0.32)
            pos = hp.get("position") or {}
            px = float(pos.get("x", 0.0) or 0.0)
            py = float(pos.get("y", 0.0) or 0.0)
            pz = float(pos.get("z", 0.0) or 0.0)
            hid = str(hp.get("id", "") or "").strip() or f"hero_{i + 1}"
            boxes.append((hid, px - half_w, px + half_w, 0.20 + py, 0.20 + py + ht, pz - half_w, pz + half_w))

    collision_pairs: list[str] = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if _boxes_overlap(boxes[i], boxes[j]):
                collision_pairs.append(f"{boxes[i][0]} <-> {boxes[j][0]}")

    if errors:
        return {
            "valid": False,
            "errors": errors,
            "collisions_detected": len(collision_pairs),
            "collision_pairs": collision_pairs,
        }

    assert budget is not None
    hero_count = len(hero_props) if isinstance(hero_props, list) else 0
    hero_extra_kb = hero_count * 185.0
    high_kb = round(budget["high_kb"] + hero_extra_kb, 1)
    mid_kb = round(budget["mid_kb"] + hero_extra_kb * 0.42, 1)
    low_kb = round(budget["low_kb"] + hero_extra_kb * 0.18, 1)
    mid_sav = round((1.0 - mid_kb / high_kb) * 100.0, 1)
    low_sav = round((1.0 - low_kb / high_kb) * 100.0, 1)

    display_name = store_name_zh or store_name
    floor_tag = str(blueprint_data.get("floor_tag", "") or "").strip()
    onboard_cmd = (
        f'make onboard VIDEO=path/to/store.mp4 NAME="{display_name}" '
        f'SIGNAGE="{signage}" ARCHETYPE={archetype} FLOOR="{floor_tag}" PICKUP="{pickup}"'
    )

    return {
        "valid": True,
        "archetype": archetype,
        "object_count": 8 + hero_count,
        "collisions_detected": len(collision_pairs),
        "collision_pairs": collision_pairs,
        "auto_solver_guaranteed": True,
        "estimated_lod": {
            "high_triangles": int(budget["high_tris"]) + hero_count * 6500,
            "low_triangles": int(budget["high_tris"] * 0.18) + hero_count * 1100,
            "high_kb": high_kb,
            "mid_kb": mid_kb,
            "low_kb": low_kb,
            "mid_savings_pct": mid_sav,
            "low_savings_pct": low_sav,
            "weak_signal_safe": low_kb <= 650.0,
        },
        "recommended_command": onboard_cmd,
    }


def onboard_store_action(
    docs_dir: Path | str | None = None,
    *,
    blueprint: dict[str, Any] | None = None,
    video_path: str | None = None,
    name: str | None = None,
    archetype: str = StoreArchetype.URBAN_VILLAGE_STREET.value,
    signage: str | None = None,
    floor: str | None = None,
    pickup: str = "A01",
    dry_run: bool = True,
    out_docs_dir: Path | str | None = None,
    enable_draco: bool = False,
) -> dict[str, Any]:
    """Tool 5: Dry-run validate or execute full parametric 3-tier LOD 3D store onboarding."""
    if blueprint is not None:
        validation = validate_store_blueprint(blueprint)
        if not validation.get("valid"):
            return {"dry_run": dry_run, "status": "validation_failed", "validation": validation}
        bp_payload = dict(blueprint)
        if not bp_payload.get("store_name_zh"):
            bp_payload["store_name_zh"] = bp_payload.get("store_name", bp_payload.get("signage_text", "Store"))
        if not bp_payload.get("store_name"):
            bp_payload["store_name"] = bp_payload["store_name_zh"]
        if not bp_payload.get("scene_id"):
            bp_payload["scene_id"] = "onboarded_store"
        existing_audits = list(bp_payload.get("audit_items") or [])
        default_audits = [
            {"area_name": "Open Kitchen Prep", "summary": "Stainless prep counter visible from storefront.", "score": 96},
            {"area_name": "Cooking & Exhaust Zone", "summary": "Clean range hood and separated heat zone.", "score": 95},
            {"area_name": "Rider Pickup Window", "summary": "Marked order handoff window with seal stickers.", "score": 98},
        ]
        while len(existing_audits) < 3:
            existing_audits.append(default_audits[len(existing_audits)])
        bp_payload["audit_items"] = existing_audits[:6]
        bp_model = StoreBlueprint.model_validate(bp_payload)
    else:
        if not name and not video_path:
            raise SpatialForgeAPIError("Provide either blueprint, name, or video_path.")
        store_label = (name or Path(video_path or "store").stem).strip()
        synthetic_bp: dict[str, Any] = {
            "store_name": store_label,
            "store_name_zh": store_label,
            "signage_text": (signage or store_label).strip(),
            "archetype": archetype,
            "floor_tag": floor or "B1-08",
            "pickup_window_code": pickup,
            "waypoints": [
                {"label": "Entrance", "instruction": "Enter store approach corridor", "zone": "entrance"},
                {"label": "Landmark", "instruction": "Follow fascia signage toward counter", "zone": "corridor"},
                {"label": f"Pickup {pickup}", "instruction": f"Collect order at window {pickup}", "zone": "pickup"},
            ],
        }
        validation = validate_store_blueprint(synthetic_bp)
        if not validation.get("valid"):
            return {"dry_run": dry_run, "status": "validation_failed", "validation": validation}
        bp_model = None

    if dry_run:
        return {
            "dry_run": True,
            "status": "ready_to_onboard",
            "validation": validation,
            "note": "Set dry_run=false (and optionally out_docs_dir) to bake 3-tier GLB assets.",
        }

    target_docs = resolve_docs_dir(out_docs_dir or docs_dir)
    result = onboard_store(
        docs_dir=target_docs,
        blueprint=bp_model,
        video_path=Path(video_path).resolve() if video_path else None,
        store_name=name,
        archetype=StoreArchetype(archetype),
        signage_text=signage,
        floor_tag=floor,
        pickup_window_code=pickup,
        enable_draco=enable_draco,
    )
    return {
        "dry_run": False,
        "status": "completed",
        "result": result.model_dump(mode="json"),
    }


def get_store_viewer(
    scene_id: str = "real_sh_mall",
    docs_dir: Path | str | None = None,
    *,
    mode: str = "rider",
    lod: str = "low",
    lang: str = "zh-CN",
    focus_target: str | None = None,
) -> dict[str, Any]:
    """Tool 6: Return interactive MCP App viewer state, resolved 3D camera pose, and deep link."""
    root_docs = resolve_docs_dir(docs_dir)
    manifest = _load_scene_manifest(root_docs, scene_id)
    if lod not in ("high", "mid", "low"):
        raise SpatialForgeAPIError(f"Invalid lod '{lod}'. Expected high, mid, or low.")
    if mode not in ("rider", "consumer"):
        raise SpatialForgeAPIError(f"Invalid mode '{mode}'. Expected rider or consumer.")

    # Default elevated architectural hero camera
    cam_pos = {"x": 0.8, "y": 3.8, "z": 10.6}
    look_at = {"x": 0.0, "y": 1.4, "z": -0.3}
    focused_label = None

    if focus_target:
        q = focus_target.strip().lower()
        for wp in manifest.get("navigation_route", {}).get("waypoints", []):
            if q in str(wp.get("id", "")).lower() or q in str(wp.get("label", "")).lower():
                p = wp.get("position", {})
                cam_pos = {"x": round(p.get("x", 0.0) + 1.8, 2), "y": round(p.get("y", 0.0) + 2.1, 2), "z": round(p.get("z", 0.0) + 3.2, 2)}
                look_at = wp.get("look_at", p)
                focused_label = wp.get("label")
                break
        if focused_label is None:
            for a in manifest.get("kitchen_audit", []):
                if q in str(a.get("id", "")).lower() or q in str(a.get("area_name", "")).lower():
                    cam_pos = a.get("camera_position", cam_pos)
                    look_at = a.get("position", look_at)
                    focused_label = a.get("area_name")
                    break
        if focused_label is None:
            for obj in manifest.get("objects", []):
                if q in str(obj.get("id", "")).lower() or q in str(obj.get("name", "")).lower():
                    p = obj.get("transform", {}).get("position", {})
                    cam_pos = {"x": round(p.get("x", 0.0) + 2.2, 2), "y": round(p.get("y", 0.0) + 2.0, 2), "z": round(p.get("z", 0.0) + 3.4, 2)}
                    look_at = {"x": p.get("x", 0.0), "y": round(p.get("y", 0.0) + 1.0, 2), "z": p.get("z", 0.0)}
                    focused_label = obj.get("name")
                    break

    low_bytes = sum(
        int(o.get("lods", {}).get(lod, {}).get("size_bytes", 0)) for o in manifest.get("objects", [])
    )
    meta = manifest.get("store_meta", {})
    return {
        "scene_id": manifest["scene_id"],
        "store_name": meta.get("store_name_zh") or meta.get("store_name") or manifest.get("title", ""),
        "floor_tag": meta.get("floor_tag", ""),
        "pickup_window_code": meta.get("pickup_window_code", ""),
        "hygiene_grade": meta.get("hygiene_grade", "A"),
        "hygiene_score": meta.get("hygiene_score", 95),
        "mode": mode,
        "lod": lod,
        "lang": lang,
        "payload_kb": round(low_bytes / 1024.0, 1),
        "camera": {
            "position": cam_pos,
            "look_at": look_at,
            "focused_label": focused_label,
        },
        "deep_link": build_store_deep_link(manifest["scene_id"], mode=mode, lod=lod, lang=lang),
        "mcp_app_url": build_mcp_app_url(manifest["scene_id"], mode=mode, lod=lod, lang=lang),
        "resource_uri": MCP_APP_RESOURCE_URI,
        "waypoints": [
            {
                "step_index": w.get("step_index"),
                "label": w.get("label"),
                "instruction": w.get("instruction"),
            }
            for w in manifest.get("navigation_route", {}).get("waypoints", [])
        ],
    }


def run_spatial_bench_action(
    docs_dir: Path | str | None = None,
    *,
    provider: str = "mock_hybrid_mcp",
    mode: str | None = None,
    max_samples: int = 24,
    max_episodes: int = 6,
    seed: int = 20261219,
) -> dict[str, Any]:
    """Tool 7: Run deterministic zero-key SpatialForge Agent Bench evaluation (strictly simulated offline)."""
    if not provider.startswith("mock_"):
        raise SpatialForgeAPIError(
            "MCP/CLI offline bench tool only allows deterministic zero-key 'mock_*' providers "
            "(mock_hybrid_mcp, mock_oracle_noisy, mock_loop_prone, mock_center_bias). "
            "For paid live API runs, invoke spatialforge-bench CLI directly with --allow-live-api."
        )

    root_docs = resolve_docs_dir(docs_dir)
    repo_root = resolve_repo_root(root_docs)
    bench_pkg_root = repo_root / "agent-bench"
    dataset_dir = root_docs / "bench" / "datasets" / "v1.0.0"

    if not dataset_dir.exists():
        raise SpatialForgeAPIError(f"Agent Bench dataset v1.0.0 not found at {dataset_dir}")

    if str(bench_pkg_root) not in sys.path:
        sys.path.insert(0, str(bench_pkg_root))

    from spatialforge_bench.providers import create_provider
    from spatialforge_bench.runner import run_benchmark
    from spatialforge_bench.schemas import BudgetPolicy, EvalActionMode

    eval_mode = EvalActionMode(mode) if mode else (
        EvalActionMode.HYBRID_MCP if provider == "mock_hybrid_mcp" else EvalActionMode.VISION_ONLY
    )

    policy = BudgetPolicy(enable_live_api=False, max_requests=max(50, max_samples + max_episodes * 15))
    prov, budget = create_provider(provider, policy, seed=seed)
    report = run_benchmark(
        dataset_dir,
        prov,
        budget,
        run_seed=seed,
        max_samples=max_samples,
        max_episodes=max_episodes,
        action_mode=eval_mode,
    )
    m = report.metrics
    out: dict[str, Any] = {
        "report_id": report.report_id,
        "dataset_version": report.dataset_version,
        "provider_id": report.provider.provider_id,
        "model_name": report.provider.model_name,
        "is_simulated": report.is_simulated,
        "result_badge": report.result_badge,
        "action_mode": eval_mode.value,
        "disclaimer": report.disclaimer,
        "samples_evaluated": len(report.sample_results),
        "episodes_evaluated": len(report.episode_results),
        "metrics": {
            "overall_accuracy": m.overall_accuracy,
            "grounding_mean_iou": m.grounding_mean_iou,
            "click_success_rate": m.click_success_rate,
            "navigation_success_rate": m.navigation_success_rate,
            "spl": m.spl,
            "average_steps_all": m.average_steps_all,
            "repeated_action_rate": m.repeated_action_rate,
            "total_tokens": m.total_tokens,
        },
        "workbench_url": f"{PAGES_BASE_URL}/bench/",
    }
    if m.hybrid_mcp is not None:
        out["hybrid_mcp"] = m.hybrid_mcp.model_dump(mode="json")
    return out
