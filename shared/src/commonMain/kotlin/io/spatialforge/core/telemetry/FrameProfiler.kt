package io.spatialforge.core.telemetry

import io.spatialforge.core.model.LodTier
import kotlin.math.ceil
import kotlin.math.round

data class FrameMetricsSnapshot(
    val sampleCount: Int,
    val avgFrameMs: Double,
    val p50FrameMs: Double,
    val p95FrameMs: Double,
    val p99FrameMs: Double,
    val estimatedFps: Double,
    val recommendedDowngrade: LodTier?,
)

/**
 * Rolling window frame-time profiler with automatic LOD downgrade recommendations
 * when mobile or WebGL frame times breach the 60fps (16.67ms) thermal envelope.
 */
class FrameProfiler(
    private val windowSize: Int = 120,
    private val downgradeThresholdP95Ms: Double = 22.0,
) {
    private val samples = ArrayDeque<Double>()

    fun recordFrameMs(frameMs: Double) {
        if (frameMs <= 0.0) return
        samples.addLast(frameMs)
        while (samples.size > windowSize) {
            samples.removeFirst()
        }
    }

    fun snapshot(currentTier: LodTier): FrameMetricsSnapshot {
        if (samples.isEmpty()) {
            return FrameMetricsSnapshot(0, 0.0, 0.0, 0.0, 0.0, 0.0, null)
        }
        val sorted = samples.sorted()
        val avg = sorted.sum() / sorted.size
        val p50 = percentile(sorted, 0.50)
        val p95 = percentile(sorted, 0.95)
        val p99 = percentile(sorted, 0.99)
        val fps = if (avg > 0.0) 1000.0 / avg else 0.0

        val downgrade = if (sorted.size >= 30 && p95 > downgradeThresholdP95Ms) {
            when (currentTier) {
                LodTier.HIGH -> LodTier.MID
                LodTier.MID -> LodTier.LOW
                LodTier.LOW -> null
            }
        } else {
            null
        }

        return FrameMetricsSnapshot(
            sampleCount = sorted.size,
            avgFrameMs = round2(avg),
            p50FrameMs = round2(p50),
            p95FrameMs = round2(p95),
            p99FrameMs = round2(p99),
            estimatedFps = round2(fps),
            recommendedDowngrade = downgrade,
        )
    }

    fun reset() {
        samples.clear()
    }

    private fun percentile(sorted: List<Double>, p: Double): Double {
        val idx = (ceil(p * sorted.size).toInt() - 1).coerceIn(0, sorted.lastIndex)
        return sorted[idx]
    }

    private fun round2(v: Double): Double = round(v * 100.0) / 100.0
}
