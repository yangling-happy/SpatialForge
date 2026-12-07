package io.spatialforge.core

import io.ktor.client.HttpClient
import io.ktor.client.engine.mock.MockEngine
import io.ktor.client.engine.mock.respond
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.http.HttpHeaders
import io.ktor.http.HttpStatusCode
import io.ktor.http.headersOf
import io.ktor.serialization.kotlinx.json.json
import io.spatialforge.core.cache.LruAssetCache
import io.spatialforge.core.cache.Sha256
import io.spatialforge.core.lod.AdaptiveLodPolicy
import io.spatialforge.core.lod.ClientPlatform
import io.spatialforge.core.lod.DeviceProfile
import io.spatialforge.core.model.BoundingBox3D
import io.spatialforge.core.model.GenerationPhase
import io.spatialforge.core.model.LightingPreset
import io.spatialforge.core.model.LodAsset
import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SceneObject
import io.spatialforge.core.model.Transform3D
import io.spatialforge.core.model.Vec3
import io.spatialforge.core.network.SpatialForgeClient
import io.spatialforge.core.network.SpatialForgeJson
import io.spatialforge.core.network.SseEventParser
import io.spatialforge.core.network.WorkerConnectionMode
import io.spatialforge.core.spatial.SpatialFocusEngine
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class SpatialForgeCoreTest {

    private fun sampleScene(): SceneManifest = SceneManifest(
        sceneId = "cyberpunk_desk",
        title = "Cyberpunk Developer Workstation",
        prompt = "cyberpunk desk",
        lighting = LightingPreset.CYBERPUNK,
        objects = listOf(
            SceneObject(
                id = "ultrawide_monitor",
                name = "Curved Ultrawide Monitor",
                category = "monitor",
                transform = Transform3D(position = Vec3(0.0, 0.76, -0.2)),
                bbox = BoundingBox3D(0.86, 0.42, 0.22),
                tags = listOf("monitor", "screen", "显示器"),
                lods = mapOf(
                    LodTier.HIGH to LodAsset(LodTier.HIGH, "scenes/cyber/mon_high.glb", 12000, 6200, 200_000, "aaa"),
                    LodTier.MID to LodAsset(LodTier.MID, "scenes/cyber/mon_mid.glb", 4200, 2200, 75_000, "bbb"),
                    LodTier.LOW to LodAsset(LodTier.LOW, "scenes/cyber/mon_low.glb", 1500, 800, 30_000, "ccc"),
                ),
            ),
            SceneObject(
                id = "mech_keyboard",
                name = "RGB Mechanical Keyboard",
                category = "keyboard",
                transform = Transform3D(position = Vec3(-0.05, 0.76, 0.18)),
                bbox = BoundingBox3D(0.42, 0.05, 0.16),
                tags = listOf("keyboard", "mechanical", "机械键盘"),
                lods = mapOf(
                    LodTier.HIGH to LodAsset(LodTier.HIGH, "scenes/cyber/kb_high.glb", 8000, 4100, 120_000, "ddd"),
                    LodTier.MID to LodAsset(LodTier.MID, "scenes/cyber/kb_mid.glb", 2800, 1450, 45_000, "eee"),
                    LodTier.LOW to LodAsset(LodTier.LOW, "scenes/cyber/kb_low.glb", 900, 500, 18_000, "fff"),
                ),
            ),
        ),
    )

    @Test
    fun sha256MatchesFipsVector() {
        val digest = Sha256.digestHex("abc".encodeToByteArray())
        assertEquals("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", digest)
    }

    @Test
    fun lruCacheEnforcesBudgetAndVerifiesSha256() {
        val cache = LruAssetCache(maxBytes = 10)
        val a = byteArrayOf(1, 2, 3, 4, 5)
        val b = byteArrayOf(6, 7, 8, 9, 10)
        val c = byteArrayOf(11, 12, 13, 14, 15)

        val shaA = Sha256.digestHex(a)
        assertTrue(cache.put("a", a, shaA))
        assertFalse(cache.put("bad", a, "0000000000000000000000000000000000000000000000000000000000000000"))
        assertTrue(cache.put("b", b))

        // Touch "a" so "b" becomes least-recently used
        assertNotNull(cache.get("a", shaA))
        assertTrue(cache.put("c", c))

        assertNull(cache.get("b"))
        assertNotNull(cache.get("a"))
        assertNotNull(cache.get("c"))

        val stats = cache.telemetry()
        assertEquals(1L, stats.evictions)
        assertEquals(1L, stats.integrityRejections)
        assertEquals(10L, stats.usedBytes)
    }

    @Test
    fun adaptiveLodSelectsTierPerPlatformAndComputesSavings() {
        val scene = sampleScene()

        val pcBudget = AdaptiveLodPolicy.evaluateSceneBudget(
            scene,
            DeviceProfile(platform = ClientPlatform.PC_DESKTOP, ramGb = 16.0),
        )
        assertEquals(LodTier.HIGH, pcBudget.selectedTier)
        assertEquals(0.0, pcBudget.savingsVsHighPct)

        val mobileBudget = AdaptiveLodPolicy.evaluateSceneBudget(
            scene,
            DeviceProfile(platform = ClientPlatform.IOS_NATIVE, ramGb = 8.0, preferArMode = true),
        )
        assertEquals(LodTier.MID, mobileBudget.selectedTier)
        assertEquals(62.5, mobileBudget.savingsVsHighPct)

        val throttledBudget = AdaptiveLodPolicy.evaluateSceneBudget(
            scene,
            DeviceProfile(platform = ClientPlatform.ANDROID_NATIVE, ramGb = 12.0, thermalThrottled = true),
        )
        assertEquals(LodTier.LOW, throttledBudget.selectedTier)
        assertEquals(85.0, throttledBudget.savingsVsHighPct)
    }

    @Test
    fun spatialFocusResolvesBilingualQueries() {
        val scene = sampleScene()

        val cn = SpatialFocusEngine.focus(scene, "帮我放大看看机械键盘")
        assertNotNull(cn)
        assertEquals("mech_keyboard", cn.objectId)
        assertTrue(cn.score > 0.0)

        val en = SpatialFocusEngine.focus(scene, "zoom to ultrawide monitor")
        assertNotNull(en)
        assertEquals("ultrawide_monitor", en.objectId)
    }

    @Test
    fun sseParserDecodesGenerationEvents() {
        val line = """data: {"phase":"optimizing_lod","progress":0.75,"message":"Baking LOD","completed_objects":3,"total_objects":4}"""
        val ev = SseEventParser.parseDataLine(line)
        assertNotNull(ev)
        assertEquals(GenerationPhase.OPTIMIZING_LOD, ev.phase)
        assertEquals(0.75, ev.progress)
        assertEquals(3, ev.completedObjects)
    }

    @Test
    fun clientFallsBackToOfflineShowcaseWhenWorkerDown() = runTest {
        val engine = MockEngine { req ->
            when {
                req.url.toString().startsWith("https://dead-worker.trycloudflare.com") -> {
                    respond("offline", HttpStatusCode.BadGateway)
                }
                req.url.toString().endsWith("/scenes/catalog.json") -> {
                    respond(
                        content = """{"scenes":[{"scene_id":"cyberpunk_desk","title":"Cyberpunk","prompt":"desk"}]}""",
                        status = HttpStatusCode.OK,
                        headers = headersOf(HttpHeaders.ContentType, "application/json"),
                    )
                }
                else -> respond("not found", HttpStatusCode.NotFound)
            }
        }
        val http = HttpClient(engine) {
            install(ContentNegotiation) { json(SpatialForgeJson.instance) }
        }
        val client = SpatialForgeClient(
            workerBaseUrl = "https://dead-worker.trycloudflare.com",
            fallbackBaseUrl = "https://yangling-happy.github.io/SpatialForge",
            httpClient = http,
        )

        assertNull(client.probeWorkerHealth())
        assertEquals(WorkerConnectionMode.OFFLINE_SHOWCASE, client.currentMode())

        val catalog = client.fetchCatalog()
        assertEquals(1, catalog.scenes.size)
        assertEquals("cyberpunk_desk", catalog.scenes.first().sceneId)
    }
}
