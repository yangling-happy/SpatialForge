"""Shopping-Mall Open-Kitchen Stall Archetype Plugin."""

from __future__ import annotations

import trimesh

from ..geometry_primitives import box_mesh
from ..schemas import LightingPreset, StoreArchetype, StoreBlueprint
from .base import ArchetypeSpec, MaterialPalette, StoreArchetypePlugin
from .registry import register_archetype


class MallOpenKitchenArchetype(StoreArchetypePlugin):
    """Commercial-complex open kitchen with illuminated soffit and warm timber slat framing."""

    spec = ArchetypeSpec(
        archetype_id=StoreArchetype.MALL_OPEN_KITCHEN.value,
        primary_color="#0f766e",
        accent_color="#38bdf8",
        floor_tag="B1-12",
        mall_zone="商业综合体 · 明厨餐饮区",
        category="Mall Open Kitchen",
        lighting=LightingPreset.STUDIO,
        waypoints=(
            ("① 商场扶梯口", "下扶梯直行经过中庭指示牌", "corridor", 0.0),
            ("② 餐饮区拐角", "沿左侧玻璃明厨长廊直走 10 米", "entrance", 11.0),
            ("③ 闪取窗口", "直达骑手保温架核验单号取餐", "pickup", 18.0),
        ),
        audits=(
            ("全透明不锈钢明厨", "304 不锈钢台面与明火区实时可见", 98),
            ("冷链食材备餐柜", "密封冷链分装，温控数显正常", 97),
            ("非接触取餐架", "分层保温格位编号清晰无混放", 98),
        ),
    )

    def decorate_building_shell(
        self,
        building: trimesh.Scene,
        palette: MaterialPalette,
        blueprint: StoreBlueprint,
    ) -> None:
        building.add_geometry(
            box_mesh((4.4, 0.26, 2.05), (0.0, 2.46, 0.05), palette.primary, subdivide=2),
            node_name="mall_soffit",
        )
        building.add_geometry(
            box_mesh((3.8, 0.08, 0.14), (0.0, 2.26, 0.98), palette.glow, subdivide=1),
            node_name="soffit_light",
        )
        for sx in (-1.8, -1.62, 1.62, 1.8):
            building.add_geometry(
                box_mesh((0.08, 2.1, 0.10), (sx, 1.15, 0.95), palette.wood, subdivide=1),
                node_name=f"slat_{sx}",
            )


register_archetype(MallOpenKitchenArchetype)
