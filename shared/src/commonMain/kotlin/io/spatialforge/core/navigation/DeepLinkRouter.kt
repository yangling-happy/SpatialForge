package io.spatialforge.core.navigation

import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.UserPersonaMode
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class StoreDeepLink(
    @SerialName("scene_id") val sceneId: String,
    val mode: UserPersonaMode = UserPersonaMode.RIDER,
    val lod: LodTier = LodTier.LOW,
    val lang: String = "zh-CN",
    val step: Int? = null,
    val device: String? = null,
)

/**
 * Pure-Kotlin cross-platform Deep Link parser & builder shared across Android, iOS, JVM, and JS.
 *
 * Supports both web URLs (`https://yangling-happy.github.io/SpatialForge/?scene=real_sh_mall&mode=rider&lod=low`)
 * and custom mobile URI schemes (`spatialforge://store?scene=real_sh_mall&step=2`).
 */
object DeepLinkRouter {

    private val supportedLangs = setOf("zh-CN", "en", "ja")

    fun parse(urlOrQuery: String): StoreDeepLink? {
        val raw = urlOrQuery.trim()
        if (raw.isEmpty()) return null

        val queryPart = when {
            raw.contains('?') -> raw.substringAfter('?').substringBefore('#')
            raw.contains('=') -> raw.substringBefore('#')
            else -> return null
        }
        if (queryPart.isBlank()) return null

        val params = LinkedHashMap<String, String>()
        for (pair in queryPart.split('&')) {
            if (pair.isEmpty()) continue
            val eqIdx = pair.indexOf('=')
            if (eqIdx <= 0) continue
            val k = decodeComponent(pair.substring(0, eqIdx)).lowercase()
            val v = decodeComponent(pair.substring(eqIdx + 1))
            if (v.isNotEmpty()) params[k] = v
        }

        val sceneId = (params["scene"] ?: params["store"])?.trim() ?: return null
        if (sceneId.isEmpty()) return null

        val mode = when (params["mode"]?.lowercase()) {
            "consumer", "kitchen" -> UserPersonaMode.CONSUMER
            else -> UserPersonaMode.RIDER
        }
        val lod = when (params["lod"]?.lowercase()) {
            "high" -> LodTier.HIGH
            "mid" -> LodTier.MID
            else -> LodTier.LOW
        }
        val lang = params["lang"]?.takeIf { it in supportedLangs } ?: "zh-CN"
        val step = params["step"]?.toIntOrNull()?.takeIf { it >= 1 }
        val device = params["device"]?.lowercase()?.takeIf { it == "ios" || it == "android" || it == "desktop" }

        return StoreDeepLink(
            sceneId = sceneId,
            mode = mode,
            lod = lod,
            lang = lang,
            step = step,
            device = device,
        )
    }

    fun build(baseUrl: String, link: StoreDeepLink): String {
        val cleanBase = baseUrl.substringBefore('?').substringBefore('#')
        val queryItems = mutableListOf(
            "scene=${encodeComponent(link.sceneId)}",
            "mode=${if (link.mode == UserPersonaMode.CONSUMER) "consumer" else "rider"}",
            "lod=${link.lod.name.lowercase()}",
            "lang=${encodeComponent(if (link.lang in supportedLangs) link.lang else "zh-CN")}",
        )
        if (link.step != null && link.step >= 1) {
            queryItems += "step=${link.step}"
        }
        if (!link.device.isNullOrBlank()) {
            queryItems += "device=${encodeComponent(link.device)}"
        }
        return "$cleanBase?${queryItems.joinToString("&")}"
    }

    private fun encodeComponent(value: String): String {
        val bytes = value.encodeToByteArray()
        val sb = StringBuilder(bytes.size)
        for (b in bytes) {
            val code = b.toInt() and 0xFF
            val isUnreserved =
                (code in 'a'.code..'z'.code) ||
                    (code in 'A'.code..'Z'.code) ||
                    (code in '0'.code..'9'.code) ||
                    code == '-'.code ||
                    code == '_'.code ||
                    code == '.'.code ||
                    code == '~'.code
            if (isUnreserved) {
                sb.append(code.toChar())
            } else {
                sb.append('%')
                sb.append(HEX_CHARS[code ushr 4])
                sb.append(HEX_CHARS[code and 0x0F])
            }
        }
        return sb.toString()
    }

    private fun decodeComponent(value: String): String {
        val out = ByteArray(value.length)
        var outLen = 0
        var i = 0
        while (i < value.length) {
            val ch = value[i]
            if (ch == '+' ) {
                out[outLen++] = ' '.code.toByte()
                i++
            } else if (ch == '%' && i + 2 < value.length) {
                val hi = hexVal(value[i + 1])
                val lo = hexVal(value[i + 2])
                if (hi >= 0 && lo >= 0) {
                    out[outLen++] = ((hi shl 4) or lo).toByte()
                    i += 3
                } else {
                    out[outLen++] = ch.code.toByte()
                    i++
                }
            } else {
                out[outLen++] = ch.code.toByte()
                i++
            }
        }
        return out.decodeToString(0, outLen)
    }

    private fun hexVal(c: Char): Int = when (c) {
        in '0'..'9' -> c.code - '0'.code
        in 'a'..'f' -> c.code - 'a'.code + 10
        in 'A'..'F' -> c.code - 'A'.code + 10
        else -> -1
    }

    private const val HEX_CHARS = "0123456789ABCDEF"
}
