package com.flyboybyte.fencecraft.collar

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.provider.MediaStore
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

// The day's log, written line by line as it happens (a killed app keeps everything up to the kill), and exported in
// the walk page's format so `node tools/walk_replay.mjs walk.json` replays it through every later firmware build.
// Lines: {"k":"start",...} once, then "fix", "state", "pulse", "cue" records.
class WalkLog(private val ctx: Context) {
    private val file = File(ctx.filesDir, "current-walk.jsonl")

    fun start(points: List<Pair<Double, Double>>, zoneM: Double, cornersFrom: String, startedAt: String) {
        file.writeText("")
        line(JSONObject().put("k", "start").put("startedAt", startedAt).put("zoneM", zoneM)
            .put("cornersFrom", cornersFrom)
            .put("points", JSONArray(points.map { JSONArray(listOf(it.first, it.second)) })))
    }

    fun fix(t: Long, timeS: Long, lat: Double, lon: Double, acc: Float, speed: Float, heading: Float) =
        line(JSONObject().put("k", "fix").put("t", t).put("timeS", timeS).put("lat", lat).put("lon", lon)
            .put("accuracy", acc.toDouble()).put("speed", speed.toDouble()).put("heading", heading.toDouble()))

    fun state(t: Long, state: String, marginM: Float?) =
        line(JSONObject().put("k", "state").put("t", t).put("state", state)
            .put("marginM", marginM?.toDouble() ?: JSONObject.NULL))

    fun pulse(t: Long, joules: Float, lat: Double?, lon: Double?) =
        line(JSONObject().put("k", "pulse").put("t", t).put("j", joules.toDouble())
            .put("lat", lat ?: JSONObject.NULL).put("lon", lon ?: JSONObject.NULL))

    fun cue(t: Long, hz: Int) = line(JSONObject().put("k", "cue").put("t", t).put("hz", hz))

    private fun line(o: JSONObject) = file.appendText(o.toString() + "\n")

    fun hasWalk() = file.exists() && file.length() > 0

    // The walk page's record: {version, app, startedAt, firmware, fence: {points, zoneM, cornersFrom}, motionMode,
    // fixes, motion, states}, plus pulses and cues (the replay tool ignores what it doesn't read).
    fun export(): Pair<String, String>? {
        if (!hasWalk()) return null
        val fixes = JSONArray(); val states = JSONArray(); val pulses = JSONArray(); val cues = JSONArray()
        var head: JSONObject? = null
        file.forEachLine { l ->
            if (l.isBlank()) return@forEachLine
            val o = runCatching { JSONObject(l) }.getOrNull() ?: return@forEachLine  // a line cut by a kill
            when (o.optString("k")) {
                "start" -> head = o
                "fix" -> fixes.put(o.apply { remove("k") })
                "state" -> states.put(o.apply { remove("k") })
                "pulse" -> pulses.put(o.apply { remove("k") })
                "cue" -> cues.put(o.apply { remove("k") })
            }
        }
        val h = head ?: return null
        val rec = JSONObject().put("version", 1).put("app", "fencecraft-android").put("startedAt", h.getString("startedAt"))
            .put("firmware", 3).put("motionMode", 0)
            .put("fence", JSONObject().put("points", h.getJSONArray("points")).put("zoneM", h.getDouble("zoneM"))
                .put("cornersFrom", h.getString("cornersFrom")))
            .put("fixes", fixes).put("motion", JSONArray()).put("states", states).put("pulses", pulses).put("cues", cues)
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
