"""Rail ribbons (rail_ribbons.py): the railway's tracks fitted together."""
import unittest

import numpy as np
from shapely.geometry import LineString

import rail_ribbons


def tile(rails, covered=()):
    return {"box": [0, 0, 250, 250],
            "rails": [{"kind": "rail", "pts": r} for r in rails],
            "bridgeTracks": [{"level": 1, "pts": r} for r in covered]}


class Network(unittest.TestCase):
    def test_tracks_are_cut_where_they_meet_and_at_a_deck(self):
        main, branch = [[10, 100], [200, 100]], [[100, 100], [200, 130]]
        t = tile([main, branch], covered=[[[150, 100], [200, 100]]])
        pieces, ends = rail_ribbons.network(lambda k: t if k == "0_0" else None, 0, 0)
        for got, want in zip(sorted(p.length for p in pieces), [50, 90, 104.4]):
            self.assertAlmostEqual(got, want, delta=1.0)
        (k, e), = ends
        self.assertAlmostEqual(pieces[k].length, 50, delta=1.0)
        self.assertAlmostEqual(pieces[k].coords[e][0], 150, delta=1.0)

    def test_a_track_over_a_tunnel_is_not_in_it(self):
        main = [[10, 100], [200, 100]]
        t = tile([main], covered=[[[80, 60], [120, 140]]])  # (a bore crossing under it)
        t["bridgeTracks"][0]["level"] = -1
        pieces, ends = rail_ribbons.network(lambda k: t if k == "0_0" else None, 0, 0)
        self.assertEqual(len(pieces), 1)
        self.assertEqual(ends, set())


class Fit(unittest.TestCase):
    def test_a_switchs_legs_meet_at_one_height(self):
        pieces = [LineString([[0, 0], [60, 0]]), LineString([[60, 0], [120, 0]]), LineString([[60, 0], [120, 20]])]
        # (The branch's ground 0.4 m over the main line's, right from the switch.)
        lidar = lambda xs, ys: np.where(ys > 0.5, 200.4, 200.0)  # noqa: E731
        a, b, c = rail_ribbons.fit_network(pieces, set(), lidar)
        self.assertAlmostEqual(a[1][-1], b[1][0], delta=0.02)
        self.assertAlmostEqual(a[1][-1], c[1][0], delta=0.02)
        self.assertAlmostEqual(c[1][-1], 200.4, delta=0.05)
        self.assertLess(np.abs(np.diff(c[1], 2)).max(), 0.01)

    def test_a_pit_in_the_readings_is_bridged(self):
        piece = LineString([[0, 0], [100, 0]])
        lidar = lambda xs, ys: 200.0 + 0.01 * xs - np.where((xs > 40) & (xs < 46), 1.5, 0.0)  # noqa: E731
        (xy, h), = rail_ribbons.fit_network([piece], set(), lidar)
        self.assertLess(np.abs(h - (200.0 + 0.01 * xy[:, 0])).max(), 0.05)

    def test_an_end_at_a_deck_runs_onto_it(self):
        piece = LineString([[0, 0], [100, 0]])
        # (The street under the deck's end, 6 m down, for the last 8 m.)
        lidar = lambda xs, ys: np.where(xs > 92, 194.0, 200.0)  # noqa: E731
        decks = lambda x, y: [200.3, 212.0]  # noqa: E731  (its deck, and a bridge overhead)
        (xy, h), = rail_ribbons.fit_network([piece], {(0, -1)}, lidar, decks)
        self.assertAlmostEqual(h[-1], 200.3, delta=0.03)
        self.assertGreater(h.min(), 199.95)
        self.assertLess(np.abs(np.diff(h)).max(), 0.035)  # (a railway's 3.5 %)

    def test_a_leg_no_scan_saw_is_level_from_its_switch(self):
        pieces = [LineString([[0, 0], [60, 0]]), LineString([[60, 0], [120, 0]]), LineString([[60, 0], [120, 20]])]
        lidar = lambda xs, ys: np.where(ys > 0.5, np.nan, 200.0 + 0.01 * xs)  # noqa: E731
        _, _, c = rail_ribbons.fit_network(pieces, set(), lidar)
        self.assertLess(np.abs(c[1] - 200.6).max(), 0.7)

    def test_a_piece_no_scan_saw_is_left(self):
        piece = LineString([[0, 0], [30, 0]])
        self.assertEqual(rail_ribbons.fit_network([piece], set(), lambda xs, ys: np.full(len(xs), np.nan)), [None])


if __name__ == "__main__":
    unittest.main()
