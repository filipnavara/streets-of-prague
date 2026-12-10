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

    def test_the_bed_and_the_floor_between_the_cutting_s_walls(self):
        lines = np.r_[self.wall(4.0), self.wall(-4.0)[::-1]]  # (each run with its top on its left)
        new, out, n = tr.apply(self.new, lines, self.X, self.Y, self.ribbons, walls=lines, lidar=self.lidar)
        self.assertGreater(n, 0)
        self.assertAlmostEqual(self.at(new, 0, 0), 242.0)
        self.assertAlmostEqual(self.at(new, 0, 3), 242.0)  # (the LiDAR, at the bed's height)
        self.assertAlmostEqual(self.at(new, 0, 5), 246.0)  # (over the wall)
        inner = np.abs(out[:, 0]) < 15  # (not where the track and the walls end, at the grid's edge)
        self.assertTrue(np.all(np.abs(out[inner, 2] - out[inner, 3]) >= 3.5), "still walls")

    def test_no_cliff_where_the_corridor_ends(self):
        # (No wall: the change comes back to the ground round it in a bank. At Mezi Vodami
        # the corridor lifted half a grass strip 7 m beside the pavement.)
        # (The LiDAR has the floor wider than the corridor: no face of its own to keep.)
        lidar = np.where(np.abs(self.Y) < 10, 245.0, 246.0)
        ribbons = [(self.ribbons[0][0], np.full(41, 245.0))]
        new, _, _ = tr.apply(self.new, np.zeros((0, 6)), self.X, self.Y, ribbons, lidar=lidar)
        self.assertAlmostEqual(self.at(new, 0, 0), 245.0)
        self.assertLessEqual(np.abs(np.diff(new, axis=0)).max(), tr.SLOPE * 0.5 + 0.01)  # (a bank, give or take the relaxation)
        self.assertAlmostEqual(self.at(new, 0, 8), 246.0)

    def test_a_bump_between_two_beds_comes_down(self):
        # (Hostivař: a survey line between the two pairs of tracks kept the lattice's
        # 1.3 m bump while its change had to match its neighbours', none.)
        ground = self.lidar.copy()
        ground[(np.abs(self.Y - 2.5) < 0.6) & (np.abs(self.X) < 3)] += 1.3
        new, _, _ = tr.apply(ground, np.zeros((0, 6)), self.X, self.Y, self.ribbons, lidar=self.lidar)
        bump = (np.abs(self.Y - 2.5) < 0.6) & (np.abs(self.X) < 3)
        self.assertLess(np.abs(new - self.lidar)[bump].max(), 0.3)

    def test_a_cell_already_on_the_floor_stays_there(self):
        # (Hostivař: beside a cell coming 6 m down off the bulge, one already on the floor
        # sank 4 m under it when the change, not the height, was smoothed.)
        ground = self.new.copy()
        ground[np.abs(self.Y - 3) < 0.6] = 242.0
        new, _, _ = tr.apply(ground, np.zeros((0, 6)), self.X, self.Y, self.ribbons, lidar=self.lidar)
        self.assertGreaterEqual(new[np.abs(self.Y) < 4].min(), 242.0 - 1e-6)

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
        # (The street the track runs in is the road model's.)
        carriage = self.X > 10
        ground = np.where(carriage, 242.4, self.new)
        new, _, _ = tr.apply(ground, np.zeros((0, 6)), self.X, self.Y, self.ribbons, carriage=carriage, lidar=self.lidar)
        self.assertAlmostEqual(self.at(new, 15, 0), 242.4)
        self.assertAlmostEqual(self.at(new, 5, 0), 242.0)

    def test_over_a_carriageway_on_its_way_up_to_a_deck(self):
        # (Průmyslová over the trams at Nádraží Hostivař: its bridge drawn short, the
        # street on the ground in the map 6 m over the track, where the LiDAR has the floor.)
        carriage = (self.X > 0) & (self.X < 8)
        new, _, _ = tr.apply(self.new, np.zeros((0, 6)), self.X, self.Y, self.ribbons, carriage=carriage, lidar=self.lidar)
        self.assertAlmostEqual(self.at(new, 4, 0), 242.0)


class TrackTests(unittest.TestCase):
    def test_none_near_its_own_deck(self):
        # (Palackého most, Mezi Vodami: the map draws a bridge short, and the LiDAR along
        # the track there is the ground under the deck's end.)
        tile = {"box": [0, 0, 250, 250], "rails": [{"kind": "tram", "pts": [[0, 100], [250, 100]]}],
                "deckRails": [{"pts": [[100, 100], [150, 100]]}]}
        tracks = tr.ground_tracks(lambda k: tile if k == "1_1" else None, 1, 1)
        for t in tracks:
            self.assertGreaterEqual(t.distance(tr.LineString([(100, 100), (150, 100)])), tr.APPROACH - 1e-6)
        self.assertTrue(tracks)


    def test_up_to_its_own_deck_over_a_footway(self):
        # (Mezi Vodami: the track's deck over the footway's cutting is drawn from where the
        # ground is back at the track's height, the LiDAR's: the bed runs on up to it.)
        tile = {"box": [0, 0, 250, 250], "rails": [{"kind": "tram", "pts": [[0, 100], [250, 100]]}],
                "deckRails": [{"pts": [[100, 100], [115, 100]], "cut": True}]}
        tracks = tr.ground_tracks(lambda k: tile if k == "1_1" else None, 1, 1)
        deck = tr.LineString([(100, 100), (115, 100)])
        self.assertTrue(all(t.distance(deck) >= tr.CUT_CLEAR - 1e-6 for t in tracks))
        self.assertLess(min(t.distance(deck) for t in tracks), 1.0)

if __name__ == "__main__":
    unittest.main()
