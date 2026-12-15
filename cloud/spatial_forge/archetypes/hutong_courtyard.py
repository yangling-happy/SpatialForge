"""Historic Hutong Courtyard Storefront Archetype Plugin."""

from __future__ import annotations

import trimesh

from ..geometry_primitives import box_mesh, cylinder_mesh
from ..schemas import LightingPreset, StoreArchetype, StoreBlueprint
from .base import ArchetypeSpec, MaterialPalette, StoreArchetypePlugin
from .registry import register_archetype


class HutongCourtyardArchetype(StoreArchetypePlugin):
    """Traditional grey-brick courtyard shop with pitched barrel-tile eave and crimson colonnade."""

    spec = ArchetypeSpec(
        archetype_id=StoreArchetype.HUTONG_COURTYARD.value,
        primary_color="#991b1b",
        accent_color="#d97706",
        floor_tag="1F 院落",
        mall_zone="历史街区 · 独立院落门店",
        category="Courtyard Cafe & Craft",
        lighting=LightingPreset.MARS_ORBIT,
        waypoints=(
            ("① 胡同拱门入口", "穿过砖雕院门并沿青石板路步入", "corridor", 0.0),
            ("② 院落外摆区", "绕过中庭景树面向深木落地玻璃门", "entrance", 12.0),
            ("③ 吧台取餐窗", "推门左侧窗口报单号快速提取", "pickup", 19.5),
        ),
        audits=(
            ("深木落地窗吧台", "意式机与器皿陈列整齐，光源通透", 97),
            ("后场洗涤台", "冷热水分区明确，地面防滑无积水", 96),
            ("院落打包台", "环保外带杯与防洒托盘规范收纳", 98),
        ),
    )

    def wall_rgba(self) -> tuple[int, int, int, int]:
        return (146, 150, 156, 255)

    def decorate_building_shell(
        self,
        building: trimesh.Scene,
        palette: MaterialPalette,
        blueprint: StoreBlueprint,
    ) -> None:
        building.add_geometry(
            box_mesh((4.65, 0.24, 2.25), (0.0, 2.45, 0.05), palette.roof, subdivide=2),
            node_name="pitched_eave",
        )
        building.add_geometry(
            box_mesh((4.35, 0.34, 1.20), (0.0, 2.72, 0.0), palette.roof, subdivide=2),
            node_name="roof_ridge",
        )
        for px in (-1.9, -0.65, 0.65, 1.9):
            building.add_geometry(
                cylinder_mesh(0.08, 2.35, (px, 1.18, 0.95), palette.primary, sections=18),
                node_name=f"pillar_{px}",
            )


register_archetype(HutongCourtyardArchetype)
