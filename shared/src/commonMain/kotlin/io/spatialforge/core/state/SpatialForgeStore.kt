package io.spatialforge.core.state

import io.spatialforge.core.cache.CacheTelemetry
import io.spatialforge.core.lod.AdaptiveLodPolicy
import io.spatialforge.core.lod.DeviceProfile
import io.spatialforge.core.lod.LodRenderBudget
import io.spatialforge.core.model.CameraFocusTarget
import io.spatialforge.core.model.GenerateSceneRequest
import io.spatialforge.core.model.GenerationPhase
import io.spatialforge.core.model.GenerationProgressEvent
import io.spatialforge.core.model.LightingPreset
import io.spatialforge.core.model.LodTier
import io.spatialforge.core.model.SceneCatalogEntry
import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.model.WorkerHealthResponse
import io.spatialforge.core.network.SpatialForgeClient
import io.spatialforge.core.network.WorkerConnectionMode
import io.spatialforge.core.spatial.SpatialFocusEngine
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class SpatialForgeUiState(
    val connectionMode: WorkerConnectionMode = WorkerConnectionMode.OFFLINE_SHOWCASE,
    val workerHealth: WorkerHealthResponse? = null,
    val catalog: List<SceneCatalogEntry> = emptyList(),
    val activeScene: SceneManifest? = null,
    val activeLighting: LightingPreset = LightingPreset.CYBERPUNK,
    val manualLodOverride: LodTier? = null,
    val lodBudget: LodRenderBudget? = null,
    val focusTarget: CameraFocusTarget? = null,
    val generationEvent: GenerationProgressEvent? = null,
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val cacheTelemetry: CacheTelemetry? = null,
)

/**
 * Unidirectional MVI StateFlow store consumed identically by Android Compose,
 * iOS SwiftUI, and PC/Web frontends.
 */
class SpatialForgeStore(
    private val client: SpatialForgeClient,
    private val deviceProfile: DeviceProfile,
    private val scope: CoroutineScope,
) {
    private val _state = MutableStateFlow(SpatialForgeUiState())
    val state: StateFlow<SpatialForgeUiState> = _state.asStateFlow()

    fun bootstrap() {
        scope.launch {
            _state.update { it.copy(isLoading = true, errorMessage = null) }
            val health = client.probeWorkerHealth()
            runCatching { client.fetchCatalog() }
                .onSuccess { catalog ->
                    _state.update {
                        it.copy(
                            connectionMode = client.currentMode(),
                            workerHealth = health,
                            catalog = catalog.scenes,
                            isLoading = false,
                        )
                    }
                    catalog.scenes.firstOrNull()?.let { loadScene(it.sceneId) }
                }
                .onFailure { err ->
                    _state.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = err.message ?: "Failed to load catalog",
                        )
                    }
                }
        }
    }

    fun connectWorker(url: String) {
        client.updateWorkerUrl(url)
        bootstrap()
    }

    fun loadScene(sceneId: String) {
        scope.launch {
            _state.update { it.copy(isLoading = true, errorMessage = null) }
            runCatching { client.fetchSceneManifest(sceneId) }
                .onSuccess { manifest ->
                    val budget = AdaptiveLodPolicy.evaluateSceneBudget(
                        manifest,
                        deviceProfile,
                        _state.value.manualLodOverride,
                    )
                    _state.update {
                        it.copy(
                            activeScene = manifest,
                            activeLighting = manifest.lighting,
                            lodBudget = budget,
                            focusTarget = null,
                            isLoading = false,
                            cacheTelemetry = client.assetCache.telemetry(),
                        )
                    }
                }
                .onFailure { err ->
                    _state.update {
                        it.copy(isLoading = false, errorMessage = err.message)
                    }
                }
        }
    }

    fun setLodOverride(tier: LodTier?) {
        val scene = _state.value.activeScene
        val budget = scene?.let {
            AdaptiveLodPolicy.evaluateSceneBudget(it, deviceProfile, tier)
        }
        _state.update {
            it.copy(manualLodOverride = tier, lodBudget = budget)
        }
    }

    fun setLighting(preset: LightingPreset) {
        _state.update { it.copy(activeLighting = preset) }
    }

    fun querySpatialFocus(query: String) {
        val scene = _state.value.activeScene ?: return
        val result = SpatialFocusEngine.focus(scene, query)
        _state.update { it.copy(focusTarget = result) }
    }

    fun generateScene(prompt: String, lighting: LightingPreset? = null) {
        scope.launch {
            _state.update { it.copy(errorMessage = null) }
            client.generateSceneStream(GenerateSceneRequest(prompt = prompt, lighting = lighting))
                .collect { ev ->
                    _state.update { cur ->
                        val updatedScene = if (ev.phase == GenerationPhase.READY && ev.scene != null) {
                            ev.scene
                        } else {
                            cur.activeScene
                        }
                        val budget = updatedScene?.let {
                            AdaptiveLodPolicy.evaluateSceneBudget(it, deviceProfile, cur.manualLodOverride)
                        }
                        cur.copy(
                            generationEvent = ev,
                            activeScene = updatedScene,
                            activeLighting = updatedScene?.lighting ?: cur.activeLighting,
                            lodBudget = budget,
                            errorMessage = if (ev.phase == GenerationPhase.ERROR) ev.message else null,
                        )
                    }
                }
        }
    }
}
