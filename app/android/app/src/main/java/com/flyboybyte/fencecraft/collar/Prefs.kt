package com.flyboybyte.fencecraft.collar

import android.content.Context
import org.json.JSONArray

// The fence being set up, kept between runs: corners (lat, lon), warning-zone width, and where the corners came from
// (gps: marked where you stood; square: made around you), which the replay's evidence uses.
object Prefs {
    private fun p(ctx: Context) = ctx.getSharedPreferences("fence", Context.MODE_PRIVATE)

    fun corners(ctx: Context): List<Pair<Double, Double>> {
        val a = JSONArray(p(ctx).getString("corners", "[]"))
        return (0 until a.length()).map { a.getJSONArray(it).let { c -> c.getDouble(0) to c.getDouble(1) } }
    }

    fun setCorners(ctx: Context, c: List<Pair<Double, Double>>, from: String) {
        p(ctx).edit().putString("corners", JSONArray(c.map { JSONArray(listOf(it.first, it.second)) }).toString())
            .putString("from", from).apply()
    }

    fun cornersFrom(ctx: Context) = p(ctx).getString("from", "unknown")!!
    fun zoneM(ctx: Context) = p(ctx).getFloat("zone", 10f).toDouble()
    fun setZoneM(ctx: Context, m: Float) = p(ctx).edit().putFloat("zone", m).apply()
    fun squareM(ctx: Context) = p(ctx).getFloat("square", 60f)
    fun setSquareM(ctx: Context, m: Float) = p(ctx).edit().putFloat("square", m).apply()
    // Which mode the screen shows: "collar" (the firmware on a fence) or "log" (the GPS day logger).
    fun mode(ctx: Context) = p(ctx).getString("mode", "collar")!!
    fun setMode(ctx: Context, m: String) = p(ctx).edit().putString("mode", m).apply()
    // GPS log: minutes between fix tries. 5 is the collar's routine fix (the battery budget's case), 1 gives more tries.
    fun logEveryMin(ctx: Context) = p(ctx).getInt("logEvery", 5)
    fun setLogEveryMin(ctx: Context, m: Int) = p(ctx).edit().putInt("logEvery", m).apply()
}
