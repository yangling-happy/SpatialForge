"""Unit tests for smartphone walkthrough video ingest, Laplacian blur filtering, and privacy masking."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from spatial_forge.video_ingest import (
    apply_privacy_region_mask,
    compute_laplacian_variance,
    curate_keyframes,
)


def _make_sharp_frame(path: Path, seed: int) -> None:
    img = Image.new("RGB", (320, 240), (140, 142, 146))
    draw = ImageDraw.Draw(img)
    for x in range(10, 310, 14):
        draw.line([(x, 10), (x, 230)], fill=(25, 25, 28), width=2)
    for y in range(10, 230, 16):
        draw.line([(10, y), (310, y)], fill=(235, 235, 240), width=2)
    draw.rectangle([40 + seed * 5, 60, 120 + seed * 5, 160], fill=(220, 180, 120), outline=(10, 10, 10), width=3)
    img.save(path, quality=95)


def _make_blurry_frame(path: Path) -> None:
    arr = np.full((240, 320, 3), 128, dtype=np.uint8)
    Image.fromarray(arr).save(path, quality=95)


def _make_dark_frame(path: Path) -> None:
    arr = np.full((240, 320, 3), 6, dtype=np.uint8)
    Image.fromarray(arr).save(path, quality=95)


def test_laplacian_sharpness_distinguishes_blur_and_curates_keyframes(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "keyframes"
    raw_dir.mkdir()

    frames: list[Path] = []
    for i in range(6):
        p = raw_dir / f"f_{i:02d}.jpg"
        if i in (1, 4):
            _make_blurry_frame(p)
        elif i == 2:
            _make_dark_frame(p)
        else:
            _make_sharp_frame(p, i)
        frames.append(p)

    summary, reports = curate_keyframes(
        frames,
        out_dir,
        min_laplacian_var=40.0,
        min_brightness=20.0,
        target_keyframes=10,
        privacy_regions_by_frame={0: [(40, 40, 120, 120)]},
    )

    assert summary.total_extracted == 6
    assert summary.rejected_blurry == 2
    assert summary.rejected_dark == 1
    assert summary.accepted_keyframes == 3
    assert summary.privacy_masked is True
    assert summary.avg_sharpness > 100.0
    assert len(reports) == 6
    assert all(Path(p).exists() for p in summary.keyframe_paths)


def test_privacy_mask_reduces_local_edge_sharpness() -> None:
    img = Image.new("RGB", (200, 200), (200, 200, 200))
    draw = ImageDraw.Draw(img)
    for x in range(40, 160, 6):
        draw.line([(x, 40), (x, 160)], fill=(15, 15, 15), width=2)

    before_var = compute_laplacian_variance(np.asarray(img.convert("L")))
    masked = apply_privacy_region_mask(img, regions=[(35, 35, 165, 165)], blur_radius=14.0)
    after_var = compute_laplacian_variance(np.asarray(masked.convert("L")))
    assert after_var < before_var * 0.2


def test_adaptive_blur_threshold_handles_low_contrast_smartphone_video(tmp_path: Path) -> None:
    """Real night/indoor smartphone videos have Laplacian variance ~3-30, not >50."""
    raw_dir = tmp_path / "raw_low_contrast"
    out_dir = tmp_path / "kf_low_contrast"
    raw_dir.mkdir()

    frames: list[Path] = []
    for i in range(8):
        p = raw_dir / f"f_{i:02d}.jpg"
        if i < 2:
            _make_blurry_frame(p)
        else:
            # Subtle low-contrast natural-like edges (Laplacian var ~8-20)
            arr = np.full((240, 320, 3), 90, dtype=np.uint8)
            arr[::4, :, :] = 102
            arr[:, ::5, :] = 82
            Image.fromarray(arr).save(p, quality=92)
        frames.append(p)

    summary, _ = curate_keyframes(
        frames,
        out_dir,
        min_laplacian_var=None,
        adaptive_blur_percentile=25.0,
        target_keyframes=6,
    )
    assert summary.total_extracted == 8
    assert summary.rejected_blurry == 2
    assert summary.accepted_keyframes == 6
