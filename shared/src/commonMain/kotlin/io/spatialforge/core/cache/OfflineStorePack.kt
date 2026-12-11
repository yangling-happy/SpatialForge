package io.spatialforge.core.cache

import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.SceneManifest
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlin.math.roundToInt

@Serializable
data class OfflineAssetEntry(
    val url: String,
    @SerialName("size_bytes") val sizeBytes: Long,
    val sha256: String,
    val tier: LodTier? = null,
    val kind: String = "glb",
)

@Serializable
data class OfflineStorePackPlan(
    @SerialName("scene_id") val sceneId: String,
    val tiers: List<LodTier>,
    val entries: List<OfflineAssetEntry>,
    @SerialName("total_bytes") val totalBytes: Long,
    @SerialName("high_reference_bytes") val highReferenceBytes: Long,
    @SerialName("savings_vs_high_pct") val savingsVsHighPct: Double,
    @SerialName("weak_signal_ready") val weakSignalReady: Boolean,
)

@Serializable
data class OfflinePackValidation(
    val valid: Boolean,
    @SerialName("missing_urls") val missingUrls: List<String>,
    @SerialName("mismatched_urls") val mismatchedUrls: List<String>,
)

/**
 * Computes offline store cache pack manifests, payload budgets, and SHA-256 integrity checks
 * identically across PWA Web, Android Filament, and iOS RealityKit clients.
 */
object OfflineStorePack {

    private const val MANIFEST_ESTIMATED_BYTES = 16_384L
    private const val WEAK_SIGNAL_BUDGET_BYTES = 800L * 1024L

    fun plan(
        manifest: SceneManifest,
        includeTiers: Set<LodTier> = setOf(LodTier.LOW),
    ): OfflineStorePackPlan {
        val tiersOrdered = listOf(LodTier.LOW, LodTier.MID, LodTier.HIGH).filter { it in includeTiers }
        val effectiveTiers = tiersOrdered.ifEmpty { listOf(LodTier.LOW) }

        val entries = mutableListOf(
            OfflineAssetEntry(
                url = "scenes/${manifest.sceneId}/scene.json",
                sizeBytes = MANIFEST_ESTIMATED_BYTES,
                sha256 = "",
                tier = null,
                kind = "manifest",
            ),
        )

        var totalBytes = MANIFEST_ESTIMATED_BYTES
        var highRefBytes = 0L

        for (obj in manifest.objects) {
            highRefBytes += obj.lods[LodTier.HIGH]?.sizeBytes ?: 0L
            for (tier in effectiveTiers) {
                val asset = obj.lods[tier] ?: continue
                entries += OfflineAssetEntry(
                    url = asset.url,
                    sizeBytes = asset.sizeBytes,
                    sha256 = asset.sha256,
                    tier = tier,
                    kind = "glb",
                )
                totalBytes += asset.sizeBytes
            }
        }

        for (kf in manifest.sourceKeyframes) {
            if (kf.imageUrl.isNotBlank()) {
                entries += OfflineAssetEntry(
                    url = kf.imageUrl,
                    sizeBytes = 24_576L,
                    sha256 = "",
                    tier = null,
                    kind = "keyframe",
                )
                totalBytes += 24_576L
            }
        }

        val savingsPct = if (highRefBytes > 0L) {
            val raw = (1.0 - (totalBytes.toDouble() / highRefBytes.toDouble())) * 100.0
            (raw.coerceAtLeast(0.0) * 10.0).roundToInt() / 10.0
        } else {
            0.0
        }

        return OfflineStorePackPlan(
            sceneId = manifest.sceneId,
            tiers = effectiveTiers,
            entries = entries,
            totalBytes = totalBytes,
            highReferenceBytes = highRefBytes,
            savingsVsHighPct = savingsPct,
            weakSignalReady = totalBytes <= WEAK_SIGNAL_BUDGET_BYTES,
        )
    }

    fun validate(
        packPlan: OfflineStorePackPlan,
        downloadedChecksums: Map<String, String>,
    ): OfflinePackValidation {
        val missing = mutableListOf<String>()
        val mismatched = mutableListOf<String>()
        for (entry in packPlan.entries) {
            val actual = downloadedChecksums[entry.url]
            if (actual == null) {
                missing += entry.url
            } else if (entry.sha256.isNotEmpty() && !actual.equals(entry.sha256, ignoreCase = true)) {
                mismatched += entry.url
            }
        }
        return OfflinePackValidation(
            valid = missing.isEmpty() && mismatched.isEmpty(),
            missingUrls = missing,
            mismatchedUrls = mismatched,
        )
    }
}
