"""End-to-end unit & integration tests for SpatialForge Cloud Pipeline."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from spatial_forge.asset_generator import ProceduralPBRGenerator
from spatial_forge.collision import diagnose_layout, resolve_layout_collisions
from spatial_forge.dataset_builder import (
    build_training_dataset,
    run_collision_solver_benchmark,
)
from spatial_forge.mesh_optimizer import generate_lod_pyramid
from spatial_forge.planner_agent import SpatialPlannerAgent
from spatial_forge.schemas import (
    BoundingBox3D,
    LightingPreset,
    LodTier,
    PlannedObject,
    PlannedScene,
    Transform3D,
    Vec3,
)
from spatial_forge.server import create_app


def test_collision_solver_resolves_overlaps_and_floating() -> None:
    scene = PlannedScene(
        scene_id="overlap_test",
        title="Overlap Test",
        prompt="test",
        lighting=LightingPreset.STUDIO,
        room_bounds=BoundingBox3D(width=4.0, height=3.0, depth=4.0),
        objects=[
            PlannedObject(
                id="desk",
                name="Desk",
                category="desk",
                prompt="desk",
                support_surface="floor",
                transform=Transform3D(position=Vec3(x=0.0, y=0.2, z=0.0)),  # floating!
                bbox=BoundingBox3D(width=2.0, height=0.8, depth=1.0),
            ),
            PlannedObject(
                id="lamp_a",
                name="Lamp A",
                category="lamp",
                prompt="lamp",
                support_surface="desk",
                transform=Transform3D(position=Vec3(x=0.0, y=1.1, z=0.0)),  # floating + colliding
                bbox=BoundingBox3D(width=0.3, height=0.4, depth=0.3),
            ),
            PlannedObject(
                id="lamp_b",
                name="Lamp B",
                category="lamp",
                prompt="lamp",
                support_surface="desk",
                transform=Transform3D(position=Vec3(x=0.05, y=0.95, z=0.02)),  # floating + colliding with lamp_a
                bbox=BoundingBox3D(width=0.3, height=0.4, depth=0.3),
            ),
        ],
    )

    resolved, before, after = resolve_layout_collisions(scene)
    assert before.collision_count >= 1
    assert len(before.floating_objects) >= 2
    assert after.collision_count == 0
    assert len(after.floating_objects) == 0
    assert after.validity_score == 1.0

    desk = next(o for o in resolved.objects if o.id == "desk")
    lamp_a = next(o for o in resolved.objects if o.id == "lamp_a")
    lamp_b = next(o for o in resolved.objects if o.id == "lamp_b")
    assert desk.transform.position.y == 0.0
    assert lamp_a.transform.position.y == 0.8
    assert lamp_b.transform.position.y == 0.8


def test_dataset_builder_and_solver_benchmark(tmp_path: Path) -> None:
    train_p, eval_p = build_training_dataset(tmp_path, num_train=12, num_eval=4)
    assert train_p.exists() and eval_p.exists()
    lines = train_p.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 12
    sample = json.loads(lines[0])
    assert len(sample["messages"]) == 3
    parsed = PlannedScene.model_validate_json(sample["messages"][2]["content"])
    diag = diagnose_layout(parsed)
    assert diag.collision_count == 0
    assert len(diag.floating_objects) == 0

    bench = run_collision_solver_benchmark(num_trials=15)
    assert bench["raw_llm_simulated"]["total_collisions"] > 0
    assert bench["after_spatial_solver"]["total_collisions"] == 0


def test_lod_pyramid_decimation_and_checksums(tmp_path: Path) -> None:
    obj = PlannedObject(
        id="holo_core",
        name="Holographic Core",
        category="hologram",
        prompt="holographic core",
        bbox=BoundingBox3D(width=0.3, height=0.4, depth=0.3),
    )
    gen = ProceduralPBRGenerator()
    mesh_scene = gen.generate(obj)
    lods, fidelity = generate_lod_pyramid(
        mesh_scene,
        output_dir=tmp_path,
        object_id=obj.id,
        url_prefix="/assets/test",
        enable_draco=False,
    )

    assert set(lods.keys()) == {LodTier.HIGH, LodTier.MID, LodTier.LOW}
    assert lods[LodTier.HIGH].triangles > lods[LodTier.MID].triangles > lods[LodTier.LOW].triangles
    assert lods[LodTier.HIGH].size_bytes > lods[LodTier.LOW].size_bytes
    assert len(lods[LodTier.HIGH].sha256) == 64
    assert fidelity["mid_chamfer_error_mm"] >= 0.0


def test_fastapi_sse_generation_and_spatial_focus(tmp_path: Path) -> None:
    app = create_app(assets_dir=tmp_path)
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # Trigger SSE scene generation
    with client.stream(
        "POST",
        "/api/v1/generate",
        json={"prompt": "赛博朋克风格极客工作台", "scene_id": "test_cyber"},
    ) as resp:
        assert resp.status_code == 200
        events = []
        for line in resp.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[len("data: ") :]))

    phases = [e["phase"] for e in events]
    assert "planning" in phases
    assert "resolving_layout" in phases
    assert "generating_assets" in phases
    assert "optimizing_lod" in phases
    assert phases[-1] == "ready"
    manifest = events[-1]["scene"]
    assert manifest["scene_id"] == "test_cyber"
    assert len(manifest["objects"]) >= 5

    # Verify spatial focus endpoint
    focus_resp = client.post(
        "/api/v1/focus",
        json={"scene_id": "test_cyber", "query": "放大看看机械键盘"},
    )
    assert focus_resp.status_code == 200
    focus = focus_resp.json()
    assert focus["object_id"] == "mech_keyboard"
    assert focus["score"] > 0

    # Verify static .glb asset serving
    first_url = manifest["objects"][0]["lods"]["low"]["url"]
    asset_resp = client.get(first_url)
    assert asset_resp.status_code == 200
    assert asset_resp.content[:4] == b"glTF"
