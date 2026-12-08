package io.spatialforge.core.spatial

import io.spatialforge.core.math.AABB3D
import io.spatialforge.core.math.Mat4
import io.spatialforge.core.math.Vec3f
import io.spatialforge.core.model.SceneManifest
import kotlin.math.sqrt

data class Plane3D(
    val a: Float,
    val b: Float,
    val c: Float,
    val d: Float,
) {
    fun normalized(): Plane3D {
        val len = sqrt(a * a + b * b + c * c)
        return if (len > 1e-6f) Plane3D(a / len, b / len, c / len, d / len) else this
    }

    fun signedDistance(p: Vec3f): Float = a * p.x + b * p.y + c * p.z + d
}

/**
 * Gribb-Hartmann 6-plane camera frustum extractor & AABB visibility culler
 * shared across Android Filament, iOS RealityKit, and PC/Web viewports.
 */
class Frustum(
    val planes: List<Plane3D>,
) {
    fun intersectsAabb(box: AABB3D): Boolean {
        for (plane in planes) {
            // Compute positive vertex (p-vertex) along plane normal
            val px = if (plane.a >= 0f) box.max.x else box.min.x
            val py = if (plane.b >= 0f) box.max.y else box.min.y
            val pz = if (plane.c >= 0f) box.max.z else box.min.z
            if (plane.signedDistance(Vec3f(px, py, pz)) < 0f) {
                return false
            }
        }
        return true
    }

    fun cullSceneObjects(manifest: SceneManifest): List<String> =
        manifest.objects
            .filter { obj -> intersectsAabb(BvhSpatialIndex.computeWorldAabb(obj)) }
            .map { it.id }

    companion object {
        /** Extract 6 inward-facing planes from a column-major View-Projection matrix. */
        fun fromViewProjection(vp: Mat4): Frustum {
            fun row(r: Int): FloatArray = floatArrayOf(vp[0, r], vp[1, r], vp[2, r], vp[3, r])
            val r0 = row(0)
            val r1 = row(1)
            val r2 = row(2)
            val r3 = row(3)

            fun combine(u: FloatArray, v: FloatArray, sign: Float): Plane3D =
                Plane3D(
                    a = u[0] + sign * v[0],
                    b = u[1] + sign * v[1],
                    c = u[2] + sign * v[2],
                    d = u[3] + sign * v[3],
                ).normalized()

            return Frustum(
                listOf(
                    combine(r3, r0, +1f), // Left
                    combine(r3, r0, -1f), // Right
                    combine(r3, r1, +1f), // Bottom
                    combine(r3, r1, -1f), // Top
                    combine(r3, r2, +1f), // Near
                    combine(r3, r2, -1f), // Far
                )
            )
        }
    }
}
