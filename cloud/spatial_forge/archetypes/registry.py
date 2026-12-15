"""Extensible Archetype Plugin Registry (OCP-compliant)."""

from __future__ import annotations

from ..schemas import StoreArchetype
from .base import StoreArchetypePlugin


def _normalize_key(key: StoreArchetype | str) -> str:
    return key.value if isinstance(key, StoreArchetype) else str(key).strip()


class ArchetypeRegistry:
    """Thread-safe-by-convention registry mapping archetype IDs to `StoreArchetypePlugin` instances."""

    def __init__(self) -> None:
        self._plugins: dict[str, StoreArchetypePlugin] = {}

    def register(
        self,
        plugin_or_cls: StoreArchetypePlugin | type[StoreArchetypePlugin],
        *,
        override: bool = False,
    ) -> StoreArchetypePlugin:
        """Register a plugin instance or class (also usable as a class decorator)."""
        plugin = plugin_or_cls() if isinstance(plugin_or_cls, type) else plugin_or_cls
        key = _normalize_key(plugin.archetype_id)
        if not key:
            raise ValueError("Archetype plugin must declare a non-empty archetype_id")
        if key in self._plugins and not override:
            raise KeyError(f"Archetype '{key}' is already registered (pass override=True to replace)")
        self._plugins[key] = plugin
        return plugin

    def unregister(self, key: StoreArchetype | str) -> StoreArchetypePlugin | None:
        return self._plugins.pop(_normalize_key(key), None)

    def get(self, key: StoreArchetype | str) -> StoreArchetypePlugin:
        norm = _normalize_key(key)
        if norm not in self._plugins:
            available = ", ".join(sorted(self._plugins))
            raise KeyError(f"Unknown store archetype '{norm}'. Registered: [{available}]")
        return self._plugins[norm]

    def has(self, key: StoreArchetype | str) -> bool:
        return _normalize_key(key) in self._plugins

    def list_ids(self) -> list[str]:
        return sorted(self._plugins.keys())

    def defaults_map(self) -> dict[StoreArchetype | str, dict]:
        out: dict[StoreArchetype | str, dict] = {}
        for key, plugin in self._plugins.items():
            try:
                enum_key: StoreArchetype | str = StoreArchetype(key)
            except ValueError:
                enum_key = key
            out[enum_key] = plugin.spec.to_defaults_dict()
        return out

    def clone(self) -> ArchetypeRegistry:
        """Create an isolated shallow copy of the registry (handy for custom plugin tests)."""
        copy = ArchetypeRegistry()
        copy._plugins.update(self._plugins)
        return copy


DEFAULT_REGISTRY = ArchetypeRegistry()


def register_archetype(
    plugin_or_cls: StoreArchetypePlugin | type[StoreArchetypePlugin],
    *,
    override: bool = False,
) -> StoreArchetypePlugin:
    return DEFAULT_REGISTRY.register(plugin_or_cls, override=override)


def get_archetype(key: StoreArchetype | str) -> StoreArchetypePlugin:
    return DEFAULT_REGISTRY.get(key)


def list_archetypes() -> list[str]:
    return DEFAULT_REGISTRY.list_ids()
