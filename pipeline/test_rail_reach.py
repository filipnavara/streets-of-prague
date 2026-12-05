"""The railway beyond a tile's edge, for the game's carried track (rail_reach.py)."""
import unittest

import numpy as np

from rail_reach import RailReach


def reach():
    meta = {"tile": 250.0, "box": [0.0, 0.0, 1000.0, 1000.0]}
    terrain = {"index": {"n": 3, "step": 10.0}, "tiles": {}}
    return RailReach([], meta, terrain, ".", None)


class LatticeTests(unittest.TestCase):
    """Heights read as the game reads them, a step in the ground on the side of the point."""

    def test_plain_ground_is_bilinear(self):
        hm = np.array([[0.0, 10.0, 0.0], [10.0, 20.0, 0.0], [0.0, 0.0, 0.0]])
        self.assertAlmostEqual(reach()._bilinear(hm, "0_0", 5.0, 5.0), 10.0)

    def test_across_a_cutting_s_wall_the_floor_stays_the_floor(self):
        hm = np.array([[0.0, 20.0, 20.0], [0.0, 20.0, 20.0], [0.0, 0.0, 0.0]])
        labels = np.array([[2, 0, 0], [2, 0, 0], [0, 0, 0]], dtype="u1")
        self.assertAlmostEqual(reach()._bilinear(hm, "0_0", 3.0, 5.0, labels), 0.0)
        self.assertAlmostEqual(reach()._bilinear(hm, "0_0", 7.0, 5.0, labels), 20.0)


class EmptyTests(unittest.TestCase):
    def test_no_railway_no_reach(self):
        self.assertEqual(reach().tile("0_0"), [])


if __name__ == "__main__":
    unittest.main()
