"""Tram ribbons (tram_ribbons.py): a tram track's bed from a profile fitted along it, which
stops at the walls beside the track and levels the false steps across it. At Nádraží
Hostivař the ground rules held a 2.5-5 m bump in the bed under Průmyslová's bridge."""
import unittest

import numpy as np

import tram_ribbons as tr


class FitTests(unittest.TestCase):
    def test_a_steady_climb_with_a_spike_and_a_gap(self):
        z = 240 + 0.03 * np.arange(60.0)
        z[20] += 3.0  # (a pole's foot)
        z[40:44] = np.nan  # (a hole in the scan)
        h = tr.fit(z)
        truth = 240 + 0.03 * np.arange(60.0)
        self.assertLess(abs(h[20] - truth[20]), 0.1)
        self.assertLess(np.abs(h - truth).max(), 0.1)

    def test_too_few_readings(self):
        self.assertIsNone(tr.fit(np.array([np.nan, 1.0, np.nan])))


class ApplyTests(unittest.TestCase):
    """A track along y = 0 at 242 m on a 0.5 m grid; the ground a bump of 246 m."""

    def setUp(self):
        xs = np.arange(-20, 20.01, 0.5)
        self.X, self.Y = np.meshgrid(xs, xs)
        self.new = np.full(self.X.shape, 246.0)
        self.lidar = np.where(np.abs(self.Y) < 4, 242.0, 246.0)  # (the cutting's floor, 8 m wide)
        line = np.c_[np.arange(-20, 20.01, 1.0), np.zeros(41)]
        self.ribbons = [(line, np.full(len(line), 242.0))]

    def at(self, grid, x, y):
        return grid[int(round((y + 20) / 0.5)), int(round((x + 20) / 0.5))]

    def wall(self, y, top=246.0, foot=242.0):
        """A wall's step line along y (its top on the side away from the track)."""
        x = np.arange(-20, 20.01, 0.25)
        return np.c_[x, np.full(len(x), y), np.full(len(x), top), np.full(len(x), foot), np.zeros(len(x)), np.zeros(len(x))]

    def test_the_bed_and_the_floor_beside_it(self):
        new, _, n = tr.apply(self.new, np.zeros((0, 6)), self.X, self.Y, self.ribbons, lidar=self.lidar)
        self.assertGreater(n, 0)
        self.assertAlmostEqual(self.at(new, 0, 0), 242.0)
        self.assertAlmostEqual(self.at(new, 0, 3), 242.0)  # (the LiDAR, at the bed's height)
        self.assertAlmostEqual(self.at(new, 0, 6), 246.0)  # (the LiDAR's bank, off the bed's height)

    def test_stops_at_a_wall_beside_the_track_and_keeps_its_top(self):
        # (The survey's wall 2 m inside the floor the LiDAR has: it stands where the survey says.)
        lines = self.wall(2.0)
        new, out, _ = tr.apply(self.new, lines, self.X, self.Y, self.ribbons, walls=lines, lidar=self.lidar)
        self.assertAlmostEqual(self.at(new, 0, 1), 242.0)
        self.assertAlmostEqual(self.at(new, 0, 3), 246.0)
        self.assertTrue(np.all(out[:, 2] == 246.0))
        self.assertTrue(np.all(np.abs(out[:, 2] - out[:, 3]) >= 3.5), "still a wall")

    def test_a_step_across_the_track_is_levelled(self):
        y = np.arange(-6, 6.01, 0.25)
        lines = np.c_[np.full(len(y), 5.0), y, np.full(len(y), 247.0), np.full(len(y), 245.0), np.zeros(len(y)), np.zeros(len(y))]
        new, out, _ = tr.apply(self.new, lines, self.X, self.Y, self.ribbons, walls=lines, lidar=self.lidar)
        on = np.abs(out[:, 1]) < 1.0
        self.assertTrue(np.allclose(out[on, 2], 242.0, atol=0.05))
        self.assertTrue(np.allclose(out[on, 3], 242.0, atol=0.05))

    def test_not_on_a_carriageway(self):
        carriage = self.X > 10
        new, _, _ = tr.apply(self.new, np.zeros((0, 6)), self.X, self.Y, self.ribbons, carriage=carriage, lidar=self.lidar)
        self.assertAlmostEqual(self.at(new, 15, 0), 246.0)
        self.assertAlmostEqual(self.at(new, 5, 0), 242.0)


if __name__ == "__main__":
    unittest.main()
