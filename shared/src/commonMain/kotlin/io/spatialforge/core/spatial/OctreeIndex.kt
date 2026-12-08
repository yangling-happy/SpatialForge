package io.spatialforge.core.spatial

import io.spatialforge.core.math.AABB3D
import io.spatialforge.core.math.Vec3f

data class OctreeEntry(
    val id: String,
    val bounds: AABB3D,
)

data class OctreeStats(
    val totalNodes: Int,
    val maxDepthReached: Int,
    val totalEntries: Int,
)

/**
 * Dynamic 3D spatial Octree index for real-time object insertion, proximity lookups,
 * and regional invalidation during interactive editing.
 */
class OctreeIndex(
    val worldBounds: AABB3D,
    private val maxEntriesPerNode: Int = 4,
    private val maxDepth: Int = 6,
) {
    private class Node(
        val bounds: AABB3D,
        val depth: Int,
    ) {
        val entries = mutableListOf<OctreeEntry>()
        var children: Array<Node>? = null
    }

    private val root = Node(worldBounds, 0)
    private var entryCount = 0

    fun insert(id: String, bounds: AABB3D): Boolean {
        if (!worldBounds.overlaps(bounds)) return false
        insertInto(root, OctreeEntry(id, bounds))
        entryCount++
        return true
    }

    fun queryRange(range: AABB3D): Set<String> {
        val out = LinkedHashSet<String>()
        queryNode(root, range, out)
        return out
    }

    fun stats(): OctreeStats {
        var nodes = 0
        var deepest = 0
        fun walk(n: Node) {
            nodes++
            if (n.depth > deepest) deepest = n.depth
            n.children?.forEach { walk(it) }
        }
        walk(root)
        return OctreeStats(nodes, deepest, entryCount)
    }

    private fun insertInto(node: Node, entry: OctreeEntry) {
        val kids = node.children
        if (kids != null) {
            val childIdx = singleContainingChild(kids, entry.bounds)
            if (childIdx >= 0) {
                insertInto(kids[childIdx], entry)
                return
            }
            node.entries += entry
            return
        }

        node.entries += entry
        if (node.entries.size > maxEntriesPerNode && node.depth < maxDepth) {
            subdivide(node)
        }
    }

    private fun subdivide(node: Node) {
        val c = node.bounds.center
        val min = node.bounds.min
        val max = node.bounds.max
        val d = node.depth + 1

        val kids = Array(8) { idx ->
            val xLo = if ((idx and 1) == 0) min.x else c.x
            val xHi = if ((idx and 1) == 0) c.x else max.x
            val yLo = if ((idx and 2) == 0) min.y else c.y
            val yHi = if ((idx and 2) == 0) c.y else max.y
            val zLo = if ((idx and 4) == 0) min.z else c.z
            val zHi = if ((idx and 4) == 0) c.z else max.z
            Node(AABB3D(Vec3f(xLo, yLo, zLo), Vec3f(xHi, yHi, zHi)), d)
        }
        node.children = kids

        val kept = mutableListOf<OctreeEntry>()
        for (e in node.entries) {
            val idx = singleContainingChild(kids, e.bounds)
            if (idx >= 0) {
                insertInto(kids[idx], e)
            } else {
                kept += e
            }
        }
        node.entries.clear()
        node.entries.addAll(kept)
    }

    private fun singleContainingChild(kids: Array<Node>, box: AABB3D): Int {
        var found = -1
        for (i in kids.indices) {
            val kb = kids[i].bounds
            val contains =
                box.min.x >= kb.min.x && box.max.x <= kb.max.x &&
                    box.min.y >= kb.min.y && box.max.y <= kb.max.y &&
                    box.min.z >= kb.min.z && box.max.z <= kb.max.z
            if (contains) {
                if (found != -1) return -1
                found = i
            }
        }
        return found
    }

    private fun queryNode(node: Node, range: AABB3D, out: MutableSet<String>) {
        if (!node.bounds.overlaps(range)) return
        for (e in node.entries) {
            if (e.bounds.overlaps(range)) {
                out += e.id
            }
        }
        node.children?.forEach { queryNode(it, range, out) }
    }
}
