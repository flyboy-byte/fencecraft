import unittest

from tools.bridge_path import fresnel_radius, path_clearance


class BridgePathTest(unittest.TestCase):
    def test_flat_path_and_obstructed_midpoint(self):
        distance = 3218.688
        midpoint = distance / 2
        self.assertAlmostEqual(fresnel_radius(distance, midpoint, 5.8), 6.45, places=2)
        flat = [(0, 100, 0), (midpoint, 100, 0), (distance, 100, 0)]
        trees = [(0, 100, 0), (midpoint, 100, 6), (distance, 100, 0)]
        clear_margin, _ = path_clearance(flat, 8, 8, 5.8, 4 / 3)
        obstructed_margin, at = path_clearance(trees, 8, 8, 5.8, 4 / 3)
        self.assertGreater(clear_margin, 0)
        self.assertEqual(at, midpoint)
        self.assertAlmostEqual(clear_margin - obstructed_margin, 6)
        self.assertLess(obstructed_margin, 0)
