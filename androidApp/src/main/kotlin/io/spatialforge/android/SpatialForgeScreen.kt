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
import io.spatialforge.core.model.UserPersonaMode
import io.spatialforge.core.navigation.RouteWalkthroughEngine
import io.spatialforge.core.network.SpatialForgeClient
import io.spatialforge.core.network.WorkerConnectionMode
import io.spatialforge.core.state.SpatialForgeStore
import java.nio.ByteBuffer

/**
 * Native Android 3D Store Map Viewport powered by Google Filament (SceneView)
 * + KMP SpatialForgeStore & RouteWalkthroughEngine (Rider Navigation + Open-Kitchen Audit).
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
    var persona by remember { mutableStateOf(UserPersonaMode.RIDER) }
    var activeBannerText by remember { mutableStateOf<String?>(null) }

    val engine = rememberEngine()
    val modelLoader = rememberModelLoader(engine)
    val childNodes = rememberNodes()
    val cameraNode = rememberCameraNode(engine) {
        position = Position(x = 2.4f, y = 1.55f, z = 3.2f)
    }

    // Load active store scene .glb assets through KMP LruAssetCache + AdaptiveLodPolicy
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
            .background(Color(0xFF09090B)),
    ) {
        // 1. Native Google Filament 3D Viewport
        Scene(
            modifier = Modifier.fillMaxSize(),
            engine = engine,
            modelLoader = modelLoader,
            cameraNode = cameraNode,
            childNodes = childNodes,
        )

        // 2. Top Minimalist HUD: Store Switcher + Rider/Consumer Persona + Adaptive LOD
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
                        text = uiState.activeScene?.storeMeta?.storeNameZh?.ifBlank { null }
                            ?: "SpatialForge · 3D Store Map",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = Color(0xFFFAFAFA),
                    )
                    val meta = uiState.activeScene?.storeMeta
                    val subline = if (meta != null) {
                        "${meta.floorTag} · Pickup ${meta.pickupWindowCode} · Grade ${meta.hygieneGrade} (${meta.hygieneScore})"
                    } else if (uiState.connectionMode == WorkerConnectionMode.LIVE_COLAB_GPU) {
                        "● Colab A100 Worker LIVE"
                    } else {
                        "● Edge Local Store Map"
                    }
                    Text(
                        text = subline,
                        style = MaterialTheme.typography.labelSmall,
                        color = if (uiState.connectionMode == WorkerConnectionMode.LIVE_COLAB_GPU) {
                            Color(0xFF22C55E)
                        } else {
                            Color(0xFFA1A1AA)
                        },
                    )
                }

                Button(onClick = { showWorkerConfig = !showWorkerConfig }) {
                    Text(if (showWorkerConfig) "Hide" else "Colab GPU")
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

            // Store selector pills
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(uiState.catalog) { entry ->
                    FilterChip(
                        selected = uiState.activeScene?.sceneId == entry.sceneId,
                        onClick = { store.loadScene(entry.sceneId) },
                        label = { Text(entry.title) },
                    )
                }
            }

            // Dual-Persona Switcher + Waypoints / Kitchen Audit Chips + Adaptive LOD Telemetry
            Surface(
                color = Color(0xCC111113),
                shape = RoundedCornerShape(12.dp),
            ) {
                Column(
                    modifier = Modifier.padding(10.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        FilterChip(
                            selected = persona == UserPersonaMode.RIDER,
                            onClick = {
                                persona = UserPersonaMode.RIDER
                                store.setLodOverride(
                                    RouteWalkthroughEngine.recommendLodForPersona(UserPersonaMode.RIDER, false)
                                )
                            },
                            label = { Text("Rider 骑手找店") },
                        )
                        FilterChip(
                            selected = persona == UserPersonaMode.CONSUMER,
                            onClick = {
                                persona = UserPersonaMode.CONSUMER
                                store.setLodOverride(
                                    RouteWalkthroughEngine.recommendLodForPersona(UserPersonaMode.CONSUMER, false)
                                )
                            },
                            label = { Text("Consumer 明厨探店") },
                        )
                    }

                    if (persona == UserPersonaMode.RIDER) {
                        val route = uiState.activeScene?.navigationRoute
                        if (route != null && route.waypoints.isNotEmpty()) {
                            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                items(route.waypoints) { wp ->
                                    FilterChip(
                                        selected = false,
                                        onClick = {
                                            cameraNode.position = Position(
                                                wp.position.x.toFloat(),
                                                RouteWalkthroughEngine.DEFAULT_RIDER_EYE_HEIGHT_M.toFloat(),
                                                wp.position.z.toFloat(),
                                            )
                                            cameraNode.lookAt(
                                                Position(
                                                    wp.lookAt.x.toFloat(),
                                                    wp.lookAt.y.toFloat(),
                                                    wp.lookAt.z.toFloat(),
                                                )
                                            )
                                            activeBannerText = "${wp.label} · ${wp.instruction}"
                                        },
                                        label = { Text(wp.label) },
                                    )
                                }
                            }
                        }
                    } else {
                        val audits = uiState.activeScene?.kitchenAudit.orEmpty()
                        if (audits.isNotEmpty()) {
                            LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                items(audits) { item ->
                                    FilterChip(
                                        selected = false,
                                        onClick = {
                                            cameraNode.position = Position(
                                                item.cameraPosition.x.toFloat(),
                                                item.cameraPosition.y.toFloat(),
                                                item.cameraPosition.z.toFloat(),
                                            )
                                            cameraNode.lookAt(
                                                Position(
                                                    item.position.x.toFloat(),
                                                    item.position.y.toFloat(),
                                                    item.position.z.toFloat(),
                                                )
                                            )
                                            activeBannerText = "${item.areaName} (${item.score}/100) · ${item.summary}"
                                        },
                                        label = { Text("${item.areaName} · ${item.score}") },
                                    )
                                }
                            }
                        }
                    }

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
                            color = Color(0xFFA1A1AA),
                        )
                    }
                }
            }
        }

        // 3. Bottom Bar: Natural-Language Store Query + Colab A100 SSE Stream
        Surface(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .fillMaxWidth()
                .padding(14.dp),
            color = Color(0xDD111113),
            shape = RoundedCornerShape(14.dp),
        ) {
            Column(modifier = Modifier.padding(12.dp)) {
                uiState.generationEvent?.let { ev ->
                    Text(
                        text = "[${ev.phase.name}] ${ev.message}",
                        style = MaterialTheme.typography.labelSmall,
                        color = Color(0xFFE4E4E7),
                    )
                    Spacer(Modifier.height(4.dp))
                    LinearProgressIndicator(
                        progress = { ev.progress.toFloat() },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(8.dp))
                }

                activeBannerText?.let { msg ->
                    Text(
                        text = msg,
                        style = MaterialTheme.typography.labelSmall,
                        color = Color(0xFFFAFAFA),
                    )
                    Spacer(Modifier.height(4.dp))
                }

                uiState.focusTarget?.let { focus ->
                    Text(
                        text = "Located · ${focus.objectName}",
                        style = MaterialTheme.typography.labelSmall,
                        color = Color(0xFFA1A1AA),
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
                        placeholder = { Text("Ask store ('取餐口在哪' / '看看后厨')...") },
                        singleLine = true,
                    )
                    Button(onClick = { store.querySpatialFocus(promptOrFocus) }) {
                        Text("Locate")
                    }
                    Button(onClick = { store.generateScene(promptOrFocus) }) {
                        Text("Build")
                    }
                }
            }
        }
    }
}
