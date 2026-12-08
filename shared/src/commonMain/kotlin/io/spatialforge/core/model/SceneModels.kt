package io.spatialforge.core.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
enum class LodTier {
    @SerialName("high")
    HIGH,

    @SerialName("mid")
    MID,

    @SerialName("low")
    LOW,
}

@Serializable
enum class LightingPreset {
    @SerialName("cyberpunk")
    CYBERPUNK,

    @SerialName("studio")
    STUDIO,

    @SerialName("zen_daylight")
    ZEN_DAYLIGHT,

    @SerialName("mars_orbit")
    MARS_ORBIT,
}

@Serializable
enum class GenerationPhase {
    @SerialName("planning")
    PLANNING,

    @SerialName("resolving_layout")
    RESOLVING_LAYOUT,

    @SerialName("generating_assets")
    GENERATING_ASSETS,

    @SerialName("optimizing_lod")
    OPTIMIZING_LOD,

    @SerialName("ready")
    READY,

    @SerialName("error")
    ERROR,
}

@Serializable
data class Vec3(
    val x: Double = 0.0,
    val y: Double = 0.0,
    val z: Double = 0.0,
)

@Serializable
data class Transform3D(
    val position: Vec3 = Vec3(),
    @SerialName("rotation_deg") val rotationDeg: Vec3 = Vec3(),
    val scale: Vec3 = Vec3(1.0, 1.0, 1.0),
)

@Serializable
data class BoundingBox3D(
    val width: Double,
    val height: Double,
    val depth: Double,
)

@Serializable
data class LodAsset(
    val tier: LodTier,
    val url: String,
    val triangles: Int,
    val vertices: Int,
    @SerialName("size_bytes") val sizeBytes: Long,
    val sha256: String,
    @SerialName("draco_compressed") val dracoCompressed: Boolean = false,
)

@Serializable
data class SceneObject(
    val id: String,
    val name: String,
    val category: String,
    val prompt: String = "",
    val description: String = "",
    @SerialName("support_surface") val supportSurface: String = "floor",
    val transform: Transform3D = Transform3D(),
    val bbox: BoundingBox3D,
    val tags: List<String> = emptyList(),
    val lods: Map<LodTier, LodAsset> = emptyMap(),
)

@Serializable
data class LodBenchmarkSummary(
    @SerialName("high_total_triangles") val highTotalTriangles: Int = 0,
    @SerialName("mid_total_triangles") val midTotalTriangles: Int = 0,
    @SerialName("low_total_triangles") val lowTotalTriangles: Int = 0,
    @SerialName("high_total_bytes") val highTotalBytes: Long = 0,
    @SerialName("mid_total_bytes") val midTotalBytes: Long = 0,
    @SerialName("low_total_bytes") val lowTotalBytes: Long = 0,
    @SerialName("mid_size_reduction_pct") val midSizeReductionPct: Double = 0.0,
    @SerialName("low_size_reduction_pct") val lowSizeReductionPct: Double = 0.0,
    @SerialName("collisions_before_solver") val collisionsBeforeSolver: Int = 0,
    @SerialName("collisions_after_solver") val collisionsAfterSolver: Int = 0,
)

@Serializable
data class SceneManifest(
    @SerialName("scene_id") val sceneId: String,
    val title: String,
    val prompt: String,
    val lighting: LightingPreset = LightingPreset.STUDIO,
    @SerialName("created_at") val createdAt: String = "",
    val generator: String = "SpatialForge",
    @SerialName("room_bounds") val roomBounds: BoundingBox3D = BoundingBox3D(5.0, 3.2, 4.0),
    val objects: List<SceneObject> = emptyList(),
    val benchmark: LodBenchmarkSummary = LodBenchmarkSummary(),
    @SerialName("store_meta") val storeMeta: StoreMetadata? = null,
    @SerialName("navigation_route") val navigationRoute: StoreNavigationRoute? = null,
    @SerialName("kitchen_audit") val kitchenAudit: List<KitchenAuditItem> = emptyList(),
    @SerialName("scene_type") val sceneType: String = "synthetic_store",
    val portals: List<SpatialPortalSlice> = emptyList(),
    @SerialName("source_keyframes") val sourceKeyframes: List<SourceKeyframeRef> = emptyList(),
)

@Serializable
data class SceneCatalogEntry(
    @SerialName("scene_id") val sceneId: String,
    val title: String,
    val prompt: String,
    val lighting: LightingPreset = LightingPreset.STUDIO,
    @SerialName("manifest_url") val manifestUrl: String = "",
    @SerialName("object_count") val objectCount: Int = 0,
    @SerialName("store_meta") val storeMeta: StoreMetadata? = null,
    val benchmark: LodBenchmarkSummary = LodBenchmarkSummary(),
    @SerialName("scene_type") val sceneType: String = "synthetic_store",
)

@Serializable
data class SceneCatalog(
    val scenes: List<SceneCatalogEntry> = emptyList(),
)

@Serializable
data class GenerateSceneRequest(
    val prompt: String,
    @SerialName("scene_id") val sceneId: String? = null,
    val lighting: LightingPreset? = null,
    val backend: String = "auto",
)

@Serializable
data class GenerationProgressEvent(
    val phase: GenerationPhase,
    val progress: Double,
    val message: String,
    @SerialName("current_object") val currentObject: String? = null,
    @SerialName("completed_objects") val completedObjects: Int = 0,
    @SerialName("total_objects") val totalObjects: Int = 0,
    val scene: SceneManifest? = null,
)

@Serializable
data class CameraFocusTarget(
    val objectId: String,
    val objectName: String,
    val score: Double,
    val target: Vec3,
    val cameraPosition: Vec3,
    val explanation: String,
)

@Serializable
data class WorkerHardwareInfo(
    @SerialName("cuda_available") val cudaAvailable: Boolean = false,
    @SerialName("device_name") val deviceName: String = "Unknown",
    @SerialName("total_vram_gb") val totalVramGb: Double = 0.0,
)

@Serializable
data class WorkerHealthResponse(
    val status: String = "offline",
    val service: String = "spatialforge-worker",
    val version: String = "0.1.0",
    val hardware: WorkerHardwareInfo = WorkerHardwareInfo(),
    @SerialName("loaded_scenes") val loadedScenes: Int = 0,
)
