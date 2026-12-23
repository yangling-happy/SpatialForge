"""Cross-stack JSON Schema SSOT Contract Validation Suite.

Validates all 6 production `docs/scenes/*/scene.json` manifests, Python Pydantic
`StoreBlueprint` / `onboard_store` outputs, and schema definitions under `contracts/`
using a zero-dependency Draft 2020-12 JSON Schema validator.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from spatial_forge.blueprint_builder import default_blueprint, onboard_store
from spatial_forge.schemas import StoreArchetype

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACTS_DIR = REPO_ROOT / "contracts"
DOCS_DIR = REPO_ROOT / "docs"


def _resolve_ref(root_schema: dict, ref: str) -> dict:
    assert ref.startswith("#/"), f"Unsupported external $ref: {ref}"
    node = root_schema
    for part in ref[2:].split("/"):
        node = node[part]
    return node


def _check_type(value: object, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    raise AssertionError(f"Unsupported schema type: {expected}")


def validate_against_schema(
    instance: object,
    schema: dict,
    *,
    root: dict | None = None,
    path: str = "$",
) -> list[str]:
    """Validate a JSON value against a Draft 2020-12 schema subset and return error strings."""
    root = root or schema
    if "$ref" in schema:
        schema = _resolve_ref(root, schema["$ref"])

    errors: list[str] = []
    expected_type = schema.get("type")
    if expected_type is not None:
        allowed = [expected_type] if isinstance(expected_type, str) else list(expected_type)
        if not any(_check_type(instance, t) for t in allowed):
            errors.append(f"{path}: expected type {allowed}, got {type(instance).__name__}")
            return errors

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: value {instance!r} not in enum {schema['enum']}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: length {len(instance)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: length {len(instance)} > maxLength {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: {instance!r} does not match pattern {schema['pattern']}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            errors.append(f"{path}: {instance} <= exclusiveMinimum {schema['exclusiveMinimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")

    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path}: missing required key '{req}'")
        for prop, prop_schema in schema.get("properties", {}).items():
            if prop in instance:
                errors.extend(
                    validate_against_schema(instance[prop], prop_schema, root=root, path=f"{path}.{prop}")
                )

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: array len {len(instance)} < minItems {schema['minItems']}")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: array len {len(instance)} > maxItems {schema['maxItems']}")
        if "items" in schema:
            for idx, item in enumerate(instance):
                errors.extend(
                    validate_against_schema(item, schema["items"], root=root, path=f"{path}[{idx}]")
                )

    return errors


def test_all_production_scene_manifests_match_ssot_schema() -> None:
    schema = json.loads((CONTRACTS_DIR / "scene-manifest.schema.json").read_text(encoding="utf-8"))
    catalog = json.loads((DOCS_DIR / "scenes" / "catalog.json").read_text(encoding="utf-8"))
    assert len(catalog["scenes"]) >= 6

    for entry in catalog["scenes"]:
        manifest_path = DOCS_DIR / entry["manifest_url"]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        errs = validate_against_schema(manifest, schema)
        assert not errs, f"{manifest_path} failed SSOT contract:\n" + "\n".join(errs)


def test_python_pydantic_blueprints_and_onboard_output_match_ssot_schemas(tmp_path: Path) -> None:
    bp_schema = json.loads((CONTRACTS_DIR / "store-blueprint.schema.json").read_text(encoding="utf-8"))
    scene_schema = json.loads((CONTRACTS_DIR / "scene-manifest.schema.json").read_text(encoding="utf-8"))

    for arch in StoreArchetype:
        bp = default_blueprint(f"Contract Store {arch.value}", arch, pickup_window_code="C08")
        errs = validate_against_schema(bp.model_dump(mode="json"), bp_schema)
        assert not errs, f"Blueprint {arch.value} failed SSOT schema:\n" + "\n".join(errs)

    res = onboard_store(
        docs_dir=tmp_path / "docs",
        store_name="契约校验门店",
        archetype=StoreArchetype.UNDERGROUND_MALL_B1,
        signage_text="契约门店",
        pickup_window_code="V01",
        work_dir=tmp_path / "work",
        enable_draco=False,
    )
    manifest = json.loads(Path(res.manifest_path).read_text(encoding="utf-8"))
    errs = validate_against_schema(manifest, scene_schema)
    assert not errs, "onboard_store manifest failed SSOT schema:\n" + "\n".join(errs)


def test_python_mcp_tools_and_archetype_specs_match_ssot_contracts() -> None:
    """Enforce zero drift across contracts/archetype-specs.json, contracts/mcp-tools.json, and Python modules."""
    from spatial_forge.agent_api import validate_store_blueprint
    from spatial_forge.mcp_server import MCP_PROTOCOL_VERSION, TOOL_DEFINITIONS

    arch_specs = json.loads((CONTRACTS_DIR / "archetype-specs.json").read_text(encoding="utf-8"))
    mcp_specs = json.loads((CONTRACTS_DIR / "mcp-tools.json").read_text(encoding="utf-8"))
    val_schema = json.loads((CONTRACTS_DIR / "blueprint-validation.schema.json").read_text(encoding="utf-8"))

    # 1. Python StoreArchetype enum <-> contracts/archetype-specs.json 100% parity
    assert {a.value for a in StoreArchetype} == set(arch_specs["archetypes"].keys())
    assert len(arch_specs["core_fixture_aabbs"]) >= 6

    # 2. Python validate_store_blueprint output matches SSOT validation schema & budget table
    for arch_key, budget in arch_specs["archetypes"].items():
        bp = default_blueprint(f"SSOT {arch_key}", StoreArchetype(arch_key), pickup_window_code="S01")
        out = validate_store_blueprint(bp.model_dump(mode="json"))
        errs = validate_against_schema(out, val_schema)
        assert not errs, f"Python validate_store_blueprint({arch_key}) schema mismatch:\n" + "\n".join(errs)
        assert out["estimated_lod"]["high_kb"] == budget["high_kb"]
        assert out["estimated_lod"]["mid_kb"] == budget["mid_kb"]
        assert out["estimated_lod"]["low_kb"] == budget["low_kb"]
        assert out["estimated_lod"]["high_triangles"] == budget["high_tris"]

    # 3. Python MCP Server tool list <-> contracts/mcp-tools.json exact equality
    assert mcp_specs["protocol_version"] == MCP_PROTOCOL_VERSION
    assert mcp_specs["tools"] == TOOL_DEFINITIONS
    assert len(TOOL_DEFINITIONS) == 7
