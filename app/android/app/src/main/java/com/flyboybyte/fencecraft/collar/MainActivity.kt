package com.flyboybyte.fencecraft.collar

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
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
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.io.IOException
import kotlin.math.cos

// Two modes (owner, 2026-12-11). Collar: the firmware on a fence you set, below. GPS log (Codex #110): a day in your
// pocket, one fix attempt a minute, every attempt kept with why it failed; Export saves the JSONL.
// Collar mode, one screen: set a fence (a square around you, or corners marked where you stand), start the collar, pocket the
// phone. It keeps running with the screen off. After Stop, the report says what the run showed and which project
// file or limit each number checks; Share sends the log for tools/walk_replay.mjs.
class MainActivity : Activity() {
    private val bg = Color.rgb(14, 19, 16)
    private val card = Color.rgb(27, 35, 30)
    private val green = Color.rgb(30, 143, 78)
    private val muted = Color.rgb(150, 165, 155)

    private lateinit var fence: FenceView
    private lateinit var chip: TextView
    private lateinit var tiles: List<Pair<TextView, TextView>>
    private lateinit var why: TextView
    private lateinit var setup: LinearLayout
    private lateinit var main: Button
    private lateinit var reportBox: LinearLayout
    private lateinit var squareFt: EditText
    private lateinit var zoneFt: EditText
    private lateinit var collarPanel: LinearLayout
    private lateinit var logPanel: LinearLayout
    private lateinit var logStatus: TextView
    private lateinit var logMain: Button
    private lateinit var logNote: Button
    private lateinit var logReport: LinearLayout
    private lateinit var logEvery: List<Button>
    private var logReportFor = -1L
    private lateinit var tabs: List<Button>
    private val ui = Handler(Looper.getMainLooper())
    private var fix: Location? = null
    private var gpsOn = false
    private var reportFor = -1L  // log length the shown report was made from
    private val listener = LocationListener { fix = it; refresh() }

    override fun onCreate(b: Bundle?) {
        super.onCreate(b)
        window.statusBarColor = bg
        window.navigationBarColor = bg
        val page = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(12), dp(16), dp(16)) }

        val top = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        top.addView(text("Fencecraft collar", 20f, Color.WHITE, bold = true), LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        chip = text("", 13f, Color.WHITE, bold = true).apply { setPadding(dp(12), dp(5), dp(12), dp(5)) }
        top.addView(chip)
        page.addView(top)
        tabs = listOf("collar" to "Collar", "log" to "GPS log").map { (m, label) -> small(label) { switchMode(m) } }
        page.addView(hrow(*tabs.toTypedArray()))

        collarPanel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        page.addView(collarPanel)
        logPanel = buildLogPanel()
        page.addView(logPanel)
        val outer = page

        run {
        val page = collarPanel
        fence = FenceView(this)
        page.addView(fence, LinearLayout.LayoutParams(MATCH_PARENT, dp(300)).apply { topMargin = dp(12) })
        fence.background = round(card, 16)
        fence.clipToOutline = true

        val row = LinearLayout(this)
        tiles = listOf("Line", "GPS", "Tones", "Pulses").map { name ->
            val box = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL; background = round(card, 12); setPadding(dp(10), dp(8), dp(10), dp(8))
            }
            val v = text("–", 17f, Color.WHITE, bold = true)
            box.addView(v); box.addView(text(name, 12f, muted))
            row.addView(box, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f).apply { marginEnd = dp(6) })
            v to (box.getChildAt(1) as TextView)
        }
        page.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(10) })
        why = text("", 14f, muted).apply { setPadding(dp(2), dp(10), dp(2), dp(4)) }
        page.addView(why)

        setup = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; background = round(card, 14); setPadding(dp(12), dp(10), dp(12), dp(12)) }
        squareFt = number((Prefs.squareM(this) * FT_PER_M).toFloat())
        zoneFt = number((Prefs.zoneM(this) * FT_PER_M).toFloat())
        setup.addView(hrow(field("Square side, ft", squareFt), field("Warning zone, ft", zoneFt)))
        setup.addView(hrow(small("Square around me") { makeSquare() }, small("Mark corner here") { markCorner() }))
        setup.addView(hrow(small("Undo corner") { setCorners(Prefs.corners(this).dropLast(1), Prefs.cornersFrom(this)) },
            small("Clear") { setCorners(emptyList(), "unknown") }))
        page.addView(setup, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })

        main = Button(this).apply {
            textSize = 17f; setTextColor(Color.WHITE); isAllCaps = false; typeface = Typeface.DEFAULT_BOLD
            setOnClickListener { if (CollarService.Live.running) stopCollar() else start() }
        }
        page.addView(main, LinearLayout.LayoutParams(MATCH_PARENT, dp(56)).apply { topMargin = dp(12) })

        reportBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; background = round(card, 14); setPadding(dp(14), dp(12), dp(14), dp(12)) }
        page.addView(reportBox, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(12) })
        }

        val scroll = ScrollView(this).apply { setBackgroundColor(bg); addView(outer) }
        // Android 15 draws apps under the status and navigation bars: keep the page, and the keyboard's space, clear of them.
        @Suppress("DEPRECATION")
        scroll.setOnApplyWindowInsetsListener { v, i ->
            v.setPadding(i.systemWindowInsetLeft, i.systemWindowInsetTop, i.systemWindowInsetRight, i.systemWindowInsetBottom)
            i
        }
        setContentView(scroll)

        val need = mutableListOf(Manifest.permission.ACCESS_FINE_LOCATION)
        if (Build.VERSION.SDK_INT >= 33) need += Manifest.permission.POST_NOTIFICATIONS
        val missing = need.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isNotEmpty()) requestPermissions(missing.toTypedArray(), 1)
    }

    override fun onRequestPermissionsResult(code: Int, perms: Array<out String>, results: IntArray) = setupGps()

    override fun onResume() {
        super.onResume()
        CollarService.Live.watching = true
        setupGps()
        tick()
    }

    override fun onPause() {
        super.onPause()
        CollarService.Live.watching = false
        ui.removeCallbacksAndMessages(null)
        stopSetupGps()
    }

    private fun tick() {
        refresh()
        ui.postDelayed(::tick, 1000)
    }

    // While setting up, the screen has its own GPS for marking corners; off while the collar runs and when closed.
    @SuppressLint("MissingPermission")
    private fun setupGps() {
        if (gpsOn || CollarService.Live.running || Prefs.mode(this) != "collar") return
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
        val side = squareFt.text.toString().toFloatOrNull()?.let { (it / FT_PER_M).toFloat() }?.takeIf { it >= 10 }
            ?: return toast("Square side: 33 ft or more")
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
            setCorners(c + (f.latitude to f.longitude), if (c.isEmpty() || Prefs.cornersFrom(this) == "gps") "gps" else "mixed")
        }
        if (f.accuracy > 10) AlertDialog.Builder(this).setMessage("GPS is only good to ±${ft(f.accuracy.toDouble())} here. Mark anyway?")
            .setPositiveButton("Mark") { _, _ -> add() }.setNegativeButton("Cancel", null).show()
        else add()
    }

    private fun start() {
        if (Prefs.corners(this).size < 3) return toast("Set a fence first: 3 corners or more")
        val z = zoneFt.text.toString().toFloatOrNull()?.let { (it / FT_PER_M).toFloat() }?.takeIf { it in 5f..50f }
            ?: return toast("Warning zone: 17 to 164 ft")
        Prefs.setZoneM(this, z)
        stopSetupGps()
        CollarService.start(this)
        ui.postDelayed({ if (!CollarService.Live.running) toast("The collar refused this fence (too many corners, or they cross)") }, 1500)
    }

    private fun stopCollar() {
        CollarService.stop(this)
        ui.postDelayed({ reportFor = -1; refresh(); setupGps() }, 500)
    }

    private fun share() {
        val uri = WalkLog(this).saveToDownloads() ?: return toast("No run recorded yet")
        toast("Saved to Download/Fencecraft")
        startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply {
            type = "application/json"
            putExtra(Intent.EXTRA_STREAM, uri)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }, "Share the run"))
    }

    private fun switchMode(m: String) {
        if (m == Prefs.mode(this)) return
        if (CollarService.Live.running || LoggerService.running) return toast("Stop the one running first")
        Prefs.setMode(this, m)
        if (m == "collar") setupGps() else stopSetupGps()
        refresh()
    }

    private fun buildLogPanel() = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        val box = LinearLayout(this@MainActivity).apply {
            orientation = LinearLayout.VERTICAL; background = round(card, 14); setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        logStatus = text("", 15f, Color.WHITE)
        box.addView(logStatus)
        box.addView(text("Carry the phone through a normal day. Every 5 min (or every minute) it asks the GPS for up to 20 s and keeps a " +
            "fix good to 82 ft; a miss is logged with why (indoors, too rough, GPS off). No fence, no tones. Mark a note " +
            "when something changes (went inside, truck, airplane mode).", 13f, muted).apply { setPadding(0, dp(10), 0, 0) })
        addView(box, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(12) })
        logMain = Button(this@MainActivity).apply {
            textSize = 17f; setTextColor(Color.WHITE); isAllCaps = false; typeface = Typeface.DEFAULT_BOLD
            setOnClickListener { if (LoggerService.running) stopService(Intent(this@MainActivity, LoggerService::class.java)) else startLog() }
        }
        logEvery = listOf(5, 1).map { m -> small(if (m == 5) "Every 5 min (as a collar)" else "Every minute (more tries)") {
            if (LoggerService.running) toast("Stop logging to change it") else { Prefs.setLogEveryMin(this@MainActivity, m); refresh() }
        } }
        addView(hrow(*logEvery.toTypedArray()))
        addView(logMain, LinearLayout.LayoutParams(MATCH_PARENT, dp(56)).apply { topMargin = dp(12) })
        logNote = small("Note the time") { note() }
        addView(logNote, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        logReport = LinearLayout(this@MainActivity).apply {
            orientation = LinearLayout.VERTICAL; background = round(card, 14); setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        addView(logReport, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(12) })
    }

    private fun startLog() {
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION), 1)
            return toast("Allow precise location to log GPS fixes")
        }
        startForegroundService(Intent(this, LoggerService::class.java))
    }

    private fun note() {
        val input = EditText(this).apply { hint = "e.g. went inside"; isSingleLine = true }
        AlertDialog.Builder(this).setTitle("Note this time").setView(input).setNegativeButton("Cancel", null)
            .setPositiveButton("Save") { _, _ ->
                if (LoggerService.running) startService(Intent(this, LoggerService::class.java)
                    .setAction(LoggerService.ACTION_MARK).putExtra(LoggerService.MARK_LABEL, input.text.toString()))
            }.show()
    }

    @Suppress("DEPRECATION")
    private fun exportLog() = startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
        .setType("application/x-ndjson").putExtra(Intent.EXTRA_TITLE, "fencecraft-gps-log.jsonl"), EXPORT)

    @Deprecated("Activity result API needs AndroidX; this app has none")
    override fun onActivityResult(code: Int, result: Int, data: Intent?) {
        super.onActivityResult(code, result, data)
        val uri = data?.data ?: return
        if (code != EXPORT || result != RESULT_OK) return
        val file = LoggerService.logFile(this)
        Thread {
            val msg = try {
                (contentResolver.openOutputStream(uri) ?: throw IOException()).use { out -> file.inputStream().use { it.copyTo(out) } }
                "GPS log exported"
            } catch (_: IOException) { "Could not export the GPS log" } catch (_: SecurityException) { "Android refused that place" }
            runOnUiThread { toast(msg) }
        }.start()
    }

    private fun refreshLog() {
        val on = LoggerService.running
        chip(if (on) "logging" else "not running", if (on) green else Color.rgb(70, 80, 74))
        logMain.text = if (on) "Stop logging" else "Start logging"
        logMain.background = round(if (on) Color.rgb(150, 40, 34) else green, 14)
        val every = Prefs.logEveryMin(this)
        logEvery.forEachIndexed { i, b -> b.background = round(if (listOf(5, 1)[i] == every) green else Color.rgb(44, 56, 49), 10) }
        val total = LoggerService.kept + LoggerService.skipped
        logStatus.text = listOf(
            (if (on) "Logging" else "Logging is off") + ", a fix try every ${every.let { if (it == 1) "minute" else "$it min" }}",
            if (total > 0) "${LoggerService.kept} fixes kept · ${LoggerService.skipped} missed" +
                " (${100 * LoggerService.kept / total} % usable)" else "",
            LoggerService.detail,
        ).filter { it.isNotBlank() }.joinToString("\n")
        logNote.visibility = if (on) View.VISIBLE else View.GONE
        val file = LoggerService.logFile(this)
        if (on || file.length() == 0L) { logReport.visibility = View.GONE; logReportFor = -1; return }
        logReport.visibility = View.VISIBLE
        if (file.length() == logReportFor) return
        logReportFor = file.length()
        logReport.removeAllViews()
        logReport.addView(text("Working out the report…", 13f, muted))
        Thread {
            val recs = try { file.readLines().mapNotNull { runCatching { org.json.JSONObject(it) }.getOrNull() } }
                catch (_: IOException) { emptyList() }
            val res = DayReport.compute(recs)
            ui.post { fillReport(res, logReport, "Last day", "Export the log (JSONL)") { exportLog() } }
        }.start()
    }

    private fun refresh() {
        val logMode = Prefs.mode(this) == "log"
        collarPanel.visibility = if (logMode) View.GONE else View.VISIBLE
        logPanel.visibility = if (logMode) View.VISIBLE else View.GONE
        tabs.forEachIndexed { i, t -> t.background = round(if ((i == 1) == logMode) green else Color.rgb(44, 56, 49), 10) }
        if (logMode) return refreshLog()
        val live = CollarService.Live
        val running = live.running
        val r = live.reading
        val f = if (running) live.lastFix else fix
        fence.corners = Prefs.corners(this)
        fence.me = f?.let { it.latitude to it.longitude }
        fence.track = synchronized(live.track) { live.track.toList() }
        fence.invalidate()
        setup.visibility = if (running) View.GONE else View.VISIBLE
        main.text = if (running) "Stop" else "Start collar"
        main.background = round(if (running) Color.rgb(150, 40, 34) else green, 14)
        val acc = f?.let { if (it.hasAccuracy()) "±" + ft(it.accuracy.toDouble()) else "?" }
        if (!running || r == null) {
            val n = fence.corners.size
            chip("not running", Color.rgb(70, 80, 74))
            tile(0, "$n", "corners"); tile(1, acc ?: "…", "GPS"); tile(2, "–", "Tones"); tile(3, "–", "Pulses")
            why.text = if (n < 3) "Make a square around you, or walk to each corner and tap Mark corner. Then Start."
            else "Stand inside, tap Start, pocket the phone. It keeps running with the screen off and costs little battery."
            showReport()
            return
        }
        reportBox.visibility = View.GONE
        chip(r.state, FenceView.colour(r.state))
        tile(0, r.marginM?.let { ft(kotlin.math.abs(it).toDouble()) } ?: "–", if ((r.marginM ?: 0f) >= 0) "inside" else "outside")
        tile(1, if (live.gpsOn) acc ?: "…" else "off", if (live.gpsOn) "GPS" else "GPS asleep")
        tile(2, "${r.audioCues}", "Tones")
        tile(3, "${r.pulses}", "Pulses")
        val mins = (SystemClock.elapsedRealtime() - live.startedElapsed) / 60000
        why.text = explain(r) + "\n${live.fixes} fixes · ${mins / 60} h ${mins % 60} min"
    }

    // The report is built off the main thread (a long run's log is large) and only when the log changed.
    private fun showReport() {
        val log = WalkLog(this)
        if (!log.hasWalk()) { reportBox.visibility = View.GONE; return }
        reportBox.visibility = View.VISIBLE
        val len = java.io.File(filesDir, "current-walk.jsonl").length()
        if (len == reportFor) return
        reportFor = len
        reportBox.removeAllViews()
        reportBox.addView(text("Last run", 17f, Color.WHITE, bold = true))
        reportBox.addView(text("Working out the report…", 13f, muted))
        Thread {
            val res = Report.compute(log.records())
            ui.post { fillReport(res, reportBox, "Last run", "Share the run (for walk_replay)") { share() } }
        }.start()
    }

    // Both modes' reports: findings with a coloured dot, what each means, and the project file it checks.
    private fun fillReport(res: Report.Result?, reportBox: LinearLayout, title: String, shareLabel: String, onShare: () -> Unit) {
        reportBox.removeAllViews()
        val h = res?.hours ?: 0.0
        reportBox.addView(text(if (res == null) title else "$title · %d h %d min".format(h.toInt(), ((h % 1) * 60).toInt()),
            17f, Color.WHITE, bold = true))
        if (res == null) { reportBox.addView(text("Too short to say anything.", 13f, muted)); return }
        for (f in res.findings) {
            val line = LinearLayout(this).apply { setPadding(0, dp(10), 0, 0) }
            val dot = View(this).apply { background = round(levelColour(f.level), 6) }
            line.addView(dot, LinearLayout.LayoutParams(dp(10), dp(10)).apply { topMargin = dp(6); marginEnd = dp(10) })
            val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            col.addView(text("${f.title}: ${f.value}", 15f, Color.WHITE, bold = true))
            col.addView(text(f.meaning, 13f, Color.rgb(205, 215, 208)))
            if (f.feeds.isNotEmpty()) col.addView(text("Checks: ${f.feeds}", 11f, muted))
            line.addView(col, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            reportBox.addView(line)
        }
        reportBox.addView(text("Phone GPS smooths and fuses Wi-Fi: its noise is a floor for the collar's, not its value.", 11f, muted)
            .apply { setPadding(0, dp(10), 0, 0) })
        reportBox.addView(small(shareLabel) { onShare() },
            LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
    }

    // The walk page's words (app/web/walk/walk.js explain()).
    private fun explain(r: NativeCollar.Reading): String = when (r.state) {
        "safe" -> {
            val w = NativeCollar.SAFE_REASONS.filter { (bit, _) -> r.safeReason and bit != 0 }.values
            "Safe state: no tone, no pulse (${w.joinToString().ifEmpty { "starting up" }}). It waits for a good fix."
        }
        "outside at start" -> "You were outside when it started: the collar never pushes an animal it started outside. Walk in."
        "escaped" -> "Escaped: past 3 warning zones. It sounds only while you walk further away, and may pulse twice to guide you home."
        "pulsing" -> "Pulse sequence: the board charges while the tone rises, then fires only if you're still heading out."
        "warning" -> if (r.headingOut) "Warning: the tone rises. Turn back and it stops; keep going and it pulses."
        else "Warning zone. Turn back toward the middle and the tone stops."
        else -> if (!r.gnssOn) "Far from the line the collar sleeps its GPS between fixes, and so does the phone."
        else "Inside. Walk toward a side: the tone starts at the warning zone."
    }

    private fun levelColour(l: Report.Level) = when (l) {
        Report.Level.OK -> green
        Report.Level.WATCH -> Color.rgb(224, 154, 26)
        Report.Level.FLAG -> Color.rgb(200, 50, 42)
        Report.Level.INFO -> Color.rgb(90, 130, 200)
    }

    private companion object { const val EXPORT = 7 }

    private fun chip(s: String, c: Int) { chip.text = s; chip.background = round(c, 20) }
    private fun tile(i: Int, v: String, name: String) { tiles[i].first.text = v; tiles[i].second.text = name }
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()
    private fun round(c: Int, r: Int) = GradientDrawable().apply { setColor(c); cornerRadius = dp(r).toFloat() }
    private fun toast(s: String) = Toast.makeText(this, s, Toast.LENGTH_SHORT).show()
    private fun text(s: String, size: Float, c: Int, bold: Boolean = false) = TextView(this).apply {
        text = s; textSize = size; setTextColor(c); if (bold) typeface = Typeface.DEFAULT_BOLD
    }
    private fun number(v: Float) = EditText(this).apply {
        setText("%.0f".format(v)); inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
        setTextColor(Color.WHITE); textSize = 16f
    }
    private fun field(label: String, e: EditText) = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL; addView(text(label, 12f, muted)); addView(e)
    }
    private fun small(s: String, on: () -> Unit) = Button(this).apply {
        text = s; isAllCaps = false; setTextColor(Color.WHITE); textSize = 14f
        background = round(Color.rgb(44, 56, 49), 10); setOnClickListener { on() }
    }
    private fun hrow(vararg v: View) = LinearLayout(this).apply {
        for ((i, x) in v.withIndex()) addView(x, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f).apply {
            topMargin = dp(6); if (i < v.size - 1) marginEnd = dp(8)
        })
    }
}
