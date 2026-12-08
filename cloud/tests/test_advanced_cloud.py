"""Tests for multi-tier nested collision solver, SQLite job queue, and DPO physics evaluator."""

from __future__ import annotations

from pathlib import Path

from spatial_forge.collision import resolve_layout_collisions
from spatial_forge.dpo_evaluator import build_dpo_preference_dataset, score_layout_reward
from spatial_forge.job_queue import GenerationJobStore, JobStatus
from spatial_forge.schemas import (
    BoundingBox3D,
    LightingPreset,
    PlannedObject,
    PlannedScene,
    Transform3D,
    Vec3,
)


def test_nested_three_tier_support_hierarchy() -> None:
    """Verify floor -> workbench -> display_riser -> hero_helmet grounding & separation."""
    scene = PlannedScene(
        scene_id="nested_3tier",
        title="Nested 3-Tier Support",
        prompt="nested",
        lighting=LightingPreset.STUDIO,
        room_bounds=BoundingBox3D(width=4.0, height=3.0, depth=4.0),
        objects=[
            PlannedObject(
                id="bench",
                name="Bench",
                category="workbench",
                prompt="bench",
                support_surface="floor",
                transform=Transform3D(position=Vec3(x=0.0, y=0.15, z=0.0)),
                bbox=BoundingBox3D(width=2.0, height=0.76, depth=1.0),
            ),
            PlannedObject(
                id="riser",
                name="Display Riser",
                category="riser",
                prompt="riser",
                support_surface="bench",
                transform=Transform3D(position=Vec3(x=0.0, y=0.95, z=0.0)),
                bbox=BoundingBox3D(width=0.6, height=0.12, depth=0.5),
            ),
            PlannedObject(
                id="helmet",
                name="Hero Helmet",
                category="helmet",
                prompt="helmet",
                support_surface="riser",
                transform=Transform3D(position=Vec3(x=0.0, y=1.35, z=0.0)),
                bbox=BoundingBox3D(width=0.38, height=0.38, depth=0.38),
            ),
        ],
    )

    resolved, before, after = resolve_layout_collisions(scene)
    assert len(before.floating_objects) == 3
    assert after.collision_count == 0
    assert len(after.floating_objects) == 0

    by_id = {o.id: o for o in resolved.objects}
    assert by_id["bench"].transform.position.y == 0.0
    assert by_id["riser"].transform.position.y == 0.76
    assert by_id["helmet"].transform.position.y == 0.88


def test_sqlite_generation_job_store_lifecycle_and_cache(tmp_path: Path) -> None:
    store = GenerationJobStore(tmp_path / "jobs.db")
    job = store.enqueue("Minimalist architectural studio", lighting="studio")
    assert job.status == JobStatus.QUEUED

    running = store.update_progress(job.job_id, status=JobStatus.RUNNING, progress=0.45, phase="generating")
    assert running is not None and running.status == JobStatus.RUNNING

    done = store.update_progress(
        job.job_id,
        status=JobStatus.COMPLETED,
        progress=1.0,
        phase="ready",
        scene_id="studio_001",
    )
    assert done is not None
    assert done.duration_ms is not None and done.duration_ms >= 0.0
    assert store.find_cached_scene("  minimalist architectural studio ", lighting="STUDIO") == "studio_001"

    stats = store.summary_stats()
    assert stats["total_jobs"] == 1
    assert stats["counts"]["completed"] == 1


def test_dpo_preference_builder_produces_positive_reward_margin(tmp_path: Path) -> None:
    out_file = tmp_path / "dpo_pairs.jsonl"
    summary = build_dpo_preference_dataset(out_file, num_pairs=20, seed=7)
    assert out_file.exists()
    assert summary["pairs"] == 20
    assert summary["avg_chosen_reward"] > summary["avg_rejected_reward"]
    assert summary["avg_reward_margin"] > 0.2

    # Sanity check direct reward scorer
    valid_scene = PlannedScene(
        scene_id="r",
        title="R",
        prompt="p",
        room_bounds=BoundingBox3D(width=4.0, height=3.0, depth=4.0),
        objects=[
            PlannedObject(
                id="a",
                name="A",
                category="desk",
                prompt="a",
                support_surface="floor",
                transform=Transform3D(position=Vec3(x=0.0, y=0.0, z=0.0)),
                bbox=BoundingBox3D(width=1.8, height=0.75, depth=0.9),
            )
        ],
    )
    reward = score_layout_reward(valid_scene)
    assert reward.collision_score == 1.0
    assert reward.grounding_score == 1.0
