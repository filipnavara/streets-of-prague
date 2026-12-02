"""Crash barriers stand along motorway and expressway edges, open where roads meet."""

import unittest

from shapely.geometry import LineString

import barriers

ROAD = LineString([(0, 0), (200, 0)])
SIDES = [(4.0, 4.0)]


def surface(line, half):
    return line.buffer(half, cap_style="flat")


class GuardRailTests(unittest.TestCase):
    def rails(self, hw="motorway", skip=False, extra=(), mapped=()):
        return barriers.guard_rails([ROAD], [hw], SIDES, [skip], [surface(ROAD, 4.0), *extra], list(mapped))

    def test_both_edges_of_a_motorway(self):
        left, right = sorted(self.rails(), key=lambda ln: -ln.coords[0][1])
        self.assertAlmostEqual(left.coords[0][1], 4.0 + barriers.OFFSET)
        self.assertAlmostEqual(right.coords[0][1], -4.0 - barriers.OFFSET)
        self.assertAlmostEqual(left.length, 200)

    def test_only_big_roads_on_the_ground(self):
        self.assertEqual(self.rails(hw="primary"), [])
        self.assertEqual(self.rails(hw="motorway_link"), [])
        self.assertEqual(self.rails(skip=True), [])

    def test_open_where_a_slip_road_joins(self):
        slip = surface(LineString([(100, 0), (100, -40)]), 3.0)
        got = self.rails(extra=[slip])
        south = [ln for ln in got if ln.coords[0][1] < 0]
        self.assertEqual(len(south), 2)
        for ln in south:
            self.assertGreater(ln.distance(slip), 0.25)
        self.assertEqual(len([ln for ln in got if ln.coords[0][1] > 0]), 1)

    def test_no_barrier_between_carriageways_that_touch(self):
        other = surface(LineString([(0, 8), (200, 8)]), 4.0)
        self.assertEqual([ln for ln in self.rails(extra=[other]) if ln.coords[0][1] > 0], [])

    def test_a_mapped_barrier_stands_for_the_edge_beside_it(self):
        mapped = LineString([(0, 4.8), (200, 4.8)])
        got = self.rails(mapped=[mapped])
        self.assertIn(mapped, got)
        self.assertEqual(len([ln for ln in got if ln.coords[0][1] > 0]), 1)
        self.assertEqual(len([ln for ln in got if ln.coords[0][1] < 0]), 1)


    def test_a_mapped_barrier_along_a_bridge_is_on_its_deck(self):
        # Untagged in the map, but beside the bridge's carriageway: it would stand
        # across the street under the bridge.
        along = LineString([(0, 4.8), (200, 4.8)])
        self.assertEqual(self.rails(skip=True, mapped=[along]), [])

    def test_a_barrier_on_the_road_under_a_bridge_stays(self):
        under = LineString([(100, -40), (100, 40)])
        self.assertEqual(self.rails(skip=True, mapped=[under]), [under])

    def test_a_mapped_barrier_keeps_its_stretch_off_the_bridge(self):
        # Along the bridge's last 50 m and on along the embankment past its end.
        bridge = LineString([(0, 0), (100, 0)])
        rail = LineString([(50, 4.8), (200, 4.8)])
        got = barriers.guard_rails([bridge], ["primary"], SIDES, [True], [surface(bridge, 4.0)], [rail])
        self.assertEqual(len(got), 1)
        self.assertAlmostEqual(got[0].coords[-1][0], 200)
        # Clear of the deck's end by what counts as beside it.
        self.assertGreater(got[0].coords[0][0], 100)
        self.assertLess(got[0].coords[0][0], 100 + 4.0 + barriers.BESIDE_DECK + barriers.PIECE)


if __name__ == "__main__":
    unittest.main()
