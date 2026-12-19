"""A car street under a bridge has no hump the terrain model's fill put there (dtm_heights._lower_humps)."""

import unittest

import numpy as np
from shapely.geometry import LineString, box

import dtm_heights


def _lattice(step=4.0, n=41):
    x_of = lambda i: -80 + np.asarray(i) * step
    y_of = lambda j: -80 + np.asarray(j) * step
    gj, gi = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    return np.full((n, n), 100.0, dtype=np.float32), x_of, y_of, x_of(gi), y_of(gj)


STREET = (LineString([(-80, 0), (80, 0)]), 5.0)
FOOTBRIDGE = box(-2, -30, 2, 30)  # 4 m wide, across the street


class LowerHumps(unittest.TestCase):
    def test_a_hump_under_a_footbridge_is_lowered(self):
        # The street climbs 1 m from west to east; under the footbridge the terrain
        # model filled the cutting in, 3 m over the street.
        grid, x_of, y_of, x, y = _lattice()
        grid[:] = 100 + (x + 80) / 160
        hump = (np.abs(x) <= 8) & (np.abs(y) <= 12)
        grid[hump] += 3.0
        street = np.abs(y) <= 5
        n = dtm_heights._lower_humps(grid, street, [STREET], [FOOTBRIDGE], x_of, y_of, 4.0)
        self.assertGreater(n, 0)
        on = street & (np.abs(x) <= 8)
        self.assertLess(np.abs(grid[on] - (100 + (x[on] + 80) / 160)).max(), 0.05)
        # Off the street (past its half width and HUMP_SIDE) the bank stays.
        self.assertTrue(np.all(grid[hump & (np.abs(y) > 5 + dtm_heights.HUMP_SIDE)] > 102.9))

    def test_short_approach_in_the_margin(self):
        for start, rise, expected in [(-10, 4, 100), (-10, 1, 101), (-1, 4, 104)]:
            grid, x_of, y_of, x, y = _lattice()
            grid[(x >= 0) & (x <= 8)] += rise
            link = (LineString([(start, 0), (40, 0)]), 4.)
            dtm_heights._lower_humps(grid, np.abs(y) <= 4, [link], [FOOTBRIDGE], x_of, y_of, 4.)
            self.assertAlmostEqual(grid[20, 21], expected)

    def test_a_dip_under_a_railway_bridge_stays(self):
        grid, x_of, y_of, x, y = _lattice()
        dip = (np.abs(x) <= 8) & (np.abs(y) <= 6)
        grid[dip] -= 2.0
        street = np.abs(y) <= 5
        before = grid.copy()
        self.assertEqual(dtm_heights._lower_humps(grid, street, [STREET], [FOOTBRIDGE], x_of, y_of, 4.0), 0)
        np.testing.assert_array_equal(grid, before)

    def test_a_street_along_under_a_viaduct_stays(self):
        grid, x_of, y_of, x, y = _lattice()
        grid[(np.abs(x) <= 40) & (np.abs(y) <= 6)] += 3.0
        viaduct = box(-40, -8, 40, 8)  # 80 m along the street: past HUMP_SPAN
        before = grid.copy()
        self.assertEqual(dtm_heights._lower_humps(grid, np.abs(y) <= 5, [STREET], [viaduct], x_of, y_of, 4.0), 0)
        np.testing.assert_array_equal(grid, before)


if __name__ == "__main__":
    unittest.main()
