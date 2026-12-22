"""Small crossings with both a bare-earth and a first-return scan."""
import unittest

import numpy as np
from shapely import LineString, box

import elevated
import osm_area
import structures


def ground(x, y):
    return np.full_like(x, 180., dtype=float)


def surface(x, y):
    return ground(x, y) + 7


class Crossings(unittest.TestCase):
    def test_gateway_only_at_the_surface(self):
        tags = dict(tunnel="yes", layer="-1")
        line = LineString([(0, 0), (4, 0)])
        self.assertTrue(osm_area.gate_candidate("footway", line, tags.get))
        self.assertFalse(osm_area.gate_candidate("service", line, tags.get))
        self.assertFalse(osm_area.gate_candidate("path", LineString([(0, 0), (20, 0)]), tags.get))
        tags["location"] = "underground"
        self.assertFalse(osm_area.gate_candidate("footway", line, tags.get))

    def test_parallel_streets_need_a_continuous_roof(self):
        ways = [dict(id=y, pts=[(0, y), (45, y)], grade=[True, True], w=4,
                     hw="footway" if not y else "secondary", kind="tunnel") for y in (0, 6, 12)]
        roofs, ids = elevated.covered_streets(ways, ground, surface, [])
        self.assertEqual(ids, {0, 6, 12})
        self.assertEqual(roofs[0][1], 187)
        self.assertFalse(elevated.covered_streets(ways, ground, ground, [])[0])
        self.assertFalse(elevated.covered_streets(ways, ground, surface, [box(2, 0, 8, 8)])[0])
        self.assertFalse(elevated.covered_streets(ways[1:], ground, surface, [])[0])

    def test_footbridge_between_stairs_needs_a_road_and_a_scan(self):
        ways = [dict(kind="bridge", hw="steps", nodes=[0, 1]),
                dict(kind="bridge", hw="steps", nodes=[2, 3]),
                dict(id=4, kind="bridge", hw="footway", nodes=[1, 2],
                     grade=[False, False], pts=[(0, 0), (20, 0)])]
        roads = [LineString([(10, -5), (10, 5)])]
        heights = elevated.foot_heights
        self.assertEqual(heights(ways, roads, {}, ground, surface), {4: 187})
        self.assertFalse(heights(ways[1:], roads, {}, ground, surface))
        self.assertFalse(heights(ways, [], {}, ground, surface))
        self.assertFalse(heights(ways, roads, {}, ground, ground))
        self.assertFalse(heights(ways, roads, {(10, 0): 189}, ground, surface))

    def test_two_parallel_tracks_share_a_grade_under_a_canopy(self):
        tracks = [LineString([(0, y), (100, y)]) for y in (0, 4)]
        pieces = []
        for x in (0, 70):
            p = structures.Piece("bridge", box(x, -2, x + 30, 6), ground)
            p.tracks = [line.intersection(p.shape) for line in tracks]
            pieces.append(p)

        def scan(x, y):
            return np.where((x > 30) & (x < 70), 200, 187 + .01 * x)

        spans = list(elevated.rail_spans(pieces, tracks, ground, scan, {}))
        self.assertEqual(len(spans), 2)
        for line, ends in spans:
            self.assertAlmostEqual(line.length, 40)
            np.testing.assert_allclose(ends, [187.3, 187.7], atol=.01)
        self.assertIsNone(elevated.rail_profile(pieces[0], ground, scan, {}))
        self.assertIsNone(elevated.rail_profile(pieces[0], ground, ground, {}))

    def test_portal_follows_open_lane_above_the_verge(self):
        def approach(x, y, **kwargs):
            return np.where(x > 2, 190., np.where(abs(y) < 2, 180.3, 180.))

        way = dict(id=1, nodes=[1, 2], grade=[True, False], kind="tunnel", hw="secondary",
                   pts=[(0., 0.), (40., 0.)], w=7, layer=-1)
        _, profiles = structures.solve([way], approach, {}, faces=[LineString([(2, -6), (2, 6)])])
        self.assertAlmostEqual(profiles[0][1][0], 180.3)
        _, profiles = structures.solve([way], approach, {})
        self.assertAlmostEqual(profiles[0][1][0], 180.)

    def test_bridge_descends_to_portal_across_short_link(self):
        def approach(x, y, **kwargs):
            return np.where(x > 3, 195., np.where(x < -40, 183., 180.))

        bridge = dict(id=1, nodes=[1, 2], grade=[True, True], kind="bridge", hw="trunk",
                      pts=[(-42., 0.), (-1., 0.)], w=7, layer=1)
        bore = dict(id=2, nodes=[3, 4], grade=[True, False], kind="tunnel", hw="trunk",
                    pts=[(0., 0.), (40., 0.)], w=7, layer=-1)
        decks = {(x, 0): np.array([185.]) for x in range(-42, 0)}
        _, (ramp, tunnel) = structures.solve([bridge, bore], approach, decks)
        self.assertAlmostEqual(ramp[1][-1], tunnel[1][0])
        self.assertTrue(np.all(np.diff(ramp[1]) < 0))
        bore["pts"] = [(0., 0.), (0., 40.)]
        self.assertFalse(list(structures.portal_approaches([bridge, bore])))

    def test_surveyed_deck_continues_into_hill_above_another_street(self):
        decks = {(x, 0): np.array([187. + .02 * x]) for x in range(-42, 0)}

        def raised(x, y):
            return surface(x, y) + .02 * x

        def profiles(cover, scan=raised, reverse=False):
            def approach(x, y, **kwargs):
                return np.where(x > cover, 198., 180.)

            bridge = dict(id=1, nodes=[1, 2], grade=[True, True], kind="bridge", hw="trunk",
                          pts=[(-42., 0.), (-1., 0.)], w=7, layer=1)
            bore = dict(id=2, nodes=[3, 4], grade=[True, False], kind="tunnel", hw="trunk",
                        pts=[(0., 0.), (40., 0.)], w=7, layer=-1)
            order = -1 if reverse else 1
            for way in (bridge, bore):
                for key in ("pts", "nodes", "grade"):
                    way[key] = way[key][::order]
            _, result = structures.solve([bridge, bore], approach, decks, surface=scan)
            return (z[::order] for _, z in result)

        for reverse in (False, True):
            for cover in (3, 6):  # First bore sample either under the hill or over the lower street.
                ramp, tunnel = profiles(cover, reverse=reverse)
                self.assertAlmostEqual(ramp[0], 186.16)
                self.assertAlmostEqual(ramp[-1], 186.98)
                self.assertAlmostEqual(tunnel[0], ramp[-1])
                self.assertLess(np.max(np.abs(np.diff(tunnel))), .2)

        # A nearby deck without a surface return, vegetation at the edge,
        # or a long uncovered stretch cannot lift the entrance.
        for cover, scan in [(3, None), (3, ground), (3, lambda x, y: np.where(y < 0, 193., raised(x, y))),
                            (20, raised)]:
            ramp, tunnel = profiles(cover, scan)
            self.assertAlmostEqual(ramp[-1], 180.)
            self.assertAlmostEqual(tunnel[0], 180.)

    def test_turnout_meets_one_height(self):
        pieces = []
        for x in (0, 70):
            p = structures.Piece("bridge", box(x, -2, x + 30, 6), ground)
            p.tracks = [LineString([(x, y), (x + 30, y)]) for y in (0, 4)]
            pieces.append(p)
        switch = (50, 2)
        tracks = [LineString([start, switch]) for start in ((0, 0), (0, 4), (100, 2))]
        spans = list(elevated.rail_spans(pieces, tracks, ground, surface, {}))
        self.assertEqual(len(spans), 3)
        for line, ends in spans:
            self.assertEqual(line.coords[-1], switch)
            self.assertAlmostEqual(ends[1], 187)

    def test_plaza_only_corrects_the_covered_service_lane(self):
        import ipr_terrain
        ways = [dict(id=y, pts=[(0, y), (45, y)], grade=[True, True], w=4,
                     hw=hw, kind="tunnel") for y, hw in [(0, "footway"), (6, "secondary"),
                                                         (12, "secondary"), (18, "service")]]
        def scan(x, y):
            return np.where((y >= 16) & (x > 5) & (x < 40), 183., 180.)

        [(shape, h, lanes)], _ = elevated.covered_streets(ways, scan, surface, [])
        p = structures.Piece("bridge", shape, surface)
        p.plaza_lanes = lanes
        grid = np.full((46, 46), 183.)
        found = {(0, 0): [(1, "bridge", np.full_like(grid, h), structures._rings_of(shape))]}
        ipr_terrain.under_decks({(0, 0): grid}, {}, {}, found, scan, 45, 45, 1, 0, 0, plazas=[p])
        self.assertEqual(grid[18, 20], 180)
        self.assertEqual(grid[30, 20], 183)

    def test_platform_canopy_has_an_open_underside(self):
        from rail_reach import RailReach
        rail = dict(kind="rail", pts=[(0, 10), (100, 10)])
        reach = RailReach([rail], {}, {}, ".", None)
        reach.ground = lambda x, y: 180.
        reach.level_height = lambda *args: 187.
        roof = dict(kind="roof", h=4., minh=0., noIpr=True, rings=[list(box(0, 12, 90, 16).exterior.coords)])
        across = dict(roof, rings=[list(box(1, 0, 5, 90).exterior.coords)])
        reach.platform_roofs("0_0", [roof, across], [dict(rail, level=1)])
        self.assertAlmostEqual(roof["minh"], 10.7)
        self.assertEqual(across["minh"], 0.)

    def test_gateway_must_cross_a_wall_and_leave_it_again(self):
        from unittest.mock import patch
        wall = box(14.3999, 50.099995, 14.4001, 50.100005)
        path = LineString([(14.4, 50.09998), (14.4, 50.10002)])
        short = LineString([(14.4, 50.09998), (14.4, 50.1)])
        street = dict(element="way", id=2, highway="footway", tunnel="yes", layer="-1")
        with patch.object(osm_area.dtm, "streets", return_value=box(0, 0, 0, 0)), \
                patch.object(osm_area.dtm, "raised", return_value=[]):
            for barrier, line, expected in (("city_wall", path, {2}), ("wall", short, set()), (None, path, set())):
                building = dict(element="way", id=1, building="yes", barrier=barrier)
                result = osm_area.extract("praha", bbox=(14.399, 50.099, 14.401, 50.101),
                                          features=([wall, line], [building, street]), ground=False)
                self.assertEqual(result["ground_ways"], expected)
                self.assertEqual(len(result["passages"]), len(expected))
