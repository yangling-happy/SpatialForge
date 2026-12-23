"""3D store viewer camera focus resolver & MCP App state builder."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .store_repo import (
    MCP_APP_RESOURCE_URI,
    SpatialForgeAPIError,
    build_mcp_app_url,
    build_store_deep_link,
    load_scene_manifest,
    resolve_docs_dir,
)


def get_store_viewer(
    scene_id: str = "real_sh_mall",
    docs_dir: Path | str | None = None,
    *,
    mode: str = "rider",
    lod: str = "low",
    lang: str = "zh-CN",
    focus_target: str | None = None,
) -> dict[str, Any]:
    """Return interactive MCP App viewer state, resolved 3D camera pose, and deep link."""
    root_docs = resolve_docs_dir(docs_dir)
    manifest = load_scene_manifest(root_docs, scene_id)
    if lod not in ("high", "mid", "low"):
        raise SpatialForgeAPIError(f"Invalid lod '{lod}'. Expected high, mid, or low.")
    if mode not in ("rider", "consumer"):
        raise SpatialForgeAPIError(f"Invalid mode '{mode}'. Expected rider or consumer.")

    cam_pos = {"x": 0.8, "y": 3.8, "z": 10.6}
    look_at = {"x": 0.0, "y": 1.4, "z": -0.3}
    focused_label = None

    if focus_target:
        q = focus_target.strip().lower()
        for wp in manifest.get("navigation_route", {}).get("waypoints", []):
            if q in str(wp.get("id", "")).lower() or q in str(wp.get("label", "")).lower():
                p = wp.get("position", {})
                cam_pos = {
                    "x": round(p.get("x", 0.0) + 1.8, 2),
                    "y": round(p.get("y", 0.0) + 2.1, 2),
                    "z": round(p.get("z", 0.0) + 3.2, 2),
                }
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
                    cam_pos = {
                        "x": round(p.get("x", 0.0) + 2.2, 2),
                        "y": round(p.get("y", 0.0) + 2.0, 2),
                        "z": round(p.get("z", 0.0) + 3.4, 2),
                    }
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
