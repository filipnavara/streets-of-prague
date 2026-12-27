"""What the stages hand on, tile by tile and from outside (terrain3/evidence.py, plan.py, fill.py): `fixed`,
a route's reason, decks counted in one tile, the corridors past the window, times.

    .venv/bin/python -m unittest test_terrain3_gaps
"""
import inspect
import unittest
from unittest import mock

import numpy as np
import shapely

import test_terrain3_build as T
from terrain3 import afoot as F, build as B, fill as FI, plan as PL
from terrain3.corridors import fall
from terrain3.solid import Surface
from test_terrain3_stages import hall, staged, told

F_PLATFORMS, F_SUBWAYS = F.platforms, F.subways


class Fix:
    """What `solve_window(fixed=)` asks: every strip's knots on another phase, one height given."""
    def shifts(self, c, shape):
        return {"shift": 1.25, "cshift": 2.5 if shape[1] else 0.0}

    def values(self, found, strips):
        return {strips[0].base + 3: 201.5}


class Gaps(unittest.TestCase):
    S, N = shapely.box(10, 10, 90, 40), shapely.box(10, 40, 90, 90)

    def test_heights_given_from_outside_are_kept(self):
        """`fixed` reaches the strips (their knots' phase) and the fit (the values)."""
        r, free = B.solve_window(T.crossing(), T.BOX, T.quiet, fixed=Fix()), B.solve_window(T.crossing(), T.BOX, T.quiet)
        self.assertEqual({s.shift for s in r.strips}, {1.25})
        self.assertEqual({s.shift for s in free.strips}, {0.0})
        self.assertEqual((r.fit["fixed"], float(r.z[r.strips[0].base + 3])), (1, 201.5))

    def test_what_fell_back_before_the_shells_stays_so_in_each_and_takes_no_other_tiles_reason(self):
        """A route that fell back in the fit is a fallback in every tile, for that reason; one
        tile's "no room under" is not in the next one's."""
        w = staged(T.crossing(), T.BOX, "transport")
        fall(next(c for c in w.found if c.id == "DI/low"), "no heights meet its limits: gradient limit dropped")
        for name in ("surfaces", "land", "afoot", "outlines"):
            getattr(B, name)(w)
        high = Surface.high
        with mock.patch.object(Surface, "high", lambda self, xy: high(self, xy) + 6.0):
            north, south = B.shell(w, self.N), B.shell(w, self.S)
        for r in (north, south):
            self.assertEqual(r.status["DI/low"]["status"], "fallback")
            self.assertIn("no heights meet its limits", r.status["DI/low"]["why"])
            self.assertTrue(r.ledger["DI/low"].startswith("FALLBACK"), r.ledger["DI/low"])
        self.assertIn("no room under", north.status["DI/low"]["why"])
        self.assertNotIn("no room under", south.status["DI/low"]["why"])

    def test_transport_only_tells_the_blind(self):
        r = B.solve_window(hall(), T.BOX, T.quiet, transport_only=True)
        self.assertEqual((r.status["OSM/hall"]["status"], r.status["OSM/hall"]["inside"]), ("blind", 14.0))

    def test_each_result_has_its_own_times(self):
        w = staged(T.crossing(), T.BOX)
        a = B.shell(w, self.S)
        a.ms["mine"] = 1
        self.assertNotIn("mine", B.shell(w, self.N).ms)
        self.assertNotIn("mine", w.ms)

    def test_a_part_that_is_all_of_it_is_counted_as_the_whole(self):
        """What `shell` counts again for a part (blind routes, made-up widths, the metres of decks)
        is, for a part as large as the output, what the stages told."""
        for name, data in (("plank", T.plank()), ("hall", hall()), ("overpass", T.overpass()), ("overbridge", T.overbridge())):
            with self.subTest(name):
                w = staged(data, T.BOX)
                self.assertEqual(told(B.shell(w, shapely.box(*T.BOX[0]))), told(B.shell(w, w.out)))

    def test_the_decks_of_a_part_are_told_with_the_ways_matched_to_their_track(self):
        w = staged(T.plank(), T.BOX)
        with mock.patch.object(FI, "carried", wraps=FI.carried) as counted:
            B.shell(w, self.S)
        self.assertIs(inspect.signature(FI.carried).bind(*counted.call_args.args, **counted.call_args.kwargs).arguments.get("match"), w.match)

    def test_platforms_and_subways_are_looked_for_in_the_window_and_never_read_what_is_unseen(self):
        with mock.patch.object(F, "platforms", wraps=F.platforms) as p, mock.patch.object(F, "subways", wraps=F.subways) as s:
            w = staged(T.crossing(), T.BOX, "afoot", past=20.0)
        for f, given in ((F_PLATFORMS, p.call_args), (F_SUBWAYS, s.call_args)):
            a = inspect.signature(f).bind(*given.args, **given.kwargs).arguments
            self.assertIs(a["window"], w.window)
            self.assertIs(a["blind"], w.unseen)

    def test_the_open_floor_is_lidar_only_past_the_window_and_where_it_is_seen(self):
        w = staged(T.crossing(), T.BOX, "land")
        w.unseen = shapely.box(97, 0, 100, 100)
        shapely.prepare(w.unseen)
        xy = np.array([[93.0, 20], [96.5, 20], [98, 20]])  # in the window, past it, and past it under a roof
        with mock.patch.object(w.lidar, "at", lambda q: np.full(len(q), 7.0)):
            z = FI.open_floor(w, xy)
        self.assertEqual(z[0], FI.floor_at(w, xy[:1])[0])
        self.assertNotEqual(z[0], 7.0)
        self.assertEqual((z[1], bool(np.isnan(z[2]))), (7.0, True))

    def test_every_deck_is_decked_not_only_the_surveys(self):
        """(No steps are made where LiDAR is not the ground: under a mapped deck too.)"""
        w = staged(T.plank(), T.BOX, "land")
        deck = shapely.union_all([p for _, p in w.decks])
        self.assertGreater(deck.area, 10)
        self.assertGreater(deck.difference(w.over).area, 10)
        self.assertLess(deck.difference(w.decked).area, 0.01)

    def test_corridors_between_the_window_and_near_count_and_none_past_near(self):
        """A street `past` + 10 m from the output counts, one `past` + 18 m off does not, however wide `past` is."""
        for past in (6.0, 75.0):
            out, x = [[95.0 - 10 - past, 10, 95.0 - past, 90]], 95.0 + 10
            way = lambda i, x: {"id": i, "tags": {"highway": "residential"}, "pts": np.array([[x, 0.0], [x, 100]])}
            data = T.cambered_deck()[0]
            data["ways"] += [way("OSM/near", x), way("OSM/far", x + 8)]
            w = staged(data, out, "plan", past=past)
            self.assertEqual({v for i in w.here for v in w.found[i].sources} & {"OSM/near", "OSM/far"}, {"OSM/near"})

    def test_made_up_widths_with_nothing_in_the_part_are_not_told(self):
        line = shapely.LineString([(0, 0), (10, 0)])
        self.assertEqual(PL.assumed([("a", "ground", line), ("b", "deck", line)], shapely.box(20, 0, 30, 5)), [])
        self.assertEqual(PL.assumed([("a", "ground", line)], shapely.box(4, -1, 30, 5)), [{"route": "a", "support": "ground", "metres": 6.0}])

    def test_the_mesh_is_made_with_the_surveys_lines_and_the_decks_storeys(self):
        """Steps stand on the surveyed kerbs, and a deck's floor is on the level `layers` gives it."""
        self.assertEqual({s[0] for s in B.solve_window(T.avenue(), T.BOX, T.quiet).mesh.steps}, {"kerb"})
        with mock.patch.object(FI, "layers", lambda decks: {s.name: 3 for s, _ in decks}):
            r = B.solve_window(T.plank(), T.BOX, T.quiet)
        self.assertEqual({v for v in r.mesh.level if v}, {3})

    def test_the_plan_is_cut_along_a_pier(self):
        a = np.radians(np.arange(0, 361, 30))
        ring = np.column_stack([40 + 0.5 * np.cos(a), 50 + 0.5 * np.sin(a), np.full(13, np.nan)])
        ring[-1] = ring[0]
        data = T.plank()
        data["lines"].append({"id": "pier", "kind": "wall", "sort": "1", "level": 0, "pts": ring})
        w = staged(data, T.BOX)
        self.assertEqual(len(w.r.piers), 1)
        r = B.shell(w, w.out)
        inside = [g for g in r.cells if w.r.piers[0].buffer(0.02).covers(g)]
        self.assertAlmostEqual(sum(g.area for g in inside), w.r.piers[0].area, delta=0.05)

    def test_steps_and_the_surveys_areas_are_there_up_to_the_windows_edge(self):
        """A path over a surveyed wall 5 m past the output has its steps, and the survey's areas
        are known there: another tile of the plan may be shelled there."""
        data = T.town(lambda x, y: np.where(x < 95, 200.0, 202.0), [("path", {"highway": "footway"}, [(0, 30), (100, 30)])],
                      [("green", 0, [(0, 60), (100, 60), (100, 100), (0, 100)])], [("wall", "1", 0, (95, 0, 95, 100, 200.0))])
        w = staged(data, T.BOX, past=8.0)
        self.assertTrue(any(f[0].bounds[0] > 90 for f in w.flights), [f[0].bounds for f in w.flights])
        self.assertAlmostEqual(w.looks["green"].bounds[2], 98, delta=0.01)

    def test_a_cell_short_of_room_is_never_told_by_lidar_where_it_is_unseen(self):
        """A street over another one's tunnel, with more room asked for than there is: how high the
        ground is seen decides whether it is the roof. Where no patch has a height and the place is
        unseen (a building, a deck) or dark, LiDAR is not asked."""
        way = lambda i, a, b, **t: (i, {"highway": "service", **t}, [(a, 50), (b, 50)])
        z = lambda x, y: np.where((np.abs(y - 50) < 5) & ((x < 35) | (x > 65)), 200.0, 207.0)
        data = T.town(z, [way("in", 0, 35), way("bore", 35, 65, tunnel="yes", layer="-1"), way("out", 65, 100), ("over", {"highway": "residential"}, [(50, 0), (50, 100)])],
                      [("road", 0, T.BOXED(0, 35)), ("road", 0, T.BOXED(65, 100)), ("road", 0, [(46, 0), (54, 0), (54, 100), (46, 100)])])
        w = staged(data, T.BOX)
        high, at = Surface.high, w.lidar.at
        def asked(unseen, dark):
            w.unseen, w.dark, calls = unseen, dark, []
            with mock.patch.object(Surface, "high", lambda self, xy: high(self, xy) + 6.0), mock.patch.object(w.faces, "height", lambda f, xy, reach=6.0: np.full(len(xy), np.nan)), \
                    mock.patch.object(w.lidar, "at", lambda *a: (calls.append(1), at(*a))[1]):
                B.shell(w, w.out)
            return len(calls)
        all_, none = shapely.box(0, 0, 100, 100), shapely.Polygon()
        self.assertGreater(asked(none, none), 0)
        self.assertEqual((asked(all_, none), asked(none, all_)), (0, 0))


if __name__ == "__main__":
    unittest.main()
