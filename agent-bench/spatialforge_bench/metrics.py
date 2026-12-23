"""Exact computation of all 10 SpatialForge Agent Bench evaluation metrics."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import numpy as np

from .env import MCP_SCHEMA_TOKENS_PER_EPISODE
from .schemas import (
    EvalActionMode,
    HybridMcpMetrics,
    LatencyStats,
    LodTier,
    MetricsSummary,
    NavigationEpisodeResult,
    SampleEvalResult,
    TaskType,
)


def _latency_stats(values: list[float], note: str = "") -> LatencyStats:
    if not values:
        return LatencyStats(mean_ms=None, p50_ms=None, p95_ms=None, note=note or "N/A")
    arr = np.array(values, dtype=np.float64)
    return LatencyStats(
        mean_ms=round(float(np.mean(arr)), 2),
        p50_ms=round(float(np.percentile(arr, 50)), 2),
        p95_ms=round(float(np.percentile(arr, 95)), 2),
        note=note,
    )


def compute_metrics_summary(
    sample_results: list[SampleEvalResult],
    episode_results: list[NavigationEpisodeResult],
    is_simulated: bool = False,
    *,
    action_mode: EvalActionMode = EvalActionMode.VISION_ONLY,
    baseline_vision_spl: float | None = None,
) -> MetricsSummary:
    """Compute all 10 canonical benchmark metrics + per-task, LOD robustness, and failure breakdowns."""
    # 1. Accuracy across discrete decision / classification tasks (and overall pass rate)
    discrete_tasks = {
        TaskType.SPATIAL_RELATION,
        TaskType.MULTIVIEW_CONSISTENCY,
        TaskType.NAVIGATION_NEXT_STEP,
        TaskType.REPEATED_ACTION_DETECTION,
    }
    discrete_samples = [r for r in sample_results if r.task_type in discrete_tasks]
    if discrete_samples:
        overall_accuracy = sum(1 for r in discrete_samples if r.passed) / len(discrete_samples)
    elif sample_results:
        overall_accuracy = sum(1 for r in sample_results if r.passed) / len(sample_results)
    else:
        overall_accuracy = 0.0

    # 2. Grounding IoU (object_localization + bbox subset of lod_robustness)
    iou_samples = [r for r in sample_results if r.iou is not None]
    if iou_samples:
        grounding_mean_iou = float(np.mean([r.iou for r in iou_samples if r.iou is not None]))
        grounding_iou_at_50 = sum(1 for r in iou_samples if (r.iou or 0.0) >= 0.5) / len(iou_samples)
    else:
        grounding_mean_iou = 0.0
        grounding_iou_at_50 = 0.0

    # 3. Click Success Rate
    click_samples = [r for r in sample_results if r.click_hit is not None]
    if click_samples:
        click_success_rate = sum(1 for r in click_samples if r.click_hit) / len(click_samples)
        dists = [r.click_center_dist for r in click_samples if r.click_center_dist is not None]
        click_mean_center_dist = float(np.mean(dists)) if dists else 0.0
    else:
        click_success_rate = 0.0
        click_mean_center_dist = 0.0

    # 4, 5, 6, 7. Closed-loop navigation metrics (SR, SPL, Avg Steps, Repeated Action Rate)
    if episode_results:
        nav_sr = sum(1 for e in episode_results if e.success) / len(episode_results)
        spl = float(np.mean([e.spl for e in episode_results]))
        avg_steps_all = float(np.mean([e.steps for e in episode_results]))
        succ_steps = [e.steps for e in episode_results if e.success]
        avg_steps_succ = float(np.mean(succ_steps)) if succ_steps else 0.0
        total_rep = sum(e.repeated_action_count for e in episode_results)
        total_steps = sum(max(1, e.steps) for e in episode_results)
        repeated_action_rate = total_rep / max(1, total_steps)
    else:
        nav_sr = 0.0
        spl = 0.0
        avg_steps_all = 0.0
        avg_steps_succ = 0.0
        repeated_action_rate = 0.0

    # 8, 9, 10. Latency, TTFT, Token Usage & Cost
    ttfts = [r.ttft_ms for r in sample_results if r.ttft_ms is not None]
    latencies = [r.latency_ms for r in sample_results]
    for ep in episode_results:
        for st in ep.trace:
            latencies.append(st.latency_ms)

    ttft_note = (
        "Simulated offline baseline (null TTFT — no network stream)"
        if is_simulated and not ttfts
        else ("Streaming TTFT measured client-side" if ttfts else "Non-streaming mode (TTFT unavailable)")
    )
    lat_note = "Local deterministic offline execution latency (NOT live API latency)" if is_simulated else "End-to-end API wall-clock latency"

    prompt_tokens = sum(r.prompt_tokens for r in sample_results)
    completion_tokens = sum(r.completion_tokens for r in sample_results)
    ep_tokens = sum(st.tokens for ep in episode_results for st in ep.trace)
    schema_overhead_total = (
        len(episode_results) * MCP_SCHEMA_TOKENS_PER_EPISODE
        if action_mode == EvalActionMode.HYBRID_MCP
        else 0
    )
    tool_resp_tokens_total = sum(st.mcp_context_tokens for ep in episode_results for st in ep.trace)
    total_tool_calls = sum(ep.tool_calls_count for ep in episode_results)
    total_nav_steps = sum(max(1, ep.steps) for ep in episode_results)
    context_token_overhead = schema_overhead_total + tool_resp_tokens_total
    total_tokens = sum(r.total_tokens for r in sample_results) + ep_tokens + schema_overhead_total
    est_cost = sum(r.estimated_cost_usd for r in sample_results)

    hybrid_metrics = HybridMcpMetrics(
        action_mode=action_mode,
        tool_call_rate=round(total_tool_calls / max(1, total_nav_steps), 4) if episode_results else 0.0,
        avg_tool_calls=round(total_tool_calls / max(1, len(episode_results)), 2) if episode_results else 0.0,
        hybrid_gain_spl=(
            round(spl - baseline_vision_spl, 4)
            if (baseline_vision_spl is not None and action_mode == EvalActionMode.HYBRID_MCP)
            else None
        ),
        schema_tokens_overhead=schema_overhead_total,
        tool_response_tokens_total=tool_resp_tokens_total,
        context_token_overhead=context_token_overhead,
    )

    # Per-task breakdown
    by_task: dict[str, list[SampleEvalResult]] = defaultdict(list)
    for r in sample_results:
        by_task[r.task_type.value].append(r)

    per_task_scores: dict[str, dict[str, Any]] = {}
    for task_name, items in sorted(by_task.items()):
        pass_rate = sum(1 for x in items if x.passed) / len(items)
        mean_score = float(np.mean([x.score for x in items]))
        entry: dict[str, Any] = {
            "count": len(items),
            "passed": sum(1 for x in items if x.passed),
            "pass_rate": round(pass_rate, 4),
            "mean_score": round(mean_score, 4),
        }
        ious = [x.iou for x in items if x.iou is not None]
        if ious:
            entry["mean_iou"] = round(float(np.mean(ious)), 4)
        clicks = [x.click_hit for x in items if x.click_hit is not None]
        if clicks:
            entry["click_sr"] = round(sum(1 for c in clicks if c) / len(clicks), 4)
        per_task_scores[task_name] = entry

    if episode_results:
        per_task_scores[TaskType.MULTISTEP_NAVIGATION.value] = {
            "count": len(episode_results),
            "passed": sum(1 for e in episode_results if e.success),
            "pass_rate": round(nav_sr, 4),
            "mean_score": round(spl, 4),
            "spl": round(spl, 4),
            "avg_steps": round(avg_steps_all, 2),
            "repeated_action_rate": round(repeated_action_rate, 4),
        }

    # Paired LOD Robustness Matrix (high vs mid vs low)
    lod_buckets: dict[str, list[SampleEvalResult]] = {t.value: [] for t in LodTier}
    for r in sample_results:
        if r.task_type == TaskType.LOD_ROBUSTNESS:
            lod_buckets[r.lod_tier.value].append(r)
    # Fallback to all localization/click samples if explicit lod_robustness samples weren't filtered
    if not any(lod_buckets.values()):
        for r in sample_results:
            lod_buckets[r.lod_tier.value].append(r)

    lod_summary: dict[str, Any] = {}
    for tier in ("high", "mid", "low"):
        items = lod_buckets[tier]
        if not items:
            lod_summary[tier] = {"count": 0, "pass_rate": 0.0, "mean_iou": None, "click_sr": None}
            continue
        ious = [x.iou for x in items if x.iou is not None]
        clicks = [x.click_hit for x in items if x.click_hit is not None]
        lod_summary[tier] = {
            "count": len(items),
            "pass_rate": round(sum(1 for x in items if x.passed) / len(items), 4),
            "mean_iou": round(float(np.mean(ious)), 4) if ious else None,
            "click_sr": round(sum(1 for c in clicks if c) / len(clicks), 4) if clicks else None,
        }

    high_pr = lod_summary["high"]["pass_rate"]
    low_pr = lod_summary["low"]["pass_rate"]
    high_iou = lod_summary["high"]["mean_iou"]
    low_iou = lod_summary["low"]["mean_iou"]
    lod_summary["delta_low_minus_high_pass_rate"] = round(low_pr - high_pr, 4)
    lod_summary["retention_low_over_high"] = round(low_pr / high_pr, 4) if high_pr > 0 else 0.0
    if high_iou is not None and low_iou is not None:
        lod_summary["delta_low_minus_high_iou"] = round(low_iou - high_iou, 4)

    # Failure taxonomy
    failures = Counter(r.failure_category for r in sample_results if not r.passed and r.failure_category)
    for ep in episode_results:
        if not ep.success:
            failures[f"nav_{ep.termination_reason}"] += 1
        if ep.repeated_action_count > 0:
            failures["nav_repeated_action_loop"] += 1

    return MetricsSummary(
        overall_accuracy=round(overall_accuracy, 4),
        grounding_mean_iou=round(grounding_mean_iou, 4),
        grounding_iou_at_50=round(grounding_iou_at_50, 4),
        click_success_rate=round(click_success_rate, 4),
        click_mean_center_dist=round(click_mean_center_dist, 4),
        navigation_success_rate=round(nav_sr, 4),
        spl=round(spl, 4),
        average_steps_all=round(avg_steps_all, 2),
        average_steps_success=round(avg_steps_succ, 2),
        repeated_action_rate=round(repeated_action_rate, 4),
        ttft_stats=_latency_stats(ttfts, note=ttft_note),
        latency_stats=_latency_stats(latencies, note=lat_note),
        prompt_tokens_total=prompt_tokens,
        completion_tokens_total=completion_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=round(est_cost, 6),
        per_task_scores=per_task_scores,
        lod_robustness=lod_summary,
        failure_breakdown=dict(failures),
        hybrid_mcp=hybrid_metrics,
    )
