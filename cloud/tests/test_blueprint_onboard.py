"""Tests for generic self-serve StoreBlueprint -> 3-tier LOD 3D store onboarding pipeline."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
import trimesh
from PIL import Image, ImageDraw

from spatial_forge.blueprint_builder import (
    default_blueprint,
    onboard_store,
    slugify_scene_id,
)
from spatial_forge.cli import main as cli_main
from spatial_forge.mesh_optimizer import sha256_file
from spatial_forge.schemas import ExternalHeroProp, StoreArchetype, Vec3


def _make_sample_frames(frames_dir: Path, count: int = 5) -> None:
    frames_dir.mkdir(parents=True, exist_ok=True)
    for i in range(count):
        im = Image.new("RGB", (320, 240), (35 + i * 8, 128, 84))
        draw = ImageDraw.Draw(im)
        for x in range(16, 304, 18):
            draw.line([(x, 12), (x, 228)], fill=(235, 240, 242), width=2)
        draw.rectangle([48 + i * 10, 56, 168 + i * 10, 178], fill=(224, 142, 48), outline=(20, 20, 24), width=3)
        im.save(frames_dir / f"frame_{i:03d}.jpg", quality=92)


@pytest.mark.parametrize("archetype", list(StoreArchetype))
def test_onboard_all_four_archetypes_zero_collisions_and_valid_glbs(
    tmp_path: Path, archetype: StoreArchetype
) -> None:
    frames_dir = tmp_path / "frames"
    _make_sample_frames(frames_dir, count=4)
    docs_dir = tmp_path / "docs"

    res = onboard_store(
        docs_dir=docs_dir,
        frames_dir=frames_dir,
        store_name=f"测试门店 {archetype.value}",
        archetype=archetype,
        signage_text="手工现做明厨",
        floor_tag="B1-09",
        pickup_window_code="P09",
        work_dir=tmp_path / "work",
        enable_draco=False,
    )

    assert res.archetype == archetype
    assert res.collisions_after_solver == 0
    assert res.object_count >= 8
    assert res.glb_count == res.object_count * 3
    assert res.keyframes_count >= 1
    assert res.low_total_bytes <= res.high_total_bytes

    manifest = json.loads(Path(res.manifest_path).read_text(encoding="utf-8"))
    assert manifest["store_meta"]["pickup_window_code"] == "P09"
    assert len(manifest["navigation_route"]["waypoints"]) >= 3
    assert len(manifest["kitchen_audit"]) >= 3
    assert len(manifest["source_keyframes"]) == res.keyframes_count
    assert manifest["benchmark"]["collisions_after_solver"] == 0

    for obj in manifest["objects"]:
        for tier in ("high", "mid", "low"):
            lod = obj["lods"][tier]
            glb_file = docs_dir / lod["url"]
            assert glb_file.exists()
            assert glb_file.read_bytes()[:4] == b"glTF"
            assert sha256_file(glb_file) == lod["sha256"]

    catalog = json.loads(Path(res.catalog_path).read_text(encoding="utf-8"))
    assert any(entry["scene_id"] == res.scene_id for entry in catalog["scenes"])


def test_onboard_with_external_hero_glb_and_cli(tmp_path: Path) -> None:
    # Build a synthetic sculpted external hero .glb prop
    hero_glb = tmp_path / "hero_mascot.glb"
    sphere = trimesh.creation.icosphere(subdivisions=2, radius=0.45)
    hero_glb.write_bytes(trimesh.Scene(sphere).export(file_type="glb"))

    bp = default_blueprint(
        "南山 B1 潮玩咖啡",
        StoreArchetype.UNDERGROUND_MALL_B1,
        scene_id="nanshan_b1_cafe",
        signage_text="南山潮玩咖啡",
        floor_tag="B1-A12",
        pickup_window_code="C12",
    )
    bp.hero_props.append(
        ExternalHeroProp(
            id="mascot_statue",
            name="定制潮玩吉祥物",
            glb_path=str(hero_glb),
            position=Vec3(x=0.35, y=0.0, z=1.45),
            target_height_m=1.1,
        )
    )
    bp_file = tmp_path / "blueprint.json"
    bp_file.write_text(bp.model_dump_json(indent=2), encoding="utf-8")

    frames_dir = tmp_path / "frames"
    _make_sample_frames(frames_dir, count=3)
    docs_dir = tmp_path / "docs"

    exit_code = cli_main([
        "onboard",
        "--blueprint",
        str(bp_file),
        "--frames-dir",
        str(frames_dir),
        "--docs-dir",
        str(docs_dir),
        "--work-dir",
        str(tmp_path / "work"),
        "--no-draco",
    ])
    assert exit_code == 0

    manifest_path = docs_dir / "scenes" / "nanshan_b1_cafe" / "scene.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    obj_ids = {o["id"] for o in manifest["objects"]}
    assert "mascot_statue" in obj_ids
    assert manifest["benchmark"]["collisions_after_solver"] == 0


def test_onboard_end_to_end_real_mp4_via_ffmpeg_when_installed(tmp_path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("ffmpeg not available in CI container")

    # Generate a crisp 2-second test MP4 video programmatically
    video_path = tmp_path / "merchant_walkthrough.mp4"
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=640x360:rate=10:duration=2",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        str(video_path),
    ]
    res_ff = subprocess.run(cmd, capture_output=True, check=False)
    if res_ff.returncode != 0 or not video_path.exists():
        pytest.skip("ffmpeg libx264 encoder unavailable")

    docs_dir = tmp_path / "docs"
    result = onboard_store(
        docs_dir=docs_dir,
        video_path=video_path,
        store_name="星海城 B1 现磨豆浆",
        archetype=StoreArchetype.MALL_OPEN_KITCHEN,
        signage_text="星海现磨豆浆",
        floor_tag="B1-E05",
        pickup_window_code="E05",
        work_dir=tmp_path / "work",
        enable_draco=False,
    )
    assert result.collisions_after_solver == 0
    assert result.keyframes_count >= 1
    assert result.glb_count >= 24
    assert Path(result.manifest_path).exists()
    assert slugify_scene_id("星海城 B1 现磨豆浆").startswith("store_") or "_" in result.scene_id
