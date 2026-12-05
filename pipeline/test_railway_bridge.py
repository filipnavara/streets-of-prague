"""A railway viaduct's deck is at its track's height, from the embankments at its ends
(structures.track_ends): the Semmering's lower viaduct in Hlubočepy took its height from
a footbridge over the stream under it and lay at the valley's floor, 22 m under the track."""
import unittest

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, box

import structures


def footbridge(h):
    length = 20.0
    return {"id": 7, "kind": "bridge", "layer": 1, "mapped_layer": 1, "hw": "footway", "w": 3.0,
            "pts": [(70.0, -10.0), (70.0, 10.0)], "nodes": [70, 71], "grade": [False, False]}, \
        (np.array([0.0, length]), np.array([h, h], float))


def valley(xs, ys):
    """Embankments 225 m at both ends, the valley floor at 203 m between x 20 and 140."""
    xs = np.asarray(xs, float)
    return np.where((xs > 20) & (xs < 140), 203.0, 225.0)


class RailwayBridgeTests(unittest.TestCase):
    def setUp(self):
        self.outline = box(10, -5, 150, 5)
        # The track in two pieces, as at a junction half way along (lines join up only between junctions).
        self.tracks = [LineString([(-40, 0), (80, 0)]), LineString([(80, 0), (200, 0)]), LineString([(80, 0), (120, 40)])]
        self.pair = (self.tracks, STRtree(self.tracks))

    def test_track_ends_read_the_embankments_past_the_outline(self):
        axis, c = structures._long_axis(self.outline)
        ends = structures.track_ends(self.outline, axis, c, valley, self.pair)
        self.assertIsNotNone(ends)
        self.assertEqual(list(ends[1]), [225.0, 225.0])

    def test_a_footbridge_under_the_viaduct_is_not_its_deck(self):
        way, profile = footbridge(203.5)
        out, groups = structures.pieces([way], [profile], [self.outline], valley, {}, None, tracks=self.pair)
        outline = out[-1]
        self.assertAlmostEqual(outline.height(np.array([70.0]), np.array([0.0]))[0], 225.0, delta=0.01)
        self.assertNotIn(out[0], next(g for g in groups if outline in g))

    def test_without_a_track_the_way_on_it_still_gives_the_height(self):
        way, profile = footbridge(203.5)
        out, _ = structures.pieces([way], [profile], [self.outline], valley, {}, None)
        self.assertAlmostEqual(out[-1].height(np.array([70.0]), np.array([0.0]))[0], 203.5, delta=0.01)

    def test_a_track_crossing_the_outline_is_not_along_it(self):
        crossing = [LineString([(70, -40), (70, 40)])]
        axis, c = structures._long_axis(self.outline)
        self.assertIsNone(structures.track_ends(self.outline, axis, c, valley, (crossing, STRtree(crossing))))

    def test_a_footway_along_the_whole_deck_is_on_it_at_the_track_s_height(self):
        # (Branický most: the footway's own profile has its ends' height, over the river.)
        way = {"id": 8, "kind": "bridge", "layer": 2, "mapped_layer": 2, "hw": "footway", "w": 2.0,
               "pts": [(0.0, 3.0), (160.0, 3.0)], "nodes": [80, 81], "grade": [False, False]}
        profile = (np.array([0.0, 160.0]), np.array([205.0, 205.0]))
        out, groups = structures.pieces([way], [profile], [self.outline], valley, {}, None, tracks=self.pair)
        outline = out[-1]
        self.assertAlmostEqual(outline.height(np.array([70.0]), np.array([0.0]))[0], 225.0, delta=0.01)
        self.assertIn(out[0], next(g for g in groups if outline in g))

    def test_the_viaduct_keeps_its_track(self):
        way, profile = footbridge(203.5)
        out, _ = structures.pieces([way], [profile], [self.outline], valley, {}, None, tracks=self.pair)
        self.assertGreater(sum(line.length for line in out[-1].tracks), 0.9 * 140)
        self.assertEqual(out[0].tracks, [])


class RailsOnTheirViaductTests(unittest.TestCase):
    """The rails on a railway bridge are on its level, though a footbridge runs along
    under it (in the Semmering's valley a stretch of track was laid on the footbridge)."""

    def levels(self, tracks):
        ring = lambda b: [[list(b.exterior.coords)]]  # noqa: E731
        tiles = {"0_0": [{"kind": "bridge", "level": 1, "polys": ring(box(60, -2, 80, 2))},
                         {"kind": "bridge", "level": 2, "polys": ring(box(10, -5, 150, 5))}]}
        ways = [{"kind": "bridge", "level": 1, "pts": [[60.0, 0.5], [80.0, 0.5]]}]
        return structures.OnLevels(ways, tiles, tracks)

    def rail_levels(self, on):
        out = on.rails("0_0", [{"kind": "rail", "pts": [[0.0, 0.0], [160.0, 0.0]]}], kind="rail")
        return {lv for r in out for lv in [r["level"]]}

    def test_without_the_viaduct_s_track_the_footbridge_takes_it(self):
        self.assertIn(1, self.rail_levels(self.levels([])))

    def test_on_the_viaduct_s_own_track(self):
        on = self.levels([{"level": 2, "pts": [[10.0, 0.0], [150.0, 0.0]]}])
        self.assertEqual(self.rail_levels(on), {2})

    def test_not_where_another_railway_bridge_crosses_over(self):
        on = self.levels([{"level": 2, "pts": [[70.0, -5.0], [70.0, 5.0]]}])
        self.assertIn(1, self.rail_levels(on))

    def test_a_railway_crossing_under_at_an_angle_is_not_on_it(self):
        tiles = {"0_0": [{"kind": "bridge", "level": 2, "polys": [[list(box(10, -5, 150, 5).exterior.coords)]]}]}
        on = structures.OnLevels([], tiles, [{"level": 2, "pts": [[10.0, 0.0], [150.0, 0.0]]}])
        under = on.rails("0_0", [{"kind": "rail", "pts": [[60.0, -20.0], [100.0, 20.0]]}], kind="rail")
        self.assertEqual(under, [])
        along = on.rails("0_0", [{"kind": "rail", "pts": [[0.0, 0.0], [160.0, 0.0]]}], kind="rail")
        self.assertEqual({r["level"] for r in along}, {2})


class BranchTests(unittest.TestCase):
    def test_a_branch_leaving_through_the_side_is_not_an_end(self):
        # (Vysočany: branches leave the bridge's side over the valley, 206 m, and outvoted
        # the main tracks' embankment at its end, 213.6 m.)
        outline = box(0, -5, 100, 5)
        main = [LineString([(-40, 0), (140, 0)]), LineString([(-40, 2), (140, 2)])]
        branches = [LineString([(30, 1), (40, 5), (60, 30)]), LineString([(35, -1), (45, -5), (60, -30)]),
                    LineString([(40, 0), (50, 5), (70, 30)])]
        tracks = main + branches

        def ground(xs, ys):
            xs, ys = np.asarray(xs, float), np.asarray(ys, float)
            return np.where(xs < 0, 213.6, np.where(xs > 100, 207.0, 206.0))
        axis, c = structures._long_axis(outline)
        ends = structures.track_ends(outline, axis, c, ground, (tracks, STRtree(tracks)))
        self.assertEqual(sorted(np.round(ends[1], 1)), [207.0, 213.6])


class RaisedOutlineTests(unittest.TestCase):
    def test_a_bridge_over_another_keeps_its_own_outline(self):
        # (Michle: the main line's bridge, layer 2, over Záběhlická's, layer 1.)
        road = box(0, 0, 200, 20)
        rail = [[90, -20], [110, -20], [110, 40], [90, 40], [90, -20]]
        out = structures.layered_outlines([road, box(90, -20, 110, 40)], [{"id": 1, "layer": 2, "pts": rail}, {"id": 1, "layer": 2, "pts": rail}])
        self.assertEqual(len(out), 3)  # (the road's deck either side, the railway's)
        self.assertTrue(any(abs(o.area - 1200) < 20 for o in out))
        self.assertAlmostEqual(sum(o.area for o in out), 200 * 20 + 20 * 40, delta=30)

    def test_without_raised_outlines_they_join_up(self):
        out = structures.layered_outlines([box(0, 0, 10, 10), box(10, 0, 20, 10)], [])
        self.assertEqual(len(out), 1)


if __name__ == "__main__":
    unittest.main()
