"""Tests for OCP ArchetypeRegistry, custom 5th archetype plugin, and shared PBR geometry/texture kernel."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import trimesh

from spatial_forge.archetypes import (
    DEFAULT_REGISTRY,
    ArchetypeSpec,
    MaterialPalette,
    StoreArchetypePlugin,
    list_archetypes,
)
from spatial_forge.blueprint_builder import default_blueprint, onboard_store
from spatial_forge.geometry_primitives import (
    add_box,
    add_cylinder,
    add_textured_panel,
    assign_triplanar_uv,
    box_mesh,
    hex_to_rgb,
    normalize_to_origin_ground,
    pbr_material,
    pbr_triplet_material,
)
from spatial_forge.schemas import (
    BoundingBox3D,
    LightingPreset,
    PlannedObject,
    StoreArchetype,
    StoreBlueprint,
    Transform3D,
    Vec3,
)
from spatial_forge.texture_factory import (
    make_firelane_asphalt_pbr,
    make_grey_brick_pbr,
    make_grey_roof_tile_pbr,
    make_snow_cobble_pbr,
    make_stainless_pbr,
    make_terrazzo_tactile_pbr,
    make_tile_wall_pbr,
    make_wood_pbr,
    render_signage_texture,
)


class NightMarketStallPlugin(StoreArchetypePlugin):
    """5th custom store archetype added purely via plugin registration (zero core edits)."""

    spec = ArchetypeSpec(
        archetype_id="night_market_stall",
        primary_color="#be123c",
        accent_color="#facc15",
        floor_tag="夜市主街",
        mall_zone="露天夜市 · 铁板明厨档口",
        category="Night Market Stall",
        lighting=LightingPreset.CYBERPUNK,
        waypoints=(
            ("① 夜市牌坊", "穿过红灯笼牌坊直行 20 米", "corridor", 0.0),
            ("② 铁板档口", "左侧亮黄灯箱即为摊位", "entrance", 15.0),
            ("③ 骑手侧窗", "右侧保温台报号即取", "pickup", 21.0),
        ),
        audits=(
            ("铁板明厨台", "防风透明玻璃罩齐全", 95),
            ("冷鲜食材盒", "加冰加盖密封保鲜", 96),
            ("骑手侧窗", "出餐与排队分流", 97),
        ),
    )

    def roof_rgba(self) -> tuple[int, int, int, int]:
        return (180, 32, 48, 255)

    def decorate_building_shell(
        self,
        building: trimesh.Scene,
        palette: MaterialPalette,
        blueprint: StoreBlueprint,
    ) -> None:
        building.add_geometry(
            box_mesh((4.8, 0.16, 2.5), (0.0, 2.48, 0.22), palette.roof, subdivide=2),
            node_name="striped_awning",
        )
        building.add_geometry(
            box_mesh((4.5, 0.12, 0.12), (0.0, 2.34, 1.42), palette.glow, subdivide=1),
            node_name="lantern_bar",
        )

    def extra_scene_parts(
        self,
        palette: MaterialPalette,
        blueprint: StoreBlueprint,
    ) -> list[tuple[PlannedObject, trimesh.Scene]]:
        cart = trimesh.Scene()
        add_box(cart, (0.72, 0.78, 0.48), (0.0, 0.39, 0.0), palette.accent, "beverage_cart")
        add_cylinder(cart, 0.14, 0.36, (0.0, 0.96, 0.0), palette.glow, "neon_banner_post")
        return [
            (
                PlannedObject(
                    id="night_market_beverage_cart",
                    name="夜市冷饮副车",
                    category="custom_plugin_prop",
                    prompt=f"{blueprint.store_name}: custom plugin beverage cart",
                    support_surface="diorama_base",
                    transform=Transform3D(position=Vec3(x=2.35, y=0.20, z=0.55)),
                    bbox=BoundingBox3D(width=0.76, height=1.18, depth=0.52),
                    tags=["custom", "plugin", "night_market"],
                ),
                cart,
            )
        ]


def test_default_registry_contains_all_builtin_archetypes() -> None:
    expected = sorted(a.value for a in StoreArchetype)
    assert list_archetypes() == expected
    for arch in StoreArchetype:
        plugin = DEFAULT_REGISTRY.get(arch)
        assert plugin.archetype_id == arch.value
        assert len(plugin.spec.waypoints) >= 3
        assert len(plugin.spec.audits) >= 3


def test_registry_duplicate_guard_and_custom_5th_plugin_onboard(tmp_path: Path) -> None:
    isolated = DEFAULT_REGISTRY.clone()
    registered = isolated.register(NightMarketStallPlugin)
    assert isolated.has("night_market_stall")
    assert len(isolated.list_ids()) == len(StoreArchetype) + 1

    with pytest.raises(KeyError):
        isolated.register(NightMarketStallPlugin)

    # Override succeeds cleanly
    isolated.register(NightMarketStallPlugin, override=True)

    # Onboard end-to-end using custom plugin hook (zero modifications to blueprint_builder.py)
    bp = default_blueprint(
        "东门夜市炭烤鲜鱿",
        StoreArchetype.URBAN_VILLAGE_STREET,
        scene_id="night_market_squid",
        signage_text="东门夜市鲜鱿",
        pickup_window_code="N08",
        registry=isolated,
    )
    docs_dir = tmp_path / "docs"
    res = onboard_store(
        docs_dir=docs_dir,
        blueprint=bp,
        work_dir=tmp_path / "work",
        enable_draco=False,
        registry=isolated,
        plugin=registered,
    )

    assert res.collisions_after_solver == 0
    manifest = json.loads(Path(res.manifest_path).read_text(encoding="utf-8"))
    obj_ids = {o["id"] for o in manifest["objects"]}
    assert "night_market_beverage_cart" in obj_ids
    assert len(manifest["objects"]) == 9


def test_shared_geometry_and_pbr_texture_factory() -> None:
    assert hex_to_rgb("#167644") == (22, 118, 68)
    assert hex_to_rgb("bad", (1, 2, 3)) == (1, 2, 3)

    sign = render_signage_texture("测试门头", "B1-01 · 取餐 A1", size=(512, 160))
    assert sign.size == (512, 160)

    for triplet in (
        make_tile_wall_pbr((220, 220, 215), (140, 140, 138), size=64),
        make_grey_brick_pbr(size=64),
        make_grey_roof_tile_pbr(size=64),
        make_wood_pbr(size=64),
        make_stainless_pbr(size=64),
        make_firelane_asphalt_pbr(size=128),
        make_terrazzo_tactile_pbr(size=128),
        make_snow_cobble_pbr(size=128),
    ):
        albedo, normal, orm = triplet
        assert albedo.size == normal.size == orm.size
        mat = pbr_triplet_material("test_pbr", triplet)
        assert mat.baseColorTexture is not None
        assert mat.normalTexture is not None
        assert mat.metallicRoughnessTexture is not None

    scene = trimesh.Scene()
    mat = pbr_material("demo", (120, 140, 160, 255))
    add_box(scene, (1.0, 2.0, 1.0), (2.0, 3.0, -1.0), mat, "b1")
    add_textured_panel(scene, 1.0, 0.5, (0.0, 1.0, 0.5), mat, "p1", orientation="front")
    normalize_to_origin_ground(scene)
    assert abs(float(scene.bounds[0][1])) < 1e-4

    raw_box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    uv_box = assign_triplanar_uv(raw_box)
    assert uv_box.visual.uv is not None
    assert len(uv_box.visual.uv) == len(uv_box.vertices)
