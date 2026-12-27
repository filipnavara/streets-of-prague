"""terrain3_compare/seams.py on made-up meshes: tiles that meet read as clean, and each fault is
told by the metric that is for it. The meshes come from `solid.compile_`, over coarse cells."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely

from terrain3 import solid
from terrain3_compare import seams as S

A, B = (0, 0), (1, 0)       # they meet at x = 250
EDGE = "0_0|1_0"
CELL = 25


def ground(x, y):
    return 200 + 0.02 * x + 0.01 * y


def solve(box, stack, extra=()):
    """One window's mesh over CELL cells: `stack(middle, xy)` as `solid.compile_` asks for it."""
    x0, y0, x1, y1 = box
    xs, ys = (sorted({*range(int(a), int(b) + 1, CELL), *(e for e in more if a < e < b)}) for a, b, more in ((x0, x1, ()), (y0, y1, extra)))
    made = [shapely.box(a, c, b, d) for a, b in zip(xs, xs[1:]) for c, d in zip(ys, ys[1:])]
    return solid.compile_(made, lambda k, xy: stack(shapely.get_coordinates(made[k].centroid)[0], xy))


def tile(key, m):
    return S.TileMesh(*key, np.array(m.t), m.owner, m.kind, m.level)


def joint(stack, tiles=(A, B), extra=()):
    """The tiles as one window, cut."""
    i, j = zip(*tiles)
    return S.cut(tile((0, 0), solve((250 * min(i), 250 * min(j), 250 * max(i) + 250, 250 * max(j) + 250), stack, extra)), tiles)


def alone(stacks, extra=()):
    """Each tile a window of its own."""
    return {k: tile(k, solve((250 * k[0], 250 * k[1], 250 * k[0] + 250, 250 * k[1] + 250), s, extra)) for k, s in stacks.items()}


def land(lift=0.0, name="land/1", at=ground):
    return lambda c, xy: [(at(*xy.T) + lift, (name, "earth", 0), None, "")]


def street_and_deck(deck=lambda c: 100 < c[1] < 150, street=0.0, top=0.0, slab=1.0):
    """A street with a deck across it, 6 m up."""
    def stack(c, xy):
        z = ground(*xy.T)
        if not deck(c):
            return [(z + street, ("road/1", "asphalt", 0), None, "")]
        return [(z + street, ("road/1", "asphalt", 0), z + 6 + top - slab, "deck/road/2"), (z + 6 + top, ("road/2", "asphalt", 1), None, "")]
    return stack


def terrace(rise=2.0, x=250):
    """The land steps up by `rise` at a line across the plan."""
    return lambda c, xy: [(ground(*xy.T) + (rise if c[0] > x else 0), ("land/2" if c[0] > x else "land/1", "earth", 0), None, "")]


def with_(m, t, owner, kind, level):
    n = len(t)
    lv = [int(l) if f else None for f, l in zip(m.floor, m.level)]
    return S.TileMesh(m.i, m.j, np.vstack([m.t, t]), [*m.owner, *[owner] * n], [*m.kind, *[kind] * n], [*lv, *[level] * n])


def without(m, gone):
    keep = ~np.asarray(gone)
    lv = [int(l) if f else None for f, l in zip(m.floor, m.level)]
    return S.TileMesh(m.i, m.j, m.t[keep], m.owner[keep], m.kind[keep], [l for l, k in zip(lv, keep) if k])


def one(tiles, **k):
    return S.check(tiles, **k)["edges"][EDGE]


WALL_LINE = S.Survey(lines=[shapely.LineString([(250.3, -10), (250.3, 260)])])


class Clean(unittest.TestCase):
    def test_one_solve_cut_into_tiles_is_clean(self):
        for name, stack in (("land", land()), ("deck over street", street_and_deck()), ("terrace elsewhere", terrace(x=200))):
            with self.subTest(name):
                r = one(joint(stack))
                self.assertEqual(r["failed"], [])
                self.assertEqual((r["b"]["max dz"], r["c"]["slits"], r["g"]["walls m"]), (0, [], 0))

    def test_cells_that_straddle_the_edge_are_cut_alike(self):
        m = tile((0, 0), solve((-10, 0, 490, 250), street_and_deck()))
        r = one(S.cut(m, (A, B)))
        self.assertEqual(r["failed"], [])

    def test_four_tiles_and_their_corner(self):
        rep = S.check(joint(street_and_deck(), ((0, 0), (1, 0), (0, 1), (1, 1))))
        self.assertEqual(len(rep["edges"]), 4)
        self.assertTrue(rep["ok"])
        self.assertTrue(all(v["ok"] for v in rep["inside"].values()))
        self.assertEqual(rep["components"]["parts"], 2)
        self.assertAlmostEqual(rep["rim m"], 2000 + 4 * 50 + 4, delta=1)  # the outside, and at the deck's two ends its top, its soffit and its slab's two sides

    def test_two_solves_that_agree_are_clean(self):
        self.assertEqual(one(alone({A: street_and_deck(), B: street_and_deck()}))["failed"], [])

    def test_a_shared_metre_in_another_place_in_the_city(self):
        far = lambda c, xy: [(200 + 0.02 * (xy[:, 0] - 15000), ("land/1", "earth", 0), None, "")]
        rep = S.check(joint(far, ((60, 62), (61, 62))))
        self.assertTrue(rep["ok"], rep["edges"]["60_62|61_62"]["failed"])


class LevelChanges(unittest.TestCase):
    def test_a_wall_on_the_edge_at_a_surveyed_line_is_no_fault(self):
        r = one(joint(terrace()), survey=WALL_LINE)
        self.assertEqual(r["failed"], [])
        self.assertEqual((r["b"]["mismatch m"], r["b"]["level changes, walled m"]), (0, 250))
        self.assertEqual((r["g"]["surveyed m"], r["g"]["artificial m"]), (250, 0))

    def test_a_storey_high_wall_is_a_level_change_too(self):
        r = one(joint(terrace(6.0)), survey=WALL_LINE)
        self.assertEqual((r["failed"], r["b"]["one-sided m"]), ([], 0))

    def test_a_kerb_on_the_edge(self):
        r = one(joint(terrace(0.12)), survey=WALL_LINE)
        self.assertEqual((r["failed"], r["b"]["level changes, walled m"]), ([], 250))

    def test_the_same_wall_on_no_line_is_artificial(self):
        across = S.Survey(lines=[shapely.LineString([(240, y), (260, y)]) for y in range(0, 251, 2)])
        for s in (None, S.Survey(), across):
            r = one(joint(terrace()), survey=s)
            self.assertEqual((r["failed"], r["g"]["artificial m"]), (["g"], 250))

    def test_a_structures_outline_or_a_chains_end_excuses_a_wall_beside_it(self):
        s = S.Survey(structures=[shapely.LineString([(250, 0), (250, 100)])], ends=np.array([[250.5, 200.0]]))
        g = one(joint(terrace()), survey=s)["g"]
        self.assertAlmostEqual(g["structure m"], 101 + 2 * np.sqrt(0.75), delta=0.51)

    def test_the_same_step_without_its_wall_is_a_mismatch(self):
        r = one(alone({A: terrace(), B: terrace()}), survey=WALL_LINE)
        self.assertEqual(r["b"]["mismatch m"], 250)
        self.assertAlmostEqual(r["b"]["max dz"], 2, places=6)
        self.assertEqual(r["b"]["gap over 0.3 beside a line m"], 250)
        self.assertGreater(r["c"]["level m"], 499)
        self.assertEqual(r["failed"], ["b", "c"])

    def test_half_a_wall_does_not_close_it(self):
        t = joint(terrace())
        m = t[A] if t[A].wall.any() else t[B]
        k = np.flatnonzero(m.wall & (m.t[:, :, 1].max(1) <= 50))
        r = one({**t, (m.i, m.j): without(m, np.isin(np.arange(len(m.t)), k))}, survey=WALL_LINE)
        self.assertEqual((r["b"]["mismatch m"], r["b"]["level changes, walled m"]), (50, 200))
        self.assertEqual(r["b"]["faults"][0]["to"], 50)


class Floors(unittest.TestCase):
    def test_a_floor_on_one_side_only(self):
        r = one(alone({A: street_and_deck(), B: street_and_deck(deck=lambda c: False)}))
        self.assertEqual((r["b"]["one-sided m"], r["b"]["counts differ m"]), (50, 50))
        self.assertIn("b", r["failed"])

    def test_and_it_counts_though_walls_close_it(self):
        r = one(joint(street_and_deck(deck=lambda c: 100 < c[1] < 150 and c[0] < 250)))
        self.assertEqual((r["b"]["one-sided m"], r["b"]["max gap"]), (50, 0))
        self.assertIn("b", r["failed"])

    def test_a_storey_apart_with_no_wall_is_two_floors_not_one(self):
        r = one(alone({A: land(), B: land(6.0)}))
        self.assertEqual((r["b"]["one-sided m"], r["b"]["counts differ m"], r["b"]["mismatch m"]), (250, 0, 0))
        self.assertAlmostEqual(r["b"]["max gap"], 6, places=3)

    def test_two_centimetres_and_half_a_millimetre(self):
        r = one(alone({A: land(), B: land(0.02)}))
        self.assertEqual((r["b"]["mismatch m"], r["b"]["dz over m"]), (250, {"0.001": 250, "0.01": 250, "0.05": 0, "0.3": 0}))
        self.assertTrue(one(alone({A: land(), B: land(0.0004)}))["b"]["ok"])

    def test_the_deck_alone_is_off(self):
        r = one(alone({A: street_and_deck(), B: street_and_deck(top=0.1)}))
        self.assertEqual((r["b"]["mismatch m"], r["b"]["one-sided m"]), (50, 0))

    def test_a_soffit_alone_is_off(self):
        r = one(alone({A: street_and_deck(), B: street_and_deck(slab=1.3)}))
        self.assertEqual((r["b"]["mismatch m"], r["b"]["gap over m"]["0.05"], r["b"]["ok"]), (0, 50, False))
        self.assertAlmostEqual(r["b"]["max gap"], 0.3, places=4)

    def test_no_floor_at_all(self):
        t = joint(land())
        m = t[B]
        r = one({**t, B: without(m, (m.t[:, :, 0].min(1) <= 250) & (m.t[:, :, 1].max(1) <= 25))})
        self.assertGreaterEqual(r["b"]["no floor m"], 25 - S.STEP)
        self.assertEqual(r["failed"][:2], ["b", "c"])

    def test_a_floor_that_stops_short_of_the_edge(self):
        t = joint(land())
        v = t[B].t.copy()
        v[v[:, :, 0] == 250, 0] += 0.005
        r = one({**t, B: S.TileMesh(*B, v, t[B].owner, t[B].kind, [0] * len(v))})
        self.assertEqual(r["b"]["no floor m"], 250)

    def test_pairs(self):
        no, yes = lambda a, b: False, lambda a, b: True
        self.assertEqual(S.pairs([10, 16], [10.1, 16.2], no), ([(0, 0), (1, 1)], [], []))
        self.assertEqual(S.pairs([10, 16], [16], no), ([(1, 0)], [0], []))
        self.assertEqual(S.pairs([10], [16], no), ([], [0], [0]))
        self.assertEqual(S.pairs([10], [16], yes), ([(0, 0)], [], []))
        self.assertEqual(S.pairs([], [16], yes), ([], [], [0]))

    def test_unlike_spaces(self):
        inf = np.inf
        self.assertEqual(S.unlike([(0, inf)], [(2, inf)]), [[0, 2]])
        self.assertEqual(S.unlike([(0, 5), (6, inf)], [(6, inf)]), [[0, 5]])
        self.assertEqual(S.less([[0, 5]], [[1, 2], [4, 9]]), [(0, 1), (2, 4)])


class Whole(unittest.TestCase):
    def test_a_vertex_that_one_side_has_not(self):
        r = one(alone({A: land(), B: land()}, extra=(30,)) | alone({A: land()}))
        self.assertTrue(r["b"]["ok"])
        self.assertEqual(len(r["c"]["slits"]), 3)
        self.assertAlmostEqual(r["c"]["level m"], 50, places=2)

    def test_the_end_of_a_wall_that_crosses(self):
        wall = lambda rise: lambda c, xy: [(ground(*xy.T) + (rise if c[1] > 125 else 0), (f"land/{int(c[1] > 125)}", "earth", 0), None, "")]
        self.assertEqual(one(joint(wall(2.0)))["failed"], [])
        t = alone({A: wall(2.0), B: wall(2.0)})
        r = one({**t, B: without(t[B], t[B].wall)})
        self.assertAlmostEqual(r["c"]["upright m"], 2, places=3)
        self.assertEqual(r["failed"], ["c"])

    def test_a_wall_in_two_pieces_meets_a_wall_in_one(self):
        q = lambda x0, x1, z0, z1: np.array([[(x0, 9, z0), (x1, 9, z0), (x1, 9, z1)], [(x0, 9, z0), (x1, 9, z1), (x0, 9, z1)]], float)
        t = {A: with_(joint(land())[A], q(240, 250, 300, 302), "wall/x", "wall", None),
             B: with_(joint(land())[B], np.vstack([q(250, 260, 300, 301), q(250, 260, 301, 302)]), "wall/x", "wall", None)}
        self.assertEqual(S.check(t)["edges"][EDGE]["c"]["upright m"], 0)

    def test_a_face_twice_and_a_face_with_no_area(self):
        t = joint(terrace())
        k = A if t[A].wall.any() else B
        other = B if k == A else A
        w = t[k].t[t[k].wall]
        r = one({**t, other: with_(t[other], w, "wall/land/2", "wall", None)}, survey=WALL_LINE)
        self.assertEqual((r["c"]["doubled"], "c" in r["failed"]), (2 * len(w), True))
        z = ground(250, 10)
        r = one({**joint(land()), B: with_(joint(land())[B], [[(250, 10, z), (250, 12, z), (250, 11, z)]], "land/1", "earth", 0)})
        self.assertEqual(r["c"]["degenerate"], 1)

    def test_a_floor_in_two_parts(self):
        self.assertEqual(one(alone({A: land(), B: land(0.02)}))["c"]["parted"], ["land/1@0"])
        self.assertEqual(one(alone({A: land(), B: land(0.02, "land/9")}))["c"]["parted"], [])

    def test_openings_and_the_rim_are_not_slits(self):
        t = joint(land())
        hole = shapely.box(250, 0, 275, 25)
        t[B] = without(t[B], shapely.covers(hole, shapely.points(t[B].t[:, :, :2].mean(1))))
        self.assertAlmostEqual(S.check(t)["edges"][EDGE]["c"]["level m"], 25, places=1)
        rep = S.check(t, openings=hole)
        self.assertEqual((rep["edges"][EDGE]["c"]["slits"], rep["inside"]["1_0"]["slits"]), ([], []))
        self.assertGreater(rep["rim m"], 1400)

    def test_a_slit_inside_a_tile_is_that_tiles(self):
        t = joint(terrace(x=300))
        t[B] = without(t[B], t[B].wall)
        rep = S.check(t)
        self.assertEqual(rep["edges"][EDGE]["failed"], [])
        self.assertGreater(rep["inside"]["1_0"]["level m"], 499)


class Land(unittest.TestCase):
    def bent(self, reach, off=0.4):
        """B's own land is `off` too high and is drawn down to A's over `reach` m from the edge."""
        fine = lambda x, y: ground(x, y) + off * np.clip((x - 250) / reach, 0, 1)
        t = alone({A: land()})
        xs = np.r_[250, 250 + reach, np.arange(275, 501, 25)]
        made = [shapely.box(a, y, b, y + CELL) for a, b in zip(xs, xs[1:]) for y in range(0, 250, CELL)]
        m = solid.compile_(made, lambda k, xy: [(fine(*xy.T), ("land/1", "earth", 0), None, "")])
        return {**t, B: tile(B, m)}

    def test_a_ramp_to_the_edge(self):
        r = one(self.bent(2.0))
        self.assertEqual(r["failed"], ["e"])  # (it closes: nothing else sees it)
        self.assertAlmostEqual(r["e"]["crease at the edge"], 0.2, places=2)
        self.assertEqual(one(self.bent(8.0))["failed"], [])  # (0.05: under the limit, and told)
        self.assertAlmostEqual(one(self.bent(8.0))["e"]["crease at the edge"], 0.05, places=2)

    def test_a_bank_beside_the_edge_is_the_lands_own(self):
        bank = lambda x, y: ground(x, y) + np.clip(x - 275, 0, 25) * 0.5
        self.assertEqual(one(joint(land(at=bank)))["failed"], [])

    def test_a_bank_whose_foot_is_near_the_edge(self):
        bank = lambda x, y: ground(x, y) + np.clip(x - 250, 0, 3) * 0.1 + np.clip(x - 253, 0, 25) * 0.8
        t = self.bent(3.0)
        m = t[B]
        v = m.t.copy()
        v[:, :, 2] = bank(v[:, :, 0], v[:, :, 1])
        self.assertTrue(one({**t, B: S.TileMesh(*B, v, m.owner, m.kind, [0] * len(v))})["e"]["ok"])

    def test_a_step_at_the_edge_is_no_crease(self):
        self.assertEqual(one(alone({A: land(), B: land(1.0)}))["e"]["crease at the edge"], 0)

    def test_streets_are_not_land(self):
        self.assertEqual(one(joint(street_and_deck()))["e"]["land m"], 0)


class Walls(unittest.TestCase):
    def test_a_wall_where_both_sides_are_open(self):
        t = joint(land())
        z = ground(250, 0)
        w = np.array([[(250, 50, z), (250, 75, z), (250, 75, z + 2)], [(250, 50, z), (250, 75, z + 2), (250, 50, z + 2)]], float)
        r = one({**t, B: with_(t[B], w, "wall/land/1", "wall", None)}, survey=WALL_LINE)
        self.assertEqual((r["g"]["stray m"], r["g"]["ok"], r["b"]["ok"]), (25, False, True))

    def test_a_wall_shorter_than_the_step(self):
        t = joint(land())
        z = ground(250, 0)
        w = np.array([[(250, 50.01, z), (250, 50.05, z), (250, 50.05, z + 2)]], float)
        self.assertAlmostEqual(one({**t, B: with_(t[B], w, "wall/land/1", "wall", None)}, survey=WALL_LINE)["g"]["stray m"], 0.04, places=3)


class Record(unittest.TestCase):
    """(a), judged on each piece of the edge, at both its ends."""
    step = staticmethod(lambda c, xy: [(ground(*xy.T) + (2.0 if c[1] > 125 else 0), (f"land/{int(c[1] > 125)}", "earth", 0), None, "")])

    def a(self, tiles, rec):
        r = one(tiles, records={EDGE: rec})
        self.assertEqual("a" in r["failed"], not r["a"]["ok"])
        return r["a"]

    def rec(self, tiles, writer="0_0"):
        return S.record_of(tiles[A], S.Edge(A, B), writer)

    def test_a_record_of_the_edge_is_met_by_both(self):
        for name, stack in (("land", land()), ("deck", street_and_deck()), ("kerb across", self.step)):
            with self.subTest(name):
                t = joint(stack)
                self.assertTrue(self.a(t, self.rec(t))["ok"])
                self.assertTrue(self.a(t, self.rec(t, None))["ok"])
        self.assertEqual([len(p) for p in self.rec(joint(street_and_deck())).segments], [1] * 4 + [2] * 2 + [1] * 4)
        self.assertEqual(self.rec(joint(land())).segments[1], [((205250, 205500), ("land/1", 0, "earth"), None, "")])

    def test_one_surface_with_two_heights_at_a_vertex(self):
        """The land is one surface 2 m up past the middle of the edge: at that vertex it has two
        real heights, and only the pieces say which side has which."""
        one_name = lambda up: lambda c, xy: [(ground(*xy.T) + (2.0 if (c[1] > 125) == up else 0), ("land/1", "earth", 0), None, "")]
        t = joint(one_name(True))
        rec = self.rec(t)
        lo, hi = (next(p for p in rec.segments[n]) for n in (4, 5))
        self.assertEqual((lo[0][1], hi[0][0]), (206250, 208250))
        self.assertTrue(self.a(t, rec)["ok"])
        # The step moved one vertex on in the later tile: every height it has at each vertex but one is still there.
        moved = lambda c, xy: [(ground(*xy.T) + (2.0 if c[1] > 150 else 0), ("land/1", "earth", 0), None, "")]
        r = self.a({**t, B: alone({B: moved})[B]}, rec)
        self.assertEqual([(f["from"], f["to"], f["what"]) for f in r["b"]["faults"]], [(125000, 150000, "open against the record")])
        self.assertFalse(self.a({A: alone({A: moved})[A], B: t[B]}, rec)["ok"])

    def test_a_millimetre_off(self):
        t = joint(land())
        rec = self.rec(t)
        (lo, tag, hi, over), = rec.segments[3]
        rec.segments[3] = [((lo[0], lo[1] + 1), tag, hi, over)]  # (at one of its ends only)
        r = self.a(t, rec)
        self.assertEqual([r[k]["faults"][0]["what"] for k in "ab"], ["not as recorded", "a millimetre off the record"])
        self.assertEqual(r["b"]["faults"][0]["from"], 75000)

    def test_the_later_tile_may_step_where_a_wall_closes_it(self):
        t = joint(terrace())
        rec = self.rec(t)  # (the land west of the step: b's lies 2 m above it)
        r = self.a(t, rec)
        self.assertEqual((r["ok"], r["b"]["steps, walled m"]), (True, 250))
        rec.writer = "1_0"
        self.assertFalse(self.a(t, rec)["ok"])  # (the one who wrote it may not)
        r = self.a(alone({A: terrace(), B: terrace()}), self.rec(t))
        self.assertEqual({f["what"] for f in r["b"]["faults"]}, {"open against the record"})

    def test_a_ceiling_counts(self):
        t = joint(street_and_deck())
        rec = self.rec(t)
        r = self.a({A: t[A], B: alone({B: street_and_deck(slab=1.001)})[B]}, rec)
        self.assertEqual([(f["from"], f["what"]) for f in r["b"]["faults"]], [(100000, "a millimetre off the record"), (125000, "a millimetre off the record")])

    def test_a_vertex_the_record_has_not(self):
        t = joint(land())
        r = self.a({A: t[A], B: alone({B: land()}, extra=(30,))[B]}, self.rec(t))
        self.assertEqual((r["a"]["stations"], r["b"]["stations"], r["ok"]), ([], [30000], False))

    def test_a_record_that_is_not_this_edges(self):
        t = joint(land())
        rec = self.rec(t)
        with self.assertRaises(ValueError):
            self.a(t, S.EdgeRecord(rec.vertices, rec.segments[1:], "0_0"))
        with self.assertRaises(ValueError):
            self.a(t, S.EdgeRecord(rec.vertices, rec.segments, "5_5"))


class Shell(unittest.TestCase):
    """The one-go shell as the reference of (b) and (g)."""
    ends = staticmethod(street_and_deck(deck=lambda c: 100 < c[1] < 150 and c[0] < 250))  # the deck ends on the edge

    def unwalled(self, t):
        return {k: without(m, m.wall & (np.abs(m.t[:, :, 0] - 250) < 1e-6).all(1)) for k, m in t.items()}

    def test_a_one_sided_floor_with_and_without_walls_and_reference(self):
        t = joint(self.ends)
        self.assertGreater(sum(len(m.t) for m in t.values()), sum(len(m.t) for m in self.unwalled(t).values()))
        other = joint(street_and_deck(deck=lambda c: False))
        longer = joint(street_and_deck(deck=lambda c: 100 < c[1] < 175 and c[0] < 250))
        for name, tiles, shell, ok in (("walls, the shell has it", t, t, True), ("walls, no shell", t, None, False), ("walls, the shell has no such floor", t, other, False),
                                       ("no walls, the shell has it", self.unwalled(t), t, False), ("no walls, no shell", self.unwalled(t), None, False),
                                       ("longer than the shell's", longer, t, False)):
            with self.subTest(name):
                r = one(tiles, shell=shell, survey=WALL_LINE)
                self.assertEqual(r["b"]["ok"], ok)
        r = one(t, shell=t)
        self.assertEqual((r["failed"], r["b"]["one-sided m"], r["b"]["one-sided, as the shell m"]), ([], 50, 50))
        r = one(longer, shell=t)
        self.assertEqual((r["b"]["one-sided m"], r["b"]["one-sided, as the shell m"], r["b"]["faults"][0]["from"]), (75, 50, 150))

    def test_the_shells_floor_must_be_as_high_and_as_named(self):
        t = joint(self.ends)
        for what in ({"top": 0.01}, {"slab": 1.01}, {"street": 0.01}):
            with self.subTest(what):
                self.assertFalse(one(t, shell=joint(street_and_deck(deck=lambda c: 100 < c[1] < 150 and c[0] < 250, **what)))["b"]["ok"])
        named = {k: S.TileMesh(m.i, m.j, m.t, [o.replace("road/2", "road/9") for o in m.owner], m.kind, [int(l) if f else None for f, l in zip(m.floor, m.level)]) for k, m in t.items()}
        self.assertFalse(one(t, shell=named)["b"]["ok"])

    def test_the_shell_excuses_no_mismatch(self):
        """What the shell has is no excuse for two floors that miss each other."""
        t = alone({A: land(), B: land(0.02)})
        self.assertEqual(one(t, shell=t)["failed"], ["b", "c"])

    def test_a_step_on_the_edge_that_the_shell_has_or_lacks(self):
        t, flat = joint(terrace(0.2)), joint(land())
        for name, shell, survey, ok in (("has", t, None, True), ("lacks", flat, None, False), ("lacks, though surveyed", flat, WALL_LINE, False),
                                        ("no shell", None, None, False), ("no shell, surveyed", None, WALL_LINE, True)):
            with self.subTest(name):
                g = one(t, shell=shell, survey=survey)["g"]
                self.assertEqual((g["ok"], g["not in the shell m"]), (ok, 250 if shell is flat else 0))
        # A wall higher than the shell's, and one the tiles lack (that is (b)'s, and told here).
        self.assertFalse(one(joint(terrace(0.3)), shell=t)["g"]["ok"])
        g = one(alone({A: terrace(0.2), B: terrace(0.2)}), shell=t)["g"]
        self.assertEqual((g["ok"], g["only in the shell m"]), (True, 250))

    def test_a_stray_wall_is_judged_by_the_shell_too(self):
        t = joint(land())
        z = ground(250, 0)
        w = np.array([[(250, 50, z), (250, 75, z), (250, 75, z + 2)], [(250, 50, z), (250, 75, z + 2), (250, 50, z + 2)]], float)
        t = {**t, B: with_(t[B], w, "wall/land/1", "wall", None)}
        self.assertTrue(one(t, shell=t)["g"]["ok"])
        self.assertFalse(one(t, shell=joint(land()), survey=WALL_LINE)["g"]["ok"])

    def test_a_shell_in_one_piece_is_cut(self):
        whole = tile((0, 0), solve((0, 0, 500, 250), self.ends))
        self.assertEqual(one(joint(self.ends), shell=whole)["failed"], [])
        with self.assertRaises(ValueError):
            S.check(joint(self.ends), shell={A: whole})


class Steps(unittest.TestCase):
    def told(self, t, **k):
        r = S.check(t, **k)["steps on no line"]
        return r["tile edges"]["steps m"], r["other grid lines"]["steps m"]

    def test_a_step_counts_alike_on_a_tile_edge_and_on_another_grid_line(self):
        self.assertEqual(self.told(joint(terrace())), (250, 0))
        self.assertEqual(self.told(joint(terrace(x=200))), (0, 250))
        self.assertEqual(self.told(joint(terrace(0.2))), (250, 0))
        r = S.check(joint(terrace(0.2)))["steps on no line"]
        self.assertEqual((r["tile edges"]["over 0.3 m"], r["tile edges"]["per 1000 m"], r["tile edges"]["line m"], r["other grid lines"]["line m"]), (0, 1000, 250, 2 * 2 * 99 * 250))

    def test_whether_the_shell_has_it_or_not(self):
        t = joint(terrace())
        self.assertEqual(self.told(t, shell=t), (250, 0))

    def test_not_on_a_surveyed_line_nor_off_the_grid_nor_on_the_rim(self):
        self.assertEqual(self.told(joint(terrace()), survey=WALL_LINE), (0, 0))
        off = tile(A, solve((0, 0, 250, 250), terrace(x=101), extra=()))
        self.assertEqual(self.told({A: off, B: joint(land())[B]}), (0, 250))  # (the cells step at x = 100, a grid line ...)
        self.assertEqual(self.told({A: off, B: joint(land())[B]}, phase=S.MAP_PHASE), (0, 0))  # (... but none of the map's)
        rim = joint(land())
        w = np.array([[(500, 0, 210), (500, 9, 210), (500, 9, 212)], [(500, 0, 210), (500, 9, 212), (500, 0, 212)]], float)
        self.assertEqual(self.told({**rim, B: with_(rim[B], w, "wall/x", "wall", None)}), (0, 0))


class Frozen(unittest.TestCase):
    def test_the_limit_for_creases_is_frozen(self):
        """(e)'s limit was fixed before the first block result. A change here is a change of the bar."""
        self.assertEqual((S.CREASE, S.RUN, S.TIMES, S.BESIDE, S.CONTROL), (0.10, 10.0, 2.0, 5, 20))


class Interface(unittest.TestCase):
    def test_what_was_not_run_is_told(self):
        r = one(joint(land()))
        self.assertEqual(r["not run"], ["a", "d", "f"])

    def test_a_kept_solve_is_read(self):
        import pickle
        m = solve((0, 0, 250, 250), land())
        with tempfile.TemporaryDirectory() as f:
            p = Path(f) / "0_0.pkl"
            p.write_bytes(pickle.dumps({"t": np.array(m.t) - [*S.ORIGIN, 0], "owner": m.owner, "kind": m.kind, "level": m.level,
                                        "survey": {"lines": [("wall", 0, np.array([[0, 0, 1], [5, 0, 1.0]]))], "areas": [], "ends": np.zeros((0, 2))}}))
            got, s = S.load(p)
        self.assertLess(np.abs(got.t - np.array(m.t)).max(), 1e-9)
        self.assertEqual(len(s.lines), 1)


class CommandLine(unittest.TestCase):
    def test_a_folder_with_its_shell_and_records(self):
        import contextlib, io, json, pickle, sys
        from unittest import mock
        stack = Shell.ends
        t = joint(stack)
        off = [*S.ORIGIN, 0]
        keep = lambda m: pickle.dumps({"t": m.t - off, "owner": list(m.owner), "kind": list(m.kind), "level": [int(l) if f else None for f, l in zip(m.floor, m.level)]})
        with tempfile.TemporaryDirectory() as f:
            f = Path(f)
            (f / "m").mkdir()
            for m in t.values():
                (f / "m" / f"{m.key}.pkl").write_bytes(keep(m))
            (f / "shell.pkl").write_bytes(keep(tile((0, 0), solve((0, 0, 500, 250), stack))))
            (f / "rec.pkl").write_bytes(pickle.dumps({EDGE: S.record_of(t[A], S.Edge(A, B), "0_0")}))

            def run(*more):
                with mock.patch.object(sys, "argv", ["seams", str(f / "m"), "--out", str(f / "out.json"), *map(str, more)]), contextlib.redirect_stdout(io.StringIO()) as said:
                    code = S.main()
                return code, json.loads((f / "out.json").read_text(encoding="utf-8"))["edges"][EDGE]["failed"], said.getvalue()
            self.assertEqual(run()[:2], (1, ["b", "g"]))
            code, failed, said = run("--shell", f / "shell.pkl", "--records", f / "rec.pkl")
            self.assertEqual((code, failed), (0, []))
            self.assertIn("not run: d, f", said)


if __name__ == "__main__":
    unittest.main()
