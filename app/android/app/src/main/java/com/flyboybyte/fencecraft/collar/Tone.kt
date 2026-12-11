package com.flyboybyte.fencecraft.collar

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack

// The collar's buzzer: a square wave at exactly the frequency the firmware sets (its rising scale). The writer thread
// runs only while a tone is on, so a quiet day costs no CPU here.
class Tone {
    private val rate = 22050
    @Volatile private var hz = 0
    private var thread: Thread? = null  // guarded by lock
    private val lock = Object()

    fun set(newHz: Int) {
        synchronized(lock) {
            hz = newHz
            if (newHz > 0 && thread == null) thread = Thread(::play, "tone").also { it.start() }
        }
    }

    fun stop() = set(0)

    private fun play() {
        val chunk = rate / 50  // 20 ms
        val track = AudioTrack.Builder()
            .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM)
                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
            .setAudioFormat(AudioFormat.Builder().setSampleRate(rate).setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
            .setBufferSizeInBytes(chunk * 2 * 4).setTransferMode(AudioTrack.MODE_STREAM).build()
        val buf = ShortArray(chunk)
        var phase = 0.0
        track.play()
        try {
            while (true) {
                val f = hz
                if (f <= 0) {
                    synchronized(lock) { if (hz <= 0) { thread = null; return } }  // set() may have raced in
                    continue
                }
                val step = f.toDouble() / rate
                for (i in buf.indices) {
                    buf[i] = if (phase < 0.5) 6000 else -6000
                    phase += step
                    if (phase >= 1.0) phase -= 1.0
                }
                track.write(buf, 0, buf.size)
            }
        } finally {
            track.stop()
            track.release()
        }
    }
}
