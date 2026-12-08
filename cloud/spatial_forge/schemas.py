from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class LodTier(str, Enum):
    HIGH = "high"
    MID = "mid"
    LOW = "low"


class LightingPreset(str, Enum):
    CYBERPUNK = "cyberpunk"
    STUDIO = "studio"
    ZEN_DAYLIGHT = "zen_daylight"
    MARS_ORBIT = "mars_orbit"


class GenerationPhase(str, Enum):
    PLANNING = "planning"
    RESOLVING_LAYOUT = "resolving_layout"
    GENERATING_ASSETS = "generating_assets"
    OPTIMIZING_LOD = "optimizing_lod"
    READY = "ready"
    ERROR = "error"


class Vec3(BaseModel):
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0


class Transform3D(BaseModel):
    position: Vec3 = Field(default_factory=Vec3)
    rotation_deg: Vec3 = Field(default_factory=Vec3)
    scale: Vec3 = Field(default_factory=lambda: Vec3(x=1.0, y=1.0, z=1.0))


class BoundingBox3D(BaseModel):
    width: float = Field(gt=0.0, description="Extent along X axis in meters")
    height: float = Field(gt=0.0, description="Extent along Y axis in meters")
    depth: float = Field(gt=0.0, description="Extent along Z axis in meters")


class LodAsset(BaseModel):
    tier: LodTier
    url: str
    triangles: int = Field(ge=0)
    vertices: int = Field(ge=0)
    size_bytes: int = Field(ge=0)
    sha256: str
    draco_compressed: bool = False


class PlannedObject(BaseModel):
    """Output of Spatial-LLM before 3D mesh synthesis."""

    id: str
    name: str
    category: str
    prompt: str
    description: str = ""
    support_surface: str = Field(
        default="floor",
        description="'floor' or the id of a supporting object (e.g., 'main_desk')",
    )
    transform: Transform3D = Field(default_factory=Transform3D)
    bbox: BoundingBox3D
    tags: list[str] = Field(default_factory=list)


class PlannedScene(BaseModel):
    scene_id: str
    title: str
    prompt: str
    lighting: LightingPreset = LightingPreset.STUDIO
    room_bounds: BoundingBox3D = Field(
        default_factory=lambda: BoundingBox3D(width=5.0, height=3.2, depth=4.0)
    )
    objects: list[PlannedObject]


class SceneObject(BaseModel):
    id: str
    name: str
    category: str
    prompt: str
    description: str = ""
    support_surface: str = "floor"
    transform: Transform3D
    bbox: BoundingBox3D
    tags: list[str] = Field(default_factory=list)
    lods: dict[LodTier, LodAsset] = Field(default_factory=dict)


class LodBenchmarkSummary(BaseModel):
    high_total_triangles: int = 0
    mid_total_triangles: int = 0
    low_total_triangles: int = 0
    high_total_bytes: int = 0
    mid_total_bytes: int = 0
    low_total_bytes: int = 0
    mid_size_reduction_pct: float = 0.0
    low_size_reduction_pct: float = 0.0
    collisions_before_solver: int = 0
    collisions_after_solver: int = 0


class KitchenAuditStatus(str, Enum):
    VERIFIED = "verified"
    ATTENTION = "attention"
    PENDING = "pending"


class NavigationWaypoint(BaseModel):
    id: str
    step_index: int = Field(ge=1)
    label: str
    instruction: str
    position: Vec3
    look_at: Vec3
    distance_from_start_m: float = Field(ge=0.0)
    zone: str = "corridor"


class StoreNavigationRoute(BaseModel):
    route_id: str
    entry_label: str
    pickup_label: str
    total_distance_m: float = Field(ge=0.0)
    estimated_walk_sec: int = Field(ge=1)
    waypoints: list[NavigationWaypoint] = Field(default_factory=list)


class KitchenAuditItem(BaseModel):
    id: str
    area_name: str
    status: KitchenAuditStatus = KitchenAuditStatus.VERIFIED
    score: int = Field(ge=0, le=100, default=96)
    summary: str
    target_object_id: str
    position: Vec3
    camera_position: Vec3
    inspected_at: str = "2026-12-08"


class StoreMetadata(BaseModel):
    store_name: str
    store_name_zh: str
    mall_zone: str
    floor_tag: str
    category: str
    pickup_window_code: str
    hygiene_grade: str = "A"
    hygiene_score: int = Field(ge=0, le=100, default=97)
    avg_pickup_sec: int = Field(ge=5, default=22)


class SceneManifest(BaseModel):
    scene_id: str
    title: str
    prompt: str
    lighting: LightingPreset = LightingPreset.STUDIO
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    generator: str = "SpatialForge-v0.3"
    room_bounds: BoundingBox3D = Field(
        default_factory=lambda: BoundingBox3D(width=5.0, height=3.2, depth=4.0)
    )
    objects: list[SceneObject] = Field(default_factory=list)
    benchmark: LodBenchmarkSummary = Field(default_factory=LodBenchmarkSummary)
    store_meta: StoreMetadata | None = None
    navigation_route: StoreNavigationRoute | None = None
    kitchen_audit: list[KitchenAuditItem] = Field(default_factory=list)


class GenerateSceneRequest(BaseModel):
    prompt: str = Field(min_length=2, max_length=500)
    scene_id: str | None = None
    lighting: LightingPreset | None = None
    backend: str = Field(
        default="auto",
        description="auto | hunyuan3d | trellis | procedural",
    )


class GenerationProgressEvent(BaseModel):
    phase: GenerationPhase
    progress: float = Field(ge=0.0, le=1.0)
    message: str
    current_object: str | None = None
    completed_objects: int = 0
    total_objects: int = 0
    scene: SceneManifest | None = None


class FocusQueryRequest(BaseModel):
    scene_id: str
    query: str


class CameraFocusResult(BaseModel):
    object_id: str
    object_name: str
    score: float
    target: Vec3
    camera_position: Vec3
    explanation: str
