package com.blip.assistant

import android.content.Context

/**
 * Centralized configuration for the minimal Android native shell.
 * No AI logic or automation APIs exist in the Android layer.
 */
object BlipConfig {
    private const val PREFS_NAME = "blip_prefs"
    private const val KEY_BACKEND_URL = "backend_url"

    val defaultBackendBaseUrl: String = BuildConfig.BLIP_BACKEND_URL.trimEnd('/')
    const val POLL_INTERVAL_MS: Long = 1200L
    const val MAX_IDLE_UPLOAD_MS: Long = 7000L
    const val JPEG_QUALITY: Int = 55
    const val MAX_CAPTURE_DIMENSION: Int = 960

    fun getBackendUrl(context: Context): String {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val saved = prefs.getString(KEY_BACKEND_URL, null)?.trim()?.trimEnd('/')
        return if (!saved.isNullOrEmpty()) saved else defaultBackendBaseUrl
    }

    fun saveBackendUrl(context: Context, url: String) {
        val cleaned = url.trim().trimEnd('/')
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putString(KEY_BACKEND_URL, cleaned)
            .apply()
    }
}
