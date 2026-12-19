"""Anti-leakage, PNG metadata scrubbing, and canonical v1.0.0 dataset integrity tests."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, PngImagePlugin

from spatialforge_bench.anti_leakage import (
    OPAQUE_IMAGE_PATTERN,
    audit_prompt_leakage,
    has_png_text_metadata,
    make_opaque_image_name,
    strip_png_metadata,
)
from spatialforge_bench.dataset_generator import verify_dataset_integrity
from spatialforge_bench.schemas import BenchmarkSample, LodTier, PromptPayload, TaskType

REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_DATASET = REPO_ROOT / "docs" / "bench" / "datasets" / "v1.0.0"


def test_opaque_image_naming_and_png_metadata_scrubbing() -> None:
    img = Image.new("RGB", (64, 48), (40, 80, 120))
    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", "real_sz_baozi_secret_scene_id")
    buf = io.BytesIO()
    img.save(buf, format="PNG", pnginfo=info)
    dirty_bytes = buf.getvalue()
    assert has_png_text_metadata(dirty_bytes)

    clean_bytes = strip_png_metadata(dirty_bytes)
    assert not has_png_text_metadata(clean_bytes)

    opaque = make_opaque_image_name(clean_bytes, salt="test_seed")
    assert OPAQUE_IMAGE_PATTERN.match(opaque)
    assert "baozi" not in opaque


def test_prompt_leakage_auditor_catches_filenames_scene_ids_and_object_ids() -> None:
    leaking_sample = BenchmarkSample(
        sample_id="s1",
        task_type=TaskType.OBJECT_LOCALIZATION,
        scene_id="real_sz_baozi",
        lod_tier=LodTier.LOW,
        view_ids=["v1"],
        prompt=PromptPayload(
            sample_id="s1",
            task_type=TaskType.OBJECT_LOCALIZATION,
            instruction="Find sz_bamboo_steamer_tower in real_sz_baozi using steamer_low.glb",
            instruction_zh="定位 sz_bamboo_steamer_tower",
            image_files=["real_sz_baozi_low.png"],
        ),
        ground_truth={},
    )
    violations = audit_prompt_leakage(leaking_sample, forbidden_object_ids=["sz_bamboo_steamer_tower"])
    assert len(violations) >= 4

    clean_sample = BenchmarkSample(
        sample_id="s2",
        task_type=TaskType.OBJECT_LOCALIZATION,
        scene_id="real_sz_baozi",
        lod_tier=LodTier.LOW,
        view_ids=["v1"],
        prompt=PromptPayload(
            sample_id="s2",
            task_type=TaskType.OBJECT_LOCALIZATION,
            instruction="Locate the stacked bamboo steamer counter in the image.",
            instruction_zh="在画面中定位多层竹蒸笼热蒸台。",
            image_files=["obs_a1b2c3d4e5f6.png"],
        ),
        ground_truth={},
    )
    assert audit_prompt_leakage(clean_sample, forbidden_object_ids=["sz_bamboo_steamer_tower"]) == []


def test_canonical_v1_dataset_checksums_anti_leakage_and_clean_pngs() -> None:
    assert CANONICAL_DATASET.exists(), f"Missing canonical dataset at {CANONICAL_DATASET}"
    info = verify_dataset_integrity(CANONICAL_DATASET)
    assert info["version"] == "1.0.0"
    assert info["views"] >= 100
    assert info["samples"] >= 150
    assert info["episodes"] >= 10
    assert len(info["tasks_covered"]) == 8

    # Spot-check PNG metadata stripping across canonical images
    pngs = sorted((CANONICAL_DATASET / "images").glob("*.png"))
    assert len(pngs) == info["views"]
    for p in pngs[:15]:
        assert OPAQUE_IMAGE_PATTERN.match(p.name)
        assert not has_png_text_metadata(p.read_bytes())
