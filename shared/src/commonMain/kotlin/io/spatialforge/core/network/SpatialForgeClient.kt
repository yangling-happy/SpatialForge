package io.spatialforge.core.network

import io.ktor.client.HttpClient
import io.ktor.client.call.body
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.request.get
import io.ktor.client.request.header
import io.ktor.client.request.preparePost
import io.ktor.client.request.setBody
import io.ktor.client.statement.bodyAsChannel
import io.ktor.http.ContentType
import io.ktor.http.HttpHeaders
import io.ktor.http.contentType
import io.ktor.http.isSuccess
import io.ktor.serialization.kotlinx.json.json
import io.ktor.utils.io.readUTF8Line
import io.spatialforge.core.cache.LruAssetCache
import io.spatialforge.core.model.GenerateSceneRequest
import io.spatialforge.core.model.GenerationPhase
import io.spatialforge.core.model.GenerationProgressEvent
import io.spatialforge.core.model.LodAsset
import io.spatialforge.core.model.SceneCatalog
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.WorkerHealthResponse
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.serialization.json.Json

enum class WorkerConnectionMode {
    LIVE_COLAB_GPU,
    OFFLINE_SHOWCASE,
}

object SpatialForgeJson {
    val instance = Json {
        ignoreUnknownKeys = true
        isLenient = true
        encodeDefaults = true
    }
}

/**
 * Parses Server-Sent Events (`data: {...}`) lines emitted by SpatialForge FastAPI worker.
 */
object SseEventParser {
    fun parseDataLine(line: String): GenerationProgressEvent? {
        val trimmed = line.trim()
        if (!trimmed.startsWith("data:")) return null
        val payload = trimmed.removePrefix("data:").trim()
        if (payload.isEmpty() || payload == "[DONE]") return null
        return runCatching {
            SpatialForgeJson.instance.decodeFromString<GenerationProgressEvent>(payload)
        }.getOrNull()
    }
}

/**
 * Multiplatform network & fallback client.
 *
 * - Connects to live Colab Pro+ A100 Worker (via Cloudflare Quick Tunnel) when available.
 * - Gracefully degrades to static GitHub Pages / bundled pre-baked showcase catalog when offline.
 * - Caches binary .glb payloads in [LruAssetCache] with SHA-256 verification.
 */
class SpatialForgeClient(
    private var workerBaseUrl: String?,
    private val fallbackBaseUrl: String,
    private val httpClient: HttpClient,
    val assetCache: LruAssetCache = LruAssetCache(),
) {
    constructor(
        workerBaseUrl: String?,
        fallbackBaseUrl: String,
        assetCache: LruAssetCache = LruAssetCache(),
    ) : this(
        workerBaseUrl = workerBaseUrl,
        fallbackBaseUrl = fallbackBaseUrl,
        httpClient = HttpClient {
            install(ContentNegotiation) {
                json(SpatialForgeJson.instance)
            }
        },
        assetCache = assetCache,
    )
    private var activeMode: WorkerConnectionMode = WorkerConnectionMode.OFFLINE_SHOWCASE

    fun updateWorkerUrl(url: String?) {
        workerBaseUrl = url?.trim()?.trimEnd('/')?.ifEmpty { null }
    }

    fun currentMode(): WorkerConnectionMode = activeMode

    suspend fun probeWorkerHealth(): WorkerHealthResponse? {
        val base = workerBaseUrl ?: run {
            activeMode = WorkerConnectionMode.OFFLINE_SHOWCASE
            return null
        }
        return runCatching {
            val resp = httpClient.get("$base/health")
            if (resp.status.isSuccess()) {
                activeMode = WorkerConnectionMode.LIVE_COLAB_GPU
                resp.body<WorkerHealthResponse>()
            } else {
                activeMode = WorkerConnectionMode.OFFLINE_SHOWCASE
                null
            }
        }.getOrElse {
            activeMode = WorkerConnectionMode.OFFLINE_SHOWCASE
            null
        }
    }

    suspend fun fetchCatalog(): SceneCatalog {
        val liveBase = workerBaseUrl
        if (liveBase != null) {
            val live = runCatching {
                val resp = httpClient.get("$liveBase/api/v1/scenes")
                if (resp.status.isSuccess()) {
                    activeMode = WorkerConnectionMode.LIVE_COLAB_GPU
                    resp.body<SceneCatalog>()
                } else {
                    null
                }
            }.getOrNull()
            if (live != null && live.scenes.isNotEmpty()) {
                return live
            }
        }
        activeMode = WorkerConnectionMode.OFFLINE_SHOWCASE
        return httpClient.get("${fallbackBaseUrl.trimEnd('/')}/scenes/catalog.json").body()
    }

    suspend fun fetchSceneManifest(sceneId: String): SceneManifest {
        val liveBase = workerBaseUrl
        if (liveBase != null && activeMode == WorkerConnectionMode.LIVE_COLAB_GPU) {
            val live = runCatching {
                val resp = httpClient.get("$liveBase/api/v1/scenes/$sceneId")
                if (resp.status.isSuccess()) resp.body<SceneManifest>() else null
            }.getOrNull()
            if (live != null) return live
        }
        return httpClient.get("${fallbackBaseUrl.trimEnd('/')}/scenes/$sceneId/scene.json").body()
    }

    suspend fun fetchGlbBytes(asset: LodAsset): ByteArray {
        assetCache.get(asset.url, expectedSha256 = asset.sha256)?.let { return it }

        val resolvedUrl = resolveAssetUrl(asset.url)
        val bytes: ByteArray = httpClient.get(resolvedUrl).body()
        val stored = assetCache.put(asset.url, bytes, expectedSha256 = asset.sha256)
        if (!stored && asset.sha256.isNotEmpty()) {
            throw IllegalStateException("SHA-256 mismatch for asset ${asset.url}")
        }
        return bytes
    }

    fun generateSceneStream(request: GenerateSceneRequest): Flow<GenerationProgressEvent> = flow {
        val base = workerBaseUrl
        if (base == null) {
            emit(
                GenerationProgressEvent(
                    phase = GenerationPhase.ERROR,
                    progress = 1.0,
                    message = "Colab GPU Worker URL not configured — running in Offline Showcase Mode.",
                )
            )
            return@flow
        }

        try {
            httpClient.preparePost("$base/api/v1/generate") {
                contentType(ContentType.Application.Json)
                header(HttpHeaders.Accept, "text/event-stream")
                setBody(request)
            }.execute { response ->
                if (!response.status.isSuccess()) {
                    emit(
                        GenerationProgressEvent(
                            phase = GenerationPhase.ERROR,
                            progress = 1.0,
                            message = "Worker returned HTTP ${response.status.value}",
                        )
                    )
                    return@execute
                }
                val channel = response.bodyAsChannel()
                while (!channel.isClosedForRead) {
                    val line = channel.readUTF8Line() ?: break
                    val event = SseEventParser.parseDataLine(line)
                    if (event != null) {
                        emit(event)
                    }
                }
            }
        } catch (t: Throwable) {
            activeMode = WorkerConnectionMode.OFFLINE_SHOWCASE
            emit(
                GenerationProgressEvent(
                    phase = GenerationPhase.ERROR,
                    progress = 1.0,
                    message = "Colab Worker unreachable (${t.message}). Fallback showcase scenes remain available.",
                )
            )
        }
    }

    fun resolveAssetUrl(relativeOrAbsolute: String): String {
        if (relativeOrAbsolute.startsWith("http://") || relativeOrAbsolute.startsWith("https://")) {
            return relativeOrAbsolute
        }
        val base = if (activeMode == WorkerConnectionMode.LIVE_COLAB_GPU && workerBaseUrl != null && relativeOrAbsolute.startsWith("/assets")) {
            workerBaseUrl!!
        } else {
            fallbackBaseUrl
        }
        return "${base.trimEnd('/')}/${relativeOrAbsolute.trimStart('/')}"
    }
}
