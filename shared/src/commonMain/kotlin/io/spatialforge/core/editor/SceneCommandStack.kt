package io.spatialforge.core.editor

import io.spatialforge.core.model.LightingPreset
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SceneObject
import io.spatialforge.core.model.Transform3D

/**
 * Command-pattern reversible scene graph mutations powering Undo/Redo
 * across PC Studio, Android, and iOS clients.
 */
interface SceneCommand {
    val description: String
    fun apply(scene: SceneManifest): SceneManifest
    fun revert(scene: SceneManifest): SceneManifest
}

data class TransformObjectCommand(
    val objectId: String,
    val previous: Transform3D,
    val updated: Transform3D,
) : SceneCommand {
    override val description: String = "Transform '$objectId'"

    override fun apply(scene: SceneManifest): SceneManifest = scene.copy(
        objects = scene.objects.map { obj ->
            if (obj.id == objectId) obj.copy(transform = updated) else obj
        }
    )

    override fun revert(scene: SceneManifest): SceneManifest = scene.copy(
        objects = scene.objects.map { obj ->
            if (obj.id == objectId) obj.copy(transform = previous) else obj
        }
    )
}

data class AddObjectCommand(
    val obj: SceneObject,
) : SceneCommand {
    override val description: String = "Add '${obj.name}'"

    override fun apply(scene: SceneManifest): SceneManifest =
        scene.copy(objects = scene.objects + obj)

    override fun revert(scene: SceneManifest): SceneManifest =
        scene.copy(objects = scene.objects.filterNot { it.id == obj.id })
}

data class RemoveObjectCommand(
    val obj: SceneObject,
) : SceneCommand {
    override val description: String = "Remove '${obj.name}'"

    override fun apply(scene: SceneManifest): SceneManifest =
        scene.copy(objects = scene.objects.filterNot { it.id == obj.id })

    override fun revert(scene: SceneManifest): SceneManifest =
        scene.copy(objects = scene.objects + obj)
}

data class ChangeLightingCommand(
    val previous: LightingPreset,
    val updated: LightingPreset,
) : SceneCommand {
    override val description: String = "Lighting -> ${updated.name}"

    override fun apply(scene: SceneManifest): SceneManifest = scene.copy(lighting = updated)
    override fun revert(scene: SceneManifest): SceneManifest = scene.copy(lighting = previous)
}

class SceneCommandStack(
    private val maxDepth: Int = 64,
) {
    private val undoStack = ArrayDeque<SceneCommand>()
    private val redoStack = ArrayDeque<SceneCommand>()

    val canUndo: Boolean get() = undoStack.isNotEmpty()
    val canRedo: Boolean get() = redoStack.isNotEmpty()
    val undoDepth: Int get() = undoStack.size
    val redoDepth: Int get() = redoStack.size

    fun execute(scene: SceneManifest, command: SceneCommand): SceneManifest {
        val next = command.apply(scene)
        undoStack.addLast(command)
        while (undoStack.size > maxDepth) {
            undoStack.removeFirst()
        }
        redoStack.clear()
        return next
    }

    fun undo(scene: SceneManifest): SceneManifest {
        val cmd = undoStack.removeLastOrNull() ?: return scene
        redoStack.addLast(cmd)
        return cmd.revert(scene)
    }

    fun redo(scene: SceneManifest): SceneManifest {
        val cmd = redoStack.removeLastOrNull() ?: return scene
        undoStack.addLast(cmd)
        return cmd.apply(scene)
    }

    fun clear() {
        undoStack.clear()
        redoStack.clear()
    }
}
