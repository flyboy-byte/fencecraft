package com.flyboybyte.fencecraft.collar

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.BatteryManager
import android.os.Handler
import android.os.HandlerThread
import android.os.IBinder
import android.os.PowerManager
import android.os.SystemClock
import android.os.VibrationEffect
import android.os.Vibrator
import java.time.Instant

// The phone as a collar, all day in the background: the firmware core runs on one thread, wakes only when it asked
// to (or when a fix arrives), and the phone's GPS is on only while the firmware has its GPS on, as on a collar. The
// screen reads Live; nothing here depends on the screen being open.
class CollarService : Service() {

    // What the screen shows. Written by the service thread, read by the activity.
    object Live {
        @Volatile var running = false
        @Volatile var reading: NativeCollar.Reading? = null
        @Volatile var lastFix: Location? = null
        @Volatile var gpsOn = false
        @Volatile var startedElapsed = 0L
        val track = ArrayDeque<Triple<Double, Double, String>>()  // lat, lon, state; guarded by itself
        @Volatile var fixes = 0
        @Volatile var watching = false  // the screen is open: step every second for it
    }

    private lateinit var thread: HandlerThread
    private lateinit var handler: Handler
    private lateinit var lm: LocationManager
    private lateinit var log: WalkLog
    private var wake: PowerManager.WakeLock? = null
    private val tone = Tone()
    private var nextWake = 0.0
    private var lastState = ""
    private var lastPulses = 0
    private var lastBuzz = 0
    private var prevFix: Location? = null
    private var lastNote = 0L
    private val wallAtStart = System.currentTimeMillis()
    private val elapsedAtStart = SystemClock.elapsedRealtime()

    // One clock for the firmware: monotonic (never jumps with a network time change), logged as wall time.
    private fun nowMs() = SystemClock.elapsedRealtime().toDouble()
    private fun wall(ms: Double) = wallAtStart + (ms.toLong() - elapsedAtStart)

    private val listener = LocationListener { loc -> onFix(loc) }

    @SuppressLint("MissingPermission")
    private fun gps(on: Boolean) {
        if (on) lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1000L, 0f, listener, thread.looper)
        else lm.removeUpdates(listener)
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (Live.running) return START_NOT_STICKY
        val points = Prefs.corners(this)
        if (points.size < 3) { stopSelf(); return START_NOT_STICKY }
        startForeground(1, note("Starting", "Waiting for GPS"), ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
        lm = getSystemService(LocationManager::class.java)
        log = WalkLog(this)
        // The CPU must keep the firmware's schedule while the screen is off and the GPS is asleep; the firmware sleeps
        // between wakes, so this costs little next to the GPS.
        wake = getSystemService(PowerManager::class.java)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "fencecraft:collar").apply { acquire() }
        thread = HandlerThread("collar").also { it.start() }
        handler = Handler(thread.looper)
        val zoneM = Prefs.zoneM(this)
        handler.post {
            NativeCollar.fenceClear()
            for ((lat, lon) in points) NativeCollar.fenceAdd(Math.round(lat * 1e7).toInt(), Math.round(lon * 1e7).toInt())
            if (NativeCollar.fenceCommit(1, Math.round(zoneM * 10).toInt()) <= 0) {
                Live.reading = null
                stopSelf()
                return@post
            }
            log.start(points, zoneM, Prefs.cornersFrom(this), Instant.now().toString())
            synchronized(Live.track) { Live.track.clear() }
            Live.fixes = 0
            Live.startedElapsed = SystemClock.elapsedRealtime()
            val now = nowMs()
            NativeCollar.boot(now, 1, 0)  // species 1 = cattle, motion from GPS speed (the collar's default)
            nextWake = NativeCollar.wake(now)
            Live.running = true
            logBattery()
            step()
        }
        return START_NOT_STICKY
    }

    // Run the firmware to now, act on what it says, and sleep until it wants waking (at most 1 s, for the screen).
    private fun step() {
        if (!Live.running) return
        val now = nowMs()
        var guard = 0
        while (nextWake < now && guard++ < 10000) nextWake = NativeCollar.wake(nextWake)
        nextWake = NativeCollar.wake(now)
        val r = NativeCollar.reading()
        Live.reading = r
        follow(r, now)
        // Wake when the firmware asked; screen open: at least every second; screen off: at most every 30 s.
        val cap = if (r.buzzerHz > 0) 100L else if (Live.watching) 1000L else 30_000L
        val delay = (nextWake - nowMs()).toLong().coerceIn(20, cap)
        handler.postDelayed(::step, delay)
    }

    private fun follow(r: NativeCollar.Reading, now: Double) {
        val t = wall(now)
        // GPS follows the firmware's GNSS power, so the phone sees what a collar would see (and saves its battery).
        if (r.gnssOn != Live.gpsOn) {
            gps(r.gnssOn)
            Live.gpsOn = r.gnssOn
            log.gps(t, r.gnssOn)
        }
        if (r.buzzerHz != lastBuzz) {
            tone.set(r.buzzerHz)
            if (r.buzzerHz > 0 && lastBuzz == 0) log.cue(t, r.buzzerHz, r.marginM, r.headingOut)
            lastBuzz = r.buzzerHz
        }
        if (r.pulses > lastPulses) {
            lastPulses = r.pulses
            log.pulse(t, r.lastPulseJ, r.marginM)
            getSystemService(Vibrator::class.java)?.vibrate(VibrationEffect.createOneShot(400, 255))
        }
        if (r.state != lastState) {
            log.state(t, r.state, r.marginM)
            lastState = r.state
            notify(r)
        } else if (now - lastNote > 300_000) notify(r)
        if (now - lastBattAt > 600_000) logBattery()
    }

    private var lastBattAt = 0.0
    private fun logBattery() {
        lastBattAt = nowMs()
        val pct = getSystemService(BatteryManager::class.java).getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        log.battery(wall(lastBattAt), pct)
    }

    private fun onFix(loc: Location) {
        val now = nowMs()
        val acc = if (loc.hasAccuracy()) loc.accuracy else 50f
        var speed = if (loc.hasSpeed()) loc.speed else -1f
        var heading = if (loc.hasBearing()) loc.bearing else -1f
        val p = prevFix
        if ((speed < 0 || heading < 0) && p != null) {  // derived from two fixes, as collar.js does
            val dt = (loc.elapsedRealtimeNanos - p.elapsedRealtimeNanos) / 1e9f
            if (dt > 0) {
                if (speed < 0) speed = p.distanceTo(loc) / dt
                if (heading < 0) heading = (p.bearingTo(loc) + 360f) % 360f
            }
        }
        if (speed < 0) speed = 0f
        if (heading < 0) heading = 0f
        prevFix = loc
        Live.lastFix = loc
        Live.fixes++
        val timeS = loc.time / 1000
        log.fix(wall(now), timeS, loc.latitude, loc.longitude, acc, speed, heading)
        NativeCollar.fix(now, timeS, Math.round(loc.latitude * 1e7).toInt(), Math.round(loc.longitude * 1e7).toInt(),
            NativeCollar.hdop(acc), NativeCollar.sats(acc), speed, heading)
        val r = Live.reading
        synchronized(Live.track) {
            Live.track.addLast(Triple(loc.latitude, loc.longitude, r?.state ?: "safe"))
            while (Live.track.size > 3600) Live.track.removeFirst()
        }
        handler.removeCallbacksAndMessages(null)
        step()
    }

    private fun notify(r: NativeCollar.Reading) {
        lastNote = nowMs().toLong()
        val m = r.marginM?.let { if (it >= 0) ft(it.toDouble()) + " inside" else ft(-it.toDouble()) + " outside" } ?: "no fix yet"
        getSystemService(NotificationManager::class.java)
            .notify(1, note(r.state.replaceFirstChar { it.uppercase() }, "$m · ${r.audioCues} tones · ${r.pulses} pulses"))
    }

    private fun note(title: String, text: String): Notification {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel("collar", "Collar running", NotificationManager.IMPORTANCE_LOW))
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        return Notification.Builder(this, "collar").setSmallIcon(android.R.drawable.ic_menu_mylocation)
            .setContentTitle("Collar: $title").setContentText(text).setOngoing(true).setContentIntent(open).build()
    }

    override fun onDestroy() {
        tone.stop()
        if (::handler.isInitialized) {
            handler.removeCallbacksAndMessages(null)
            lm.removeUpdates(listener)
            handler.post {  // on the collar thread, after anything already running there
                if (Live.running) logBattery()
                log.close()
                Live.running = false
                Live.gpsOn = false
            }
            thread.quitSafely()
        } else Live.running = false
        wake?.let { if (it.isHeld) it.release() }
        super.onDestroy()
    }

    companion object {
        fun start(ctx: Context) = ctx.startForegroundService(Intent(ctx, CollarService::class.java))
        fun stop(ctx: Context) = ctx.stopService(Intent(ctx, CollarService::class.java))
    }
}
