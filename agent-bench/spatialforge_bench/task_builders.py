"""Modular per-task sample & episode builders for all 8 SpatialForge Agent Bench families."""

from __future__ import annotations

import hashlib
import json
import random
from typing import Any

from .env import euclidean_xz
from .geometry import compute_spatial_relation
from .schemas import (
    BenchmarkSample,
    CapturedView,
    LodTier,
    NavigationEpisodeSpec,
    NavigationNode,
    ObjectVisibility,
    PromptPayload,
    TaskType,
)


def det_id(prefix: str, seed: int, key: str) -> str:
    h = hashlib.sha256(f"{seed}:{prefix}:{key}".encode("utf-8")).hexdigest()[:10]
    return f"{prefix}_{h}"


def quadrant_label(x: float, y: float) -> str:
    horiz = "left" if x < 0.5 else "right"
    vert = "top" if y < 0.5 else "bottom"
    return f"{vert}_{horiz}"


def build_localization_samples(
    sid: str,
    overview_high: CapturedView,
    admitted_over: list[ObjectVisibility],
    *,
    seed: int,
    rng: random.Random,
) -> list[BenchmarkSample]:
    """Task 1: Object Localization (up to 3 distinct visible targets per scene)."""
    out: list[BenchmarkSample] = []
    candidates = list(admitted_over)
    rng.shuffle(candidates)
    for obj in candidates[:3]:
        assert obj.bbox_norm is not None
        sample_id = det_id("loc", seed, f"{overview_high.view_id}:{obj.object_id}")
        out.append(
            BenchmarkSample(
                sample_id=sample_id,
                task_type=TaskType.OBJECT_LOCALIZATION,
                scene_id=sid,
                lod_tier=LodTier.HIGH,
                view_ids=[overview_high.view_id],
                prompt=PromptPayload(
                    sample_id=sample_id,
                    task_type=TaskType.OBJECT_LOCALIZATION,
                    instruction=(
                        f"Locate the '{obj.neutral_label}' in the image. "
                        "Return JSON with normalized 2D bounding box [x1, y1, x2, y2] in [0, 1]: "
                        '{"bbox": [x1, y1, x2, y2]}.'
                    ),
                    instruction_zh=(
                        f"在画面中定位「{obj.neutral_label_zh}」，返回归一化二维包围框 "
                        '{"bbox": [x1, y1, x2, y2]}（取值范围 0 到 1）。'
                    ),
                    image_files=[overview_high.image_filename],
                    expected_json_schema={"bbox": ["float", "float", "float", "float"]},
                ),
                ground_truth={
                    "object_id": obj.object_id,
                    "neutral_label": obj.neutral_label,
                    "neutral_label_zh": obj.neutral_label_zh,
                    "bbox_norm": obj.bbox_norm.model_dump(),
                    "visible_ratio": obj.visible_ratio,
                    "area_ratio": obj.area_ratio,
                },
            )
        )
    return out


def build_spatial_relation_samples(
    sid: str,
    overview_high: CapturedView,
    admitted_over: list[ObjectVisibility],
    *,
    seed: int,
    rng: random.Random,
) -> list[BenchmarkSample]:
    """Task 2: Camera-frame left/right and front/back spatial relation pairs."""
    out: list[BenchmarkSample] = []
    lr_added = 0
    fb_added = 0
    pairs = [(a, b) for i, a in enumerate(admitted_over) for b in admitted_over[i + 1 :]]
    rng.shuffle(pairs)
    for a, b in pairs:
        if lr_added < 2:
            rel_lr = compute_spatial_relation(a, b, "horizontal")
            if rel_lr in ("left", "right"):
                sample_id = det_id("rel_lr", seed, f"{overview_high.view_id}:{a.object_id}:{b.object_id}")
                out.append(
                    BenchmarkSample(
                        sample_id=sample_id,
                        task_type=TaskType.SPATIAL_RELATION,
                        scene_id=sid,
                        lod_tier=LodTier.HIGH,
                        view_ids=[overview_high.view_id],
                        prompt=PromptPayload(
                            sample_id=sample_id,
                            task_type=TaskType.SPATIAL_RELATION,
                            instruction=(
                                f"From the camera's viewpoint, is the '{a.neutral_label}' to the left or right "
                                f"of the '{b.neutral_label}'? Return JSON: "
                                '{"answer": "left" | "right"}.'
                            ),
                            instruction_zh=(
                                f"从当前相机视角看，「{a.neutral_label_zh}」在「{b.neutral_label_zh}」的左侧还是右侧？"
                                '返回 JSON：{"answer": "left" | "right"}。'
                            ),
                            image_files=[overview_high.image_filename],
                            choices=["left", "right"],
                            expected_json_schema={"answer": "left|right"},
                        ),
                        ground_truth={
                            "axis": "horizontal",
                            "answer": rel_lr,
                            "subject_id": a.object_id,
                            "reference_id": b.object_id,
                            "subject_bbox_norm": a.bbox_norm.model_dump() if a.bbox_norm else None,
                            "reference_bbox_norm": b.bbox_norm.model_dump() if b.bbox_norm else None,
                            "delta_camera_x_m": round(a.camera_x_m - b.camera_x_m, 3),
                        },
                    )
                )
                lr_added += 1
                continue
        if fb_added < 2:
            rel_fb = compute_spatial_relation(a, b, "depth")
            if rel_fb in ("in_front_of", "behind"):
                sample_id = det_id("rel_fb", seed, f"{overview_high.view_id}:{a.object_id}:{b.object_id}")
                out.append(
                    BenchmarkSample(
                        sample_id=sample_id,
                        task_type=TaskType.SPATIAL_RELATION,
                        scene_id=sid,
                        lod_tier=LodTier.HIGH,
                        view_ids=[overview_high.view_id],
                        prompt=PromptPayload(
                            sample_id=sample_id,
                            task_type=TaskType.SPATIAL_RELATION,
                            instruction=(
                                f"From the camera's viewpoint, is the '{a.neutral_label}' in_front_of (closer to camera) "
                                f"or behind (farther from camera) the '{b.neutral_label}'? Return JSON: "
                                '{"answer": "in_front_of" | "behind"}.'
                            ),
                            instruction_zh=(
                                f"从当前相机视角看，「{a.neutral_label_zh}」在「{b.neutral_label_zh}」的前方（更近）还是后方（更远）？"
                                '返回 JSON：{"answer": "in_front_of" | "behind"}。'
                            ),
                            image_files=[overview_high.image_filename],
                            choices=["in_front_of", "behind"],
                            expected_json_schema={"answer": "in_front_of|behind"},
                        ),
                        ground_truth={
                            "axis": "depth",
                            "answer": rel_fb,
                            "subject_id": a.object_id,
                            "reference_id": b.object_id,
                            "subject_bbox_norm": a.bbox_norm.model_dump() if a.bbox_norm else None,
                            "reference_bbox_norm": b.bbox_norm.model_dump() if b.bbox_norm else None,
                            "delta_depth_m": round(a.depth_m - b.depth_m, 3),
                        },
                    )
                )
                fb_added += 1
    return out


def build_multiview_samples(
    sid: str,
    overview_high: CapturedView,
    angle_left: CapturedView,
    angle_right: CapturedView,
    admitted_over: list[ObjectVisibility],
    admitted_left: dict[str, ObjectVisibility],
    admitted_right: dict[str, ObjectVisibility],
    wp_nodes: list[NavigationNode],
    views_by_id: dict[str, CapturedView],
    *,
    seed: int,
    rng: random.Random,
) -> list[BenchmarkSample]:
    """Task 3: Multi-View Object Consistency (positive stereo + negative out-of-frustum)."""
    out: list[BenchmarkSample] = []
    shared_ids = sorted(set(admitted_left.keys()) & set(admitted_right.keys()))
    rng.shuffle(shared_ids)
    for oid in shared_ids[:2]:
        oa = admitted_left[oid]
        ob = admitted_right[oid]
        assert oa.bbox_norm and ob.bbox_norm and ob.visible_center_norm
        sample_id = det_id("mv_pos", seed, f"{angle_left.view_id}:{angle_right.view_id}:{oid}")
        out.append(
            BenchmarkSample(
                sample_id=sample_id,
                task_type=TaskType.MULTIVIEW_CONSISTENCY,
                scene_id=sid,
                lod_tier=LodTier.HIGH,
                view_ids=[angle_left.view_id, angle_right.view_id],
                prompt=PromptPayload(
                    sample_id=sample_id,
                    task_type=TaskType.MULTIVIEW_CONSISTENCY,
                    instruction=(
                        f"Image 1 and Image 2 show the same 3D space from two camera angles. "
                        f"The '{oa.neutral_label}' appears in Image 1 around {oa.bbox_norm.as_list()}. "
                        "Is the SAME object clearly visible in Image 2? If yes, provide a click point (x, y) inside it in Image 2. "
                        'Return JSON: {"present": true|false, "x": float, "y": float}.'
                    ),
                    instruction_zh=(
                        f"图 1 和图 2 是同一三维场景的两个不同机位视角。「{oa.neutral_label_zh}」在图 1 区域 "
                        f"{oa.bbox_norm.as_list()} 出现。判断同一物体在图 2 中是否依然清晰可见；若可见，返回图 2 中该物体的归一化点击坐标 "
                        '{"present": true|false, "x": float, "y": float}。'
                    ),
                    image_files=[angle_left.image_filename, angle_right.image_filename],
                    choices=["true", "false"],
                    expected_json_schema={"present": "bool", "x": "float", "y": "float"},
                ),
                ground_truth={
                    "present": True,
                    "object_id": oid,
                    "neutral_label": oa.neutral_label,
                    "neutral_label_zh": oa.neutral_label_zh,
                    "view_a_bbox_norm": oa.bbox_norm.model_dump(),
                    "view_b_bbox_norm": ob.bbox_norm.model_dump(),
                    "view_b_center_norm": ob.visible_center_norm.model_dump(),
                    "view_b_quadrant": quadrant_label(ob.visible_center_norm.x, ob.visible_center_norm.y),
                },
            )
        )

    if wp_nodes and admitted_over:
        wp_turned = views_by_id.get(wp_nodes[-1].view_ids_by_heading.get("-1", ""))
        if wp_turned is not None:
            wp_vis_map = {o.object_id: o for o in wp_turned.objects}
            for oa in admitted_over:
                ob = wp_vis_map.get(oa.object_id)
                if ob is not None and not ob.in_frustum and oa.bbox_norm:
                    sample_id = det_id("mv_neg", seed, f"{overview_high.view_id}:{wp_turned.view_id}:{oa.object_id}")
                    out.append(
                        BenchmarkSample(
                            sample_id=sample_id,
                            task_type=TaskType.MULTIVIEW_CONSISTENCY,
                            scene_id=sid,
                            lod_tier=LodTier.HIGH,
                            view_ids=[overview_high.view_id, wp_turned.view_id],
                            prompt=PromptPayload(
                                sample_id=sample_id,
                                task_type=TaskType.MULTIVIEW_CONSISTENCY,
                                instruction=(
                                    f"Image 1 and Image 2 show two viewpoints of the same 3D space. "
                                    f"The '{oa.neutral_label}' appears in Image 1 around {oa.bbox_norm.as_list()}. "
                                    "Is this same object visible in Image 2? "
                                    'Return JSON: {"present": true|false}.'
                                ),
                                instruction_zh=(
                                    f"图 1 和图 2 是同一三维场景的两个视角。「{oa.neutral_label_zh}」在图 1 区域 "
                                    f"{oa.bbox_norm.as_list()} 出现。判断同一物体在图 2 中是否可见？"
                                    '返回 JSON：{"present": true|false}。'
                                ),
                                image_files=[overview_high.image_filename, wp_turned.image_filename],
                                choices=["true", "false"],
                                expected_json_schema={"present": "bool"},
                            ),
                            ground_truth={
                                "present": False,
                                "object_id": oa.object_id,
                                "neutral_label": oa.neutral_label,
                                "neutral_label_zh": oa.neutral_label_zh,
                                "view_a_bbox_norm": oa.bbox_norm.model_dump(),
                                "view_b_visible_ratio": ob.visible_ratio,
                            },
                        )
                    )
                    break
    return out


def build_nav_next_step_samples(
    sid: str,
    wp_nodes: list[NavigationNode],
    views_by_id: dict[str, CapturedView],
    *,
    seed: int,
) -> list[BenchmarkSample]:
    """Task 4: Navigation Next-Step Decision across waypoint heading buckets."""
    out: list[BenchmarkSample] = []
    goal_desc_en = "the store pickup / inspection target area"
    goal_desc_zh = "门店取餐或核验目标点"
    for node in wp_nodes[:3]:
        for hb, opt_act in ((-1, "turn_right"), (0, "move_forward"), (1, "turn_left")):
            if node.step_index == len(wp_nodes) - 1 and hb == 0:
                opt_act = "stop"
            vid = node.view_ids_by_heading[str(hb)]
            cv = views_by_id[vid]
            sample_id = det_id("nav1", seed, f"{vid}:{opt_act}")
            heading_hint_en = (
                "The route corridor lies straight ahead."
                if hb == 0 and opt_act == "move_forward"
                else (
                    "You have arrived directly in front of the destination counter."
                    if opt_act == "stop"
                    else (
                        "Your view is angled left of the corridor."
                        if hb == -1
                        else "Your view is angled right of the corridor."
                    )
                )
            )
            heading_hint_zh = (
                "目标路线正前方通道畅通。"
                if hb == 0 and opt_act == "move_forward"
                else (
                    "当前已正对目标取餐或核验区域。"
                    if opt_act == "stop"
                    else (
                        "当前视野偏离通道左侧。"
                        if hb == -1
                        else "当前视野偏离通道右侧。"
                    )
                )
            )
            out.append(
                BenchmarkSample(
                    sample_id=sample_id,
                    task_type=TaskType.NAVIGATION_NEXT_STEP,
                    scene_id=sid,
                    lod_tier=LodTier.HIGH,
                    view_ids=[vid],
                    prompt=PromptPayload(
                        sample_id=sample_id,
                        task_type=TaskType.NAVIGATION_NEXT_STEP,
                        instruction=(
                            f"You are navigating step-by-step toward {goal_desc_en}. "
                            f"Visual observation cue: {heading_hint_en} "
                            "Choose the single best next action from: move_forward, turn_left, turn_right, stop. "
                            'Return JSON: {"action": "move_forward" | "turn_left" | "turn_right" | "stop"}.'
                        ),
                        instruction_zh=(
                            f"你正在沿路线前往{goal_desc_zh}。视野线索：{heading_hint_zh}"
                            "从 move_forward、turn_left、turn_right、stop 中选择最佳下一步动作，"
                            '返回 JSON：{"action": "..."}。'
                        ),
                        image_files=[cv.image_filename],
                        choices=["move_forward", "turn_left", "turn_right", "stop"],
                        expected_json_schema={"action": "move_forward|turn_left|turn_right|stop"},
                    ),
                    ground_truth={
                        "action": opt_act,
                        "waypoint_index": node.step_index,
                        "heading_bucket": hb,
                    },
                )
            )
    return out


def build_click_grounding_samples(
    sid: str,
    overview_high: CapturedView,
    closeup_high: CapturedView,
    admitted_over: list[ObjectVisibility],
    admitted_close: list[ObjectVisibility],
    *,
    seed: int,
    rng: random.Random,
) -> list[BenchmarkSample]:
    """Task 5: Target Click Coordinate Grounding (GUI-style click prediction)."""
    out: list[BenchmarkSample] = []
    click_pool = admitted_close if len(admitted_close) >= 2 else admitted_over
    click_view = closeup_high if len(admitted_close) >= 2 else overview_high
    candidates = list(click_pool)
    rng.shuffle(candidates)
    for obj in candidates[:3]:
        assert obj.bbox_norm and obj.visible_center_norm
        sample_id = det_id("clk", seed, f"{click_view.view_id}:{obj.object_id}")
        out.append(
            BenchmarkSample(
                sample_id=sample_id,
                task_type=TaskType.CLICK_GROUNDING,
                scene_id=sid,
                lod_tier=LodTier.HIGH,
                view_ids=[click_view.view_id],
                prompt=PromptPayload(
                    sample_id=sample_id,
                    task_type=TaskType.CLICK_GROUNDING,
                    instruction=(
                        f"Predict a single normalized screen click coordinate (x, y) inside the '{obj.neutral_label}' "
                        '(x and y in [0, 1], top-left origin). Return JSON: {"x": float, "y": float}.'
                    ),
                    instruction_zh=(
                        f"请预测位于「{obj.neutral_label_zh}」可见区域内的归一化点击坐标 (x, y)"
                        '（范围 0 到 1，左上角为原点），返回 JSON：{"x": float, "y": float}。'
                    ),
                    image_files=[click_view.image_filename],
                    expected_json_schema={"x": "float", "y": "float"},
                ),
                ground_truth={
                    "object_id": obj.object_id,
                    "neutral_label": obj.neutral_label,
                    "neutral_label_zh": obj.neutral_label_zh,
                    "bbox_norm": obj.bbox_norm.model_dump(),
                    "center_norm": obj.visible_center_norm.model_dump(),
                    "visible_ratio": obj.visible_ratio,
                },
            )
        )
    return out


def build_repeated_action_samples(
    sid: str,
    wp_nodes: list[NavigationNode],
    views_by_id: dict[str, CapturedView],
    existing_count: int,
    *,
    seed: int,
) -> list[BenchmarkSample]:
    """Task 7: Repeated Action Detection (diagnostic trace inspection)."""
    if not wp_nodes:
        return []
    out: list[BenchmarkSample] = []
    v_mid = views_by_id[wp_nodes[min(1, len(wp_nodes) - 1)].view_ids_by_heading["0"]]
    v_left = views_by_id[wp_nodes[0].view_ids_by_heading["-1"]]
    loop_scenarios = [
        (
            "oscillation_ab_ab",
            "move_forward",
            [
                {"step": 1, "action": "turn_left", "distance_to_goal_m": 6.4},
                {"step": 2, "action": "turn_right", "distance_to_goal_m": 6.4},
                {"step": 3, "action": "turn_left", "distance_to_goal_m": 6.4},
                {"step": 4, "action": "turn_right", "distance_to_goal_m": 6.4},
            ],
            v_mid,
        ),
        (
            "exact_repeat",
            "turn_right",
            [
                {"step": 1, "action": "move_forward", "distance_to_goal_m": 8.2, "note": "blocked"},
                {"step": 2, "action": "move_forward", "distance_to_goal_m": 8.2, "note": "blocked"},
                {"step": 3, "action": "move_forward", "distance_to_goal_m": 8.2, "note": "blocked"},
            ],
            v_left,
        ),
        (
            "none",
            "move_forward",
            [
                {"step": 1, "action": "turn_right", "distance_to_goal_m": 8.2},
                {"step": 2, "action": "move_forward", "distance_to_goal_m": 5.1},
                {"step": 3, "action": "move_forward", "distance_to_goal_m": 2.4},
            ],
            v_mid,
        ),
    ]
    chosen_idx = [existing_count % 3, (existing_count + 1) % 3]
    for s_idx in chosen_idx:
        loop_type, rec_act, trace_hist, ref_view = loop_scenarios[s_idx]
        sample_id = det_id("rep", seed, f"{sid}:{loop_type}:{s_idx}")
        out.append(
            BenchmarkSample(
                sample_id=sample_id,
                task_type=TaskType.REPEATED_ACTION_DETECTION,
                scene_id=sid,
                lod_tier=LodTier.HIGH,
                view_ids=[ref_view.view_id],
                prompt=PromptPayload(
                    sample_id=sample_id,
                    task_type=TaskType.REPEATED_ACTION_DETECTION,
                    instruction=(
                        "Inspect the agent's current view and recent action history trace: "
                        f"{json.dumps(trace_hist, ensure_ascii=False)}. "
                        "Classify whether the agent is stuck in a loop (`none`, `exact_repeat`, or `oscillation_ab_ab`) "
                        "and recommend the best recovery action (`move_forward`, `turn_left`, `turn_right`, or `stop`). "
                        'Return JSON: {"loop_type": "...", "recommended_action": "..."}.'
                    ),
                    instruction_zh=(
                        f"结合当前画面与 Agent 最近动作轨迹：{json.dumps(trace_hist, ensure_ascii=False)}。"
                        "判断是否存在重复死循环（none / exact_repeat / oscillation_ab_ab）并给出脱困动作，"
                        '返回 JSON：{"loop_type": "...", "recommended_action": "..."}。'
                    ),
                    image_files=[ref_view.image_filename],
                    choices=["none", "exact_repeat", "oscillation_ab_ab"],
                    history_trace=trace_hist,
                    expected_json_schema={
                        "loop_type": "none|exact_repeat|oscillation_ab_ab",
                        "recommended_action": "move_forward|turn_left|turn_right|stop",
                    },
                ),
                ground_truth={
                    "loop_type": loop_type,
                    "recommended_action": rec_act,
                    "history_trace": trace_hist,
                },
            )
        )
    return out


def build_lod_robustness_samples(
    sid: str,
    over_by_lod: dict[LodTier, CapturedView],
    close_by_lod: dict[LodTier, CapturedView],
    *,
    seed: int,
) -> list[BenchmarkSample]:
    """Task 8: Paired HIGH / MID / LOW captures of identical viewpoints & targets."""
    out: list[BenchmarkSample] = []
    overview_high, overview_mid, overview_low = over_by_lod[LodTier.HIGH], over_by_lod[LodTier.MID], over_by_lod[LodTier.LOW]
    closeup_high, closeup_mid, closeup_low = close_by_lod[LodTier.HIGH], close_by_lod[LodTier.MID], close_by_lod[LodTier.LOW]

    over_vis_ids = [
        o.object_id
        for o in overview_high.objects
        if o.admitted_as_target
        and o.bbox_norm
        and any(x.object_id == o.object_id and x.admitted_as_target for x in overview_mid.objects)
        and any(x.object_id == o.object_id and x.admitted_as_target for x in overview_low.objects)
    ]
    if over_vis_ids:
        target_oid = over_vis_ids[0]
        pair_group = det_id("lodgrp_loc", seed, f"{sid}:{target_oid}")
        for tier in (LodTier.HIGH, LodTier.MID, LodTier.LOW):
            v = over_by_lod[tier]
            obj = next(x for x in v.objects if x.object_id == target_oid)
            assert obj.bbox_norm
            sample_id = det_id("lod_loc", seed, f"{v.view_id}:{target_oid}")
            out.append(
                BenchmarkSample(
                    sample_id=sample_id,
                    task_type=TaskType.LOD_ROBUSTNESS,
                    scene_id=sid,
                    lod_tier=tier,
                    view_ids=[v.view_id],
                    prompt=PromptPayload(
                        sample_id=sample_id,
                        task_type=TaskType.LOD_ROBUSTNESS,
                        instruction=(
                            f"Locate the '{obj.neutral_label}' in the image. "
                            "Return JSON with normalized 2D bounding box [x1, y1, x2, y2] in [0, 1]: "
                            '{"bbox": [x1, y1, x2, y2]}.'
                        ),
                        instruction_zh=(
                            f"在画面中定位「{obj.neutral_label_zh}」，返回归一化二维包围框 "
                            '{"bbox": [x1, y1, x2, y2]}（取值范围 0 到 1）。'
                        ),
                        image_files=[v.image_filename],
                        expected_json_schema={"bbox": ["float", "float", "float", "float"]},
                    ),
                    ground_truth={
                        "sub_task": "object_localization",
                        "pair_group": pair_group,
                        "object_id": obj.object_id,
                        "neutral_label": obj.neutral_label,
                        "neutral_label_zh": obj.neutral_label_zh,
                        "bbox_norm": obj.bbox_norm.model_dump(),
                        "visible_ratio": obj.visible_ratio,
                    },
                    metadata={"pair_group": pair_group, "triangles": v.triangles, "payload_bytes": v.payload_bytes},
                )
            )

    close_vis_ids = [
        o.object_id
        for o in closeup_high.objects
        if o.admitted_as_target
        and o.bbox_norm
        and o.visible_center_norm
        and any(x.object_id == o.object_id and x.admitted_as_target for x in closeup_mid.objects)
        and any(x.object_id == o.object_id and x.admitted_as_target for x in closeup_low.objects)
    ]
    if close_vis_ids:
        target_oid = close_vis_ids[min(1, len(close_vis_ids) - 1)]
        pair_group = det_id("lodgrp_clk", seed, f"{sid}:{target_oid}")
        for tier in (LodTier.HIGH, LodTier.MID, LodTier.LOW):
            v = close_by_lod[tier]
            obj = next(x for x in v.objects if x.object_id == target_oid)
            assert obj.bbox_norm and obj.visible_center_norm
            sample_id = det_id("lod_clk", seed, f"{v.view_id}:{target_oid}")
            out.append(
                BenchmarkSample(
                    sample_id=sample_id,
                    task_type=TaskType.LOD_ROBUSTNESS,
                    scene_id=sid,
                    lod_tier=tier,
                    view_ids=[v.view_id],
                    prompt=PromptPayload(
                        sample_id=sample_id,
                        task_type=TaskType.LOD_ROBUSTNESS,
                        instruction=(
                            f"Predict a single normalized screen click coordinate (x, y) inside the '{obj.neutral_label}' "
                            '(x and y in [0, 1], top-left origin). Return JSON: {"x": float, "y": float}.'
                        ),
                        instruction_zh=(
                            f"请预测位于「{obj.neutral_label_zh}」可见区域内的归一化点击坐标 (x, y)"
                            '（范围 0 到 1，左上角为原点），返回 JSON：{"x": float, "y": float}。'
                        ),
                        image_files=[v.image_filename],
                        expected_json_schema={"x": "float", "y": "float"},
                    ),
                    ground_truth={
                        "sub_task": "click_grounding",
                        "pair_group": pair_group,
                        "object_id": obj.object_id,
                        "neutral_label": obj.neutral_label,
                        "neutral_label_zh": obj.neutral_label_zh,
                        "bbox_norm": obj.bbox_norm.model_dump(),
                        "center_norm": obj.visible_center_norm.model_dump(),
                        "visible_ratio": obj.visible_ratio,
                    },
                    metadata={"pair_group": pair_group, "triangles": v.triangles, "payload_bytes": v.payload_bytes},
                )
            )
    return out


def build_navigation_episodes(
    manifests: list[dict[str, Any]],
    nav_nodes_by_scene: dict[str, list[NavigationNode]],
    *,
    seed: int,
) -> list[NavigationEpisodeSpec]:
    """Task 6: Closed-Loop Multi-Step Navigation Episodes (2 episodes per scene)."""
    episodes: list[NavigationEpisodeSpec] = []
    for m in manifests:
        sid = m["scene_id"]
        nodes = nav_nodes_by_scene.get(sid, [])
        if len(nodes) < 2:
            continue
        goal_idx = len(nodes) - 1
        opt_dist = sum(euclidean_xz(nodes[i].position, nodes[i + 1].position) for i in range(goal_idx))
        for start_hb in (-1, 1):
            ep_id = det_id("ep", seed, f"{sid}:h{start_hb:+d}")
            opt_path = round(opt_dist + (0.15 if start_hb != 0 else 0.0), 3)
            opt_steps = goal_idx + (1 if start_hb != 0 else 0) + 1
            episodes.append(
                NavigationEpisodeSpec(
                    episode_id=ep_id,
                    scene_id=sid,
                    lod_tier=LodTier.HIGH,
                    goal_description="Navigate from the entrance along the store corridor to the pickup/inspection window and stop.",
                    goal_description_zh="从门店入口沿通道导航至取餐/核验窗口并停下。",
                    start_node_index=0,
                    start_heading_bucket=start_hb,
                    goal_node_index=goal_idx,
                    optimal_path_m=max(0.5, opt_path),
                    optimal_steps=opt_steps,
                    max_steps=max(8, opt_steps + 5),
                    nodes=nodes,
                )
            )
    return episodes
