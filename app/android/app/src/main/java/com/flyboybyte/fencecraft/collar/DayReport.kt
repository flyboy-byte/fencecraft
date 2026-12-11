package com.flyboybyte.fencecraft.collar

import org.json.JSONObject

// What a GPS-log day says about the project, in the collar report's shape (Report.Finding), each number tied to the
// file or assumption it checks. The log keeps every session; this reads the last one. A phone has network assistance
// and fuses Wi-Fi: its times and accuracies are a best case for the collar's L76K, so a bad number here is a real
// warning and a good one is only a floor.
object DayReport {
    // tools/battery_budget.py: a routine hot fix keeps the GNSS on 5 s at 25 mA; 5-minute fixes cost 10 mAh/day.
    private const val BUDGET_FIX_S = 5.0
    private const val GNSS_MA = 25.0
    private const val ZONE_M = 10.0                   // the default warning zone
    private const val PULSE_ACC_M = 5.0               // collar.js: HDOP ≈ accuracy / 2.5; PULSE_HDOP_MAX 2.0

    fun compute(all: List<JSONObject>): Report.Result? {
        val start = all.lastOrNull { it.optString("type") == "start" } ?: return null
        val session = start.optString("session")
        val recs = all.filter { it.optString("session") == session }
        val tries = recs.filter { it.optString("type") == "attempt" }
        if (tries.size < 3) return null
        val t0 = recs.first().getLong("utcMs")
        val t1 = recs.last().getLong("utcMs")
        val hours = (t1 - t0) / 3.6e6
        val everyMin = start.optLong("intervalMs", 60_000L) / 60_000.0
        val kept = tries.filter { it.optString("result") == "fix" }
        val f = ArrayList<Report.Finding>()
        fun pct(x: Double) = "%.0f %%".format(x * 100)
        fun q(v: List<Double>, p: Double) = v.sorted()[((v.size - 1) * p).toInt()]

        // 1. How often a minute's try gets a usable fix: without one the collar is in safe state.
        val rate = kept.size / tries.size.toDouble()
        f += Report.Finding("Usable fixes", "${kept.size} of ${tries.size} tries (${pct(rate)}), one every ${"%.0f".format(everyMin)} min",
            "A collar without a usable fix is in safe state: no tone, no pulse. Misses here are time a cow is unfenced.",
            "SPEC.md safe state; limits.hpp fix thresholds",
            if (rate < 0.8) Report.Level.FLAG else if (rate < 0.95) Report.Level.WATCH else Report.Level.OK)

        // 2. Time to a fix after a minute off: the battery's biggest assumption.
        if (kept.isNotEmpty()) {
            val secs = kept.map { it.getLong("durationMs") / 1000.0 }
            val med = q(secs, 0.5)
            val perDay = 288.0  // the budget's routine case: a fix every 5 min
            val mah = perDay * med * GNSS_MA / 3600
            f += Report.Finding("Time to a fix", "median %.0f s, 90 %% within %.0f s".format(med, q(secs, 0.9)),
                "The battery budget assumes %.0f s per routine fix (≈%.0f mAh/day at one every 5 min); at this median it's ≈%.0f."
                    .format(BUDGET_FIX_S, perDay * BUDGET_FIX_S * GNSS_MA / 3600, mah) +
                    (if (everyMin < 5) " Tries were %.0f min apart, so the GPS stayed warmer than a collar's: run a day at 5 min to check the budget.".format(everyMin)
                    else " Tries 5 min apart, as a collar's routine fix.") +
                    " A phone has network help the collar doesn't: the collar will be slower, not faster.",
                "tools/battery_budget.py fix_s; firmware/docs/battery-estimate.md",
                if (med > 2 * BUDGET_FIX_S) Report.Level.FLAG else if (med > BUDGET_FIX_S) Report.Level.WATCH else Report.Level.OK)

            // 3. Accuracy of the kept fixes against the zone and the pulse threshold.
            val acc = kept.map { it.getDouble("accuracyM") }
            val p95 = q(acc, 0.95)
            f += Report.Finding("Fix accuracy", "median ±%.0f m, 95 %% within ±%.0f m".format(q(acc, 0.5), p95),
                "${pct(acc.count { it <= PULSE_ACC_M } / acc.size.toDouble())} good enough to pulse (≤ 5 m). " +
                    if (p95 > ZONE_M) "The worst 5 %% are wider than a 10 m zone: tones from noise near the line.".format()
                    else "Within a 10 m zone.",
                "limits.hpp PULSE_HDOP_MAX; ZONE_MIN_DM, the default 10 m zone",
                if (p95 > ZONE_M) Report.Level.WATCH else Report.Level.OK)
        }

        // 4. The longest stretch without a fix: how long a collar could be blind in one go.
        var longest = 0L
        var last = t0
        for (a in tries) {
            val t = a.getLong("utcMs")
            if (a.optString("result") == "fix") { longest = maxOf(longest, t - last); last = t }
        }
        longest = maxOf(longest, t1 - last)
        val why = tries.filter { it.optString("result") != "fix" }.groupingBy { it.optString("reason").replace('_', ' ') }
            .eachCount().entries.sortedByDescending { it.value }.take(3).joinToString { "${it.key} ${it.value}" }
        f += Report.Finding("Longest without a fix", "%.0f min".format(longest / 60000.0),
            if (why.isEmpty()) "No misses." else "Misses: $why. Check your notes for where you were.",
            "safe-state time; the guided move's lost-collar wait (LOST_REPORTS)",
            if (longest > 30 * 60_000) Report.Level.WATCH else Report.Level.OK)

        // 5. What the minute-by-minute GPS cost the phone.
        val batt = recs.filter { it.has("batteryPct") }
        if (batt.size >= 2 && hours > 0.25) {
            val drop = batt.first().getInt("batteryPct") - batt.last().getInt("batteryPct")
            f += Report.Finding("Phone battery", "%.1f %% per hour".format(drop / hours),
                "What a fix try every minute costs this phone; compare a day with the logger off.", "app/android/README.md",
                Report.Level.INFO)
        }
        val notes = recs.count { it.optString("type") == "mark" }
        if (notes > 0) f += Report.Finding("Notes", "$notes", "In the export, next to the tries around them.", "", Report.Level.INFO)
        if (hours < 2) f += Report.Finding("Day length", "%.0f min".format(hours * 60),
            "Short: a whole day, indoors and out, is what this mode is for.", "", Report.Level.INFO)
        return Report.Result(hours, f)
    }
}
