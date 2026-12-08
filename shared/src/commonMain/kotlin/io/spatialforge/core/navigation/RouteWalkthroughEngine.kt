package io.spatialforge.core.navigation

import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.StoreNavigationRoute
import io.spatialforge.core.model.UserPersonaMode
import io.spatialforge.core.model.Vec3
import io.spatialforge.core.model.WalkthroughPose
import kotlin.math.PI
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

/**
 * Cross-platform KMP Rider Last-100m First-Person Walkthrough Engine.
 *
 * Evaluates smooth 1.55m eye-height camera poses along a store's indoor [StoreNavigationRoute]
 * and chooses bandwidth-optimal LOD tiers for underground mall cellular links vs. consumer
 * open-kitchen high-detail inspections.
 */
object RouteWalkthroughEngine {

    const val DEFAULT_RIDER_EYE_HEIGHT_M: Double = 1.55

    fun samplePose(
        route: StoreNavigationRoute,
        progress: Double,
        eyeHeightM: Double = DEFAULT_RIDER_EYE_HEIGHT_M,
    ): WalkthroughPose {
        require(route.waypoints.isNotEmpty()) { "StoreNavigationRoute must contain at least one waypoint" }
        val clamped = progress.coerceIn(0.0, 1.0)
        val waypoints = route.waypoints
        if (waypoints.size == 1) {
            val wp = waypoints.first()
            return WalkthroughPose(
                progress = clamped,
                eyePosition = Vec3(wp.position.x, eyeHeightM, wp.position.z),
                lookAtTarget = wp.lookAt,
                activeWaypoint = wp,
                remainingDistanceM = 0.0,
            )
        }

        val scaled = clamped * (waypoints.size - 1)
        val segIdx = min(waypoints.size - 2, scaled.toInt())
        val localT = (scaled - segIdx).coerceIn(0.0, 1.0)
        val smoothT = localT * localT * (3.0 - 2.0 * localT)

        val a = waypoints[segIdx]
        val b = waypoints[segIdx + 1]

        val strideBob = if (clamped in 0.02..0.98) sin(clamped * PI * 8.0) * 0.015 else 0.0
        val eye = Vec3(
            x = lerp(a.position.x, b.position.x, smoothT),
            y = eyeHeightM + strideBob,
            z = lerp(a.position.z, b.position.z, smoothT),
        )
        val look = Vec3(
            x = lerp(a.lookAt.x, b.lookAt.x, smoothT),
            y = lerp(a.lookAt.y, b.lookAt.y, smoothT),
            z = lerp(a.lookAt.z, b.lookAt.z, smoothT),
        )

        val stepIndex = min(waypoints.size - 1, (clamped * waypoints.size).toInt())
        val remaining = max(0.0, route.totalDistanceM * (1.0 - clamped))
        val roundedRemaining = (remaining * 10.0).roundToInt() / 10.0

        return WalkthroughPose(
            progress = clamped,
            eyePosition = eye,
            lookAtTarget = look,
            activeWaypoint = waypoints[stepIndex],
            remainingDistanceM = roundedRemaining,
        )
    }

    fun recommendLodForPersona(
        persona: UserPersonaMode,
        weakUndergroundSignal: Boolean,
    ): LodTier = when (persona) {
        UserPersonaMode.RIDER -> if (weakUndergroundSignal) LodTier.LOW else LodTier.MID
        UserPersonaMode.CONSUMER -> if (weakUndergroundSignal) LodTier.MID else LodTier.HIGH
    }

    private fun lerp(start: Double, end: Double, t: Double): Double = start + (end - start) * t
}
