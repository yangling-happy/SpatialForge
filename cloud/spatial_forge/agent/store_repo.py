"""Store catalog & 3D spatial manifest repository (single responsibility)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from spatial_forge.contracts_loader import load_mcp_tools_spec, resolve_repo_root

_MCP_SPEC = load_mcp_tools_spec()
PAGES_BASE_URL: str = str(_MCP_SPEC["pages_base_url"])
MCP_APP_RESOURCE_URI: str = str(_MCP_SPEC["mcp_app_resource_uri"])

VALID_SCENE_ID_RE = re.compile(r"^[a-z0-9_]{2,48}$")


class SpatialForgeAPIError(ValueError):
    """Raised when an invalid scene_id, blueprint, or argument is supplied."""


def resolve_docs_dir(docs_dir: Path | str | None = None) -> Path:
    if docs_dir is not None:
        return Path(docs_dir).resolve()
    env_docs = os.environ.get("SPATIALFORGE_DOCS_DIR")
    if env_docs:
        return Path(env_docs).resolve()
    return resolve_repo_root() / "docs"


def validate_scene_id(scene_id: str) -> str:
    clean = str(scene_id or "").strip()
    if not clean or not VALID_SCENE_ID_RE.match(clean):
        raise SpatialForgeAPIError(
            f"Invalid scene_id '{scene_id}'. Expected lowercase alphanumeric/underscore (2..48 chars)."
        )
    return clean


def load_catalog(docs_dir: Path) -> dict[str, Any]:
    path = docs_dir / "scenes" / "catalog.json"
    if not path.exists():
        raise SpatialForgeAPIError(f"Store catalog not found at {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_scene_manifest(docs_dir: Path, scene_id: str) -> dict[str, Any]:
    clean = validate_scene_id(scene_id)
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
    """List registered 3D stores with compact LOD telemetry, hygiene scores, and links."""
    root_docs = resolve_docs_dir(docs_dir)
    catalog = load_catalog(root_docs)
    items: list[dict[str, Any]] = []
    for entry in catalog.get("scenes", []):
        stype = entry.get("scene_type", "synthetic_store")
        if scene_type and stype != scene_type:
            continue
        sid = entry["scene_id"]
        meta = entry.get("store_meta", {})
        bench = entry.get("benchmark", {})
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
                    "high": round(bench.get("high_total_bytes", 0) / 1024.0, 1),
                    "mid": round(bench.get("mid_total_bytes", 0) / 1024.0, 1),
                    "low": round(bench.get("low_total_bytes", 0) / 1024.0, 1),
                    "low_reduction_pct": bench.get("low_size_reduction_pct", 0.0),
                },
                "collisions_after_solver": bench.get("collisions_after_solver", 0),
                "deep_link": build_store_deep_link(sid),
                "mcp_app_url": build_mcp_app_url(sid),
            }
        )
    return {"total": len(items), "stores": items}


def inspect_store_spatial(
    scene_id: str,
    docs_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Inspect a store's 3D room bounds, landmarks, open-kitchen audit, and keyframes."""
    root_docs = resolve_docs_dir(docs_dir)
    manifest = load_scene_manifest(root_docs, scene_id)
    objects_summary = [
        {
            "id": obj["id"],
            "name": obj.get("name", obj["id"]),
            "category": obj.get("category", "fixture"),
            "position": obj.get("transform", {}).get("position", {"x": 0, "y": 0, "z": 0}),
            "bbox": obj.get("bbox", {}),
            "tags": obj.get("tags", []),
            "low_bytes": obj.get("lods", {}).get("low", {}).get("size_bytes", 0),
            "high_bytes": obj.get("lods", {}).get("high", {}).get("size_bytes", 0),
        }
        for obj in manifest.get("objects", [])
    ]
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
