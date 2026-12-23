package com.blip.assistant

/**
 * Centralized configuration for the minimal Android native shell.
 * No AI logic or automation APIs exist in the Android layer.
 */
object BlipConfig {
    val backendBaseUrl: String = BuildConfig.BLIP_BACKEND_URL.trimEnd('/')
    const val POLL_INTERVAL_MS: Long = 1200L
    const val MAX_IDLE_UPLOAD_MS: Long = 7000L
    const val JPEG_QUALITY: Int = 55
    const val MAX_CAPTURE_DIMENSION: Int = 960
}
