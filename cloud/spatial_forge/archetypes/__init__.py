"""Pluginized store archetype registry and built-in architectural plugins."""

from __future__ import annotations

from .base import ArchetypeSpec, MaterialPalette, StoreArchetypePlugin
from .hutong_courtyard import HutongCourtyardArchetype
from .mall_open_kitchen import MallOpenKitchenArchetype
from .registry import (
    DEFAULT_REGISTRY,
    ArchetypeRegistry,
    get_archetype,
    list_archetypes,
    register_archetype,
)
from .underground_mall_b1 import UndergroundMallB1Archetype
from .urban_village_street import UrbanVillageStreetArchetype

__all__ = [
    "ArchetypeRegistry",
    "ArchetypeSpec",
    "DEFAULT_REGISTRY",
    "HutongCourtyardArchetype",
    "MallOpenKitchenArchetype",
    "MaterialPalette",
    "StoreArchetypePlugin",
    "UndergroundMallB1Archetype",
    "UrbanVillageStreetArchetype",
    "get_archetype",
    "list_archetypes",
    "register_archetype",
]
