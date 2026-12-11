package com.flyboybyte.fencecraft.collar

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FixQualityTest {
    @Test fun keepsFreshFixesAtTheAccuracyBoundary() {
        assertNull(rejectionReason(10_010, 15_010, 10_000, 25f))
    }

    @Test fun rejectsCachedDelayedAndFutureFixes() {
        assertEquals("stale_fix", rejectionReason(9_999, 10_100, 10_000, 1f))
        assertEquals("stale_fix", rejectionReason(10_000, 15_001, 10_000, 1f))
        assertEquals("stale_fix", rejectionReason(10_101, 10_100, 10_000, 1f))
    }

    @Test fun distinguishesPoorAndMissingAccuracy() {
        assertEquals("low_accuracy", rejectionReason(10_000, 10_100, 10_000, 25.1f))
        assertEquals("accuracy_unavailable", rejectionReason(10_000, 10_100, 10_000, null))
        assertEquals("accuracy_unavailable", rejectionReason(10_000, 10_100, 10_000, Float.NaN))
    }
}
