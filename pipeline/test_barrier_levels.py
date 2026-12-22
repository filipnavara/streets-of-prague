"""A crash barrier along a bridge's deck stands on the deck's level."""

import unittest

from shapely.geometry import LineString

import barrier_levels


class BarrierLevelTests(unittest.TestCase):
    """A mapped barrier along a bridge's deck is on the deck's level (Liberecká's central
    reservation over Davídkova, mapped as one way on the ground)."""

    # Two carriageways on a bridge from x = 40 to 80 (level 1), on the ground either side,
    # and a street crossing under the bridge at x = 60.
    EDGES = [
        {"pts": [[0, 6], [40, 6]], "width": 8},
        {"pts": [[40, 6], [80, 6]], "width": 8, "bridge": True, "level": 1},
        {"pts": [[80, 6], [120, 6]], "width": 8},
        {"pts": [[0, -6], [40, -6]], "width": 8},
        {"pts": [[40, -6], [80, -6]], "width": 8, "bridge": True, "level": 1},
        {"pts": [[80, -6], [120, -6]], "width": 8},
        {"pts": [[60, -40], [60, 40]], "width": 10},
    ]

    def levels(self, fences):
        return [(f.get("level"), round(LineString(f["pts"]).length)) for f in barrier_levels.on_levels(fences, self.EDGES)]

    def test_a_barrier_along_the_deck_is_on_it_and_on_the_ground_past_its_ends(self):
        # (the reservation between the carriageways, 6 m from each one's middle)
        got = self.levels([{"kind": "guard_rail", "pts": [[0, 0], [120, 0]]}])
        self.assertEqual(got, [(None, 40), (1, 40), (None, 40)])

    def test_a_barrier_along_the_street_under_the_bridge_stays_on_the_ground(self):
        self.assertEqual(self.levels([{"kind": "guard_rail", "pts": [[54, -30], [54, 30]]}]), [(None, 60)])

    def test_surveyed_level_applies_to_a_whole_untagged_edge(self):
        # A deck spanning a complete edge has a single level. Its median
        # barrier continues over the lower road, whose barrier stays below.
        roads = [dict(e, bridge=False) for e in self.EDGES]
        rails = [{"kind": "guard_rail", "pts": [[0, 0], [120, 0]]},
                 {"kind": "guard_rail", "pts": [[54, -30], [54, 30]]}]
        result = barrier_levels.on_levels(rails, roads)
        self.assertEqual([(r.get("level"), round(LineString(r["pts"]).length)) for r in result],
                         [(None, 40), (1, 40), (None, 40), (None, 60)])

    def test_a_barrier_away_from_the_deck_and_other_fences_are_left_alone(self):
        fence = {"kind": "fence", "pts": [[40, 0], [80, 0]]}
        far = {"kind": "guard_rail", "pts": [[40, 30], [80, 30]]}
        self.assertEqual(barrier_levels.on_levels([fence, far], self.EDGES), [fence, far])

    def test_a_carriageway_that_changes_level_along_itself(self):
        edges = [{"pts": [[0, 6], [120, 6]], "width": 8, "bridge": True, "level": 1, "levels": [[0.0, 1], [60.0, 2]]}]
        got = [(f.get("level"), round(LineString(f["pts"]).length)) for f in barrier_levels.on_levels([{"kind": "guard_rail", "pts": [[0, 0], [120, 0]]}], edges)]
        self.assertEqual(got, [(1, 60), (2, 60)])

    def test_a_street_on_a_deck_the_map_does_not_have(self):
        # (structures.ipr_bridges: on the ground in the map, its deck stretch only in `levels`)
        edges = [{"pts": [[0, 6], [120, 6]], "width": 8, "bridge": False, "levels": [[0.0, 0], [40.0, 1], [80.0, 0]]}]
        got = [(f.get("level"), round(LineString(f["pts"]).length)) for f in barrier_levels.on_levels([{"kind": "guard_rail", "pts": [[0, 0], [120, 0]]}], edges)]
        self.assertEqual(got, [(None, 40), (1, 40), (None, 40)])
