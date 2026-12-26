package com.flyboybyte.fencecraft.collar

import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.cos
import kotlin.math.hypot

// What a run says about the project, each number tied to the file or limit it checks. Computed from the log alone, so
// the same numbers come back from an exported walk. Phone GPS is not the collar's (Wi-Fi/cell fusion, smoothing):
// scatter here is a floor for the L76K, not its value.
object Report {
    enum class Level { OK, WATCH, FLAG, INFO }
    data class Finding(val title: String, val value: String, val meaning: String, val feeds: String, val level: Level)

    data class Result(val hours: Double, val findings: List<Finding>) {
        fun json(): JSONObject = JSONObject().put("hours", hours).put("findings", JSONArray(findings.map {
            JSONObject().put("title", it.title).put("value", it.value).put("meaning", it.meaning).put("feeds", it.feeds)
                .put("level", it.level.name)
        }))
    }

    // battery_budget.py: receiver tracking 25 mA; the typical day spends 35 mAh on GPS (10 routine + 25 near fences).
    private const val GNSS_MA = 25.0
    private const val BUDGET_GPS_MAH = 35.0

    fun compute(recs: List<JSONObject>): Result? {
        val head = recs.firstOrNull { it.optString("k") == "start" } ?: return null
        val zone = head.getDouble("zoneM")
        val timed = recs.filter { it.has("t") }
        if (timed.isEmpty()) return null
        val t0 = timed.minOf { it.getLong("t") }
        val t1 = timed.maxOf { it.getLong("t") }
        val hours = (t1 - t0) / 3.6e6
        if (hours <= 0) return null
        val f = ArrayList<Finding>()
        fun of(k: String) = recs.filter { it.optString("k") == k }
        fun pct(x: Double) = "%.0f %%".format(x * 100)

        // 1. Firmware GPS on-time: the collar's battery is mostly GPS.
        val gps = of("gps")
        var onMs = 0L
        var onSince: Long? = null
        for (g in gps) {
            val t = g.getLong("t")
            if (g.getBoolean("on")) { if (onSince == null) onSince = t } else onSince?.let { onMs += t - it; onSince = null }
        }
        onSince?.let { onMs += t1 - it }
        val onFrac = onMs / (t1 - t0).toDouble()
        val wakes = gps.count { it.getBoolean("on") }
        val mah = onFrac * 24 * GNSS_MA
        f += Finding("Collar GPS on", pct(onFrac) + " of the time · $wakes wakes (%.1f /h)".format(wakes / hours),
            "At this pattern all day, a collar's GPS uses ≈%.0f mAh/day; the budget assumes %.0f.".format(mah, BUDGET_GPS_MAH),
            "firmware/docs/battery-estimate.md, tools/battery_budget.py",
            if (hours < 0.5) Level.INFO  // minutes near a line say nothing about a day
            else if (mah > BUDGET_GPS_MAH * 1.5) Level.FLAG else if (mah > BUDGET_GPS_MAH) Level.WATCH else Level.OK)

        // 2. Fix quality against the firmware's thresholds (collar.js mapping: HDOP ≈ accuracy / 2.5).
        val fixes = of("fix")
        if (fixes.isNotEmpty()) {
            val acc = fixes.map { it.getDouble("accuracy") }.sorted()
            val good = acc.count { it <= 5.0 } / acc.size.toDouble()
            val bad = acc.count { it > 12.5 } / acc.size.toDouble()
            f += Finding("Fix quality", "${fixes.size} fixes · median ±" + ft(acc[acc.size / 2]),
                "${pct(good)} good enough to pulse (16 ft or better), ${pct(bad)} counted as a bad fix (over 41 ft).",
                "limits.hpp PULSE_HDOP_MAX / PULSE_SATS_MIN", if (bad > 0.1) Level.WATCH else Level.OK)
        }

        // 3. Standing still: the GPS's own wander, against the warning-zone width.
        val scatter = standingScatter(fixes)
        if (scatter == null) f += Finding("GPS noise standing still", "not measured",
            "Stand or sit still for 3 minutes in one spot (phone outdoors) to measure it.", "ZONE_MIN_DM (5 m), zone width", Level.INFO)
        else {
            val (n, c50, c95) = scatter
            f += Finding("GPS noise standing still", "half within ${ft(c50)}, 95 % within ${ft(c95)} ($n fixes)",
                if (c95 > zone) "Wider than your ${ft(zone)} zone: a cow standing at the zone's edge would get tones from noise alone."
                else "Smaller than your ${ft(zone)} zone.",
                "limits.hpp ZONE_MIN_DM (5 m), the default 10 m zone", if (c95 > zone) Level.FLAG else Level.OK)
        }

        // 4. Jumps: a fix far from the last one, faster than a cow runs.
        var jumps = 0
        for (i in 1 until fixes.size) {
            val a = fixes[i - 1]; val b = fixes[i]
            val dt = (b.getLong("t") - a.getLong("t")) / 1000.0
            if (dt <= 0 || dt > 2.5) continue
            val d = dist(a, b)
            if (d > 15 && d / dt > 8) jumps++
        }
        f += Finding("GPS jumps", "$jumps",
            if (jumps == 0) "No fix jumped more than 49 ft in a second." else "Fixes jumped over 49 ft in about a second: the firmware's heading must not read these as a cow running out.",
            "geofence / heading filter (firmware/common)", if (jumps > 0) Level.WATCH else Level.OK)

        // 5. Time blind: safe state means no tone, no pulse.
        val states = of("state")
        var safeMs = 0L
        for (i in states.indices) {
            if (states[i].getString("state") != "safe") continue
            val start = states[i].getLong("t")
            val end = if (i + 1 < states.size) states[i + 1].getLong("t") else t1
            safeMs += end - start
        }
        val safeFrac = safeMs / (t1 - t0).toDouble()
        f += Finding("Time in safe state", pct(safeFrac), "No tone and no pulse possible (bad or no GPS, start-up).",
            "SPEC.md safe state", if (safeFrac > 0.05) Level.WATCH else Level.OK)

        // 6. Cues: how often, and any that came where the rules say they can't.
        val cues = of("cue")
        val pulses = of("pulse")
        val deepTones = cues.count { !it.isNull("marginM") && it.getDouble("marginM") > zone + 2 }
        val deepPulses = pulses.count { !it.isNull("marginM") && it.getDouble("marginM") > 0 }
        f += Finding("Tones and pulses", "${cues.size} tones (%.1f /h) · ${pulses.size} pulses".format(cues.size / hours),
            if (deepTones + deepPulses == 0) "None started deeper inside than the zone allows."
            else "$deepTones tones deeper than the zone, $deepPulses pulses inside the line: send this log, it may be a firmware bug.",
            "the cue rules (docs/manual.md); battery_budget.py assumes 20 tones / 5 pulses a day",
            if (deepTones + deepPulses > 0) Level.FLAG else Level.OK)

        // 7. Phone battery, so the app's own cost is known.
        val batt = of("batt")
        if (batt.size >= 2 && hours > 0.25) {
            val drop = batt.first().getInt("pct") - batt.last().getInt("pct")
            f += Finding("Phone battery", "%.1f %% per hour".format(drop / hours), "What carrying the phone collar costs this phone.",
                "app/android/README.md", Level.INFO)
        }
        if (hours < 0.5) f += Finding("Run length", "%.0f min".format(hours * 60), "Short: carry it for hours for numbers worth acting on.",
            "", Level.INFO)
        return Result(hours, f)
    }

    private fun dist(a: JSONObject, b: JSONObject): Double {
        val lat = Math.toRadians((a.getDouble("lat") + b.getDouble("lat")) / 2)
        val dy = (b.getDouble("lat") - a.getDouble("lat")) * 111195.0
        val dx = (b.getDouble("lon") - a.getDouble("lon")) * 111195.0 * cos(lat)
        return hypot(dx, dy)
    }

    // Runs of fixes under 0.3 m/s lasting 2+ minutes; distance of each fix from its run's median spot, pooled.
    private fun standingScatter(fixes: List<JSONObject>): Triple<Int, Double, Double>? {
        val d = ArrayList<Double>()
        var run = ArrayList<JSONObject>()
        fun close() {
            if (run.size >= 60 && run.last().getLong("t") - run.first().getLong("t") >= 120_000) {
                val lat = run.map { it.getDouble("lat") }.sorted()[run.size / 2]
                val lon = run.map { it.getDouble("lon") }.sorted()[run.size / 2]
                val mid = JSONObject().put("lat", lat).put("lon", lon)
                run.forEach { d += dist(mid, it) }
            }
            run = ArrayList()
        }
        for (x in fixes) if (x.getDouble("speed") < 0.3) run.add(x) else close()
        close()
        if (d.size < 60) return null
        d.sort()
        return Triple(d.size, d[d.size / 2], d[(d.size * 95) / 100])
    }
}
