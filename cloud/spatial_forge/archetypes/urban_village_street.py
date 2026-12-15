"""Urban-Village Streetfront Open-Kitchen Archetype Plugin."""

from __future__ import annotations

import trimesh

from ..geometry_primitives import box_mesh, cylinder_mesh
from ..schemas import LightingPreset, StoreArchetype, StoreBlueprint
from .base import ArchetypeSpec, MaterialPalette, StoreArchetypePlugin
from .registry import register_archetype


class UrbanVillageStreetArchetype(StoreArchetypePlugin):
    """Handshake-building tiled streetfront with glazed eave, parapet, rooftop tank, and AC unit."""

    spec = ArchetypeSpec(
        archetype_id=StoreArchetype.URBAN_VILLAGE_STREET.value,
        primary_color="#167644",
        accent_color="#f59e0b",
        floor_tag="1F 临街",
        mall_zone="城中村主巷 · 临街明厨",
        category="Urban-Village Open Kitchen",
        lighting=LightingPreset.ZEN_DAYLIGHT,
        waypoints=(
            ("① 巷口地标", "沿消防通道主巷直行 18 米", "corridor", 0.0),
            ("② 临街门头", "右侧可见醒目主招牌与外摆区", "entrance", 14.0),
            ("③ 骑手快取窗", "免排队直达明厨快取窗核销取餐", "pickup", 22.0),
        ),
        audits=(
            ("临街开放明厨", "玻璃透视操作台整洁，工具分区摆放", 96),
            ("热食加工区", "排烟罩与不锈钢操作台无油渍堆积", 95),
            ("骑手快取台", "出餐与取餐分离，保温箱整齐标注", 97),
        ),
    )

    def roof_rgba(self) -> tuple[int, int, int, int]:
        return (36, 98, 66, 255)

    def decorate_building_shell(
        self,
        building: trimesh.Scene,
        palette: MaterialPalette,
        blueprint: StoreBlueprint,
    ) -> None:
        building.add_geometry(
            box_mesh((4.55, 0.22, 2.15), (0.0, 2.42, 0.12), palette.roof, subdivide=2),
            node_name="glazed_eave",
        )
        building.add_geometry(
            box_mesh((4.24, 0.35, 1.88), (0.0, 2.66, 0.0), palette.wall, subdivide=1),
            node_name="parapet",
        )
        building.add_geometry(
            cylinder_mesh(0.32, 0.65, (-1.45, 3.05, -0.35), palette.steel, sections=20),
            node_name="water_tank",
        )
        building.add_geometry(
            box_mesh((0.55, 0.42, 0.28), (1.78, 1.85, 1.02), palette.steel, subdivide=1),
            node_name="ac_unit",
        )


register_archetype(UrbanVillageStreetArchetype)
