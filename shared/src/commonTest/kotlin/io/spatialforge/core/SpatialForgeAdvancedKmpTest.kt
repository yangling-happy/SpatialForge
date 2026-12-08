package io.spatialforge.core

import io.spatialforge.core.ai.EdgeSpatialPromptBuilder
import io.spatialforge.core.math.AABB3D
import io.spatialforge.core.math.Mat4
import io.spatialforge.core.math.Vec3f
import io.spatialforge.core.model.BoundingBox3D
import io.spatialforge.core.model.LightingPreset
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SceneObject
import io.spatialforge.core.model.Transform3D
import io.spatialforge.core.model.Vec3
import io.spatialforge.core.spatial.Frustum
import io.spatialforge.core.spatial.OctreeIndex
import io.spatialforge.core.sync.SceneDiffEngine
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

class SpatialForgeAdvancedKmpTest {

    @Test
    fun frustumCullingSeparatesVisibleAndBehindCameraObjects() {
        val view = Mat4.lookAt(eye = Vec3f(0f, 1.5f, 3.0f), target = Vec3f(0f, 0.8f, 0f))
        val proj = Mat4.perspective(fovYDeg = 45f, aspect = 16f / 9f, near = 0.1f, far = 20f)
        val frustum = Frustum.fromViewProjection(proj * view)

        val scene = SceneManifest(
            sceneId = "frustum_test",
            title = "Frustum",
            prompt = "test",
            objects = listOf(
                SceneObject(
                    id = "visible_camera",
                    name = "Camera",
                    category = "camera",
                    transform = Transform3D(position = Vec3(0.0, 0.75, 0.0)),
                    bbox = BoundingBox3D(0.5, 0.5, 0.5),
                ),
                SceneObject(
                    id = "behind_camera",
                    name = "Behind",
                    category = "crate",
                    transform = Transform3D(position = Vec3(0.0, 0.0, 8.0)),
                    bbox = BoundingBox3D(0.5, 0.5, 0.5),
                ),
            ),
        )

        val visible = frustum.cullSceneObjects(scene)
        assertEquals(listOf("visible_camera"), visible)
    }

    @Test
    fun octreeSubdividesAndQueriesSpatialRegionsAccurately() {
        val octree = OctreeIndex(
            worldBounds = AABB3D(Vec3f(-5f, 0f, -5f), Vec3f(5f, 5f, 5f)),
            maxEntriesPerNode = 2,
            maxDepth = 4,
        )
        for (i in 0 until 8) {
            val x = -3.5f + i * 0.9f
            assertTrue(
                octree.insert(
                    "obj_$i",
                    AABB3D(Vec3f(x, 0.1f, -0.2f), Vec3f(x + 0.3f, 0.5f, 0.2f)),
                )
            )
        }
        val stats = octree.stats()
        assertEquals(8, stats.totalEntries)
        assertTrue(stats.totalNodes > 1)

        val hits = octree.queryRange(AABB3D(Vec3f(-4.0f, 0f, -1f), Vec3f(-2.0f, 1f, 1f)))
        assertTrue("obj_0" in hits)
        assertTrue("obj_1" in hits)
        assertFalse("obj_7" in hits)
    }

    @Test
    fun sceneDiffAndPatchRoundTripsCleanly() {
        val objA = SceneObject(
            id = "a",
            name = "A",
            category = "table",
            transform = Transform3D(position = Vec3(0.0, 0.0, 0.0)),
            bbox = BoundingBox3D(2.0, 0.75, 0.9),
        )
        val objB = SceneObject(
            id = "b",
            name = "B",
            category = "camera",
            transform = Transform3D(position = Vec3(0.1, 0.75, 0.0)),
            bbox = BoundingBox3D(0.4, 0.4, 0.4),
        )
        val objC = SceneObject(
            id = "c",
            name = "C",
            category = "lantern",
            transform = Transform3D(position = Vec3(0.8, 0.75, 0.0)),
            bbox = BoundingBox3D(0.3, 0.5, 0.3),
        )

        val v1 = SceneManifest("s1", "V1", "p", LightingPreset.STUDIO, objects = listOf(objA, objB))
        val v2 = SceneManifest(
            "s1",
            "V1",
            "p",
            LightingPreset.MARS_ORBIT,
            objects = listOf(objA.copy(transform = Transform3D(position = Vec3(0.5, 0.0, 0.0))), objC),
        )

        val patch = SceneDiffEngine.diff(v1, v2)
        assertFalse(patch.isEmpty)
        assertEquals(LightingPreset.MARS_ORBIT, patch.lighting)
        assertEquals(listOf("b"), patch.removedIds)
        assertEquals(listOf("c"), patch.added.map { it.id })
        assertEquals(1, patch.transformUpdates.size)

        val patched = SceneDiffEngine.apply(v1, patch)
        assertEquals(v2.lighting, patched.lighting)
        assertEquals(v2.objects.map { it.id }.toSet(), patched.objects.map { it.id }.toSet())
        assertEquals(0.5, patched.objects.first { it.id == "a" }.transform.position.x)
    }

    @Test
    fun edgePromptBuilderExtractsFencedJsonManifest() {
        val prompt = EdgeSpatialPromptBuilder.buildChatMlPrompt("Milanese design studio")
        assertTrue(prompt.contains("<|im_start|>user"))
        assertTrue(prompt.contains("Milanese design studio"))

        val fenced = """
            Here is your scene:
            ```json
            {"scene_id":"edge_01","title":"Edge Studio","prompt":"studio","lighting":"studio","objects":[]}
            ```
        """.trimIndent()
        val parsed = EdgeSpatialPromptBuilder.extractAndParseManifest(fenced)
        assertNotNull(parsed)
        assertEquals("edge_01", parsed.sceneId)
    }
}
