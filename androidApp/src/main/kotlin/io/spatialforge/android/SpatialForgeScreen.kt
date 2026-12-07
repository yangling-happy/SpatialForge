package io.spatialforge.android

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import io.github.sceneview.Scene
import io.github.sceneview.math.Position
import io.github.sceneview.math.Rotation
import io.github.sceneview.math.Scale
import io.github.sceneview.node.ModelNode
import io.github.sceneview.rememberCameraNode
import io.github.sceneview.rememberEngine
import io.github.sceneview.rememberModelLoader
import io.github.sceneview.rememberNodes
import io.spatialforge.core.lod.AdaptiveLodPolicy
import io.spatialforge.core.model.LodTier
import io.spatialforge.core.network.SpatialForgeClient
import io.spatialforge.core.network.WorkerConnectionMode
import io.spatialforge.core.state.SpatialForgeStore
import java.nio.ByteBuffer

/**
 * Native Android 3D Viewport powered by Google Filament (SceneView) + KMP SpatialForgeStore.
 */
@Composable
fun SpatialForgeScreen(
    store: SpatialForgeStore,
    client: SpatialForgeClient,
) {
    val uiState by store.state.collectAsState()
    var promptOrFocus by remember { mutableStateOf("") }
    var workerUrlInput by remember { mutableStateOf("") }
    var showWorkerConfig by remember { mutableStateOf(false) }

    val engine = rememberEngine()
    val modelLoader = rememberModelLoader(engine)
    val childNodes = rememberNodes()
    val cameraNode = rememberCameraNode(engine) {
        position = Position(x = 1.9f, y = 1.45f, z = 2.4f)
    }

    // Load active scene .glb assets through KMP LruAssetCache + AdaptiveLodPolicy
    LaunchedEffect(uiState.activeScene, uiState.lodBudget?.selectedTier) {
        val scene = uiState.activeScene ?: return@LaunchedEffect
        val tier = uiState.lodBudget?.selectedTier ?: LodTier.MID
        childNodes.clear()

        for (obj in scene.objects) {
            val asset = AdaptiveLodPolicy.resolveAsset(obj, tier) ?: continue
            runCatching {
                val glbBytes = client.fetchGlbBytes(asset)
                val buffer = ByteBuffer.allocateDirect(glbBytes.size).apply {
                    put(glbBytes)
                    rewind()
                }
                val instance = modelLoader.createModelInstance(buffer)
                val node = ModelNode(
                    modelInstance = instance,
                    autoAnimate = false,
                ).apply {
                    position = Position(
                        obj.transform.position.x.toFloat(),
                        obj.transform.position.y.toFloat(),
                        obj.transform.position.z.toFloat(),
                    )
                    rotation = Rotation(
                        obj.transform.rotationDeg.x.toFloat(),
                        obj.transform.rotationDeg.y.toFloat(),
                        obj.transform.rotationDeg.z.toFloat(),
                    )
                    scale = Scale(
                        obj.transform.scale.x.toFloat(),
                        obj.transform.scale.y.toFloat(),
                        obj.transform.scale.z.toFloat(),
                    )
                }
                childNodes += node
            }
        }
    }

    // Smooth camera focus driven by KMP SpatialFocusEngine
    LaunchedEffect(uiState.focusTarget) {
        val focus = uiState.focusTarget ?: return@LaunchedEffect
        cameraNode.position = Position(
            focus.cameraPosition.x.toFloat(),
            focus.cameraPosition.y.toFloat(),
            focus.cameraPosition.z.toFloat(),
        )
        cameraNode.lookAt(
            Position(
                focus.target.x.toFloat(),
                focus.target.y.toFloat(),
                focus.target.z.toFloat(),
            )
        )
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Color(0xFF090D16)),
    ) {
        // 1. Native Google Filament 3D Viewport
        Scene(
            modifier = Modifier.fillMaxSize(),
            engine = engine,
            modelLoader = modelLoader,
            cameraNode = cameraNode,
            childNodes = childNodes,
        )

        // 2. Top HUD: Connection Status + Scene Switcher + Adaptive LOD Telemetry
        Column(
            modifier = Modifier
                .align(Alignment.TopCenter)
                .fillMaxWidth()
                .padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column {
                    Text(
                        text = "SpatialForge · Android Filament",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = Color.White,
                    )
                    val modeText = if (uiState.connectionMode == WorkerConnectionMode.LIVE_COLAB_GPU) {
                        "● Colab A100 Worker LIVE"
                    } else {
                        "● Offline Pre-baked Showcase"
                    }
                    Text(
                        text = modeText,
                        style = MaterialTheme.typography.labelSmall,
                        color = if (uiState.connectionMode == WorkerConnectionMode.LIVE_COLAB_GPU) {
                            Color(0xFF34D399)
                        } else {
                            Color(0xFF38BDF8)
                        },
                    )
                }

                Button(onClick = { showWorkerConfig = !showWorkerConfig }) {
                    Text(if (showWorkerConfig) "Hide Colab" else "Colab URL")
                }
            }

            if (showWorkerConfig) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    OutlinedTextField(
                        value = workerUrlInput,
                        onValueChange = { workerUrlInput = it },
                        modifier = Modifier.weight(1f),
                        placeholder = { Text("https://xxx.trycloudflare.com") },
                        singleLine = true,
                    )
                    Button(onClick = {
                        store.connectWorker(workerUrlInput)
                        showWorkerConfig = false
                    }) {
                        Text("Link")
                    }
                }
            }

            // Scene selector pills
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(uiState.catalog) { entry ->
                    FilterChip(
                        selected = uiState.activeScene?.sceneId == entry.sceneId,
                        onClick = { store.loadScene(entry.sceneId) },
                        label = { Text(entry.title) },
                    )
                }
            }

            // Adaptive LOD Selector & Telemetry HUD
            Surface(
                color = Color(0xCC111827),
                shape = RoundedCornerShape(12.dp),
            ) {
                Column(modifier = Modifier.padding(10.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        LodTier.entries.forEach { tier ->
                            FilterChip(
                                selected = uiState.lodBudget?.selectedTier == tier,
                                onClick = { store.setLodOverride(tier) },
                                label = { Text(tier.name) },
                            )
                        }
                    }
                    uiState.lodBudget?.let { budget ->
                        Text(
                            text = "Tris: ${budget.totalTriangles} · Payload: ${budget.totalBytes / 1024} KB (-${budget.savingsVsHighPct}%)",
                            style = MaterialTheme.typography.labelSmall,
                            color = Color(0xFF94A3B8),
                        )
                    }
                }
            }
        }

        // 3. Bottom Bar: Natural-Language Spatial Focus + Colab AI Generation SSE Progress
        Surface(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .fillMaxWidth()
                .padding(14.dp),
            color = Color(0xDD111827),
            shape = RoundedCornerShape(16.dp),
        ) {
            Column(modifier = Modifier.padding(12.dp)) {
                uiState.generationEvent?.let { ev ->
                    Text(
                        text = "[${ev.phase.name}] ${ev.message}",
                        style = MaterialTheme.typography.labelSmall,
                        color = Color(0xFF22D3EE),
                    )
                    Spacer(Modifier.height(4.dp))
                    LinearProgressIndicator(
                        progress = { ev.progress.toFloat() },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(8.dp))
                }

                uiState.focusTarget?.let { focus ->
                    Text(
                        text = "Focus -> ${focus.objectName} (${focus.explanation})",
                        style = MaterialTheme.typography.labelSmall,
                        color = Color(0xFFF472B6),
                    )
                    Spacer(Modifier.height(4.dp))
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    OutlinedTextField(
                        value = promptOrFocus,
                        onValueChange = { promptOrFocus = it },
                        modifier = Modifier.weight(1f),
                        placeholder = { Text("Focus ('机械键盘') or Generate scene...") },
                        singleLine = true,
                    )
                    Button(onClick = { store.querySpatialFocus(promptOrFocus) }) {
                        Text("Focus")
                    }
                    Button(onClick = { store.generateScene(promptOrFocus) }) {
                        Text("AI Gen")
                    }
                }
            }
        }
    }
}
