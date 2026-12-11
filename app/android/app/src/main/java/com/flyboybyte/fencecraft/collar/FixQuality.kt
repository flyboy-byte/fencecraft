package com.flyboybyte.fencecraft.collar

internal const val MAX_ACCURACY_METRES = 25f
internal const val MAX_FIX_AGE_MS = 5_000L

/** Null means that the provider fix is suitable for the day log. */
internal fun rejectionReason(
    acquiredMs: Long, receivedMs: Long, attemptMs: Long, accuracy: Float?,
): String? = when {
    acquiredMs < attemptMs || receivedMs - acquiredMs !in 0..MAX_FIX_AGE_MS -> "stale_fix"
    accuracy == null || !accuracy.isFinite() || accuracy < 0 -> "accuracy_unavailable"
    accuracy > MAX_ACCURACY_METRES -> "low_accuracy"
    else -> null
}
