package io.spatialforge.core.math

import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.math.tan

/**
 * Pure-Kotlin 3D linear algebra & computational geometry kernel shared across
 * Android, iOS, JVM, and JS/Web targets.
 */
data class Vec3f(
    val x: Float = 0f,
    val y: Float = 0f,
    val z: Float = 0f,
) {
    operator fun plus(o: Vec3f) = Vec3f(x + o.x, y + o.y, z + o.z)
    operator fun minus(o: Vec3f) = Vec3f(x - o.x, y - o.y, z - o.z)
    operator fun times(s: Float) = Vec3f(x * s, y * s, z * s)
    operator fun div(s: Float) = Vec3f(x / s, y / s, z / s)
    operator fun unaryMinus() = Vec3f(-x, -y, -z)

    fun dot(o: Vec3f): Float = x * o.x + y * o.y + z * o.z

    fun cross(o: Vec3f): Vec3f = Vec3f(
        y * o.z - z * o.y,
        z * o.x - x * o.z,
        x * o.y - y * o.x,
    )

    fun lengthSquared(): Float = x * x + y * y + z * z
    fun length(): Float = sqrt(lengthSquared())

    fun normalized(): Vec3f {
        val len = length()
        return if (len > 1e-6f) this / len else ZERO
    }

    fun distanceTo(o: Vec3f): Float = (this - o).length()

    fun lerp(target: Vec3f, t: Float): Vec3f {
        val clamped = t.coerceIn(0f, 1f)
        return Vec3f(
            x + (target.x - x) * clamped,
            y + (target.y - y) * clamped,
            z + (target.z - z) * clamped,
        )
    }

    fun component(axis: Int): Float = when (axis) {
        0 -> x
        1 -> y
        else -> z
    }

    companion object {
        val ZERO = Vec3f(0f, 0f, 0f)
        val ONE = Vec3f(1f, 1f, 1f)
        val UP = Vec3f(0f, 1f, 0f)
        val FORWARD = Vec3f(0f, 0f, -1f)
        val RIGHT = Vec3f(1f, 0f, 0f)
    }
}

data class Quat(
    val x: Float = 0f,
    val y: Float = 0f,
    val z: Float = 0f,
    val w: Float = 1f,
) {
    fun length(): Float = sqrt(x * x + y * y + z * z + w * w)

    fun normalized(): Quat {
        val len = length()
        return if (len > 1e-6f) Quat(x / len, y / len, z / len, w / len) else IDENTITY
    }

    operator fun times(o: Quat): Quat = Quat(
        x = w * o.x + x * o.w + y * o.z - z * o.y,
        y = w * o.y - x * o.z + y * o.w + z * o.x,
        z = w * o.z + x * o.y - y * o.x + z * o.w,
        w = w * o.w - x * o.x - y * o.y - z * o.z,
    )

    fun rotate(v: Vec3f): Vec3f {
        val qv = Vec3f(x, y, z)
        val t = qv.cross(v) * 2f
        return v + t * w + qv.cross(t)
    }

    fun slerp(target: Quat, t: Float): Quat {
        val clamped = t.coerceIn(0f, 1f)
        var dot = x * target.x + y * target.y + z * target.z + w * target.w
        var b = target
        if (dot < 0f) {
            dot = -dot
            b = Quat(-b.x, -b.y, -b.z, -b.w)
        }
        if (dot > 0.9995f) {
            return Quat(
                x + (b.x - x) * clamped,
                y + (b.y - y) * clamped,
                z + (b.z - z) * clamped,
                w + (b.w - w) * clamped,
            ).normalized()
        }
        val theta0 = acos(dot.coerceIn(-1f, 1f))
        val sinTheta0 = sin(theta0)
        val s0 = sin((1f - clamped) * theta0) / sinTheta0
        val s1 = sin(clamped * theta0) / sinTheta0
        return Quat(
            x * s0 + b.x * s1,
            y * s0 + b.y * s1,
            z * s0 + b.z * s1,
            w * s0 + b.w * s1,
        )
    }

    companion object {
        val IDENTITY = Quat(0f, 0f, 0f, 1f)

        fun fromEulerDegrees(pitchDeg: Float, yawDeg: Float, rollDeg: Float): Quat {
            val degToRad = (kotlin.math.PI / 180.0).toFloat()
            val hp = pitchDeg * degToRad * 0.5f
            val hy = yawDeg * degToRad * 0.5f
            val hr = rollDeg * degToRad * 0.5f
            val cy = cos(hy)
            val sy = sin(hy)
            val cp = cos(hp)
            val sp = sin(hp)
            val cr = cos(hr)
            val sr = sin(hr)
            return Quat(
                x = cy * sp * cr + sy * cp * sr,
                y = sy * cp * cr - cy * sp * sr,
                z = cy * cp * sr - sy * sp * cr,
                w = cy * cp * cr + sy * sp * sr,
            ).normalized()
        }
    }
}

/** Column-major 4x4 transformation matrix (OpenGL / Vulkan / Filament / Metal convention). */
class Mat4(val m: FloatArray = FloatArray(16)) {

    operator fun get(col: Int, row: Int): Float = m[col * 4 + row]

    operator fun times(o: Mat4): Mat4 {
        val out = FloatArray(16)
        for (c in 0..3) {
            for (r in 0..3) {
                var sum = 0f
                for (k in 0..3) {
                    sum += this[k, r] * o[c, k]
                }
                out[c * 4 + r] = sum
            }
        }
        return Mat4(out)
    }

    fun transformPoint(p: Vec3f): Vec3f {
        val x = m[0] * p.x + m[4] * p.y + m[8] * p.z + m[12]
        val y = m[1] * p.x + m[5] * p.y + m[9] * p.z + m[13]
        val z = m[2] * p.x + m[6] * p.y + m[10] * p.z + m[14]
        val w = m[3] * p.x + m[7] * p.y + m[11] * p.z + m[15]
        return if (abs(w) > 1e-6f && w != 1f) Vec3f(x / w, y / w, z / w) else Vec3f(x, y, z)
    }

    companion object {
        fun identity(): Mat4 = Mat4(
            floatArrayOf(
                1f, 0f, 0f, 0f,
                0f, 1f, 0f, 0f,
                0f, 0f, 1f, 0f,
                0f, 0f, 0f, 1f,
            )
        )

        fun trs(translation: Vec3f, rotation: Quat, scale: Vec3f): Mat4 {
            val q = rotation.normalized()
            val xx = q.x * q.x
            val yy = q.y * q.y
            val zz = q.z * q.z
            val xy = q.x * q.y
            val xz = q.x * q.z
            val yz = q.y * q.z
            val wx = q.w * q.x
            val wy = q.w * q.y
            val wz = q.w * q.z

            return Mat4(
                floatArrayOf(
                    (1f - 2f * (yy + zz)) * scale.x,
                    (2f * (xy + wz)) * scale.x,
                    (2f * (xz - wy)) * scale.x,
                    0f,
                    (2f * (xy - wz)) * scale.y,
                    (1f - 2f * (xx + zz)) * scale.y,
                    (2f * (yz + wx)) * scale.y,
                    0f,
                    (2f * (xz + wy)) * scale.z,
                    (2f * (yz - wx)) * scale.z,
                    (1f - 2f * (xx + yy)) * scale.z,
                    0f,
                    translation.x,
                    translation.y,
                    translation.z,
                    1f,
                )
            )
        }

        fun perspective(fovYDeg: Float, aspect: Float, near: Float, far: Float): Mat4 {
            val f = 1f / tan((fovYDeg * kotlin.math.PI / 360.0).toFloat())
            val nf = 1f / (near - far)
            return Mat4(
                floatArrayOf(
                    f / aspect, 0f, 0f, 0f,
                    0f, f, 0f, 0f,
                    0f, 0f, (far + near) * nf, -1f,
                    0f, 0f, 2f * far * near * nf, 0f,
                )
            )
        }

        fun lookAt(eye: Vec3f, target: Vec3f, up: Vec3f = Vec3f.UP): Mat4 {
            val zAxis = (eye - target).normalized()
            val xAxis = up.cross(zAxis).normalized()
            val yAxis = zAxis.cross(xAxis)
            return Mat4(
                floatArrayOf(
                    xAxis.x, yAxis.x, zAxis.x, 0f,
                    xAxis.y, yAxis.y, zAxis.y, 0f,
                    xAxis.z, yAxis.z, zAxis.z, 0f,
                    -xAxis.dot(eye), -yAxis.dot(eye), -zAxis.dot(eye), 1f,
                )
            )
        }
    }
}

data class Ray3D(
    val origin: Vec3f,
    val direction: Vec3f,
) {
    fun at(t: Float): Vec3f = origin + direction * t
}

data class AABB3D(
    val min: Vec3f,
    val max: Vec3f,
) {
    val center: Vec3f get() = (min + max) * 0.5f
    val extents: Vec3f get() = max - min

    fun surfaceArea(): Float {
        val e = extents
        return 2f * (e.x * e.y + e.y * e.z + e.z * e.x)
    }

    fun union(other: AABB3D): AABB3D = AABB3D(
        min = Vec3f(min(min.x, other.min.x), min(min.y, other.min.y), min(min.z, other.min.z)),
        max = Vec3f(max(max.x, other.max.x), max(max.y, other.max.y), max(max.z, other.max.z)),
    )

    fun overlaps(other: AABB3D, eps: Float = 1e-4f): Boolean =
        min.x < other.max.x - eps && max.x > other.min.x + eps &&
            min.y < other.max.y - eps && max.y > other.min.y + eps &&
            min.z < other.max.z - eps && max.z > other.min.z + eps

    /** Kay-Kajiya slab method ray-AABB intersection; returns nearest positive hit distance t or null. */
    fun intersectRay(ray: Ray3D, maxT: Float = Float.POSITIVE_INFINITY): Float? {
        var tMin = 0f
        var tMax = maxT

        for (axis in 0..2) {
            val orig = ray.origin.component(axis)
            val dir = ray.direction.component(axis)
            val lo = min.component(axis)
            val hi = max.component(axis)

            if (abs(dir) < 1e-7f) {
                if (orig < lo || orig > hi) return null
            } else {
                val invD = 1f / dir
                var t0 = (lo - orig) * invD
                var t1 = (hi - orig) * invD
                if (t0 > t1) {
                    val tmp = t0
                    t0 = t1
                    t1 = tmp
                }
                tMin = max(tMin, t0)
                tMax = min(tMax, t1)
                if (tMax < tMin) return null
            }
        }
        return tMin
    }
}
