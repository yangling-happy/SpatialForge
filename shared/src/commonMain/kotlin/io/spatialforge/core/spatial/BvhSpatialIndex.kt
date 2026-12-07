package io.spatialforge.core.spatial

import io.spatialforge.core.math.AABB3D
import io.spatialforge.core.math.Ray3D
import io.spatialforge.core.math.Vec3f
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.SceneObject
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

data class SpatialHit(
    val objectId: String,
    val distance: Float,
    val hitPoint: Vec3f,
    val bounds: AABB3D,
)

/**
 * Bounding Volume Hierarchy (BVH) acceleration tree for O(log N) 3D raycasting,
 * range queries, and spatial collision culling across Android, iOS, JVM, and JS.
 */
class BvhSpatialIndex private constructor(
    private val root: Node?,
    val entryCount: Int,
) {
    private sealed class Node {
        abstract val bounds: AABB3D

        data class Leaf(
            override val bounds: AABB3D,
            val objectId: String,
        ) : Node()

        data class Branch(
            override val bounds: AABB3D,
            val left: Node,
            val right: Node,
        ) : Node()
    }

    fun raycast(ray: Ray3D, maxDistance: Float = Float.POSITIVE_INFINITY): SpatialHit? {
        val r = root ?: return null
        var bestDist = maxDistance
        var bestHit: SpatialHit? = null

        fun traverse(node: Node) {
            val t = node.bounds.intersectRay(ray, bestDist) ?: return
            if (t >= bestDist) return
            when (node) {
                is Node.Leaf -> {
                    bestDist = t
                    bestHit = SpatialHit(
                        objectId = node.objectId,
                        distance = t,
                        hitPoint = ray.at(t),
                        bounds = node.bounds,
                    )
                }

                is Node.Branch -> {
                    val tL = node.left.bounds.intersectRay(ray, bestDist)
                    val tR = node.right.bounds.intersectRay(ray, bestDist)
                    if (tL != null && tR != null) {
                        if (tL <= tR) {
                            traverse(node.left)
                            traverse(node.right)
                        } else {
                            traverse(node.right)
                            traverse(node.left)
                        }
                    } else if (tL != null) {
                        traverse(node.left)
                    } else if (tR != null) {
                        traverse(node.right)
                    }
                }
            }
        }

        traverse(r)
        return bestHit
    }

    fun queryOverlapping(queryBounds: AABB3D): List<String> {
        val r = root ?: return emptyList()
        val hits = mutableListOf<String>()

        fun visit(node: Node) {
            if (!node.bounds.overlaps(queryBounds)) return
            when (node) {
                is Node.Leaf -> hits += node.objectId
                is Node.Branch -> {
                    visit(node.left)
                    visit(node.right)
                }
            }
        }

        visit(r)
        return hits
    }

    fun queryWithinRadius(center: Vec3f, radius: Float): List<String> {
        val rVec = Vec3f(radius, radius, radius)
        return queryOverlapping(AABB3D(center - rVec, center + rVec))
    }

    companion object {
        fun fromScene(manifest: SceneManifest): BvhSpatialIndex {
            val leaves = manifest.objects.map { obj ->
                Node.Leaf(bounds = computeWorldAabb(obj), objectId = obj.id)
            }
            return BvhSpatialIndex(buildNode(leaves), leaves.size)
        }

        fun computeWorldAabb(obj: SceneObject): AABB3D {
            val rad = obj.transform.rotationDeg.y * kotlin.math.PI / 180.0
            val c = abs(cos(rad)).toFloat()
            val s = abs(sin(rad)).toFloat()
            val sx = (obj.bbox.width * abs(obj.transform.scale.x)).toFloat()
            val sy = (obj.bbox.height * abs(obj.transform.scale.y)).toFloat()
            val sz = (obj.bbox.depth * abs(obj.transform.scale.z)).toFloat()
            val hx = 0.5f * (sx * c + sz * s)
            val hz = 0.5f * (sx * s + sz * c)
            val px = obj.transform.position.x.toFloat()
            val py = obj.transform.position.y.toFloat()
            val pz = obj.transform.position.z.toFloat()
            return AABB3D(
                min = Vec3f(px - hx, py, pz - hz),
                max = Vec3f(px + hx, py + sy, pz + hz),
            )
        }

        private fun buildNode(items: List<Node.Leaf>): Node? {
            if (items.isEmpty()) return null
            if (items.size == 1) return items.first()

            var combined = items.first().bounds
            for (i in 1 until items.size) {
                combined = combined.union(items[i].bounds)
            }

            // Split along the longest extent axis at spatial median
            val ext = combined.extents
            val axis = when {
                ext.x >= ext.y && ext.x >= ext.z -> 0
                ext.y >= ext.z -> 1
                else -> 2
            }
            val sorted = items.sortedBy { it.bounds.center.component(axis) }
            val mid = sorted.size / 2
            val left = buildNode(sorted.subList(0, mid))!!
            val right = buildNode(sorted.subList(mid, sorted.size))!!
            return Node.Branch(bounds = left.bounds.union(right.bounds), left = left, right = right)
        }
    }
}
