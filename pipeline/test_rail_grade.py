"""The railway's formation (rail_grade.py): the ground under a track follows the track.
Round Libeň 9 % of the railway's metres were wavier than a train could run over, the
lattice's mix of drains, shoulders and walls' ramps under each track a point at a time."""
import unittest

import numpy as np
import shapely

import rail_grade


def lattice(height, n=60, step=4.0):
    j, i = np.mgrid[0:n, 0:n]
    return np.asarray(height(i * step, j * step), dtype=np.float32), step


class Profile(unittest.TestCase):
    def test_a_grade_stays_as_it_is(self):
        h = 200.0 + 0.01 * np.arange(200)
        np.testing.assert_allclose(rail_grade.profile(h), h, atol=1e-3)

    def test_a_pit_is_an_outlier_not_a_target(self):
        h = np.full(200, 200.0)
        h[90:96] -= 2.0
        self.assertLess(np.abs(rail_grade.profile(h) - 200.0).max(), 0.05)

    def test_runs_straight_on_where_nothing_is_known(self):
        h = 200.0 + 0.01 * np.arange(200)
        known = np.ones(200)
        known[80:120] = 0
        z = rail_grade.profile(np.where(known > 0, h, 150.0), known)
        np.testing.assert_allclose(z, h, atol=0.01)


class Formation(unittest.TestCase):
    track = shapely.LineString([(20, 118), (220, 118)])

    def test_waves_under_a_track_are_graded_out(self):
        grid, step = lattice(lambda x, y: 200.0 + 0.3 * np.sin(x / 5.0) * np.cos(y / 3.0))
        moved, mean, graded, left = rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track])
        self.assertGreater(moved, 50)
        self.assertEqual(left, 0)
        # (The track's own cells: both lattice rows it runs between.)
        self.assertLess(np.abs(grid[29:31, 8:53] - 200.0).max(), 0.06)

    def test_the_ground_away_from_the_track_stays(self):
        grid, step = lattice(lambda x, y: 200.0 + 0.3 * np.sin(x / 5.0) * np.cos(y / 3.0))
        before = grid.copy()
        rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track])
        far = np.abs(np.arange(60) * step - 118) > rail_grade.HALF + rail_grade.SHOULDER + step
        np.testing.assert_array_equal(grid[far], before[far])

    def test_a_cuttings_side_keeps_its_height_but_not_under_the_track(self):
        # A cutting one lattice column wide: its sides are two of the track's cell corners.
        grid, step = lattice(lambda x, y: np.where(np.abs(y - 116) < 1, 200.0, 205.0))
        rail_grade.grade_grid(grid, 0.0, 0.0, step, [shapely.LineString([(20, 117), (220, 117)])])
        self.assertLess(np.abs(grid[29:31, 8:53] - 200.0).max(), 0.3)
        self.assertEqual(grid[26, 30], 205.0)

    def test_a_dip_the_track_is_carried_over_is_left(self):
        grid, step = lattice(lambda x, y: np.where(np.abs(x - 120) < 14, 194.0, 200.0))
        before = grid.copy()
        moved, mean, graded, left = rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track])
        self.assertGreater(left, 20)
        np.testing.assert_array_equal(grid[28:32, 28:33], before[28:32, 28:33])

    def test_not_on_a_bridge_and_straight_across_it(self):
        grid, step = lattice(lambda x, y: np.where(np.abs(x - 120) < 14, 194.0, 200.0 + 0.3 * np.sin(x / 5.0)))
        before = grid.copy()
        bridge = shapely.box(104, 100, 136, 136)
        moved, mean, graded, left = rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track], skip=bridge)
        self.assertEqual(left, 0)
        np.testing.assert_array_equal(grid[28:32, 28:33], before[28:32, 28:33])
        self.assertLess(np.abs(grid[29:31, 8:24] - 200.0).max(), 0.15)

    def test_points_that_arent_free_stay(self):
        grid, step = lattice(lambda x, y: 200.0 + 0.3 * np.sin(x / 5.0) * np.cos(y / 3.0))
        before = grid.copy()
        free = np.ones(grid.shape, dtype=bool)
        free[:, 20:30] = False
        rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track], free)
        np.testing.assert_array_equal(grid[:, 20:30], before[:, 20:30])

    def test_tracks_side_by_side_share_a_height_unless_far_apart_in_it(self):
        beside = shapely.LineString([(20, 123), (220, 123)])
        grid, step = lattice(lambda x, y: 200.0 + np.where(y > 120.5, 0.3, 0.0))
        rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track, beside])
        self.assertLess(np.ptp(grid[29:32, 10:50]), 0.26)
        # A ramp 3 m over the main line is another formation.
        grid, step = lattice(lambda x, y: 200.0 + np.where(y > 122, 3.0, 0.0))
        rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track, shapely.LineString([(20, 127), (220, 127)])])
        self.assertLess(abs(float(grid[29, 30]) - 200.0), 0.1)
        self.assertLess(abs(float(grid[32, 30]) - 203.0), 0.1)

    def test_the_tiles_are_written_back(self):
        N, step = 10, 4.0
        tiles = {(0, 0): np.full((N + 1, N + 1), 200.0, dtype=np.float32), (1, 0): np.full((N + 1, N + 1), 200.0, dtype=np.float32)}
        tiles[(0, 0)][5, 4:6] += 0.5
        out = rail_grade.grade(tiles, N, step, 0.0, 0.0, [shapely.LineString([(2, 21), (78, 21)])])
        self.assertGreater(out["points"], 0)
        self.assertLess(float(tiles[(0, 0)][5, 5]) - 200.0, 0.2)
        np.testing.assert_array_equal(tiles[(0, 0)][:, N], tiles[(1, 0)][:, 0])


if __name__ == "__main__":
    unittest.main()
