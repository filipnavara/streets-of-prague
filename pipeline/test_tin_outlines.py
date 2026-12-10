"""An outline that is no wall takes the mesh's surface from its own two sides
(tin_tiles.own_ground), and a corner where outlines meet is no step of its own (tin.runs)."""
import unittest

import numpy as np

import tin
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


class RunsTests(unittest.TestCase):
    """Rows of x, y, each side's height, each side."""

    def test_a_wall_s_last_point_is_where_the_sides_change(self):
        piece = np.array([[0, 0, 5, 1, 10, 3], [1, 0, 5, 1, 10, 3], [2, 0, 5, 1, 8, 3], [3, 0, 5, 1, 8, 3]], float)
        self.assertEqual([len(r) for r in tin.runs(piece)], [3, 2])

    def test_a_corner_read_with_the_sides_across_it_is_no_step(self):
        # Where terraces 10 and 8 on top meet 3 and 5 below, the corner's own row reads 5 | 3,
        # and the outline on from it is 10 | 8: no step 5 | 3 along that one's first quarter
        # metre, which put 5's ground behind 10's wall (a pit 1.1 m deep under a track).
        piece = np.array([[0, 2, 1, 1, 3, 5], [0, 1, 1, 1, 3, 5], [0, 0, 1, 1, 5, 3], [0, -0.25, 5, 5, 10, 8], [0, -1, 5, 5, 10, 8]], float)
        sides = [(int(r[0, 4]), int(r[0, 5]), len(r)) for r in tin.runs(piece)]
        self.assertEqual(sides, [(3, 5, 3), (10, 8, 2)])


if __name__ == "__main__":
    unittest.main()
