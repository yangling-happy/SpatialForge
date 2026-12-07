package io.spatialforge.core.spatial

import io.spatialforge.core.model.CameraFocusTarget
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SceneObject
import io.spatialforge.core.model.Vec3
import kotlin.math.max
import kotlin.math.round

/**
 * On-device natural-language 3D spatial focus engine (zero cloud latency, 100% offline).
 *
 * Matches English & Chinese queries ("看看机械键盘", "zoom to mars globe") against
 * scene object metadata & tags and computes an optimal 3D orbit camera pose.
 */
object SpatialFocusEngine {

    fun focus(manifest: SceneManifest, query: String): CameraFocusTarget? {
        if (manifest.objects.isEmpty()) return null
        val q = query.trim().lowercase()
        if (q.isEmpty()) return buildTarget(manifest.objects.first(), 0.0)

        var bestObj = manifest.objects.first()
        var bestScore = -1.0

        for (obj in manifest.objects) {
            val score = scoreObject(obj, q)
            if (score > bestScore) {
                bestScore = score
                bestObj = obj
            }
        }
        return buildTarget(bestObj, max(0.0, bestScore))
    }

    private fun scoreObject(obj: SceneObject, queryLower: String): Double {
        var score = 0.0
        val haystack = buildString {
            append(obj.id).append(' ')
            append(obj.name).append(' ')
            append(obj.category).append(' ')
            append(obj.description).append(' ')
            obj.tags.forEach { append(it).append(' ') }
        }.lowercase()

        if (haystack.contains(queryLower)) {
            score += 4.0
        }
        for (tag in obj.tags) {
            val t = tag.lowercase()
            if (t.isNotEmpty() && (queryLower.contains(t) || t.contains(queryLower))) {
                score += 3.5
            }
        }
        val tokens = queryLower.split(' ', ',', '，', '。', '、', '的', '到', '看')
            .filter { it.length >= 2 }
        for (tok in tokens) {
            if (haystack.contains(tok)) {
                score += 1.5
            }
        }
        return score
    }

    private fun buildTarget(obj: SceneObject, score: Double): CameraFocusTarget {
        val pos = obj.transform.position
        val centerY = pos.y + obj.bbox.height * 0.52
        val radius = max(obj.bbox.width, max(obj.bbox.height, obj.bbox.depth))
        val dist = max(0.85, radius * 2.2)

        val target = Vec3(
            x = round3(pos.x),
            y = round3(centerY),
            z = round3(pos.z),
        )
        val cameraPos = Vec3(
            x = round3(pos.x + dist * 0.55),
            y = round3(centerY + dist * 0.42),
            z = round3(pos.z + dist * 0.85),
        )

        return CameraFocusTarget(
            objectId = obj.id,
            objectName = obj.name,
            score = round3(score),
            target = target,
            cameraPosition = cameraPos,
            explanation = "Focused '${obj.name}' (${obj.category}) at (${target.x}, ${target.y}, ${target.z})",
        )
    }

    private fun round3(v: Double): Double = round(v * 1000.0) / 1000.0
}
