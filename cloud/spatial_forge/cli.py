"""Unified CLI entry point for SpatialForge Cloud & Video Ingest pipeline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_forge.blueprint_builder import load_blueprint_json, onboard_store
from spatial_forge.schemas import StoreArchetype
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

    p_onboard = sub.add_parser(
        "onboard",
        help="Onboard any smartphone walkthrough video or StoreBlueprint JSON into a 3-tier LOD 3D store",
    )
    p_onboard.add_argument("--video", type=Path, default=None, help="Input smartphone walkthrough video (.mp4/.mov)")
    p_onboard.add_argument("--frames-dir", type=Path, default=None, help="Alternative directory of extracted images")
    p_onboard.add_argument("--blueprint", type=Path, default=None, help="Optional StoreBlueprint JSON file")
    p_onboard.add_argument("--name", type=str, default=None, help="Store display name (e.g. '茶百道 B1 旗舰店')")
    p_onboard.add_argument(
        "--archetype",
        type=str,
        default=StoreArchetype.URBAN_VILLAGE_STREET.value,
        choices=[a.value for a in StoreArchetype],
        help="Parametric architectural archetype",
    )
    p_onboard.add_argument("--signage", type=str, default=None, help="Front signage fascia text")
    p_onboard.add_argument("--floor", type=str, default=None, help="Floor tag (e.g. 'B1-12', '1F')")
    p_onboard.add_argument("--pickup", type=str, default="A01", help="Rider pickup window code")
    p_onboard.add_argument("--docs-dir", type=Path, default=Path("../docs"), help="Target docs directory")
    p_onboard.add_argument("--work-dir", type=Path, default=None, help="Optional scratch directory for video frames")
    p_onboard.add_argument("--no-draco", action="store_true", help="Disable external gltf-transform Draco pass")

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

    if args.command == "onboard":
        bp = load_blueprint_json(args.blueprint) if args.blueprint else None
        result = onboard_store(
            docs_dir=args.docs_dir.resolve(),
            blueprint=bp,
            video_path=args.video.resolve() if args.video else None,
            frames_dir=args.frames_dir.resolve() if args.frames_dir else None,
            store_name=args.name,
            archetype=StoreArchetype(args.archetype),
            signage_text=args.signage,
            floor_tag=args.floor,
            pickup_window_code=args.pickup,
            work_dir=args.work_dir.resolve() if args.work_dir else None,
            enable_draco=not args.no_draco,
        )
        print(json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False))
        return 0

    if args.command == "serve":
        import uvicorn

        from spatial_forge.server import create_app

        uvicorn.run(create_app(), host=args.host, port=args.port)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
