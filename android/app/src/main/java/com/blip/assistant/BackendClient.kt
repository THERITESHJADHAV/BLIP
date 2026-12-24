package com.blip.assistant

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit

data class BlipSession(
    val sessionId: String,
    val sessionToken: String,
    val overlayUrl: String
)

data class GuidanceResult(
    val state: String,
    val instruction: String
)

/**
 * Secure HTTP client for BLIP backend communication.
 * Only sends authorized screen frames and session lifecycle requests.
 */
class BackendClient(
    private val baseUrl: String = BlipConfig.defaultBackendBaseUrl
) {
    private val http = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .writeTimeout(15, TimeUnit.SECONDS)
        .build()

    private val jsonMediaType = "application/json; charset=utf-8".toMediaType()
    private val jpegMediaType = "image/jpeg".toMediaType()

    fun startSession(userGoal: String? = null): BlipSession {
        val bodyJson = JSONObject().apply {
            if (!userGoal.isNullOrBlank()) put("user_goal", userGoal)
            put("voice_enabled", true)
        }
        val request = Request.Builder()
            .url("$baseUrl/api/session/start")
            .post(bodyJson.toString().toRequestBody(jsonMediaType))
            .build()

        http.newCall(request).execute().use { resp ->
            if (!resp.isSuccessful) {
                throw IllegalStateException("Failed to start BLIP session: HTTP ${resp.code}")
            }
            val json = JSONObject(resp.body?.string() ?: "{}")
            val sessionId = json.getString("session_id")
            val token = json.getString("session_token")
            val overlayUrl = "$baseUrl/overlay?session_id=$sessionId&token=$token"
            return BlipSession(sessionId, token, overlayUrl)
        }
    }

    fun uploadFrame(session: BlipSession, jpegBytes: ByteArray): GuidanceResult? {
        val multipart = MultipartBody.Builder()
            .setType(MultipartBody.FORM)
            .addFormDataPart(
                "frame",
                "frame.jpg",
                jpegBytes.toRequestBody(jpegMediaType)
            )
            .build()

        val request = Request.Builder()
            .url("$baseUrl/api/frame?session_id=${session.sessionId}")
            .header("Authorization", "Bearer ${session.sessionToken}")
            .post(multipart)
            .build()

        http.newCall(request).execute().use { resp ->
            if (!resp.isSuccessful) return null
            val bodyStr = resp.body?.string() ?: return null
            return runCatching {
                val json = JSONObject(bodyStr)
                GuidanceResult(
                    state = json.optString("state", ""),
                    instruction = json.optString("instruction", "")
                )
            }.getOrNull()
        }
    }

    fun sendVoiceOrText(session: BlipSession, transcript: String): GuidanceResult? {
        val bodyJson = JSONObject().apply {
            put("transcript", transcript)
            put("is_voice", false)
        }
        val request = Request.Builder()
            .url("$baseUrl/api/voice?session_id=${session.sessionId}")
            .header("Authorization", "Bearer ${session.sessionToken}")
            .post(bodyJson.toString().toRequestBody(jsonMediaType))
            .build()

        return runCatching {
            http.newCall(request).execute().use { resp ->
                if (!resp.isSuccessful) return@use null
                val bodyStr = resp.body?.string() ?: return@use null
                val json = JSONObject(bodyStr)
                GuidanceResult(
                    state = json.optString("state", ""),
                    instruction = json.optString("instruction", "")
                )
            }
        }.getOrNull()
    }

    fun setPaused(session: BlipSession, paused: Boolean): Boolean {
        val action = if (paused) "pause" else "resume"
        val request = Request.Builder()
            .url("$baseUrl/api/session/$action?session_id=${session.sessionId}")
            .header("Authorization", "Bearer ${session.sessionToken}")
            .post("".toRequestBody(null))
            .build()

        return runCatching {
            http.newCall(request).execute().use { it.isSuccessful }
        }.getOrDefault(false)
    }

    fun stopSession(session: BlipSession) {
        val request = Request.Builder()
            .url("$baseUrl/api/session/stop?session_id=${session.sessionId}")
            .header("Authorization", "Bearer ${session.sessionToken}")
            .post("".toRequestBody(null))
            .build()

        runCatching {
            http.newCall(request).execute().close()
        }
    }
}
