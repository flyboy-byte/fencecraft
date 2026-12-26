package com.flyboybyte.fencecraft.collar

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

// A made-up hour: GPS on half the time, 5 minutes standing still with ~2 m of wander, one 40 m jump, one tone at
// the zone and one inside the line (the second must be flagged), battery 80 -> 77 %.
class ReportTest {
    private val t0 = 1_765_000_000_000L
    private fun rec(k: String) = JSONObject().put("k", k)

    private fun run(zone: Double): List<JSONObject> {
        val r = ArrayList<JSONObject>()
        r += rec("start").put("startedAt", "2026-12-11T10:00:00Z").put("zoneM", zone).put("cornersFrom", "square")
            .put("points", JSONArray())
        r += rec("batt").put("t", t0).put("pct", 80)
        r += rec("gps").put("t", t0).put("on", true)
        r += rec("state").put("t", t0).put("state", "safe").put("marginM", JSONObject.NULL)
        r += rec("state").put("t", t0 + 60_000).put("state", "idle").put("marginM", 30.0)
        var s = 7L
        fun rnd(): Double { s = (s * 1103515245 + 12345) and 0x7fffffff; return s / 2147483647.0 - 0.5 }
        for (i in 0 until 300) {  // 5 min standing, 1 Hz
            val lat = 35.2 + rnd() * 4 / 111195.0
            r += rec("fix").put("t", t0 + 60_000 + i * 1000L).put("lat", lat).put("lon", -101.8).put("accuracy", 4.0)
                .put("speed", 0.1).put("heading", 0.0)
        }
        r += rec("fix").put("t", t0 + 361_000).put("lat", 35.2 + 40 / 111195.0).put("lon", -101.8).put("accuracy", 15.0)
            .put("speed", 1.0).put("heading", 0.0)
        r += rec("gps").put("t", t0 + 1_800_000).put("on", false)
        r += rec("cue").put("t", t0 + 2_000_000).put("hz", 2000).put("marginM", 9.0).put("out", true)
        r += rec("cue").put("t", t0 + 2_100_000).put("hz", 2000).put("marginM", 40.0).put("out", true)
        r += rec("batt").put("t", t0 + 3_600_000).put("pct", 77)
        return r
    }

    @Test fun reportReadsTheRun() {
        val res = Report.compute(run(10.0))!!
        val by = res.findings.associateBy { it.title }
        assertEquals(1.0, res.hours, 0.01)
        assertTrue(by["Collar GPS on"]!!.value, by["Collar GPS on"]!!.value.startsWith("50 %"))
        assertTrue(by["Collar GPS on"]!!.meaning, by["Collar GPS on"]!!.meaning.contains("300 mAh"))  // 0.5 x 24 h x 25 mA
        assertEquals(Report.Level.FLAG, by["Collar GPS on"]!!.level)
        assertEquals("1", by["GPS jumps"]!!.value)
        assertEquals(Report.Level.FLAG, by["Tones and pulses"]!!.level)  // the tone 40 m inside
        assertEquals(Report.Level.OK, by["GPS noise standing still"]!!.level)  // ~2 m wander in a 10 m zone
        assertTrue(by["Phone battery"]!!.value.startsWith("3.0"))
        // a 1 m zone is narrower than the ~2 m wander: flagged
        assertEquals(Report.Level.FLAG, Report.compute(run(1.0))!!.findings.first { it.title == "GPS noise standing still" }.level)
        println(res.findings.joinToString("\n") { "${it.level} ${it.title}: ${it.value} — ${it.meaning}" })
    }

    @Test fun aFewMinutesDoNotFlagTheBattery() {
        val short = run(10.0).filter { !it.has("t") || it.getLong("t") <= t0 + 361_000 }
        assertEquals(Report.Level.INFO, Report.compute(short)!!.findings.first { it.title == "Collar GPS on" }.level)
    }
}
