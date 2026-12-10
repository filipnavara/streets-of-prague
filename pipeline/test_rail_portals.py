"""A railway's last metres before a tunnel's mouth under the ground over it (rail_portals)."""
import unittest

import numpy as np

import rail_portals


def embankment(xs, ys):
    """Vysočany: the embankment over the tunnel at 212 m out to y = 18, the cutting at 205.5 m."""
    return float(np.where(ys < 18, 212.0, 205.5))


class BuriedTests(unittest.TestCase):
    def test_the_track_goes_into_the_slope_at_the_cutting_s_end(self):
        rails = [{"kind": "rail", "pts": [[0.0, 0.0], [0.0, 100.0]]}]
        got = rail_portals.buried(rails, [(0.0, 0.0)], embankment)
        self.assertEqual(len(got), 1)
        self.assertAlmostEqual(got[0].length, 18.0, delta=1.0)
        self.assertEqual(tuple(got[0].coords[0]), (0.0, 0.0))

    def test_a_dip_before_a_hump_at_the_cutting_s_end_isn_t_its_floor(self):
        # (Vysočany's west track: 207.2 m, 209.9 m, then the cutting at 205.4 m.)
        def uneven(x, y):
            return 212.0 if y < 12 else 206.3 if y < 14 else 209.9 if y < 17 else 205.4
        rails = [{"kind": "rail", "pts": [[0.0, 0.0], [0.0, 100.0]]}]
        (got,) = rail_portals.buried(rails, [(0.0, 0.0)], uneven)
        self.assertAlmostEqual(got.length, 17.0, delta=1.0)

    def test_a_track_into_a_hill_at_its_foot_keeps_its_metres(self):
        rails = [{"kind": "rail", "pts": [[0.0, 0.0], [0.0, 100.0]]}]
        self.assertEqual(rail_portals.buried(rails, [(0.0, 0.0)], lambda x, y: 205.5 + 0.02 * (100 - y) / 100), [])

    def test_without_a_tunnel_the_track_stays(self):
        rails = [{"kind": "rail", "pts": [[0.0, 0.0], [0.0, 100.0]]}]
        self.assertEqual(rail_portals.buried(rails, [(50.0, 50.0)], embankment), [])

    def test_a_portal_at_a_deck_s_end_leaves_the_deck_alone(self):
        # (The tunnels at the end of Vysočany's deck at 206 m: the street under it.)
        rails = [{"kind": "rail", "pts": [[0.0, 0.0], [0.0, 100.0]]}]
        decks = [{"level": 1, "pts": [[0.0, 0.0], [0.0, 30.0]]}]
        self.assertEqual(rail_portals.buried(rails, [(0.0, 0.0)], embankment, decks), [])


class TrimTests(unittest.TestCase):
    def test_only_the_track_along_the_buried_stretch_loses_it(self):
        rails = [{"kind": "rail", "pts": [[0.0, 0.0], [0.0, 100.0]]}]
        stretch = rail_portals.buried(rails, [(0.0, 0.0)], embankment)
        crossing = {"kind": "rail", "pts": [[-20.0, 10.0], [20.0, 10.0]]}
        tram = {"kind": "tram", "pts": [[0.0, 0.0], [0.0, 50.0]]}
        got = rail_portals.trim(rails + [crossing, tram], stretch)
        self.assertIn(crossing, got)
        self.assertIn(tram, got)
        (left,) = [r for r in got if r["kind"] == "rail" and r is not crossing and r["pts"][0][0] == 0.0]
        self.assertAlmostEqual(left["pts"][0][1], 18.0, delta=1.0)
        self.assertEqual(left["pts"][-1], [0.0, 100.0])


if __name__ == "__main__":
    unittest.main()
