package com.flyboybyte.fencecraft.collar

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.text.InputType
import android.view.Gravity
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import kotlin.math.cos

// One screen: set a fence (a square around you, or corners marked where you stand), start the collar, put the phone
// in a pocket. The collar keeps running with the screen off; open the app to see it, share the day's log after.
class MainActivity : Activity() {
    private lateinit var fence: FenceView
    private lateinit var status: TextView
    private lateinit var why: TextView
    private lateinit var setup: LinearLayout
    private lateinit var startBtn: Button
    private lateinit var stopBtn: Button
    private lateinit var shareBtn: Button
    private lateinit var squareM: EditText
    private lateinit var zoneM: EditText
    private val ui = Handler(Looper.getMainLooper())
    private var fix: Location? = null
    private var gpsOn = false
    private val listener = LocationListener { fix = it; refresh() }

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        window.statusBarColor = Color.BLACK
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(Color.rgb(16, 22, 18)) }
        fence = FenceView(this)
        root.addView(fence, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))
        val panel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(32, 24, 32, 32) }
        status = text(18f, Color.WHITE)
        why = text(14f, Color.LTGRAY)
        panel.addView(status)
        panel.addView(why)

        setup = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        squareM = number(Prefs.squareM(this))
        zoneM = number(Prefs.zoneM(this).toFloat())
        setup.addView(row(label("Square (m)"), squareM, label("Warning zone (m)"), zoneM))
        setup.addView(row(
            button("Square around me") { makeSquare() },
            button("Mark corner") { markCorner() },
        ))
        setup.addView(row(
            button("Undo") { setCorners(Prefs.corners(this).dropLast(1), Prefs.cornersFrom(this)) },
            button("Clear") { setCorners(emptyList(), "unknown") },
        ))
        panel.addView(setup)
        startBtn = button("Start collar") { start() }
        stopBtn = button("Stop") { CollarService.stop(this); ui.postDelayed({ refresh() }, 300) }
        shareBtn = button("Share log") { share() }
        panel.addView(row(startBtn, stopBtn, shareBtn))
        root.addView(ScrollView(this).apply { addView(panel) }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        setContentView(root)

        val need = mutableListOf(Manifest.permission.ACCESS_FINE_LOCATION)
        if (Build.VERSION.SDK_INT >= 33) need += Manifest.permission.POST_NOTIFICATIONS
        val missing = need.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isNotEmpty()) requestPermissions(missing.toTypedArray(), 1)
    }

    override fun onRequestPermissionsResult(code: Int, perms: Array<out String>, results: IntArray) {
        setupGps()
    }

    override fun onResume() {
        super.onResume()
        setupGps()
        tick()
    }

    override fun onPause() {
        super.onPause()
        ui.removeCallbacksAndMessages(null)
        stopSetupGps()
    }

    private fun tick() {
        refresh()
        ui.postDelayed(::tick, 500)
    }

    // While setting up (collar not running), the screen has its own GPS for marking corners. Off once it runs.
    @SuppressLint("MissingPermission")
    private fun setupGps() {
        if (gpsOn || CollarService.Live.running) return
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) return
        getSystemService(LocationManager::class.java)
            .requestLocationUpdates(LocationManager.GPS_PROVIDER, 1000L, 0f, listener, Looper.getMainLooper())
        gpsOn = true
    }

    private fun stopSetupGps() {
        if (!gpsOn) return
        getSystemService(LocationManager::class.java).removeUpdates(listener)
        gpsOn = false
    }

    private fun setCorners(c: List<Pair<Double, Double>>, from: String) {
        Prefs.setCorners(this, c, from)
        refresh()
    }

    private fun makeSquare() {
        val f = fix ?: return toast("Waiting for GPS")
        val side = squareM.text.toString().toFloatOrNull() ?: return toast("Square size?")
        Prefs.setSquareM(this, side)
        val h = side / 2.0
        val mLat = 1 / 111195.0
        val mLon = 1 / (111195.0 * cos(Math.toRadians(f.latitude)))
        setCorners(listOf(-h to -h, -h to h, h to h, h to -h).map { (y, x) -> f.latitude + y * mLat to f.longitude + x * mLon },
            "square")
    }

    private fun markCorner() {
        val f = fix ?: return toast("Waiting for GPS")
        val add = {
            val c = Prefs.corners(this)
            val from = if (c.isEmpty() || Prefs.cornersFrom(this) == "gps") "gps" else "mixed"
            setCorners(c + (f.latitude to f.longitude), from)
        }
        if (f.accuracy > 10) AlertDialog.Builder(this).setMessage("GPS is only good to ±%.0f m here. Mark anyway?".format(f.accuracy))
            .setPositiveButton("Mark") { _, _ -> add() }.setNegativeButton("Cancel", null).show()
        else add()
    }

    private fun start() {
        if (Prefs.corners(this).size < 3) return toast("Set a fence first: 3 corners or more")
        val z = zoneM.text.toString().toFloatOrNull() ?: return toast("Warning zone width?")
        Prefs.setZoneM(this, z)
        stopSetupGps()
        CollarService.start(this)
        ui.postDelayed({
            if (!CollarService.Live.running) toast("The collar refused this fence (too many corners, or they cross)")
        }, 1500)
    }

    private fun share() {
        val uri = WalkLog(this).saveToDownloads() ?: return toast("No walk recorded yet")
        toast("Saved to Downloads/Fencecraft")
        startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply {
            type = "application/json"
            putExtra(Intent.EXTRA_STREAM, uri)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }, "Share the walk"))
    }

    private fun refresh() {
        val live = CollarService.Live
        val running = live.running
        val r = live.reading
        val f = if (running) live.lastFix else fix
        fence.corners = Prefs.corners(this)
        fence.me = f?.let { it.latitude to it.longitude }
        fence.track = synchronized(live.track) { live.track.toList() }
        fence.invalidate()
        setup.visibility = if (running) android.view.View.GONE else android.view.View.VISIBLE
        startBtn.isEnabled = !running
        stopBtn.isEnabled = running
        shareBtn.isEnabled = !running && WalkLog(this).hasWalk()
        val acc = f?.let { if (it.hasAccuracy()) "±%.0f m".format(it.accuracy) else "?" } ?: "no fix"
        if (!running || r == null) {
            val n = fence.corners.size
            status.text = "Not running · GPS $acc · $n corner${if (n == 1) "" else "s"}"
            why.text = if (n < 3) "Make a square around you, or walk to each corner and tap Mark corner. Then Start."
            else "Stand inside, tap Start, put the phone in a pocket. It keeps running with the screen off."
            return
        }
        val margin = r.marginM?.let { if (it >= 0) "%.0f m inside".format(it) else "%.0f m outside".format(-it) } ?: "–"
        val mins = (SystemClock.elapsedRealtime() - live.startedElapsed) / 60000
        status.text = "${r.state.uppercase()} · $margin\nGPS ${if (live.gpsOn) "on $acc" else "off (saving battery)"} · " +
            "${r.audioCues} tones · ${r.pulses} pulses · ${live.fixes} fixes · $mins min"
        status.setTextColor(FenceView.colour(r.state).takeIf { r.state != "idle" } ?: Color.WHITE)
        why.text = explain(r)
    }

    // The walk page's words (app/web/walk/walk.js explain()).
    private fun explain(r: NativeCollar.Reading): String = when (r.state) {
        "safe" -> {
            val w = NativeCollar.SAFE_REASONS.filter { (bit, _) -> r.safeReason and bit != 0 }.values
            "Safe state: no sound, no pulse (${w.joinToString().ifEmpty { "starting up" }}). It waits for a good fix."
        }
        "outside at start" -> "You were outside when the fence started: the collar never pushes an animal it started outside. Walk in."
        "escaped" -> "Escaped: past 3 warning zones. It now only sounds while you walk further away, and may pulse twice to guide you home."
        "pulsing" -> "Pulse sequence: the board charges while the tone rises, then fires only if you are still heading out."
        "warning" -> if (r.headingOut) "Warning: the tone rises for the audio scale. Turn back and it stops; keep going and it pulses."
        else "Warning zone. Turn back toward the middle and the tone stops."
        else -> if (!r.gnssOn) "Far from the line, the collar turns its GPS off between fixes, and so does the phone."
        else "Inside. Walk toward a side: the tone starts at the warning zone."
    }

    private fun toast(s: String) = Toast.makeText(this, s, Toast.LENGTH_SHORT).show()
    private fun text(size: Float, c: Int) = TextView(this).apply { textSize = size; setTextColor(c); setPadding(0, 6, 0, 6) }
    private fun label(s: String) = text(13f, Color.LTGRAY).apply { this.text = s; gravity = Gravity.CENTER_VERTICAL }
    private fun number(v: Float) = EditText(this).apply {
        setText("%.0f".format(v)); inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
        setTextColor(Color.WHITE); minEms = 3
    }
    private fun button(s: String, on: () -> Unit) = Button(this).apply { text = s; setOnClickListener { on() } }
    private fun row(vararg v: android.view.View) = LinearLayout(this).apply {
        orientation = LinearLayout.HORIZONTAL
        for (x in v) addView(x, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
    }
}
