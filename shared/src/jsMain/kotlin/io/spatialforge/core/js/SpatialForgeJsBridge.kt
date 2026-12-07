package io.spatialforge.core.js

import io.spatialforge.core.cache.Sha256
import io.spatialforge.core.lod.AdaptiveLodPolicy
import io.spatialforge.core.lod.ClientPlatform
import io.spatialforge.core.lod.DeviceProfile
import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.network.SpatialForgeJson
import io.spatialforge.core.network.SseEventParser
import io.spatialforge.core.spatial.SpatialFocusEngine
import kotlin.js.ExperimentalJsExport
import kotlin.js.JsExport

/**
 * TypeScript / JavaScript bridge exported by KMP `js(IR)` target so the Three.js
 * Web Showcase and Tauri Desktop app execute the exact same Kotlin core logic as Android & iOS.
 */
@OptIn(ExperimentalJsExport::class)
@JsExport
object SpatialForgeJsCore {

    fun recommendLodJson(
        platformName: String,
        ramGb: Double,
        isMetered: Boolean,
        thermalThrottled: Boolean,
    ): String {
        val platform = when (platformName.lowercase()) {
            "pc", "desktop", "tauri" -> ClientPlatform.PC_DESKTOP
            "ios" -> ClientPlatform.IOS_NATIVE
            "android" -> ClientPlatform.ANDROID_NATIVE
            else -> ClientPlatform.WEB_BROWSER
        }
        val (tier, reason) = AdaptiveLodPolicy.recommendTier(
            DeviceProfile(
                platform = platform,
                ramGb = ramGb,
                isMeteredNetwork = isMetered,
                thermalThrottled = thermalThrottled,
            )
        )
        return """{"tier":"${tier.name.lowercase()}","reason":"${reason.replace("\"", "'")}"}"""
    }

    fun focusObjectJson(manifestJson: String, query: String): String? {
        val manifest = runCatching {
            SpatialForgeJson.instance.decodeFromString<SceneManifest>(manifestJson)
        }.getOrNull() ?: return null
        val result = SpatialFocusEngine.focus(manifest, query) ?: return null
        return SpatialForgeJson.instance.encodeToString(
            io.spatialforge.core.model.CameraFocusTarget.serializer(),
            result,
        )
    }

    fun parseSseLineJson(line: String): String? {
        val ev = SseEventParser.parseDataLine(line) ?: return null
        return SpatialForgeJson.instance.encodeToString(
            io.spatialforge.core.model.GenerationProgressEvent.serializer(),
            ev,
        )
    }

    fun evaluateBudgetJson(manifestJson: String, overrideTier: String?, ramGb: Double): String? {
        val manifest = runCatching {
            SpatialForgeJson.instance.decodeFromString<SceneManifest>(manifestJson)
        }.getOrNull() ?: return null
        val tier = overrideTier?.let { t ->
            LodTier.entries.firstOrNull { it.name.equals(t, ignoreCase = true) }
        }
        val budget = AdaptiveLodPolicy.evaluateSceneBudget(
            manifest,
            DeviceProfile(platform = ClientPlatform.WEB_BROWSER, ramGb = ramGb),
            manualOverride = tier,
        )
        return """{"selectedTier":"${budget.selectedTier.name.lowercase()}","totalTriangles":${budget.totalTriangles},"totalBytes":${budget.totalBytes},"savingsVsHighPct":${budget.savingsVsHighPct},"reason":"${budget.reason.replace("\"", "'")}"}"""
    }

    fun sha256Hex(bytes: ByteArray): String = Sha256.digestHex(bytes)
}
