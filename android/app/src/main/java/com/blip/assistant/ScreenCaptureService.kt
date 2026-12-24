package com.blip.assistant

import android.app.Activity
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.IBinder
import android.speech.tts.TextToSpeech
import android.util.DisplayMetrics
import android.view.WindowManager
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.util.Locale

/**
 * Foreground service managing explicit MediaProjection screen capture.
 * - Respects FLAG_SECURE protected windows (Android blanks them automatically).
 * - Stops immediately on user Stop action or MediaProjection permission revocation.
 */
class ScreenCaptureService : Service() {

    companion object {
        const val ACTION_START = "com.blip.assistant.ACTION_START"
        const val ACTION_STOP = "com.blip.assistant.ACTION_STOP"
        const val EXTRA_RESULT_CODE = "result_code"
        const val EXTRA_RESULT_DATA = "result_data"
        const val EXTRA_USER_GOAL = "user_goal"
        private const val CHANNEL_ID = "blip_capture_channel"
        private const val NOTIFICATION_ID = 1001
    }

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private lateinit var backendClient: BackendClient

    private var mediaProjection: MediaProjection? = null
    private var virtualDisplay: VirtualDisplay? = null
    private var imageReader: ImageReader? = null
    private var captureJob: Job? = null
    private var activeSession: BlipSession? = null
    private var overlayManager: OverlayManager? = null
    private var tts: TextToSpeech? = null
    @Volatile
    private var ttsReady: Boolean = false
    @Volatile
    private var voiceEnabled: Boolean = true
    private var lastSpokenInstruction: String = ""
    @Volatile
    private var forceNextUpload: Boolean = true
    private var lastFrameSignature: Long = 0L
    private var lastUploadTimeMs: Long = 0L

    private val projectionCallback = object : MediaProjection.Callback() {
        override fun onStop() {
            // System or user revoked MediaProjection permission
            stopEverything()
        }
    }

    override fun onCreate() {
        super.onCreate()
        backendClient = BackendClient(BlipConfig.getBackendUrl(this))
        tts = TextToSpeech(this) { status ->
            if (status == TextToSpeech.SUCCESS) {
                tts?.language = Locale.US
                tts?.setSpeechRate(1.0f)
                ttsReady = true
            }
        }
    }

    private fun speakGuidance(result: GuidanceResult?) {
        if (result == null || !voiceEnabled || !ttsReady) return
        val text = result.instruction.trim()
        if (text.isEmpty() || result.state == "PAUSED" || text == lastSpokenInstruction) return
        lastSpokenInstruction = text
        tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "blip_tts")
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                stopEverything()
                return START_NOT_STICKY
            }
            ACTION_START -> {
                createNotificationChannel()
                startForeground(NOTIFICATION_ID, buildNotification())

                val resultCode = intent.getIntExtra(EXTRA_RESULT_CODE, Activity.RESULT_CANCELED)
                @Suppress("DEPRECATION")
                val resultData: Intent? = intent.getParcelableExtra(EXTRA_RESULT_DATA)
                val userGoal = intent.getStringExtra(EXTRA_USER_GOAL)

                if (resultCode != Activity.RESULT_OK || resultData == null) {
                    stopEverything()
                    return START_NOT_STICKY
                }

                startCapturePipeline(resultCode, resultData, userGoal)
            }
        }
        return START_NOT_STICKY
    }

    private fun startCapturePipeline(resultCode: Int, resultData: Intent, userGoal: String?) {
        val projectionManager = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        val projection = projectionManager.getMediaProjection(resultCode, resultData)
        if (projection == null) {
            stopEverything()
            return
        }

        projection.registerCallback(projectionCallback, null)
        mediaProjection = projection

        val metrics = DisplayMetrics()
        val wm = getSystemService(Context.WINDOW_SERVICE) as WindowManager
        @Suppress("DEPRECATION")
        wm.defaultDisplay.getRealMetrics(metrics)

        val scale = minOf(
            1f,
            BlipConfig.MAX_CAPTURE_DIMENSION.toFloat() / maxOf(metrics.widthPixels, metrics.heightPixels)
        )
        val captureWidth = (metrics.widthPixels * scale).toInt().coerceAtLeast(320)
        val captureHeight = (metrics.heightPixels * scale).toInt().coerceAtLeast(320)

        imageReader = ImageReader.newInstance(captureWidth, captureHeight, PixelFormat.RGBA_8888, 2)
        virtualDisplay = projection.createVirtualDisplay(
            "BLIPScreenCapture",
            captureWidth,
            captureHeight,
            metrics.densityDpi,
            DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
            imageReader!!.surface,
            null,
            null
        )

        captureJob = serviceScope.launch {
            try {
                val session = backendClient.startSession(userGoal)
                activeSession = session

                withContext(Dispatchers.Main) {
                    overlayManager = OverlayManager(
                        context = this@ScreenCaptureService,
                        onSendGoal = { goal ->
                            serviceScope.launch {
                                val res = backendClient.sendVoiceOrText(session, goal)
                                speakGuidance(res)
                                forceNextUpload = true
                            }
                        },
                        onToggleVoice = { enabled ->
                            voiceEnabled = enabled
                            if (!enabled) {
                                tts?.stop()
                            } else {
                                lastSpokenInstruction = ""
                            }
                        },
                        onTogglePause = { paused ->
                            serviceScope.launch {
                                backendClient.setPaused(session, paused)
                                if (paused) {
                                    tts?.stop()
                                } else {
                                    forceNextUpload = true
                                }
                            }
                        },
                        onStopRequested = {
                            stopEverything()
                        }
                    ).also { it.show(session.overlayUrl) }
                }

                while (isActive) {
                    val frameResult = captureCompressedFrame(captureWidth, captureHeight)
                    if (frameResult != null) {
                        val (jpeg, signature) = frameResult
                        val now = System.currentTimeMillis()
                        val changed = signature != lastFrameSignature
                        val idleExpired = (now - lastUploadTimeMs) >= BlipConfig.MAX_IDLE_UPLOAD_MS

                        if (forceNextUpload || changed || idleExpired) {
                            forceNextUpload = false
                            lastFrameSignature = signature
                            lastUploadTimeMs = now
                            val guidance = runCatching { backendClient.uploadFrame(session, jpeg) }.getOrNull()
                            speakGuidance(guidance)
                        }
                    }
                    delay(BlipConfig.POLL_INTERVAL_MS)
                }
            } catch (_: Exception) {
                stopEverything()
            }
        }
    }

    private fun captureCompressedFrame(width: Int, height: Int): Pair<ByteArray, Long>? {
        val reader = imageReader ?: return null
        val image = reader.acquireLatestImage() ?: return null
        return try {
            val plane = image.planes[0]
            val buffer = plane.buffer
            val pixelStride = plane.pixelStride
            val rowStride = plane.rowStride
            val rowPadding = rowStride - pixelStride * width

            val bitmap = Bitmap.createBitmap(
                width + rowPadding / pixelStride,
                height,
                Bitmap.Config.ARGB_8888
            )
            bitmap.copyPixelsFromBuffer(buffer)
            val cropped = Bitmap.createBitmap(bitmap, 0, 0, width, height)
            bitmap.recycle()

            // Fast sampled signature across screen center to detect UI transitions immediately
            var sig = 17L
            val stepX = maxOf(1, width / 16)
            val stepY = maxOf(1, height / 24)
            var y = height / 10
            while (y < (height * 9) / 10) {
                var x = width / 10
                while (x < (width * 9) / 10) {
                    sig = sig * 31L + (cropped.getPixel(x, y) and 0xF8F8F8)
                    x += stepX
                }
                y += stepY
            }

            ByteArrayOutputStream().use { out ->
                cropped.compress(Bitmap.CompressFormat.JPEG, BlipConfig.JPEG_QUALITY, out)
                cropped.recycle()
                Pair(out.toByteArray(), sig)
            }
        } finally {
            image.close()
        }
    }

    private fun stopEverything() {
        captureJob?.cancel()
        captureJob = null

        activeSession?.let { session ->
            serviceScope.launch { backendClient.stopSession(session) }
        }
        activeSession = null

        virtualDisplay?.release()
        virtualDisplay = null
        imageReader?.close()
        imageReader = null
        mediaProjection?.unregisterCallback(projectionCallback)
        mediaProjection?.stop()
        mediaProjection = null

        serviceScope.launch(Dispatchers.Main) {
            overlayManager?.hide()
            overlayManager = null
            stopForeground(STOP_FOREGROUND_REMOVE)
            stopSelf()
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "BLIP Screen Guidance",
                NotificationManager.IMPORTANCE_LOW
            )
            val nm = getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val stopIntent = Intent(this, ScreenCaptureService::class.java).apply {
            action = ACTION_STOP
        }
        val stopPending = PendingIntent.getService(
            this,
            0,
            stopIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("BLIP Guidance Active")
            .setContentText("Observing screen with your permission. Tap Stop to end.")
            .setSmallIcon(android.R.drawable.ic_menu_view)
            .setOngoing(true)
            .addAction(android.R.drawable.ic_menu_close_clear_cancel, "Stop", stopPending)
            .build()
    }

    override fun onDestroy() {
        tts?.stop()
        tts?.shutdown()
        tts = null
        ttsReady = false
        super.onDestroy()
        serviceScope.cancel()
    }
}
