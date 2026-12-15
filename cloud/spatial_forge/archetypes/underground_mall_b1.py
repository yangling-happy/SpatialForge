"""Underground B1 Metro Arcade Archetype Plugin."""

from __future__ import annotations

import trimesh

from ..geometry_primitives import box_mesh
from ..schemas import LightingPreset, StoreArchetype, StoreBlueprint
from .base import ArchetypeSpec, MaterialPalette, StoreArchetypePlugin
from .registry import register_archetype


class UndergroundMallB1Archetype(StoreArchetypePlugin):
    """Subway concourse storefront with terrazzo floor, steel truss canopy, and LED fascia strip."""

    spec = ArchetypeSpec(
        archetype_id=StoreArchetype.UNDERGROUND_MALL_B1.value,
        primary_color="#ea580c",
        accent_color="#2563eb",
        floor_tag="B1 商业街",
        mall_zone="地铁连廊 · B1 下沉商业街",
        category="Underground Arcade · B1",
        lighting=LightingPreset.STUDIO,
        waypoints=(
            ("① 地铁站出口", "认准出口导向灯箱下扶梯至 B1 层", "corridor", 0.0),
            ("② B1 商业连廊", "下扶梯后右转沿玻璃橱窗连廊前行", "entrance", 16.5),
            ("③ 商铺取餐口", "橱窗右侧专属窗口核对尾号取餐", "pickup", 26.0),
        ),
        audits=(
            ("B1 透明橱窗", "前场展示柜明亮洁净，通道无遮挡", 96),
            ("饮品/轻食吧台", "操作台面干爽，原料加盖冷藏存放", 97),
            ("专属交接区", "高峰期骑手分流标识清晰明确", 95),
        ),
    )

    def floor_rgba(self) -> tuple[int, int, int, int]:
        return (188, 192, 198, 255)

    def wall_rgba(self) -> tuple[int, int, int, int]:
        return (146, 150, 156, 255)

    def decorate_building_shell(
        self,
        building: trimesh.Scene,
        palette: MaterialPalette,
        blueprint: StoreBlueprint,
    ) -> None:
        building.add_geometry(
            box_mesh((4.6, 0.22, 2.35), (0.0, 2.46, 0.15), palette.steel, subdivide=2),
            node_name="truss_canopy",
        )
        building.add_geometry(
            box_mesh((4.3, 0.06, 0.85), (0.0, 2.30, 1.15), palette.glass, subdivide=1),
            node_name="canopy_glass",
        )
        building.add_geometry(
            box_mesh((4.2, 0.10, 0.10), (0.0, 2.28, 1.55), palette.accent, subdivide=1),
            node_name="led_strip",
        )


register_archetype(UndergroundMallB1Archetype)
