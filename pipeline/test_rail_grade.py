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


class Eased(unittest.TestCase):
    def test_all_of_the_line_where_the_whole_track_is_on_its_ground(self):
        np.testing.assert_array_equal(rail_grade.eased(np.ones(100, bool), np.zeros(100, bool)), 1.0)

    def test_less_and_less_towards_a_stretch_off_the_line(self):
        ours = np.ones(100, bool)
        ours[60:] = False
        e = rail_grade.eased(ours, np.zeros(100, bool))
        self.assertAlmostEqual(e[59], rail_grade.SPACING / rail_grade.EASE)
        self.assertAlmostEqual(e[60 - int(rail_grade.EASE / 2)], 0.5)
        self.assertEqual(e[10], 1.0)

    def test_not_towards_a_pit_or_a_bridge(self):
        ours = np.ones(100, bool)
        ours[50:52] = False
        np.testing.assert_array_equal(rail_grade.eased(ours, np.zeros(100, bool)), 1.0)
        ours[50:70] = False
        aloft = ~ours
        np.testing.assert_array_equal(rail_grade.eased(ours, aloft)[ours], 1.0)


class Crossed(unittest.TestCase):
    def test_a_terrace_with_the_track_s_ground_at_both_ends(self):
        ours, terrace = np.ones(100, bool), np.zeros(100, bool)
        ours[40:60], terrace[40:60] = False, True
        np.testing.assert_array_equal(rail_grade.crossed(ours, terrace), terrace)

    def test_not_a_long_one_or_one_the_track_ends_on(self):
        ours, terrace = np.ones(200, bool), np.zeros(200, bool)
        ours[40:40 + int(rail_grade.CROSS) + 1], terrace[40:40 + int(rail_grade.CROSS) + 1] = False, True
        ours[180:], terrace[180:] = False, True
        self.assertFalse(rail_grade.crossed(ours, terrace).any())

    def test_not_where_the_ground_beside_it_isnt_the_track_s(self):
        ours, terrace = np.ones(100, bool), np.zeros(100, bool)
        ours[35:60], terrace[40:60] = False, True
        self.assertFalse(rail_grade.crossed(ours, terrace).any())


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

    def test_no_step_where_the_track_comes_off_its_ground(self):
        # A dip 6 m deep whose sides fall at 20 %: from 6 m down them the ground is more
        # than LIMIT under the line and left alone, and the formation eases back to the
        # ground before that. Stopping short it left a step of 1.6 m between two points.
        grid, step = lattice(lambda x, y: 200.0 - np.minimum(6.0, 0.2 * np.maximum(0.0, 44.0 - np.abs(x - 120.0))))
        before = grid.copy()
        moved, mean, graded, left = rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track])
        self.assertGreater(left, 20)
        self.assertLess(np.abs(np.diff(grid[29:31, 8:53].astype(float), axis=1)).max(), 0.2 * step + 0.1)
        np.testing.assert_array_equal(grid[28:32, 28:33], before[28:32, 28:33])

    def terrace(self, cols):
        """A lattice with a wall's strip across the track, 1.3 m over the ground."""
        grid, step = lattice(lambda x, y: np.full(np.shape(x), 200.0))
        terraces = np.zeros(grid.shape, dtype=bool)
        terraces[:, cols] = True
        grid[terraces] = 201.3
        return grid, step, ~terraces, terraces

    def test_a_terrace_across_the_track_takes_the_line_under_it(self):
        grid, step, ground, terraces = self.terrace(slice(28, 32))
        rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track], ~terraces, None, ground, terraces)
        self.assertLess(np.abs(grid[29:31, 8:53] - 200.0).max(), 0.06)
        # (Away from the track the strip is the wall's still.)
        self.assertEqual(float(grid[10, 30]), np.float32(201.3))

    def test_a_terrace_along_the_track_stays(self):
        grid, step, ground, terraces = self.terrace(slice(20, 40))
        before = grid.copy()
        rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track], ~terraces, None, ground, terraces)
        np.testing.assert_array_equal(grid[terraces], before[terraces])

    def test_a_terrace_stays_without_the_mask(self):
        grid, step, ground, terraces = self.terrace(slice(28, 32))
        before = grid.copy()
        rail_grade.grade_grid(grid, 0.0, 0.0, step, [self.track], ~terraces, None, ground)
        np.testing.assert_array_equal(grid[terraces], before[terraces])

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
