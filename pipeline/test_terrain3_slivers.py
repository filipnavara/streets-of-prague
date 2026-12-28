"""No slivers in the plan (`solve_window`'s `weld`, solid.welded), which is on unless told.

    .venv/bin/python -m unittest test_terrain3_slivers
"""
import collections
import types
import unittest
from unittest import mock

import numpy as np
import shapely

import test_terrain3_build as T
from terrain3 import build as B, fill, plan
from terrain3.solid import WELD, cells, welded
from terrain3_compare.area import digest

width = lambda g: 2 * shapely.maximum_inscribed_circle(g).length


def corners_shared(cs):
    """How often each side of the cells is one: 2 inside, 1 on the window's edge."""
    n = collections.Counter()
    for g in cs:
        for r in (g.exterior, *g.interiors):
            q = [tuple(p) for p in np.round(shapely.get_coordinates(r), 4).tolist()]
            n.update((min(a, b), max(a, b)) for a, b in zip(q[:-1], q[1:]))
    return n


class Welded(unittest.TestCase):
    WINDOW = shapely.box(0, 0, 10, 10)

    def cut(self, *lines, weld=WELD):
        cs = cells([shapely.LineString(l) for l in lines], self.WINDOW)
        return welded(cs, weld)[0] if weld else cs

    def test_two_lines_a_centimetre_apart_leave_no_sliver(self):
        lines = [(3.3, 0), (3.3, 10)], [(3.31, 0), (3.31, 10)]
        with_, without = self.cut(*lines), self.cut(*lines, weld=0.0)
        self.assertLess(min(map(width, without)), WELD)
        self.assertGreater(min(map(width, with_)), WELD)
        self.assertEqual(len(without) - len(with_), 4)  # (one in each row of the grid)
        self.assertAlmostEqual(sum(g.area for g in with_), 100, places=6)

    def test_cells_beside_a_welded_one_still_share_its_corners(self):
        """The slivers of a line that crosses another at a small angle, with a line across them all."""
        cs = self.cut([(0, 4.0), (10, 4.03)], [(0, 4.01), (10, 4.01)], [(6.2, 0), (6.2, 10)])
        n = corners_shared(cs)
        rim = {e for e, k in n.items() if k == 1}
        self.assertEqual(set(n.values()), {1, 2})
        for a, b in rim:
            self.assertTrue(a[0] == b[0] in (0, 10) or a[1] == b[1] in (0, 10), (a, b))

    def test_a_strip_as_wide_as_the_bound_or_wider_stays(self):
        for w in (0.02, 0.03, 0.05):
            lines = [(3.3, 0), (3.3, 10)], [(3.3 + w, 0), (3.3 + w, 10)]
            self.assertEqual(len(self.cut(*lines)), len(self.cut(*lines, weld=0.0)), w)

    def test_it_goes_to_the_cell_it_has_the_longest_border_with(self):
        long, short, thin = shapely.box(0, 0, 4, 2), shapely.Polygon([(0, 2.01), (2, 2.01), (2, 4), (0, 4)]), shapely.Polygon([(0, 2), (4, 2), (4, 2.01), (2, 2.01), (0, 2.01)])
        for order in ((long, short, thin), (thin, short, long)):
            got = welded(list(order))[0]
            self.assertEqual(sorted(round(g.area, 4) for g in got), sorted([round(long.area + thin.area, 4), round(short.area, 4)]))

    def test_but_to_one_in_the_same_surface_before_that(self):
        """87_73: the last centimetre of a track's surface, longer beside the land than beside the track."""
        track, land, thin = shapely.box(0, 0, 2, 2), shapely.box(0, 2.01, 4, 4), shapely.Polygon([(0, 2), (2, 2), (4, 2), (4, 2.01), (0, 2.01)])
        whose = lambda points: [("track",) if p.y < 2.01 else () for p in points]
        self.assertAlmostEqual(welded([track, land, thin])[0][1].area, land.area + thin.area, places=6)
        self.assertAlmostEqual(welded([track, land, thin], whose=whose)[0][0].area, track.area + thin.area, places=6)

    def test_slivers_side_by_side_go_to_one_cell_and_never_join_two(self):
        a, s1, s2, b = shapely.box(0, 0, 2, 5), shapely.box(2, 0, 2.01, 5), shapely.box(2.01, 0, 2.02, 5), shapely.box(2.02, 0, 4, 5)
        got = welded([a, s1, s2, b])[0]
        self.assertEqual(len(got), 2)
        self.assertAlmostEqual(sum(g.area for g in got), 20, places=6)
        self.assertLess(max(g.area for g in got), 10.2)

    def test_a_sliver_alone_stays(self):
        self.assertEqual(len(welded([shapely.box(0, 0, 0.01, 5)])[0]), 1)
        self.assertEqual(welded([]), ([], []))

    def test_a_strip_under_the_bound_goes_though_wider_than_the_plans_precision(self):
        a, b = shapely.box(0, 0, 2, 5), lambda w: shapely.box(2 + w, 0, 4, 5)
        for w, n in ((0.012, 2), (0.018, 2), (0.021, 3)):
            self.assertEqual(len(welded([a, shapely.box(2, 0, 2 + w, 5), b(w)])[0]), n, w)

    def test_slivers_that_touch_a_cell_only_with_a_corner_between_them_are_not_one_part(self):
        """What joined would be two parts stays as it was: a cell is one polygon."""
        whole, near, off = shapely.box(0, 0, 2, 2), shapely.box(2, 0, 2.01, 2), shapely.box(5, 5, 5.01, 7)
        with mock.patch.object(shapely, "coverage_union_all", lambda gs: shapely.union_all([*gs, off])):
            self.assertEqual([g.geom_type for g in welded([whole, near])[0]], ["Polygon", "Polygon"])

    def test_beside_each_cell_it_gives_the_cell_without_what_it_took_in(self):
        a, thin, b = shapely.box(0, 0, 2, 5), shapely.box(2, 0, 2.01, 5), shapely.box(2.01, 0, 3, 4)
        now, was = welded([a, thin, b])
        self.assertEqual(len(now), 2)
        self.assertIs(was[0], a)
        self.assertGreater(now[0].area, a.area)
        self.assertIs(was[1], b)
        self.assertIs(now[1], b)


def doubled():
    """`avenue`, with a pavement and a green whose edges are a centimetre apart."""
    data = T.avenue(lidar=200.0)
    data["areas"].append({"kind": "green", "level": 0, "rings": [np.array([[20, 70.31], [80, 70.31], [80, 80], [20, 80], [20, 70.31]], float)]})
    data["areas"].append({"kind": "pavement", "level": 0, "rings": [np.array([[20, 62], [80, 62], [80, 70.3], [20, 70.3], [20, 62]], float)]})
    return data


class Solve(unittest.TestCase):
    def test_a_streets_last_centimetre_stays_its_own(self):
        """`avenue`, 12 m wide, cut a centimetre inside its edge."""
        data = doubled()
        for y in (44.01, 55.99):
            data["areas"].append({"kind": "green", "level": 0, "rings": [np.array([[0, y], [100, y], [100, 50], [0, 50], [0, y]], float)]})
        r = B.solve_window(data, T.BOX, T.quiet, weld=True)
        t, own = np.array(r.mesh.t), np.array(r.mesh.owner, object)
        street = shapely.union_all(shapely.polygons(t[[o.startswith("road/") for o in own]][:, :, :2]))
        self.assertAlmostEqual(street.intersection(shapely.box(12, 40, 88, 60)).area, 76 * 12, delta=0.02)

    def test_a_cell_that_takes_in_a_sliver_is_decided_where_it_was(self):
        """52_55: a corner more moved the middle of a street's cell, by which `lie` takes one street
        of two, and the street went 1.1 m down; and its patch is that of its own middle too."""
        data, seen = doubled(), {}
        for y in (44.01, 55.99):
            data["areas"].append({"kind": "green", "level": 0, "rings": [np.array([[0, y], [100, y], [100, 50], [0, 50], [0, y]], float)]})
        lie = fill.lie
        for weld in (False, True):
            def told(w, s, xy, face, middle=None):
                seen.setdefault(weld, set()).add((*np.round(xy.mean(0) if middle is None else middle, 6), face))
                return lie(w, s, xy, face, middle)
            with mock.patch.object(fill, "lie", told):
                B.solve_window(data, T.BOX, T.quiet, weld=weld)
        self.assertLess(len(seen[True]), len(seen[False]))
        self.assertLessEqual(seen[True], seen[False])

    def test_a_cells_surfaces_are_those_where_it_was(self):
        """Told that a cell on the grass was one on the street before, it is the street's."""
        at = lambda cs, x, y: next(k for k, g in enumerate(cs) if shapely.contains_xy(g, x, y))

        def moved(cs, *_):
            was = list(cs)
            was[at(cs, 31.3, 64.4)] = cs[at(cs, 31.3, 51.4)]
            return cs, was
        owner = {}
        for name, how in (("as it is", lambda cs, *_: (cs, cs)), ("moved", moved)):
            with mock.patch.object(fill, "welded", how):
                r = B.solve_window(T.avenue(lidar=200.0), T.BOX, T.quiet, weld=True)
            t = np.array(r.mesh.t)
            owner[name] = {o.split("/")[0] for o, g, l in zip(r.mesh.owner, shapely.polygons(t[:, :, :2]), r.mesh.level) if l is not None and shapely.contains_xy(g, 31.3, 64.4)}
        self.assertEqual(owner, {"as it is": {"land"}, "moved": {"road"}})

    def test_a_street_is_read_on_the_side_of_the_middle_it_is_given(self):
        asked = []
        s = types.SimpleNamespace(kind="road", reached=lambda *a: None, at=lambda xy: np.full(len(xy), 200.0), on_side=lambda xy, middle, *a: asked.append(tuple(middle)) or np.full(len(xy), 200.0))
        w = types.SimpleNamespace(two={id(s): True}, faces=types.SimpleNamespace(height=lambda face, p: np.full(len(p), 209.0)))
        xy = np.array([[0.0, 0], [4, 0], [4, 2], [0, 2]])
        with mock.patch.object(plan, "ahead", lambda w, s, xy, face: np.zeros((2, len(xy)))):
            plan.lie(w, s, xy, 0), plan.lie(w, s, xy, 0, np.array([1.0, 1.5]))
        self.assertEqual(asked, [(2.0, 1.0), (1.0, 1.5)])

    def test_it_is_on_unless_told_and_leaves_no_sliver(self):
        plain, off, on = B.solve_window(doubled(), T.BOX, T.quiet), B.solve_window(doubled(), T.BOX, T.quiet, weld=False), B.solve_window(doubled(), T.BOX, T.quiet, weld=True)
        self.assertEqual(digest(plain), digest(on))  # (on unless told)
        self.assertEqual((plain.weld, off.weld, on.weld), (True, False, True))
        self.assertLess(min(map(width, off.cells)), WELD)
        self.assertGreaterEqual(min(map(width, on.cells)), WELD - 1e-6)


if __name__ == "__main__":
    unittest.main()
