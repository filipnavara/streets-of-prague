"""A roof one stands on beside lower open ground (`corridors.raised`): a wall on the surveyed
line, both levels as flat as the survey has them. Places by hand; nothing here is a place in Prague."""
import unittest
from unittest import mock

import numpy as np
import shapely

import test_terrain3_build as T
from terrain3 import corridors as C, fill
from terrain3.build import Work, evidence, plan, restrict, solve_window, surfaces, transport
from terrain3.ground import Land
from terrain3.oracle import Mesh

BOX = T.BOX
LOW, HIGH = 200.0, 206.0


def square(high=lambda y: HIGH, ways=(), lidar=None, areas=(), lines=(), filed=True):
    """A pavement on the ground west of x = 50 and a square on the roof of a hall east of it, its
    edges surveyed at `high(y)`. LiDAR has 215 over the hall (people, masts, a canopy): never read.
    `filed`: the edge at x = 50 is among the lines on the ground's level too, at its top."""
    z = lidar or (lambda x, y: np.where(x < 50, LOW, 215.0))
    edge = lambda level: ("transport edge", "2", level, (50, 0, 50, 100, high(0), high(100)))
    return T.town(z, list(ways), [("building", 0, [(50, 0), (100, 0), (100, 100), (50, 100)]), ("pavement", 1, [(50, 0), (100, 0), (100, 100), (50, 100)]),
                                  ("pavement", 0, [(30, 0), (50, 0), (50, 100), (30, 100)]), *areas],
                  [edge(1), *([edge(0)] if filed else []), ("transport edge", "2", 1, (100, 0, 100, 100, high(0), high(100))),
                   ("transport edge", "2", 1, (50, 0, 100, 0, high(0))), ("transport edge", "2", 1, (50, 100, 100, 100, high(100))), *lines])


def faces(data):
    w = Work(data, BOX)
    evidence(w)
    plan(w)
    return w.faces


def floors(r, points):
    m = Mesh(np.array(r.mesh.t), list(r.mesh.owner))
    return np.array([m.heights(x + 0.013, y + 0.017)[0][0] for x, y in points])


GRID = lambda x0, x1, y0=15, y1=85: [(x, y) for x in np.arange(x0, x1, 3.0) for y in np.arange(y0, y1, 9.0)]


class Raised(unittest.TestCase):
    def test_a_flat_square_on_a_roof_beside_flat_lower_ground_is_two_flats_and_a_wall(self):
        for filed in (True, False):
            data = square(filed=filed)
            r = solve_window(data, BOX, T.quiet)
            self.assertLess(np.abs(floors(r, GRID(31, 49.8)) - LOW).max(), 0.1, filed)
            self.assertLess(np.abs(floors(r, GRID(50.3, 88)) - HIGH).max(), 0.1, filed)
            wall = faces(data).walls
            self.assertGreater(wall.intersection(shapely.box(49.9, 12, 50.1, 88)).length, 75, filed)

    def test_so_with_a_street_on_the_roof(self):
        for tags in ({"highway": "service", "layer": "1"}, {"highway": "service", "layer": "1", "bridge": "yes"}):
            data = square(ways=[("top", tags, [(70, 0), (70, 100)])], lidar=lambda x, y: np.where(x < 50, LOW, HIGH), areas=[("road", 1, [(66, 0), (74, 0), (74, 100), (66, 100)])],
                          lines=[("transport edge", "1", 1, (x, 0, x, 100, HIGH)) for x in (66, 74)])
            r = solve_window(data, BOX, T.quiet)
            self.assertLess(np.abs(floors(r, GRID(31, 49.8)) - LOW).max(), 0.1, tags)
            self.assertLess(np.abs(floors(r, GRID(50.3, 88)) - HIGH).max(), 0.2, tags)

    def test_a_sliver_of_a_narrow_walk_on_the_roof_does_not_lift_the_ground_beside_it(self):
        """A walk round a roof garden, too narrow to be read well inside, with the building's
        line on the ground's level just inside its edge: what that cuts off is the roof's."""
        walk, bed, hall = R(49.5, 51.4, 20, 80), R(51.4, 80, 20, 80), R(50.3, 80, 20, 80)
        data = T.town(lambda x, y: np.where(x < 50, LOW, 215.0), [], [("building", 0, hall), ("pavement", 1, walk), ("green", 1, bed), ("green", 0, R(43, 49.5, 20, 80))],
                      ring(1, 49.5, 51.4, 20, 80, skip="sn") + ring(1, 51.4, 80, 20, 80) + [E(0, 50.3, 20, 50.3, 80, 201.0, kind="building edge")])
        r = solve_window(data, BOX, T.quiet)
        self.assertLess(np.abs(floors(r, [(x, y) for x in (44, 46, 48, 49) for y in range(25, 78, 6)]) - LOW).max(), 0.15)
        self.assertLess(np.abs(floors(r, [(x, y) for x in (50.8, 55, 70) for y in range(25, 78, 6)]) - HIGH).max(), 0.15)

    def test_a_ramp_that_joins_the_two_stays_a_slope(self):
        """An open ramp up to the roof's edge, read by LiDAR: no step where it arrives, and a
        wall on each side of where it does."""
        slope = lambda x: LOW + (HIGH - LOW) * np.clip((x - 20) / 30, 0, 1)
        data = square(lidar=lambda x, y: np.where(x >= 50, 215.0, np.where(np.abs(y - 50) < 8, slope(x), LOW)),
                      areas=[("road", 0, [(20, 42), (50, 42), (50, 58), (20, 58)])], lines=[("transport edge", "1", 0, (20, y, 50, y, LOW, HIGH)) for y in (42, 58)])
        r = solve_window(data, BOX, T.quiet)
        x = np.arange(24, 58, 0.5)
        z = floors(r, [(v, 50) for v in x])
        self.assertLess(np.abs(z - slope(x)).max(), 0.35)
        self.assertLess(np.abs(np.diff(z)).max(), 0.3)
        self.assertLess(np.abs(floors(r, [(49, 20), (49, 80)]) - LOW).max(), 0.1)
        self.assertLess(np.abs(floors(r, [(51, 20), (51, 80)]) - HIGH).max(), 0.1)

    def test_an_edge_at_the_grounds_height_is_no_wall(self):
        """The roof of a hall under the street, as high as the street beside it; and a plain
        building, with nothing on it one stands on, whatever height its outline has."""
        near = shapely.box(49, 12, 51, 88)
        self.assertLess(faces(square(high=lambda y: LOW + 0.1)).walls.intersection(near).length, 0.1)
        for z in (LOW, HIGH):
            plain = T.town(lambda x, y: np.where(x < 50, LOW, 215.0), [], [("building", 0, [(50, 0), (100, 0), (100, 100), (50, 100)]), ("pavement", 0, [(30, 0), (50, 0), (50, 100), (30, 100)])],
                           [("building edge", None, 0, (50, 0, 50, 100, z))])
            self.assertLess(faces(plain).walls.intersection(near).length, 0.1, z)

    def test_a_roof_slopes_as_its_edges_do(self):
        r = solve_window(square(high=lambda y: HIGH + 0.03 * y), BOX, T.quiet)
        p = np.array(GRID(50.3, 88))
        self.assertLess(np.abs(floors(r, p) - HIGH - 0.03 * p[:, 1]).max(), 0.12)
        self.assertLess(np.abs(floors(r, GRID(31, 49.8)) - LOW).max(), 0.1)

    def test_a_line_that_is_wrong_in_the_open_makes_no_wall(self):
        """Metres off the ground on both sides, which LiDAR reads: the line is wrong."""
        data = T.town(lambda x, y: np.full_like(x, LOW), [], [("pavement", 0, [(30, 0), (50, 0), (50, 100), (30, 100)])], [("transport edge", "2", 0, (50, 0, 50, 100, HIGH))])
        self.assertTrue(faces(data).walls.is_empty)

    def test_a_way_under_the_surface_at_the_grounds_level_keeps_the_ground_below(self):
        """A street, or a covered path, through the building under the surface: what is on the
        ground's level there is its floor. A subway (mapped below ground) has a floor of its own."""
        cases = (({"highway": "service", "tunnel": "building_passage"}, False), ({"highway": "footway", "covered": "yes"}, False),
                 ({"highway": "footway", "covered": "yes", "layer": "-1"}, True))
        for tags, there in cases:
            data = square(ways=[("through", tags, [(0, 50), (100, 50)])])
            on = [g for g, _ in C.raised(data)[0]]
            self.assertEqual(any(g.contains(shapely.Point(70, 50)) for g in on), there, tags)
            self.assertTrue(any(g.contains(shapely.Point(70, 20)) for g in on), tags)

    def test_an_arcade_under_the_edge_has_the_square_over_it_and_its_own_floor(self):
        """The survey has the arcade's pavement on the ground under the square, the map a covered
        path below ground in it, with a way out to the paving in front."""
        data = square(ways=[("arcade", {"highway": "footway", "covered": "yes", "layer": "-1"}, [(52, 20), (52, 50), (52, 80)]), ("out", {"highway": "footway"}, [(52, 50), (40, 50)])],
                      areas=[("pavement", 0, [(50, 0), (54, 0), (54, 100), (50, 100)])])
        r = solve_window(data, BOX, T.quiet)
        self.assertLess(np.abs(floors(r, [(52, y) for y in range(20, 80, 5)]) - HIGH).max(), 0.1)
        walk = [q for p in r.walks for q in p.parts if q.id == "OSM/arcade"]
        self.assertLess(np.abs(walk[0].z - LOW).max(), 0.2)


R = lambda x0, x1, y0=0, y1=100: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
E = lambda level, x0, y0, x1, y1, h=HIGH, h2=None, kind="transport edge": (kind, "2" if kind == "transport edge" else None, level, (x0, y0, x1, y1, h, h if h2 is None else h2))
HALL, LOWER = ("building", 0, R(50, 100)), ("pavement", 0, R(30, 50))
HALF = lambda x, y: np.where(x < 50, LOW, 215.0)


def ring(level, x0, x1, y0=0, y1=100, h=HIGH, skip=""):
    sides = {"w": (x0, y0, x0, y1), "e": (x1, y0, x1, y1), "s": (x0, y0, x1, y0), "n": (x0, y1, x1, y1)}
    return [E(level, *v, h) for k, v in sides.items() if k not in skip]


def stacks(r, points):
    """Every floor at each point, the highest first."""
    m = Mesh(np.array(r.mesh.t), list(r.mesh.owner))
    return [[v[0] for v in m.heights(x + 0.013, y + 0.017)] for x, y in points]


class Built(unittest.TestCase):
    """Floors of a solved place."""
    def flat(self, r, points, z, off=0.12, msg=None):
        self.assertLess(np.abs(floors(r, points) - z).max(), off, msg)

    def both(self, r, points, low, high, msg=None, off=0.15):
        for p, v in zip(points, stacks(r, points)):
            self.assertAlmostEqual(v[0], high, delta=0.15, msg=(msg, p, v))
            self.assertAlmostEqual(v[-1], low, delta=off, msg=(msg, p, v))
            self.assertGreater(len(v), 1, (msg, p, v))


class LowerFloors(Built):
    """The survey's own floor under what is on a building is kept: E1."""

    def test_a_passage_the_survey_has_through_the_building_is_open(self):
        edges = [E(0, 50, y, 100, y, LOW) for y in (47, 53)]
        for kind, ways in (("pavement", []), ("pavement", [("foot", {"highway": "footway"}, [(0, 50), (100, 50)])]), ("cycleway", [("cyc", {"highway": "cycleway"}, [(0, 50), (100, 50)])])):
            r = solve_window(square(ways=ways, areas=[(kind, 0, R(50, 100, 47, 53))], lines=edges), BOX, T.quiet)
            self.both(r, [(x, 50) for x in range(53, 88, 6)], LOW, HIGH, (kind, ways))
            self.flat(r, GRID(50.3, 88, 15, 45), HIGH)
            self.flat(r, GRID(31, 49.8), LOW)

    def test_an_arcade_no_way_is_mapped_in_is_open(self):
        r = solve_window(square(filed=False, areas=[("pavement", 0, R(50, 54))], lines=[E(0, x, 0, x, 100, LOW) for x in (50, 54)]), BOX, T.quiet)
        self.both(r, [(52, y) for y in range(20, 80, 7)], LOW, HIGH)
        self.flat(r, GRID(55, 88), HIGH)

    def test_paving_under_a_street_or_a_bridge_with_a_building_between_is_open(self):
        lidar = lambda x, y: np.where((x > 50) & (x < 62), HIGH, LOW)
        for level in (0, 1):
            for bridge in ({}, {"bridge": "yes"}):
                data = T.town(lidar, [("top", {"highway": "service", "layer": "1", **bridge}, [(56, 0), (56, 100)])], [("building", level, R(50, 62)), ("road", 2, R(50, 62)), ("pavement", 0, R(30, 86))],
                              ring(2, 50, 62) + [E(0, x, 0, x, 100, LOW) for x in (30, 86)])
                r = solve_window(data, BOX, T.quiet)
                self.both(r, [(x, 50) for x in (51, 54, 58, 61)], LOW, HIGH, (level, bridge))
                self.flat(r, [(x, 50) for x in (40, 46, 49, 63, 66, 70)], LOW, msg=(level, bridge))

    def test_a_floor_with_high_ground_at_one_end_goes_on_from_the_low_end(self):
        """The passage ends inside the hall's block: at its far end the open ground is the roof's
        height. It stays as low as where it comes from, and ends at a wall."""
        z = lambda x, y: np.where(x < 50, LOW, np.where(x > 80, HIGH, 215.0))
        data = T.town(z, [], [("building", 0, R(50, 80)), ("pavement", 1, R(50, 80)), LOWER, ("pavement", 0, R(50, 80, 40, 60)), ("pavement", 0, R(80, 100))],
                      ring(1, 50, 80) + [E(0, 50, y, 80, y, LOW) for y in (40, 60)])
        r = solve_window(data, BOX, T.quiet)
        self.both(r, [(x, 50) for x in (53, 58, 63, 68, 73, 77)], LOW, HIGH)
        self.flat(r, GRID(81, 88), HIGH)

    def test_the_ground_round_the_building_does_not_bend_the_floor_in_it(self):
        """The open ground climbs round the building, one piece, from the passage's one end to the
        roof's height at its other: the floor in between is not a slope with no room over it."""
        z = lambda x, y: np.where((x > 50) & (x < 80) & (y > 25), 215.0, LOW + 6 * np.clip((x - 45) / 40, 0, 1))
        data = T.town(z, [], [("building", 0, R(50, 80, 25, 100)), ("pavement", 1, R(50, 80, 25, 100)), ("pavement", 0, R(50, 80, 45, 65))], ring(1, 50, 80, 25, 100))
        for v in stacks(solve_window(data, BOX, T.quiet), [(x, 55) for x in range(53, 74, 4)]):
            self.assertAlmostEqual(v[0], HIGH, delta=0.15)
            self.assertLess(v[-1], HIGH - 2.5, v)

    def test_a_floor_with_no_room_to_stand_in_is_none(self):
        for low, open_ in ((HIGH - 1.5, False), (HIGH - 4, True)):
            data = square(lidar=lambda x, y: np.where(x < 50, low, 215.0), filed=False, areas=[("pavement", 0, R(50, 60))])
            for v in stacks(solve_window(data, BOX, T.quiet), [(55, y) for y in (30, 50, 70)]):
                self.assertEqual(len(v) > 1, open_, (low, v))
                self.assertAlmostEqual(v[0], HIGH, delta=0.15)

    def test_a_sunk_path_beside_a_building_under_a_bridge_keeps_the_bridge_open(self):
        for shop in ([], [("building", 0, R(50, 60, 46, 54))]):
            data = T.town(lambda x, y: np.where((x > 30) & (x < 80), LOW, HIGH), [("a", {"highway": "service"}, [(0, 50), (30, 50)]), ("b", {"highway": "service", "bridge": "yes", "layer": "1"}, [(30, 50), (80, 50)]),
                          ("c", {"highway": "service"}, [(80, 50), (100, 50)]), ("sub", {"highway": "footway", "tunnel": "yes", "layer": "-1"}, [(55, 0), (55, 100)])],
                          [("road", 1, R(30, 80, 46, 54)), ("road", 0, R(0, 30, 46, 54)), ("road", 0, R(80, 100, 46, 54)), *shop], [E(1, 30, y, 80, y) for y in (46, 54)])
            self.both(solve_window(data, BOX, T.quiet), [(56, 50)], LOW, HIGH, shop)


def mouth(outside, lines=(), foot=True, y0=40, y1=60):
    """A passage right through a hall (x from 50 to 80, y from 25), the survey's floor
    in it at LOW. The open ground is one piece: `outside(m from the hall)` before it, and round
    its south side up to the roof's height behind it. `foot`: the survey has the floor's edge
    along its mouth."""
    z = lambda x, y: np.where(x < 50, outside(50 - x), np.where((x < 80) & (y > 25), 215.0, LOW + 6 * np.clip((x - 52) / 26, 0, 1)))
    return T.town(z, [], [("building", 0, R(50, 80, 25, 100)), ("pavement", 1, R(50, 80, 25, 100)), ("pavement", 0, R(50, 80, y0, y1))],
                  ring(1, 50, 80, 25, 100) + ([E(0, 50, y0, 50, y1, LOW)] if foot else []) + list(lines))


FALLS = lambda d: LOW - 0.4 * np.clip(d, 0, 8)
INSIDE = [(x, y) for x in (51, 53, 58, 65, 73, 78) for y in (42, 50, 58)]


class OwnHeights(Built):
    """A floor under cover is as high as the survey has it, before LiDAR of the ground outside."""

    def test_a_floor_whose_open_end_is_at_the_top_of_a_slope_does_not_go_down_it(self):
        for outside in (FALLS, lambda d: LOW + 0.4 * np.clip(d, 0, 8)):
            r = solve_window(mouth(outside), BOX, T.quiet)
            self.both(r, INSIDE, LOW, HIGH, outside(8))
            self.flat(r, [(x, y) for x in (49.6, 49.9) for y in (42, 50, 58)], LOW, 0.35)

    def test_with_nothing_surveyed_it_goes_on_as_the_ground_outside(self):
        r = solve_window(mouth(lambda d: np.full_like(d, LOW - 0.5), foot=False), BOX, T.quiet)
        self.both(r, INSIDE, LOW - 0.5, HIGH)

    def test_a_low_wall_at_its_edge_beside_flat_ground_does_not_lift_it(self):
        r = solve_window(mouth(lambda d: np.full_like(d, LOW), [E(0, 50, 40, 50, 60, LOW + 0.6)], foot=False), BOX, T.quiet)
        self.both(r, INSIDE, LOW, HIGH)

    def test_a_kerb_at_one_place_beside_flat_ground_does_not_lift_the_whole_floor(self):
        r = solve_window(mouth(lambda d: np.full_like(d, LOW), [E(0, 50, 50, 48, 50, LOW + 0.3)], foot=False), BOX, T.quiet)
        self.both(r, [(x, y) for x in (53, 58, 65, 73) for y in (42, 58)], LOW, HIGH)

    def test_an_edge_from_a_walls_top_down_to_its_foot_does_not_lift_the_ground_before_it(self):
        """One line across the mouth: the wall's top at one end of it, the floor at the other."""
        r = solve_window(mouth(FALLS, [E(0, 50.02, 46, 50.02, 52, LOW + 3, LOW - 0.1)], foot=False, y0=46, y1=52), BOX, T.quiet)
        self.both(r, [(x, y) for x in (51, 53, 58, 65, 73, 78) for y in (47, 49, 51)], LOW - 0.1, HIGH, off=0.25)
        for x in (43, 46, 48, 49):
            self.flat(r, [(x, y) for y in (44, 46, 48, 50, 52, 54)], FALLS(50 - x), 0.35, x)

    def test_where_nothing_sees_the_ground_before_it_that_is_at_the_floors_height(self):
        """As the last, with a deck over the ground for 4 m before the mouth: LiDAR has the slope
        up to there, which levels off under it, and the line is all there is at the mouth."""
        out = shapely.box(20, 30, 50, 70)
        y, x = np.mgrid[0:101, 0:101].astype(float)
        lidar = C.Lidar({"x0": 0, "y0": 0, "z": LOW - 0.1 - 0.5 * np.clip(48 - x, 0, 12)})
        deck, floor, at = shapely.box(46, 30, 50, 70), shapely.box(50, 46, 80, 52), np.array([(49.8, y) for y in (47, 49, 51)])
        land = lambda tops, two=frozenset(): Land([out], lidar, [{"pts": np.array([(50, 46, LOW + 3), (50, 52, LOW - 0.1)], float)}], deck, (np.empty((0, 2)), np.empty(0)), tops=tops, twofold=two).at(0, at)
        self.assertLess(np.abs(land([[(floor, lambda xy: np.full(len(xy), LOW - 0.1), True)]]) - LOW + 0.1).max(), 0.15)
        self.assertGreater(land(None).max(), LOW + 0.25)
        # (Of a floor whose height is not the survey's own, only a line it files on both levels.)
        ends = [(50.0, 46.0, LOW + 3), (50.0, 52.0, LOW - 0.1)]
        told = lambda its, two=frozenset(): land([[(floor, lambda xy: np.full(len(xy), LOW - 0.1), its)]], two)
        np.testing.assert_allclose(told(False), land(None), atol=1e-6)
        np.testing.assert_allclose(told(False, frozenset(ends)), told(True), atol=1e-6)
        self.assertGreater(told(False, frozenset(ends[:1])).max(), told(True).max() + 0.1)  # (its other end is the ground's own)

    def test_a_line_that_is_no_wall_above_the_floor_is_read_as_it_is(self):
        """A kerb 0.5 m over the floor's height at the mouth, under the same deck: the ground's own."""
        x = np.mgrid[0:101, 0:101][1].astype(float)
        lidar = C.Lidar({"x0": 0, "y0": 0, "z": np.full_like(x, LOW)})
        deck, floor, at = shapely.box(46, 30, 50, 70), shapely.box(50, 46, 80, 52), np.array([(49.8, y) for y in (47, 49, 51)])
        line = [{"pts": np.array([(50, 46, LOW + 0.5), (50, 52, LOW + 0.5)], float)}]
        got = [Land([shapely.box(20, 30, 50, 70)], lidar, line, deck, (np.empty((0, 2)), np.empty(0)), tops=t).at(0, at)
               for t in (None, [[(floor, lambda xy: np.full(len(xy), LOW), True)]])]
        self.assertGreater(got[0].min(), LOW + 0.2)
        np.testing.assert_allclose(got[1], got[0], atol=1e-6)

    def test_lidar_that_agrees_with_the_survey_still_counts(self):
        """Ground 0.3 m under a short surveyed edge: the floor is between them, not at the edge's height."""
        w = Work(mouth(lambda d: np.full_like(d, LOW - 0.3), [E(0, 50, 50, 53, 50, LOW, LOW)], foot=False), BOX)
        evidence(w), plan(w)
        (_, height, *_), = fill.lower_floors(w.data["slabs"], w.faces, [l for l in w.data["lines"] if l["level"] == 0])[0]
        z = height(np.array([(51.0, 50.0)]))[0]
        self.assertLess(z, LOW - 0.04)
        self.assertGreater(z, LOW - 0.3)

    def test_the_ground_that_goes_on_into_it_is_told_of_it(self):
        with mock.patch.object(fill, "Land", wraps=Land) as made:
            solve_window(mouth(FALLS), BOX, T.quiet)
        self.assertGreater(sum(map(len, made.call_args.kwargs["tops"])), 0)

    def test_far_from_what_the_survey_has_the_ground_outside_still_says(self):
        """An arcade along a street that goes down past it, its floor surveyed at one end alone."""
        z = lambda x, y: np.where((x > 50) & (y < 90), 215.0, LOW + 0.03 * y + 6 * np.clip((x - 57) / 10, 0, 1))
        data = T.town(z, [], [("building", 0, R(50, 100, 0, 90)), ("pavement", 1, R(50, 100, 0, 90)), LOWER, ("pavement", 0, R(50, 62, 0, 90))],
                      ring(1, 50, 100, 0, 90, h=HIGH + 3) + [E(0, 50, 12, 62, 12, LOW + 0.36)])
        for (x, y), v in zip(p := [(52, y) for y in range(15, 80, 8)], stacks(solve_window(data, BOX, T.quiet), p)):
            self.assertAlmostEqual(v[-1], LOW + 0.03 * y, delta=0.2, msg=(y, v))
            self.assertGreater(len(v), 1, y)

    def test_one_surveyed_height_is_enough(self):
        """At the top of a slope so steep that LiDAR says nothing of the floor."""
        r = solve_window(mouth(lambda d: LOW - 0.6 * np.clip(d, 0, 8), [E(0, 50, 48.5, 48, 48.5, LOW, LOW - 1.2)], foot=False, y0=46, y1=51), BOX, T.quiet)
        self.both(r, [(x, y) for x in (53, 58, 65, 73) for y in (47, 49)], LOW, HIGH)

    def test_only_a_floor_with_surveyed_heights_has_lines_at_the_top_of_its_wall(self):
        for foot in (False, True):
            data = mouth(FALLS, foot=foot)
            w = Work(data, BOX)
            evidence(w)
            plan(w)
            pins, tops = fill.lower_floors(w.data["slabs"], w.faces, [l for l in data["lines"] if l["level"] == 0])
            self.assertEqual((len(pins), [its for v in tops.values() for *_, its in v]), (1, [foot]))
            self.assertEqual(len(pins[0][1](np.empty((0, 2)))), 0)  # (A piece of land with no lines asks for none.)

    def test_a_line_on_another_level_says_nothing_of_it(self):
        r = solve_window(mouth(lambda d: np.full_like(d, LOW), [E(-1, 60, 40, 60, 60, LOW - 2)]), BOX, T.quiet)
        self.both(r, INSIDE, LOW, HIGH)

    def test_a_line_the_verdict_sets_adrift_says_nothing_of_it(self):
        from terrain3.verdict import GROSSED
        data = mouth(lambda d: np.full_like(d, LOW), [E(0, 56, 45, 56, 55, LOW + 2)], foot=False)
        for set_aside in (False, True):
            data["verdict"] = {"product": "test", "lines": {l["id"]: {"st": [(0.0, 10.0, GROSSED)] if set_aside and l["pts"][0, 0] == 56 else []} for l in data["lines"]}, "points": [], "missing": []}
            z = stacks(solve_window(data, BOX, T.quiet), [(56.5, 50)])[0][-1]
            self.assertAlmostEqual(z, LOW if set_aside else LOW + 2, delta=0.3)


class Feet(unittest.TestCase):
    """`fill.feet` by itself: a floor from x = 0 to 20, the open ground west of it."""

    def of(self, lines, outside=lambda x: 200.0 + 0 * x, over=206.0, above=frozenset()):
        p = np.array([(x, y) for x in range(-12, 0) for y in range(0, 11)], float)
        return fill.feet(shapely.box(0, 0, 20, 10), [{"pts": np.array(l, float)} for l in lines], p, outside(p[:, 0]), lambda xy: np.full(len(xy), over), above)

    def test_the_ground_comes_to_it_as_it_slopes_or_levels_off(self):
        slope, levels = (lambda x: 200.0 + 0.5 * x), (lambda x: np.minimum(200.0 + 0.5 * x, 199.0))
        for outside, z, counts in ((slope, 200.0, True), (levels, 199.0, True), (levels, 199.3, True), (slope, 200.6, False), (levels, 198.4, False), (levels, 200.6, False)):
            self.assertEqual(len(self.of([[(0, 5, z)]], outside)), counts, z)

    def test_where_no_open_ground_is_near_it_needs_room_over_it(self):
        self.assertEqual(self.of([[(15, 5, 203.0)], [(15, 6, 203.5)], [(15, 7, np.nan)]]).tolist(), [[15, 5, 203.0]])

    def test_a_height_filed_on_both_levels_says_nothing_where_no_open_ground_is_near(self):
        both = {(15.0, 5.0, 202.0), (1.0, 5.0, 200.1)}
        self.assertEqual(self.of([[(15, 5, 202.0)], [(15, 6, 202.0)], [(1, 5, 200.1)]], above=both).tolist(), [[15, 6, 202.0], [1, 5, 200.1]])

    def test_only_what_is_on_the_floor_or_at_its_edge(self):
        self.assertEqual(self.of([[(-0.2, 5, 200)], [(-0.5, 5, 200)], [(3, 10.2, 200)], [(3, 11, 200)]])[:, :2].tolist(), [[-0.2, 5], [3, 10.2]])

    def test_every_metre_between_two_that_count_and_nothing_beside_one_that_does_not(self):
        self.assertEqual(sorted(self.of([[(8, 5, 200), (12, 5, 202)]]).tolist()), [[8, 5, 200], [9, 5, 200.5], [10, 5, 201], [11, 5, 201.5], [12, 5, 202]])
        self.assertEqual(self.of([[(8, 5, 200), (12, 5, 205), (16, 5, 201), (16, 5, 201)]]).tolist(), [[8, 5, 200], [16, 5, 201], [16, 5, 201]])


class Edges(Built):
    """Where what is on a building ends, and how high it is."""

    def test_one_that_stops_short_of_the_front_leaves_the_ground_before_it_flat(self):
        for back in (0.6, 1.5, 3.0):
            for foot in (HIGH, LOW):
                data = T.town(HALF, [], [HALL, LOWER, ("pavement", 1, R(50 + back, 100))], ring(1, 50 + back, 100) + [E(1, 50, 0, 50, 100, kind="building edge"), E(0, 50, 0, 50, 100, foot, kind="building edge")])
                r = solve_window(data, BOX, T.quiet)
                self.flat(r, [(x, y) for x in (40, 44, 46, 48, 49, 49.7) for y in range(20, 80, 12)], LOW, msg=(back, foot))
                self.flat(r, GRID(50.4 + back, 88), HIGH, msg=(back, foot))

    def test_one_that_goes_on_past_the_building_is_whole(self):
        r = solve_window(T.town(HALF, [], [("building", 0, R(70, 100)), ("pavement", 1, R(50, 100)), LOWER], ring(1, 50, 100) + [E(0, 50, 0, 50, 100)]), BOX, T.quiet)
        self.flat(r, GRID(31, 49.8), LOW)
        self.flat(r, GRID(50.3, 88), HIGH)

    def test_a_narrow_strip_between_two_is_no_gap(self):
        data = T.town(HALF, [], [HALL, LOWER, ("pavement", 1, R(50, 70)), ("green", 1, R(70, 71.6)), ("pavement", 1, R(71.6, 100))], ring(1, 50, 70) + ring(1, 71.6, 100) + [E(0, 50, 0, 50, 100)])
        self.flat(solve_window(data, BOX, T.quiet), [(x, y) for x in (60, 69.5, 70.4, 70.8, 71.2, 72, 85) for y in (20, 50, 80)], HIGH)

    def test_an_arcade_deep_under_the_square_is_as_low_as_the_ground_it_goes_out_to(self):
        """However far behind the front the path runs, with the surveyed lines cut every 5 m as a
        tile's are, and with a point of the way out before the front."""
        out = lambda x: [[(x, 50), (40, 50)], [(x, 50), (x - 1, 50), (40, 50)]]
        for x, way, there in [(x, way, there) for x in (52, 54, 58) for way in out(x) for there in (True, False)]:
            with self.subTest(x=x, way=way, surveyed=there):
                data = square(ways=[("arcade", {"highway": "footway", "covered": "yes", "layer": "-1"}, [(x, 20), (x, 50), (x, 80)]), ("out", {"highway": "footway"}, way)], areas=[("pavement", 0, R(50, x + 3))] if there else [])
                r = solve_window(restrict(data, [0, 0, 100, 100]), BOX, T.quiet)
                walk = [q for p in r.walks for q in p.parts if q.id.startswith("OSM/arcade")]
                self.assertTrue(walk, (x, way))
                self.assertLess(max(np.abs(q.z - LOW).max() for q in walk), 0.2, (x, way))

    def test_steps_from_the_ground_go_on_up_to_the_wall(self):
        """Mapped from the paving on to the square: they do not go down again before it."""
        ways = [("st", {"highway": "steps", "incline": "up"}, [(42, 50), (52, 50)]), ("a", {"highway": "footway"}, [(20, 50), (42, 50)]), ("b", {"highway": "footway"}, [(52, 50), (88, 50)])]
        z = floors(solve_window(square(ways=ways), BOX, T.quiet), [(x, 50) for x in (40, 43, 45, 47, 48, 49, 49.7)])
        self.assertGreater(np.diff(z).min(), 0.0, z)

    def test_two_storeys_are_each_as_high_as_their_own_edges_in_any_order(self):
        terrace = ("pavement", 2, R(70, 100))
        for areas in ([HALL, terrace, ("pavement", 1, R(50, 100)), LOWER], [HALL, ("pavement", 1, R(50, 100)), terrace, LOWER]):
            r = solve_window(T.town(HALF, [], areas, ring(1, 50, 100) + ring(2, 70, 100, h=210.0) + [E(0, 50, 0, 50, 100)]), BOX, T.quiet)
            self.flat(r, GRID(50.3, 69.5), HIGH)
            self.flat(r, GRID(70.5, 88), 210.0)

    def test_two_that_share_a_line_each_keep_their_own_height_on_it(self):
        data = T.town(HALF, [], [HALL, ("pavement", 1, R(50, 70)), ("pavement", 1, R(70, 100)), LOWER], ring(1, 50, 70) + ring(1, 70, 100, h=210.0) + [E(0, 50, 0, 50, 100)])
        r = solve_window(data, BOX, T.quiet)
        self.flat(r, GRID(50.3, 69.5), HIGH)
        self.flat(r, GRID(70.5, 88), 210.0)

    def test_a_ramp_on_a_building_slopes(self):
        slope = lambda x: LOW + np.clip(x - 50, 0, 30) * 0.2
        lines = [E(1, 50, 0, 50, 40), E(1, 50, 48, 50, 100), *ring(1, 50, 100, skip="w"), E(1, 50, 39.95, 80, 39.95), E(1, 50, 48.05, 80, 48.05), E(1, 50, 40.01, 80, 40.01, LOW, HIGH), E(1, 50, 47.99, 80, 47.99, LOW, HIGH), E(0, 50, 40, 50, 48, LOW)]
        data = T.town(HALF, [], [HALL, LOWER, ("pavement", 1, R(50, 100, 0, 40)), ("road", 1, R(50, 80, 40, 48)), ("pavement", 1, R(50, 100, 48, 100)), ("road", 1, R(80, 100, 40, 48))], lines)
        x = np.arange(51, 86, 3.0)
        r = solve_window(data, BOX, T.quiet)
        self.assertLess(np.abs(floors(r, [(v, 44) for v in x]) - slope(x)).max(), 0.35)
        self.flat(r, [(60, 30), (60, 60)], HIGH)

    def test_the_ground_at_the_wall_is_not_as_high_as_a_line_at_its_top(self):
        """The line at the wall is filed on the ground's level, on a slope with nothing else to say so."""
        r = solve_window(square(lidar=lambda x, y: np.where(x < 50, LOW + 0.02 * y, 215.0)), BOX, T.quiet)
        self.assertLess(max(abs(floors(r, [(x, y)])[0] - LOW - 0.02 * y) for x in (48.5, 49.3, 49.8) for y in range(15, 86, 7)), 0.12)

    def test_a_deck_is_joined_only_where_the_roof_beside_it_is_as_high(self):
        """A lane 1.1 m wide between a bridge at 206 and a roof that comes up to it at one end,
        and is 3 m lower along most of it: no part of the deck. Nor where the ground's level has a
        line at the top of the wall there: a roof is as high as its own edges."""
        for low, joined, top in ((203.0, False, []), (HIGH, True, []), (203.0, False, [E(0, 58.9, 0, 58.9, 100)])):
            for turn in (lambda y: y, lambda y: 100 - y):
                side = [E(1, x, turn(a), x, turn(b), p, q) for x in (30, 58.9) for a, b, p, q in ((0, 30, HIGH, HIGH), (30, 45, HIGH, low), (45, 100, low, low))]
                data = T.town(lambda x, y: np.where((x > 30) & (x < 58.9), 215.0, LOW), [("b", {"highway": "service", "bridge": "yes", "layer": "1"}, [(64, 0), (64, 100)])],
                              [("building", 0, R(30, 58.9)), ("road", 1, R(60, 68)), ("pavement", 1, R(30, 58.9))],
                              side + [E(1, 30, turn(0), 58.9, turn(0), HIGH), E(1, 30, turn(100), 58.9, turn(100), low)] + [E(1, x, 0, x, 100) for x in (60, 68)] + top)
                w = Work(data, BOX)
                for stage in (evidence, plan, transport, surfaces):
                    stage(w)
                self.assertEqual([p.contains(shapely.Point(59.4, y)) for _, p in w.decks for y in (50, turn(70))], [joined] * 2, (low, turn(0)))

    def test_a_deck_is_joined_to_ground_the_survey_has_as_high_whatever_lidar_has_there(self):
        """The same lane beside open ground, at whose brink LiDAR has what is 3 m below: the
        survey's lines there say which it is, all of them."""
        low = HIGH - 3
        side = lambda level, x, z: E(level, x, 0, x, 85, z)
        round_ = [(58.9, 0), (58.9, 85), (100, 85), (100, 100), (30, 100), (30, 0)]
        ground = [("pavement", 0, round_)]
        brink = lambda x, y: np.where((x > 58.9) & (y < 85), LOW, np.where((x > 50) & (y < 60), low, HIGH))
        cases = (("as high", ground, [side(0, 58.9, HIGH)], True), ("lower", ground, [side(0, 58.9, low)], False), ("both", ground, [side(0, 58.9, HIGH), side(0, 58.95, low)], False),
                 ("nothing surveyed", ground, [], False))
        for name, areas, lines, joined in cases:
            data = T.town(brink, [("b", {"highway": "service", "bridge": "yes", "layer": "1"}, [(64, 0), (64, 100)])], [("road", 1, R(60, 68)), *areas], lines + [E(1, x, 0, x, 100) for x in (60, 68)])
            w = Work(data, BOX)
            for stage in (evidence, plan, transport, surfaces):
                stage(w)
            self.assertEqual([p.contains(shapely.Point(59.4, y)) for _, p in w.decks for y in (25, 40)], [joined] * 2, name)

    def test_land_that_nothing_says_the_height_of_takes_none_from_what_it_touches(self):
        land = Land.__new__(Land)
        land.known = {0: {(1.0, 1.0): 200.0}, 1: {(1.0, 1.0): np.nan}, 2: {(1.0, 1.0): 200.01}}
        land.meet()
        self.assertAlmostEqual(land.known[0][1.0, 1.0], 200.005)
        self.assertTrue(np.isnan(land.known[1][1.0, 1.0]))


def upright(mesh, line, step=0.25, clear=2.0):
    """Where a face stands across a way: [(m along it, height)]. Between two places on it 1 m
    apart that both have a floor with `clear` over it, within 0.6 m of one height, one goes
    through at 1 m over the floor. And how many such pairs there are, blocked or not."""
    t = np.asarray(mesh.t, float)
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    n = np.cross(b - a, c - a)
    flat = np.abs(n[:, 2]) > 0.5 * np.linalg.norm(n, axis=1)

    def free(x, y):
        d = n[:, 2] + (n[:, 2] == 0)
        u = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (y - a[:, 1])) / d
        v = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (x - a[:, 0]) * (b[:, 1] - a[:, 1])) / d
        on = (np.abs(n[:, 2]) > 1e-9) & (u >= 0) & (v >= 0) & (u + v <= 1)
        z = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
        every = np.sort(z[on])
        return [h for h in z[on & flat] if not ((every > h + 0.01) & (every < h + clear)).any()]

    def through(p, q):
        d, s = q - p, p - a
        h = np.cross(d, c - a)
        det = ((b - a) * h).sum(1)
        det = np.where(np.abs(det) < 1e-12, np.inf, det)
        k = np.cross(s, b - a)
        u, v, w = (s * h).sum(1) / det, (k @ d) / det, ((c - a) * k).sum(1) / det
        return bool((np.isfinite(det) & (u >= 0) & (v >= 0) & (u + v <= 1) & (w >= 0) & (w <= 1)).any())
    found, pairs = [], 0
    for s in np.arange(0.1, line.length - 1, step):
        p, q = (np.array(line.interpolate(v).coords[0]) + 0.0017 for v in (s, s + 1))
        for h, g in ((h, g) for h in free(*p) for g in free(*q) if abs(h - g) < 0.6):
            pairs += 1
            if through(np.r_[p, h + 1], np.r_[q, g + 1]):
                found.append((round(float(s), 2), round(float(h), 2)))
    return found, pairs


COVERS = ({"highway": "footway", "covered": "yes", "layer": "-1"}, {"highway": "footway", "covered": "yes"}, {"highway": "footway", "tunnel": "building_passage"}, {"highway": "footway"})


def gone_under(corner, other=HIGH, back=HIGH, tags=COVERS[0], both=True):
    """A walk through under the roof of a hall, 6 m wide, in line with a paving slab of the roof
    over it, so both end in the same lines, which the survey files on both levels with one height
    a point: `corner` and `other` at the walk's mouth, `back` 20 m in."""
    rim = lambda level: [E(level, 50, 44, 50, 50, corner, other), E(level, 50, 44, 70, 44, corner, back), E(level, 50, 50, 70, 50, other, HIGH), E(level, 70, 44, 100, 44, back, HIGH), E(level, 70, 50, 100, 50)]
    d = T.town(HALF, [("walk", tags, [(40, 47), (100, 47)])], [HALL, LOWER, ("pavement", 1, R(50, 100, 0, 44)), ("pavement", 1, R(50, 100, 44, 50)), ("pavement", 1, R(50, 100, 50, 100)), ("pavement", 0, R(50, 100, 44, 50))],
               [*(l for level in ((0, 1) if both else (1,)) for l in rim(level)), E(1, 50, 0, 50, 44), E(1, 50, 50, 50, 100), *ring(1, 50, 100, skip="w")])
    for l in d["lines"]:
        l["pts"] = l["pts"][[0, -1]]
    return d


class CoveredWays(Built):
    """No upright face stands across a covered way that is free on both sides of it."""

    def clear(self, data, msg, line=((45, 47), (88, 47)), floor=LOW, least=100):
        r = solve_window(data, BOX, T.quiet)
        for off in (-1.5, 0, 1.5):
            line_ = shapely.LineString(line).parallel_offset(abs(off), "left" if off > 0 else "right") if off else shapely.LineString(line)
            found, pairs = upright(r.mesh, line_)
            self.assertEqual(found, [], (msg, off))
            self.assertGreater(pairs, least, (msg, off))
            for p, v in zip(at := [line_.interpolate(s).coords[0] for s in np.arange(1, line_.length, 3)], stacks(r, at)):
                self.assertAlmostEqual(v[-1], floor, delta=0.35, msg=(msg, p, v))
        return r

    def test_a_wall_across_one_is_seen(self):
        """(The measure itself: a face 0.3 m thick from floor to roof, and one beside the way.)"""
        q = lambda *p: [np.array([p[0], p[1], p[2]], float), np.array([p[0], p[2], p[3]], float)]
        level = lambda z: q((0, -3, z), (20, -3, z), (20, 3, z), (0, 3, z))
        wall = lambda x, y0, y1: [t for v in (x, x + 0.3) for t in q((v, y0, 0), (v, y1, 0), (v, y1, 4), (v, y0, 4))]
        way = shapely.LineString([(0, 0.01), (20, 0.01)])
        for faces_, blocked in ((wall(10, -3, 2), True), (wall(10, 1, 3), False), ([], False)):
            self.assertEqual(bool(upright(mock.Mock(t=level(0) + level(4) + faces_), way)[0]), blocked)

    def test_a_corner_as_low_as_the_walk_under_it_puts_no_wall_across_it(self):
        for heights in ((LOW, HIGH), (HIGH, LOW), (LOW + 1.2, HIGH), (LOW + 3.4, HIGH), (LOW, LOW), (LOW, HIGH, LOW)):
            r = self.clear(gone_under(*heights), heights)
            self.both(r, [(x, y) for x in (50.4, 51, 53, 60, 69, 75) for y in (44.5, 47, 49.5)], LOW, HIGH, heights, off=0.35)

    def test_whatever_the_map_says_of_the_cover(self):
        for tags in COVERS:
            r = self.clear(gone_under(LOW, tags=tags), tags)
            self.both(r, [(x, 47) for x in (50.4, 53, 60, 75, 87)], LOW, HIGH, tags, off=0.35)

    def test_one_with_low_ground_all_round_is_one_with_that_ground(self):
        """No wall at its end, so nothing else told of the ground there makes a step at it. With
        higher ground at its other end it has one there."""
        for high in (False, True):
            d = gone_under(LOW)
            if high:
                y, x = np.mgrid[0:d["lidar"]["z"].shape[0], 0:d["lidar"]["z"].shape[1]]
                d["lidar"]["z"][(x + d["lidar"]["x0"] < 50) & (y + d["lidar"]["y0"] < 45)] = HIGH
            w = Work(d, BOX)
            for stage in (evidence, plan, transport, surfaces, fill.land):
                stage(w)
            of = [[k for k, g in enumerate(w.regions) if g.contains(shapely.Point(x, 47.5))] for x in (48, 55)]
            self.assertEqual(of[0] == of[1], not high, (high, of))

    def test_nor_do_lines_at_the_top_of_its_wall_bend_the_ground_before_it(self):
        r = self.clear(gone_under(LOW + 2.5, LOW + 2.4), "between")
        self.flat(r, [(x, y) for x in (46, 48, 49, 49.7) for y in (43, 45, 47, 49, 51)], LOW, 0.2)

    def test_the_way_in_is_enough_where_the_ground_climbs_round_the_building(self):
        """Nothing surveyed of the floor, and the open ground before it is one with the roof
        further on: what is open just before it is its way in. Not where that is as high."""
        def place(tags, before=LOW):
            all_ = R(50, 100, 25, 75)
            return T.town(lambda x, y: np.where(x < 50, before, HIGH), [("through", tags, [(22, 50), (100, 50)])], [("building", 0, all_), ("pavement", 1, all_), ("pavement", 0, R(50, 100, 40, 60))], ring(1, 50, 100, 25, 75))
        for tags in COVERS:
            r = self.clear(place(tags), tags, line=((45, 50), (88, 50)))
            self.both(r, [(x, y) for x in (52, 60, 75, 87) for y in (42, 50, 58)], LOW, HIGH, tags)
        r = solve_window(place(COVERS[1], HIGH - 0.5), BOX, T.quiet)
        self.flat(r, [(x, 50) for x in (55, 70, 85)], HIGH, 0.3)
        # (And with a street on the roof, and a cellar's roof level with the ground before it.)
        all_, road = R(50, 100, 25, 75), lambda a, b: R(66, 74, a, b)
        way = lambda i, a, b: (i, {"highway": "service"}, [(70, a), (70, b)])
        for tags in COVERS[:3]:
            data = T.town(lambda x, y: np.where(x < 50, LOW + 2 * np.clip((40 - x) / 12, 0, 1) * (y > 30), HIGH), [way("top", 0, 25), way("deck", 25, 75), way("on", 75, 100), ("through", tags, [(22, 50), (100, 50)])],
                          [("building", 0, all_), ("pavement", 1, all_), ("road", 1, road(25, 75)), ("road", 0, road(0, 25)), ("road", 0, road(75, 100)), ("pavement", 0, R(50, 100, 40, 60)), ("building", 0, R(12, 30, 5, 20)), ("pavement", 1, R(12, 30, 5, 20))],
                          [("transport edge", "1", 1, (x, 25, x, 75, HIGH)) for x in (50, 66, 74, 100)] + [("transport edge", "1", 1, (50, y, 100, y, HIGH)) for y in (25, 75)] + ring(1, 12, 30, 5, 20, h=LOW) + [E(0, 24, 49, 24, 51, LOW + 2)])
            self.clear(data, (tags, "street"), line=((45, 50), (62, 50)), least=30)


class UnderAStreet(Built):
    """A street's deck on the roof, over a floor the survey has under both."""

    def test_the_street_is_as_high_as_it_is_not_as_the_square_it_runs_through(self):
        """0.6 m below the square's edges: the square's slab ends where the street's deck begins."""
        data = T.town(lambda x, y: np.where((x > 50) & (x < 74), HIGH, LOW), [("top", {"highway": "service", "layer": "1", "bridge": "yes"}, [(62, 0), (62, 100)])],
                      [("building", 0, R(50, 74)), ("pavement", 1, R(50, 74)), ("road", 1, R(58, 66)), ("pavement", 0, R(30, 86))], ring(1, 50, 74, h=HIGH + 0.6) + [E(1, x, 0, x, 100) for x in (58, 66)] + [E(0, x, 0, x, 100, LOW) for x in (30, 86)])
        r = solve_window(data, BOX, T.quiet)
        self.both(r, [(x, y) for x in (59, 62, 65) for y in (20, 50, 80)], LOW, HIGH)
        self.both(r, [(x, y) for x in (52, 55, 69, 72) for y in (20, 50, 80)], LOW, HIGH + 0.6)

    def test_a_height_told_of_a_way_below_does_not_lift_the_surveys_floor(self):
        """A subway through the hall whose one told height, off a line beside its way in, is 2 m
        too high: the paving under the deck is one floor with what is beside it. (The roof of a
        cellar, level with the ground, makes that ground one with what is on a building.)"""
        all_, road = R(50, 100, 25, 75), lambda a, b: R(66, 74, a, b)
        way = lambda i, a, b: (i, {"highway": "service"}, [(70, a), (70, b)])
        data = T.town(lambda x, y: np.where(x < 50, LOW, HIGH), [way("top", 0, 25), way("deck", 25, 75), way("on", 75, 100), ("sub", {"highway": "footway", "tunnel": "yes", "layer": "-1"}, [(22, 50), (100, 50)])],
                      [("building", 0, all_), ("pavement", 1, all_), ("road", 1, road(25, 75)), ("road", 0, road(0, 25)), ("road", 0, road(75, 100)), ("pavement", 0, R(50, 100, 40, 60)), ("building", 0, R(12, 30, 5, 20)), ("pavement", 1, R(12, 30, 5, 20))],
                      [("transport edge", "1", 1, (x, 25, x, 75, HIGH)) for x in (50, 66, 74, 100)] + [("transport edge", "1", 1, (50, y, 100, y, HIGH)) for y in (25, 75)] + ring(1, 12, 30, 5, 20, h=LOW)
                      + [E(0, 40, 51, 44, 51, LOW + 2), E(0, 50, 0, 50, 25), E(0, 50, 75, 50, 100), E(0, 50, 40, 50, 60, LOW)])
        with mock.patch.object(fill, "Land", wraps=Land) as made:
            r = solve_window(data, BOX, T.quiet)
        self.assertTrue(any(g.contains(shapely.Point(70, 50)) and f(np.array([[70.0, 50.0]]))[0] > LOW + 1.5 for g, f, *_ in made.call_args.kwargs["pins"][:1]))  # (it is told, and wrong)
        self.both(r, [(x, y) for x in (62, 68, 70, 73, 77) for y in (43, 50, 57)], LOW, HIGH)


class Heights(unittest.TestCase):
    """`corridors.raised` by itself."""

    def at(self, areas, lines, points, ways=()):
        """The height at each point where it is solid up to what is on the building; NaN elsewhere."""
        out = np.full(len(points), np.nan)
        for g, f in C.raised(T.town(HALF, list(ways), areas, lines))[0]:
            k = shapely.intersects_xy(g, *np.array(points, float).T)
            out[k] = f(np.array(points, float)[k])
        return out

    def test_which_lines_say_how_high_it_is(self):
        base, p = [HALL, ("pavement", 1, R(50, 100)), LOWER], [(55, 50), (75, 50), (95, 50)]
        own = ring(1, 50, 100)
        cases = (("its own, not the foot of its wall", own + [E(2, 50, 0, 50, 100, 230.0)], HIGH), ("not the eaves of a house at its side", own[:1] + own[2:] + [E(1, 100, 0, 100, 100, 218.0, kind="building edge")], HIGH),
                 ("a wall's, with no other", ring(1, 50, 100)[:0] + [(("wall", None) + l[2:]) for l in own], HIGH), ("another level's, with no other", ring(2, 50, 100), HIGH), ("one line", [E(1, 50, 0, 50, 100)], HIGH),
                 ("one line, a little bent", [E(1, 50, 0, 50.05, 50), E(1, 50.05, 50, 50, 100)], HIGH))
        for name, lines, z in cases:
            self.assertLess(np.abs(self.at(base, lines, p) - z).max(), 0.05, name)
        self.assertTrue(np.isnan(self.at(base, [E(0, 50, 0, 50, 100)], p)).all())  # (Nothing says.)

    def test_a_corner_that_is_filed_with_the_floor_below_says_nothing_of_it(self):
        """One height at a point of a line filed on both levels: the lower floor's, or one between."""
        base, near = [HALL, ("pavement", 1, R(50, 100)), LOWER], [(50.5, 0.5), (52, 2), (54, 1), (50.5, 8)]
        rest = [E(1, 50, 6, 50, 100), *ring(1, 50, 100, skip="ws"), E(1, 56, 0, 100, 0)]
        for z in (LOW, LOW + 1, LOW + 1.8):
            corner = lambda level: [E(level, 50, 0, 50, 6, z, HIGH), E(level, 50, 0, 56, 0, z, HIGH)]
            data = lambda below: T.town(HALF, [], base, rest + corner(1) + (corner(0) if below else []))
            for below in (True, False):
                d = data(below)
                for l in d["lines"]:  # (as surveyed: its two ends, nothing between)
                    l["pts"] = l["pts"][[0, -1]]
                (_, f), = C.raised(d)[0]
                h = f(np.array(near, float))
                self.assertEqual(np.abs(h - HIGH).max() < 0.05, below, (z, below, h))
                self.assertTrue(below or h[0] < z + 1.5, (z, h))

    def test_a_corner_that_stairs_would_climb_from_is_no_lower_over_a_way_through(self):
        """3 m under its neighbours 6 m away: a flight of stairs can end there. Not where the map
        has a way go through under it."""
        corner = [E(level, 50, 0, *to, HIGH - 3, HIGH) for level in (0, 1) for to in ((50, 6), (56, 0))]
        for tags, flat in (({}, False), ({"covered": "yes"}, True), ({"tunnel": "building_passage"}, True)):
            d = T.town(HALF, [("w", {"highway": "footway", **tags}, [(40, 1), (100, 1)])], [HALL, ("pavement", 1, R(50, 100)), LOWER], corner + [E(1, 50, 6, 50, 100), *ring(1, 50, 100, skip="ws"), E(1, 56, 0, 100, 0)])
            for l in d["lines"]:
                l["pts"] = l["pts"][[0, -1]]
            found = [f for q in C.raised(d) for _, f, *_ in q]
            self.assertTrue(found)
            for f in found:
                self.assertAlmostEqual(f(np.array([[50.5, 0.5]]))[0], HIGH if flat else HIGH - 2.5, delta=0.3, msg=tags)

    def test_a_ramp_whose_foot_is_filed_on_the_ground_too_still_goes_down_to_it(self):
        side = lambda y: E(1, 50, y, 80, y, LOW, HIGH)
        foot = [E(level, 50, 40, 50, 48, LOW) for level in (0, 1)]
        d = T.town(HALF, [], [HALL, LOWER, ("road", 1, R(50, 80, 40, 48))], [side(40), side(48), *foot, E(1, 80, 40, 80, 48)])
        (_, f), = C.raised(d)[0]
        x = np.arange(51, 80, 4.0)
        self.assertLess(np.abs(f(np.column_stack([x, np.full(len(x), 44.0)])) - LOW - 0.2 * (x - 50)).max(), 0.05)

    def test_only_on_a_building_and_at_any_level(self):
        for level in (1, 2, 5):
            for house in (True, False):
                z = self.at([*([HALL] if house else []), ("green", level, R(55, 95, 10, 90)), LOWER], ring(level, 55, 95, 10, 90, h=220.0), [(75, 50)])
                self.assertEqual(bool(np.isfinite(z[0])), house, level)

        # (One that is on it says nothing of one that is not.)
        z = self.at([("building", 0, R(70, 100)), ("pavement", 1, R(70, 100)), ("pavement", 1, R(40, 60)), LOWER], ring(1, 70, 100) + ring(1, 40, 60), [(50, 50), (80, 50)])
        self.assertEqual(np.isfinite(z).tolist(), [False, True])

    def test_a_scrap_of_one_is_none(self):
        for wide, deep, there in ((1.5, 20, False), (2.0, 1.9, False), (5, 5, True)):
            z = self.at([HALL, ("pavement", 1, R(60, 60 + wide, 40, 40 + deep)), LOWER], ring(1, 60, 60 + wide, 40, 40 + deep), [(60.7, 41)])
            self.assertEqual(bool(np.isfinite(z[0])), there, (wide, deep))

    def test_what_goes_under_it_on_the_ground_and_what_does_not(self):
        base, lines, road = [HALL, ("pavement", 1, R(50, 100)), LOWER], ring(1, 50, 100), ("road", 1, R(50, 100, 46, 54))
        street = [(0, 50), (100, 50)]
        cases = (("a street the survey has", [("road", 0, R(50, 100, 46, 54))], [], False), ("a street the map has", [], [("s", {"highway": "service"}, street)], False),
                 ("a street the survey has up here alone", [road], [("s", {"highway": "service"}, street)], True), ("one in a passage under that", [road], [("s", {"highway": "service", "tunnel": "building_passage"}, street)], False),
                 ("a sunk street", [], [("s", {"highway": "service", "tunnel": "yes", "layer": "-1"}, street)], True), ("one a layer up", [], [("s", {"highway": "service", "layer": "1"}, street)], True),
                 ("a mapped bridge", [road], [("s", {"highway": "service", "layer": "1", "bridge": "yes"}, street)], False), ("a metro", [], [("m", {"railway": "subway", "tunnel": "yes", "layer": "-3"}, street)], True))
        for name, areas, ways, solid in cases:
            z = self.at(base + areas, lines + ([E(1, 50, y, 100, y) for y in (46, 54)] if road in areas else []), [(75, 50), (75, 20)], ways)
            self.assertEqual(np.isfinite(z).tolist(), [solid, True], name)


if __name__ == "__main__":
    unittest.main()
