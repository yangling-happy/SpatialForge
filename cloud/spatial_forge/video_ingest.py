"""Smartphone Store-Walkthrough Video Ingest, Sharpness Filtering & Privacy Masking.

Prepares raw 20-60s handheld store videos captured by merchants or delivery riders
before uploading to Colab Pro+ A100 for COLMAP + 3DGS / Mesh reconstruction and
Qwen2.5-VL semantic POI & kitchen hygiene inspection.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


@dataclass(frozen=True)
class FrameQualityReport:
    frame_index: int
    source_path: str
    laplacian_variance: float
    brightness_mean: float
    accepted: bool
    reject_reason: str | None = None


@dataclass(frozen=True)
class VideoIngestSummary:
    total_extracted: int
    accepted_keyframes: int
    rejected_blurry: int
    rejected_dark: int
    avg_sharpness: float
    privacy_masked: bool
    keyframe_paths: list[str]

    def to_dict(self) -> dict:
        return {
            "total_extracted": self.total_extracted,
            "accepted_keyframes": self.accepted_keyframes,
            "rejected_blurry": self.rejected_blurry,
            "rejected_dark": self.rejected_dark,
            "avg_sharpness": round(self.avg_sharpness, 2),
            "privacy_masked": self.privacy_masked,
            "keyframe_paths": self.keyframe_paths,
        }


def compute_laplacian_variance(gray: np.ndarray) -> float:
    """Pure-NumPy 2D discrete Laplacian variance (classic focus / motion-blur metric)."""
    if gray.ndim != 2 or gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    g = gray.astype(np.float32)
    lap = (
        g[:-2, 1:-1]
        + g[2:, 1:-1]
        + g[1:-1, :-2]
        + g[1:-1, 2:]
        - 4.0 * g[1:-1, 1:-1]
    )
    return float(np.var(lap))


def apply_privacy_region_mask(
    img: Image.Image,
    regions: list[tuple[int, int, int, int]] | None = None,
    blur_radius: float = 12.0,
) -> Image.Image:
    """Blur sensitive regions (e.g., faces / license plates) before cloud upload."""
    out = img.copy()
    if not regions:
        return out
    for x0, y0, x1, y1 in regions:
        x0c = max(0, min(out.width - 1, x0))
        y0c = max(0, min(out.height - 1, y0))
        x1c = max(x0c + 1, min(out.width, x1))
        y1c = max(y0c + 1, min(out.height, y1))
        crop = out.crop((x0c, y0c, x1c, y1c)).filter(ImageFilter.GaussianBlur(radius=blur_radius))
        out.paste(crop, (x0c, y0c))
    return out


def extract_frames_ffmpeg(
    video_path: Path,
    raw_frames_dir: Path,
    fps: float = 2.0,
    max_width: int = 1280,
) -> list[Path]:
    """Extract candidate frames from a handheld smartphone walkthrough video via ffmpeg."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg binary not found in PATH")
    raw_frames_dir.mkdir(parents=True, exist_ok=True)
    pattern = raw_frames_dir / "frame_%04d.jpg"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-vf",
            f"fps={fps},scale='min({max_width},iw)':-2",
            "-q:v",
            "2",
            str(pattern),
        ],
        check=True,
        capture_output=True,
    )
    return sorted(raw_frames_dir.glob("frame_*.jpg"))


def curate_keyframes(
    frame_paths: list[Path],
    output_dir: Path,
    *,
    min_laplacian_var: float = 45.0,
    min_brightness: float = 22.0,
    target_keyframes: int = 48,
    privacy_regions_by_frame: dict[int, list[tuple[int, int, int, int]]] | None = None,
) -> tuple[VideoIngestSummary, list[FrameQualityReport]]:
    """Filter motion-blurred/underexposed frames and uniformly select crisp keyframes."""
    output_dir.mkdir(parents=True, exist_ok=True)
    reports: list[FrameQualityReport] = []
    passing: list[tuple[int, Path, float]] = []
    rejected_blur = 0
    rejected_dark = 0

    for idx, fpath in enumerate(frame_paths):
        with Image.open(fpath) as im:
            gray = np.asarray(im.convert("L"), dtype=np.float32)
            sharp = compute_laplacian_variance(gray)
            bright = float(np.mean(gray))

        if bright < min_brightness:
            rejected_dark += 1
            reports.append(
                FrameQualityReport(idx, str(fpath), round(sharp, 2), round(bright, 2), False, "underexposed")
            )
            continue

        if sharp < min_laplacian_var:
            rejected_blur += 1
            reports.append(
                FrameQualityReport(idx, str(fpath), round(sharp, 2), round(bright, 2), False, "motion_blur")
            )
            continue

        passing.append((idx, fpath, sharp))
        reports.append(
            FrameQualityReport(idx, str(fpath), round(sharp, 2), round(bright, 2), True, None)
        )

    # Uniformly subsample passing frames along walk trajectory to preserve spatial coverage
    if len(passing) > target_keyframes and target_keyframes > 0:
        indices = np.linspace(0, len(passing) - 1, target_keyframes, dtype=int)
        selected = [passing[i] for i in indices]
    else:
        selected = passing

    saved_paths: list[str] = []
    masked_any = False
    for out_idx, (orig_idx, fpath, _) in enumerate(selected):
        with Image.open(fpath) as im:
            rgb = im.convert("RGB")
            regions = (privacy_regions_by_frame or {}).get(orig_idx)
            if regions:
                rgb = apply_privacy_region_mask(rgb, regions=regions)
                masked_any = True
            dst = output_dir / f"kf_{out_idx:04d}.jpg"
            rgb.save(dst, quality=92)
            saved_paths.append(str(dst))

    avg_sharp = float(np.mean([s for _, _, s in selected])) if selected else 0.0
    summary = VideoIngestSummary(
        total_extracted=len(frame_paths),
        accepted_keyframes=len(saved_paths),
        rejected_blurry=rejected_blur,
        rejected_dark=rejected_dark,
        avg_sharpness=avg_sharp,
        privacy_masked=masked_any,
        keyframe_paths=saved_paths,
    )
    return summary, reports
