import unittest

from shapely.geometry import Point

from tin_tiles import held_ground


class TinLandings(unittest.TestCase):
    def test_internal_bridge_landing_holds_all_lanes_at_its_new_position(self):
        tile = dict(drive=[dict(u="a", v="b", pts=[[0, 0], [40, 0]], width=12, levels=[[0, 1], [11, 0]])])
        result = held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        landing = result["landings"]
        self.assertTrue(landing.contains(Point(14, 4)), "the outside lane meets the deck too")
        self.assertTrue(landing.contains(Point(14, -4)))
        self.assertFalse(landing.contains(Point(19, 0)), "the held approach ends after its landing")
        self.assertFalse(landing.contains(Point(2, 0)), "the old endpoint is no longer the landing")

    def test_internal_tunnel_transition_is_not_a_bridge_landing(self):
        tile = dict(drive=[dict(u="a", v="b", pts=[[0, 0], [40, 0]], width=12, levels=[[0, -1], [11, 0]])])
        result = held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertIsNone(result["landings"])

    def test_street_over_a_cutting_is_not_held_at_its_deck_ends(self):
        tile = dict(drive=[dict(u="a", v="b", pts=[[0, 0], [40, 0]], width=12, levels=[[0, 0], [6, 1], [30, 0]], overCutting=True)])
        result = held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertIsNone(result["landings"])
