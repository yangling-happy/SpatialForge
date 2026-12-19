"""Task prompt builders, robust JSON output parser, and deterministic scorers for all 8 task families."""

from __future__ import annotations

import json
import re
from typing import Any

from .geometry import compute_iou, point_distance, point_in_bbox
from .schemas import BBox2D, BenchmarkSample, ModelResponse, Point2D, SampleEvalResult, TaskType

JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", re.IGNORECASE)
JSON_OBJ_RE = re.compile(r"\{[\s\S]*\}")


def parse_model_json(raw_text: str) -> dict[str, Any]:
    """Extract structured JSON from a VLM response (handles markdown code fences cleanly)."""
    text = (raw_text or "").strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    m = JSON_BLOCK_RE.search(text)
    if m:
        try:
            parsed = json.loads(m.group(1))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    m2 = JSON_OBJ_RE.search(text)
    if m2:
        try:
            parsed = json.loads(m2.group(0))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return {}


def _normalize_coord_val(val: float) -> float:
    """Accept either [0, 1] normalized coordinates or [0, 1000] VLM grid coordinates."""
    v = float(val)
    if v > 1.001:
        v = v / 1000.0
    return max(0.0, min(1.0, v))


def extract_bbox(parsed: dict[str, Any]) -> BBox2D | None:
    raw = parsed.get("bbox") or parsed.get("box") or parsed.get("bbox_2d")
    if isinstance(raw, (list, tuple)) and len(raw) == 4:
        try:
            x1, y1, x2, y2 = (_normalize_coord_val(c) for c in raw)
            if x2 < x1:
                x1, x2 = x2, x1
            if y2 < y1:
                y1, y2 = y2, y1
            return BBox2D(x1=x1, y1=y1, x2=x2, y2=y2)
        except Exception:
            return None
    if isinstance(raw, dict):
        try:
            x1 = _normalize_coord_val(raw["x1"])
            y1 = _normalize_coord_val(raw["y1"])
            x2 = _normalize_coord_val(raw["x2"])
            y2 = _normalize_coord_val(raw["y2"])
            if x2 < x1:
                x1, x2 = x2, x1
            if y2 < y1:
                y1, y2 = y2, y1
            return BBox2D(x1=x1, y1=y1, x2=x2, y2=y2)
        except Exception:
            return None
    return None


def extract_click_point(parsed: dict[str, Any]) -> Point2D | None:
    raw = parsed.get("click") or parsed.get("point") or parsed.get("coord")
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        try:
            return Point2D(x=_normalize_coord_val(raw[0]), y=_normalize_coord_val(raw[1]))
        except Exception:
            return None
    if isinstance(raw, dict) and "x" in raw and "y" in raw:
        try:
            return Point2D(x=_normalize_coord_val(raw["x"]), y=_normalize_coord_val(raw["y"]))
        except Exception:
            return None
    if "x" in parsed and "y" in parsed:
        try:
            return Point2D(x=_normalize_coord_val(parsed["x"]), y=_normalize_coord_val(parsed["y"]))
        except Exception:
            return None
    return None


def _norm_label(val: Any) -> str:
    return str(val or "").strip().lower().replace("-", "_").replace(" ", "_")


def score_sample(sample: BenchmarkSample, response: ModelResponse) -> SampleEvalResult:
    """Evaluate a single static benchmark sample across all task families."""
    parsed = response.parsed or parse_model_json(response.raw_text)
    gt = sample.ground_truth
    task_type = sample.task_type
    sub_kind = str(gt.get("sub_task", task_type.value))

    passed = False
    score = 0.0
    iou: float | None = None
    click_hit: bool | None = None
    click_dist: float | None = None
    failure_cat: str | None = None

    if response.error:
        failure_cat = "provider_error"
    elif task_type == TaskType.OBJECT_LOCALIZATION or (
        task_type == TaskType.LOD_ROBUSTNESS and sub_kind == "object_localization"
    ):
        pred_box = extract_bbox(parsed)
        gt_box = BBox2D(**gt["bbox_norm"])
        if pred_box is None:
            iou = 0.0
            failure_cat = "parse_error_missing_bbox"
        else:
            iou = round(compute_iou(pred_box, gt_box), 4)
            score = iou
            passed = iou >= 0.5
            if not passed:
                failure_cat = "lod_degradation_low_iou" if task_type == TaskType.LOD_ROBUSTNESS else "low_iou_localization"
            parsed = {"bbox": pred_box.as_list()}

    elif task_type == TaskType.CLICK_GROUNDING or (
        task_type == TaskType.LOD_ROBUSTNESS and sub_kind == "click_grounding"
    ):
        pred_pt = extract_click_point(parsed)
        gt_box = BBox2D(**gt["bbox_norm"])
        gt_center = Point2D(**gt["center_norm"])
        if pred_pt is None:
            click_hit = False
            click_dist = 1.0
            failure_cat = "parse_error_missing_click"
        else:
            click_hit = point_in_bbox(pred_pt, gt_box)
            click_dist = round(point_distance(pred_pt, gt_center), 4)
            passed = bool(click_hit)
            score = 1.0 if passed else 0.0
            if not passed:
                failure_cat = "lod_degradation_click_miss" if task_type == TaskType.LOD_ROBUSTNESS else "click_outside_target"
            parsed = {"x": round(pred_pt.x, 4), "y": round(pred_pt.y, 4)}

    elif task_type == TaskType.SPATIAL_RELATION:
        pred_rel = _norm_label(parsed.get("answer") or parsed.get("relation"))
        gt_rel = _norm_label(gt["answer"])
        passed = pred_rel == gt_rel
        score = 1.0 if passed else 0.0
        if not passed:
            failure_cat = "parse_error_missing_answer" if not pred_rel else f"spatial_relation_flip_{gt.get('axis', 'axis')}"
        parsed = {"answer": pred_rel}

    elif task_type == TaskType.MULTIVIEW_CONSISTENCY:
        pred_present = parsed.get("present")
        if isinstance(pred_present, str):
            pred_present = pred_present.strip().lower() in {"true", "yes", "1"}
        gt_present = bool(gt["present"])

        if not isinstance(pred_present, bool):
            failure_cat = "parse_error_missing_present"
        elif pred_present != gt_present:
            passed = False
            score = 0.0
            failure_cat = "multiview_presence_mismatch"
        elif not gt_present:
            # Correctly identified that target left view or became occluded
            passed = True
            score = 1.0
        else:
            # Target is present in View B: check either click hit or bbox IoU >= 0.4 or choice match
            pred_pt = extract_click_point(parsed)
            pred_box = extract_bbox(parsed)
            gt_box = BBox2D(**gt["view_b_bbox_norm"])
            gt_center = Point2D(**gt["view_b_center_norm"])
            if pred_box is not None:
                iou = round(compute_iou(pred_box, gt_box), 4)
                passed = iou >= 0.4
                score = iou
            elif pred_pt is not None:
                click_hit = point_in_bbox(pred_pt, gt_box)
                click_dist = round(point_distance(pred_pt, gt_center), 4)
                passed = bool(click_hit)
                score = 1.0 if passed else 0.0
            else:
                pred_choice = _norm_label(parsed.get("answer") or parsed.get("region"))
                gt_choice = _norm_label(gt.get("view_b_quadrant", ""))
                passed = bool(gt_choice and pred_choice == gt_choice)
                score = 1.0 if passed else 0.0
            if not passed:
                failure_cat = "multiview_correspondence_error"

    elif task_type == TaskType.NAVIGATION_NEXT_STEP:
        pred_act = _norm_label(parsed.get("action") or parsed.get("answer"))
        gt_act = _norm_label(gt["action"])
        passed = pred_act == gt_act
        score = 1.0 if passed else 0.0
        if not passed:
            failure_cat = "parse_error_missing_action" if not pred_act else "wrong_navigation_action"
        parsed = {"action": pred_act}

    elif task_type == TaskType.REPEATED_ACTION_DETECTION:
        pred_loop = _norm_label(parsed.get("loop_type") or parsed.get("answer"))
        gt_loop = _norm_label(gt["loop_type"])
        pred_recovery = _norm_label(parsed.get("recommended_action", ""))
        gt_recovery = _norm_label(gt.get("recommended_action", ""))
        loop_ok = pred_loop == gt_loop
        rec_ok = (not gt_recovery) or (pred_recovery == gt_recovery)
        passed = loop_ok and rec_ok
        score = 1.0 if passed else (0.5 if loop_ok else 0.0)
        if not passed:
            failure_cat = "missed_loop_pattern" if not loop_ok else "wrong_loop_recovery"
        parsed = {"loop_type": pred_loop, "recommended_action": pred_recovery}

    else:
        failure_cat = f"unsupported_task_{task_type.value}"

    return SampleEvalResult(
        sample_id=sample.sample_id,
        task_type=sample.task_type,
        scene_id=sample.scene_id,
        lod_tier=sample.lod_tier,
        view_ids=sample.view_ids,
        image_files=sample.prompt.image_files,
        instruction=sample.prompt.instruction,
        instruction_zh=sample.prompt.instruction_zh,
        ground_truth=gt,
        prediction=parsed,
        raw_output=response.raw_text,
        passed=passed,
        score=round(score, 4),
        iou=iou,
        click_hit=click_hit,
        click_center_dist=click_dist,
        failure_category=failure_cat,
        ttft_ms=response.ttft_ms,
        latency_ms=round(response.latency_ms, 2),
        prompt_tokens=response.prompt_tokens,
        completion_tokens=response.completion_tokens,
        total_tokens=response.total_tokens,
        estimated_cost_usd=round(response.estimated_cost_usd, 6),
        error=response.error,
    )
