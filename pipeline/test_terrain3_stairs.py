"""Stairs in the open (terrain3/stairs.py): a mapped flight joins what is at its two ends, and the land
gives way to it; what nothing says the height of is not drawn.

Run: python -m unittest test_terrain3_stairs"""
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np
import shapely
import shapely.affinity

import test_terrain3_build as T
from terrain3 import fill
from terrain3.oracle import Mesh

STREET = ("lane", {"highway": "service"}, [(0, 30), (100, 30)])
UP = {"highway": "steps", "incline": "up", "step_count": "38"}
BELOW, ABOVE = 200.0, 206.0


def wall_stairs(lidar=True, top=ABOVE, tags=UP, more=()):
    """A terrace over a wall at y = 60, and against the wall's foot a flight, from (30, 58.6) up to
    (42, 58.6), where a path goes through the wall onto the terrace. `lidar`: whether it has the flight."""
    def z(x, y):
        land = np.where(y > 60, ABOVE, BELOW)
        flight = (np.abs(y - 58.6) < 1.7) & (x >= 30) & (x <= 44) & (y <= 60)
        return np.where(flight, BELOW + (top - BELOW) * np.clip((x - 30) / 12, 0, 1), land) if lidar else land
    return T.town(z, [STREET, ("to", {"highway": "footway"}, [(30, 30), (30, 58.6)]), ("stairs", tags, [(30, 58.6), (42, 58.6)]),
                      ("on", {"highway": "footway"}, [(42, 58.6), (42, 85)]), *more],
                  [("road", 0, T.BOXED(0, 100, 26, 34))], [("wall", "1", 0, (0, 60, 100, 60, ABOVE))])


class Drawn(unittest.TestCase):
    """What the solved town has where the flight is."""

    @classmethod
    def setUpClass(cls):
        cls.r = T.solve_window(wall_stairs(), T.BOX, T.quiet)
        cls.mesh = Mesh(cls.r.mesh.t, cls.r.mesh.owner)

    def floor(self, x, y):
        return [h for h, k in self.mesh.heights(x + 0.013, y + 0.017) if not self.mesh.under[k]]

    def test_the_flight_climbs_from_the_street_to_the_terrace(self):
        for x in np.arange(30.5, 42, 0.5):
            self.assertAlmostEqual(self.floor(x, 58.6)[0], BELOW + (x - 30) / 2, delta=0.3, msg=x)

    def test_it_has_one_floor_all_the_way(self):
        for x in np.arange(30.5, 42, 0.5):
            self.assertEqual(len(self.floor(x, 58.6)), 1, x)

    def test_the_way_on_from_its_top_goes_through_the_wall(self):
        for y in np.arange(58.7, 66, 0.4):
            self.assertAlmostEqual(self.floor(42, y)[0], ABOVE, delta=0.35, msg=y)

    def test_it_is_as_wide_as_it_is_mapped_or_else_as_stairs_are(self):
        self.assertAlmostEqual(self.floor(36, 57.6)[0], 203, delta=0.3)
        self.assertAlmostEqual(self.floor(36, 57.2)[0], BELOW, delta=0.6)
        r = T.solve_window(wall_stairs(tags={**UP, "width": "3.6"}), T.BOX, T.quiet)
        mesh = Mesh(r.mesh.t, r.mesh.owner)
        self.assertAlmostEqual([h for h, k in mesh.heights(36.013, 57.017) if not mesh.under[k]][0], 203, delta=0.3)

    def test_nothing_is_drawn_over_the_street(self):
        self.assertAlmostEqual(self.floor(30, 33)[0], BELOW, delta=0.1)

    def test_the_land_away_from_it_stays(self):
        self.assertAlmostEqual(self.floor(36, 55)[0], BELOW, delta=0.1)
        self.assertAlmostEqual(self.floor(36, 63)[0], ABOVE, delta=0.1)

    def test_the_checker_finds_no_fault_on_it(self):
        faults = [p for p in T.judged(wall_stairs(), self.r, T.BOX)["problems"] if p.route == "OSM/stairs"]
        self.assertEqual(faults, [])


class Net(unittest.TestCase):
    """The heights the net gives, without a town."""

    def solved(self, ways, seen=lambda x, y: np.full(len(x), np.nan), spread=0.0, held=lambda x, y: np.full(len(x), np.nan), land=BELOW, ends=None, decks=None, surveyed=None):
        from terrain3 import stairs as S
        items = S.pieces([{"id": i, "tags": t, "pts": np.array(p, float)} for i, t, p in ways])
        wide = spread if callable(spread) else lambda x, y: np.full(len(x), spread)
        fn = [lambda p, f=f: f(*p.T) for f in (seen, wide, held)]
        ground = lambda p: land(*p.T) if callable(land) else np.full(len(p), land)
        S.solve(items, *fn, ground, ends, decks, surveyed and (lambda p: surveyed(*p.T)))
        return {q.id: q for q in items}, S.drawn(items, ground, fn[2])

    def test_a_flight_with_no_height_at_an_end_is_not_drawn(self):
        q, drawn = self.solved([("s", UP, [(0, 0), (12, 0)])], held=lambda x, y: np.where(x < 0.1, BELOW, np.nan))
        self.assertGreater(q["s"].sd[-1], 0.45)
        self.assertEqual(drawn, [])

    def test_the_limits_make_no_end_surer(self):
        # The count makes it steeper than stairs are, so the limit sets its height; nothing measured does.
        q, drawn = self.solved([("s", UP, [(0, 0), (9, 0)])], held=lambda x, y: np.where(x < 0.1, BELOW, np.nan))
        self.assertGreater(q["s"].sd[-1], 0.5)
        self.assertEqual(drawn, [])

    def test_an_end_out_of_the_window_is_as_sure_as_in_the_next_one(self):
        # No land is solved from 9 m on; LiDAR has a wall beside the flight, and even ground from 2 m past its top.
        for even, n in ((True, 1), (False, 0)):
            _, drawn = self.solved(self.ON, seen=lambda x, y: np.where(x > 14, 206.0, np.nan), spread=lambda x, y: np.where(even & (x > 14), 0.2, 4.0), held=lambda x, y: np.where(x < 0.1, BELOW, np.nan), land=lambda x, y: np.where(x < 9, BELOW, np.nan))
            self.assertEqual([v.id for v, *_ in drawn][:1], ["s"][:n])

    def test_known_ends_beat_the_count(self):
        # 20 steps would be 3.2 m; the two streets are 5 m apart.
        q, _ = self.solved([("s", {**UP, "step_count": "20"}, [(0, 0), (12, 0)])], held=lambda x, y: np.where(x < 0.1, 200.0, np.where(x > 11.9, 205.0, np.nan)))
        self.assertAlmostEqual(q["s"].z[0], 200, delta=0.05)
        self.assertAlmostEqual(q["s"].z[-1], 205, delta=0.05)

    def test_the_map_with_the_wrong_way_up_is_overruled(self):
        q, _ = self.solved([("s", {**UP, "incline": "down"}, [(0, 0), (12, 0)])], seen=lambda x, y: 200 + x / 2)
        self.assertAlmostEqual(q["s"].z[-1], 206, delta=0.3)

    def test_the_map_says_which_way_is_down(self):
        q, _ = self.solved([("s", {**UP, "incline": "down"}, [(0, 0), (12, 0)])], held=lambda x, y: np.where(x < 0.1, 206.0, np.nan))
        self.assertAlmostEqual(q["s"].z[-1], 206 - 38 * 0.16, delta=0.1)

    def test_a_few_readings_far_off_are_not_followed(self):
        # A tree's crown over two metres of it.
        q, _ = self.solved([("s", UP, [(0, 0), (12, 0)])], seen=lambda x, y: np.where(np.abs(x - 6) < 1.1, 209.0, 200 + x / 2))
        self.assertAlmostEqual(np.interp(6, q["s"].s, q["s"].z), 203, delta=0.3)

    def test_lidar_beside_a_wall_counts_for_less_than_even_lidar(self):
        # The middle reads the wall's top, spread 5 m; the ends are even.
        q, _ = self.solved([("s", UP, [(0, 0), (12, 0)])], seen=lambda x, y: np.where(np.abs(x - 6) < 3, 206.0, 200 + x / 2), spread=lambda x, y: np.where(np.abs(x - 6) < 3, 5.0, 0.5))
        self.assertAlmostEqual(np.interp(6, q["s"].s, q["s"].z), 203, delta=0.4)

    def test_no_steeper_than_stairs(self):
        q, _ = self.solved([("s", UP, [(0, 0), (6, 0)])], held=lambda x, y: np.where(x < 0.1, 200.0, np.nan), seen=lambda x, y: np.where(x > 5.9, 205.0, np.nan))
        s = q["s"]
        self.assertLess((np.diff(s.z) / np.diff(s.s)).max(), 0.7)

    def test_the_deck_it_ends_on_holds_it(self):
        q, _ = self.solved([("s", UP, [(0, 0), (12, 0)])], held=lambda x, y: np.where(x < 0.1, 200.0, np.nan), ends={(12.0, 0.0): 204.0})
        self.assertAlmostEqual(q["s"].z[-1], 204, delta=0.1)
        self.assertLess(q["s"].sd[-1], 0.1)

    def test_lidar_is_not_read_on_a_flight_up_to_a_bridge(self):
        # It stands clear of the ground: LiDAR has the ground under it. Without the bridge, LiDAR is of the flight.
        street, z = lambda x, y: np.where(x < 0.1, 200.0, np.nan), {}
        for decks in ({}, {(12.0, 0.0): 206.0}):
            q, _ = self.solved([("s", UP, [(0, 0), (12, 0)])], seen=lambda x, y: np.where(x < 9, 200.0, np.nan), held=street, ends={(12.0, 0.0): 206.0}, decks=decks)
            z[len(decks)] = np.interp(6, q["s"].s, q["s"].z)
        self.assertAlmostEqual(z[1], 203, delta=0.1)
        self.assertLess(z[0], 202.5)

    def test_lidar_of_the_stairs_themselves_is_read_up_to_a_bridge(self):
        # Steep at its top, but no lower than stairs can be there.
        q, _ = self.solved([("s", UP, [(0, 0), (12, 0)])], seen=lambda x, y: 200 + np.maximum(x - 3, 0) * 0.667, held=lambda x, y: np.where(x < 0.1, 200.0, np.nan), ends={(12.0, 0.0): 206.0}, decks={(12.0, 0.0): 206.0})
        self.assertLess(np.interp(5, q["s"].s, q["s"].z), 201.9)

    def test_the_survey_beats_lidar_on_a_path_but_not_on_a_flight(self):
        ways = [("s", UP, [(0, 0), (12, 0)]), ("p", {"highway": "footway"}, [(12, 0), (60, 0)])]
        q, _ = self.solved(ways, seen=lambda x, y: 200 + np.minimum(x, 12) / 2, surveyed=lambda x, y: np.where(x > 14, 205.2, 200 + np.minimum(x, 12) / 2 - 0.8), land=205.2)
        self.assertAlmostEqual(q["p"].z[-1], 205.2, delta=0.1)
        self.assertAlmostEqual(np.interp(6, q["s"].s, q["s"].z), 203, delta=0.15)

    ON = [("s", UP, [(0, 0), (12, 0)]), ("p", {"highway": "footway"}, [(12, 0), (60, 0)])]

    def test_a_path_the_land_has_right_stays_and_holds_the_flight(self):
        # Nothing but LiDAR beside a wall, 1.5 m out, says how high the flight's top is; the path's land is as high as LiDAR there.
        q, drawn = self.solved(self.ON, seen=lambda x, y: np.where(x < 11.9, 201.5 + x / 2, 206.0), spread=lambda x, y: np.where(x < 11.9, 5.0, 0.2), held=lambda x, y: np.where(x < 0.1, 200.0, np.nan), land=206.0)
        self.assertTrue(q["p"].kept.all())
        self.assertAlmostEqual(q["s"].z[-1], 206, delta=0.1)
        self.assertLess(q["s"].sd[-1], 0.1)
        self.assertEqual([v.id for v, *_ in drawn], ["s"])

    def test_not_for_a_survey_line_beside_it_that_is_off_the_land(self):
        # (A kerb 1 m lower: the land was solved from it too.)
        q, _ = self.solved(self.ON, seen=lambda x, y: 200 + np.minimum(x, 12) / 2, surveyed=lambda x, y: np.where(x > 12, 205.0, np.nan), land=206.0)
        self.assertTrue((np.abs(q["p"].z - 206) < 0.05).all())

    def test_a_path_on_land_that_nothing_bears_out_goes_with_the_flight(self):
        q, drawn = self.solved(self.ON, seen=lambda x, y: 200 + np.minimum(x, 12) / 2, land=lambda x, y: np.where(x < 20, 203.0, 206.0))
        self.assertTrue((np.abs(q["p"].z - 206) < 0.15).all())
        self.assertEqual([v.id for v, *_ in drawn], ["s", "p"])
        self.assertAlmostEqual(q["p"].s[drawn[1][2]], 8, delta=0.6)

    def test_land_with_a_wall_in_it_at_the_flights_end_is_not_what_the_path_is_at(self):
        # The path's last metre lies past the edge, on the low side; both sides are within reach of what is read.
        q, _ = self.solved(self.ON, seen=lambda x, y: 200 + np.minimum(x, 12) / 2, surveyed=lambda x, y: np.where((x > 11.9) & (x < 12.8), 204.0, np.nan), land=lambda x, y: np.where(x < 12.8, 204.2, 206.0))
        self.assertTrue(q["p"].kept[-1])
        self.assertFalse(q["p"].kept[0])

    def test_a_path_over_a_wall_away_from_the_flight_stays_as_the_land_has_it(self):
        q, drawn = self.solved(self.ON, seen=lambda x, y: np.where(x < 17, 200 + np.minimum(x, 12) / 2, np.where(x < 19, 208.0, 210.0)), land=lambda x, y: np.where(x < 18, 206.0, 210.0))
        self.assertTrue(q["p"].kept.all())
        self.assertEqual([v.id for v, *_ in drawn], ["s"])

    def test_where_nothing_is_read_the_land_stays_but_not_beside_land_that_is_wrong(self):
        none = lambda x, y: np.full(len(x), np.nan)
        q, _ = self.solved(self.ON, seen=lambda x, y: np.where(x < 12.1, 200 + x / 2, np.nan), land=206.0)
        self.assertTrue(q["p"].kept[1:].all())
        q, _ = self.solved(self.ON, seen=lambda x, y: np.where(x < 14, 200 + np.minimum(x, 12) / 2, np.nan), land=202.0)
        self.assertFalse(q["p"].kept[:-1].any())
        q, _ = self.solved(self.ON, seen=none, held=lambda x, y: np.where(x < 0.1, 200.0, np.nan), ends={(12.0, 0.0): 206.0}, land=202.0)
        self.assertFalse(q["p"].kept[:-1].any())
        self.assertAlmostEqual(q["p"].z[0], 206, delta=0.2)

    def test_a_ladder_is_no_evidence_and_not_drawn(self):
        # 1.6 m of steps between the foot and the top of a 9 m wall; what joins it at the foot stays there.
        foot = {"highway": "footway"}
        ways = [("s", {"highway": "steps"}, [(0, 0), (3, 0)]), ("p", foot, [(3, 0), (7, 0)]), ("up", {"highway": "steps"}, [(7, 0), (8.6, 0)]), ("top", foot, [(8.6, 0), (30, 0)])]
        q, drawn = self.solved(ways, seen=lambda x, y: np.where(x < 7.1, 200 + np.minimum(x, 3) / 2, np.where(x > 8.5, 210.5, np.nan)), land=lambda x, y: np.where(x > 8.5, 210.5, 200.0))
        self.assertAlmostEqual(q["s"].z[-1], 201.5, delta=0.2)
        self.assertLess(q["p"].z.max(), 201.7)
        self.assertEqual([v.id for v, *_ in drawn], ["s", "p"])

    def test_a_flight_with_a_wall_in_it_is_not_drawn(self):
        q, drawn = self.solved([("s", UP, [(0, 0), (12, 0)])], held=lambda x, y: np.where(x < 6.1, 200.0, 206.0))
        self.assertEqual(drawn, [])

    def test_a_flight_between_two_known_ends_is_as_steep_as_they_say(self):
        # 4 m of steps up 3.4 m: the ends stay where they are, and no end of it is a wall.
        q, _ = self.solved([("s", {"highway": "steps"}, [(0, 0), (4, 0)])], held=lambda x, y: np.where(x < 0.1, 200.0, np.where(x > 3.9, 203.4, np.nan)))
        self.assertAlmostEqual(q["s"].z[0], 200, delta=0.1)
        self.assertAlmostEqual(q["s"].z[-1], 203.4, delta=0.1)
        self.assertLess(np.diff(q["s"].z).max(), 0.6)

    def test_paths_are_of_the_net_for_twelve_metres_on_foot_from_way_to_way(self):
        from terrain3 import stairs as S
        foot = {"highway": "footway"}
        ways = [("s", UP, [(0, 0), (12, 0)]), ("a", foot, [(12, 0), (17, 0)]), ("b", foot, [(17, 0), (17, 40)]), ("far", foot, [(17, 40), (60, 40)])]
        q = {p.id: p for p in S.pieces([{"id": i, "tags": t, "pts": np.array(p, float)} for i, t, p in ways])}
        self.assertEqual(sorted(q), ["a", "b", "s"])
        self.assertAlmostEqual(q["a"].line.length + q["b"].line.length, 12)
        self.assertEqual((q["a"].on, q["b"].on), ((False, False), (False, True)))

    def test_a_flight_the_land_has_already_is_left_to_it(self):
        _, drawn = self.solved([("s", {**UP, "step_count": "3"}, [(0, 0), (12, 0)])], seen=lambda x, y: np.full(len(x), BELOW))
        self.assertEqual(drawn, [])

    def test_the_path_it_joins_goes_with_it_until_the_land_has_its_height(self):
        ways = [("s", UP, [(0, 0), (12, 0)]), ("p", {"highway": "footway"}, [(12, 0), (60, 0)])]
        _, drawn = self.solved(ways, seen=lambda x, y: np.where(x < 16, 200 + np.minimum(x, 12) / 2, BELOW + np.clip(6 - (x - 16) * 1.5, 0, 6)), land=BELOW)
        part = [(q.s[a], q.s[b]) for q, a, b in drawn if q.id == "p"]
        self.assertEqual(len(part), 1)
        self.assertEqual(part[0][0], 0.0)
        self.assertLessEqual(part[0][1], 12.0)

    def test_a_path_over_the_edge_of_a_wall_leaves_the_foot_as_it_is(self):
        # Mapped past the edge: even LiDAR 6 m down from 4 m on.
        ways = [("s", UP, [(0, 0), (12, 0)]), ("p", {"highway": "footway"}, [(12, 0), (60, 0)])]
        _, drawn = self.solved(ways, seen=lambda x, y: np.where(x < 16, 200 + np.minimum(x, 12) / 2, BELOW), land=BELOW)
        self.assertLessEqual(max([q.s[b] for q, a, b in drawn if q.id == "p"], default=0), 4.5)

    def test_what_is_not_in_the_open_is_not_of_the_net(self):
        from terrain3.stairs import open_
        self.assertTrue(open_(UP))
        for t in ({"level": "-1;0"}, {"tunnel": "yes"}, {"covered": "yes"}, {"bridge": "yes"}, {"indoor": "yes"}, {"conveying": "yes"}, {"location": "underground"}, {"area": "yes"}):
            self.assertFalse(open_({**UP, **t}), t)

    def test_a_count_that_cannot_be_is_not_believed(self):
        from terrain3.stairs import climb
        self.assertAlmostEqual(climb(UP, 12)[0], 38 * 0.16)
        self.assertLess(climb({**UP, "step_count": "200"}, 12)[0], 12)
        self.assertAlmostEqual(climb({"highway": "steps"}, 12)[0], 0)


class Read(unittest.TestCase):
    """What a flight's heights are read from."""

    def lidar(self, z):
        return mock.patch.object(fill.C, "Lidar", lambda *a, hide=None: SimpleNamespace(at=lambda xy, *a: np.zeros(len(xy)) if a else z(xy[:, 0]), range=0))

    def heights(self, kind="road", top=206.0, dark=shapely.Polygon(), under=shapely.Polygon(), z=lambda x: 200 + (x - 1) / 2, platform=-1, walks=()):
        """Of a flight from x = 1 to 13 that ends on a surface at `top`, with LiDAR `z`."""
        bed, way = shapely.box(12.5, -2, 14, 2), {"id": "OSM/s", "tags": UP, "pts": np.array([[1.0, 0, 0], [13, 0, 0]])}
        w = SimpleNamespace(unseen=dark, dark=under, ground=[(SimpleNamespace(kind=kind), bed)], decks=[], aloft=shapely.Polygon(), window=shapely.box(0, -2, 14, 2), data={"ways": [way], "lines": [], "lidar": None},
                            r=SimpleNamespace(walks=walks, platforms=[], ledger={}))
        with self.lidar(z), mock.patch.object(fill, "floor_at", lambda w, xy: np.where(xy[:, 0] > 12.4, top, 199.0)), mock.patch.object(fill, "on_platform", lambda w, xy: np.where(xy[:, 0] > 12.4, platform, -1)):
            ((shape, _, s, z, _),), _ = fill.mapped_flights(w, (), shapely.LineString())
        self.assertLess(shape.intersection(bed).area, 0.01)
        return s, z

    def test_a_street_holds_it_and_a_railway_does_not(self):
        self.assertAlmostEqual(self.heights("road", 207.0)[1][-1], 207, delta=0.1)
        self.assertAlmostEqual(self.heights("rail", 207.0)[1][-1], 206, delta=0.3)

    def test_a_platform_holds_it(self):
        self.assertAlmostEqual(self.heights("rail", 207.0, platform=0)[1][-1], 207, delta=0.1)

    def test_what_lidar_has_of_a_street_is_not_read(self):
        # (A bus on it.)
        self.assertAlmostEqual(self.heights("road", 206.0, z=lambda x: np.where(x > 12.4, 209.0, 200 + (x - 1) / 2))[1][-1], 206, delta=0.05)

    def test_nor_what_it_has_of_a_railway(self):
        # (A train on it.)
        self.assertAlmostEqual(self.heights("rail", 206.0, z=lambda x: np.where(x > 12.4, 209.0, 200 + (x - 1) / 2))[1][-1], 206, delta=0.3)

    def test_a_streets_lane_is_left_to_the_land_where_that_is_as_high(self):
        lane = shapely.box(-1, -9, 2, 9)
        for low, free in ((0.0, True), (1.0, False)):
            q = [{"id": "s", "tags": UP, "pts": np.array([[0, 0, 0], [12, 0, 0]], float)}]
            w = SimpleNamespace(unseen=shapely.Polygon(), dark=shapely.Polygon(), ground=[], decks=[], aloft=shapely.Polygon(), window=shapely.box(-20, -20, 40, 20), data={"ways": q, "lines": [], "lidar": {"x0": -30, "y0": -30, "z": np.fromfunction(lambda y, x: 200 + np.clip(x - 30, 0, 12) / 2, (61, 91))}}, r=SimpleNamespace(walks=[], platforms=[], ledger={}))
            with mock.patch.object(fill, "floor_at", lambda w, xy: np.where(xy[:, 0] < 4, 200 + np.clip(xy[:, 0], 0, 12) / 2 - low, 207.0)), mock.patch.object(fill, "on_platform", lambda w, xy: np.full(len(xy), -1)):
                ((shape, *_),), _ = fill.mapped_flights(w, (), shapely.LineString(), lane)
            self.assertEqual(shape.intersection(lane).area < 0.01, free)

    def test_the_subway_it_leads_to_holds_it(self):
        walk = SimpleNamespace(steps=True, line=shapely.LineString([(1, 0), (-6, 0)]), z=[198.0, 198.0])
        self.assertAlmostEqual(self.heights(walks=[walk])[1][0], 198, delta=0.4)

    def test_a_path_takes_the_kerb_beside_it_but_not_one_past_a_wall(self):
        for wall, far in ((1.0, 205.4), (0.5, 206.0)):  # (the kerb's own line, or one before it)
            way, on = {"id": "OSM/s", "tags": UP, "pts": np.array([[1.0, 0, 0], [13, 0, 0]])}, {"id": "OSM/p", "tags": {"highway": "footway"}, "pts": np.array([[13.0, 0, 0], [40, 0, 0]])}
            kerb = {"sort": "2", "id": "edge/k", "kind": "transport edge", "level": 0, "pts": T.line(13, 1, 40, 1, 205.4, step=1.0)}
            w = SimpleNamespace(unseen=shapely.Polygon(), dark=shapely.Polygon(), ground=[], decks=[], aloft=shapely.Polygon(), window=shapely.box(0, -3, 40, 3), data={"ways": [way, on], "lines": [kerb], "lidar": None},
                                r=SimpleNamespace(walks=[], platforms=[], ledger={}))
            with self.lidar(lambda x: 200 + np.clip(x - 1, 0, 12) / 2), mock.patch.object(fill, "floor_at", lambda w, xy: np.full(len(xy), far - 0.5)), mock.patch.object(fill, "on_platform", lambda w, xy: np.full(len(xy), -1)):
                parts, _ = fill.mapped_flights(w, (), shapely.LineString([(12, wall), (40, wall)]))
            z = [np.interp(8, s, z) for _, l, s, z, _ in parts if l.coords[0][0] > 12]
            self.assertEqual(len(z), 1)
            self.assertAlmostEqual(z[0], far, delta=0.15, msg=wall)

    def test_lidar_is_not_read_under_a_roof(self):
        # A roof 5 m up over all but its foot: LiDAR has the roof.
        s, z = self.heights(dark=shapely.box(4, -2, 14, 2), z=lambda x: np.where(x > 4, 211.0, 200 + (x - 1) / 2))
        self.assertAlmostEqual(np.interp(6, s, z), 203, delta=0.4)
        self.assertAlmostEqual(z[-1], 206, delta=0.1)
        s, z = self.heights(under=shapely.box(4, -2, 14, 2), z=lambda x: np.where(x > 4, 211.0, 200 + (x - 1) / 2))
        self.assertAlmostEqual(np.interp(6, s, z), 203, delta=0.4)

    def test_what_lidar_has_under_a_deck_or_a_roof_is_hidden_from_what_is_beside_it(self):
        deck, roof, seen = shapely.box(0, 5, 14, 9), shapely.box(0, -9, 14, -5), []
        w = SimpleNamespace(unseen=roof, dark=shapely.Polygon(), ground=[], decks=[(SimpleNamespace(at=lambda p: np.full(len(p), 207.0)), deck)], aloft=shapely.Polygon(), window=shapely.box(0, -2, 14, 2),
                            data={"ways": [], "lines": [], "lidar": None}, r=SimpleNamespace(walks=[], platforms=[], ledger={}))
        with mock.patch.object(fill.C, "Lidar", lambda *a, hide=None: seen.append(hide)):
            fill.mapped_flights(w, (), shapely.LineString())
        self.assertTrue(seen[0].covers(deck) and seen[0].covers(roof))
        with mock.patch.object(fill.C, "Lidar", lambda *a, hide=None: None), mock.patch.object(fill, "grounds", lambda d, over: seen.append(over) or np.empty((0, 3))):
            fill.mapped_flights(w, (), shapely.LineString())
        self.assertEqual(seen[1], [deck])


class Border(unittest.TestCase):
    def test_a_flight_across_the_border_is_drawn_from_both_sides(self):
        """A flight up a wall's side from (0, 0) to (12, 0), and a path on from there along a drop: with the border at x = 8, each of the two
        windows has it, of the same height there."""
        y, x = np.mgrid[-25:26, -10:51]
        lidar = {"x0": -10, "y0": -25, "z": np.where((y >= 0) & (x > 0), 206.0, 200.0)}
        wall = {"sort": "1", "id": "wall/w", "kind": "wall", "level": 0, "pts": np.array([[0, 0.5, 206.0], [11.5, 0.5, 206], [11.5, -20, 206]])}
        foot = {"highway": "footway"}
        ways = [{"id": i, "tags": t, "pts": np.array([[*a, 0], [*b, 0]], float)} for i, t, a, b in (("to", foot, (-10, 0), (0, 0)), ("s", UP, (0, 0), (12, 0)), ("on", foot, (12, 0), (40, 0)))]
        z = []
        for window in (shapely.box(-8, -20, 8, 20), shapely.box(8, -20, 40, 20)):
            w = SimpleNamespace(unseen=shapely.Polygon(), dark=shapely.Polygon(), ground=[], decks=[], aloft=shapely.Polygon(), window=window, data={"ways": ways, "lines": [wall], "lidar": lidar}, r=SimpleNamespace(walks=[], platforms=[], ledger={}))
            floor = lambda w, xy: np.where(shapely.intersects_xy(w.window, *xy.T), np.where(xy[:, 0] < 11.5, 200.0, 206.0), np.nan)
            with mock.patch.object(fill, "floor_at", floor), mock.patch.object(fill, "on_platform", lambda w, xy: np.full(len(xy), -1)):
                parts = [p for p in fill.mapped_flights(w, (), shapely.LineString())[0] if p[1].bounds[0] < 1 < 11 < p[1].bounds[2]]
            self.assertEqual(len(parts), 1, window.bounds)
            z.append(np.interp(8, parts[0][2], parts[0][3]))
        self.assertAlmostEqual(z[0], z[1], delta=0.1)


class Joined(unittest.TestCase):
    def test_steps_over_a_wall_past_a_flights_end_start_from_it(self):
        """A flight ends at (10, 0), 2 m down, and 2 m on a wall crosses the path: up from there, from the flight's end
        (not from the land under it). And a flight that is solved gets no steps of this kind."""
        line = shapely.LineString([(0, 0), (10, 0)])
        flight = (line.buffer(1.2, cap_style="flat"), line, np.array([0.0, 10]), np.array([206.0, 202]), (False, False))
        wall, none = shapely.LineString([(12, -9), (12, 9)]), shapely.Polygon()
        w = SimpleNamespace(unseen=none, ground=[], decks=[], decked=none, window=shapely.box(-1, -20, 40, 20), lidar=None, found=[], lap=lambda *_: None, faces=SimpleNamespace(walls=wall),
                            data={"ways": [{"id": "p", "tags": {"highway": "footway"}, "pts": np.array([[0, 0, 0], [30, 0, 0]], float)},
                                     {"id": "s", "tags": {"highway": "steps"}, "pts": np.array([[0, 5, 0], [30, 5, 0]], float)}]}, r=SimpleNamespace(profiles=[], walks=[], unwalked=[], ledger={}))
        with mock.patch.object(fill, "mapped_flights", lambda *_: ([flight], {"s"})), mock.patch.object(fill.F, "subways", lambda *_: ([], [])), mock.patch.object(fill, "floor_at", lambda w, xy: np.select([xy[:, 0] < 10.1, xy[:, 0] < 12], [199.0, 202.0], 204.5)):
            fill.afoot(w)
        (_, on, s, z, *_), = w.flights[1:]
        self.assertAlmostEqual(np.interp(10 - on.coords[0][0], s, z), 202, delta=0.05)
        self.assertGreater(z[-1], 204.4)


class Bridge(unittest.TestCase):
    """A flight from (1, 0) to a path that goes on over a bridge, whose carriageway is a deck beside it."""

    def parts(self, aloft, plan=shapely.box(12, 3, 40, 9)):
        deck = [(SimpleNamespace(at=lambda p, z=z: np.full(len(p), z)), plan) for z in (206.0, 203.0)]
        ways = [{"id": f"OSM/{i}", "tags": t, "pts": np.array([[*a, 0], [*b, 0]], float)} for i, t, a, b in (("s", UP, (1, 0), (13, 0)), ("p", {"highway": "footway", "bridge": "yes"}, (13, 0), (39, 0)))]
        w = SimpleNamespace(unseen=aloft, dark=shapely.Polygon(), ground=[], decks=deck, aloft=aloft, window=shapely.box(0, -20, 60, 20), data={"ways": ways, "lines": [], "lidar": None},
                            r=SimpleNamespace(walks=[], platforms=[], ledger={"OSM/p": "lies on the land; no profile of its own"}))
        with mock.patch.object(fill.C, "Lidar", lambda *a, hide=None: SimpleNamespace(at=lambda xy, *a: np.zeros(len(xy)) if a else np.where(xy[:, 0] < 1.1, 200.0, np.nan), range=0)), \
                mock.patch.object(fill, "floor_at", lambda w, xy: np.full(len(xy), 200.0)), mock.patch.object(fill, "on_platform", lambda w, xy: np.full(len(xy), -1)):
            return fill.mapped_flights(w, (), shapely.LineString())[0]

    def test_the_flight_goes_up_to_the_bridge_and_the_path_is_as_high_as_its_deck(self):
        (_, _, _, a, free), (shape, _, _, b, _) = self.parts(shapely.box(12, -2, 40, 9))
        self.assertEqual(free, (True, False))  # (where another goes on from it, it does not run out)
        self.assertAlmostEqual(a[-1], 206, delta=0.1)  # (the upper of two decks)
        self.assertTrue((np.abs(b - 206) < 0.1).all())
        self.assertAlmostEqual(shape.length, 2 * (26 + 2.4), delta=1.2)

    def test_the_flight_is_up_at_the_decks_edge_and_ends_there(self):
        deck = shapely.box(9, -3, 40, 3)
        (shape, _, s, z, _), *_ = self.parts(deck, deck)
        self.assertAlmostEqual(np.interp(8, s, z), 206, delta=0.35)
        self.assertLess(np.interp(3, s, z), 204)
        self.assertLess(shape.intersection(deck).area, 0.01)

    def test_not_where_the_survey_has_no_bridge(self):
        self.assertEqual([v for v in self.parts(shapely.Polygon()) if v[3].max() > 206.5 or v[1].bounds[0] > 12], [])


class Outline(unittest.TestCase):
    def test_it_stops_at_a_wall_beside_it(self):
        from terrain3.stairs import outline
        g = outline(shapely.LineString([(0, 0), (10, 0)]), 1.2, shapely.LineString([(-5, 0.8), (15, 0.8)]), 0.6)
        self.assertAlmostEqual(g.bounds[3], 0.8, delta=0.02)
        self.assertAlmostEqual(g.bounds[1], -1.2, delta=0.02)

    def test_a_wall_nearer_than_the_least_width_is_its_side_too(self):
        from terrain3.stairs import outline
        g = outline(shapely.LineString([(0, 0), (10, 0)]), 1.2, shapely.LineString([(-5, 0.3), (15, 0.3)]), 0.5)
        self.assertAlmostEqual(g.bounds[3], 0.5, delta=0.02)
        self.assertAlmostEqual(g.bounds[1], -1.2, delta=0.02)

    def test_a_wall_beside_it_is_its_side_whichever_way_it_runs(self):
        from terrain3.stairs import HALF, LEAST, outline
        for turn in range(1, 90, 7):
            line, wall = (shapely.affinity.rotate(shapely.LineString(p), turn, origin=(0, 0)) for p in ([(3, 1), (17, 1)], [(-9, 1.7), (40, 1.7)]))
            far = shapely.affinity.rotate(outline(line, HALF, wall, LEAST), -turn, origin=(0, 0))
            self.assertAlmostEqual(far.bounds[3], 1.7, delta=0.02, msg=turn)

    def test_between_two_walls_it_is_wide_enough_to_walk(self):
        from terrain3.stairs import HALF, LEAST, outline
        g = outline(shapely.LineString([(0, 0), (10, 0)]), HALF, shapely.MultiLineString([[(-5, v), (15, v)] for v in (-0.2, 0.2)]), LEAST)
        self.assertGreaterEqual(g.bounds[3], 0.45)

    def test_two_that_overlap_share_it_half_and_half(self):
        from terrain3.stairs import outline, shared
        lines = [shapely.LineString([(0, 0), (10, 0)]), shapely.LineString([(0, 1.6), (10, 1.6)])]
        a, b = shared([outline(l, 1.2, shapely.LineString(), 0.5) for l in lines], lines)
        self.assertLess(a.intersection(b).area, 0.05)
        self.assertAlmostEqual(a.bounds[3], 0.8, delta=0.1)
        self.assertAlmostEqual(b.bounds[1], 0.8, delta=0.1)
        self.assertAlmostEqual(shapely.union(a, b).area, 10 * 4 + 2, delta=0.5)

    def test_a_flight_that_turns_back_beside_itself_is_two(self):
        from terrain3.stairs import Piece, turned
        for gap, n in ((1.8, 2), (2.6, 1)):
            # (Round a curve: where it bends sharply it is parted by `arms`.)
            way = np.linspace(-np.pi / 2, np.pi / 2, 10)
            line = shapely.LineString([(0, 0), *np.c_[6 + np.cos(way) * gap / 2, (1 + np.sin(way)) * gap / 2], (0, gap)])
            q = Piece({"id": "s", "tags": UP}, line, True, line.length)
            q.z = 200 + q.s / 2
            arms = turned(q, 0, len(q.s) - 1, 1.2)
            self.assertEqual(len(arms), n, gap)
            self.assertEqual((arms[0][0], arms[-1][1]), (0, len(q.s) - 1))
        q.z = np.full(len(q.s), 200.0)
        self.assertEqual(len(turned(q, 0, len(q.s) - 1, 1.6)), 1)

    def test_a_wall_across_it_does_not_cut_it(self):
        from terrain3.stairs import outline
        line = shapely.LineString([(0, 0), (10, 0)])
        g = outline(line, 1.2, shapely.LineString([(5, -3), (5, 3)]), 0.6)
        self.assertTrue(g.buffer(0.01).covers(line.buffer(1.1, cap_style="flat")))

    def test_round_a_bend_it_has_no_step_and_beside_itself_it_has(self):
        from terrain3.stairs import across
        bend = shapely.LineString([(0, 0), (5, 0), (5, 5)])
        # (Inside the bend, either side of the line half way between its two stretches.)
        a, b = across(bend, [0, 10], [200, 202.0], [(4.2, 0.799), (4.2, 0.801)])
        self.assertAlmostEqual(a, b, delta=0.01)
        turn = shapely.LineString([(0, 0), (8, 0), (8, 1.5), (0, 1.5)])
        low, high = across(turn, [0, 17.5], [200, 208.75], [(1, 0.3), (1, 1.2)])
        self.assertAlmostEqual(low, 200.5, delta=0.05)
        self.assertAlmostEqual(high, 208.25, delta=0.05)


def turning(gap):
    """A wall 6 m high at y = 60, and before it stairs in two arms of 6 m side by side, `gap` apart, each 3 m up."""
    ys = [58.8 - gap, 58.8]

    def z(x, y):
        g = np.where(y > 60, ABOVE, BELOW)
        for i, c in enumerate(ys):
            t = np.clip((x - 30) / 6, 0, 1)
            g = np.where((np.abs(y - c) < gap / 2) & (x >= 29) & (x <= 37) & (y <= 60), BELOW + 3 * i + 3 * (1 - t if i else t), g)
        return g
    return T.town(z, [STREET, ("to", {"highway": "footway"}, [(30, 30), (30, ys[0])]), ("stairs", UP, [(30, ys[0]), (36, ys[0]), (36, ys[1]), (30, ys[1])]),
                      ("on", {"highway": "footway"}, [(30, ys[1]), (30, 85)])],
                  [("road", 0, T.BOXED(0, 100, 26, 34))], [("wall", "1", 0, (0, 60, 100, 60, ABOVE))])


class Turning(unittest.TestCase):
    """Stairs that turn, and what is beside them."""

    def test_stairs_that_turn_back_are_whole_however_far_apart_the_arms(self):
        for gap in (1.4, 2.0, 2.4, 2.6, 3.0):
            town = turning(gap)
            r = T.solve_window(town, T.BOX, T.quiet)
            mesh = Mesh(r.mesh.t, r.mesh.owner)
            for y, up in ((58.8 - gap, lambda x: BELOW + (x - 30) / 2), (58.8, lambda x: ABOVE - (x - 30) / 2)):
                for x in np.arange(31, 35.1, 0.5):
                    h = [h for h, k in mesh.heights(x + 0.013, y + 0.017) if not mesh.under[k]]
                    self.assertTrue(h, (gap, x, y))
                    self.assertAlmostEqual(h[0], up(x), delta=0.6, msg=(gap, x, y))
            self.assertEqual([p for p in T.judged(town, r, T.BOX)["problems"] if p.route == "OSM/stairs"], [], gap)

    def test_round_a_sharp_bend_it_is_level(self):
        from terrain3.stairs import landings
        line = shapely.LineString([(0, 0), (6, 0), (6, 6)])
        s, z = landings(line, np.array([0, 6, 12.0]), np.array([200, 203, 206.0]))
        self.assertEqual(np.interp([0, 5.5, 6, 6.5, 12], s, z).tolist(), [200, 203, 203, 203, 206])

    def test_no_landing_makes_the_steps_a_ladder(self):
        from terrain3.stairs import STEEPEST, landings
        s, z = landings(shapely.LineString([(0, 0), (5, 0), (5, 5)]), np.array([0, 5, 10.0]), np.array([200, 203, 206.0]))
        self.assertLessEqual((np.diff(z) / np.diff(s)).max(), STEEPEST + 1e-3)

    def test_a_gentle_bend_and_a_stub_are_no_turn(self):
        from terrain3.stairs import bends
        self.assertEqual(len(bends(shapely.LineString([(0, 0), (6, 0), (12, 3)]))), 0)
        self.assertEqual(len(bends(shapely.LineString([(0, 0), (6, 0), (6, 0.6)]))), 0)
        self.assertEqual(bends(shapely.LineString([(0, 0), (6, 0), (6, 6)])).tolist(), [6])

    def test_the_arms_of_a_turn_are_floors_of_their_own_and_leave_nothing_out(self):
        from terrain3.stairs import arms, outline
        line = shapely.LineString([(0, 0), (6, 0), (6, 6)])
        shape = outline(line, 1.2, shapely.LineString(), 0.5)
        a, b = arms(line, np.array([0, 6, 12.0]), np.array([200, 203, 206.0]), shape, 1.2)
        self.assertLess(a[3].intersection(b[3]).area, 0.01)
        self.assertLess(shape.difference(shapely.union(a[3], b[3]).buffer(0.01)).area, 0.05)
        self.assertEqual((a[2][-1], b[2][0], b[2][-1]), (203, 203, 206))

    def test_a_flight_leaves_a_path_beside_it_on_the_land(self):
        # (1.4 m from the line of stairs whose width is not mapped: they are no wider than to half way.)
        town = wall_stairs(more=[("by", {"highway": "footway"}, [(28, 57.2), (44, 57.2)])])
        r = T.solve_window(town, T.BOX, T.quiet)
        mesh = Mesh(r.mesh.t, r.mesh.owner)
        for x in np.arange(34.5, 41, 0.5):
            self.assertAlmostEqual([h for h, k in mesh.heights(x + 0.013, 57.717) if not mesh.under[k]][0], BELOW, delta=0.7, msg=x)
            self.assertAlmostEqual([h for h, k in mesh.heights(x + 0.013, 58.617) if not mesh.under[k]][0], BELOW + (x - 30) / 2, delta=0.4, msg=x)

    def test_a_path_that_joins_a_flight_half_way_up_is_of_the_net(self):
        from terrain3.stairs import pieces
        way = lambda i, t, p: {"id": i, "tags": t, "pts": np.array(p, float)}
        got = pieces([way("s", UP, [(0, 0), (6, 0), (12, 0)]), way("p", {"highway": "footway"}, [(6, 0), (6, 40)])])
        self.assertEqual([(q.id, q.line.length) for q in got], [("s", 12), ("p", 12)])

    def test_and_one_that_goes_on_from_a_point_given(self):
        from terrain3.stairs import key, pieces
        way = {"id": "p", "tags": {"highway": "footway"}, "pts": np.array([(0, 0), (0, 40)], float)}
        self.assertEqual(pieces([way]), [])
        self.assertEqual([q.line.length for q in pieces([way], more={key((0, 0))})], [12])


class Below(unittest.TestCase):
    def made(self, *ways):
        from terrain3.afoot import Passage, outlines
        way = lambda i, t, p: Passage({"id": f"OSM/{i}", "tags": t, "pts": np.array([[*q, 0] for q in p], float)}, np.array([0, np.hypot(*np.subtract(p[1], p[0]))]), np.array([200.0, 200 + 3 * (t["highway"] == "steps")]))
        return outlines([way(*w) for w in ways], {}, shapely.box(-30, -30, 30, 30))

    def test_the_corner_between_a_flight_below_ground_and_the_passage_at_its_end_is_floor(self):
        # The passage comes from the side and from behind, so the flight's middle is never in its band:
        # round the outer corner one walks past the end of both. At either end of the flight's line.
        for flight in ([(0, 0), (8, 0)], [(8, 0), (0, 0)]):
            for passage in ([(0, 0), (-4, -9)], [(-4, 9), (0, 0)]):
                made = self.made(("s", {"highway": "steps"}, flight), ("p", {"highway": "footway"}, passage))
                whole = shapely.union_all([p.shape for p in made]).buffer(0.02)
                for turn in range(0, 360, 15):
                    at = 0.9 * np.array([np.cos(np.radians(turn)), np.sin(np.radians(turn))])
                    self.assertTrue(whole.covers(shapely.Point(at)), (flight, passage, turn))
                self.assertLess(made[0].shape.intersection(made[1].shape).area, 0.01)

    def test_there_is_no_floor_past_an_end_no_passage_comes_to(self):
        made = self.made(("s", {"highway": "steps"}, [(0, 0), (8, 0)]), ("p", {"highway": "footway"}, [(0, 0), (-4, -9)]))
        self.assertLess(shapely.union_all([p.shape for p in made]).bounds[2], 8.1)


if __name__ == "__main__":
    unittest.main()
