"""Interactive closed-loop 3D Store Navigation Environment with exact path length, SPL, and loop detection."""

from __future__ import annotations

import math
from typing import Any

from .schemas import (
    CameraPose,
    EvalActionMode,
    NavigationEpisodeResult,
    NavigationEpisodeSpec,
    NavigationStepTrace,
    Vec3,
)

VALID_ACTIONS = ("move_forward", "turn_left", "turn_right", "stop")
MCP_SCHEMA_TOKENS_PER_EPISODE = 420
MCP_TOOL_RESPONSE_TOKENS = 68
INVERSE_ACTION = {
    "turn_left": "turn_right",
    "turn_right": "turn_left",
}


def euclidean_xz(a: Vec3, b: Vec3) -> float:
    return math.hypot(a.x - b.x, a.z - b.z)


class StoreNavigationEnv:
    """Deterministic closed-loop discrete 3D navigation graph derived from SpatialForge waypoints.

    State is (node_index, heading_bucket in {-1, 0, +1}), where heading_bucket == 0 aligns
    with the forward route tangent. Every state maps to a real captured Three.js camera view.
    """

    def __init__(
        self,
        spec: NavigationEpisodeSpec,
        views_by_id: dict[str, tuple[str, CameraPose]],
        *,
        action_mode: EvalActionMode = EvalActionMode.VISION_ONLY,
    ) -> None:
        self.spec = spec
        self.views_by_id = views_by_id
        self.action_mode = action_mode
        self.node_index = spec.start_node_index
        self.heading_bucket = spec.start_heading_bucket
        self.step_count = 0
        self.path_length_m = 0.0
        self.done = False
        self.success = False
        self.termination_reason = "running"
        self.trace: list[NavigationStepTrace] = []
        self._visited_states: set[tuple[int, int]] = set()
        self._state_action_history: list[tuple[int, int, str]] = []
        self.reset()

    def reset(self) -> tuple[str, str, CameraPose]:
        self.node_index = self.spec.start_node_index
        self.heading_bucket = self.spec.start_heading_bucket
        self.step_count = 0
        self.path_length_m = 0.0
        self.done = False
        self.success = False
        self.termination_reason = "running"
        self.trace = []
        self._visited_states = {(self.node_index, self.heading_bucket)}
        self._state_action_history = []
        return self.current_observation()

    def current_view_id(self) -> str:
        node = self.spec.nodes[self.node_index]
        key = str(self.heading_bucket)
        if key in node.view_ids_by_heading:
            return node.view_ids_by_heading[key]
        return node.view_ids_by_heading.get("0", next(iter(node.view_ids_by_heading.values())))

    def current_observation(self) -> tuple[str, str, CameraPose]:
        vid = self.current_view_id()
        img_file, cam = self.views_by_id[vid]
        return vid, img_file, cam

    def distance_to_goal_m(self) -> float:
        cur = self.spec.nodes[self.node_index].position
        goal = self.spec.nodes[self.spec.goal_node_index].position
        return round(euclidean_xz(cur, goal), 3)

    def optimal_action(self) -> str:
        """Exact oracle next action from current (node_index, heading_bucket)."""
        if self.node_index == self.spec.goal_node_index:
            if self.heading_bucket == -1:
                return "turn_right"
            if self.heading_bucket == 1:
                return "turn_left"
            return "stop"
        if self.heading_bucket == -1:
            return "turn_right"
        if self.heading_bucket == 1:
            return "turn_left"
        return "move_forward"

    def _detect_loop(self, prev_state: tuple[int, int], action: str, next_state: tuple[int, int]) -> tuple[bool, str | None]:
        """Detect exact repeated (state, action), 2-step oscillation (A->B->A), or state revisit."""
        if self._state_action_history:
            p_node, p_head, p_act = self._state_action_history[-1]
            if (p_node, p_head) == prev_state and p_act == action:
                return True, "exact_state_action_repeat"
            if INVERSE_ACTION.get(action) == p_act and next_state == (p_node, p_head):
                return True, "two_step_oscillation"

        if len(self._state_action_history) >= 2:
            _, _, prev2_act = self._state_action_history[-2]
            _, _, prev1_act = self._state_action_history[-1]
            if action == prev2_act and INVERSE_ACTION.get(action) == prev1_act:
                return True, "alternating_loop_abab"

        if action != "stop" and next_state in self._visited_states:
            return True, "revisited_state_no_progress"
        return False, None

    def query_mcp_spatial_tool(
        self,
        tool_name: str,
        args: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], int]:
        """Anti-leakage SpatialForge MCP spatial query tool callable during Hybrid episodes.

        Returns structured relative heading guidance, remaining distance, and neutral landmark
        context (never exposes raw scene_id or dataset metadata) plus exact token overhead.
        """
        cur_node = self.spec.nodes[self.node_index]
        next_idx = min(self.spec.goal_node_index, self.node_index + 1)
        next_node = self.spec.nodes[next_idx]
        alignment = (
            "aligned_forward"
            if self.heading_bucket == 0
            else ("yaw_left_45deg_need_turn_right" if self.heading_bucket < 0 else "yaw_right_45deg_need_turn_left")
        )
        remaining_steps = max(0, self.spec.goal_node_index - self.node_index)
        if tool_name == "inspect_store_spatial":
            payload: dict[str, Any] = {
                "tool": "inspect_store_spatial",
                "current_landmark": cur_node.neutral_landmark,
                "next_landmark": next_node.neutral_landmark,
                "distance_to_goal_m": self.distance_to_goal_m(),
                "at_goal_node": self.node_index == self.spec.goal_node_index,
            }
            return payload, MCP_TOOL_RESPONSE_TOKENS - 12

        payload = {
            "tool": "plan_last100m_route",
            "alignment": alignment,
            "remaining_distance_m": self.distance_to_goal_m(),
            "remaining_waypoints": remaining_steps,
            "next_landmark": next_node.neutral_landmark,
            "recommended_action": self.optimal_action(),
        }
        return payload, MCP_TOOL_RESPONSE_TOKENS

    def step(
        self,
        action: str,
        raw_output: str = "",
        latency_ms: float = 0.0,
        tokens: int = 0,
        *,
        mcp_tool_called: str | None = None,
        mcp_tool_args: dict[str, Any] | None = None,
        mcp_tool_response_summary: str | None = None,
        mcp_context_tokens: int = 0,
    ) -> tuple[bool, NavigationStepTrace]:
        if self.done:
            raise RuntimeError("Cannot call step() on a finished episode.")

        norm_action = action.strip().lower()
        if norm_action not in VALID_ACTIONS:
            norm_action = "stop"

        prev_state = (self.node_index, self.heading_bucket)
        view_id, img_file, cam = self.current_observation()
        opt_act = self.optimal_action()

        next_node = self.node_index
        next_heading = self.heading_bucket
        step_dist = 0.0

        if norm_action == "turn_left":
            next_heading = max(-1, self.heading_bucket - 1)
            step_dist = 0.15  # small rotational maneuver cost
        elif norm_action == "turn_right":
            next_heading = min(1, self.heading_bucket + 1)
            step_dist = 0.15
        elif norm_action == "move_forward":
            if self.heading_bucket == 0 and self.node_index < self.spec.goal_node_index:
                p0 = self.spec.nodes[self.node_index].position
                p1 = self.spec.nodes[self.node_index + 1].position
                step_dist = euclidean_xz(p0, p1)
                next_node = self.node_index + 1
            else:
                # Off-axis or blocked bump — no forward progress, adds detour cost
                step_dist = 0.35
        elif norm_action == "stop":
            step_dist = 0.0

        next_state = (next_node, next_heading)
        is_rep, loop_reason = self._detect_loop(prev_state, norm_action, next_state)

        self.step_count += 1
        self.path_length_m += step_dist
        self.node_index = next_node
        self.heading_bucket = next_heading
        self._state_action_history.append((prev_state[0], prev_state[1], norm_action))
        self._visited_states.add(next_state)

        trace_item = NavigationStepTrace(
            step=self.step_count,
            node_index=prev_state[0],
            heading_bucket=prev_state[1],
            view_id=view_id,
            image_file=img_file,
            camera=cam,
            action=norm_action,
            optimal_action=opt_act,
            distance_to_goal_m=self.distance_to_goal_m(),
            step_distance_m=round(step_dist, 3),
            is_repeated_action=is_rep,
            loop_reason=loop_reason,
            mcp_tool_called=mcp_tool_called,
            mcp_tool_args=mcp_tool_args,
            mcp_tool_response_summary=mcp_tool_response_summary,
            mcp_context_tokens=mcp_context_tokens,
            raw_output=raw_output,
            latency_ms=round(latency_ms, 2),
            tokens=tokens + mcp_context_tokens,
        )
        self.trace.append(trace_item)

        if norm_action == "stop":
            self.done = True
            if self.node_index == self.spec.goal_node_index:
                self.success = True
                self.termination_reason = "goal_reached"
            else:
                self.success = False
                self.termination_reason = "premature_stop"
        elif self.step_count >= self.spec.max_steps:
            self.done = True
            self.success = False
            self.termination_reason = "max_steps_exceeded"

        return self.done, trace_item

    def to_result(self) -> NavigationEpisodeResult:
        repeated_count = sum(1 for t in self.trace if t.is_repeated_action)
        denom = max(1, len(self.trace))
        rep_rate = repeated_count / denom
        tool_calls = sum(1 for t in self.trace if t.mcp_tool_called)
        tool_resp_tokens = sum(t.mcp_context_tokens for t in self.trace)
        schema_tokens = MCP_SCHEMA_TOKENS_PER_EPISODE if self.action_mode == EvalActionMode.HYBRID_MCP else 0
        if self.success and self.spec.optimal_path_m > 0:
            spl = self.spec.optimal_path_m / max(self.path_length_m, self.spec.optimal_path_m)
        else:
            spl = 0.0
        return NavigationEpisodeResult(
            episode_id=self.spec.episode_id,
            scene_id=self.spec.scene_id,
            lod_tier=self.spec.lod_tier,
            goal_description=self.spec.goal_description,
            goal_description_zh=self.spec.goal_description_zh,
            action_mode=self.action_mode,
            success=self.success,
            spl=round(spl, 4),
            steps=len(self.trace),
            optimal_steps=self.spec.optimal_steps,
            path_length_m=round(self.path_length_m, 3),
            optimal_path_m=round(self.spec.optimal_path_m, 3),
            repeated_action_count=repeated_count,
            repeated_action_rate=round(rep_rate, 4),
            tool_calls_count=tool_calls,
            tool_context_tokens=schema_tokens + tool_resp_tokens,
            termination_reason=self.termination_reason,
            trace=list(self.trace),
        )
