package com.flyboybyte.fencecraft.collar

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.view.View
import kotlin.math.cos
import kotlin.math.max

// The fence and the walked track on a plain field, north up, to scale (no map tiles: nothing to download, little to
// draw). Track dots take the collar's state colour, as on the walk page.
class FenceView(ctx: Context) : View(ctx) {
    var corners: List<Pair<Double, Double>> = emptyList()
    var me: Pair<Double, Double>? = null
    var track: List<Triple<Double, Double, String>> = emptyList()

    private val fill = Paint().apply { color = Color.argb(40, 76, 187, 127); style = Paint.Style.FILL }
    private val line = Paint().apply { color = Color.WHITE; strokeWidth = 5f; style = Paint.Style.STROKE; isAntiAlias = true }
    private val dot = Paint().apply { isAntiAlias = true }
    private val text = Paint().apply { color = Color.LTGRAY; textSize = 30f; isAntiAlias = true }

    override fun onDraw(c: Canvas) {
        c.drawColor(Color.rgb(28, 40, 32))
        val pts = corners + listOfNotNull(me) + track.map { it.first to it.second }  // a walk outside the fence still fits
        if (pts.isEmpty()) {
            c.drawText("No fence yet", 30f, 50f, text)
            return
        }
        val lat0 = (pts.minOf { it.first } + pts.maxOf { it.first }) / 2
        val lon0 = (pts.minOf { it.second } + pts.maxOf { it.second }) / 2
        val ky = 111195.0
        val kx = 111195.0 * cos(Math.toRadians(lat0))
        fun xy(lat: Double, lon: Double) = ((lon - lon0) * kx) to ((lat - lat0) * ky)
        val local = pts.map { xy(it.first, it.second) }
        val span = max(20.0, local.maxOf { max(kotlin.math.abs(it.first), kotlin.math.abs(it.second)) } * 2.4)
        val s = minOf(width, height) / span
        fun sx(x: Double) = (width / 2 + x * s).toFloat()
        fun sy(y: Double) = (height / 2 - y * s).toFloat()
        if (corners.size >= 2) {
            val path = Path()
            corners.forEachIndexed { i, (la, lo) ->
                val (x, y) = xy(la, lo)
                if (i == 0) path.moveTo(sx(x), sy(y)) else path.lineTo(sx(x), sy(y))
            }
            if (corners.size >= 3) { path.close(); c.drawPath(path, fill) }
            c.drawPath(path, line)
        }
        for ((la, lo, st) in track) {
            val (x, y) = xy(la, lo)
            dot.color = colour(st)
            c.drawCircle(sx(x), sy(y), 5f, dot)
        }
        me?.let { (la, lo) ->
            val (x, y) = xy(la, lo)
            dot.color = Color.rgb(66, 133, 244)
            c.drawCircle(sx(x), sy(y), 14f, dot)
        }
        c.drawText(ft(span) + " across", 20f, height - 20f, text)
    }

    companion object {
        fun colour(state: String) = when (state) {
            "idle" -> Color.rgb(30, 143, 78)
            "warning" -> Color.rgb(224, 154, 26)
            "pulsing", "escaped" -> Color.rgb(200, 50, 42)
            else -> Color.rgb(123, 72, 200)
        }
    }
}
