"""Agent-Native Unified CLI for SpatialForge (3D Stores, Routing, Blueprints, Bench & MCP).

Supports both human-readable summaries and machine-readable `--json` output with standard
Unix exit codes (0 = success, 2 = invalid input / failed validation, 1 = runtime error)
so local coding agents can invoke SpatialForge at minimal context token cost.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from spatial_forge.agent_api import (
    SpatialForgeAPIError,
    get_store_viewer,
    inspect_store_spatial,
    list_stores,
    onboard_store_action,
    plan_last100m_route,
    resolve_docs_dir,
    run_spatial_bench_action,
    validate_store_blueprint,
)
from spatial_forge.blueprint_builder import load_blueprint_json, onboard_store
from spatial_forge.mcp_server import SpatialForgeMCPServer
from spatial_forge.schemas import StoreArchetype
from spatial_forge.video_ingest import (
    detect_shot_boundaries,
    extract_frames_ffmpeg,
    ingest_walkthrough_video,
)


def _emit(payload: Any, *, as_json: bool = True, human_lines: list[str] | None = None) -> None:
    if as_json or not human_lines:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    print("\n".join(human_lines))


def _load_json_input(path_arg: str) -> dict[str, Any]:
    if path_arg == "-":
        raw = sys.stdin.read()
    else:
        p = Path(path_arg)
        if not p.exists():
            raise SpatialForgeAPIError(f"File not found: {p}")
        raw = p.read_text(encoding="utf-8")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SpatialForgeAPIError(f"Invalid JSON input: {exc}") from exc
    if not isinstance(parsed, dict):
        raise SpatialForgeAPIError("Expected a JSON object.")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spatialforge",
        description="SpatialForge Agent-Native CLI (3D store maps, routing, onboarding, bench & MCP)",
    )
    parser.add_argument("--docs-dir", type=Path, default=None, help="Override path to SpatialForge docs/ directory")
    sub = parser.add_subparsers(dest="command", required=True)

    # --- 1. stores (list / inspect) ---
    p_stores = sub.add_parser("stores", help="Query registered 3D stores and spatial layouts")
    stores_sub = p_stores.add_subparsers(dest="stores_cmd", required=True)

    p_stores_list = stores_sub.add_parser("list", help="List all 3D stores with LOD sizes & hygiene scores")
    p_stores_list.add_argument(
        "--type",
        dest="scene_type",
        choices=["real_video_architecture", "synthetic_store"],
        default=None,
    )
    p_stores_list.add_argument("--json", dest="as_json", action="store_true", help="Output structured JSON")

    p_stores_inspect = stores_sub.add_parser("inspect", help="Inspect 3D bounds, objects, audit & keyframes")
    p_stores_inspect.add_argument("scene_id", type=str, help="Store scene ID (e.g. real_sh_mall)")
    p_stores_inspect.add_argument("--json", dest="as_json", action="store_true", help="Output structured JSON")

    # --- 2. route (plan) ---
    p_route = sub.add_parser("route", help="Last-100m indoor/alley delivery route planning")
    route_sub = p_route.add_subparsers(dest="route_cmd", required=True)

    p_route_plan = route_sub.add_parser("plan", help="Plan step-by-step last-100m route with 3D turn hints")
    p_route_plan.add_argument("scene_id", type=str, help="Target store scene ID")
    p_route_plan.add_argument("--start-step", type=int, default=1, help="1-based start waypoint index")
    p_route_plan.add_argument("--lod", choices=["high", "mid", "low"], default="low")
    p_route_plan.add_argument("--mode", choices=["rider", "consumer"], default="rider")
    p_route_plan.add_argument("--json", dest="as_json", action="store_true", help="Output structured JSON")

    # --- 3. blueprint (validate) ---
    p_bp = sub.add_parser("blueprint", help="StoreBlueprint contract validation & AABB pre-check")
    bp_sub = p_bp.add_subparsers(dest="bp_cmd", required=True)

    p_bp_val = bp_sub.add_parser("validate", help="Validate StoreBlueprint JSON (file path or '-' for stdin)")
    p_bp_val.add_argument("file", type=str, help="Path to StoreBlueprint JSON file or '-' for stdin")
    p_bp_val.add_argument("--json", dest="as_json", action="store_true", help="Output structured JSON")

    # --- 4. viewer (MCP App / deep link camera config) ---
    p_viewer = sub.add_parser("viewer", help="Resolve 3D viewer camera pose, deep link, and MCP App URL")
    p_viewer.add_argument("scene_id", type=str, nargs="?", default="real_sh_mall")
    p_viewer.add_argument("--mode", choices=["rider", "consumer"], default="rider")
    p_viewer.add_argument("--lod", choices=["high", "mid", "low"], default="low")
    p_viewer.add_argument("--lang", choices=["zh-CN", "en", "ja"], default="zh-CN")
    p_viewer.add_argument("--focus", dest="focus_target", default=None, help="Landmark/kitchen keyword to focus on")
    p_viewer.add_argument("--json", dest="as_json", action="store_true", help="Output structured JSON")

    # --- 5. bench (run) ---
    p_bench = sub.add_parser("bench", help="Run SpatialForge Agent Bench offline reproducible evaluation")
    bench_sub = p_bench.add_subparsers(dest="bench_cmd", required=True)

    p_bench_run = bench_sub.add_parser("run", help="Run zero-key offline Vision-Only or Hybrid Vision+MCP evaluation")
    p_bench_run.add_argument(
        "--provider",
        default="mock_hybrid_mcp",
        choices=["mock_hybrid_mcp", "mock_oracle_noisy", "mock_loop_prone", "mock_center_bias"],
    )
    p_bench_run.add_argument("--mode", choices=["vision_only", "hybrid_mcp"], default=None)
    p_bench_run.add_argument("--max-samples", type=int, default=24)
    p_bench_run.add_argument("--max-episodes", type=int, default=6)
    p_bench_run.add_argument("--seed", type=int, default=20261219)
    p_bench_run.add_argument("--json", dest="as_json", action="store_true", help="Output structured JSON")

    # --- 6. mcp (serve) ---
    p_mcp = sub.add_parser("mcp", help="Run SpatialForge Slim 7-Tool MCP Server")
    mcp_sub = p_mcp.add_subparsers(dest="mcp_cmd", required=True)
    p_mcp_serve = mcp_sub.add_parser("serve", help="Start stdio JSON-RPC 2.0 MCP Server")
    p_mcp_serve.add_argument("--docs-dir", dest="mcp_docs_dir", type=Path, default=None)

    # --- 7. Existing Cloud & Video Ingest Commands (100% backward-compatible) ---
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
    p_onboard.add_argument("--name", type=str, default=None, help="Store display name")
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
    p_onboard.add_argument("--docs-dir", dest="onboard_docs_dir", type=Path, default=None, help="Target docs directory")
    p_onboard.add_argument("--work-dir", type=Path, default=None, help="Optional scratch directory for video frames")
    p_onboard.add_argument("--no-draco", action="store_true", help="Disable external gltf-transform Draco pass")
    p_onboard.add_argument("--dry-run", action="store_true", help="Validate blueprint & estimate LOD without baking")
    p_onboard.add_argument("--json", dest="as_json", action="store_true", help="Output structured JSON")

    p_serve = sub.add_parser("serve", help="Run FastAPI SSE GPU worker locally")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=8000)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    docs_dir = resolve_docs_dir(args.docs_dir)

    try:
        if args.command == "stores":
            if args.stores_cmd == "list":
                data = list_stores(docs_dir, scene_type=args.scene_type)
                lines = [
                    f"{s['scene_id']:22s} | {s['floor_tag']:10s} | LOW {s['lod_kb']['low']:5.1f} KB "
                    f"(-{s['lod_kb']['low_reduction_pct']:.1f}%) | Grade {s['hygiene_grade']} ({s['hygiene_score']})"
                    for s in data["stores"]
                ]
                _emit(data, as_json=args.as_json, human_lines=lines)
                return 0
            if args.stores_cmd == "inspect":
                data = inspect_store_spatial(args.scene_id, docs_dir)
                lines = [
                    f"Store: {data['scene_id']} — {data['title']}",
                    f"Bounds: {data['room_bounds']} | Objects: {data['object_count']} | Audit: {len(data['kitchen_audit'])}",
                    f"Viewer: {data['deep_link']}",
                ]
                _emit(data, as_json=args.as_json, human_lines=lines)
                return 0

        if args.command == "route" and args.route_cmd == "plan":
            data = plan_last100m_route(
                args.scene_id,
                docs_dir,
                start_step=args.start_step,
                lod=args.lod,
                mode=args.mode,
            )
            lines = [
                f"{data['store_name']} ({data['floor_tag']}, pickup {data['pickup_window_code']}) — "
                f"{data['remaining_distance_m']}m (~{data['estimated_walk_sec']}s, {data['payload_kb']} KB {data['lod'].upper()})",
            ] + [
                f"  {s['step_index']}. [{s['maneuver']}] {s['label']}: {s['instruction']}"
                for s in data["steps"]
            ]
            _emit(data, as_json=args.as_json, human_lines=lines)
            return 0

        if args.command == "blueprint" and args.bp_cmd == "validate":
            raw_bp = _load_json_input(args.file)
            data = validate_store_blueprint(raw_bp)
            lines = (
                [
                    f"VALID ({data['archetype']}): 0 errors, {data['collisions_detected']} collisions, "
                    f"est LOW {data['estimated_lod']['low_kb']} KB (-{data['estimated_lod']['low_savings_pct']}%)"
                ]
                if data["valid"]
                else ["INVALID blueprint:"] + [f"  - {e}" for e in data["errors"]]
            )
            _emit(data, as_json=args.as_json, human_lines=lines)
            return 0 if data["valid"] else 2

        if args.command == "viewer":
            data = get_store_viewer(
                args.scene_id,
                docs_dir,
                mode=args.mode,
                lod=args.lod,
                lang=args.lang,
                focus_target=args.focus_target,
            )
            lines = [
                f"{data['store_name']} ({data['mode']} / {data['lod']} / {data['payload_kb']} KB)",
                f"Deep Link : {data['deep_link']}",
                f"MCP App   : {data['mcp_app_url']}",
            ]
            _emit(data, as_json=args.as_json, human_lines=lines)
            return 0

        if args.command == "bench" and args.bench_cmd == "run":
            data = run_spatial_bench_action(
                docs_dir,
                provider=args.provider,
                mode=args.mode,
                max_samples=args.max_samples,
                max_episodes=args.max_episodes,
                seed=args.seed,
            )
            m = data["metrics"]
            lines = [
                f"[{data['result_badge']}] {data['provider_id']} (mode={data['action_mode']})",
                f"  Acc={m['overall_accuracy']:.3f} | mIoU={m['grounding_mean_iou']:.3f} | "
                f"NavSR={m['navigation_success_rate']:.3f} | SPL={m['spl']:.3f} | RAR={m['repeated_action_rate']:.3f}",
            ]
            if "hybrid_mcp" in data:
                hm = data["hybrid_mcp"]
                lines.append(
                    f"  Hybrid MCP: tool_call_rate={hm['tool_call_rate']:.3f}, "
                    f"avg_calls={hm['avg_tool_calls']:.2f}, token_overhead={hm['context_token_overhead']}"
                )
            _emit(data, as_json=args.as_json, human_lines=lines)
            return 0

        if args.command == "mcp" and args.mcp_cmd == "serve":
            server = SpatialForgeMCPServer(docs_dir=args.mcp_docs_dir or docs_dir)
            server.serve_stdio()
            return 0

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
            target_docs = resolve_docs_dir(args.onboard_docs_dir or args.docs_dir)
            if args.dry_run:
                bp_dict = (
                    json.loads(args.blueprint.read_text(encoding="utf-8"))
                    if args.blueprint
                    else None
                )
                data = onboard_store_action(
                    target_docs,
                    blueprint=bp_dict,
                    video_path=str(args.video) if args.video else None,
                    name=args.name,
                    archetype=args.archetype,
                    signage=args.signage,
                    floor=args.floor,
                    pickup=args.pickup,
                    dry_run=True,
                )
                _emit(data, as_json=True)
                return 0 if data.get("status") == "ready_to_onboard" else 2

            bp = load_blueprint_json(args.blueprint) if args.blueprint else None
            result = onboard_store(
                docs_dir=target_docs,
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
    except SpatialForgeAPIError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
