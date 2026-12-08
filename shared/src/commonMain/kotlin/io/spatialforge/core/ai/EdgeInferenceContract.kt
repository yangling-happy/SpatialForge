package io.spatialforge.core.ai

import io.spatialforge.core.model.SceneManifest
import io.spatialforge.core.network.SpatialForgeJson

/**
 * Contract for On-Device Edge Spatial-LLM inference (e.g., Q4_K_M GGUF exported from
 * `colab/01_finetune_spatial_llm.ipynb` running via llama.cpp / MLC-LLM / CoreML).
 */
interface EdgeSpatialLlmEngine {
    val modelName: String
    val quantization: String
    suspend fun generateRawLayoutJson(chatMlPrompt: String, maxTokens: Int = 1200): String
}

object EdgeSpatialPromptBuilder {
    private const val SYSTEM_INSTRUCTION =
        "You are SpatialForge-Planner, an on-device 3D spatial layout AI. " +
            "Return ONLY a valid SceneManifest JSON object with grounded support_surface references."

    fun buildChatMlPrompt(userPrompt: String): String = buildString {
        append("<|im_start|>system\n")
        append(SYSTEM_INSTRUCTION)
        append("\n<|im_end|>\n")
        append("<|im_start|>user\n")
        append(userPrompt.trim())
        append("\n<|im_end|>\n")
        append("<|im_start|>assistant\n")
    }

    /** Extract and validate JSON object even when small quantized LLMs emit markdown fences. */
    fun extractAndParseManifest(rawOutput: String): SceneManifest? {
        val start = rawOutput.indexOf('{')
        val end = rawOutput.lastIndexOf('}')
        if (start < 0 || end <= start) return null
        val jsonSlice = rawOutput.substring(start, end + 1)
        return runCatching {
            SpatialForgeJson.instance.decodeFromString<SceneManifest>(jsonSlice)
        }.getOrNull()
    }
}
