package com.flyboybyte.fencecraft.collar

import android.Manifest
import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.location.GnssStatus
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.BatteryManager
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.provider.Settings
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.util.UUID

// GPS log mode (Codex PR #110): no firmware, no fence. Asks the GPS for up to 20 s about once a minute and keeps a fix
// at 25 m or better, writing every attempt (kept or skipped, with why) to a JSONL day log. For a normal day in a pocket:
// how often a phone gets a usable fix, where it doesn't, and what that costs in battery.
class LoggerService : Service() {
    companion object {
        const val ACTION_MARK = "com.flyboybyte.fencecraft.LOG_MARK"
        const val MARK_LABEL = "label"
        private const val ACTION_STOP = "com.flyboybyte.fencecraft.LOG_STOP"
        private const val TIMEOUT_MS = 20_000L

        var running = false
            private set
        var kept = 0
            private set
        var skipped = 0
            private set
        var detail = ""
            private set

        fun logFile(context: Context) = File(context.noBackupFilesDir, "gnss-day-log.jsonl")
    }

    private val handler = Handler(Looper.getMainLooper())
    private val locations by lazy { requireNotNull(getSystemService(LocationManager::class.java)) }
    private val notifications by lazy { requireNotNull(getSystemService(NotificationManager::class.java)) }
    private val battery by lazy { getSystemService(BatteryManager::class.java) }
    private var wakeLock: PowerManager.WakeLock? = null
    private var session = ""
    private var intervalMs = 60_000L  // Prefs.logEveryMin: 1 (more tries a day) or 5 (the collar's routine fix)
    private var attemptStartedMs: Long? = null
    private var lastRejection: String? = null
    private var lastAccuracy: Float? = null
    private var satellitesUsed: Int? = null

    private val locationListener = object : LocationListener {
        override fun onLocationChanged(location: Location) = onFix(location)

        override fun onProviderEnabled(provider: String) = Unit

        override fun onProviderDisabled(provider: String) {
            finishAttempt(null, "provider_disabled")
        }

        @Deprecated("Required by the Android 10 LocationListener interface")
        override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) = Unit
    }
    private val satelliteListener = object : GnssStatus.Callback() {
        override fun onSatelliteStatusChanged(status: GnssStatus) {
            if (attemptStartedMs != null) {
                satellitesUsed = (0 until status.satelliteCount).count(status::usedInFix)
            }
        }
    }
    private val startAttempt = Runnable { beginAttempt() }
    private val timeout = Runnable { finishAttempt(null, lastRejection ?: "timeout") }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> stopSelf()
            ACTION_MARK -> if (running) {
                val label = intent.getStringExtra(MARK_LABEL)?.trim()?.take(80).orEmpty()
                append(record("mark").put("label", label.ifBlank { "Marker" }))
            } else stopSelf()
            else -> if (!running) startLogging()
        }
        return START_NOT_STICKY
    }

    private fun startLogging() {
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            detail = "Allow precise location to start logging."
            stopSelf()
            return
        }
        notifications.createNotificationChannel(NotificationChannel(
            "gnss-log", "GPS logging", NotificationManager.IMPORTANCE_LOW,
        ))
        kept = 0
        skipped = 0
        detail = "Waiting for a fix"
        try {
            startForeground(2, notification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
        } catch (_: SecurityException) {
            detail = "Android could not start location logging."
            stopSelf()
            return
        }
        intervalMs = Prefs.logEveryMin(this) * 60_000L
        session = UUID.randomUUID().toString()
        if (!append(record("start").put("schema", 1).put("provider", LocationManager.GPS_PROVIDER)
                .put("intervalMs", intervalMs).put("timeoutMs", TIMEOUT_MS)
                .put("maxAccuracyM", MAX_ACCURACY_METRES.toDouble()).put("maxFixAgeMs", MAX_FIX_AGE_MS))) return

        // The same screen-off tradeoff as 0.2.0. GPS itself is requested only during attempts.
        wakeLock = getSystemService(PowerManager::class.java)
            ?.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "fencecraft:gps-log")?.apply { acquire() }
        running = true
        beginAttempt()
    }

    @SuppressLint("MissingPermission")
    private fun beginAttempt() {
        if (!running) return
        attemptStartedMs = SystemClock.elapsedRealtime()
        lastRejection = null
        lastAccuracy = null
        satellitesUsed = null
        try {
            if (!locations.isProviderEnabled(LocationManager.GPS_PROVIDER)) {
                finishAttempt(null, "provider_disabled")
                return
            }
            locations.registerGnssStatusCallback(satelliteListener, handler)
            locations.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1_000L, 0f, locationListener, handler.looper)
            handler.postDelayed(timeout, TIMEOUT_MS)
        } catch (_: SecurityException) {
            detail = "Precise location permission was removed."
            stopSelf()
        } catch (_: IllegalArgumentException) {
            finishAttempt(null, "provider_unavailable")
        }
    }

    private fun onFix(location: Location) {
        val started = attemptStartedMs ?: return
        val acquired = location.elapsedRealtimeNanos / 1_000_000L
        val accuracy = location.accuracy.takeIf { location.hasAccuracy() && it.isFinite() && it >= 0 }
        val reason = rejectionReason(acquired, SystemClock.elapsedRealtime(), started, accuracy)
        if (reason == null) {
            finishAttempt(location, null)
        } else {
            lastRejection = reason
            lastAccuracy = accuracy
        }
    }

    private fun finishAttempt(location: Location?, reason: String?) {
        val started = attemptStartedMs ?: return
        clearAttempt()
        val elapsed = SystemClock.elapsedRealtime() - started
        val row = record("attempt").put("durationMs", elapsed)
        satellitesUsed?.let { row.put("satellitesUsed", it) }
        if (location != null) {
            row.put("result", "fix").put("lat", location.latitude).put("lon", location.longitude)
                .put("fixUtcMs", location.time).put("fixElapsedNs", location.elapsedRealtimeNanos)
                .put("accuracyM", location.accuracy.toDouble())
            if (location.hasSpeed()) row.put("speedMps", location.speed.toDouble())
            if (location.hasBearing()) row.put("bearingDeg", location.bearing.toDouble())
        } else {
            row.put("result", "skipped").put("reason", reason)
            lastAccuracy?.let { row.put("accuracyM", it.toDouble()) }
        }
        if (!append(row)) return
        if (location != null) kept++ else skipped++
        detail = if (reason == null) "Last fix kept" else "Last attempt: " + reason.replace('_', ' ')
        notifications.notify(2, notification())
        handler.postDelayed(startAttempt, (intervalMs - elapsed).coerceAtLeast(0))
    }

    private fun clearAttempt() {
        if (attemptStartedMs == null) return
        attemptStartedMs = null
        handler.removeCallbacks(timeout)
        locations.removeUpdates(locationListener)
        locations.unregisterGnssStatusCallback(satelliteListener)
    }

    private fun record(type: String): JSONObject {
        val row = JSONObject().put("type", type).put("session", session)
            .put("utcMs", System.currentTimeMillis()).put("elapsedMs", SystemClock.elapsedRealtime())
        val pct = battery?.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        row.put("airplaneMode", Settings.Global.getInt(contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) != 0)
        if (pct != null && pct in 0..100) row.put("batteryPct", pct)
        return row
    }

    private fun append(row: JSONObject): Boolean = try {
        logFile(this).appendText(row.toString() + "\n")
        true
    } catch (_: IOException) {
        detail = "Could not write the GPS log."
        stopSelf()
        false
    }

    private fun notification(): Notification {
        val flags = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), flags)
        val stop = PendingIntent.getService(this, 1, Intent(this, LoggerService::class.java).setAction(ACTION_STOP), flags)
        return Notification.Builder(this, "gnss-log")
            .setContentTitle("Fencecraft GPS log")
            .setContentText("$kept kept · $skipped skipped")
            .setSmallIcon(android.R.drawable.ic_menu_mylocation)
            .setContentIntent(open).setOngoing(true).setOnlyAlertOnce(true)
            .addAction(Notification.Action.Builder(null, "Stop", stop).build()).build()
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        clearAttempt()
        if (running) append(record("stop"))
        running = false
        wakeLock?.release()
        super.onDestroy()
    }
}
