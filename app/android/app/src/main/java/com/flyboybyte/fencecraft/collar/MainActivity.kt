package com.flyboybyte.fencecraft.collar

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.widget.Button
import android.widget.EditText
import android.view.WindowInsets
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import java.io.IOException
import java.time.LocalDate

class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var toggle: Button
    private lateinit var marker: Button
    private lateinit var export: Button
    private val handler = Handler(Looper.getMainLooper())
    private val refresh = object : Runnable {
        override fun run() {
            render()
            handler.postDelayed(this, 1_000)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val column = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val padding = (24 * resources.displayMetrics.density).toInt()
            setOnApplyWindowInsetsListener { view, insets ->
                @Suppress("DEPRECATION")
                val bars = if (Build.VERSION.SDK_INT >= 30) {
                    insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
                } else {
                    android.graphics.Insets.of(
                        insets.systemWindowInsetLeft, insets.systemWindowInsetTop,
                        insets.systemWindowInsetRight, insets.systemWindowInsetBottom,
                    )
                }
                view.setPadding(padding + bars.left, padding + bars.top, padding + bars.right, padding + bars.bottom)
                insets
            }
            setPadding(padding, padding, padding, padding)
        }
        column.addView(TextView(this).apply {
            text = "GPS log"
            textSize = 28f
        })
        status = TextView(this).also { column.addView(it) }
        toggle = Button(this).apply {
            setOnClickListener {
                if (CollarService.running) stopService(serviceIntent()) else requestStart()
            }
        }.also { column.addView(it) }
        marker = Button(this).apply {
            text = "Mark"
            setOnClickListener { mark() }
        }.also { column.addView(it) }
        export = Button(this).apply {
            text = "Export log"
            setOnClickListener {
                val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("application/x-ndjson")
                    .putExtra(Intent.EXTRA_TITLE, "fencecraft-gps-${LocalDate.now()}.jsonl")
                startActivityForResult(intent, EXPORT_REQUEST)
            }
        }.also { column.addView(it) }
        setContentView(column)
        render()
    }

    override fun onResume() {
        super.onResume()
        handler.post(refresh)
    }

    override fun onPause() {
        handler.removeCallbacks(refresh)
        super.onPause()
    }

    private fun render() {
        val logging = CollarService.running
        toggle.text = if (logging) "Stop logging" else "Start logging"
        val state = if (logging) "Logging · once a minute" else "Logging is off"
        val counts = "${CollarService.kept} kept · ${CollarService.skipped} skipped this session"
        status.text = listOf(state, counts, CollarService.detail).filter { it.isNotBlank() }.joinToString("\n")
        marker.isEnabled = logging
        export.isEnabled = !logging && CollarService.logFile(this).length() > 0
    }

    private fun serviceIntent() = Intent(this, CollarService::class.java)

    private fun requestStart() {
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(
                Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_FINE_LOCATION,
            ), LOCATION_REQUEST)
        } else if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED &&
            getPreferences(MODE_PRIVATE).getBoolean("asked_notification_permission", false).not()
        ) {
            getPreferences(MODE_PRIVATE).edit().putBoolean("asked_notification_permission", true).apply()
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), NOTIFICATION_REQUEST)
        } else {
            startForegroundService(serviceIntent())
        }
    }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<String>, grants: IntArray) {
        super.onRequestPermissionsResult(code, permissions, grants)
        if (code == LOCATION_REQUEST) {
            if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
                requestStart()
            } else {
                toast("Allow precise location to log GPS fixes.")
            }
        }
        if (code == NOTIFICATION_REQUEST) startForegroundService(serviceIntent())
    }

    private fun mark() {
        val input = EditText(this).apply { hint = "For example: stepped outside"; isSingleLine = true }
        AlertDialog.Builder(this).setTitle("Mark this time").setView(input)
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Save") { _, _ ->
                if (CollarService.running) {
                    startService(serviceIntent().setAction(CollarService.ACTION_MARK)
                        .putExtra(CollarService.MARK_LABEL, input.text.toString()))
                }
            }.show()
    }

    override fun onActivityResult(code: Int, result: Int, data: Intent?) {
        super.onActivityResult(code, result, data)
        val uri = data?.data ?: return
        if (code != EXPORT_REQUEST || result != RESULT_OK) return
        val file = CollarService.logFile(this)
        val size = file.length()
        Thread {
            try {
                val destination = contentResolver.openOutputStream(uri) ?: throw IOException("Export unavailable")
                destination.use { out ->
                    file.inputStream().use { input ->
                        val buffer = ByteArray(8192)
                        var remaining = size
                        while (remaining > 0) {
                            val n = input.read(buffer, 0, minOf(buffer.size.toLong(), remaining).toInt())
                            if (n < 0) throw IOException("Incomplete log")
                            out.write(buffer, 0, n)
                            remaining -= n
                        }
                    }
                }
                runOnUiThread { toast("GPS log exported.") }
            } catch (_: IOException) {
                runOnUiThread { toast("Could not export the GPS log.") }
            } catch (_: SecurityException) {
                runOnUiThread { toast("Android denied access to the export location.") }
            }
        }.start()
    }

    private fun toast(message: String) = Toast.makeText(this, message, Toast.LENGTH_LONG).show()

    private companion object {
        const val LOCATION_REQUEST = 1
        const val NOTIFICATION_REQUEST = 2
        const val EXPORT_REQUEST = 3
    }
}
