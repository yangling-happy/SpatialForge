package io.spatialforge.core.cache

/**
 * Pure-Kotlin SHA-256 implementation (FIPS 180-4) so every KMP target
 * (Android, iOS, JVM, JS) verifies .glb integrity identically without platform bindings.
 */
object Sha256 {
    private val K = intArrayOf(
        0x428a2f98, 0x71374491, 0xb5c0fbcf.toInt(), 0xe9b5dba5.toInt(),
        0x3956c25b, 0x59f111f1, 0x923f82a4.toInt(), 0xab1c5ed5.toInt(),
        0xd807aa98.toInt(), 0x12835b01, 0x243185be, 0x550c7dc3,
        0x72be5d74, 0x80deb1fe.toInt(), 0x9bdc06a7.toInt(), 0xc19bf174.toInt(),
        0xe49b69c1.toInt(), 0xefbe4786.toInt(), 0x0fc19dc6, 0x240ca1cc,
        0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152.toInt(), 0xa831c66d.toInt(), 0xb00327c8.toInt(), 0xbf597fc7.toInt(),
        0xc6e00bf3.toInt(), 0xd5a79147.toInt(), 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
        0x650a7354, 0x766a0abb, 0x81c2c92e.toInt(), 0x92722c85.toInt(),
        0xa2bfe8a1.toInt(), 0xa81a664b.toInt(), 0xc24b8b70.toInt(), 0xc76c51a3.toInt(),
        0xd192e819.toInt(), 0xd6990624.toInt(), 0xf40e3585.toInt(), 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
        0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814.toInt(), 0x8cc70208.toInt(),
        0x90befffa.toInt(), 0xa4506ceb.toInt(), 0xbef9a3f7.toInt(), 0xc67178f2.toInt(),
    )

    private val H0 = intArrayOf(
        0x6a09e667, 0xbb67ae85.toInt(), 0x3c6ef372, 0xa54ff53a.toInt(),
        0x510e527f, 0x9b05688c.toInt(), 0x1f83d9ab, 0x5be0cd19,
    )

    fun digestHex(input: ByteArray): String {
        val bitLen = input.size.toLong() * 8L
        val padLen = ((56 - (input.size + 1) % 64) + 64) % 64
        val padded = ByteArray(input.size + 1 + padLen + 8)
        input.copyInto(padded, 0, 0, input.size)
        padded[input.size] = 0x80.toByte()
        for (i in 0..7) {
            padded[padded.size - 1 - i] = ((bitLen ushr (i * 8)) and 0xFF).toByte()
        }

        val h = H0.copyOf()
        val w = IntArray(64)

        var offset = 0
        while (offset < padded.size) {
            for (i in 0..15) {
                val j = offset + i * 4
                w[i] = ((padded[j].toInt() and 0xFF) shl 24) or
                    ((padded[j + 1].toInt() and 0xFF) shl 16) or
                    ((padded[j + 2].toInt() and 0xFF) shl 8) or
                    (padded[j + 3].toInt() and 0xFF)
            }
            for (i in 16..63) {
                val s0 = w[i - 15].rotateRight(7) xor w[i - 15].rotateRight(18) xor (w[i - 15] ushr 3)
                val s1 = w[i - 2].rotateRight(17) xor w[i - 2].rotateRight(19) xor (w[i - 2] ushr 10)
                w[i] = w[i - 16] + s0 + w[i - 7] + s1
            }

            var a = h[0]
            var b = h[1]
            var c = h[2]
            var d = h[3]
            var e = h[4]
            var f = h[5]
            var g = h[6]
            var hh = h[7]

            for (i in 0..63) {
                val s1 = e.rotateRight(6) xor e.rotateRight(11) xor e.rotateRight(25)
                val ch = (e and f) xor (e.inv() and g)
                val temp1 = hh + s1 + ch + K[i] + w[i]
                val s0 = a.rotateRight(2) xor a.rotateRight(13) xor a.rotateRight(22)
                val maj = (a and b) xor (a and c) xor (b and c)
                val temp2 = s0 + maj

                hh = g
                g = f
                f = e
                e = d + temp1
                d = c
                c = b
                b = a
                a = temp1 + temp2
            }

            h[0] += a
            h[1] += b
            h[2] += c
            h[3] += d
            h[4] += e
            h[5] += f
            h[6] += g
            h[7] += hh
            offset += 64
        }

        val hexChars = "0123456789abcdef"
        val out = CharArray(64)
        for (i in 0..7) {
            val v = h[i]
            for (n in 0..7) {
                out[i * 8 + n] = hexChars[(v ushr (28 - n * 4)) and 0xF]
            }
        }
        return out.concatToString()
    }
}

data class CacheTelemetry(
    val entries: Int,
    val usedBytes: Long,
    val maxBytes: Long,
    val hits: Long,
    val misses: Long,
    val evictions: Long,
    val integrityRejections: Long,
) {
    val hitRate: Double
        get() {
            val total = hits + misses
            return if (total == 0L) 0.0 else hits.toDouble() / total.toDouble()
        }
}

/**
 * Byte-budgeted LRU Asset Cache with SHA-256 verification for 3D .glb assets.
 */
class LruAssetCache(
    val maxBytes: Long = 64L * 1024L * 1024L,
) {
    private data class Entry(
        val key: String,
        val bytes: ByteArray,
        val sha256: String,
    )

    private val entries = LinkedHashMap<String, Entry>()
    private var usedBytes: Long = 0L
    private var hits: Long = 0L
    private var misses: Long = 0L
    private var evictions: Long = 0L
    private var integrityRejections: Long = 0L

    fun get(key: String, expectedSha256: String? = null): ByteArray? {
        val existing = entries.remove(key)
        if (existing == null) {
            misses++
            return null
        }
        if (expectedSha256 != null && !existing.sha256.equals(expectedSha256, ignoreCase = true)) {
            usedBytes -= existing.bytes.size
            integrityRejections++
            misses++
            return null
        }
        // Re-insert at tail to mark as most-recently used
        entries[key] = existing
        hits++
        return existing.bytes
    }

    fun put(key: String, bytes: ByteArray, expectedSha256: String? = null): Boolean {
        val computed = Sha256.digestHex(bytes)
        if (expectedSha256 != null && !computed.equals(expectedSha256, ignoreCase = true)) {
            integrityRejections++
            return false
        }
        if (bytes.size.toLong() > maxBytes) {
            return false
        }
        entries.remove(key)?.let { old ->
            usedBytes -= old.bytes.size
        }

        val iter = entries.entries.iterator()
        while (usedBytes + bytes.size > maxBytes && iter.hasNext()) {
            val oldest = iter.next()
            usedBytes -= oldest.value.bytes.size
            iter.remove()
            evictions++
        }

        entries[key] = Entry(key, bytes, computed)
        usedBytes += bytes.size
        return true
    }

    fun clear() {
        entries.clear()
        usedBytes = 0L
    }

    fun telemetry(): CacheTelemetry = CacheTelemetry(
        entries = entries.size,
        usedBytes = usedBytes,
        maxBytes = maxBytes,
        hits = hits,
        misses = misses,
        evictions = evictions,
        integrityRejections = integrityRejections,
    )
}
