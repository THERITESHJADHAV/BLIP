package com.blip.assistant

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity

/**
 * Minimal launcher activity requesting explicit overlay & MediaProjection permissions.
 */
class MainActivity : AppCompatActivity() {

    private lateinit var backendUrlInput: EditText
    private lateinit var goalInput: EditText
    private lateinit var statusText: TextView

    private val projectionLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK && result.data != null) {
            val serviceIntent = Intent(this, ScreenCaptureService::class.java).apply {
                action = ScreenCaptureService.ACTION_START
                putExtra(ScreenCaptureService.EXTRA_RESULT_CODE, result.resultCode)
                putExtra(ScreenCaptureService.EXTRA_RESULT_DATA, result.data)
                putExtra(ScreenCaptureService.EXTRA_USER_GOAL, goalInput.text?.toString()?.trim())
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(serviceIntent)
            } else {
                startService(serviceIntent)
            }
            statusText.text = getString(R.string.status_active)
            // Minimize BLIP launcher so the user can immediately interact with other apps
            moveTaskToBack(true)
        } else {
            statusText.text = getString(R.string.status_permission_denied)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        backendUrlInput = findViewById(R.id.input_backend_url)
        backendUrlInput.setText(BlipConfig.getBackendUrl(this))
        goalInput = findViewById(R.id.input_goal)
        statusText = findViewById(R.id.text_status)
        val startBtn: Button = findViewById(R.id.btn_start_blip)
        val stopBtn: Button = findViewById(R.id.btn_stop_blip)

        startBtn.setOnClickListener {
            val enteredUrl = backendUrlInput.text?.toString()?.trim().orEmpty()
            if (enteredUrl.isNotEmpty()) {
                BlipConfig.saveBackendUrl(this, enteredUrl)
            }
            if (!Settings.canDrawOverlays(this)) {
                val overlayIntent = Intent(
                    Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                    Uri.parse("package:$packageName")
                )
                startActivity(overlayIntent)
                statusText.text = getString(R.string.status_grant_overlay)
                return@setOnClickListener
            }

            val projectionManager =
                getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
            projectionLauncher.launch(projectionManager.createScreenCaptureIntent())
        }

        stopBtn.setOnClickListener {
            val stopIntent = Intent(this, ScreenCaptureService::class.java).apply {
                action = ScreenCaptureService.ACTION_STOP
            }
            startService(stopIntent)
            statusText.text = getString(R.string.status_stopped)
        }
    }
}
