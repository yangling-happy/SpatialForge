"""Pydantic v2 data contracts for SpatialForge Agent Bench."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class LodTier(str, Enum):
    HIGH = "high"
    MID = "mid"
    LOW = "low"


class TaskType(str, Enum):
    OBJECT_LOCALIZATION = "object_localization"
    SPATIAL_RELATION = "spatial_relation"
    MULTIVIEW_CONSISTENCY = "multiview_consistency"
    NAVIGATION_NEXT_STEP = "navigation_next_step"
    CLICK_GROUNDING = "click_grounding"
    MULTISTEP_NAVIGATION = "multistep_navigation"
    REPEATED_ACTION_DETECTION = "repeated_action_detection"
    LOD_ROBUSTNESS = "lod_robustness"


class ProviderKind(str, Enum):
    SIMULATED_OFFLINE = "simulated_offline"
    LOCAL_MODEL = "local_model"
    LIVE_API = "live_api"


class EvalActionMode(str, Enum):
    VISION_ONLY = "vision_only"
    HYBRID_MCP = "hybrid_mcp"


class Vec3(BaseModel):
    x: float
    y: float
    z: float


class BBox2D(BaseModel):
    """Normalized [0, 1] screen-space axis-aligned bounding box (top-left origin)."""

    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)
    x2: float = Field(ge=0.0, le=1.0)
    y2: float = Field(ge=0.0, le=1.0)

    def as_list(self) -> list[float]:
        return [round(self.x1, 4), round(self.y1, 4), round(self.x2, 4), round(self.y2, 4)]

    @property
    def width(self) -> float:
        return max(0.0, self.x2 - self.x1)

    @property
    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)

    @property
    def area(self) -> float:
        return self.width * self.height

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0)


class Point2D(BaseModel):
    """Normalized [0, 1] screen-space point (top-left origin)."""

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)


class CameraPose(BaseModel):
    view_id: str
    scene_id: str
    lod_tier: LodTier = LodTier.HIGH
    position: Vec3
    look_at: Vec3
    fov_deg: float = 42.0
    width: int = 640
    height: int = 400
    camera_role: str = "overview"
    waypoint_index: int | None = None
    heading_deg: float = 0.0


class ObjectVisibility(BaseModel):
    """Per-object visibility, occlusion, and 2D screen projection for a specific camera view."""

    object_id: str
    neutral_label: str
    neutral_label_zh: str
    category: str
    in_frustum: bool
    visible_ratio: float = Field(ge=0.0, le=1.0)
    occlusion_ratio: float = Field(ge=0.0, le=1.0)
    bbox_norm: BBox2D | None = None
    bbox_px: list[int] | None = None
    area_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    visible_center_norm: Point2D | None = None
    camera_x_m: float = 0.0
    camera_y_m: float = 0.0
    depth_m: float = 0.0
    admitted_as_target: bool = False
    rejection_reason: str | None = None


class CapturedView(BaseModel):
    view_id: str
    scene_id: str
    lod_tier: LodTier
    image_filename: str  # Opaque SHA-256 filename: obs_<12hex>.png
    image_sha256: str
    camera: CameraPose
    objects: list[ObjectVisibility]
    capture_source: Literal["threejs_webgl2", "geometric_projection"] = "threejs_webgl2"
    triangles: int = 0
    payload_bytes: int = 0


class NavigationNode(BaseModel):
    node_id: str
    step_index: int
    position: Vec3
    look_at: Vec3
    heading_deg: float
    neutral_landmark: str
    neutral_landmark_zh: str
    distance_from_start_m: float
    view_ids_by_heading: dict[str, str] = Field(default_factory=dict)


class NavigationEpisodeSpec(BaseModel):
    episode_id: str
    scene_id: str
    lod_tier: LodTier
    goal_description: str
    goal_description_zh: str
    start_node_index: int
    start_heading_bucket: int  # 0=aligned, -1=turned left 45deg, +1=turned right 45deg
    goal_node_index: int
    optimal_path_m: float
    optimal_steps: int
    max_steps: int
    nodes: list[NavigationNode]


class PromptPayload(BaseModel):
    """Model-facing input payload — audited to guarantee zero scene/object/LOD leakage."""

    sample_id: str
    task_type: TaskType
    instruction: str
    instruction_zh: str
    image_files: list[str]  # Strictly opaque obs_<hash>.png filenames
    choices: list[str] = Field(default_factory=list)
    expected_json_schema: dict[str, Any] = Field(default_factory=dict)
    history_trace: list[dict[str, Any]] = Field(default_factory=list)


class BenchmarkSample(BaseModel):
    sample_id: str
    task_type: TaskType
    scene_id: str
    lod_tier: LodTier
    view_ids: list[str]
    prompt: PromptPayload
    ground_truth: dict[str, Any]
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetManifest(BaseModel):
    dataset_name: str = "SpatialForge Agent Bench"
    version: str = "1.0.0"
    seed: int = 20261219
    created_at: str
    capture_backend: str
    scenes: list[str]
    total_views: int
    total_samples: int
    total_episodes: int
    counts_by_task: dict[str, int]
    counts_by_lod: dict[str, int]
    anti_leakage_verified: bool = True
    checksums_file: str = "checksums.sha256"
    sim_to_real_disclaimer: str = (
        "This dataset is rendered from SpatialForge's 6 reconstructed/synthetic 3D store scenes. "
        "Scores measure capability inside this structured 3D benchmark and MUST NOT be directly "
        "extrapolated to unconstrained real-world outdoor/indoor generalization."
    )


class BudgetPolicy(BaseModel):
    """Strict request, concurrency, token, and cost budget guardrails."""

    enable_live_api: bool = False
    max_requests: int = Field(default=200, ge=1)
    max_concurrency: int = Field(default=2, ge=1, le=32)
    max_total_tokens: int = Field(default=500_000, ge=100)
    max_cost_usd: float = Field(default=2.0, ge=0.0)
    input_cost_per_1m_usd: float = Field(default=0.0, ge=0.0)
    output_cost_per_1m_usd: float = Field(default=0.0, ge=0.0)
    timeout_sec: float = Field(default=45.0, gt=0.0)


class ProviderConfig(BaseModel):
    provider_id: str
    display_name: str
    provider_kind: ProviderKind
    model_name: str
    base_url: str | None = None
    api_key_env: str | None = None
    stream: bool = True
    temperature: float = 0.0
    max_tokens: int = 384
    seed: int = 20261219
    extra_params: dict[str, Any] = Field(default_factory=dict)


class ModelRequest(BaseModel):
    sample_id: str
    task_type: TaskType
    prompt_text: str
    image_paths: list[str] = Field(default_factory=list)
    choices: list[str] = Field(default_factory=list)
    history_trace: list[dict[str, Any]] = Field(default_factory=list)
    # Optional sandbox context used ONLY by offline simulated baselines (never sent to real models!)
    offline_sim_context: dict[str, Any] | None = Field(default=None, exclude=True)


class ModelResponse(BaseModel):
    raw_text: str
    parsed: dict[str, Any] = Field(default_factory=dict)
    ttft_ms: float | None = None
    latency_ms: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    usage_estimated: bool = False
    estimated_cost_usd: float = 0.0
    is_simulated: bool = False
    error: str | None = None


class SampleEvalResult(BaseModel):
    sample_id: str
    task_type: TaskType
    scene_id: str
    lod_tier: LodTier
    view_ids: list[str]
    image_files: list[str]
    instruction: str
    instruction_zh: str
    ground_truth: dict[str, Any]
    prediction: dict[str, Any]
    raw_output: str
    passed: bool
    score: float
    iou: float | None = None
    click_hit: bool | None = None
    click_center_dist: float | None = None
    failure_category: str | None = None
    ttft_ms: float | None = None
    latency_ms: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    error: str | None = None


class NavigationStepTrace(BaseModel):
    step: int
    node_index: int
    heading_bucket: int
    view_id: str
    image_file: str
    camera: CameraPose
    action: str
    optimal_action: str
    distance_to_goal_m: float
    step_distance_m: float
    is_repeated_action: bool
    loop_reason: str | None = None
    mcp_tool_called: str | None = None
    mcp_tool_args: dict[str, Any] | None = None
    mcp_tool_response_summary: str | None = None
    mcp_context_tokens: int = 0
    raw_output: str = ""
    latency_ms: float = 0.0
    tokens: int = 0


class NavigationEpisodeResult(BaseModel):
    episode_id: str
    scene_id: str
    lod_tier: LodTier
    goal_description: str
    goal_description_zh: str
    action_mode: EvalActionMode = EvalActionMode.VISION_ONLY
    success: bool
    spl: float
    steps: int
    optimal_steps: int
    path_length_m: float
    optimal_path_m: float
    repeated_action_count: int
    repeated_action_rate: float
    tool_calls_count: int = 0
    tool_context_tokens: int = 0
    termination_reason: str
    trace: list[NavigationStepTrace]


class HybridMcpMetrics(BaseModel):
    """OSWorld-MCP style hybrid action-space telemetry comparing Vision+MCP vs Vision-Only."""

    action_mode: EvalActionMode = EvalActionMode.VISION_ONLY
    tool_call_rate: float = 0.0
    avg_tool_calls: float = 0.0
    hybrid_gain_spl: float | None = None
    schema_tokens_overhead: int = 0
    tool_response_tokens_total: int = 0
    context_token_overhead: int = 0


class LatencyStats(BaseModel):
    mean_ms: float | None = None
    p50_ms: float | None = None
    p95_ms: float | None = None
    note: str = ""


class MetricsSummary(BaseModel):
    overall_accuracy: float
    grounding_mean_iou: float
    grounding_iou_at_50: float
    click_success_rate: float
    click_mean_center_dist: float
    navigation_success_rate: float
    spl: float
    average_steps_all: float
    average_steps_success: float
    repeated_action_rate: float
    ttft_stats: LatencyStats
    latency_stats: LatencyStats
    prompt_tokens_total: int
    completion_tokens_total: int
    total_tokens: int
    estimated_cost_usd: float
    per_task_scores: dict[str, dict[str, Any]]
    lod_robustness: dict[str, Any]
    failure_breakdown: dict[str, int]
    hybrid_mcp: HybridMcpMetrics | None = None


class EvalReport(BaseModel):
    report_id: str
    created_at: str
    dataset_version: str
    dataset_seed: int
    run_seed: int
    action_mode: EvalActionMode = EvalActionMode.VISION_ONLY
    provider: ProviderConfig
    is_simulated: bool
    result_badge: str
    disclaimer: str
    budget_policy: BudgetPolicy
    budget_consumed: dict[str, Any]
    metrics: MetricsSummary
    sample_results: list[SampleEvalResult]
    episode_results: list[NavigationEpisodeResult]
