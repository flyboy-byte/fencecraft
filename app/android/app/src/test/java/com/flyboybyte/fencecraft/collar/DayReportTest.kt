package com.flyboybyte.fencecraft.collar

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DayReportTest {
    private fun rec(type: String, session: String, t: Long, extra: JSONObject.() -> Unit = {}) =
        JSONObject().put("type", type).put("session", session).put("utcMs", t).put("batteryPct", 90).apply(extra)

    @Test fun readsOnlyTheLastSessionAndTiesEachNumberToTheBudget() {
        val old = listOf(rec("start", "a", 0)) + (1..5).map { rec("attempt", "a", it * 60_000L) { put("result", "skipped").put("reason", "timeout") } }
        val day = listOf(rec("start", "b", 1_000_000)) + (1..10).map { i ->
            rec("attempt", "b", 1_000_000 + i * 60_000L) {
                if (i == 4) put("result", "skipped").put("reason", "low_accuracy")
                else put("result", "fix").put("durationMs", if (i < 9) 4_000 else 12_000).put("accuracyM", if (i < 9) 4.0 else 15.0)
            }
        }
        val r = DayReport.compute(old + day)!!
        val usable = r.findings.first { it.title == "Usable fixes" }
        assertEquals("9 of 10 tries (90 %), one every 1 min", usable.value)
        assertEquals(Report.Level.WATCH, usable.level)
        val ttf = r.findings.first { it.title == "Time to a fix" }
        assertEquals("median 4 s, 90 % within 12 s", ttf.value)
        assertEquals(Report.Level.OK, ttf.level)
        assertTrue(ttf.feeds.contains("battery_budget.py"))
        assertTrue(ttf.meaning.contains("warmer than a collar's"))  // no intervalMs in the start record: read as 1 min
        assertEquals(Report.Level.WATCH, r.findings.first { it.title == "Fix accuracy" }.level)  // 2 of 9 at 15 m
        assertTrue(r.findings.first { it.title == "Longest without a fix" }.meaning.contains("low accuracy 1"))
    }

    @Test fun tooFewTriesSaysNothing() {
        assertNull(DayReport.compute(listOf(rec("start", "a", 0), rec("attempt", "a", 60_000) { put("result", "skipped") })))
    }
}
