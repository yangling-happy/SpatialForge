package io.spatialforge.core.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
enum class UserPersonaMode {
    @SerialName("rider")
    RIDER,

    @SerialName("consumer")
    CONSUMER,
}

@Serializable
data class StoreMetadata(
    @SerialName("store_name") val storeName: String,
    @SerialName("store_name_zh") val storeNameZh: String = "",
    @SerialName("mall_zone") val mallZone: String = "",
    @SerialName("floor_tag") val floorTag: String = "1F",
    val category: String = "",
    @SerialName("pickup_window_code") val pickupWindowCode: String = "A01",
    @SerialName("hygiene_grade") val hygieneGrade: String = "A",
    @SerialName("hygiene_score") val hygieneScore: Int = 96,
    @SerialName("avg_pickup_sec") val avgPickupSec: Int = 25,
)

@Serializable
data class NavigationWaypoint(
    val id: String,
    @SerialName("step_index") val stepIndex: Int,
    val label: String,
    val instruction: String,
    val position: Vec3,
    @SerialName("look_at") val lookAt: Vec3,
    @SerialName("distance_from_start_m") val distanceFromStartM: Double = 0.0,
    val zone: String = "corridor",
)

@Serializable
data class StoreNavigationRoute(
    @SerialName("route_id") val routeId: String,
    @SerialName("entry_label") val entryLabel: String,
    @SerialName("pickup_label") val pickupLabel: String,
    @SerialName("total_distance_m") val totalDistanceM: Double,
    @SerialName("estimated_walk_sec") val estimatedWalkSec: Int,
    val waypoints: List<NavigationWaypoint> = emptyList(),
)

@Serializable
enum class KitchenAuditStatus {
    @SerialName("verified")
    VERIFIED,

    @SerialName("attention")
    ATTENTION,
}

@Serializable
data class KitchenAuditItem(
    val id: String,
    @SerialName("area_name") val areaName: String,
    val status: KitchenAuditStatus = KitchenAuditStatus.VERIFIED,
    val score: Int = 96,
    val summary: String,
    @SerialName("target_object_id") val targetObjectId: String? = null,
    val position: Vec3,
    @SerialName("camera_position") val cameraPosition: Vec3,
    @SerialName("inspected_at") val inspectedAt: String = "2026-12-08",
)

data class WalkthroughPose(
    val progress: Double,
    val eyePosition: Vec3,
    val lookAtTarget: Vec3,
    val activeWaypoint: NavigationWaypoint,
    val remainingDistanceM: Double,
)
