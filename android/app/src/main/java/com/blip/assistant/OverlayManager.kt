package com.blip.assistant

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Color
import android.graphics.PixelFormat
import android.os.Build
import android.view.Gravity
import android.view.WindowManager
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout

/**
 * Manages the dual-layer guidance overlay:
 * 1. Full-screen ALWAYS NON-TOUCHABLE WebView for highlights, arrows, and instruction bubbles.
 *    Uses alpha <= 0.8f so Android 12+ never blocks touches to underlying apps.
 * 2. Compact WRAP_CONTENT touchable floating control dock for Ask / Pause / Stop.
 *
 * Never injects, forwards, or simulates touches into underlying applications.
 */
class OverlayManager(
    private val context: Context,
    private val onSendGoal: (String) -> Unit,
    private val onToggleVoice: (Boolean) -> Unit,
    private val onTogglePause: (Boolean) -> Unit,
    private val onStopRequested: () -> Unit
) {
    private val windowManager = context.getSystemService(Context.WINDOW_SERVICE) as WindowManager
    private var guidanceWebView: WebView? = null
    private var controlDock: LinearLayout? = null
    private var inputDock: LinearLayout? = null
    private var isPaused = false
    private var isVoiceEnabled = true

    @SuppressLint("SetJavaScriptEnabled")
    fun show(overlayUrl: String) {
        if (guidanceWebView != null) return

        val overlayType = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE
        }

        // Layer 1: Permanently non-touchable full-screen guidance WebView
        val webView = WebView(context).apply {
            setBackgroundColor(Color.TRANSPARENT)
            clearCache(true)
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.cacheMode = android.webkit.WebSettings.LOAD_NO_CACHE
            webViewClient = WebViewClient()
            loadUrl(overlayUrl)
        }

        val guidanceParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
                WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
            PixelFormat.TRANSLUCENT
        ).apply {
            // Android 12+ (API 31+) blocks touches through overlays with alpha > 0.8f
            alpha = 0.8f
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                layoutInDisplayCutoutMode =
                    WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
            }
        }
        windowManager.addView(webView, guidanceParams)
        guidanceWebView = webView

        // Layer 2: Compact touchable control dock (WRAP_CONTENT only; touches outside pass through)
        val dock = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(12, 8, 12, 8)
            setBackgroundColor(Color.parseColor("#CC0F172A"))
        }

        val askBtn = Button(context).apply {
            text = "Ask"
            textSize = 11f
            isSingleLine = true
            setOnClickListener { toggleInputDock(overlayType) }
        }

        val voiceBtn = Button(context).apply {
            text = "Mute"
            textSize = 11f
            isSingleLine = true
            setOnClickListener {
                isVoiceEnabled = !isVoiceEnabled
                text = if (isVoiceEnabled) "Mute" else "Unmute"
                onToggleVoice(isVoiceEnabled)
            }
        }

        val pauseBtn = Button(context).apply {
            text = "Pause"
            textSize = 11f
            isSingleLine = true
            setOnClickListener {
                isPaused = !isPaused
                text = if (isPaused) "Resume" else "Pause"
                onTogglePause(isPaused)
            }
        }

        val stopBtn = Button(context).apply {
            text = "Stop"
            textSize = 11f
            isSingleLine = true
            setOnClickListener { onStopRequested() }
        }

        dock.addView(askBtn)
        dock.addView(voiceBtn)
        dock.addView(pauseBtn)
        dock.addView(stopBtn)

        val dockParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.END
            x = 20
            y = 100
            alpha = 0.8f
        }

        windowManager.addView(dock, dockParams)
        controlDock = dock
    }

    private fun toggleInputDock(overlayType: Int) {
        if (inputDock != null) {
            hideInputDock()
            return
        }

        val container = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(16, 12, 16, 12)
            setBackgroundColor(Color.parseColor("#EE0F172A"))
        }

        val input = EditText(context).apply {
            hint = "What do you want to do?"
            setHintTextColor(Color.LTGRAY)
            setTextColor(Color.WHITE)
            minWidth = 420
            maxWidth = 600
            isSingleLine = true
        }

        val sendBtn = Button(context).apply {
            text = "Go"
            textSize = 12f
            setOnClickListener {
                val goal = input.text?.toString()?.trim().orEmpty()
                if (goal.isNotEmpty()) {
                    onSendGoal(goal)
                }
                hideInputDock()
            }
        }

        val cancelBtn = Button(context).apply {
            text = "X"
            textSize = 12f
            setOnClickListener { hideInputDock() }
        }

        container.addView(input)
        container.addView(sendBtn)
        container.addView(cancelBtn)

        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.END
            x = 20
            y = 220
        }

        windowManager.addView(container, params)
        inputDock = container
    }

    private fun hideInputDock() {
        inputDock?.let { runCatching { windowManager.removeView(it) } }
        inputDock = null
    }

    fun hide() {
        hideInputDock()
        guidanceWebView?.let {
            runCatching { windowManager.removeView(it) }
            it.destroy()
        }
        guidanceWebView = null

        controlDock?.let {
            runCatching { windowManager.removeView(it) }
        }
        controlDock = null
    }
}
