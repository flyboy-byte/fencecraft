package com.flyboybyte.fencecraft.collar

// The collar firmware core (firmware/common), the same build the walk page runs as collar.wasm, through JNI.
// Call it from one thread only (CollarService's).
object NativeCollar {
    init { System.loadLibrary("phonecollar") }

    val STATES = listOf("idle", "warning", "pulsing", "escaped", "outside at start", "safe")
    val SAFE_REASONS = mapOf(1 to "no fence", 2 to "GPS not good enough", 4 to "low battery", 8 to "pulse board fault",
        16 to "too hot", 32 to "watchdog")

    external fun fenceClear()
    external fun fenceAdd(latE7: Int, lonE7: Int): Int
    external fun fenceCommit(version: Int, zoneDm: Int): Int
    external fun boot(nowMs: Double, species: Int, motionMode: Int)
    external fun fix(nowMs: Double, timeS: Long, latE7: Int, lonE7: Int, hdop: Float, sats: Int, speed: Float, course: Float)
    external fun motion()
    external fun wake(nowMs: Double): Double
    private external fun read(): FloatArray

    data class Reading(
        val state: String, val zone: Int, val buzzerHz: Int, val gnssOn: Boolean, val safeReason: Int,
        val fenceVersion: Int, val marginM: Float?, val headingOut: Boolean, val stationary: Boolean, val speed: Float,
        val pulses: Int, val audioCues: Int, val eventId: Int, val lastPulseJ: Float, val vcap: Float, val stimFaults: Int,
    )

    fun reading(): Reading {
        val v = read()
        val s = v[0].toInt()
        return Reading(STATES.getOrElse(s) { s.toString() }, v[1].toInt(), v[2].toInt(), v[3] != 0f, v[4].toInt(),
            v[5].toInt(), if (v[6] > 1e8f) null else v[6], v[7] != 0f, v[8] != 0f, v[9], v[10].toInt(), v[11].toInt(),
            v[12].toInt(), v[13], v[14], v[15].toInt())
    }

    // Same mapping as app/web/walk/collar.js: a phone gives an accuracy radius, the collar wants HDOP and satellites.
    // HDOP ~ accuracy / 2.5 m (pulse allowed at 5 m or better), 9 satellites at <= 10 m, else 5. An assumption.
    fun hdop(accuracyM: Float) = maxOf(0.6f, accuracyM / 2.5f)
    fun sats(accuracyM: Float) = if (accuracyM <= 10f) 9 else 5
}
