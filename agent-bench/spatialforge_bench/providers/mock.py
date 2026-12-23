"""Zero-key deterministic offline baseline providers for CI & interactive demo.

SCIENTIFIC INTEGRITY NOTICE:
Every provider in this module sets `is_simulated = True` and `ProviderKind.SIMULATED_OFFLINE`.
They NEVER claim to be real VLM model evaluations. They exist strictly for:
  1. Verifying metric computation & UI rendering offline without API keys.
  2. Demonstrating contrast between naive heuristic failure modes, loop-prone agents,
     and spatially perturbed baselines across HIGH/MID/LOW LOD tiers.
"""

from __future__ import annotations

import hashlib
import json
import random
import time
from typing import Any

from ..schemas import ModelRequest, ModelResponse, TaskType
from .base import ModelProvider


def _seeded_rng(seed: int, sample_id: str) -> random.Random:
    digest = hashlib.sha256(f"{seed}:{sample_id}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, round(v, 4)))


class CenterBiasHeuristicProvider(ModelProvider):
    """Pure blind visual-prior baseline (reads NO ground truth).

    Always predicts center-of-frame box/click and default majority actions, establishing
    an honest non-oracle floor for localization, grounding, and navigation tasks.
    """

    def _call(self, request: ModelRequest) -> ModelResponse:
        t0 = time.perf_counter()
        rng = _seeded_rng(self.config.seed, request.sample_id)
        task = request.task_type
        parsed: dict[str, Any]

        if task == TaskType.OBJECT_LOCALIZATION or (
            task == TaskType.LOD_ROBUSTNESS and "bounding box" in request.prompt_text.lower()
        ):
            parsed = {"bbox": [0.30, 0.30, 0.70, 0.70]}
        elif task == TaskType.CLICK_GROUNDING or (
            task == TaskType.LOD_ROBUSTNESS and "click" in request.prompt_text.lower()
        ):
            parsed = {"x": 0.5, "y": 0.5}
        elif task == TaskType.SPATIAL_RELATION:
            parsed = {"answer": request.choices[0] if request.choices else "left"}
        elif task == TaskType.MULTIVIEW_CONSISTENCY:
            parsed = {"present": True, "x": 0.5, "y": 0.5}
        elif task in (TaskType.NAVIGATION_NEXT_STEP, TaskType.MULTISTEP_NAVIGATION):
            # Naive greedy forward heuristic without heading correction
            parsed = {"action": "move_forward" if rng.random() < 0.85 else "stop"}
        elif task == TaskType.REPEATED_ACTION_DETECTION:
            parsed = {"loop_type": "none", "recommended_action": "move_forward"}
        else:
            parsed = {"answer": "unknown"}

        raw = json.dumps(parsed, ensure_ascii=False)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return ModelResponse(
            raw_text=raw,
            parsed=parsed,
            ttft_ms=None,
            latency_ms=elapsed_ms,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            estimated_cost_usd=0.0,
            is_simulated=True,
        )


class LoopProneSimulatedProvider(ModelProvider):
    """Simulated offline agent exhibiting heading oscillation & coarse localization error.

    Designed specifically to exercise Repeated Action Rate, SPL penalties, and failure taxonomy
    in offline demos and CI tests (explicitly tagged `is_simulated = True`).
    """

    def _call(self, request: ModelRequest) -> ModelResponse:
        t0 = time.perf_counter()
        rng = _seeded_rng(self.config.seed + 77, request.sample_id)
        ctx = request.offline_sim_context or {}
        gt = ctx.get("ground_truth", {})
        lod = str(ctx.get("lod_tier", "high"))
        task = request.task_type
        sub = str(gt.get("sub_task", task.value))
        lod_noise = {"high": 0.08, "mid": 0.12, "low": 0.17}.get(lod, 0.10)

        parsed: dict[str, Any]
        if task == TaskType.OBJECT_LOCALIZATION or (
            task == TaskType.LOD_ROBUSTNESS and sub == "object_localization"
        ):
            b = gt.get("bbox_norm", {"x1": 0.3, "y1": 0.3, "x2": 0.7, "y2": 0.7})
            dx = rng.uniform(-lod_noise, lod_noise)
            dy = rng.uniform(-lod_noise, lod_noise)
            x1 = _clamp01(b["x1"] + dx)
            y1 = _clamp01(b["y1"] + dy)
            x2 = _clamp01(max(x1 + 0.04, b["x2"] + dx + rng.uniform(-0.04, 0.04)))
            y2 = _clamp01(max(y1 + 0.04, b["y2"] + dy + rng.uniform(-0.04, 0.04)))
            parsed = {"bbox": [x1, y1, x2, y2]}
        elif task == TaskType.CLICK_GROUNDING or (
            task == TaskType.LOD_ROBUSTNESS and sub == "click_grounding"
        ):
            c = gt.get("center_norm", {"x": 0.5, "y": 0.5})
            parsed = {
                "x": _clamp01(c["x"] + rng.uniform(-lod_noise, lod_noise)),
                "y": _clamp01(c["y"] + rng.uniform(-lod_noise, lod_noise)),
            }
        elif task == TaskType.SPATIAL_RELATION:
            gt_ans = gt.get("answer", "left")
            alts = [c for c in request.choices if c != gt_ans]
            parsed = {"answer": gt_ans if rng.random() < 0.62 else (alts[0] if alts else gt_ans)}
        elif task == TaskType.MULTIVIEW_CONSISTENCY:
            gt_present = bool(gt.get("present", True))
            pred_present = gt_present if rng.random() < 0.68 else (not gt_present)
            if pred_present and gt.get("view_b_center_norm"):
                c = gt["view_b_center_norm"]
                parsed = {
                    "present": True,
                    "x": _clamp01(c["x"] + rng.uniform(-0.11, 0.11)),
                    "y": _clamp01(c["y"] + rng.uniform(-0.11, 0.11)),
                }
            else:
                parsed = {"present": pred_present, "x": 0.5, "y": 0.5}
        elif task == TaskType.NAVIGATION_NEXT_STEP:
            gt_act = gt.get("action", "move_forward")
            parsed = {"action": gt_act if rng.random() < 0.58 else rng.choice(["turn_left", "turn_right"])}
        elif task == TaskType.MULTISTEP_NAVIGATION:
            step_idx = int(ctx.get("step", 0))
            opt = str(ctx.get("optimal_action", "move_forward"))
            # Deterministic oscillating loop pathology (turn_left <-> turn_right) for diagnostic replay
            if step_idx in (1, 2, 3, 4) and rng.random() < 0.85:
                parsed = {"action": "turn_left" if step_idx % 2 == 1 else "turn_right"}
            elif step_idx in (5, 6) and rng.random() < 0.50:
                parsed = {"action": "turn_left" if step_idx % 2 == 1 else "turn_right"}
            else:
                parsed = {"action": opt}
        elif task == TaskType.REPEATED_ACTION_DETECTION:
            gt_loop = gt.get("loop_type", "none")
            gt_rec = gt.get("recommended_action", "move_forward")
            if rng.random() < 0.55:
                parsed = {"loop_type": gt_loop, "recommended_action": gt_rec}
            else:
                parsed = {"loop_type": "none", "recommended_action": "move_forward"}
        else:
            parsed = {"answer": "unknown"}

        raw = json.dumps(parsed, ensure_ascii=False)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return ModelResponse(
            raw_text=raw,
            parsed=parsed,
            ttft_ms=None,
            latency_ms=elapsed_ms,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            estimated_cost_usd=0.0,
            is_simulated=True,
        )


class NoisySpatialSimulatedProvider(ModelProvider):
    """Simulated perturbed spatial baseline for offline demo & metric sensitivity testing.

    Adds controlled LOD-dependent localization noise (higher noise on LOW meshes than HIGH meshes)
    so users can inspect IoU/ClickSR/SPL/LOD-drop visualizations offline without API keys.
    Explicitly marked `is_simulated = True` in every report and UI view.
    """

    def _call(self, request: ModelRequest) -> ModelResponse:
        t0 = time.perf_counter()
        rng = _seeded_rng(self.config.seed + 19, request.sample_id)
        ctx = request.offline_sim_context or {}
        gt = ctx.get("ground_truth", {})
        lod = str(ctx.get("lod_tier", "high"))
        task = request.task_type
        sub = str(gt.get("sub_task", task.value))

        # Controlled synthetic noise scaled by LOD tier
        sigma = {"high": 0.028, "mid": 0.048, "low": 0.082}.get(lod, 0.04)
        error_prob = {"high": 0.08, "mid": 0.14, "low": 0.24}.get(lod, 0.10)

        parsed: dict[str, Any]
        if task == TaskType.OBJECT_LOCALIZATION or (
            task == TaskType.LOD_ROBUSTNESS and sub == "object_localization"
        ):
            b = gt.get("bbox_norm", {"x1": 0.3, "y1": 0.3, "x2": 0.7, "y2": 0.7})
            x1 = _clamp01(b["x1"] + rng.gauss(0.0, sigma))
            y1 = _clamp01(b["y1"] + rng.gauss(0.0, sigma))
            x2 = _clamp01(max(x1 + 0.03, b["x2"] + rng.gauss(0.0, sigma)))
            y2 = _clamp01(max(y1 + 0.03, b["y2"] + rng.gauss(0.0, sigma)))
            parsed = {"bbox": [x1, y1, x2, y2]}
        elif task == TaskType.CLICK_GROUNDING or (
            task == TaskType.LOD_ROBUSTNESS and sub == "click_grounding"
        ):
            c = gt.get("center_norm", {"x": 0.5, "y": 0.5})
            parsed = {
                "x": _clamp01(c["x"] + rng.gauss(0.0, sigma * 1.15)),
                "y": _clamp01(c["y"] + rng.gauss(0.0, sigma * 1.15)),
            }
        elif task == TaskType.SPATIAL_RELATION:
            gt_ans = gt.get("answer", "left")
            alts = [c for c in request.choices if c != gt_ans]
            parsed = {"answer": gt_ans if rng.random() > error_prob else (alts[0] if alts else gt_ans)}
        elif task == TaskType.MULTIVIEW_CONSISTENCY:
            gt_present = bool(gt.get("present", True))
            pred_present = gt_present if rng.random() > error_prob else (not gt_present)
            if pred_present and gt.get("view_b_center_norm"):
                c = gt["view_b_center_norm"]
                parsed = {
                    "present": True,
                    "x": _clamp01(c["x"] + rng.gauss(0.0, sigma * 1.2)),
                    "y": _clamp01(c["y"] + rng.gauss(0.0, sigma * 1.2)),
                }
            else:
                parsed = {"present": pred_present}
        elif task == TaskType.NAVIGATION_NEXT_STEP:
            gt_act = gt.get("action", "move_forward")
            alts = [a for a in ("move_forward", "turn_left", "turn_right", "stop") if a != gt_act]
            parsed = {"action": gt_act if rng.random() > error_prob else rng.choice(alts)}
        elif task == TaskType.MULTISTEP_NAVIGATION:
            opt = str(ctx.get("optimal_action", "move_forward"))
            if rng.random() > error_prob:
                parsed = {"action": opt}
            else:
                parsed = {"action": rng.choice(["turn_left", "turn_right"])}
        elif task == TaskType.REPEATED_ACTION_DETECTION:
            gt_loop = gt.get("loop_type", "none")
            gt_rec = gt.get("recommended_action", "move_forward")
            if rng.random() > error_prob:
                parsed = {"loop_type": gt_loop, "recommended_action": gt_rec}
            else:
                parsed = {"loop_type": "exact_repeat", "recommended_action": "turn_left"}
        else:
            parsed = {"answer": "unknown"}

        raw = json.dumps(parsed, ensure_ascii=False)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return ModelResponse(
            raw_text=raw,
            parsed=parsed,
            ttft_ms=None,
            latency_ms=elapsed_ms,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            estimated_cost_usd=0.0,
            is_simulated=True,
        )


class HybridMcpSimulatedProvider(NoisySpatialSimulatedProvider):
    """Simulated Hybrid (Vision + SpatialForge MCP) offline baseline (OSWorld-MCP paradigm).

    Uses the EXACT same perturbed visual backbone as `NoisySpatialSimulatedProvider` on static
    single-frame tasks, but during closed-loop multi-step navigation can invoke SpatialForge MCP
    spatial query tools (`plan_last100m_route` / `inspect_store_spatial`) whenever heading is
    misaligned or uncertain — trading explicit measured context token overhead for higher SPL
    and near-zero oscillation loops. Strictly tagged `is_simulated = True`.
    """

    def _call(self, request: ModelRequest) -> ModelResponse:
        if request.task_type != TaskType.MULTISTEP_NAVIGATION:
            return super()._call(request)

        t0 = time.perf_counter()
        rng = _seeded_rng(self.config.seed + 313, request.sample_id)
        ctx = request.offline_sim_context or {}
        opt = str(ctx.get("optimal_action", "move_forward"))
        lod = str(ctx.get("lod_tier", "high"))
        action_mode = str(ctx.get("action_mode", "hybrid_mcp"))
        heading_bucket = int(ctx.get("heading_bucket", 0))
        step_idx = int(ctx.get("step", 0))

        # Selective MCP tool invocation: invoke spatial route tool on initial orientation,
        # heading misalignment, or LOW-LOD ambiguity to avoid oscillation loops.
        should_call_mcp = action_mode == "hybrid_mcp" and (
            step_idx == 0 or heading_bucket != 0 or (lod == "low" and rng.random() < 0.45)
        )
        if should_call_mcp:
            tool_name = "plan_last100m_route" if heading_bucket != 0 or step_idx == 0 else "inspect_store_spatial"
            # Small residual execution error (3%) even with tool guidance keeps baseline realistic
            act = opt if rng.random() > 0.03 else rng.choice(["move_forward", "turn_left", "turn_right"])
            parsed: dict[str, Any] = {
                "mcp_tool": tool_name,
                "mcp_args": {"step": step_idx + 1},
                "action": act,
            }
        else:
            error_prob = {"high": 0.05, "mid": 0.09, "low": 0.16}.get(lod, 0.08)
            parsed = {"action": opt if rng.random() > error_prob else rng.choice(["turn_left", "turn_right"])}

        raw = json.dumps(parsed, ensure_ascii=False)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return ModelResponse(
            raw_text=raw,
            parsed=parsed,
            ttft_ms=None,
            latency_ms=elapsed_ms,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            estimated_cost_usd=0.0,
            is_simulated=True,
        )
