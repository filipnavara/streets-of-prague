"""A street that turns back beside itself on another level (terrain3/solid.py `Surface.reached`,
terrain3/plan.py `goes_on`, `lie`): its paving is as high as the street it goes on to, not as the
one over the wall that happens to be nearer.

Run: python -m unittest test_terrain3_turns"""
import types
import unittest

import numpy as np
import shapely

import terrain3.build as B
import test_terrain3_build as T
from terrain3 import plan
from terrain3.corridors import SAME
from terrain3.plan import OFF_LINE, OUT_OF_LANE, goes_on
from terrain3.solid import Surface

LOW, HIGH = 200.0, 204.0


def ramp(wall=1.0):
    """A street in at the west on y = 29, round at the east end and back on y = 37.5, by then 4 m up. Its
    lower side is wide: paved up to the wall at y = 35, nearer to the upper line than to its own."""
    x = np.r_[np.arange(0, 86, 5.0)]
    low, high = np.interp(x, [0, 40, 85], [200, 200, 202.0]), np.interp(x, [0, 40, 85], [204, 204, 202.0])
    side = lambda k, y, z, on=x: {"sort": "1", "id": f"edge/{k}", "kind": "transport edge", "level": 0, "pts": np.column_stack([on, np.full(len(on), float(y)), z])}
    ring = [[0, 26], [94, 26], [94, 40], [0, 40], [0, 35 + wall], [85, 35 + wall], [85, 35], [0, 35], [0, 26]]
    gy, gx = np.mgrid[0:101, 0:101].astype(float)
    z = np.where(gy < 35.5, np.interp(gx, [0, 40, 85], [200, 200, 202.0]), np.interp(gx, [0, 40, 85], [204, 204, 202.0]))
    way = np.array([[0.0, 29], [40, 29], [85, 29], [89, 31], [89, 35.5], [85, 37.5], [40, 37.5], [0, 37.5]])
    return {"rails": [], "lines": [side("a", 26, low), side("b", 35, low), side("c", 35 + wall, high), side("d", 40, high)],
            "areas": [{"kind": "road", "level": 0, "rings": [np.array(ring, float)]}],
            "ways": [{"id": "OSM/up", "tags": {"highway": "service"}, "pts": way[:4]}, {"id": "OSM/turn", "tags": {"highway": "service"}, "pts": way[3:5]}, {"id": "OSM/back", "tags": {"highway": "service"}, "pts": way[4:]}],
            "lidar": {"x0": 0, "y0": 0, "z": z}, "manifest": {}}


def floor(r, x, y):
    t = np.array([q for q, l in zip(r.mesh.t, r.mesh.level) if l is not None])
    k = shapely.intersects_xy(shapely.polygons(t[:, :, :2]), x, y)
    return [float(np.mean(q[:, 2])) for q in t[k]]


class Street:
    """A straight level street along y = `y`."""
    def __init__(self, y, z, sheet=10.0):
        line = shapely.LineString([(0, y), (100, y)])
        self.c = types.SimpleNamespace(line=line, at=lambda s: np.column_stack([np.atleast_1d(s), np.full(len(np.atleast_1d(s)), float(y))]),
                                       locate=lambda p: (np.asarray(p, float)[:, 0], y - np.asarray(p, float)[:, 1], np.abs(np.asarray(p, float)[:, 1] - y)), free=lambda s: 4.2)
        self.bed, self.z, self.h, self.f = 0.0, z, np.zeros(4), np.zeros(0)
        self.need = {"sheet": sheet, "beside": 1.6, "depth": 1.2, "room": 4.8, "high": 4.2}

    def running(self, s, t=0.0):
        return np.full(len(np.atleast_1d(s)), self.z)


class Reached(unittest.TestCase):
    def take(self, *streets, at=34.0, paved=lambda p: p[1] < 35, most=7.0):
        return Surface("road/x", list(streets), 0, "street").reached(np.array([50.0, at]), paved, most)

    def test_the_one_its_ground_goes_on_to(self):
        self.assertEqual(self.take(Street(37, HIGH), Street(30, LOW)), 1)

    def test_the_nearest_where_the_ground_goes_on_to_it(self):
        self.assertIsNone(self.take(Street(37, HIGH), Street(30, LOW), paved=lambda p: True))

    def test_the_nearest_where_it_goes_on_to_none(self):
        self.assertIsNone(self.take(Street(37, HIGH), Street(30, LOW), paved=lambda p: False))

    def test_the_nearest_on_its_own_bed(self):
        self.assertIsNone(self.take(Street(35.5, HIGH), Street(30, LOW)))

    def test_no_other_on_the_same_level(self):
        # (Two carriageways with an island between, a metre apart: beside such a cell the next is
        # blended of both, and a cell of one alone is a step in the street: 58_60 had 19 m of it.)
        self.assertIsNone(self.take(Street(37, LOW + SAME - 0.01), Street(30, LOW)))
        self.assertEqual(self.take(Street(37, LOW + SAME + 0.01), Street(30, LOW)), 1)

    def test_the_nearest_that_it_goes_on_to_decides(self):
        # (That one is as high as the one over the wall: nothing says otherwise.)
        self.assertIsNone(self.take(Street(37, HIGH), Street(30.5, HIGH), Street(29, LOW)))

    def test_none_too_far_off_to_say(self):
        self.assertIsNone(self.take(Street(37, HIGH), Street(26, LOW)))
        self.assertEqual(self.take(Street(37, HIGH), Street(26, LOW), most=9.0), 1)

    def test_on_side_takes_it_for_the_nearest(self):
        s = Surface("road/x", [Street(37, HIGH), Street(30, LOW)], 0, "street")
        xy = np.array([[50.0, 34], [51, 34.5]])
        np.testing.assert_allclose(s.on_side(xy, xy[0]), HIGH)
        np.testing.assert_allclose(s.on_side(xy, xy[0], first=1), LOW)


class GoesOn(unittest.TestCase):
    PAVED = shapely.box(0, 0, 10, 10)

    def test_inside(self):
        self.assertTrue(goes_on(self.PAVED, (1, 1), (9, 9)))

    def test_over_a_gap(self):
        self.assertFalse(goes_on(shapely.union(self.PAVED, shapely.box(10.5, 0, 20, 10)), (5, 5), (15, 5)))

    def test_a_line_a_little_off_its_paving(self):
        self.assertTrue(goes_on(self.PAVED, (5, 5), (10 + OFF_LINE - 0.1, 5)))
        self.assertFalse(goes_on(self.PAVED, (5, 5), (10 + OFF_LINE + 0.1, 5)))


class Solve(unittest.TestCase):
    def test_the_paving_under_the_wall_is_the_lower_streets(self):
        for wall in (0.4, 1.0):  # (a wall's own thickness, or a strip of land)
            r = B.solve_window(ramp(wall), [[2, 2, 98, 98]], T.quiet)
            for x in (6, 16, 26):
                self.assertLess(max(floor(r, x + 0.3, 34.6)), LOW + 0.5, (wall, x))
                self.assertGreater(min(floor(r, x + 0.3, 37.4)), HIGH - 0.5, (wall, x))

    def test_where_lidar_has_nothing_too(self):
        # (A building's outline over it: `lie` has no ground seen there to go by.)
        data = ramp()
        data["areas"].append({"kind": "building", "level": 1, "rings": [np.array([[4, 27], [28, 27], [28, 39.5], [4, 39.5], [4, 27]], float)]})
        r = B.solve_window(data, [[2, 2, 98, 98]], T.quiet)
        self.assertLess(max(floor(r, 16.3, 34.6)), LOW + 0.5)

    def test_what_is_asked(self):
        w = types.SimpleNamespace(two={}, paved={}, vague=shapely.Polygon(), faces=types.SimpleNamespace(height=lambda f, p: np.full(len(p), np.nan), shapes=[shapely.box(0, 0, 100, 100)]), outside={})
        s = Surface("road/x", [Street(37, HIGH), Street(30, LOW)], 0, "street")
        w.two[id(s)], w.paved[id(s)] = True, shapely.union(shapely.box(0, 25, 100, 35), shapely.box(0, 36, 100, 40))
        xy = np.array([[50.0, 34], [51, 34], [51, 34.5]])
        np.testing.assert_allclose(plan.lie(w, s, xy, 0), LOW)
        w.two[id(s)] = False  # (one level: read as before)
        self.assertGreater(plan.lie(w, s, xy, 0).min(), LOW + 1)
        self.assertEqual(OUT_OF_LANE[1], 7.0)

    def test_a_street_counts_to_where_its_own_height_does(self):
        # (The street the cell's ground goes on to, a hair nearer and a hair further than OUT_OF_LANE's end.)
        middle, xy = np.array([50.0, 34]), np.array([[50.0, 34], [51, 34], [51, 34.5]])
        for off, want in ((OUT_OF_LANE[1] - 0.05, LOW), (OUT_OF_LANE[1] + 0.05, HIGH)):
            s = Surface("road/x", [Street(37, HIGH), Street(34 - off, LOW)], 0, "street")
            self.assertLess(off + 0.05, s.members[1].need["sheet"])  # (or its reach is the limit, and not this)
            w = types.SimpleNamespace(two={id(s): True}, paved={id(s): shapely.union(shapely.box(0, 20, 100, 35), shapely.box(0, 36, 100, 40))}, vague=shapely.Polygon(),
                                      faces=types.SimpleNamespace(height=lambda f, p: np.full(len(p), np.nan), shapes=[shapely.box(0, 0, 100, 100)]), outside={})
            np.testing.assert_allclose(plan.lie(w, s, xy, 0, middle), want, err_msg=f"{off} m")


if __name__ == "__main__":
    unittest.main()
