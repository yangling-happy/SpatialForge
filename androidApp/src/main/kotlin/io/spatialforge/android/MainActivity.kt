package io.spatialforge.android

import android.app.ActivityManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.ui.graphics.Color
import androidx.lifecycle.lifecycleScope
import io.spatialforge.core.lod.ClientPlatform
import io.spatialforge.core.lod.DeviceProfile
import io.spatialforge.core.network.SpatialForgeClient
import io.spatialforge.core.state.SpatialForgeStore

class MainActivity : ComponentActivity() {

    private lateinit var store: SpatialForgeStore
    private lateinit var client: SpatialForgeClient

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val memInfo = ActivityManager.MemoryInfo()
        (getSystemService(ACTIVITY_SERVICE) as ActivityManager).getMemoryInfo(memInfo)
        val ramGb = memInfo.totalMem.toDouble() / (1024.0 * 1024.0 * 1024.0)

        client = SpatialForgeClient(
            workerBaseUrl = null, // User can paste Colab Cloudflare Tunnel URL at runtime
            fallbackBaseUrl = "https://yangling-happy.github.io/SpatialForge",
        )
        store = SpatialForgeStore(
            client = client,
            deviceProfile = DeviceProfile(
                platform = ClientPlatform.ANDROID_NATIVE,
                ramGb = ramGb,
                preferArMode = false,
            ),
            scope = lifecycleScope,
        )
        store.bootstrap()

        val studioMinimal = darkColorScheme(
            primary = Color(0xFFFAFAFA),
            onPrimary = Color(0xFF09090B),
            secondary = Color(0xFFA1A1AA),
            onSecondary = Color(0xFF09090B),
            background = Color(0xFF09090B),
            surface = Color(0xFF111113),
            surfaceVariant = Color(0xFF18181B),
            outline = Color(0xFF27272A),
        )

        setContent {
            MaterialTheme(colorScheme = studioMinimal) {
                SpatialForgeScreen(
                    store = store,
                    client = client,
                )
            }
        }
    }
}
