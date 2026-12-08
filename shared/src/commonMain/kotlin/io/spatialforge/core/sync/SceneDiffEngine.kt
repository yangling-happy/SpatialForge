package io.spatialforge.core.sync

import io.spatialforge.core.model.LightingPreset
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SceneObject
import io.spatialforge.core.model.Transform3D
import kotlinx.serialization.Serializable

@Serializable
data class TransformUpdate(
    val objectId: String,
    val transform: Transform3D,
)

/**
 * Compact incremental delta between two SceneManifest revisions for low-bandwidth
 * multi-device sync (PC Studio <-> Android Filament <-> iOS RealityKit).
 */
@Serializable
data class ScenePatch(
    val sceneId: String,
    val lighting: LightingPreset? = null,
    val added: List<SceneObject> = emptyList(),
    val removedIds: List<String> = emptyList(),
    val transformUpdates: List<TransformUpdate> = emptyList(),
) {
    val isEmpty: Boolean
        get() = lighting == null && added.isEmpty() && removedIds.isEmpty() && transformUpdates.isEmpty()
}

object SceneDiffEngine {

    fun diff(previous: SceneManifest, next: SceneManifest): ScenePatch {
        val prevById = previous.objects.associateBy { it.id }
        val nextById = next.objects.associateBy { it.id }

        val added = next.objects.filter { it.id !in prevById }
        val removed = previous.objects.filter { it.id !in nextById }.map { it.id }
        val transforms = mutableListOf<TransformUpdate>()

        for (nextObj in next.objects) {
            val prevObj = prevById[nextObj.id] ?: continue
            if (prevObj.transform != nextObj.transform) {
                transforms += TransformUpdate(nextObj.id, nextObj.transform)
            }
        }

        return ScenePatch(
            sceneId = next.sceneId,
            lighting = if (previous.lighting != next.lighting) next.lighting else null,
            added = added,
            removedIds = removed,
            transformUpdates = transforms,
        )
    }

    fun apply(base: SceneManifest, patch: ScenePatch): SceneManifest {
        if (patch.isEmpty) return base
        val removedSet = patch.removedIds.toSet()
        val transformMap = patch.transformUpdates.associateBy { it.objectId }

        val updatedExisting = base.objects
            .filterNot { it.id in removedSet }
            .map { obj ->
                val update = transformMap[obj.id]
                if (update != null) obj.copy(transform = update.transform) else obj
            }

        return base.copy(
            lighting = patch.lighting ?: base.lighting,
            objects = updatedExisting + patch.added,
        )
    }
}
