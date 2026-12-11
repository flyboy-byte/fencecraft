package com.flyboybyte.fencecraft.collar

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.provider.MediaStore
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedWriter
import java.io.File

// The run's log, JSON lines, buffered (flushed every 15 s and at stop: a kill loses at most that much), exported in
// the walk page's format so `node tools/walk_replay.mjs walk.json` replays it through every later firmware build.
// Lines: "start" once, then "fix", "state", "cue", "pulse", "gps" (firmware GPS power), "batt" (phone battery %).
class WalkLog(private val ctx: Context) {
    private val file = File(ctx.filesDir, "current-walk.jsonl")
    private var out: BufferedWriter? = null
    private var flushedAt = 0L

    fun start(points: List<Pair<Double, Double>>, zoneM: Double, cornersFrom: String, startedAt: String) {
        out?.close()
        out = file.bufferedWriter()
        line(JSONObject().put("k", "start").put("startedAt", startedAt).put("zoneM", zoneM)
            .put("cornersFrom", cornersFrom)
            .put("points", JSONArray(points.map { JSONArray(listOf(it.first, it.second)) })))
        flush()
    }

    fun fix(t: Long, timeS: Long, lat: Double, lon: Double, acc: Float, speed: Float, heading: Float) =
        line(JSONObject().put("k", "fix").put("t", t).put("timeS", timeS).put("lat", lat).put("lon", lon)
            .put("accuracy", acc.toDouble()).put("speed", speed.toDouble()).put("heading", heading.toDouble()))

    fun state(t: Long, state: String, marginM: Float?) =
        line(JSONObject().put("k", "state").put("t", t).put("state", state).put("marginM", marginM.json()))

    fun cue(t: Long, hz: Int, marginM: Float?, headingOut: Boolean) =
        line(JSONObject().put("k", "cue").put("t", t).put("hz", hz).put("marginM", marginM.json()).put("out", headingOut))

    fun pulse(t: Long, joules: Float, marginM: Float?) =
        line(JSONObject().put("k", "pulse").put("t", t).put("j", joules.toDouble()).put("marginM", marginM.json()))

    fun gps(t: Long, on: Boolean) = line(JSONObject().put("k", "gps").put("t", t).put("on", on))
    fun battery(t: Long, pct: Int) = line(JSONObject().put("k", "batt").put("t", t).put("pct", pct))

    private fun Float?.json(): Any = this?.toDouble() ?: JSONObject.NULL

    private fun line(o: JSONObject) {
        val w = out ?: return
        w.write(o.toString())
        w.newLine()
        val now = System.currentTimeMillis()
        if (now - flushedAt > 15_000) flush()
    }

    fun flush() {
        out?.flush()
        flushedAt = System.currentTimeMillis()
    }

    fun close() {
        out?.close()
        out = null
    }

    fun hasWalk() = file.exists() && file.length() > 0

    fun records(): List<JSONObject> {
        if (!hasWalk()) return emptyList()
        val list = ArrayList<JSONObject>()
        file.forEachLine { l -> if (l.isNotBlank()) runCatching { JSONObject(l) }.getOrNull()?.let(list::add) }  // a cut line is skipped
        return list
    }

    // The walk page's record: {version, app, startedAt, firmware, fence, motionMode, fixes, motion, states}, plus cues,
    // pulses, gps, battery and the app's report (the replay tool ignores what it doesn't read).
    fun export(): Pair<String, String>? {
        val recs = records()
        val h = recs.firstOrNull { it.optString("k") == "start" } ?: return null
        fun of(k: String) = JSONArray(recs.filter { it.optString("k") == k }.map { JSONObject(it.toString()).apply { remove("k") } })
        val rec = JSONObject().put("version", 1).put("app", "fencecraft-android").put("startedAt", h.getString("startedAt"))
            .put("firmware", 3).put("motionMode", 0)
            .put("fence", JSONObject().put("points", h.getJSONArray("points")).put("zoneM", h.getDouble("zoneM"))
                .put("cornersFrom", h.getString("cornersFrom")))
            .put("fixes", of("fix")).put("motion", JSONArray()).put("states", of("state")).put("cues", of("cue"))
            .put("pulses", of("pulse")).put("gps", of("gps")).put("battery", of("batt"))
            .put("report", Report.compute(recs)?.json() ?: JSONObject.NULL)
        val name = "walk-" + h.getString("startedAt").take(16).replace(Regex("[-:T]"), "") + ".json"
        return name to rec.toString()
    }

    // Into Downloads/Fencecraft, where any file app or share sheet can reach it.
    fun saveToDownloads(): Uri? {
        val (name, json) = export() ?: return null
        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, name)
            put(MediaStore.Downloads.MIME_TYPE, "application/json")
            put(MediaStore.Downloads.RELATIVE_PATH, "Download/Fencecraft")
        }
        val uri = ctx.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: return null
        ctx.contentResolver.openOutputStream(uri)?.use { it.write(json.toByteArray()) }
        return uri
    }
}
