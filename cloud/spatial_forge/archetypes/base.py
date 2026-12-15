"""Base abstractions for pluginized 3D Store Archetypes (Open/Closed Principle).

Adding a new store archetype (e.g., night-market stall, hospital lobby pharmacy,
airport kiosk) only requires subclassing `StoreArchetypePlugin` in a new module
and registering it with `ArchetypeRegistry` — zero edits to `blueprint_builder.py`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import trimesh

from ..schemas import LightingPreset, PlannedObject, StoreBlueprint


@dataclass(frozen=True)
class ArchetypeSpec:
    """Declarative defaults for a store archetype."""

    archetype_id: str
    primary_color: str
    accent_color: str
    floor_tag: str
    mall_zone: str
    category: str
    lighting: LightingPreset
    waypoints: tuple[tuple[str, str, str, float], ...]
    audits: tuple[tuple[str, str, int], ...]

    def to_defaults_dict(self) -> dict:
        return {
            "primary_color": self.primary_color,
            "accent_color": self.accent_color,
            "floor_tag": self.floor_tag,
            "mall_zone": self.mall_zone,
            "category": self.category,
            "lighting": self.lighting,
            "waypoints": list(self.waypoints),
            "audits": list(self.audits),
        }


@dataclass(frozen=True)
class MaterialPalette:
    """Prebuilt PBR materials passed to archetype geometry hooks."""

    plinth: trimesh.visual.material.PBRMaterial
    floor: trimesh.visual.material.PBRMaterial
    wall: trimesh.visual.material.PBRMaterial
    primary: trimesh.visual.material.PBRMaterial
    accent: trimesh.visual.material.PBRMaterial
    steel: trimesh.visual.material.PBRMaterial
    wood: trimesh.visual.material.PBRMaterial
    glass: trimesh.visual.material.PBRMaterial
    roof: trimesh.visual.material.PBRMaterial
    glow: trimesh.visual.material.PBRMaterial
    sign: trimesh.visual.material.PBRMaterial


class StoreArchetypePlugin(ABC):
    """Plugin interface defining appearance, roof silhouette, and extra fixtures."""

    spec: ArchetypeSpec

    @property
    def archetype_id(self) -> str:
        return self.spec.archetype_id

    def floor_rgba(self) -> tuple[int, int, int, int]:
        return (112, 118, 126, 255)

    def wall_rgba(self) -> tuple[int, int, int, int]:
        return (228, 224, 214, 255)

    def roof_rgba(self) -> tuple[int, int, int, int]:
        return (72, 76, 84, 255)

    @abstractmethod
    def decorate_building_shell(
        self,
        building: trimesh.Scene,
        palette: MaterialPalette,
        blueprint: StoreBlueprint,
    ) -> None:
        """Attach archetype-specific architectural details (roof, canopy, pillars, soffit)."""

    def extra_scene_parts(
        self,
        palette: MaterialPalette,
        blueprint: StoreBlueprint,
    ) -> list[tuple[PlannedObject, trimesh.Scene]]:
        """Optional extension hook for archetype-unique props placed on the diorama base."""
        return []
