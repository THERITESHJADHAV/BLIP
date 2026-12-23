package com.blip.assistant

/**
 * Centralized configuration for the minimal Android native shell.
 * No AI logic or automation APIs exist in the Android layer.
 */
object BlipConfig {
    val backendBaseUrl: String = BuildConfig.BLIP_BACKEND_URL.trimEnd('/')
    const val CAPTURE_INTERVAL_MS: Long = 2500L
    const val JPEG_QUALITY: Int = 60
    const val MAX_CAPTURE_DIMENSION: Int = 1280
}
