"""An outline that is no wall takes the mesh's surface from its own two sides (tin_tiles.own_ground)."""
import unittest

import numpy as np

import tin_tiles


class OwnGroundTests(unittest.TestCase):
    def setUp(self):
        # Every 0.5 m: two terraces (3 and 8) at 110.4 side by side, a cutting (0) at 105.4 from y = 5 m.
        self.g = 0.5
        ys, xs = np.mgrid[0:21, 0:21] * self.g
        self.side = np.where(ys >= 5, 0, np.where(xs < 5, 8, 3)).astype(np.uint8)
        self.new = np.where(ys >= 5, 105.4, 110.4)

    def at(self, x, y, l=8, r=3, h=110.0):
        return tin_tiles.own_ground(self.new, self.side, np.array([[x, y, h, h, l, r]]), 0.0, 0.0, self.g)[0]

    def test_the_outline_s_end_at_a_wall_keeps_its_sides_height(self):
        self.assertAlmostEqual(self.at(5.0, 4.8), 110.4)

    def test_away_from_the_wall_it_is_the_surface(self):
        self.new[4, 10] = 110.0
        self.assertAlmostEqual(self.at(5.0, 2.0), 110.0)

    def test_with_none_of_its_own_ground_round_it_what_it_had(self):
        self.assertAlmostEqual(self.at(5.2, 7.2, h=109.0), 109.0)


if __name__ == "__main__":
    unittest.main()
