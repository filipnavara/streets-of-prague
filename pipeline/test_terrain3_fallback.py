"""A fallback is told of the stretch that fell back (corridors.fall and stretches, evidence.status,
fill.squeezed), in the reports and at the gate: the place itself is a fault in its tile whatever is
joined to its route, what is told changes no mesh, and no fault the checker measures goes.

    .venv/bin/python -m unittest test_terrain3_fallback
"""
import json
import types
import unittest
from unittest import mock

import numpy as np
import shapely

import test_terrain3_build as T
import test_terrain3_gate as TG
from terrain3 import build as B, corridors as C, fill as FI
from terrain3.evidence import status
from terrain3.expect import judge
from terrain3.oracle import Mesh
from terrain3.solid import Surface
from terrain3_compare import area, gate as G
from terrain3_compare.area import digest
from test_terrain3_gate_labels import tile
from test_terrain3_stages import staged

LABELS = "regions: new labels"


def street(x0=0.0, x1=1000.0, y=50.0, name="OSM/w1", mode="road"):
    c = C.Corridor(name, mode, shapely.LineString([(x0, y), (x1, y)]), [name.split("@")[0]])
    n = len(c.s)
    c.rough, c.support, c.traced, c.blank = np.full(n, 200.0), np.full(n, "ground", object), np.zeros(n, bool), np.zeros(n, bool)
    return c


def surface(name, *cs):
    return types.SimpleNamespace(name=name, members=[types.SimpleNamespace(c=c) for c in cs])


def tight(at, route="street/w1", short=0.9):
    return {"route": route, "under": "land/1", "at": list(at), "short": short}


plain = lambda c: [(a, b) for a, b, _ in C.stretches(c)]


class Fell(unittest.TestCase):
    def test_a_stretch_and_the_whole(self):
        c = street()
        C.fall(c, "a", [(100, 110)])
        C.fall(c, "b", [(105, 120), (300, 301), (-3, 2), (998, 1004)])
        self.assertEqual(plain(c), [(0, 2), (100, 120), (300, 301), (998, 1000)])
        self.assertEqual((c.status, c.why), ("fallback", "a; b"))
        for order in (("whole", None), ("whole", [])):
            d = street()
            C.fall(d, "a", [(100, 110)])
            C.fall(d, *order)
            C.fall(d, "c", [(400, 410)])  # (what fell back whole is not made less by a stretch)
            self.assertEqual(plain(d), [(0, 1000)])
        off = street()
        off.status = "fallback"  # (running track off its axis: made one, with no stretch)
        C.fall(off, "a", [(100, 110)])
        self.assertEqual(plain(off), [(0, 1000)])

    def test_a_stretch_inside_a_longer_one_leaves_it_as_long(self):
        c = street()
        C.fall(c, "a", [(100, 200), (120, 130), (150, 160)])
        self.assertEqual(plain(c), [(100, 200)])

    def test_the_stretches_of_a_mask_are_its_stations(self):
        c = street(0, 10)
        self.assertEqual(C.runs(c, np.isin(np.arange(11), (0, 1, 5, 10))), [(-0.5, 1.5), (4.5, 5.5), (9.5, 10.5)])
        self.assertEqual(C.runs(c, np.zeros(11, bool)), [])

    def test_a_piece_is_told_only_if_it_fell_back(self):
        c = street(0, 100)
        C.fall(c, "a deck", [(60, 70, (65.0, 50.0))])
        a, b, both = C.piece(c, 0, 50, "a"), C.piece(c, 50, 100, "b"), C.piece(c, 65, 80, "c")
        self.assertEqual((a.status, a.why, a.fell), ("", "", []))
        self.assertEqual((b.status, b.fell), ("fallback", [(10, 20, (65.0, 50.0))]))
        self.assertEqual(plain(both), [(0, 5)])
        self.assertEqual(C.piece(c, 0, 60, "d").status, "")  # (it only touches it)
        whole = street(0, 100)
        C.fall(whole, "too steep")
        self.assertEqual([(p.status, plain(p)) for p in (C.piece(whole, 0, 50, "a"), C.piece(whole, 50, 80, "b"))], [("fallback", [(0, 50)]), ("fallback", [(0, 30)])])

    def test_a_street_cut_in_two(self):
        c = street(0, 100)
        c.support[60:] = "deck"
        C.fall(c, "a deck", [(70, 80)])
        parts, _ = C.cut([c], {0})
        self.assertEqual([p.status for p in parts], ["", "fallback"])
        self.assertAlmostEqual(sum(b - a for p in parts if p.status for a, b in plain(p)), 10)

    def test_too_few_heights_are_the_whole_routes_and_a_roof_a_stretchs(self):
        own = [(0.0, 0.0, 200.0, 0.02, "DI/1"), (100.0, 0.0, 201.0, 0.02, "DI/1")]
        up = np.zeros(101, bool)
        up[40:51] = True
        for why, want in (("too few heights on it", [(0, 100)]), (C.UNDER, [(39.5, 50.5)]), ("a deck no surveyed edge lies on: running track under a roof", [(39.5, 50.5)])):
            c = street(0, 100, name="DI/1", mode="tram")
            c.bare = np.ones(101, bool)
            self.assertTrue(C.mend(c, why, up.copy(), own, [], [], None))
            self.assertEqual(plain(c), want, why)

    def test_each_stretch_with_no_height_is_told_and_no_other(self):
        """Two stretches of a street nothing tells the height of, solved by either rule of `mend`."""
        own = [(0.0, 0.0, 200.0, 0.02, "DI/1"), (100.0, 0.0, 201.0, 0.02, "DI/1")]
        up = np.zeros(101, bool)
        up[20:31] = up[60:66] = True
        cover = types.SimpleNamespace(rough=lambda c: np.full(len(c.s), 200.0))
        for heights, how in ((own, "solved on its own surveyed heights"), ([], "straight between the heights it has off it")):
            c = street(0, 100)
            c.bare = np.ones(101, bool)
            self.assertTrue(C.mend(c, "a deck no surveyed edge lies on", up.copy(), heights, [], [], cover))
            self.assertEqual((c.why, plain(c)), (f"a deck no surveyed edge lies on: {how}", [(19.5, 30.5), (59.5, 65.5)]))

    def test_a_traced_stretch_with_no_height_near_it(self):
        """Under a wide roof from 20 to 80 m, its height told by what lies past that: the 20 m between is told."""
        from terrain3.trace import trace
        c = street(0, 100)
        c.gaps = [(40.0, 60.0, "deck")]
        none = shapely.Polygon()
        trace([c], {"lines": []}, C.Lidar({"x0": 0, "y0": 0, "z": np.full((101, 101), 200.0)}), shapely.box(20, 0, 80, 100), none, none)
        self.assertEqual((c.status, plain(c)), ("fallback", [(40.0, 60.0)]))
        self.assertIn("further along", c.why)

    def test_one_surface_at_two_heights_is_told_where_it_is(self):
        w = staged(T.crossing(), T.BOX, "transport")
        w.group, w.names, w.owned = [0] * len(w.found), [0], {k: [] for k in w.owned}
        B.surfaces(w)
        got = [c for c in w.found if "one surface at two heights" in c.why]
        self.assertEqual(len(got), 2)
        here = shapely.intersection(got[0].line, got[1].line).buffer(5)
        for c in got:
            (a, b), = plain(c)
            self.assertLess(b - a, 8)
            self.assertTrue(here.intersects(shapely.LineString(c.at(np.array([a, b])))))

    def test_both_streets_at_two_heights_are_told_where_only_one_has_a_station_there(self):
        """The second ends 0.9 m beside the first, half way between two of its stations: the first comes
        within a metre of the second nowhere it is asked, the second of the first at its end."""
        a = street(0, 100)
        b = C.Corridor("OSM/w2", "road", shapely.LineString([(50.5, 90.9), (50.5, 50.9)]), ["OSM/w2"])
        self.assertGreaterEqual(b.locate(a.at(a.s))[2].min(), 1)
        who = [types.SimpleNamespace(c=c, need=c.need, h=np.zeros(1), f=np.zeros(1), bed=0.0, running=lambda s, t=None, z=z: np.full(len(s), z)) for c, z in ((a, 200.0), (b, 204.0))]
        near, none = shapely.box(0, 0, 100, 100), shapely.Polygon()
        w = types.SimpleNamespace(r=types.SimpleNamespace(profiles=who), near=near, window=near, found=[a, b], here=[0, 1], group=[0, 0], names=[0], faces=types.SimpleNamespace(shapes=[none]),
                                  owned={k: [] for k in ("ground", "decks", "covered", "beside", "own")}, data=None, lidar=None, unseen=None, lap=lambda n: None)
        from terrain3 import plan
        with mock.patch.object(plan.F, "platforms", lambda *k: ([], [])):
            B.surfaces(w)
        self.assertEqual([(c.status, np.round(plain(c), 6).tolist()) for c in (a, b)], [("fallback", [[49.5, 51.5]]), ("fallback", [[39.0, 40.0]])])

    def test_what_is_made_unsurveyed_has_no_stretch_left(self):
        data = T.Routes().tram_bore(np.nan)
        x = np.mgrid[0:101, 0:101][1]
        data["ways"][0]["tags"] = {"railway": "tram", "service": "yard"}
        data["lidar"]["z"] = np.where((x > 30) & (x < 70), 203.0, 200.0)
        data["areas"] = [{"kind": "building", "level": 0, "id": "area/hall", "rings": [np.array([[30.0, 40], [70, 40], [70, 60], [30, 60], [30, 40]])]}]
        c = next(c for c in staged(data, T.BOX, "evidence").found if c.id == "DI/tram/0")
        self.assertEqual((c.status, c.fell), ("unsurveyed", []))


class Status(unittest.TestCase):
    A, B = shapely.box(0, 0, 250, 250), shapely.box(250, 0, 500, 250)

    def test_metres_are_the_stretchs_and_the_next_tile_is_not_told(self):
        c = street()
        C.fall(c, "x", [(100, 110), (120, 125)])
        v = status([c], [], {}, self.A)["OSM/w1"]
        self.assertEqual((v["length"], v["inside"], v["at"], v["stretches"]), (15.0, 15.0, [105.0, 50.0], [[[100, 50], [110, 50]], [[120, 50], [125, 50]]]))
        self.assertEqual(status([c], [], {}, self.B)["OSM/w1"]["inside"], 0)

    def test_a_place_in_the_tile_is_its_fault_wherever_the_axis_runs(self):
        """The squeezed place is on the street's paving in tile A, 4 m from an axis that runs in B."""
        c = C.Corridor("OSM/w1", "road", shapely.LineString([(253, 0), (253, 250)]), ["OSM/w1"])
        FI.squeezed([tight((249.0, 100.0))], [surface("street/w1", c)])
        for out in (self.A, self.B):
            v = status([c], [], {}, out)["OSM/w1"]
            self.assertEqual((v["inside"], v["stretches"]), (10.0, [[[253, 95], [253, 105]]]))
        self.assertEqual(status([c], [], {}, shapely.box(-250, 0, 0, 250))["OSM/w1"]["inside"], 0)

    def test_pieces_are_told_once_with_all_their_stretches(self):
        a, b = street(0, 50, name="OSM/w1@0"), street(50, 100, name="OSM/w1@1")
        C.fall(a, "x", [(10, 20)]), C.fall(b, "y", [(30, 45)])
        v = status([a, b, street(100, 200, name="OSM/w1@2")], [], {}, self.A)["OSM/w1"]
        self.assertEqual((v["status"], v["inside"], len(v["stretches"]), v["at"], v["why"]), ("fallback", 25.0, 2, [87.5, 50.0], "x; y"))


class Squeezed(unittest.TestCase):
    def test_only_the_routes_at_the_place(self):
        """Five streets joined into one surface, 1 km each: one place marks 10 m of the one it is on."""
        cs = [street(y=50.0 + 200 * k, name=f"OSM/w{k + 1}") for k in range(5)]
        FI.squeezed([tight((500.0, 52.0))], [surface("street/w1", *cs)])
        self.assertEqual([c.status for c in cs], ["fallback", "", "", "", ""])
        self.assertEqual(plain(cs[0]), [(495, 505)])

    def test_every_surface_with_a_place_is_told(self):
        a, b, c = street(), street(y=250.0, name="OSM/w2"), street(y=450.0, name="OSM/w3")
        FI.squeezed([tight((100.0, 50.0)), tight((600.0, 250.0), route="street/w2")], [surface("street/w1", a), surface("street/w2", b), surface("street/w3", c)])
        self.assertEqual([(x.status, plain(x) if x.status else None) for x in (a, b, c)], [("fallback", [(95, 105)]), ("fallback", [(595, 605)]), ("", None)])

    def test_the_place_itself_is_always_a_fault(self):
        """Anywhere on a surface, near an axis or far from all: some route is told there, and the
        tile the place lies in has it, for a surface solved alone and for a block's part."""
        rng = np.random.default_rng(1)
        for n in range(60):
            cs = [C.Corridor(f"OSM/w{k}", "road", shapely.LineString(rng.uniform(0, 500, (3, 2))), [f"OSM/w{k}"]) for k in range(4)]
            places = [tight(np.round(p, 2).tolist(), short=float(s)) for p, s in zip(rng.uniform(1, 499, (5, 2)), rng.uniform(0.02, 3, 5))]
            FI.squeezed(places, [surface("street/w1", *cs), surface("street/other", street(name="OSM/w9"))])
            for i in range(2):
                for j in range(2):
                    out = shapely.box(250 * i, 250 * j, 250 * i + 250, 250 * j + 250)
                    v = status(cs, [], {}, out)
                    for p in places:
                        if out.contains(shapely.Point(p["at"])):
                            near = min(shapely.MultiLineString(w["stretches"]).distance(shapely.Point(p["at"])) for w in v.values() if w["inside"] > 0)
                            # (The nearest route there; what of its stretch lies past the tile's edge is not in `out`.)
                            self.assertLessEqual(near, min(c.line.distance(shapely.Point(p["at"])) for c in cs) + FI.SQUEEZED)

    def test_each_route_is_told_its_own_worst_place(self):
        a, b = street(name="OSM/w1"), street(y=250.0, name="OSM/w2")
        FI.squeezed([tight((100.0, 50.0), short=0.3), tight((600.0, 250.0), short=2.0)], [surface("street/w1", a, b)])
        self.assertIn("0.3 m short at [100.0, 50.0]", a.why)
        self.assertIn("2.0 m short at [600.0, 250.0]", b.why)

    def scene(self, whole):
        """`crossing` with 6 m more room asked for than there is; `whole`: told as before, end to end."""
        high, fall = Surface.high, C.fall
        with mock.patch.object(C, "fall", (lambda c, why, on=None: fall(c, why)) if whole else fall):
            w = staged(T.crossing(), T.BOX)
            with mock.patch.object(Surface, "high", lambda self, xy: high(self, xy) + 6.0):
                return B.shell(w, w.out), w

    def test_in_a_solve(self):
        r, w = self.scene(False)
        v = r.status["DI/low"]
        self.assertEqual(v["status"], "fallback")
        self.assertTrue(r.conflicts)
        told = shapely.MultiLineString(v["stretches"])
        line = next(c for c in w.found if c.id == "DI/low").line
        for c in r.conflicts:
            p = shapely.Point(c["at"])
            self.assertLessEqual(told.distance(p), line.distance(p) + 0.02)
        self.assertLess(v["inside"], self.scene(True)[0].status["DI/low"]["inside"])

    def test_one_tiles_places_are_not_the_next_ones(self):
        parts = shapely.box(10, 10, 90, 50), shapely.box(10, 50, 90, 90)
        high, got = Surface.high, []
        with mock.patch.object(Surface, "high", lambda self, xy: high(self, xy) + 6.0):
            for order in (parts, parts[1:]):
                w = staged(T.crossing(), T.BOX)
                got.append([B.shell(w, p) for p in order][-1])
        self.assertTrue(got[1].conflicts)
        self.assertEqual(got[0].status, got[1].status)

    def test_what_is_told_changes_no_mesh_and_hides_no_measured_fault(self):
        data = T.crossing()
        for name, solve in (("no room", self.scene), ("neither one level nor two", None)):
            got = []
            for whole in (True, False):
                if solve:
                    r = solve(whole)[0]
                else:
                    fall = C.fall
                    with mock.patch.object(C, "fall", (lambda c, why, on=None: fall(c, why)) if whole else fall):
                        r = B.solve_window(T.crossing(upper=202.0), T.BOX, T.quiet)
                m = Mesh(r.mesh.t, r.mesh.owner)
                judged = judge(data, T.BOX, m, m)
                found = area.scored(judged["problems"], r)
                rep = area.report(data, T.BOX, r, judged, found)
                got.append((digest(r), rep["problems"], [f for f in rep["features"] if f["status"] in ("clean", "faults")], r.status["DI/low"]["inside"], rep["clusters"]))
            self.assertEqual(got[0][:3], got[1][:3], name)
            self.assertEqual(got[0][4], got[1][4], name)  # (as many faults: the label is still one)
            self.assertLess(0, got[1][3], name)
            self.assertLess(got[1][3], got[0][3], name)


class AtTheGate(TG.Runs):
    def fell(self, *spans, route="OSM/w1+OSM/w2"):
        g = [[[x0, 5.0], [x1, 5.0]] for x0, x1 in spans]
        return {**TG.FELL, "route": route, "inside": float(sum(b - a for a, b in spans)), "stretches": g}

    def pair(self, old, new):
        a, b = TG.base(), TG.base()
        for r, f in ((a, old), (b, new)):
            for s in ("census", "regions"):
                tile(r, s, "1_1", others=[f if s == "regions" else self.fell((0, 10))])
        self.n += 2
        v = G.same(G.Run(TG.written(self.at / f"r{self.n}a", a)), G.Run(TG.written(self.at / f"r{self.n}b", b)))
        return v, [i["item"] for i in v.items if i["state"] == "fail"]

    def test_the_report_has_the_stretches(self):
        c = street()
        C.fall(c, "x", [(100, 110)])
        r = types.SimpleNamespace(blind=[], mesh=types.SimpleNamespace(t=[]), status=status([c], [], {}, shapely.box(0, 0, 250, 250)))
        rep = area.report({"ways": [], "rails": []}, [[0, 0, 250, 250]], r, {"routes": {}}, [])
        self.assertEqual(rep["clusters"], {"street": 1})
        f, = G.faults_of("1_1", rep)
        self.assertEqual([g.tolist() for g in f.stretches], [[[100, 50], [110, 50]]])

    def test_another_place_on_a_route_that_had_a_label_is_named(self):
        """As many metres, one label before and after: only the place tells."""
        self.assertEqual(self.pair(self.fell((0, 10)), self.fell((3, 13)))[1], [])
        v, failed = self.pair(self.fell((0, 10)), self.fell((40, 50)))
        self.assertEqual(failed, [LABELS])
        v, failed = self.pair(self.fell((0, 10), (100, 110)), self.fell((0, 10), (60, 70)))
        self.assertEqual((failed, len(self.names(v, LABELS))), ([LABELS], 1))
        self.assertIn("[grown]", self.names(v, LABELS)[0])

    def test_a_stretch_that_grows_is_named(self):
        """It touches its old place, so nothing but its length tells."""
        for old, new in ((((0, 10),), ((0, 13),)), (((0, 10),), ((0, 60),)), (((10, 20), (24, 34)), ((10, 38),)), (((0, 30),), ((10, 40),))):
            v, failed = self.pair(self.fell(*old), self.fell(*new))
            self.assertIn(LABELS, failed, (old, new))
            self.assertEqual(len(self.names(v, LABELS)), 1)
            self.assertIn("[grown]", self.names(v, LABELS)[0])

    def test_a_growth_of_half_a_metre_is_named(self):
        """The 1 m beside an old stretch that is still its place is to its side, not on past its end."""
        for new in ((0, 10.5), (0, 11), (-0.5, 10)):
            v, failed = self.pair(self.fell((0, 10)), self.fell(new))
            self.assertIn(LABELS, failed, new)
            self.assertIn("[grown]", self.names(v, LABELS)[0])

    def test_one_that_shrinks_parts_or_slips_is_not(self):
        for old, new in ((((0, 30),), ((0, 10), (20, 30))), (((0, 30),), ((5, 12),)), (((0, 10),), ((4, 14),)), (((0, 10),), ((0, 10.05),)), (((0, 10), (100, 130)), ((3, 13), (100, 120)))):
            self.assertEqual(self.pair(self.fell(*old), self.fell(*new))[1], [], (old, new))

    def test_a_growth_is_not_paid_for_by_another_stretch(self):
        v, failed = self.pair(self.fell((0, 10), (100, 150)), self.fell((0, 14), (100, 110)))
        self.assertEqual((failed, len(self.names(v, LABELS))), ([LABELS], 1))

    def test_a_growth_told_of_two_routes(self):
        """The old label's 10 m, now told of two of its ways, 7 m each: the second has the new ground."""
        f = lambda route, *g: G.Fault("1_1", "street", route, ("fallback",), np.array([[0, 0, np.inf]]), (0.0, 0.0), G.ways_of(route), True, "", tuple(np.array([[a, 5.0], [b, 5.0]], float) for a, b in g))
        old, a, b = f("OSM/w1+OSM/w2", (0, 10)), f("OSM/w1", (0, 7)), f("OSM/w2", (7, 14))
        d = G.compare_faults([old], [a, b])
        self.assertEqual([x[0].route for x in d["named"]], ["OSM/w2"])
        self.assertEqual(G.compare_faults([old], [a, f("OSM/w2", (7, 10))])["named"], [])

    def test_the_counter_test_of_a_checker_refuses_them_too(self):
        """verify_scope compares statuses: whole routes against stretches would be changes of none of them."""
        from terrain3_compare import verify_scope as VS
        whole, part = ({"1_1": {"status": "faults", "features": [f, {"route": "OSM/w5", "status": "clean"}]}} for f in (TG.FELL, self.fell((0, 10))))
        for runs in ((whole, part), (part, whole)):
            with self.assertRaisesRegex(SystemExit, "tell the older run again"):
                VS.same_telling(*runs)
        VS.same_telling(whole, whole), VS.same_telling(part, part), VS.same_telling(part, {"1_1": {"status": "crashed"}})
        for k, r in (("a", whole), ("b", part)):
            (self.at / k / "reports").mkdir(parents=True)
            (self.at / k / "reports" / "1_1.json").write_text(json.dumps(r["1_1"]), encoding="utf-8")
        with mock.patch.object(VS.V, "ensure_store", lambda *k: None), mock.patch("sys.argv", ["v", str(self.at / "a"), str(self.at / "b"), "--set", "census"]), self.assertRaisesRegex(SystemExit, "tell the older run again"):
            VS.main()

    def test_two_ways_of_telling_are_not_compared(self):
        with self.assertRaisesRegex(SystemExit, "tell the older run again"):
            self.pair(TG.FELL, self.fell((0, 10)))


if __name__ == "__main__":
    unittest.main()
