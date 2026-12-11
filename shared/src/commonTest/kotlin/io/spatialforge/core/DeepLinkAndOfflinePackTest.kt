package io.spatialforge.core

import io.spatialforge.core.cache.OfflineStorePack
import io.spatialforge.core.model.BoundingBox3D
import io.spatialforge.core.model.LodAsset
import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SceneObject
import io.spatialforge.core.model.SourceKeyframeRef
import io.spatialforge.core.model.UserPersonaMode
import io.spatialforge.core.navigation.DeepLinkRouter
import io.spatialforge.core.navigation.StoreDeepLink
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class DeepLinkAndOfflinePackTest {

    @Test
    fun testDeepLinkBuildAndParseRoundTrip() {
        val link = StoreDeepLink(
            sceneId = "real_sh_mall",
            mode = UserPersonaMode.RIDER,
            lod = LodTier.LOW,
            lang = "zh-CN",
            step = 2,
            device = "ios",
        )
        val built = DeepLinkRouter.build("https://yangling-happy.github.io/SpatialForge/", link)
        assertTrue(built.contains("scene=real_sh_mall"))
        assertTrue(built.contains("mode=rider"))
        assertTrue(built.contains("lod=low"))
        assertTrue(built.contains("step=2"))

        val parsed = DeepLinkRouter.parse(built)
        assertNotNull(parsed)
        assertEquals("real_sh_mall", parsed.sceneId)
        assertEquals(UserPersonaMode.RIDER, parsed.mode)
        assertEquals(LodTier.LOW, parsed.lod)
        assertEquals("zh-CN", parsed.lang)
        assertEquals(2, parsed.step)
        assertEquals("ios", parsed.device)

        // Supports store alias + consumer mode + mobile URI scheme
        val customScheme = DeepLinkRouter.parse("spatialforge://open?store=real_bj_hutong&mode=consumer&lod=high&lang=ja")
        assertNotNull(customScheme)
        assertEquals("real_bj_hutong", customScheme.sceneId)
        assertEquals(UserPersonaMode.CONSUMER, customScheme.mode)
        assertEquals(LodTier.HIGH, customScheme.lod)
        assertEquals("ja", customScheme.lang)

        // Missing scene parameter yields null
        assertNull(DeepLinkRouter.parse("https://yangling-happy.github.io/SpatialForge/?mode=rider"))
    }

    @Test
    fun testOfflineStorePackBudgetAndChecksumValidation() {
        val manifest = SceneManifest(
            sceneId = "real_sh_mall",
            title = "Shanghai Huasheng B1 Mall",
            prompt = "B1 Mall",
            objects = listOf(
                SceneObject(
                    id = "main_arcade",
                    name = "B1 Arcade",
                    category = "architecture",
                    bbox = BoundingBox3D(5.0, 3.0, 4.0),
                    lods = mapOf(
                        LodTier.HIGH to LodAsset(LodTier.HIGH, "scenes/real_sh_mall/main_high.glb", 42000, 21000, 950_000L, "aaa111"),
                        LodTier.MID to LodAsset(LodTier.MID, "scenes/real_sh_mall/main_mid.glb", 18000, 9000, 380_000L, "bbb222"),
                        LodTier.LOW to LodAsset(LodTier.LOW, "scenes/real_sh_mall/main_low.glb", 7200, 3600, 195_000L, "ccc333"),
                    ),
                ),
            ),
            sourceKeyframes = listOf(
                SourceKeyframeRef(id = "kf_1", label = "Exit 7", imageUrl = "scenes/real_sh_mall/refs/ref_1.jpg"),
            ),
        )

        val lowPack = OfflineStorePack.plan(manifest, setOf(LodTier.LOW))
        assertEquals("real_sh_mall", lowPack.sceneId)
        assertEquals(3, lowPack.entries.size) // manifest + 1 LOW glb + 1 ref keyframe
        assertTrue(lowPack.weakSignalReady)
        assertTrue(lowPack.savingsVsHighPct > 70.0)

        // Validate complete download
        val okCheck = OfflineStorePack.validate(
            lowPack,
            mapOf(
                "scenes/real_sh_mall/scene.json" to "ok",
                "scenes/real_sh_mall/main_low.glb" to "ccc333",
                "scenes/real_sh_mall/refs/ref_1.jpg" to "ok",
            ),
        )
        assertTrue(okCheck.valid)
        assertTrue(okCheck.missingUrls.isEmpty())
        assertTrue(okCheck.mismatchedUrls.isEmpty())

        // Detect corrupted SHA-256 and missing asset
        val badCheck = OfflineStorePack.validate(
            lowPack,
            mapOf(
                "scenes/real_sh_mall/scene.json" to "ok",
                "scenes/real_sh_mall/main_low.glb" to "corrupted_hash",
            ),
        )
        assertFalse(badCheck.valid)
        assertEquals(listOf("scenes/real_sh_mall/refs/ref_1.jpg"), badCheck.missingUrls)
        assertEquals(listOf("scenes/real_sh_mall/main_low.glb"), badCheck.mismatchedUrls)
    }
}
