"""check_build.py targets: the edge cells by a wall's line are left out of the seam check."""
import unittest

import numpy as np

import check_build as cb


class WallLineTests(unittest.TestCase):
    def test_a_wall_s_cells_left_out_and_a_flat_outline_s_kept(self):
        # Two outlines: a 4.5 m wall crossing the edge y = 0 at a slant, and an outline
        # with no rise (a terrace's flat side) crossing it further along.
        lines = np.array([[0, -5, 240, 235.5, 0, 0], [3, 0, 240, 235.5, 0, 0], [6, 5, 240, 235.5, 0, 0],
                          [20, -5, 236, 236, 0, 0], [20, 5, 236.1, 236.1, 0, 0]], float)
        segs = cb.wall_segments(lines, [3, 2])
        self.assertEqual(len(segs), 2)
        xs = np.arange(0, 25, 0.5)
        near = cb.near_wall(np.c_[xs, np.zeros_like(xs)], segs)
        self.assertTrue(near[xs == 3.0].all())
        self.assertFalse(near[(xs < 2.0) | (xs > 4.0)].any())

    def test_a_single_wall_point_and_no_lengths(self):
        lines = np.array([[1, 0, 200, 195, 0, 0], [8, 0, 200, 195, 0, 0]], float)
        self.assertEqual(len(cb.wall_segments(lines, None)), 1)
        self.assertEqual(len(cb.wall_segments(lines[:1], [1])), 1)
        self.assertEqual(len(cb.wall_segments(np.zeros((0, 6)), [])), 0)


if __name__ == "__main__":
    unittest.main()
