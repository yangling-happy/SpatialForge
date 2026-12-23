"""Unified CLI for SpatialForge Agent Bench."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .dataset_generator import (
    DEFAULT_SEED,
    build_dataset,
    load_spatialforge_scenes,
    plan_scene_cameras,
    verify_dataset_integrity,
)
from .providers import create_provider, list_provider_presets
from .runner import export_comparison_bundle, export_report_artifacts, run_benchmark
from .schemas import BudgetPolicy, EvalActionMode


def _cmd_plan_cameras(args: argparse.Namespace) -> None:
    docs_dir = Path(args.docs_dir).resolve()
    scene_filter = [s.strip() for s in args.scenes.split(",") if s.strip()] if args.scenes else None
    manifests = load_spatialforge_scenes(docs_dir, scene_filter=scene_filter)
    poses, _ = plan_scene_cameras(manifests, width=args.width, height=args.height)
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "width": args.width,
        "height": args.height,
        "total_views": len(poses),
        "views": [p.model_dump(mode="json") for p in poses],
    }
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Planned {len(poses)} deterministic camera views across {len(manifests)} scenes -> {out}")


def _cmd_build_dataset(args: argparse.Namespace) -> None:
    docs_dir = Path(args.docs_dir).resolve()
    out_dir = Path(args.out_dir).resolve()
    cap_dir = Path(args.capture_dir).resolve() if args.capture_dir else None
    scene_filter = [s.strip() for s in args.scenes.split(",") if s.strip()] if args.scenes else None
    manifest = build_dataset(
        docs_dir=docs_dir,
        out_dir=out_dir,
        capture_dir=cap_dir,
        seed=args.seed,
        version=args.version,
        scene_filter=scene_filter,
    )
    print(
        f"Built dataset v{manifest.version} ({manifest.capture_backend}): "
        f"{manifest.total_views} views, {manifest.total_samples} static samples, "
        f"{manifest.total_episodes} multi-step episodes -> {out_dir}"
    )


def _cmd_verify_dataset(args: argparse.Namespace) -> None:
    info = verify_dataset_integrity(Path(args.dataset_dir).resolve())
    print(json.dumps(info, indent=2, ensure_ascii=False))


def _cmd_list_providers(_args: argparse.Namespace) -> None:
    print(json.dumps(list_provider_presets(), indent=2, ensure_ascii=False))


def _cmd_run(args: argparse.Namespace) -> None:
    policy = BudgetPolicy(
        enable_live_api=args.allow_live_api,
        max_requests=args.max_requests,
        max_concurrency=args.max_concurrency,
        max_total_tokens=args.max_tokens,
        max_cost_usd=args.max_cost_usd,
        input_cost_per_1m_usd=args.input_cost_per_1m,
        output_cost_per_1m_usd=args.output_cost_per_1m,
        timeout_sec=args.timeout,
    )
    provider, budget = create_provider(
        args.provider,
        policy,
        model_name=args.model,
        base_url=args.base_url,
        stream=not args.no_stream if args.allow_live_api else False,
        seed=args.seed,
    )
    task_filter = {t.strip() for t in args.tasks.split(",") if t.strip()} if args.tasks else None
    scene_filter = {s.strip() for s in args.scenes.split(",") if s.strip()} if args.scenes else None
    lod_filter = {tier.strip() for tier in args.lods.split(",") if tier.strip()} if args.lods else None

    mode_str = args.mode
    if mode_str == "auto":
        mode_str = "hybrid_mcp" if args.provider == "mock_hybrid_mcp" else "vision_only"
    action_mode = EvalActionMode(mode_str)

    report = run_benchmark(
        Path(args.dataset_dir).resolve(),
        provider,
        budget,
        run_seed=args.seed,
        action_mode=action_mode,
        baseline_vision_spl=args.baseline_vision_spl,
        task_filter=task_filter,
        scene_filter=scene_filter,
        lod_filter=lod_filter,
        max_samples=args.max_samples,
        max_episodes=args.max_episodes,
    )
    artifacts = export_report_artifacts(report, Path(args.out_dir).resolve())
    m = report.metrics
    hm = m.hybrid_mcp
    hybrid_line = (
        f"  HybridMCP: ToolCallRate={hm.tool_call_rate:.3f} | AvgCalls={hm.avg_tool_calls:.2f} | "
        f"ContextOverhead={hm.context_token_overhead} tok"
        + (f" | SPLGain={hm.hybrid_gain_spl:+.3f}" if hm.hybrid_gain_spl is not None else "")
        + "\n"
        if action_mode == EvalActionMode.HYBRID_MCP
        else ""
    )
    print(
        f"[{report.result_badge}] {report.provider.provider_id} ({report.provider.model_name})\n"
        f"  Accuracy={m.overall_accuracy:.3f} | mIoU={m.grounding_mean_iou:.3f} (IoU@0.5={m.grounding_iou_at_50:.3f}) | "
        f"ClickSR={m.click_success_rate:.3f}\n"
        f"  NavSR={m.navigation_success_rate:.3f} | SPL={m.spl:.3f} | AvgSteps={m.average_steps_all:.2f} | "
        f"RepeatedActionRate={m.repeated_action_rate:.3f}\n"
        f"{hybrid_line}"
        f"  Tokens={m.total_tokens} | Cost=${m.estimated_cost_usd:.4f} | Report={artifacts['report_json']}"
    )


def _cmd_compare(args: argparse.Namespace) -> None:
    paths = [Path(p).resolve() for p in args.reports]
    bundle = export_comparison_bundle(paths, Path(args.out_dir).resolve())
    print(f"Exported comparison bundle for {len(bundle['runs'])} runs -> {Path(args.out_dir).resolve()}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spatialforge-bench",
        description="SpatialForge Agent Bench — Multimodal Spatial Understanding & GUI Agent Evaluation CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan-cameras", help="Generate deterministic camera pose plan for Three.js capture")
    p_plan.add_argument("--docs-dir", default="../docs")
    p_plan.add_argument("--out", required=True)
    p_plan.add_argument("--scenes", default=None)
    p_plan.add_argument("--width", type=int, default=640)
    p_plan.add_argument("--height", type=int, default=400)
    p_plan.set_defaults(func=_cmd_plan_cameras)

    p_build = sub.add_parser("build-dataset", help="Build versioned anti-leakage benchmark dataset")
    p_build.add_argument("--docs-dir", default="../docs")
    p_build.add_argument("--capture-dir", default=None, help="Directory with Three.js raw_captures.json & PNGs")
    p_build.add_argument("--out-dir", default="../docs/bench/datasets/v1.0.0")
    p_build.add_argument("--version", default="1.0.0")
    p_build.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p_build.add_argument("--scenes", default=None)
    p_build.set_defaults(func=_cmd_build_dataset)

    p_ver = sub.add_parser("verify-dataset", help="Verify SHA-256 checksums & anti-leakage guarantees")
    p_ver.add_argument("--dataset-dir", default="../docs/bench/datasets/v1.0.0")
    p_ver.set_defaults(func=_cmd_verify_dataset)

    p_lp = sub.add_parser("list-providers", help="List built-in offline & live model provider presets")
    p_lp.set_defaults(func=_cmd_list_providers)

    p_run = sub.add_parser("run", help="Run evaluation for a provider with strict budget guardrails")
    p_run.add_argument("--dataset-dir", default="../docs/bench/datasets/v1.0.0")
    p_run.add_argument("--provider", default="mock_oracle_noisy")
    p_run.add_argument(
        "--mode",
        choices=["auto", "vision_only", "hybrid_mcp"],
        default="auto",
        help="Evaluation action space: vision_only or hybrid_mcp (OSWorld-MCP paradigm)",
    )
    p_run.add_argument(
        "--baseline-vision-spl",
        type=float,
        default=None,
        help="Optional paired Vision-Only SPL to compute hybrid_gain_spl directly",
    )
    p_run.add_argument("--model", default=None)
    p_run.add_argument("--base-url", default=None)
    p_run.add_argument("--out-dir", default="../docs/bench/reports/offline_demo")
    p_run.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p_run.add_argument("--allow-live-api", action="store_true", help="Explicitly opt-in to external/local live model calls")
    p_run.add_argument("--no-stream", action="store_true", help="Disable SSE streaming (TTFT will be null)")
    p_run.add_argument("--max-requests", type=int, default=300)
    p_run.add_argument("--max-concurrency", type=int, default=2)
    p_run.add_argument("--max-tokens", type=int, default=500_000)
    p_run.add_argument("--max-cost-usd", type=float, default=2.0)
    p_run.add_argument("--input-cost-per-1m", type=float, default=0.0)
    p_run.add_argument("--output-cost-per-1m", type=float, default=0.0)
    p_run.add_argument("--timeout", type=float, default=45.0)
    p_run.add_argument("--tasks", default=None, help="Comma-separated task types")
    p_run.add_argument("--scenes", default=None, help="Comma-separated scene IDs")
    p_run.add_argument("--lods", default=None, help="Comma-separated LOD tiers (high,mid,low)")
    p_run.add_argument("--max-samples", type=int, default=None)
    p_run.add_argument("--max-episodes", type=int, default=None)
    p_run.set_defaults(func=_cmd_run)

    p_cmp = sub.add_parser("compare", help="Merge multiple report.json files into comparison.json & comparison.csv")
    p_cmp.add_argument("--reports", nargs="+", required=True)
    p_cmp.add_argument("--out-dir", default="../docs/bench/reports/offline_demo")
    p_cmp.set_defaults(func=_cmd_compare)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
