"""Single-Source-of-Truth loader for repo-level JSON specs under `contracts/`."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any


def resolve_repo_root(docs_dir: Path | None = None) -> Path:
    if docs_dir is not None:
        resolved = docs_dir.resolve()
        return resolved.parent if resolved.name == "docs" else resolved
    env_root = os.environ.get("SPATIALFORGE_REPO_ROOT")
    if env_root:
        return Path(env_root).resolve()
    # cloud/spatial_forge/contracts_loader.py -> repo root is 2 parents above cloud/
    return Path(__file__).resolve().parents[2]


def resolve_contracts_dir() -> Path:
    env_contracts = os.environ.get("SPATIALFORGE_CONTRACTS_DIR")
    if env_contracts:
        return Path(env_contracts).resolve()
    return resolve_repo_root() / "contracts"


@lru_cache(maxsize=8)
def load_contract_json(filename: str) -> dict[str, Any]:
    path = resolve_contracts_dir() / filename
    return json.loads(path.read_text(encoding="utf-8"))


def load_archetype_specs() -> dict[str, Any]:
    return load_contract_json("archetype-specs.json")


def load_mcp_tools_spec() -> dict[str, Any]:
    return load_contract_json("mcp-tools.json")
