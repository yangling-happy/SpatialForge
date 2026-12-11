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


class StoreArchetype(str, Enum):
    URBAN_VILLAGE_STREET = "urban_village_street"
    UNDERGROUND_MALL_B1 = "underground_mall_b1"
    HUTONG_COURTYARD = "hutong_courtyard"
    MALL_OPEN_KITCHEN = "mall_open_kitchen"


class BlueprintWaypoint(BaseModel):
    label: str = Field(min_length=1, max_length=64)
    instruction: str = Field(min_length=1, max_length=160)
    zone: str = "corridor"
    distance_from_start_m: float = Field(ge=0.0, default=0.0)


class BlueprintAuditPin(BaseModel):
    area_name: str = Field(min_length=1, max_length=64)
    summary: str = Field(min_length=1, max_length=200)
    score: int = Field(ge=0, le=100, default=96)
    status: KitchenAuditStatus = KitchenAuditStatus.VERIFIED


class ExternalHeroProp(BaseModel):
    id: str = Field(min_length=1, max_length=48)
    name: str = Field(min_length=1, max_length=64)
    glb_path: str = Field(min_length=1)
    position: Vec3 = Field(default_factory=lambda: Vec3(x=1.55, y=0.0, z=0.85))
    target_height_m: float = Field(gt=0.1, le=4.0, default=1.15)
    rotation_y_deg: float = 0.0


class StoreBlueprint(BaseModel):
    """Decoupled, reusable store specification for any new video or merchant onboarding."""

    scene_id: str = Field(min_length=2, max_length=48, pattern=r"^[a-z0-9_]+$")
    store_name: str = Field(min_length=1, max_length=80)
    store_name_zh: str = Field(min_length=1, max_length=80)
    signage_text: str = Field(min_length=1, max_length=48)
    signage_subtitle: str = Field(default="", max_length=64)
    archetype: StoreArchetype = StoreArchetype.URBAN_VILLAGE_STREET
    primary_color: str = Field(default="#167644", pattern=r"^#[0-9a-fA-F]{6}$")
    accent_color: str = Field(default="#f59e0b", pattern=r"^#[0-9a-fA-F]{6}$")
    mall_zone: str = Field(default="1F 临街主干道", max_length=80)
    floor_tag: str = Field(default="1F", max_length=24)
    category: str = Field(default="Open Kitchen · Local Store", max_length=64)
    pickup_window_code: str = Field(default="A01", min_length=1, max_length=24)
    hygiene_grade: str = Field(default="A", min_length=1, max_length=4)
    hygiene_score: int = Field(ge=0, le=100, default=96)
    avg_pickup_sec: int = Field(ge=5, le=300, default=26)
    lighting: LightingPreset = LightingPreset.ZEN_DAYLIGHT
    source_ref: str = Field(default="merchant_capture", max_length=120)
    waypoints: list[BlueprintWaypoint] = Field(min_length=3, max_length=8)
    audit_items: list[BlueprintAuditPin] = Field(min_length=3, max_length=6)
    hero_props: list[ExternalHeroProp] = Field(default_factory=list)


class OnboardResult(BaseModel):
    scene_id: str
    archetype: StoreArchetype
    manifest_path: str
    catalog_path: str
    object_count: int
    glb_count: int
    keyframes_count: int
    collisions_after_solver: int
    high_total_bytes: int
    low_total_bytes: int
    low_size_reduction_pct: float
