"""The outline of a cover (decks, roofs, buildings) is a fact of the records: how far they were
read past a place does not move it there.

    .venv/bin/python -m unittest test_terrain3_covers
"""
import unittest

import numpy as np
import shapely

from terrain3 import corridors as C
from terrain3.build import evidence, plan, restrict
from terrain3.evidence import Work

FAR, NEAR_BY = [0, 0, 600, 200], [0, 0, 200, 200]  # m: what two reads hold
HERE = shapely.box(20, 20, 120, 180)               # and what both must say the same of
EDGE = shapely.box(20, 20, 200, 180)               # (to the edge of the shorter one)


def area(name, *p, kind="road", level=1):
    return {"id": name, "kind": kind, "level": level, "rings": [np.array([*p, p[0]], float)]}


def way(name, *p, **tags):
    return {"id": name, "tags": {"highway": "footway", **tags}, "nodes": [], "pts": np.array(p, float)}


def records(areas=(), ways=()):
    return {"manifest": {}, "rails": [], "lines": [], "areas": list(areas), "ways": list(ways), "rooms": [],
            "lidar": {"x0": 0, "y0": 0, "z": np.zeros((201, 601))}}


def reads(areas=(), ways=()):
    return [restrict(records(areas, ways), b) for b in (NEAR_BY, FAR)]


def apart(a, b, zone=HERE):
    """How far the outlines of two geometries lie from each other in `zone`, at most."""
    a, b = (shapely.boundary(shapely.intersection(g, zone)) for g in (a, b))
    if a.is_empty or b.is_empty:
        return 0.0 if a.is_empty and b.is_empty else np.inf
    return max(shapely.distance(q, shapely.points(shapely.get_coordinates(p))).max() for p, q in ((a, b), (b, a)))


def decks(n, seed=3):
    """A band of paving in many surfaces that overlap, `n` of them eastwards."""
    r = np.random.default_rng(seed)
    out = []
    for k in range(n):
        x, y = 5 + 12 * (k // 8) + r.uniform(-3, 3), 20 + 20 * (k % 8) + r.uniform(-3, 3)
        a = np.sort(r.uniform(0, 2 * np.pi, 9))
        out.append(area(f"a{k}", *np.round(np.column_stack([x + 13 * np.cos(a), y + 13 * np.sin(a)]), 4)))
    return out


class Outlines(unittest.TestCase):
    def test_joined_surfaces_do_not_move_with_what_lies_far_off(self):
        near, far = (C.Areas(d) for d in reads(decks(370)))
        self.assertLess(apart(near.union("aloft", 1), far.union("aloft", 1)), 1e-6)
        self.assertLess(apart(C.carried(near), C.carried(far)), 1e-6)

    def test_the_grid_stays_in_the_joined_surfaces(self):
        """Put on a grid, a geometry takes every later union with it."""
        g = C.Areas(records(decks(20))).union("aloft", 1)
        self.assertEqual(shapely.get_precision(g), 0)
        fine = shapely.box(0.0012, 0.0034, 300.0056, 200.0078)
        self.assertAlmostEqual(shapely.union_all([g, fine]).bounds[0], min(0.0012, g.bounds[0]), 9)

    def test_a_growing_outline_does_not_depend_on_where_its_ring_begins(self):
        """A round outline surveyed twice, a centimetre apart: notches a millimetre deep."""
        p = shapely.get_coordinates(shapely.union_all([shapely.Point(x, 0.3 * x).buffer(6) for x in (0, 0.01)]))[:-1]
        yard = shapely.box(-30, -30, 30, 30).exterior.coords
        def moves(grow, solid):
            g = [grow(shapely.Polygon(q) if solid else shapely.Polygon(yard, [q])) for q in (np.roll(p, k, axis=0) for k in range(len(p)))]
            return max(shapely.hausdorff_distance(g[0].boundary, h.boundary) for h in g)
        for d in (1.5, 4.0):
            self.assertLess(moves(lambda g: C.grown(g, d), True), 1e-6)
            self.assertLess(moves(lambda g: C.shrunk(g, d), False), 1e-6)
            # (GEOS's own does. If a later GEOS doesn't, this shape tells nothing: find another.)
            self.assertGreater(moves(lambda g: g.buffer(d), True), 1e-3)
            self.assertGreater(moves(lambda g: g.buffer(-d), False), 1e-3)

    def test_grown_and_shrunk_take_every_part_and_hole(self):
        g = shapely.MultiPolygon([shapely.box(0, 0, 20, 20).difference(shapely.box(5, 5, 15, 15)), shapely.box(40, 0, 60, 20)])
        for d in (1.0, 2.5):
            self.assertLess(C.grown(g, d).symmetric_difference(g.buffer(d)).area, 0.05)
            self.assertLess(C.shrunk(g, d).symmetric_difference(g.buffer(-d)).area, 0.05)
        self.assertTrue(C.grown(shapely.Polygon(), 1.0).is_empty)
        self.assertTrue(C.shrunk(shapely.Polygon(), 1.0).is_empty)

    def test_surfaces_less_than_the_grid_apart_are_one(self):
        """Two outlines of one deck, 4 mm between them, on no whole centimetre: the joined
        surface is on the grid, and has no slit."""
        a = C.Areas(records([area("w", (30, 30), (60, 30), (60, 50), (30, 50)), area("e", (60.004, 30), (90.003, 30), (90.003, 50), (60.004, 50))]))
        self.assertEqual(len(a.of("aloft", 1)), 1)
        p = shapely.get_coordinates(a.union("aloft", 1))
        np.testing.assert_allclose(p, np.round(p, 2), atol=1e-9)

    def test_what_is_carried_and_how_far_round_it(self):
        a = [area("street", (30, 30), (50, 30), (50, 50), (30, 50)), area("track", (70, 30), (90, 30), (90, 50), (70, 50), kind="rail"),
             area("low", (110, 30), (130, 30), (130, 50), (110, 50), level=0), area("low track", (150, 30), (170, 30), (170, 50), (150, 50), kind="rail", level=0),
             area("house", (30, 100), (50, 100), (50, 120), (30, 120), kind="building")]
        g = C.carried(C.Areas(records(a)))
        self.assertLess(g.symmetric_difference(shapely.union_all([shapely.box(30, 30, 50, 50), shapely.box(70, 30, 90, 50)]).buffer(1.5)).area, 0.01)

    def test_a_roof_at_one_end_of_a_bridge_leaves_its_other_end(self):
        """Bridge outline with a spur 0.4 m wide at x = 60; the building it lands on is at 500."""
        bridge = area("b", (30, 90), (60, 90), (60, 80), (60.4, 80), (60.4, 90), (550, 90), (550, 110), (30, 110), kind="bridge")
        paving = area("p", (300, 92), (549, 92), (549, 108), (300, 108))
        house = area("h", (480, 70), (560, 70), (560, 130), (480, 130), kind="building", level=0)
        near, far = (C.grounded(d)[0] for d in reads([bridge, paving, house]))
        self.assertTrue(any("^" in a["id"] for a in far["areas"] if a["kind"] == "bridge"))  # (it was cut there)
        union = lambda d: shapely.union_all([C.polygon(a) for a in d["areas"] if a["kind"] == "bridge"])
        self.assertLess(apart(union(near), union(far)), 1e-6)

    def test_the_outline_stays_as_surveyed_a_little_past_the_roof(self):
        """A spur 0.4 m wide 6 m from the roof, no thread the roof has left."""
        bridge = area("b", (30, 90), (473, 90), (473, 80), (473.4, 80), (473.4, 90), (550, 90), (550, 110), (30, 110), kind="bridge")
        paving = area("p", (300, 92), (549, 92), (549, 108), (300, 108))
        house = area("h", (480, 70), (560, 70), (560, 130), (480, 130), kind="building", level=0)
        d = C.grounded(restrict(records([bridge, paving, house]), FAR))[0]
        g = shapely.union_all([C.polygon(a) for a in d["areas"] if a["kind"] == "bridge"])
        self.assertFalse(g.contains(shapely.Point(500, 100)))  # (it was cut at the roof)
        self.assertAlmostEqual(g.intersection(shapely.box(472, 79, 475, 89.9)).area, 0.4 * 9.9, 6)

    def test_threads_beside_the_roof_still_go(self):
        bridge = area("b", (30, 90), (550, 90), (550, 110), (30, 110), kind="bridge")
        paving = area("p", (300, 90.2), (550, 90.2), (550, 110), (300, 110))
        house = area("h", (480, 90.6), (560, 90.6), (560, 130), (480, 130), kind="building", level=0)
        d = C.grounded(restrict(records([bridge, paving, house]), FAR))[0]
        g = shapely.union_all([C.polygon(a) for a in d["areas"] if a["kind"] == "bridge"])
        self.assertFalse(g.intersects(shapely.box(490, 89, 540, 90.25)))


class Ways(unittest.TestCase):
    def test_a_deck_is_one_whole_though_the_read_cuts_it(self):
        """A way at layer 1 comes back into the read box in two pieces; only one of them is
        over the passage that makes the way a deck."""
        loop = way("w", (100, 40), (100, 60), (260, 60), (260, 140), (100, 140), (100, 160), layer="1")
        passage = way("p", (80, 50), (120, 50), tunnel="building_passage")
        near, far = reads(ways=[loop, passage])
        self.assertEqual(sum(w["id"].startswith("w") for w in near["ways"]), 2)
        self.assertEqual({w["id"] for w in near["ways"] if w["id"].startswith("w")}, set(C.decked(near)))
        self.assertLess(apart(C.under_decks(near), C.under_decks(far)), 1e-6)

    def test_a_covered_area_the_read_cuts_is_still_an_area(self):
        yard = way("y", (60, 40), (260, 40), (260, 160), (60, 160), (60, 40), covered="yes", area="yes")
        near, far = reads(ways=[yard])
        self.assertTrue(C.floored(near).contains(shapely.Point(110, 100)))
        self.assertLess(apart(C.floored(near), C.floored(far)), 1e-6)

    def test_a_deck_is_one_over_a_passage_it_meets_past_the_read(self):
        """Both are cut; they cross at (230, 40), which only the longer read holds."""
        deck, passage = way("w", (100, 160), (230, 160), (230, 20), layer="1"), way("p", (100, 40), (260, 40), tunnel="building_passage")
        near, far = reads(ways=[deck, passage])
        self.assertEqual((set(C.decked(near)), set(C.decked(far))), ({"w"}, {"w"}))
        self.assertLess(apart(C.under_decks(near), C.under_decks(far), EDGE), 1e-6)

    # (The next three to the very edge of the read. A way's piece ends up to 5 m before it, at the
    # last of its points inside, here at x = 196: what is round the way must not.)
    def test_a_covered_way_the_read_cuts_is_covered_to_the_edge(self):
        near, far = (C.floored(d) for d in reads(ways=[way("c", (100, 60), (244, 60), covered="yes")]))
        self.assertTrue(near.contains(shapely.Point(199.5, 61.5)))
        self.assertLess(apart(near, far, EDGE), 1e-6)

    def test_a_street_on_a_roof_reads_its_lidar_to_the_edge(self):
        house = area("h", (90, 30), (300, 30), (300, 90), (90, 90), kind="building", level=0)
        near, far = (C.tops(d)["s"] for d in reads([house], [way("s", (100, 60), (244, 60), highway="residential", layer="1")]))
        self.assertTrue(near.contains(shapely.Point(199.5, 61.5)))
        self.assertLess(apart(near, far, EDGE), 1e-6)

    def test_a_roof_over_a_passage_is_a_deck_to_the_edge(self):
        house = area("h", (90, 30), (300, 30), (300, 90), (90, 90), kind="building", level=0)
        roof = area("r", (95, 35), (295, 35), (295, 85), (95, 85))
        passage = way("p", (100, 60), (244, 60), highway="residential", tunnel="building_passage")
        up = lambda d: shapely.union_all([C.polygon(a) for a in C.grounded(d)[0]["areas"] if a["level"] > 0])
        near, far = (up(d) for d in reads([house, roof], [passage]))
        self.assertTrue(near.contains(shapely.Point(199.5, 61.5)) and not near.contains(shapely.Point(199.5, 80)))
        self.assertLess(apart(near, far, EDGE), 1e-6)

    def test_a_way_that_is_not_cut_is_kept_as_it_was(self):
        w = restrict(records(ways=[way("w", (20, 20), (50, 20))]), NEAR_BY)["ways"][0]
        self.assertNotIn("whole", w)

    def test_what_is_cut_twice_keeps_its_first_course(self):
        w = [way("w", (20, 100), (400, 100))]
        once, twice = restrict(records(ways=w), [0, 0, 100, 200]), restrict(restrict(records(ways=w), NEAR_BY), [0, 0, 100, 200])
        self.assertTrue(np.array_equal(once["ways"][0]["whole"], twice["ways"][0]["whole"]))


class Stages(unittest.TestCase):
    """What the solve's stages themselves take for the outline, of two reads. A round deck
    surveyed twice, a centimetre apart, goes on far to the east: where its outline begins depends
    on the read, and GEOS's own margin then moves by 2.8 mm at 1.5 m, and by 0.3 mm at 4 m."""
    OUT = [[20, 20, 120, 180]]
    BETWEEN = 72.806, 96.4986  # (1.4 mm inside the old margin's edge by the one read, and outside by the other)

    def twice(self):
        turn = np.arange(32) * np.pi / 16
        rim = np.column_stack([70 + 3 * np.cos(turn), 100 + 3 * np.sin(turn)])
        shape = shapely.union_all([shapely.Polygon(rim), shapely.Polygon(rim - 0.01)])
        ring = np.round(shapely.get_coordinates(shape), 2)[:0:-1]
        return [area("round", *ring), area("strip", (70, 98), (260, 98), (260, 102), (70, 102)),
                area("far", (250, 90), (300, 40), (420, 60), (420, 150), (250, 103))]

    def works(self, *stages, ways=()):
        out = []
        for d in reads(self.twice(), ways):
            w = Work(d, self.OUT)
            for stage in stages:
                stage(w)
            out.append(w)
        return out

    def test_the_shape_tells_the_old_margin_from_the_new(self):
        """(If a later GEOS does not move it, the tests here tell nothing: find another shape.)"""
        old = [C.Areas(d).union("aloft", 1).buffer(1.5) for d in reads(self.twice())]
        self.assertGreater(apart(*old), 1e-3)
        new = [C.carried(C.Areas(d)) for d in reads(self.twice())]
        self.assertGreater(apart(*(g.buffer(4) for g in new)), 1e-4)
        self.assertGreater(apart(*(g.buffer(4).buffer(-4) for g in new)), 1e-4)

    def test_the_decks_margins_in_the_evidence(self):
        near, far = self.works(evidence)
        self.assertLess(apart(near.over, far.over), 1e-6)
        self.assertLess(apart(near.by_deck, far.by_deck), 1e-6)
        # (4 m round the margin of 1.5 m.)
        self.assertLess(near.by_deck.symmetric_difference(near.over.buffer(4)).area, 0.05)

    def test_what_the_plan_does_not_look_under(self):
        near, far = self.works(evidence, plan)
        self.assertLess(apart(near.dark, far.dark), 1e-6)

    def test_what_a_street_sees_beside_a_deck(self):
        """One of its stations is where the old margin was one read's and not the other's."""
        x, y = self.BETWEEN
        near, far = self.works(evidence, ways=[way("s", (x - 40, y), (x + 40, y), highway="residential")])
        seen = [[(round(o[0], 6), o[4]) for o in c.seen] for w in (near, far) for c in w.found]
        self.assertEqual(len(seen), 2)
        self.assertTrue(any(name == "ipr_lidar" for _, name in seen[0]))
        self.assertEqual(seen[0], seen[1])


if __name__ == "__main__":
    unittest.main()
