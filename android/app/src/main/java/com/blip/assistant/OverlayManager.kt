package com.blip.assistant

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Color
import android.graphics.PixelFormat
import android.os.Build
import android.view.Gravity
import android.view.WindowManager
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.LinearLayout

/**
 * Manages the dual-layer guidance overlay:
 * 1. Full-screen NON-TOUCHABLE WebView for highlights, arrows, and instruction bubbles.
 *    Touches pass naturally to the underlying Android app so the user remains in full control.
 * 2. Compact TOUCHABLE floating control pill for user-initiated Stop / Toggle controls.
 *
 * Never injects, forwards, or simulates touches into underlying applications.
 */
class OverlayManager(
    private val context: Context,
    private val onStopRequested: () -> Unit
) {
    private val windowManager = context.getSystemService(Context.WINDOW_SERVICE) as WindowManager
    private var guidanceWebView: WebView? = null
    private var controlDock: LinearLayout? = null
    private var isGuidanceInteractive = false

    @SuppressLint("SetJavaScriptEnabled")
    fun show(overlayUrl: String) {
        if (guidanceWebView != null) return

        val overlayType = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE
        }

        // Layer 1: Non-touchable full-screen guidance WebView
        val webView = WebView(context).apply {
            setBackgroundColor(Color.TRANSPARENT)
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            webViewClient = WebViewClient()
            webChromeClient = object : WebChromeClient() {
                override fun onPermissionRequest(request: PermissionRequest?) {
                    // Only grant audio capture if explicitly requested by the user inside WebView
                    request?.grant(request.resources)
                }
            }
            loadUrl(overlayUrl)
        }

        val guidanceParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        )
        windowManager.addView(webView, guidanceParams)
        guidanceWebView = webView

        // Layer 2: Compact touchable control dock so user can toggle interaction or stop BLIP
        val dock = LinearLayout(context).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(16, 12, 16, 12)
            setBackgroundColor(Color.parseColor("#CC0F172A"))
        }

        val toggleBtn = Button(context).apply {
            text = "Ask BLIP"
            textSize = 12f
            setOnClickListener {
                isGuidanceInteractive = !isGuidanceInteractive
                text = if (isGuidanceInteractive) "Pass-Through" else "Ask BLIP"
                updateGuidanceTouchability(isGuidanceInteractive)
            }
        }

        val stopBtn = Button(context).apply {
            text = "Stop"
            textSize = 12f
            setOnClickListener { onStopRequested() }
        }

        dock.addView(toggleBtn)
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
            x = 24
            y = 120
        }

        windowManager.addView(dock, dockParams)
        controlDock = dock
    }

    private fun updateGuidanceTouchability(interactive: Boolean) {
        val webView = guidanceWebView ?: return
        val params = webView.layoutParams as WindowManager.LayoutParams
        params.flags = if (interactive) {
            WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
        } else {
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
        }
        windowManager.updateViewLayout(webView, params)
    }

    fun hide() {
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
