import unittest

from tools import airtime  # matches the tools/ CLI import path
from tools.relay_timing import EVENT_LEN, exchange


class RelayTimingTest(unittest.TestCase):
    def test_legacy_two_hop_ack_can_pass_while_fence_misses(self):
        ack = exchange(2, [airtime.ACK_LEN], uplink_size=EVENT_LEN, align_window=False)
        fence = exchange(2, airtime.fence_frames(64), align_window=False)
        self.assertTrue(ack.complete)
        self.assertEqual(ack.first_downlink_ms, 1400)
        self.assertFalse(fence.complete)
        self.assertEqual(fence.first_downlink_ms, 1512)
        self.assertEqual(fence.downlinks_delivered, 0)

    def test_aligned_fence_fits_with_longer_frames_and_more_airtime(self):
        frames = airtime.fence_frames(64)
        results = [exchange(n, frames) for n in range(3)]
        self.assertTrue(all(r.complete for r in results))
        self.assertEqual([r.first_downlink_ms for r in results], [1020, 1020, 1020])
        self.assertEqual([r.airtime_ms for r in results], [781, 1902, 2853])
        self.assertEqual([r.largest_frame_bytes for r in results], [62, 78, 78])

    def test_late_store_and_directional_outages(self):
        sizes = [airtime.ACK_LEN]
        late = exchange(2, sizes, uplink_size=EVENT_LEN, ready_ms=1200)
        self.assertFalse(late.complete)
        self.assertGreater(late.first_downlink_ms, 1500)
        up = exchange(2, sizes, uplink_outage=2)
        down = exchange(2, sizes, downlink_outage=2)
        self.assertIsNone(up.uplink_at_ms)
        self.assertIsNotNone(down.uplink_at_ms)
        self.assertFalse(down.complete)
        self.assertGreater(down.airtime_ms, up.airtime_ms)
