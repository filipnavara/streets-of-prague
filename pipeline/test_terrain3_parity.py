"""terrain3_compare/parity.py on made-up tiles: two that decide alike read as exact, and each
difference is told in metres by the measure that is for it, and by no other."""
import types
import unittest

import numpy as np
import shapely

try:
    from terrain3_compare import parity as P
except ImportError:
    import parity as P

EAST = ("0_0", [0, 0, 250, 250]), ("1_0", [250, 0, 500, 250])
NORTH = ("0_0", [0, 0, 250, 250]), ("0_1", [0, 250, 250, 500])


def sheet(box, z, owner="land/1", kind="earth", level=0, cut=()):
    """Floors over a box, `z(x, y)`, in squares of 10 m cut at `cut` along both axes too."""
    x0, y0, x1, y1 = box
    xs, ys = (sorted({*np.arange(a, b, 10.0), b, *(c for c in cut if a < c < b)}) for a, b in ((x0, x1), (y0, y1)))
    t = []
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(ys, ys[1:]):
            p = [(x, y, z(x, y)) for x, y in ((a, c), (b, c), (b, d), (a, d))]
            t += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
    return t, [kind] * len(t), [owner] * len(t), [level] * len(t)


def side(where, *sheets, **more):
    parts = [sum((list(s[k]) for s in sheets), []) for k in range(4)]
    more.setdefault("points", {e.name: {} for e in P.edges_of(*where)})
    return P.Side(where[0], where[1], *parts, **more)


flat = lambda x, y: 200 + 0.01 * x + 0.02 * y
alike = lambda r: P.exact(r, least=(0, 0))  # (each test here has only what it is about: how much was judged is `Judged`'s)


def two(where=EAST, za=flat, zb=flat, a=None, b=None, ka=None, kb=None):
    return side(where[0], sheet(where[0][1], za, **(ka or {})), **(a or {})), side(where[1], sheet(where[1][1], zb, **(kb or {})), **(b or {}))


def way(line=((200, 100), (300, 100)), **more):
    """A corridor on one mapped way."""
    g = shapely.LineString(line)
    return {"id": "OSM/w1", "line": g, "sources": ["OSM/w1"], "part": "", "support": np.full(int(g.length) + 1, "ground", object), "group": 0, "surface": "road/w1", "layer": 1, "status": "", "fell": [],
            "running": lambda s: 200 + 0 * s, **more}


def routed(corridors, ways=None, where=EAST):
    """The points of a window with these corridors, at the edge of `where`."""
    ways = ways or {"OSM/w1": np.array([(200, 100), (300, 100)], float)}
    return {"points": {P.Edge("0_0", "1_0", 0, 250, 0, 250).name: P.route_points(ways, corridors, P.Edge("0_0", "1_0", 0, 250, 0, 250).zone(P.ROUTES))}}


class Edges(unittest.TestCase):
    def test_a_tile_and_its_neighbours_name_an_edge_alike(self):
        for where, name in ((EAST, "0_0/1_0"), (NORTH, "0_0/0_1")):
            a, b = two(where)
            self.assertEqual(P.between(a, b).name, name)
            self.assertIn(P.between(a, b), P.edges_of(*where[1]))
            with self.assertRaises(ValueError):
                P.between(b, a)

    def test_boxes_that_do_not_meet_are_refused(self):
        for box in ([251, 0, 501, 250], [250, 10, 500, 250], [250, 0, 500, 240]):
            a, b = two((EAST[0], ("1_0", box)))
            with self.assertRaises(ValueError):
                P.between(a, b)

    def test_all_inner_edges_of_nine_tiles(self):
        s = {f"{i}_{j}": side((f"{i}_{j}", [250 * i, 250 * j, 250 * i + 250, 250 * j + 250]), sheet([0, 0, 10, 10], flat)) for i in range(3) for j in range(3)}
        self.assertEqual(len(P.interior(s)), 12)


class Alike(unittest.TestCase):
    def test_tiles_that_decide_alike_are_exact(self):
        w = [(np.array([(240.0, 50.0), (260.0, 50.0)]), True, "step")]
        for where in (EAST, NORTH):
            a, b = two(where, a={"walls": w}, b={"walls": w})
            r = P.compare(a, b)
            self.assertTrue(alike(r))
            self.assertEqual(r["floors"]["edge m"], 250.0)
            self.assertLess(r["heights"]["max"], 2e-4)  # (read a millimetre each side of a slope)

    def test_triangles_cut_otherwise_are_one_floor(self):
        a, b = side(EAST[0], sheet(EAST[0][1], flat)), side(EAST[1], sheet(EAST[1][1], flat, cut=(3.3, 77.7, 151.2)))
        self.assertTrue(alike(P.compare(a, b)))


class Walls(unittest.TestCase):
    def differ(self, a, b, where=EAST):
        x, y = two(where, a={"walls": a}, b={"walls": b})
        return P.compare(x, y)["walls"]

    def test_a_wall_one_tile_joins_is_told_in_metres_of_line_near_the_edge(self):
        line = np.array([(200.0, 50.0), (300.0, 50.0)])
        r = self.differ([(line, True, "step")], [(line, False, "level")])
        self.assertAlmostEqual(r["differ m"], 11.0, delta=0.25)  # (5.5 m either side)
        self.assertEqual(r["rules"], {"step / level": r["differ m"]})
        self.assertEqual(r["in one tile only m"], 0)
        self.assertEqual(self.differ([(line, False, "level")], [(line, True, "step")])["differ m"], r["differ m"])

    def test_one_wall_is_enough_not_to_be_exact(self):
        line = np.array([(200.0, 50.0), (300.0, 50.0)])
        self.assertFalse(alike(P.compare(*two(a={"walls": [(line, True, "step")]}, b={"walls": [(line, False, "level")]}))))

    def test_across_a_north_edge_too(self):
        line = np.array([(50.0, 200.0), (50.0, 300.0)])
        self.assertAlmostEqual(self.differ([(line, True, "step")], [(line, False, "level")], NORTH)["differ m"], 11.0, delta=0.25)

    def test_the_same_line_drawn_the_other_way_or_in_pieces_is_the_same_wall(self):
        line = np.array([(247.0, 50.0), (253.1, 50.0)])
        cut = [(np.array([(253.1, 50.0), (250.05, 50.0)]), True, "step"), (np.array([(250.05, 50.0), (247.0, 50.0)]), True, "unseen")]
        r = self.differ([(line, True, "step")], cut)
        self.assertEqual((r["differ m"], r["in one tile only m"]), (0, 0))

    def test_a_line_only_one_tile_judged_is_a_difference_told_apart_from_the_verdicts(self):
        line, other = np.array([(245.0, 50.0), (255.0, 50.0)]), np.array([(245.0, 90.0), (255.0, 90.0)])
        both = [(line, True, "step")]
        for wall, how in ((True, "step"), (False, "level")):
            more = both + [(other, wall, how)]
            for a, b in ((more, both), (both, more)):
                r = self.differ(a, b)
                self.assertEqual((r["differ m"], r["verdict m"], r["in one tile only m"], r["in one tile only, wall m"]), (10.0, 0, 10.0, 10.0 * wall))
                self.assertEqual(sum(r["rules"].values()), 10.0)
                self.assertFalse(alike(P.compare(*two(a={"walls": a}, b={"walls": b}))))

    def test_all_lines_of_one_tile_lost(self):
        line = np.array([(245.0, 50.0), (255.0, 50.0)])
        self.assertEqual(self.differ([(line, True, "step")], [])["differ m"], 10.0)
        self.assertEqual(self.differ([], [(line, True, "step")])["differ m"], 10.0)
        self.assertFalse(alike(P.compare(*two(a={"walls": [(line, True, "step")]}, b={"walls": []}))))

    def test_a_line_shorter_than_the_step_between_places_is_not_lost(self):
        line = np.array([(250.0, 50.0), (250.1, 50.0)])
        self.assertAlmostEqual(self.differ([(line, True, "step")], [])["differ m"], 0.1, delta=0.011)

    def test_pieces_cut_in_other_places_are_not_in_one_tile_only(self):
        # (Pieces that are no whole number of STEPs long leave a gap between the places looked at.)
        cuts = lambda *x: [(np.array([(a, 50.0), (b, 50.0)]), True, "step") for a, b in zip((240.0, *x), (*x, 260.0))]
        r = self.differ(cuts(246.685, 251.61), cuts(248.62, 253.48))
        self.assertEqual((r["differ m"], r["in one tile only m"]), (0, 0))

    def test_a_wall_that_ends_further_on_is_told_by_that_length(self):
        run = lambda x: [(np.array([(240.0, 50.0), (x, 50.0)]), True, "step"), (np.array([(x, 50.0), (260.0, 50.0)]), False, "step")]
        self.assertAlmostEqual(self.differ(run(250.0), run(250.2))["verdict m"], 0.2, delta=0.041)
        self.assertEqual(self.differ(run(250.0), run(250.0))["differ m"], 0)

    def test_the_band_is_as_wide_as_asked(self):
        line = np.array([(150.0, 50.0), (350.0, 50.0)])
        far = np.array([(210.0, 90.0), (240.0, 90.0)])
        a, b = two(a={"walls": [(line, True, "step"), (far, True, "step")]}, b={"walls": [(line, True, "step"), (far, False, "level")]})
        self.assertTrue(alike(P.compare(a, b)))
        r = P.compare(a, b, band=50.0)
        self.assertEqual((r["walls"]["band m"], r["walls"]["differ m"], r["walls"]["line m"]), (50.0, 30.0, 130.0))
        self.assertFalse(alike(r))
        self.assertEqual(P.compare(a, b, band=20.0)["walls"]["differ m"], 10.0)

    def test_a_tile_that_did_not_judge_the_whole_band_is_not_exact(self):
        line = lambda x0, x1: [(np.array([(x0, 50.0), (x1, 50.0)]), True, "step")]
        r = self.differ(line(150.0, 256.0), line(244.0, 350.0))
        self.assertEqual(r["differ m"], 0)
        r = P.compare(*two(a={"walls": line(150.0, 256.0)}, b={"walls": line(244.0, 350.0)}), band=50.0)["walls"]
        self.assertAlmostEqual(r["in one tile only m"], 88, delta=0.1)

    def test_walls_far_from_the_edge_are_the_tiles_own(self):
        line = np.array([(100.0, 50.0), (240.0, 50.0)])
        self.assertEqual(self.differ([(line, True, "step")], [(line, False, "level")])["differ m"], 0)


class Judged(unittest.TestCase):
    """An edge is exact only where each tile says one thing, and says enough."""
    line = np.array([(240.0, 50.0), (260.0, 50.0)])

    def test_both_verdicts_on_one_line_in_one_tile_are_told_and_never_exact(self):
        torn = [(self.line, True, "step"), (np.array([(247.0, 50.0), (260.0, 50.0)]), False, "level")]
        for one, two_ in ((torn, [(self.line, True, "step")]), ([(self.line, True, "step")], torn)):
            r = P.compare(*two(a={"walls": one, **routed([way()])}, b={"walls": two_, **routed([way()])}))
            if two_ is torn:
                self.assertEqual(r["walls"]["differ m"], 0)  # (the other tile agrees with one of the two)
            self.assertEqual(min(r["walls"]["both verdicts m"]), 0)
            self.assertAlmostEqual(max(r["walls"]["both verdicts m"]), 8.5, delta=0.041)
            self.assertFalse(P.exact(r))
            self.assertIn("| (a) line with both verdicts in one tile | ", P.markdown(r))

    def test_where_a_wall_ends_is_no_line_with_both_verdicts(self):
        run = [(self.line[:1].tolist() + [(250.0, 50.0)], True, "step"), ([(250.0, 50.0)] + self.line[1:].tolist(), False, "step")]
        r = P.compare(*two(a={"walls": run, **routed([way()])}, b={"walls": run, **routed([way()])}))
        self.assertEqual(r["walls"]["both verdicts m"], [0, 0])
        self.assertTrue(P.exact(r))

    def test_an_edge_beside_which_nothing_was_judged_is_not_exact(self):
        w = {"walls": [(self.line, True, "step")]}
        for more, line, route in (({}, 0, 0), (w, 11.0, 0), (routed([way()]), 0, 12.0)):
            r = P.compare(*two(a=more, b=more))
            self.assertEqual((r["walls"]["least line m"], r["transport"]["routed in both m"]), (line, route))
            self.assertFalse(P.exact(r, least=(1, 1)))
            self.assertEqual(P.exact(r), line > 0)
            self.assertTrue(P.exact(r, least=(line, route)))
        self.assertTrue(P.exact(P.compare(*two(a={**w, **routed([way()])}, b={**w, **routed([way()])}))))

    def test_the_least_is_asked_of_the_tile_that_judged_less(self):
        a, b = two(a={"walls": [(self.line, True, "step")]}, b={"walls": [(self.line[:1].tolist() + [(245.0, 50.0)], True, "step")]})
        self.assertEqual(P.compare(a, b)["walls"]["least line m"], 0.5)


class Floors(unittest.TestCase):
    def test_a_step_is_told_over_each_limit(self):
        for lift, want in ((0.004, (0, 0, 0)), (0.007, (250, 0, 0)), (0.02, (250, 250, 0)), (0.2, (250, 250, 250))):
            h = P.compare(*two(zb=lambda x, y: flat(x, y) + lift))["heights"]
            self.assertEqual(tuple(h[f"over {v:g} m"] for v in P.OVER), want)
            self.assertAlmostEqual(h["max"], lift, delta=2e-4)

    def test_a_step_on_part_of_the_edge_is_told_where_it_is(self):
        for where, n in ((EAST, 1), (NORTH, 0)):
            r = P.compare(*two(where, zb=lambda x, y: flat(x, y) + 0.5 * ((x, y)[n] == 100)))
            self.assertAlmostEqual(r["heights"]["at"][n], 100, delta=0.2)
            self.assertAlmostEqual(r["heights"]["over 0.05 m"], 18, delta=0.5)
            self.assertFalse(alike(r))

    def one(self, ka, kb, **more):
        r = P.compare(*two(ka=ka, kb=kb, **more))["floors"]
        return {k: r[f"{k} m"] for k in ("count", "level", "owner", "surface")}

    def test_level_owner_and_surface_each_alone(self):
        no = {"count": 0, "level": 0, "owner": 0, "surface": 0}
        self.assertEqual(self.one({}, {"level": 1}), {**no, "level": 250})
        self.assertEqual(self.one({}, {"kind": "grass"}), {**no, "surface": 250})
        self.assertEqual(self.one({}, {"owner": "road/w1"}), {**no, "owner": 250})
        self.assertEqual(self.one({}, {"owner": "land/7"}), no)  # (a patch's number is a window's own)

    def test_a_street_named_by_another_way_is_the_same_only_if_they_share_one(self):
        a, b = {"owner": "road/w1"}, {"owner": "road/w2"}
        self.assertEqual(self.one(a, b, a={"surfaces": {"road/w1": ["w1", "w2"]}}, b={"surfaces": {"road/w2": ["w2", "w3"]}})["owner"], 0)
        self.assertEqual(self.one(a, b, a={"surfaces": {"road/w1": ["w1"]}}, b={"surfaces": {"road/w2": ["w2"]}})["owner"], 250)
        self.assertEqual(self.one({"owner": "platform/1"}, {"owner": "platform/2"})["owner"], 250)

    def test_another_floor_on_one_side(self):
        a, b = two()
        b = side(EAST[1], sheet(EAST[1][1], flat), sheet([250, 100, 500, 150], lambda x, y: 210.0, owner="road/w1", kind="asphalt", level=1))
        r = P.compare(a, b)
        self.assertEqual((r["floors"]["count m"], r["floors"]["level m"], r["heights"]["over 0.005 m"]), (50, 0, 0))
        self.assertEqual(r["floors"]["spans"]["count"], [[100.0, 150.0]])

    def test_a_floor_more_from_below_shifts_no_other(self):
        a, _ = two()
        b = side(EAST[1], sheet(EAST[1][1], flat), sheet([250, 100, 500, 150], lambda x, y: 190.0, owner="rail/1", kind="ballast", level=-1))
        r = P.compare(a, b)
        self.assertEqual((r["floors"]["count m"], r["floors"]["owner m"], r["heights"]["over 0.005 m"]), (50, 0, 0))

    def test_walls_and_soffits_are_no_floors(self):
        a, b = two()
        b = side(EAST[1], sheet(EAST[1][1], flat), *(sheet(EAST[1][1], lambda x, y: 204.0, kind=k, level=None) for k in P.NO_FLOOR))
        self.assertTrue(alike(P.compare(a, b)))

    def test_no_floor_at_all_is_told(self):
        a, b = two()
        b = side(EAST[1], sheet([250, 0, 500, 200], flat))
        r = P.compare(a, b)
        self.assertEqual((r["floors"]["none m"], r["floors"]["count m"]), (50, 50))
        self.assertFalse(alike(r))
        a = side(EAST[0], sheet([0, 0, 250, 200], flat))
        self.assertFalse(alike(P.compare(a, b)))  # (nor is a hole that both have)


class Routes(unittest.TestCase):
    def differ(self, a, b, ways_a=None, ways_b=None):
        return P.compare(*two(a=routed(a, ways_a), b=routed(b, ways_b)))["transport"]

    def test_the_same_routes(self):
        r = self.differ([way()], [way()])
        self.assertEqual((r["route m"], r["differ m"], r["named otherwise m"]), (12, 0, 0))

    def test_each_decision_is_told_by_its_own_name(self):
        deck = np.full(101, "deck", object)
        for more, name in (({"support": deck, "layer": 0}, "support"), ({"status": "unsurveyed"}, "status"), ({"status": "fallback"}, "status"), ({"part": "structure"}, "cut")):
            r = self.differ([way()], [way(**more)])
            self.assertEqual({n for n, _ in P.DECIDED if r[f"{n} m"]}, {name})
            self.assertEqual(r["differ m"], 12)
            self.assertFalse(alike(P.compare(*two(a=routed([way()]), b=routed([way(**more)])))))

    def test_a_deck_on_another_level(self):
        deck = {"support": np.full(101, "deck", object)}
        r = self.differ([way(**deck)], [way(**deck, layer=2)])
        self.assertEqual((r["level m"], r["support m"]), (12, 0))

    def test_support_only_where_it_differs(self):
        s = np.full(101, "ground", object)
        s[:50] = "deck"
        self.assertAlmostEqual(self.differ([way()], [way(support=s, layer=1)])["support m"], 6, delta=0.5)

    def test_a_fallback_only_where_it_fell_back(self):
        r = self.differ([way()], [way(status="fallback", fell=[(50.0, 100.0)])])
        self.assertAlmostEqual(r["status m"], 6, delta=0.5)

    def test_a_route_one_tile_has_not(self):
        r = self.differ([way()], [way(line=((200, 120), (300, 120)))])
        self.assertEqual((r["routed on one side only m"], r["differ m"]), (12, 12))

    def test_a_route_absent_from_one_tile_is_a_difference(self):
        ways = {"OSM/w1": np.array([(200, 100), (300, 100)], float), "OSM/w2": np.array([(200, 110), (300, 110)], float)}
        second = way(line=((200, 110), (300, 110)), id="OSM/w2", sources=["OSM/w2"], group=1)
        for a, b in (([way(), second], [way()]), ([way()], [way(), second])):
            r = self.differ(a, b, ways, ways)
            self.assertEqual((r["route m"], r["in one tile only m"], r["differ m"]), (12, 12, 12))
            self.assertEqual(r["places"]["in one tile only"], [["OSM/w2", 12]])
            self.assertFalse(alike(P.compare(*two(a=routed(a, ways), b=routed(b, ways)))))

    def test_a_piece_of_a_way_that_one_tile_lacks_does_not_pair_the_others_wrongly(self):
        u = np.array([(200, 100), (255, 100), (300, 100), (300, 130), (255, 130), (200, 130)], float)
        whole = {"OSM/w1": u}
        half = {"OSM/w1~1": u[3:]}
        line = way(line=u.tolist())
        r = self.differ([line], [line], whole, half)
        self.assertEqual((r["route m"], r["in one tile only m"], r["differ m"]), (12, 12, 12))

    def test_the_least_that_would_have_to_change_group(self):
        ys = (100, 104, 108, 112)
        ways = {f"OSM/w{n}": np.array([(200, y), (300, y)], float) for n, y in enumerate(ys)}
        some = lambda *g: [way(line=((200, y), (300, y)), id=f"OSM/w{n}", sources=[f"OSM/w{n}"], group=g[n]) for n, y in enumerate(ys)]
        r = self.differ(some(0, 0, 0, 1), some(5, 5, 5, 5), ways, ways)
        self.assertEqual((r["group m"], r["group, least m"]), (48, 12))  # (all four are marked; one would have to move)
        r = self.differ(some(0, 0, 1, 1), some(3, 4, 4, 4), ways, ways)
        self.assertEqual((r["group m"], r["group, least m"]), (48, 12))
        self.assertEqual(self.differ(some(0, 0, 1, 1), some(9, 9, 2, 2), ways, ways)["group, least m"], 0)

    def test_one_way_in_two_groups_by_one_tile_only(self):
        # (Both groups hold the same way, so what of the group is here reads alike.)
        halves = lambda g: [way(line=((200, 100), (250, 100))), way(line=((250, 100), (300, 100)), group=g)]
        r = self.differ(halves(0), halves(1))
        self.assertEqual(r["group, least m"], 6)
        self.assertGreater(r["group m"], 0)
        self.assertFalse(alike(P.compare(*two(a=routed(halves(0)), b=routed(halves(1))))))

    def test_two_streets_grouped_by_one_tile_only(self):
        ways = {"OSM/w1": np.array([(200, 100), (300, 100)], float), "OSM/w2": np.array([(200, 110), (300, 110)], float)}
        second = lambda g: way(line=((200, 110), (300, 110)), id="OSM/w2", sources=["OSM/w2"], group=g)
        r = self.differ([way(), second(0)], [way(), second(5)], ways, ways)
        self.assertEqual((r["group m"], r["chain m"]), (24, 0))
        # (A group's number is a window's own.)
        self.assertEqual(self.differ([way(), second(0)], [way(group=7), second(7)], ways, ways)["group m"], 0)

    def test_what_a_chain_has_far_away_is_a_name_and_not_a_decision_here(self):
        r = self.differ([way()], [way(sources=["OSM/w1", "OSM/w9"], id="OSM/w1+OSM/w9", surface="road/w9")])
        self.assertEqual((r["differ m"], r["named otherwise m"]), (0, 12))
        self.assertEqual((r["chain, whole m"], r["surface name m"], r["route id m"]), (12, 12, 12))

    def test_a_cut_in_another_place(self):
        halves = lambda x: [way(line=((200, 100), (x, 100))), way(line=((x, 100), (300, 100)), group=0)]
        self.assertEqual(self.differ(halves(248), halves(248))["cut m"], 0)
        self.assertEqual(self.differ(halves(248), halves(252))["cut m"], 1.0)  # (the two places)

    def test_heights_of_routes(self):
        r = self.differ([way()], [way(running=lambda s: 200.02 + 0 * s)])["height"]
        self.assertEqual((r["over 0.01 m"], r["over 0.05 m"], r["max"], r["of"]), (12, 0, 0.02, "OSM/w1"))

    def test_the_records_edge_cuts_a_way_in_two_ids(self):
        r = self.differ([way()], [way(sources=["OSM/w1~1"])], None, {"OSM/w1~1": np.array([(200, 100), (300, 100)], float)})
        self.assertEqual((r["route m"], r["differ m"], r["in one tile only m"]), (12, 0, 0))


class OfASolve(unittest.TestCase):
    def test_a_solve_as_plain_data(self):
        c = types.SimpleNamespace(id="OSM/w1", line=shapely.LineString([(200, 100), (300, 100)]), sources=["OSM/w1~2"], part="", support=np.full(101, "deck", object), status="fallback", fell=[(0.0, 50.0, None)])
        profile = types.SimpleNamespace(c=c, running=lambda s: 200 + 0 * s)
        s = types.SimpleNamespace(name="road/w1", members=[profile])
        t, kind, owner, level = sheet(EAST[0][1], flat)
        r = types.SimpleNamespace(found=[c], profiles=[profile], surfaces={3: s}, levels={"road/w1": 2}, mesh=types.SimpleNamespace(t=t, kind=kind, owner=owner, level=level))
        line = lambda y: shapely.LineString([(240, y), (260, y)])
        pairs = [(0, 1, line(1)), (0, 2, line(2)), (1, 2, line(3)), (2, 3, line(4))]
        x = P.side_of("0_0", EAST[0][1], r, {"pairs": pairs, "of": [0, 0, 1, 1], "unsure": [(0, 1, 20.0)], "blind": [(0, 2)], "join": [(0.1, 1, 2)]}, [3], {"OSM/w1~2": np.array([(200, 100), (300, 100)], float)})
        self.assertEqual([(w, how) for _, w, how in x.walls], [(False, "unseen"), (True, "blind"), (True, "level"), (False, "step")])
        self.assertEqual(x.surfaces, {"road/w1": ["OSM/w1"]})
        p = list(x.points["0_0/1_0"].values())
        self.assertEqual(len(p), 24)
        self.assertEqual({(q["support"], q["level"], q["name"]) for q in p}, {("deck", 2, "road/w1")})
        self.assertEqual([q["status"] for q in p], ["fallback"] * 12 + [""] * 12)

    def test_a_mesh_without_an_owner_for_each_triangle_is_refused(self):
        with self.assertRaises(ValueError):
            P.Side("0_0", EAST[0][1], np.zeros((2, 3, 3)), ["earth"], ["land/1"], [0])


class Told(unittest.TestCase):
    def test_the_reach_of_the_records_is_told_and_is_one(self):
        a, b = two(a={"reach": 90.0}, b={"reach": 90.0})
        self.assertEqual(P.compare(a, b)["records m"], [90.0, 90.0])
        self.assertIn("records read 90 m past the tile", P.markdown(P.compare(a, b)))
        self.assertIn("records read an unknown distance past the tile", P.markdown(P.compare(*two())))
        a, b = two(a={"reach": 90.0}, b={"reach": 300.0})
        self.assertIn("records read 90 m and 300 m past the tile", P.markdown(P.compare(a, b)))

    def test_what_one_tile_lacks_has_a_line_in_the_table(self):
        line = np.array([(245.0, 90.0), (255.0, 90.0)])
        text = P.markdown(P.compare(*two(a={"walls": [(line, True, "step")], **routed([way()])}, b=routed([way(line=((200, 160), (300, 160)), id="OSM/w5", sources=["OSM/w5"])]))))
        self.assertIn("| (a) line judged by one tile only | 10 |", text)
        self.assertIn("| (c) in one tile only | 12 |", text)
        self.assertIn("| (c) group, least that would have to change | 0 |", text)

    def test_the_table_has_a_line_for_each_measure(self):
        text = P.markdown(P.compare(*two(zb=lambda x, y: flat(x, y) + 0.2, a=routed([way()]), b=routed([way(status="unsurveyed")]))))
        self.assertIn("| (c) status | 12 | 12 m of route |", text)
        self.assertIn("| (d) heights over 50 mm | 250 | 250 m of edge | land 250 |", text)
        self.assertIn("(d) largest height difference | 0.200 m", text)


if __name__ == "__main__":
    unittest.main()
