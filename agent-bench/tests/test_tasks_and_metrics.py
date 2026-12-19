"""Unit tests for all 8 task scorers, closed-loop navigation env, loop detection, and all 10 metrics."""

from __future__ import annotations

import pytest

from spatialforge_bench.env import StoreNavigationEnv
from spatialforge_bench.metrics import compute_metrics_summary
from spatialforge_bench.schemas import (
    BenchmarkSample,
    CameraPose,
    LodTier,
    ModelResponse,
    NavigationEpisodeSpec,
    NavigationNode,
    PromptPayload,
    TaskType,
    Vec3,
)
from spatialforge_bench.tasks import parse_model_json, score_sample


def _make_ep_env() -> StoreNavigationEnv:
    nodes = [
        NavigationNode(
            node_id="n0",
            step_index=0,
            position=Vec3(x=0.0, y=0.0, z=4.0),
            look_at=Vec3(x=0.0, y=1.2, z=2.0),
            heading_deg=0.0,
            neutral_landmark="start",
            neutral_landmark_zh="起点",
            distance_from_start_m=0.0,
            view_ids_by_heading={"-1": "v0_l", "0": "v0_f", "1": "v0_r"},
        ),
        NavigationNode(
            node_id="n1",
            step_index=1,
            position=Vec3(x=0.0, y=0.0, z=2.0),
            look_at=Vec3(x=0.0, y=1.2, z=0.0),
            heading_deg=0.0,
            neutral_landmark="mid",
            neutral_landmark_zh="中点",
            distance_from_start_m=2.0,
            view_ids_by_heading={"-1": "v1_l", "0": "v1_f", "1": "v1_r"},
        ),
        NavigationNode(
            node_id="n2",
            step_index=2,
            position=Vec3(x=0.0, y=0.0, z=0.0),
            look_at=Vec3(x=0.0, y=1.2, z=-1.0),
            heading_deg=0.0,
            neutral_landmark="goal",
            neutral_landmark_zh="终点",
            distance_from_start_m=4.0,
            view_ids_by_heading={"-1": "v2_l", "0": "v2_f", "1": "v2_r"},
        ),
    ]
    views = {}
    for n in nodes:
        for vid in n.view_ids_by_heading.values():
            views[vid] = (
                "obs_0123456789ab.png",
                CameraPose(
                    view_id=vid,
                    scene_id="test_scene",
                    lod_tier=LodTier.HIGH,
                    position=n.position,
                    look_at=n.look_at,
                ),
            )
    spec = NavigationEpisodeSpec(
        episode_id="ep_test",
        scene_id="test_scene",
        lod_tier=LodTier.HIGH,
        goal_description="Reach goal",
        goal_description_zh="到达终点",
        start_node_index=0,
        start_heading_bucket=-1,
        goal_node_index=2,
        optimal_path_m=4.15,
        optimal_steps=4,
        max_steps=8,
        nodes=nodes,
    )
    return StoreNavigationEnv(spec, views)


def test_navigation_env_optimal_spl_and_loop_detection() -> None:
    # Optimal trajectory: turn_right -> move_forward -> move_forward -> stop => SPL == 1.0, 0 repeated actions
    env_opt = _make_ep_env()
    for act in ("turn_right", "move_forward", "move_forward", "stop"):
        env_opt.step(act)
    res_opt = env_opt.to_result()
    assert res_opt.success
    assert res_opt.spl == pytest.approx(1.0, abs=1e-3)
    assert res_opt.repeated_action_count == 0
    assert res_opt.steps == 4

    # Oscillating trajectory: turn_right -> turn_left -> turn_right -> move_forward -> move_forward -> stop
    env_loop = _make_ep_env()
    for act in ("turn_right", "turn_left", "turn_right", "move_forward", "move_forward", "stop"):
        env_loop.step(act)
    res_loop = env_loop.to_result()
    assert res_loop.success
    assert res_loop.repeated_action_count >= 2
    assert res_loop.spl < 1.0


def test_parse_model_json_handles_fenced_and_raw_output() -> None:
    assert parse_model_json('```json\n{"action": "turn_left"}\n```') == {"action": "turn_left"}
    assert parse_model_json('Result: {"x": 0.42, "y": 0.58}') == {"x": 0.42, "y": 0.58}
    assert parse_model_json("not json") == {}


def test_all_static_task_scorers_and_ten_metrics_aggregation() -> None:
    samples_and_resps = [
        (
            BenchmarkSample(
                sample_id="s_loc",
                task_type=TaskType.OBJECT_LOCALIZATION,
                scene_id="s0",
                lod_tier=LodTier.HIGH,
                view_ids=["v0"],
                prompt=PromptPayload(
                    sample_id="s_loc",
                    task_type=TaskType.OBJECT_LOCALIZATION,
                    instruction="Locate",
                    instruction_zh="定位",
                    image_files=["obs_111111111111.png"],
                ),
                ground_truth={"bbox_norm": {"x1": 0.2, "y1": 0.2, "x2": 0.6, "y2": 0.6}},
            ),
            ModelResponse(raw_text='{"bbox": [200, 200, 600, 600]}', ttft_ms=120.0, latency_ms=280.0, prompt_tokens=300, completion_tokens=20, total_tokens=320, estimated_cost_usd=0.001),
        ),
        (
            BenchmarkSample(
                sample_id="s_clk",
                task_type=TaskType.CLICK_GROUNDING,
                scene_id="s0",
                lod_tier=LodTier.HIGH,
                view_ids=["v0"],
                prompt=PromptPayload(
                    sample_id="s_clk",
                    task_type=TaskType.CLICK_GROUNDING,
                    instruction="Click",
                    instruction_zh="点击",
                    image_files=["obs_111111111111.png"],
                ),
                ground_truth={
                    "bbox_norm": {"x1": 0.2, "y1": 0.2, "x2": 0.6, "y2": 0.6},
                    "center_norm": {"x": 0.4, "y": 0.4},
                },
            ),
            ModelResponse(raw_text='{"x": 0.45, "y": 0.45}', ttft_ms=90.0, latency_ms=210.0, prompt_tokens=250, completion_tokens=15, total_tokens=265, estimated_cost_usd=0.0008),
        ),
        (
            BenchmarkSample(
                sample_id="s_rel",
                task_type=TaskType.SPATIAL_RELATION,
                scene_id="s0",
                lod_tier=LodTier.HIGH,
                view_ids=["v0"],
                prompt=PromptPayload(
                    sample_id="s_rel",
                    task_type=TaskType.SPATIAL_RELATION,
                    instruction="Left or right",
                    instruction_zh="左右",
                    image_files=["obs_111111111111.png"],
                    choices=["left", "right"],
                ),
                ground_truth={"axis": "horizontal", "answer": "left"},
            ),
            ModelResponse(raw_text='{"answer": "left"}', ttft_ms=80.0, latency_ms=150.0, prompt_tokens=200, completion_tokens=10, total_tokens=210),
        ),
        (
            BenchmarkSample(
                sample_id="s_mv_neg",
                task_type=TaskType.MULTIVIEW_CONSISTENCY,
                scene_id="s0",
                lod_tier=LodTier.HIGH,
                view_ids=["v0", "v1"],
                prompt=PromptPayload(
                    sample_id="s_mv_neg",
                    task_type=TaskType.MULTIVIEW_CONSISTENCY,
                    instruction="Visible?",
                    instruction_zh="可见?",
                    image_files=["obs_111111111111.png", "obs_222222222222.png"],
                ),
                ground_truth={"present": False},
            ),
            ModelResponse(raw_text='{"present": false}', ttft_ms=110.0, latency_ms=240.0, prompt_tokens=400, completion_tokens=10, total_tokens=410),
        ),
        (
            BenchmarkSample(
                sample_id="s_rep",
                task_type=TaskType.REPEATED_ACTION_DETECTION,
                scene_id="s0",
                lod_tier=LodTier.HIGH,
                view_ids=["v0"],
                prompt=PromptPayload(
                    sample_id="s_rep",
                    task_type=TaskType.REPEATED_ACTION_DETECTION,
                    instruction="Detect loop",
                    instruction_zh="循环检测",
                    image_files=["obs_111111111111.png"],
                ),
                ground_truth={"loop_type": "oscillation_ab_ab", "recommended_action": "move_forward"},
            ),
            ModelResponse(raw_text='{"loop_type": "oscillation_ab_ab", "recommended_action": "move_forward"}', ttft_ms=100.0, latency_ms=200.0, prompt_tokens=280, completion_tokens=18, total_tokens=298),
        ),
        # Paired LOD Robustness: HIGH passes, LOW misses -> delta = -1.0
        (
            BenchmarkSample(
                sample_id="s_lod_h",
                task_type=TaskType.LOD_ROBUSTNESS,
                scene_id="s0",
                lod_tier=LodTier.HIGH,
                view_ids=["v0"],
                prompt=PromptPayload(
                    sample_id="s_lod_h",
                    task_type=TaskType.LOD_ROBUSTNESS,
                    instruction="Click",
                    instruction_zh="点击",
                    image_files=["obs_111111111111.png"],
                ),
                ground_truth={"sub_task": "click_grounding", "bbox_norm": {"x1": 0.2, "y1": 0.2, "x2": 0.6, "y2": 0.6}, "center_norm": {"x": 0.4, "y": 0.4}},
            ),
            ModelResponse(raw_text='{"x": 0.4, "y": 0.4}', latency_ms=100.0, total_tokens=100),
        ),
        (
            BenchmarkSample(
                sample_id="s_lod_l",
                task_type=TaskType.LOD_ROBUSTNESS,
                scene_id="s0",
                lod_tier=LodTier.LOW,
                view_ids=["v0"],
                prompt=PromptPayload(
                    sample_id="s_lod_l",
                    task_type=TaskType.LOD_ROBUSTNESS,
                    instruction="Click",
                    instruction_zh="点击",
                    image_files=["obs_333333333333.png"],
                ),
                ground_truth={"sub_task": "click_grounding", "bbox_norm": {"x1": 0.2, "y1": 0.2, "x2": 0.6, "y2": 0.6}, "center_norm": {"x": 0.4, "y": 0.4}},
            ),
            ModelResponse(raw_text='{"x": 0.95, "y": 0.95}', latency_ms=100.0, total_tokens=100),
        ),
    ]

    results = [score_sample(s, r) for s, r in samples_and_resps]
    env = _make_ep_env()
    for act in ("turn_right", "move_forward", "move_forward", "stop"):
        env.step(act, latency_ms=50.0, tokens=120)

    summary = compute_metrics_summary(results, [env.to_result()], is_simulated=False)
    assert summary.overall_accuracy == 1.0
    assert summary.grounding_mean_iou == pytest.approx(1.0)
    assert summary.click_success_rate == pytest.approx(2.0 / 3.0, abs=1e-3)
    assert summary.navigation_success_rate == 1.0
    assert summary.spl == pytest.approx(1.0, abs=1e-3)
    assert summary.average_steps_all == 4.0
    assert summary.repeated_action_rate == 0.0
    assert summary.ttft_stats.mean_ms == pytest.approx(100.0)
    assert summary.total_tokens == (320 + 265 + 210 + 410 + 298 + 100 + 100 + 4 * 120)
    assert summary.lod_robustness["delta_low_minus_high_pass_rate"] == -1.0
