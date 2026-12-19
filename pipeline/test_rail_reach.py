"""The railway beyond a tile's edge, for the game's carried track (rail_reach.py)."""
import unittest

import numpy as np

from rail_reach import RailReach


def reach():
    meta = {"tile": 250.0, "box": [0.0, 0.0, 1000.0, 1000.0]}
    terrain = {"index": {"n": 3, "step": 10.0}, "tiles": {}}
    return RailReach([], meta, terrain, ".", None)


class LatticeTests(unittest.TestCase):
    """Heights read as the game reads them, a step in the ground on the side of the point."""

    def test_plain_ground_is_bilinear(self):
        hm = np.array([[0.0, 10.0, 0.0], [10.0, 20.0, 0.0], [0.0, 0.0, 0.0]])
        self.assertAlmostEqual(reach()._bilinear(hm, "0_0", 5.0, 5.0), 10.0)

    def test_across_a_cutting_s_wall_the_floor_stays_the_floor(self):
        hm = np.array([[0.0, 20.0, 20.0], [0.0, 20.0, 20.0], [0.0, 0.0, 0.0]])
        labels = np.array([[2, 0, 0], [2, 0, 0], [0, 0, 0]], dtype="u1")
        self.assertAlmostEqual(reach()._bilinear(hm, "0_0", 3.0, 5.0, labels), 0.0)
        self.assertAlmostEqual(reach()._bilinear(hm, "0_0", 7.0, 5.0, labels), 20.0)


class EmptyTests(unittest.TestCase):
    def test_no_railway_no_reach(self):
        self.assertEqual(reach().tile("0_0"), [])


class TunnelTests(unittest.TestCase):
    def test_the_open_track_along_a_tunnel_out_of_its_portal_is_on_its_floor(self):
        # Hlavní nádraží: the track beyond a tile's edge ran on to the portal over the hill on
        # the tunnel's mouth, 222 m, and the station's tracks were carried 12 m up to it.
        class Levels:
            tunnel_tracks = [{"level": -1, "pts": [[260.0, 125.0], [500.0, 125.0]]}]

            def rails(self, *args, **kwargs):
                return []
        meta = {"tile": 250.0, "box": [0.0, 0.0, 1000.0, 1000.0]}
        r = RailReach([{"kind": "rail", "pts": [[100.0, 125.0], [200.0, 125.0]]}, {"kind": "rail", "pts": [[200.0, 125.0], [300.0, 125.0]]}], meta,
                      {"index": {"n": 3, "step": 10.0}, "tiles": {}}, ".", Levels())
        r.ground = lambda x, y: 222.0 if x > 262 else 209.5
        r.level_height = lambda k, level, x, y: 209.4 if level == -1 else None
        (out,) = r.tile("0_0")
        self.assertTrue(out.get("deck"))
        self.assertEqual(out["pts"][-1][2], 209.4)
        self.assertLess(max(p[2] for p in out["pts"]), 210.0)


class CrossingTests(unittest.TestCase):
    def test_a_track_passing_under_a_flyover_at_a_shallow_angle_is_not_on_its_deck(self):
        import math
        from shapely.geometry import LineString
        r = reach()
        r._decks["0_0"] = [(1, LineString([(0.0, 100.0), (200.0, 100.0)]))]
        r.level_height = lambda k, level, x, y: 220.9
        a = math.radians(22)
        self.assertIsNone(r.deck(100.0, 100.0, (math.cos(a), math.sin(a))))  # (crossing it)
        self.assertEqual(r.deck(200.0, 100.0, (math.cos(a), math.sin(a))), 220.9)  # a turnout at the end
        self.assertEqual(r.deck(100.0, 100.0, (1.0, 0.0)), 220.9)  # (its own track)
        self.assertEqual(r.deck(199.5, 100.0, (1.0, 0.0)), 220.9)  # (at the stretch's end, still on it behind)


if __name__ == "__main__":
    unittest.main()
