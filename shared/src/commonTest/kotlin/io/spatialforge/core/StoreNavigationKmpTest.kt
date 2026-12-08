package io.spatialforge.core

import io.spatialforge.core.model.KitchenAuditItem
import io.spatialforge.core.model.KitchenAuditStatus
import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.NavigationWaypoint
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SpatialPortalSlice
import io.spatialforge.core.model.StoreMetadata
import io.spatialforge.core.model.StoreNavigationRoute
import io.spatialforge.core.model.UserPersonaMode
import io.spatialforge.core.model.Vec3
import io.spatialforge.core.navigation.RouteWalkthroughEngine
import kotlinx.serialization.json.Json
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

class StoreNavigationKmpTest {

    private val sampleRoute = StoreNavigationRoute(
        routeId = "route_mall_b1_coffee",
        entryLabel = "B1 西区扶梯口",
        pickupLabel = "骑手专属取餐架 A04",
        totalDistanceM = 16.8,
        estimatedWalkSec = 20,
        waypoints = listOf(
            NavigationWaypoint(
                id = "wp_1",
                stepIndex = 1,
                label = "① B1 扶梯出口",
                instruction = "直行进入通道",
                position = Vec3(-1.85, 0.04, 1.85),
                lookAt = Vec3(-0.6, 1.05, 0.8),
                distanceFromStartM = 0.0,
                zone = "corridor",
            ),
            NavigationWaypoint(
                id = "wp_2",
                stepIndex = 2,
                label = "② 门店入口",
                instruction = "沿吧台外侧前行",
                position = Vec3(0.0, 0.04, 1.2),
                lookAt = Vec3(1.2, 1.05, 0.3),
                distanceFromStartM = 8.4,
                zone = "entrance",
            ),
            NavigationWaypoint(
                id = "wp_3",
                stepIndex = 3,
                label = "③ 取餐架 A04",
                instruction = "抵达取餐架 A04",
                position = Vec3(1.5, 0.04, 0.58),
                lookAt = Vec3(1.5, 1.08, 0.18),
                distanceFromStartM = 16.8,
                zone = "pickup",
            ),
        ),
    )

    @Test
    fun testRiderWalkthroughInterpolationAndDistanceMonotonicity() {
        val start = RouteWalkthroughEngine.samplePose(sampleRoute, 0.0)
        val mid = RouteWalkthroughEngine.samplePose(sampleRoute, 0.5)
        val end = RouteWalkthroughEngine.samplePose(sampleRoute, 1.0)

        assertEquals(1.55, start.eyePosition.y, 0.001)
        assertEquals(16.8, start.remainingDistanceM, 0.01)
        assertEquals("wp_1", start.activeWaypoint.id)

        assertTrue(mid.eyePosition.x > start.eyePosition.x && mid.eyePosition.x < end.eyePosition.x)
        assertTrue(mid.remainingDistanceM < start.remainingDistanceM && mid.remainingDistanceM > end.remainingDistanceM)

        assertEquals(0.0, end.remainingDistanceM, 0.01)
        assertEquals("wp_3", end.activeWaypoint.id)
    }

    @Test
    fun testPersonaAwareLodPolicyForUndergroundMalls() {
        assertEquals(LodTier.LOW, RouteWalkthroughEngine.recommendLodForPersona(UserPersonaMode.RIDER, true))
        assertEquals(LodTier.MID, RouteWalkthroughEngine.recommendLodForPersona(UserPersonaMode.RIDER, false))
        assertEquals(LodTier.HIGH, RouteWalkthroughEngine.recommendLodForPersona(UserPersonaMode.CONSUMER, false))
        assertEquals(LodTier.MID, RouteWalkthroughEngine.recommendLodForPersona(UserPersonaMode.CONSUMER, true))
    }

    @Test
    fun testStoreManifestJsonRoundTrip() {
        val manifest = SceneManifest(
            sceneId = "mall_b1_coffee",
            title = "B1 Specialty Coffee Bar",
            prompt = "B1 Coffee Store Map",
            storeMeta = StoreMetadata(
                storeName = "B1 Specialty Coffee Bar",
                storeNameZh = "商场 B1 精品咖啡馆",
                floorTag = "B1-W14",
                pickupWindowCode = "A04",
                hygieneGrade = "A",
                hygieneScore = 98,
                avgPickupSec = 20,
            ),
            navigationRoute = sampleRoute,
            kitchenAudit = listOf(
                KitchenAuditItem(
                    id = "audit_prep",
                    areaName = "明厨不锈钢操作台",
                    status = KitchenAuditStatus.VERIFIED,
                    score = 98,
                    summary = "304 不锈钢台面整洁无积水",
                    targetObjectId = "open_kitchen_bench",
                    position = Vec3(0.0, 1.15, -1.26),
                    cameraPosition = Vec3(0.85, 1.65, -0.15),
                ),
            ),
        )
        val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }
        val encoded = json.encodeToString(SceneManifest.serializer(), manifest)
        val decoded = json.decodeFromString(SceneManifest.serializer(), encoded)

        assertNotNull(decoded.storeMeta)
        assertEquals("A04", decoded.storeMeta?.pickupWindowCode)
        assertEquals(3, decoded.navigationRoute?.waypoints?.size)
        assertEquals(1, decoded.kitchenAudit.size)
        assertEquals(KitchenAuditStatus.VERIFIED, decoded.kitchenAudit.first().status)
    }

    @Test
    fun testRealVideoPortalGraphSerialization() {
        val manifest = SceneManifest(
            sceneId = "real_sz_baozi",
            sceneType = "real_video_portal",
            title = "[实拍3D] 深圳城中村手工包子",
            prompt = "Bilibili discontinuous video -> 3D portal slices",
            portals = listOf(
                SpatialPortalSlice(
                    id = "portal_1",
                    stepIndex = 1,
                    label = "① 城中村消防通道入口",
                    zone = "corridor",
                    vlmLandmarks = listOf("消防通道", "握手楼"),
                    hygieneScore = 95,
                ),
            ),
        )
        val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }
        val decoded = json.decodeFromString(
            SceneManifest.serializer(),
            json.encodeToString(SceneManifest.serializer(), manifest),
        )
        assertEquals("real_video_portal", decoded.sceneType)
        assertEquals(1, decoded.portals.size)
        assertEquals(95, decoded.portals.first().hygieneScore)
    }
}
