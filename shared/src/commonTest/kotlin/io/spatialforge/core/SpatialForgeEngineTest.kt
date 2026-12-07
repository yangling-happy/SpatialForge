package io.spatialforge.core

import io.spatialforge.core.editor.AddObjectCommand
import io.spatialforge.core.editor.ChangeLightingCommand
import io.spatialforge.core.editor.SceneCommandStack
import io.spatialforge.core.editor.TransformObjectCommand
import io.spatialforge.core.math.AABB3D
import io.spatialforge.core.math.Mat4
import io.spatialforge.core.math.Quat
import io.spatialforge.core.math.Ray3D
import io.spatialforge.core.math.Vec3f
import io.spatialforge.core.model.BoundingBox3D
import io.spatialforge.core.model.LightingPreset
import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SceneObject
import io.spatialforge.core.model.Transform3D
import io.spatialforge.core.model.Vec3
import io.spatialforge.core.spatial.BvhSpatialIndex
import io.spatialforge.core.telemetry.FrameProfiler
import kotlin.math.abs
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class SpatialForgeEngineTest {

    @Test
    fun math3dQuaternionAndTrsMatrixTransformAccurately() {
        val rot90Y = Quat.fromEulerDegrees(0f, 90f, 0f)
        val rotated = rot90Y.rotate(Vec3f(1f, 0f, 0f))
        assertTrue(abs(rotated.x) < 1e-4f)
        assertTrue(abs(rotated.z + 1f) < 1e-4f)

        val trs = Mat4.trs(Vec3f(2f, 3f, 4f), Quat.IDENTITY, Vec3f(2f, 2f, 2f))
        val p = trs.transformPoint(Vec3f(1f, 1f, 1f))
        assertEquals(Vec3f(4f, 5f, 6f), p)

        val midQ = Quat.IDENTITY.slerp(rot90Y, 0.5f)
        assertTrue(abs(midQ.length() - 1f) < 1e-4f)
    }

    @Test
    fun bvhSpatialIndexRaycastsClosestObjectAndQueriesRadius() {
        val manifest = SceneManifest(
            sceneId = "bvh_test",
            title = "BVH Test",
            prompt = "test",
            objects = listOf(
                SceneObject(
                    id = "front_helmet",
                    name = "Helmet",
                    category = "helmet",
                    transform = Transform3D(position = Vec3(0.0, 0.0, 1.0)),
                    bbox = BoundingBox3D(0.5, 0.5, 0.5),
                ),
                SceneObject(
                    id = "rear_camera",
                    name = "Camera",
                    category = "camera",
                    transform = Transform3D(position = Vec3(0.0, 0.0, -1.5)),
                    bbox = BoundingBox3D(0.5, 0.5, 0.5),
                ),
            ),
        )

        val bvh = BvhSpatialIndex.fromScene(manifest)
        assertEquals(2, bvh.entryCount)

        val ray = Ray3D(origin = Vec3f(0f, 0.25f, 3f), direction = Vec3f(0f, 0f, -1f))
        val hit = bvh.raycast(ray)
        assertNotNull(hit)
        assertEquals("front_helmet", hit.objectId)
        assertTrue(hit.distance in 1.7f..1.8f)

        val nearby = bvh.queryWithinRadius(Vec3f(0f, 0.25f, -1.5f), 0.6f)
        assertEquals(listOf("rear_camera"), nearby)

        val miss = AABB3D(Vec3f(10f, 10f, 10f), Vec3f(11f, 11f, 11f))
        assertTrue(bvh.queryOverlapping(miss).isEmpty())
    }

    @Test
    fun sceneCommandStackSupportsUndoRedoAcrossMutations() {
        val baseObj = SceneObject(
            id = "helmet",
            name = "Recon Helmet",
            category = "helmet",
            transform = Transform3D(position = Vec3(0.0, 0.76, 0.0)),
            bbox = BoundingBox3D(0.4, 0.4, 0.4),
        )
        var scene = SceneManifest(
            sceneId = "editor_test",
            title = "Editor",
            prompt = "test",
            lighting = LightingPreset.CYBERPUNK,
            objects = listOf(baseObj),
        )

        val stack = SceneCommandStack()
        val moved = Transform3D(position = Vec3(0.5, 0.76, -0.2))
        scene = stack.execute(scene, TransformObjectCommand("helmet", baseObj.transform, moved))
        scene = stack.execute(scene, ChangeLightingCommand(LightingPreset.CYBERPUNK, LightingPreset.MARS_ORBIT))

        val extra = baseObj.copy(id = "lantern", name = "Lantern")
        scene = stack.execute(scene, AddObjectCommand(extra))
        assertEquals(2, scene.objects.size)
        assertEquals(LightingPreset.MARS_ORBIT, scene.lighting)

        scene = stack.undo(scene)
        assertEquals(1, scene.objects.size)
        scene = stack.undo(scene)
        assertEquals(LightingPreset.CYBERPUNK, scene.lighting)
        scene = stack.undo(scene)
        assertEquals(0.0, scene.objects.first().transform.position.x)

        scene = stack.redo(scene)
        assertEquals(0.5, scene.objects.first().transform.position.x)
        assertTrue(stack.canRedo)
    }

    @Test
    fun frameProfilerTriggersAdaptiveDowngradeOnThermalSpike() {
        val profiler = FrameProfiler(windowSize = 60, downgradeThresholdP95Ms = 20.0)
        repeat(40) { profiler.recordFrameMs(14.5) }
        val smooth = profiler.snapshot(LodTier.HIGH)
        assertNull(smooth.recommendedDowngrade)
        assertTrue(smooth.estimatedFps > 60.0)

        repeat(35) { profiler.recordFrameMs(28.0) }
        val spiked = profiler.snapshot(LodTier.HIGH)
        assertEquals(LodTier.MID, spiked.recommendedDowngrade)
        assertTrue(spiked.p95FrameMs >= 28.0)
    }
}
