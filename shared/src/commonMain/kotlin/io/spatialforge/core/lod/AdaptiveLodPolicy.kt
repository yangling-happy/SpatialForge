package io.spatialforge.core.lod

import io.spatialforge.core.model.LodAsset
import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SceneObject

enum class ClientPlatform {
    PC_DESKTOP,
    WEB_BROWSER,
    IOS_NATIVE,
    ANDROID_NATIVE,
}

data class DeviceProfile(
    val platform: ClientPlatform,
    val ramGb: Double = 8.0,
    val isMeteredNetwork: Boolean = false,
    val thermalThrottled: Boolean = false,
    val preferArMode: Boolean = false,
)

data class LodRenderBudget(
    val selectedTier: LodTier,
    val totalTriangles: Int,
    val totalBytes: Long,
    val savingsVsHighPct: Double,
    val reason: String,
)

/**
 * Multi-platform Adaptive LOD Decision Engine shared across Android, iOS, PC, and Web.
 *
 * Balances visual fidelity against mobile GPU thermal/memory limits and network bandwidth.
 */
object AdaptiveLodPolicy {

    fun recommendTier(profile: DeviceProfile): Pair<LodTier, String> {
        if (profile.thermalThrottled) {
            return LodTier.LOW to "Thermal throttling active — downgraded to LOW LOD"
        }
        if (profile.isMeteredNetwork && profile.platform != ClientPlatform.PC_DESKTOP) {
            return LodTier.LOW to "Metered cellular network — selecting LOW LOD to minimize transfer"
        }

        return when (profile.platform) {
            ClientPlatform.PC_DESKTOP -> {
                if (profile.ramGb >= 8.0) {
                    LodTier.HIGH to "Desktop GPU/RAM budget — selecting HIGH fidelity PBR LOD"
                } else {
                    LodTier.MID to "Constrained desktop memory — selecting MID LOD"
                }
            }

            ClientPlatform.WEB_BROWSER -> {
                if (profile.ramGb >= 8.0 && !profile.isMeteredNetwork) {
                    LodTier.HIGH to "Desktop WebGL viewport — selecting HIGH LOD"
                } else {
                    LodTier.MID to "Balanced WebGL viewport — selecting MID LOD"
                }
            }

            ClientPlatform.IOS_NATIVE, ClientPlatform.ANDROID_NATIVE -> {
                when {
                    profile.preferArMode ->
                        LodTier.MID to "Mobile AR real-time tracking — selecting MID LOD for stable 60fps"
                    profile.ramGb >= 6.0 ->
                        LodTier.MID to "Flagship mobile (${profile.ramGb}GB RAM) — selecting MID LOD"
                    else ->
                        LodTier.LOW to "Entry/mid mobile (${profile.ramGb}GB RAM) — selecting LOW LOD"
                }
            }
        }
    }

    fun resolveAsset(obj: SceneObject, requestedTier: LodTier): LodAsset? {
        obj.lods[requestedTier]?.let { return it }
        val fallbackOrder = when (requestedTier) {
            LodTier.HIGH -> listOf(LodTier.MID, LodTier.LOW)
            LodTier.MID -> listOf(LodTier.LOW, LodTier.HIGH)
            LodTier.LOW -> listOf(LodTier.MID, LodTier.HIGH)
        }
        for (tier in fallbackOrder) {
            obj.lods[tier]?.let { return it }
        }
        return null
    }

    fun evaluateSceneBudget(
        manifest: SceneManifest,
        profile: DeviceProfile,
        manualOverride: LodTier? = null,
    ): LodRenderBudget {
        val (tier, reason) = if (manualOverride != null) {
            manualOverride to "Manual user override: ${manualOverride.name}"
        } else {
            recommendTier(profile)
        }

        var tris = 0
        var bytes = 0L
        var highBytes = 0L
        for (obj in manifest.objects) {
            val chosen = resolveAsset(obj, tier)
            if (chosen != null) {
                tris += chosen.triangles
                bytes += chosen.sizeBytes
            }
            highBytes += obj.lods[LodTier.HIGH]?.sizeBytes ?: 0L
        }

        val savingsPct = if (highBytes > 0L) {
            val raw = (1.0 - bytes.toDouble() / highBytes.toDouble()) * 100.0
            kotlin.math.round(raw * 10.0) / 10.0
        } else {
            0.0
        }

        return LodRenderBudget(
            selectedTier = tier,
            totalTriangles = tris,
            totalBytes = bytes,
            savingsVsHighPct = savingsPct,
            reason = reason,
        )
    }
}
