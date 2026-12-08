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
class ShotSegment:
    shot_index: int
    start_frame: int
    end_frame: int
    frame_count: int
    representative_frame: str
    representative_sharpness: float

    def to_dict(self) -> dict:
        return {
            "shot_index": self.shot_index,
            "start_frame": self.start_frame,
            "end_frame": self.end_frame,
            "frame_count": self.frame_count,
            "representative_frame": self.representative_frame,
            "representative_sharpness": round(self.representative_sharpness, 2),
        }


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
    min_laplacian_var: float | None = 45.0,
    adaptive_blur_percentile: float = 25.0,
    min_abs_laplacian_var: float = 3.0,
    min_brightness: float = 22.0,
    target_keyframes: int = 48,
    privacy_regions_by_frame: dict[int, list[tuple[int, int, int, int]]] | None = None,
) -> tuple[VideoIngestSummary, list[FrameQualityReport]]:
    """Filter motion-blurred/underexposed frames and uniformly select crisp keyframes.

    Pass ``min_laplacian_var=None`` for real handheld smartphone footage to automatically
    adapt the blur cutoff to the video's sensor/lighting distribution (rejecting the
    blurriest ``adaptive_blur_percentile``% frames plus any frame below ``min_abs_laplacian_var``).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    measured: list[tuple[int, Path, float, float]] = []
    for idx, fpath in enumerate(frame_paths):
        with Image.open(fpath) as im:
            gray = np.asarray(im.convert("L"), dtype=np.float32)
            sharp = compute_laplacian_variance(gray)
            bright = float(np.mean(gray))
        measured.append((idx, fpath, sharp, bright))

    if min_laplacian_var is None and measured:
        sharp_vals = np.array([m[2] for m in measured], dtype=np.float32)
        effective_min_sharp = max(
            min_abs_laplacian_var,
            float(np.percentile(sharp_vals, adaptive_blur_percentile)),
        )
    else:
        effective_min_sharp = float(min_laplacian_var or 0.0)

    reports: list[FrameQualityReport] = []
    passing: list[tuple[int, Path, float]] = []
    rejected_blur = 0
    rejected_dark = 0

    for idx, fpath, sharp, bright in measured:
        if bright < min_brightness:
            rejected_dark += 1
            reports.append(
                FrameQualityReport(idx, str(fpath), round(sharp, 2), round(bright, 2), False, "underexposed")
            )
            continue

        if sharp < effective_min_sharp:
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


def detect_privacy_face_regions(img: Image.Image) -> list[tuple[int, int, int, int]]:
    """Detect real human faces via OpenCV Haar Cascade when cv2 is installed."""
    try:
        import cv2  # type: ignore[import-not-found]
    except Exception:
        return []
    cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    if not cascade_path.exists():
        return []
    gray = np.asarray(img.convert("L"), dtype=np.uint8)
    clf = cv2.CascadeClassifier(str(cascade_path))
    faces = clf.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=4, minSize=(28, 28))
    boxes: list[tuple[int, int, int, int]] = []
    for x, y, w, h in faces:
        pad_x = int(w * 0.15)
        pad_y = int(h * 0.18)
        boxes.append((int(x - pad_x), int(y - pad_y), int(x + w + pad_x), int(y + h + pad_y)))
    return boxes


def ingest_walkthrough_video(
    video_path: Path,
    output_dir: Path,
    *,
    fps: float = 2.0,
    max_width: int = 1280,
    sharpness_threshold: float | None = None,
    adaptive_blur_percentile: float = 30.0,
    min_brightness: float = 22.0,
    target_keyframes: int = 60,
    apply_privacy_mask: bool = False,
) -> VideoIngestSummary:
    """End-to-end helper: extract frames via ffmpeg, filter blur/dark frames, and export keyframes."""
    raw_dir = output_dir / "raw_frames"
    keyframes_dir = output_dir / "keyframes"
    extracted = extract_frames_ffmpeg(video_path, raw_dir, fps=fps, max_width=max_width)
    privacy_map: dict[int, list[tuple[int, int, int, int]]] | None = None
    if apply_privacy_mask and extracted:
        privacy_map = {}
        for idx, fpath in enumerate(extracted):
            with Image.open(fpath) as sample:
                faces = detect_privacy_face_regions(sample)
            if faces:
                privacy_map[idx] = faces
    summary, _ = curate_keyframes(
        extracted,
        keyframes_dir,
        min_laplacian_var=sharpness_threshold,
        adaptive_blur_percentile=adaptive_blur_percentile,
        min_brightness=min_brightness,
        target_keyframes=target_keyframes,
        privacy_regions_by_frame=privacy_map or None,
    )
    return summary


def _frame_signature(img: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """Compute normalized RGB histogram (48-bin) + 16x16 structural thumbnail for shot cut detection."""
    rgb = img.convert("RGB")
    arr = np.asarray(rgb.resize((64, 64), Image.Resampling.BILINEAR), dtype=np.float32)
    hists = []
    for ch in range(3):
        h, _ = np.histogram(arr[:, :, ch], bins=16, range=(0, 256))
        hists.append(h.astype(np.float32))
    hist = np.concatenate(hists)
    hist /= float(np.sum(hist)) + 1e-6

    thumb = np.asarray(rgb.resize((16, 16), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    return hist, thumb


def detect_shot_boundaries(
    frame_paths: list[Path],
    *,
    cut_threshold: float | None = None,
    min_shot_frames: int = 2,
) -> list[ShotSegment]:
    """Split a discontinuous edited UGC/vlog video into spatially continuous shot segments.

    Combines normalized RGB histogram L1 distance (0.55 weight) and 16x16 spatial layout
    L1 difference (0.45 weight). When ``cut_threshold`` is ``None``, automatically computes
    an adaptive spike threshold ``max(0.18, mean + 1.6 * std)`` calibrated for real UGC vlogs.
    """
    if not frame_paths:
        return []

    sigs: list[tuple[np.ndarray, np.ndarray]] = []
    sharpness: list[float] = []
    for fpath in frame_paths:
        with Image.open(fpath) as im:
            sigs.append(_frame_signature(im))
            sharpness.append(compute_laplacian_variance(np.asarray(im.convert("L"), dtype=np.float32)))

    diffs: list[float] = []
    for i in range(1, len(frame_paths)):
        hist_diff = 0.5 * float(np.sum(np.abs(sigs[i][0] - sigs[i - 1][0])))
        thumb_diff = float(np.mean(np.abs(sigs[i][1] - sigs[i - 1][1])))
        diffs.append(0.55 * hist_diff + 0.45 * thumb_diff)

    if cut_threshold is None and diffs:
        arr = np.array(diffs, dtype=np.float32)
        effective_thr = max(0.18, float(arr.mean() + 1.6 * arr.std()))
    else:
        effective_thr = float(cut_threshold or 0.25)

    raw_ranges: list[tuple[int, int]] = []
    start = 0
    for i, score in enumerate(diffs, start=1):
        if score >= effective_thr:
            raw_ranges.append((start, i - 1))
            start = i
    raw_ranges.append((start, len(frame_paths) - 1))

    # Filter ultra-brief transition flashes unless it's the only segment
    valid_ranges = [r for r in raw_ranges if (r[1] - r[0] + 1) >= min_shot_frames] or raw_ranges

    segments: list[ShotSegment] = []
    for idx, (s, e) in enumerate(valid_ranges):
        best_i = max(range(s, e + 1), key=lambda k: sharpness[k])
        segments.append(
            ShotSegment(
                shot_index=idx,
                start_frame=s,
                end_frame=e,
                frame_count=e - s + 1,
                representative_frame=str(frame_paths[best_i]),
                representative_sharpness=sharpness[best_i],
            )
        )
    return segments
