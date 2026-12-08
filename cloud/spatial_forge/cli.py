"""Unified CLI entry point for SpatialForge Cloud & Video Ingest pipeline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_forge.video_ingest import (
    detect_shot_boundaries,
    extract_frames_ffmpeg,
    ingest_walkthrough_video,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="spatialforge",
        description="SpatialForge end-to-cloud 3D store map CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ingest = sub.add_parser("ingest", help="Extract, filter motion blur, and privacy-mask a real video")
    p_ingest.add_argument("video", type=Path, help="Input smartphone walkthrough video (.mp4/.mov/.mkv)")
    p_ingest.add_argument("--out", type=Path, required=True, help="Output directory for raw frames & keyframes")
    p_ingest.add_argument("--fps", type=float, default=2.0, help="Candidate extraction FPS (default: 2.0)")
    p_ingest.add_argument("--max-width", type=int, default=1280, help="Resize width ceiling (default: 1280)")
    p_ingest.add_argument("--target-keyframes", type=int, default=48, help="Target curated keyframes (default: 48)")
    p_ingest.add_argument("--blur-percentile", type=float, default=30.0, help="Adaptive blur cutoff percentile")
    p_ingest.add_argument("--no-privacy-mask", action="store_true", help="Disable OpenCV face privacy blur")

    p_shots = sub.add_parser("segment-shots", help="Detect shot cuts in edited UGC/Bilibili videos")
    p_shots.add_argument("video", type=Path, help="Input edited store-exploration video")
    p_shots.add_argument("--out", type=Path, required=True, help="Output directory for extracted frames")
    p_shots.add_argument("--fps", type=float, default=1.5, help="Extraction FPS (default: 1.5)")
    p_shots.add_argument("--cut-threshold", type=float, default=None, help="Override adaptive shot cut threshold")

    p_serve = sub.add_parser("serve", help="Run FastAPI SSE GPU worker locally")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)
    if args.command == "segment-shots":
        frames = extract_frames_ffmpeg(args.video, args.out / "raw_frames", fps=args.fps, max_width=960)
        shots = detect_shot_boundaries(frames, cut_threshold=args.cut_threshold)
        print(json.dumps([s.to_dict() for s in shots], indent=2, ensure_ascii=False))
        return 0

    if args.command == "ingest":
        summary = ingest_walkthrough_video(
            video_path=args.video,
            output_dir=args.out,
            fps=args.fps,
            max_width=args.max_width,
            adaptive_blur_percentile=args.blur_percentile,
            target_keyframes=args.target_keyframes,
            apply_privacy_mask=not args.no_privacy_mask,
        )
        print(json.dumps(summary.to_dict(), indent=2, ensure_ascii=False))
        return 0

    if args.command == "serve":
        import uvicorn

        from spatial_forge.server import create_app

        uvicorn.run(create_app(), host=args.host, port=args.port)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
