"""Reproducible benchmark runner, multi-model comparator, and JSON/CSV exporter."""

from __future__ import annotations

import csv
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .env import StoreNavigationEnv
from .metrics import compute_metrics_summary
from .providers.base import BudgetController, BudgetExceededError, ModelProvider
from .schemas import (
    BenchmarkSample,
    CapturedView,
    DatasetManifest,
    EvalActionMode,
    EvalReport,
    ModelRequest,
    NavigationEpisodeResult,
    NavigationEpisodeSpec,
    SampleEvalResult,
    TaskType,
)
from .tasks import parse_model_json, score_sample


def load_dataset(dataset_dir: Path) -> tuple[DatasetManifest, dict[str, CapturedView], list[BenchmarkSample], list[NavigationEpisodeSpec]]:
    manifest = DatasetManifest.model_validate_json(
        (dataset_dir / "dataset_manifest.json").read_text(encoding="utf-8")
    )
    views_list = [
        CapturedView.model_validate(v)
        for v in json.loads((dataset_dir / "views.json").read_text(encoding="utf-8"))
    ]
    views_by_id = {v.view_id: v for v in views_list}
    samples = [
        BenchmarkSample.model_validate_json(line)
        for line in (dataset_dir / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    episodes = [
        NavigationEpisodeSpec.model_validate(e)
        for e in json.loads((dataset_dir / "episodes.json").read_text(encoding="utf-8"))
    ]
    return manifest, views_by_id, samples, episodes


def run_benchmark(
    dataset_dir: Path,
    provider: ModelProvider,
    budget: BudgetController,
    *,
    run_seed: int = 20261219,
    action_mode: EvalActionMode = EvalActionMode.VISION_ONLY,
    baseline_vision_spl: float | None = None,
    task_filter: set[str] | None = None,
    scene_filter: set[str] | None = None,
    lod_filter: set[str] | None = None,
    max_samples: int | None = None,
    max_episodes: int | None = None,
) -> EvalReport:
    """Execute a provider across static tasks and closed-loop multi-step navigation episodes."""
    manifest, views_by_id, samples, episodes = load_dataset(dataset_dir)
    images_dir = dataset_dir / "images"

    if task_filter:
        samples = [s for s in samples if s.task_type.value in task_filter]
    if scene_filter:
        samples = [s for s in samples if s.scene_id in scene_filter]
        episodes = [e for e in episodes if e.scene_id in scene_filter]
    if lod_filter:
        samples = [s for s in samples if s.lod_tier.value in lod_filter]
        episodes = [e for e in episodes if e.lod_tier.value in lod_filter]
    if max_samples is not None:
        samples = samples[:max_samples]
    if task_filter and TaskType.MULTISTEP_NAVIGATION.value not in task_filter:
        episodes = []
    if max_episodes is not None:
        episodes = episodes[:max_episodes]

    # 1. Execute static tasks with bounded concurrency
    sample_results_by_id: dict[str, SampleEvalResult] = {}

    def _eval_one(sample: BenchmarkSample) -> SampleEvalResult:
        img_paths = [str(images_dir / fn) for fn in sample.prompt.image_files]
        sim_ctx = (
            {"ground_truth": sample.ground_truth, "lod_tier": sample.lod_tier.value}
            if provider.is_simulated
            else None
        )
        req = ModelRequest(
            sample_id=sample.sample_id,
            task_type=sample.task_type,
            prompt_text=sample.prompt.instruction,
            image_paths=img_paths,
            choices=sample.prompt.choices,
            history_trace=sample.prompt.history_trace,
            offline_sim_context=sim_ctx,
        )
        resp = provider.infer(req)
        return score_sample(sample, resp)

    workers = max(1, budget.policy.max_concurrency)
    if workers == 1 or len(samples) <= 1:
        for s in samples:
            try:
                sample_results_by_id[s.sample_id] = _eval_one(s)
            except BudgetExceededError:
                break
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_eval_one, s): s for s in samples}
            for fut in as_completed(futs):
                s = futs[fut]
                try:
                    sample_results_by_id[s.sample_id] = fut.result()
                except BudgetExceededError:
                    continue

    # Preserve deterministic dataset ordering
    ordered_sample_results = [
        sample_results_by_id[s.sample_id] for s in samples if s.sample_id in sample_results_by_id
    ]

    # 2. Execute closed-loop multi-step navigation episodes sequentially per episode
    nav_views_lookup = {vid: (cv.image_filename, cv.camera) for vid, cv in views_by_id.items()}
    episode_results: list[NavigationEpisodeResult] = []
    for ep_spec in episodes:
        env = StoreNavigationEnv(ep_spec, nav_views_lookup, action_mode=action_mode)
        budget_stopped = False
        while not env.done:
            vid, img_fn, _cam = env.current_observation()
            recent_actions = [
                {"step": t.step, "action": t.action, "distance_to_goal_m": t.distance_to_goal_m}
                for t in env.trace[-4:]
            ]
            if action_mode == EvalActionMode.HYBRID_MCP:
                prompt_text = (
                    f"Goal: {ep_spec.goal_description} "
                    f"Step {env.step_count + 1}/{ep_spec.max_steps}. "
                    f"Recent history: {json.dumps(recent_actions)}. "
                    "Action space: move_forward, turn_left, turn_right, stop. "
                    "Optional SpatialForge MCP tools: plan_last100m_route, inspect_store_spatial. "
                    'Return JSON: {"action": "..."} or {"mcp_tool": "plan_last100m_route", "mcp_args": {}, "action": "..."}.'
                )
            else:
                prompt_text = (
                    f"Goal: {ep_spec.goal_description} "
                    f"Step {env.step_count + 1}/{ep_spec.max_steps}. "
                    f"Recent history: {json.dumps(recent_actions)}. "
                    "Choose the next action from: move_forward, turn_left, turn_right, stop. "
                    'Return JSON: {"action": "..."}.'
                )
            sim_ctx = (
                {
                    "step": env.step_count,
                    "optimal_action": env.optimal_action(),
                    "lod_tier": ep_spec.lod_tier.value,
                    "action_mode": action_mode.value,
                    "heading_bucket": env.heading_bucket,
                }
                if provider.is_simulated
                else None
            )
            req = ModelRequest(
                sample_id=f"{ep_spec.episode_id}_s{env.step_count}",
                task_type=TaskType.MULTISTEP_NAVIGATION,
                prompt_text=prompt_text,
                image_paths=[str(images_dir / img_fn)],
                choices=["move_forward", "turn_left", "turn_right", "stop"],
                history_trace=recent_actions,
                offline_sim_context=sim_ctx,
            )
            try:
                resp = provider.infer(req)
            except BudgetExceededError:
                budget_stopped = True
                break
            parsed = resp.parsed or parse_model_json(resp.raw_text)
            total_lat_ms = resp.latency_ms
            total_step_tokens = resp.total_tokens
            raw_out = resp.raw_text
            mcp_tool_called: str | None = None
            mcp_tool_args: dict[str, Any] | None = None
            mcp_summary: str | None = None
            mcp_tokens = 0

            if action_mode == EvalActionMode.HYBRID_MCP and parsed.get("mcp_tool"):
                mcp_tool_called = str(parsed["mcp_tool"]).strip()
                mcp_tool_args = parsed.get("mcp_args") if isinstance(parsed.get("mcp_args"), dict) else {}
                tool_payload, mcp_tokens = env.query_mcp_spatial_tool(mcp_tool_called, mcp_tool_args)
                dist_val = tool_payload.get("remaining_distance_m", tool_payload.get("distance_to_goal_m"))
                align_val = tool_payload.get("alignment", "landmark")
                mcp_summary = f"{tool_payload.get('tool')} ({align_val}, dist={dist_val}m)"
                if not parsed.get("action") and not parsed.get("answer"):
                    followup_req = ModelRequest(
                        sample_id=f"{ep_spec.episode_id}_s{env.step_count}_post_mcp",
                        task_type=TaskType.MULTISTEP_NAVIGATION,
                        prompt_text=(
                            f"{prompt_text}\nMCP tool result ({mcp_tool_called}): "
                            f"{json.dumps(tool_payload, ensure_ascii=False)}\n"
                            'Now return final JSON action: {"action": "..."}.'
                        ),
                        image_paths=[str(images_dir / img_fn)],
                        choices=["move_forward", "turn_left", "turn_right", "stop"],
                        history_trace=recent_actions,
                        offline_sim_context=sim_ctx,
                    )
                    try:
                        resp2 = provider.infer(followup_req)
                    except BudgetExceededError:
                        budget_stopped = True
                        break
                    total_lat_ms += resp2.latency_ms
                    total_step_tokens += resp2.total_tokens
                    raw_out = resp2.raw_text
                    parsed = resp2.parsed or parse_model_json(resp2.raw_text)

            act = str(parsed.get("action") or parsed.get("answer") or "stop")
            env.step(
                act,
                raw_output=raw_out,
                latency_ms=total_lat_ms,
                tokens=total_step_tokens,
                mcp_tool_called=mcp_tool_called,
                mcp_tool_args=mcp_tool_args,
                mcp_tool_response_summary=mcp_summary,
                mcp_context_tokens=mcp_tokens,
            )
        if not budget_stopped:
            episode_results.append(env.to_result())

    metrics = compute_metrics_summary(
        ordered_sample_results,
        episode_results,
        is_simulated=provider.is_simulated,
        action_mode=action_mode,
        baseline_vision_spl=baseline_vision_spl,
    )

    is_sim = provider.is_simulated
    if is_sim:
        badge = (
            "SIMULATED OFFLINE BASELINE (HYBRID VISION+MCP)"
            if action_mode == EvalActionMode.HYBRID_MCP
            else "SIMULATED OFFLINE BASELINE"
        )
    else:
        mode_tag = "HYBRID VISION+MCP" if action_mode == EvalActionMode.HYBRID_MCP else "VISION-ONLY"
        badge = f"LIVE MODEL ({provider.config.provider_kind.value.upper()} / {mode_tag})"
    disclaimer = (
        "SIMULATED OFFLINE DEMO RESULT: Generated by a deterministic zero-key baseline provider to test "
        "pipeline metrics and interactive visualizations. NOT a real VLM accuracy measurement."
        if is_sim
        else (
            "LIVE MODEL RESULT ON SYNTHETIC/ABSTRACTED 3D SCENES: Reflects measured performance strictly "
            "on SpatialForge Agent Bench v"
            + manifest.version
            + " and must NOT be extrapolated directly to unconstrained real-world generalization."
        )
    )

    report_id = f"{provider.config.provider_id}__v{manifest.version}__seed{run_seed}"
    return EvalReport(
        report_id=report_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        dataset_version=manifest.version,
        dataset_seed=manifest.seed,
        run_seed=run_seed,
        action_mode=action_mode,
        provider=provider.config,
        is_simulated=is_sim,
        result_badge=badge,
        disclaimer=disclaimer,
        budget_policy=budget.policy,
        budget_consumed=budget.snapshot(),
        metrics=metrics,
        sample_results=ordered_sample_results,
        episode_results=episode_results,
    )


def export_report_artifacts(report: EvalReport, out_dir: Path) -> dict[str, Path]:
    """Write report.json, summary.csv, samples.csv, and episodes.csv."""
    out_dir.mkdir(parents=True, exist_ok=True)
    report_json = out_dir / f"{report.provider.provider_id}_report.json"
    summary_csv = out_dir / f"{report.provider.provider_id}_summary.csv"
    samples_csv = out_dir / f"{report.provider.provider_id}_samples.csv"
    episodes_csv = out_dir / f"{report.provider.provider_id}_episodes.csv"

    report_json.write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    m = report.metrics
    hm = m.hybrid_mcp
    with summary_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "provider_id",
                "model_name",
                "action_mode",
                "is_simulated",
                "dataset_version",
                "overall_accuracy",
                "grounding_mean_iou",
                "grounding_iou_at_50",
                "click_success_rate",
                "navigation_success_rate",
                "spl",
                "average_steps_all",
                "repeated_action_rate",
                "tool_call_rate",
                "avg_tool_calls",
                "hybrid_gain_spl",
                "context_token_overhead",
                "ttft_mean_ms",
                "latency_mean_ms",
                "total_tokens",
                "estimated_cost_usd",
            ]
        )
        w.writerow(
            [
                report.provider.provider_id,
                report.provider.model_name,
                report.action_mode.value,
                report.is_simulated,
                report.dataset_version,
                m.overall_accuracy,
                m.grounding_mean_iou,
                m.grounding_iou_at_50,
                m.click_success_rate,
                m.navigation_success_rate,
                m.spl,
                m.average_steps_all,
                m.repeated_action_rate,
                hm.tool_call_rate,
                hm.avg_tool_calls,
                "" if hm.hybrid_gain_spl is None else hm.hybrid_gain_spl,
                hm.context_token_overhead,
                "" if m.ttft_stats.mean_ms is None else m.ttft_stats.mean_ms,
                "" if m.latency_stats.mean_ms is None else m.latency_stats.mean_ms,
                m.total_tokens,
                m.estimated_cost_usd,
            ]
        )

    with samples_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "sample_id",
                "task_type",
                "scene_id",
                "lod_tier",
                "passed",
                "score",
                "iou",
                "click_hit",
                "failure_category",
                "ttft_ms",
                "latency_ms",
                "total_tokens",
            ]
        )
        for r in report.sample_results:
            w.writerow(
                [
                    r.sample_id,
                    r.task_type.value,
                    r.scene_id,
                    r.lod_tier.value,
                    r.passed,
                    r.score,
                    "" if r.iou is None else r.iou,
                    "" if r.click_hit is None else r.click_hit,
                    r.failure_category or "",
                    "" if r.ttft_ms is None else r.ttft_ms,
                    r.latency_ms,
                    r.total_tokens,
                ]
            )

    with episodes_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "episode_id",
                "scene_id",
                "lod_tier",
                "action_mode",
                "success",
                "spl",
                "steps",
                "optimal_steps",
                "path_length_m",
                "optimal_path_m",
                "repeated_action_count",
                "repeated_action_rate",
                "tool_calls_count",
                "tool_context_tokens",
                "termination_reason",
            ]
        )
        for ep in report.episode_results:
            w.writerow(
                [
                    ep.episode_id,
                    ep.scene_id,
                    ep.lod_tier.value,
                    ep.action_mode.value,
                    ep.success,
                    ep.spl,
                    ep.steps,
                    ep.optimal_steps,
                    ep.path_length_m,
                    ep.optimal_path_m,
                    ep.repeated_action_count,
                    ep.repeated_action_rate,
                    ep.tool_calls_count,
                    ep.tool_context_tokens,
                    ep.termination_reason,
                ]
            )

    return {
        "report_json": report_json,
        "summary_csv": summary_csv,
        "samples_csv": samples_csv,
        "episodes_csv": episodes_csv,
    }


def export_comparison_bundle(report_paths: list[Path], out_dir: Path) -> dict[str, Any]:
    """Build multi-model comparison JSON & CSV strictly keeping simulated vs live flags visible."""
    out_dir.mkdir(parents=True, exist_ok=True)
    reports = [EvalReport.model_validate_json(p.read_text(encoding="utf-8")) for p in report_paths]

    # Identify paired vision-only reference per simulated/live cohort for exact hybrid_gain_spl
    vision_ref_by_sim: dict[bool, EvalReport] = {}
    for rep in reports:
        if rep.action_mode != EvalActionMode.VISION_ONLY:
            continue
        cur = vision_ref_by_sim.get(rep.is_simulated)
        if rep.provider.provider_id == "mock_oracle_noisy" or cur is None or (
            cur.provider.provider_id != "mock_oracle_noisy" and rep.metrics.spl > cur.metrics.spl
        ):
            vision_ref_by_sim[rep.is_simulated] = rep

    rows: list[dict[str, Any]] = []
    hybrid_comparisons: list[dict[str, Any]] = []
    for rep in reports:
        m = rep.metrics
        hm = m.hybrid_mcp
        gain_spl = hm.hybrid_gain_spl
        ref_rep = vision_ref_by_sim.get(rep.is_simulated)
        if rep.action_mode == EvalActionMode.HYBRID_MCP and ref_rep is not None:
            gain_spl = round(m.spl - ref_rep.metrics.spl, 4)
            hybrid_comparisons.append(
                {
                    "hybrid_provider_id": rep.provider.provider_id,
                    "hybrid_display_name": rep.provider.display_name,
                    "vision_provider_id": ref_rep.provider.provider_id,
                    "vision_display_name": ref_rep.provider.display_name,
                    "is_simulated": rep.is_simulated,
                    "spl_vision_only": ref_rep.metrics.spl,
                    "spl_hybrid_mcp": m.spl,
                    "hybrid_gain_spl": gain_spl,
                    "nav_sr_vision_only": ref_rep.metrics.navigation_success_rate,
                    "nav_sr_hybrid_mcp": m.navigation_success_rate,
                    "repeated_action_vision_only": ref_rep.metrics.repeated_action_rate,
                    "repeated_action_hybrid_mcp": m.repeated_action_rate,
                    "tool_call_rate": hm.tool_call_rate,
                    "avg_tool_calls": hm.avg_tool_calls,
                    "schema_tokens_overhead": hm.schema_tokens_overhead,
                    "tool_response_tokens_total": hm.tool_response_tokens_total,
                    "context_token_overhead": hm.context_token_overhead,
                }
            )
        rows.append(
            {
                "report_id": rep.report_id,
                "report_file": f"{rep.provider.provider_id}_report.json",
                "provider_id": rep.provider.provider_id,
                "display_name": rep.provider.display_name,
                "model_name": rep.provider.model_name,
                "provider_kind": rep.provider.provider_kind.value,
                "action_mode": rep.action_mode.value,
                "is_simulated": rep.is_simulated,
                "result_badge": rep.result_badge,
                "dataset_version": rep.dataset_version,
                "overall_accuracy": m.overall_accuracy,
                "grounding_mean_iou": m.grounding_mean_iou,
                "grounding_iou_at_50": m.grounding_iou_at_50,
                "click_success_rate": m.click_success_rate,
                "navigation_success_rate": m.navigation_success_rate,
                "spl": m.spl,
                "average_steps_all": m.average_steps_all,
                "repeated_action_rate": m.repeated_action_rate,
                "tool_call_rate": hm.tool_call_rate,
                "avg_tool_calls": hm.avg_tool_calls,
                "hybrid_gain_spl": gain_spl,
                "context_token_overhead": hm.context_token_overhead,
                "ttft_mean_ms": m.ttft_stats.mean_ms,
                "latency_mean_ms": m.latency_stats.mean_ms,
                "total_tokens": m.total_tokens,
                "estimated_cost_usd": m.estimated_cost_usd,
                "lod_delta_low_minus_high": m.lod_robustness.get("delta_low_minus_high_pass_rate", 0.0),
                "per_task_scores": m.per_task_scores,
            }
        )

    bundle = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "contains_simulated_runs": any(r["is_simulated"] for r in rows),
        "contains_live_runs": any(not r["is_simulated"] for r in rows),
        "integrity_notice": (
            "Simulated offline baselines (`is_simulated: true`) are included strictly for zero-key "
            "demonstration and pipeline verification; never compare simulated scores as real VLM benchmarks."
        ),
        "hybrid_vs_vision": hybrid_comparisons,
        "runs": rows,
    }
    (out_dir / "comparison.json").write_text(
        json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    with (out_dir / "comparison.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        cols = [
            "provider_id",
            "display_name",
            "model_name",
            "action_mode",
            "is_simulated",
            "overall_accuracy",
            "grounding_mean_iou",
            "click_success_rate",
            "navigation_success_rate",
            "spl",
            "average_steps_all",
            "repeated_action_rate",
            "tool_call_rate",
            "avg_tool_calls",
            "hybrid_gain_spl",
            "context_token_overhead",
            "ttft_mean_ms",
            "latency_mean_ms",
            "total_tokens",
            "estimated_cost_usd",
            "lod_delta_low_minus_high",
        ]
        w.writerow(cols)
        for row in rows:
            w.writerow(["" if row[c] is None else row[c] for c in cols])

    return bundle
