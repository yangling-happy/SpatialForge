"""StoreBlueprint validation (SSOT contract-driven) & onboarding action."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from spatial_forge.blueprint_builder import onboard_store
from spatial_forge.contracts_loader import load_archetype_specs
from spatial_forge.schemas import StoreArchetype, StoreBlueprint

from .store_repo import VALID_SCENE_ID_RE, SpatialForgeAPIError, resolve_docs_dir

_VALID_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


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


def _core_fixture_aabbs() -> list[tuple[str, float, float, float, float, float, float]]:
    specs = load_archetype_specs()
    return [
        (
            str(b["id"]),
            float(b["min_x"]),
            float(b["max_x"]),
            float(b["min_y"]),
            float(b["max_y"]),
            float(b["min_z"]),
            float(b["max_z"]),
        )
        for b in specs["core_fixture_aabbs"]
    ]


def validate_store_blueprint(blueprint_data: dict[str, Any]) -> dict[str, Any]:
    """Validate a StoreBlueprint dict against `contracts/archetype-specs.json` & AABB rules."""
    if not isinstance(blueprint_data, dict):
        raise SpatialForgeAPIError("blueprint must be a JSON object")

    specs = load_archetype_specs()
    archetypes: dict[str, dict[str, float]] = specs["archetypes"]
    hero_cfg: dict[str, float] = specs["hero_prop_budget"]
    low_tri_ratio = float(specs["low_triangle_ratio"])
    base_obj_count = int(specs["base_object_count"])
    weak_max_kb = float(specs["weak_signal_max_low_kb"])

    errors: list[str] = []
    archetype = str(blueprint_data.get("archetype", "")).strip()
    budget = archetypes.get(archetype)
    if budget is None:
        allowed = ", ".join(archetypes.keys())
        errors.append(f"archetype must be one of {allowed}")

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
    if scene_id and not VALID_SCENE_ID_RE.match(scene_id):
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

    boxes = _core_fixture_aabbs()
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
    hero_extra_kb = hero_count * float(hero_cfg["high_kb_per_prop"])
    high_kb = round(float(budget["high_kb"]) + hero_extra_kb, 1)
    mid_kb = round(float(budget["mid_kb"]) + hero_extra_kb * float(hero_cfg["mid_kb_ratio"]), 1)
    low_kb = round(float(budget["low_kb"]) + hero_extra_kb * float(hero_cfg["low_kb_ratio"]), 1)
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
        "object_count": base_obj_count + hero_count,
        "collisions_detected": len(collision_pairs),
        "collision_pairs": collision_pairs,
        "auto_solver_guaranteed": True,
        "estimated_lod": {
            "high_triangles": int(budget["high_tris"]) + hero_count * int(hero_cfg["high_triangles_per_prop"]),
            "low_triangles": int(float(budget["high_tris"]) * low_tri_ratio)
            + hero_count * int(hero_cfg["low_triangles_per_prop"]),
            "high_kb": high_kb,
            "mid_kb": mid_kb,
            "low_kb": low_kb,
            "mid_savings_pct": mid_sav,
            "low_savings_pct": low_sav,
            "weak_signal_safe": low_kb <= weak_max_kb,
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
    """Dry-run validate or execute parametric 3-tier LOD 3D store onboarding."""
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
