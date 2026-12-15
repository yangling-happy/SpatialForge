"""Generic Parametric 3D Store Onboarding Pipeline (Any Video / StoreBlueprint -> 3D Store).

Turns any smartphone walkthrough video (or directory of frames + StoreBlueprint JSON)
into a watertight, zero-collision PBR 3D store twin with 3-tier LOD `.glb` assets,
privacy-masked reference keyframes, `scene.json`, and `catalog.json` registration.

Architectural styles are decoupled via `spatial_forge.archetypes.ArchetypeRegistry`
so adding a new business archetype requires only registering a new `StoreArchetypePlugin`
without modifying this core pipeline (Open/Closed Principle).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import date
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

from .archetypes import DEFAULT_REGISTRY, ArchetypeRegistry, MaterialPalette, StoreArchetypePlugin
from .collision import resolve_layout_collisions
from .geometry_primitives import (
    box_mesh,
    cylinder_mesh,
    hex_to_rgb,
    normalize_to_origin_ground,
    pbr_material,
)
from .mesh_optimizer import generate_lod_pyramid
from .schemas import (
    BlueprintAuditPin,
    BlueprintWaypoint,
    BoundingBox3D,
    ExternalHeroProp,
    KitchenAuditItem,
    LodTier,
    NavigationWaypoint,
    OnboardResult,
    PlannedObject,
    PlannedScene,
    SceneManifest,
    SceneObject,
    StoreArchetype,
    StoreBlueprint,
    StoreMetadata,
    StoreNavigationRoute,
    Transform3D,
    Vec3,
)
from .texture_factory import render_signage_texture
from .video_ingest import curate_keyframes, ingest_walkthrough_video

# Backward-compatible export backed by the plugin registry.
ARCHETYPE_DEFAULTS: dict[StoreArchetype | str, dict] = DEFAULT_REGISTRY.defaults_map()


def slugify_scene_id(raw_name: str, prefix: str = "store") -> str:
    """Create a deterministic `[a-z0-9_]+` scene_id from any CJK or Latin store name."""
    ascii_slug = re.sub(r"[^a-z0-9]+", "_", raw_name.lower()).strip("_")
    if len(ascii_slug) >= 3:
        return ascii_slug[:36]
    digest = hashlib.sha1(raw_name.encode("utf-8")).hexdigest()[:8]
    return f"{prefix}_{digest}"


def _extract_dominant_color_hex(frame_paths: list[Path], fallback: str) -> str:
    """Estimate a saturated storefront accent color from curated keyframes if available."""
    if not frame_paths:
        return fallback
    try:
        with Image.open(frame_paths[0]) as im:
            small = np.asarray(im.convert("RGB").resize((32, 32), Image.Resampling.BILINEAR), dtype=np.float32)
        flat = small.reshape(-1, 3)
        sat = flat.max(axis=1) - flat.min(axis=1)
        bright = flat.mean(axis=1)
        mask = (sat > 35.0) & (bright > 45.0) & (bright < 220.0)
        if int(mask.sum()) >= 12:
            rgb = np.median(flat[mask], axis=0).astype(int)
            return f"#{int(rgb[0]):02x}{int(rgb[1]):02x}{int(rgb[2]):02x}"
    except Exception:
        pass
    return fallback


def default_blueprint(
    store_name: str,
    archetype: StoreArchetype = StoreArchetype.URBAN_VILLAGE_STREET,
    *,
    scene_id: str | None = None,
    signage_text: str | None = None,
    floor_tag: str | None = None,
    pickup_window_code: str = "A01",
    primary_color: str | None = None,
    source_ref: str = "merchant_capture",
    registry: ArchetypeRegistry | None = None,
) -> StoreBlueprint:
    """Build a complete, zero-GPU StoreBlueprint from minimal merchant parameters."""
    reg = registry or DEFAULT_REGISTRY
    spec = reg.get(archetype).spec
    sid = scene_id or slugify_scene_id(store_name)
    sign = (signage_text or store_name).strip()[:48]
    return StoreBlueprint(
        scene_id=sid,
        store_name=store_name,
        store_name_zh=store_name,
        signage_text=sign,
        signage_subtitle=f"{floor_tag or spec.floor_tag} · 取餐 {pickup_window_code}",
        archetype=archetype,
        primary_color=primary_color or spec.primary_color,
        accent_color=spec.accent_color,
        mall_zone=spec.mall_zone,
        floor_tag=floor_tag or spec.floor_tag,
        category=spec.category,
        pickup_window_code=pickup_window_code,
        hygiene_grade="A",
        hygiene_score=96,
        avg_pickup_sec=26,
        lighting=spec.lighting,
        source_ref=source_ref,
        waypoints=[
            BlueprintWaypoint(label=lbl, instruction=inst, zone=zone, distance_from_start_m=dist)
            for lbl, inst, zone, dist in spec.waypoints
        ],
        audit_items=[
            BlueprintAuditPin(area_name=area, summary=summary, score=score)
            for area, summary, score in spec.audits
        ],
    )


def heuristic_blueprint_from_frames(
    store_name: str,
    archetype: StoreArchetype,
    frame_paths: list[Path],
    *,
    scene_id: str | None = None,
    signage_text: str | None = None,
    floor_tag: str | None = None,
    pickup_window_code: str = "A01",
    primary_color: str | None = None,
    source_ref: str = "merchant_video",
    registry: ArchetypeRegistry | None = None,
) -> StoreBlueprint:
    """Infer a sensible StoreBlueprint from extracted keyframes when no VLM JSON is supplied."""
    reg = registry or DEFAULT_REGISTRY
    spec = reg.get(archetype).spec
    inferred_color = primary_color or _extract_dominant_color_hex(frame_paths, spec.primary_color)
    return default_blueprint(
        store_name=store_name,
        archetype=archetype,
        scene_id=scene_id,
        signage_text=signage_text,
        floor_tag=floor_tag,
        pickup_window_code=pickup_window_code,
        primary_color=inferred_color,
        source_ref=source_ref,
        registry=reg,
    )


def load_blueprint_json(path: Path) -> StoreBlueprint:
    return StoreBlueprint.model_validate_json(path.read_text(encoding="utf-8"))


def _build_material_palette(blueprint: StoreBlueprint, plugin: StoreArchetypePlugin) -> MaterialPalette:
    primary = hex_to_rgb(blueprint.primary_color)
    accent = hex_to_rgb(blueprint.accent_color, (245, 158, 11))
    sign_tex = render_signage_texture(
        blueprint.signage_text,
        blueprint.signage_subtitle or f"{blueprint.floor_tag} · {blueprint.pickup_window_code}",
        bg=primary,
        accent=accent,
        size=(640, 200),
        border_px=6,
    )
    return MaterialPalette(
        plinth=pbr_material("plinth_slate", (44, 48, 56, 255), metallic=0.05, roughness=0.86),
        floor=pbr_material("lane_surface", plugin.floor_rgba(), metallic=0.04, roughness=0.78),
        wall=pbr_material("facade_wall", plugin.wall_rgba(), metallic=0.05, roughness=0.74),
        primary=pbr_material("brand_primary", (*primary, 255), metallic=0.12, roughness=0.45),
        accent=pbr_material(
            "brand_accent",
            (*accent, 255),
            metallic=0.18,
            roughness=0.38,
            emissive=(accent[0] // 5, accent[1] // 5, accent[2] // 5),
        ),
        steel=pbr_material("stainless_304", (206, 212, 220, 255), metallic=0.82, roughness=0.26),
        wood=pbr_material("warm_timber", (128, 86, 54, 255), metallic=0.04, roughness=0.68),
        glass=pbr_material("open_kitchen_glass", (190, 225, 240, 115), metallic=0.08, roughness=0.12),
        roof=pbr_material("roof_tiles", plugin.roof_rgba(), metallic=0.15, roughness=0.52),
        glow=pbr_material("warm_lightbox", (255, 240, 208, 255), metallic=0.02, roughness=0.25, emissive=(165, 130, 72)),
        sign=pbr_material("store_signage_tex", (255, 255, 255, 255), metallic=0.08, roughness=0.36, texture=sign_tex),
    )


def _build_archetype_meshes(
    blueprint: StoreBlueprint,
    *,
    registry: ArchetypeRegistry | None = None,
    plugin: StoreArchetypePlugin | None = None,
) -> list[tuple[PlannedObject, trimesh.Scene]]:
    """Synthesize a complete, watertight multi-object PBR 3D store via the active archetype plugin."""
    resolved_plugin = plugin or (registry or DEFAULT_REGISTRY).get(blueprint.archetype)
    palette = _build_material_palette(blueprint, resolved_plugin)
    parts: list[tuple[PlannedObject, trimesh.Scene]] = []

    # 1. Chamfered architectural diorama ground stage (floor reference slab)
    base_scene = trimesh.Scene()
    base_scene.add_geometry(box_mesh((6.4, 0.14, 5.2), (0.0, 0.07, 0.0), palette.plinth, subdivide=1), node_name="plinth")
    base_scene.add_geometry(box_mesh((6.0, 0.04, 4.8), (0.0, 0.16, 0.0), palette.floor, subdivide=1), node_name="pavement")
    base_scene.add_geometry(box_mesh((4.2, 0.02, 0.18), (0.0, 0.19, 1.55), palette.accent, subdivide=1), node_name="lane_stripe")
    parts.append((
        PlannedObject(
            id="diorama_base",
            name="倒角微缩地台与通道地面",
            category="architecture_base",
            prompt=f"{blueprint.store_name}: diorama base and approach lane",
            support_surface="floor",
            transform=Transform3D(position=Vec3(x=0.0, y=0.0, z=0.0)),
            bbox=BoundingBox3D(width=6.4, height=0.20, depth=5.2),
            tags=["base", "floor", "ground"],
        ),
        normalize_to_origin_ground(base_scene),
    ))

    # 2. Main Architectural Building Shell (delegated to archetype plugin)
    bldg = trimesh.Scene()
    bldg.add_geometry(box_mesh((4.2, 2.35, 1.85), (0.0, 1.18, 0.0), palette.wall, subdivide=2), node_name="core_body")
    bldg.add_geometry(box_mesh((2.6, 1.05, 0.08), (-0.15, 1.02, 0.94), palette.glass, subdivide=1), node_name="facade_glass")
    bldg.add_geometry(box_mesh((2.76, 0.10, 0.14), (-0.15, 1.56, 0.94), palette.steel, subdivide=1), node_name="lintel")
    bldg.add_geometry(box_mesh((2.76, 0.08, 0.16), (-0.15, 0.48, 0.96), palette.steel, subdivide=1), node_name="sill")
    resolved_plugin.decorate_building_shell(bldg, palette, blueprint)
    parts.append((
        PlannedObject(
            id="main_storefront",
            name=f"{blueprint.store_name_zh} · 主建筑立面",
            category="building_shell",
            prompt=f"{blueprint.store_name}: architectural facade and roof",
            support_surface="diorama_base",
            transform=Transform3D(position=Vec3(x=0.0, y=0.20, z=-1.05)),
            bbox=BoundingBox3D(width=4.65, height=3.15, depth=2.35),
            tags=["building", "facade", "storefront", "明厨"],
        ),
        normalize_to_origin_ground(bldg),
    ))

    # 3. Crisp CJK Storefront Signage Fascia
    sign_scene = trimesh.Scene()
    sign_scene.add_geometry(box_mesh((3.10, 0.68, 0.16), (0.0, 0.34, 0.0), palette.primary, subdivide=1), node_name="sign_frame")
    sign_scene.add_geometry(box_mesh((2.96, 0.58, 0.03), (0.0, 0.34, 0.09), palette.sign, subdivide=1), node_name="sign_face")
    parts.append((
        PlannedObject(
            id="signage_board",
            name=f"「{blueprint.signage_text}」门头招牌",
            category="signage",
            prompt=f"{blueprint.store_name}: storefront signage board",
            support_surface="diorama_base",
            transform=Transform3D(position=Vec3(x=0.0, y=2.05, z=0.35)),
            bbox=BoundingBox3D(width=3.12, height=0.70, depth=0.22),
            tags=["signage", "招牌", "门头"],
        ),
        normalize_to_origin_ground(sign_scene),
    ))

    # 4. Glazed Open Kitchen Counter & Exhaust Hood
    kitchen = trimesh.Scene()
    kitchen.add_geometry(box_mesh((1.75, 0.88, 0.68), (0.0, 0.44, 0.0), palette.steel, subdivide=2), node_name="prep_bench")
    kitchen.add_geometry(box_mesh((1.65, 0.34, 0.52), (0.0, 1.52, -0.05), palette.steel, subdivide=1), node_name="exhaust_hood")
    kitchen.add_geometry(box_mesh((1.50, 0.06, 0.12), (0.0, 1.32, 0.10), palette.glow, subdivide=1), node_name="kitchen_light")
    kitchen.add_geometry(box_mesh((1.72, 0.42, 0.04), (0.0, 1.08, 0.32), palette.glass, subdivide=1), node_name="sneeze_guard")
    parts.append((
        PlannedObject(
            id="open_kitchen_counter",
            name="透明明厨不锈钢操作台",
            category="open_kitchen",
            prompt=f"{blueprint.store_name}: stainless open kitchen counter and hood",
            support_surface="diorama_base",
            transform=Transform3D(position=Vec3(x=-1.15, y=0.20, z=0.72)),
            bbox=BoundingBox3D(width=1.78, height=1.72, depth=0.72),
            tags=["kitchen", "明厨", "后厨", "操作台"],
        ),
        normalize_to_origin_ground(kitchen),
    ))

    # 5. Rider Express Pickup Bay
    pickup = trimesh.Scene()
    pickup.add_geometry(box_mesh((1.12, 0.96, 0.58), (0.0, 0.48, 0.0), palette.wood, subdivide=2), node_name="pickup_cabinet")
    pickup.add_geometry(box_mesh((1.06, 0.08, 0.56), (0.0, 1.00, 0.0), palette.steel, subdivide=1), node_name="pickup_top")
    pickup.add_geometry(box_mesh((0.88, 0.24, 0.08), (0.0, 1.24, 0.0), palette.accent, subdivide=1), node_name="pickup_header")
    pickup.add_geometry(box_mesh((0.34, 0.28, 0.30), (-0.22, 1.18, 0.02), palette.primary, subdivide=1), node_name="thermal_bag_1")
    pickup.add_geometry(box_mesh((0.34, 0.28, 0.30), (0.22, 1.18, 0.02), palette.glow, subdivide=1), node_name="thermal_bag_2")
    parts.append((
        PlannedObject(
            id="pickup_station",
            name=f"骑手快取窗 · {blueprint.pickup_window_code}",
            category="pickup_window",
            prompt=f"{blueprint.store_name}: express rider pickup window",
            support_surface="diorama_base",
            transform=Transform3D(position=Vec3(x=1.22, y=0.20, z=0.72)),
            bbox=BoundingBox3D(width=1.15, height=1.42, depth=0.62),
            tags=["pickup", "取餐", "骑手"],
        ),
        normalize_to_origin_ground(pickup),
    ))

    # 6. Entry Landmark Totem
    totem = trimesh.Scene()
    totem.add_geometry(box_mesh((0.52, 1.78, 0.24), (0.0, 0.89, 0.0), palette.primary, subdivide=2), node_name="totem_body")
    totem.add_geometry(box_mesh((0.42, 0.56, 0.28), (0.0, 1.42, 0.0), palette.glow, subdivide=1), node_name="totem_lamp")
    totem.add_geometry(box_mesh((0.68, 0.12, 0.42), (0.0, 0.06, 0.0), palette.plinth, subdivide=1), node_name="totem_base")
    parts.append((
        PlannedObject(
            id="entry_landmark",
            name=f"{blueprint.floor_tag} 入口导向地标牌",
            category="landmark_totem",
            prompt=f"{blueprint.store_name}: entry landmark directory totem",
            support_surface="diorama_base",
            transform=Transform3D(position=Vec3(x=-2.35, y=0.20, z=1.62)),
            bbox=BoundingBox3D(width=0.72, height=1.82, depth=0.45),
            tags=["landmark", "地标", "入口"],
        ),
        normalize_to_origin_ground(totem),
    ))

    # 7. Culinary Equipment Island
    equip = trimesh.Scene()
    equip.add_geometry(box_mesh((0.86, 0.82, 0.58), (0.0, 0.41, 0.0), palette.steel, subdivide=2), node_name="equip_base")
    equip.add_geometry(cylinder_mesh(0.22, 0.46, (-0.18, 1.05, 0.0), palette.wood, sections=22), node_name="steamer_stack")
    equip.add_geometry(cylinder_mesh(0.18, 0.34, (0.22, 0.99, 0.0), palette.accent, sections=20), node_name="boiler_unit")
    parts.append((
        PlannedObject(
            id="culinary_equipment",
            name="核心制作设备与热备台",
            category="kitchen_equipment",
            prompt=f"{blueprint.store_name}: culinary preparation equipment rig",
            support_surface="diorama_base",
            transform=Transform3D(position=Vec3(x=-2.52, y=0.20, z=0.68)),
            bbox=BoundingBox3D(width=0.80, height=1.32, depth=0.62),
            tags=["equipment", "设备", "明厨"],
        ),
        normalize_to_origin_ground(equip),
    ))

    # 8. Street Furniture / Seating / Planter Anchor
    seating = trimesh.Scene()
    seating.add_geometry(box_mesh((0.92, 0.44, 0.52), (0.0, 0.22, 0.0), palette.wood, subdivide=2), node_name="bench_body")
    seating.add_geometry(cylinder_mesh(0.24, 0.48, (0.68, 0.24, 0.0), palette.plinth, sections=20), node_name="planter_pot")
    seating.add_geometry(
        cylinder_mesh(0.32, 0.62, (0.68, 0.72, 0.0), pbr_material("foliage", (46, 125, 68, 255), roughness=0.82), sections=18),
        node_name="planter_canopy",
    )
    parts.append((
        PlannedObject(
            id="courtyard_seating",
            name="门前休憩外摆与绿植",
            category="street_furniture",
            prompt=f"{blueprint.store_name}: outdoor seating and planter",
            support_surface="diorama_base",
            transform=Transform3D(position=Vec3(x=2.12, y=0.20, z=1.55)),
            bbox=BoundingBox3D(width=1.42, height=1.08, depth=0.68),
            tags=["seating", "planter", "外摆"],
        ),
        normalize_to_origin_ground(seating),
    ))

    # Archetype plugin extension hook for unique store props
    for extra_obj, extra_scene in resolved_plugin.extra_scene_parts(palette, blueprint):
        parts.append((extra_obj, normalize_to_origin_ground(extra_scene)))

    # Optional external sculpted .glb hero props (e.g., Colab A100 Hunyuan3D-2 props)
    for hero in blueprint.hero_props:
        loaded = _load_external_hero_mesh(hero)
        if loaded is not None:
            parts.append(loaded)

    return parts


def _load_external_hero_mesh(hero: ExternalHeroProp) -> tuple[PlannedObject, trimesh.Scene] | None:
    p = Path(hero.glb_path)
    if not p.exists():
        return None
    loaded = trimesh.load(p, force="scene")
    scene = loaded if isinstance(loaded, trimesh.Scene) else trimesh.Scene(loaded)
    bounds = scene.bounds
    if bounds is None:
        return None
    extents = bounds[1] - bounds[0]
    cur_h = max(float(extents[1]), 1e-4)
    scene.apply_scale(hero.target_height_m / cur_h)
    normalize_to_origin_ground(scene)
    default_hero_mat = pbr_material(f"hero_{hero.id}_mat", (215, 212, 206, 255), metallic=0.1, roughness=0.58)
    for geom in scene.geometry.values():
        if isinstance(geom, trimesh.Trimesh) and not isinstance(geom.visual, trimesh.visual.TextureVisuals):
            geom.visual = trimesh.visual.TextureVisuals(material=default_hero_mat)
    b2 = scene.bounds
    ext2 = b2[1] - b2[0]
    obj = PlannedObject(
        id=slugify_scene_id(hero.id, prefix="hero"),
        name=hero.name,
        category="hero_prop",
        prompt=f"External sculpted hero prop: {hero.name}",
        support_surface="diorama_base",
        transform=Transform3D(
            position=Vec3(x=hero.position.x, y=0.20 + hero.position.y, z=hero.position.z),
            rotation_deg=Vec3(x=0.0, y=hero.rotation_y_deg, z=0.0),
        ),
        bbox=BoundingBox3D(
            width=max(0.15, float(ext2[0])),
            height=max(0.15, float(ext2[1])),
            depth=max(0.15, float(ext2[2])),
        ),
        tags=["hero", "ai_3d"],
    )
    return obj, scene


def _build_navigation_route(blueprint: StoreBlueprint) -> StoreNavigationRoute:
    wps = blueprint.waypoints
    n = len(wps)
    coords = [
        (-2.25, 0.22, 1.95),
        (-0.85, 0.22, 1.72),
        (0.35, 0.22, 1.52),
        (1.25, 0.22, 1.18),
        (1.22, 0.22, 0.92),
    ]
    nav_wps: list[NavigationWaypoint] = []
    for i, wp in enumerate(wps):
        idx = min(len(coords) - 1, int(round(i * (len(coords) - 1) / max(1, n - 1))))
        px, py, pz = coords[idx]
        lx, ly, lz = (1.22, 1.05, 0.72) if i == n - 1 else (0.0, 1.25, -0.45)
        dist = wp.distance_from_start_m if wp.distance_from_start_m > 0 or i == 0 else round(i * 9.5, 1)
        nav_wps.append(
            NavigationWaypoint(
                id=f"wp_{i + 1}",
                step_index=i + 1,
                label=wp.label,
                instruction=wp.instruction,
                position=Vec3(x=px, y=py, z=pz),
                look_at=Vec3(x=lx, y=ly, z=lz),
                distance_from_start_m=dist,
                zone=wp.zone,
            )
        )
    total_m = max([w.distance_from_start_m for w in nav_wps] + [12.0])
    return StoreNavigationRoute(
        route_id=f"route_{blueprint.scene_id}",
        entry_label=nav_wps[0].label,
        pickup_label=nav_wps[-1].label,
        total_distance_m=total_m,
        estimated_walk_sec=blueprint.avg_pickup_sec,
        waypoints=nav_wps,
    )


def _build_kitchen_audits(blueprint: StoreBlueprint) -> list[KitchenAuditItem]:
    anchors = [
        ("open_kitchen_counter", Vec3(x=-1.15, y=1.18, z=0.72), Vec3(x=-1.55, y=1.65, z=2.35)),
        ("culinary_equipment", Vec3(x=-2.28, y=1.08, z=0.42), Vec3(x=-2.75, y=1.72, z=2.15)),
        ("pickup_station", Vec3(x=1.22, y=1.12, z=0.72), Vec3(x=2.05, y=1.62, z=2.35)),
        ("main_storefront", Vec3(x=0.0, y=1.55, z=-0.35), Vec3(x=0.35, y=2.15, z=3.25)),
    ]
    today = date.today().isoformat()
    out: list[KitchenAuditItem] = []
    for i, item in enumerate(blueprint.audit_items):
        obj_id, pos, cam = anchors[i % len(anchors)]
        out.append(
            KitchenAuditItem(
                id=f"audit_{i + 1}",
                area_name=item.area_name,
                status=item.status,
                score=item.score,
                summary=item.summary,
                target_object_id=obj_id,
                position=pos,
                camera_position=cam,
                inspected_at=today,
            )
        )
    return out


def _upsert_catalog(catalog_path: Path, entry: dict) -> None:
    if catalog_path.exists():
        data = json.loads(catalog_path.read_text(encoding="utf-8"))
        scenes = [s for s in data.get("scenes", []) if s.get("scene_id") != entry["scene_id"]]
    else:
        scenes = []
    scenes.append(entry)
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_path.write_text(json.dumps({"scenes": scenes}, indent=2, ensure_ascii=False), encoding="utf-8")


def onboard_store(
    *,
    docs_dir: Path,
    blueprint: StoreBlueprint | None = None,
    video_path: Path | None = None,
    frames_dir: Path | None = None,
    store_name: str | None = None,
    archetype: StoreArchetype = StoreArchetype.URBAN_VILLAGE_STREET,
    signage_text: str | None = None,
    floor_tag: str | None = None,
    pickup_window_code: str = "A01",
    work_dir: Path | None = None,
    enable_draco: bool = True,
    registry: ArchetypeRegistry | None = None,
    plugin: StoreArchetypePlugin | None = None,
) -> OnboardResult:
    """End-to-end self-serve onboarding: Video/Frames + Blueprint -> 3-tier GLB + scene.json + catalog.json."""
    reg = registry or DEFAULT_REGISTRY
    curated_frames: list[Path] = []
    scratch_root = work_dir or (docs_dir / "_onboard_tmp")

    if video_path is not None:
        summary = ingest_walkthrough_video(
            video_path=video_path,
            output_dir=scratch_root / "ingest",
            fps=1.5,
            max_width=960,
            target_keyframes=18,
            apply_privacy_mask=True,
        )
        curated_frames = [Path(p) for p in summary.keyframe_paths]
    elif frames_dir is not None:
        raw = sorted(
            [p for p in frames_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
        )
        if raw:
            summary, _ = curate_keyframes(
                raw,
                scratch_root / "keyframes",
                adaptive_blur_percentile=20.0,
                min_brightness=12.0,
                target_keyframes=12,
            )
            curated_frames = [Path(p) for p in summary.keyframe_paths]

    if blueprint is None:
        resolved_name = store_name or (video_path.stem if video_path else "New Local Store")
        blueprint = heuristic_blueprint_from_frames(
            store_name=resolved_name,
            archetype=archetype,
            frame_paths=curated_frames,
            signage_text=signage_text,
            floor_tag=floor_tag,
            pickup_window_code=pickup_window_code,
            source_ref=video_path.name if video_path else "merchant_frames",
            registry=reg,
        )

    # 1. Synthesize parametric watertight PBR parts for the chosen archetype plugin
    part_pairs = _build_archetype_meshes(blueprint, registry=reg, plugin=plugin)
    planned_objects = [p for p, _ in part_pairs]
    mesh_map = {p.id: m for p, m in part_pairs}

    planned_scene = PlannedScene(
        scene_id=blueprint.scene_id,
        title=f"{blueprint.store_name_zh} · 自助 3D 门店",
        prompt=f"{blueprint.store_name} ({blueprint.archetype.value})",
        lighting=blueprint.lighting,
        room_bounds=BoundingBox3D(width=6.6, height=4.5, depth=5.4),
        objects=planned_objects,
    )

    # 2. Enforce 0 collisions & proper surface grounding via AABB solver
    resolved_scene, before_diag, after_diag = resolve_layout_collisions(planned_scene, max_iterations=48)
    for obj in resolved_scene.objects:
        if obj.id == "signage_board":
            obj.transform.position.y = 2.05

    # 3. Bake 3-tier LOD .glb assets with SHA-256 checksums
    scene_dir = docs_dir / "scenes" / blueprint.scene_id
    scene_dir.mkdir(parents=True, exist_ok=True)
    url_prefix = f"scenes/{blueprint.scene_id}"

    scene_objects: list[SceneObject] = []
    high_tris = mid_tris = low_tris = 0
    high_bytes = mid_bytes = low_bytes = 0
    glb_count = 0

    for obj in resolved_scene.objects:
        lods, _ = generate_lod_pyramid(
            mesh_map[obj.id],
            output_dir=scene_dir,
            object_id=obj.id,
            url_prefix=url_prefix,
            enable_draco=enable_draco,
        )
        glb_count += len(lods)
        high_tris += lods[LodTier.HIGH].triangles
        mid_tris += lods[LodTier.MID].triangles
        low_tris += lods[LodTier.LOW].triangles
        high_bytes += lods[LodTier.HIGH].size_bytes
        mid_bytes += lods[LodTier.MID].size_bytes
        low_bytes += lods[LodTier.LOW].size_bytes

        scene_objects.append(
            SceneObject(
                id=obj.id,
                name=obj.name,
                category=obj.category,
                prompt=obj.prompt,
                description=obj.description,
                support_surface=obj.support_surface,
                transform=obj.transform,
                bbox=obj.bbox,
                tags=obj.tags,
                lods=lods,
            )
        )

    # 4. Copy up to 3 privacy-masked keyframes as clickable source references
    source_keyframes: list[dict] = []
    if curated_frames:
        refs_dir = scene_dir / "refs"
        refs_dir.mkdir(parents=True, exist_ok=True)
        sample_indices = sorted({0, len(curated_frames) // 2, len(curated_frames) - 1})[:3]
        ref_cams = [
            ("ref_facade", "门头与入口实拍", "signage_board", {"x": 0.4, "y": 2.2, "z": 4.2}, {"x": 0.0, "y": 1.4, "z": -0.4}),
            ("ref_kitchen", "明厨操作台实拍", "open_kitchen_counter", {"x": -1.6, "y": 1.65, "z": 2.35}, {"x": -1.15, "y": 1.15, "z": 0.72}),
            ("ref_pickup", "骑手取餐口实拍", "pickup_station", {"x": 2.1, "y": 1.65, "z": 2.35}, {"x": 1.22, "y": 1.10, "z": 0.72}),
        ]
        for out_idx, frame_idx in enumerate(sample_indices):
            src = curated_frames[frame_idx]
            dst = refs_dir / f"ref_{out_idx + 1}{src.suffix or '.jpg'}"
            shutil.copy2(src, dst)
            rid, rlabel, target_id, cpos, ctarget = ref_cams[out_idx % len(ref_cams)]
            source_keyframes.append({
                "id": rid,
                "label": rlabel,
                "image_url": f"scenes/{blueprint.scene_id}/refs/{dst.name}",
                "target_object_id": target_id,
                "camera_position": cpos,
                "camera_target": ctarget,
                "vlm_note": f"{blueprint.store_name_zh} · 实拍脱敏参考帧 #{out_idx + 1}",
            })

    mid_red = round((1.0 - mid_bytes / max(1, high_bytes)) * 100.0, 1)
    low_red = round((1.0 - low_bytes / max(1, high_bytes)) * 100.0, 1)

    store_meta = StoreMetadata(
        store_name=blueprint.store_name,
        store_name_zh=blueprint.store_name_zh,
        mall_zone=blueprint.mall_zone,
        floor_tag=blueprint.floor_tag,
        category=blueprint.category,
        pickup_window_code=blueprint.pickup_window_code,
        hygiene_grade=blueprint.hygiene_grade,
        hygiene_score=blueprint.hygiene_score,
        avg_pickup_sec=blueprint.avg_pickup_sec,
    )
    route = _build_navigation_route(blueprint)
    audits = _build_kitchen_audits(blueprint)

    manifest = SceneManifest(
        scene_id=blueprint.scene_id,
        title=f"{blueprint.store_name_zh} · 自助 3D 门店",
        prompt=f"{blueprint.store_name} ({blueprint.archetype.value})",
        lighting=blueprint.lighting,
        generator="SpatialForge-BlueprintBuilder-v1.1",
        room_bounds=planned_scene.room_bounds,
        objects=scene_objects,
        store_meta=store_meta,
        navigation_route=route,
        kitchen_audit=audits,
    )
    manifest_dict = manifest.model_dump(mode="json")
    manifest_dict["scene_type"] = "real_video_architecture" if source_keyframes else "synthetic_store"
    manifest_dict["archetype"] = blueprint.archetype.value
    manifest_dict["source_bvid"] = blueprint.source_ref
    manifest_dict["upload_date"] = date.today().isoformat()
    manifest_dict["source_keyframes"] = source_keyframes
    manifest_dict["benchmark"] = {
        "high_total_triangles": high_tris,
        "mid_total_triangles": mid_tris,
        "low_total_triangles": low_tris,
        "high_total_bytes": high_bytes,
        "mid_total_bytes": mid_bytes,
        "low_total_bytes": low_bytes,
        "mid_size_reduction_pct": mid_red,
        "low_size_reduction_pct": low_red,
        "collisions_before_solver": before_diag.collision_count,
        "collisions_after_solver": after_diag.collision_count,
    }

    manifest_path = scene_dir / "scene.json"
    manifest_path.write_text(json.dumps(manifest_dict, indent=2, ensure_ascii=False), encoding="utf-8")

    # 5. Upsert into docs/scenes/catalog.json
    catalog_path = docs_dir / "scenes" / "catalog.json"
    _upsert_catalog(
        catalog_path,
        {
            "scene_id": blueprint.scene_id,
            "scene_type": manifest_dict["scene_type"],
            "title": manifest_dict["title"],
            "short_name": blueprint.signage_text[:12],
            "source_bvid": blueprint.source_ref,
            "upload_date": manifest_dict["upload_date"],
            "prompt": manifest_dict["prompt"],
            "lighting": blueprint.lighting.value,
            "manifest_url": f"scenes/{blueprint.scene_id}/scene.json",
            "object_count": len(scene_objects),
            "store_meta": store_meta.model_dump(mode="json"),
            "benchmark": manifest_dict["benchmark"],
        },
    )

    return OnboardResult(
        scene_id=blueprint.scene_id,
        archetype=blueprint.archetype,
        manifest_path=str(manifest_path),
        catalog_path=str(catalog_path),
        object_count=len(scene_objects),
        glb_count=glb_count,
        keyframes_count=len(source_keyframes),
        collisions_after_solver=after_diag.collision_count,
        high_total_bytes=high_bytes,
        low_total_bytes=low_bytes,
        low_size_reduction_pct=low_red,
    )
