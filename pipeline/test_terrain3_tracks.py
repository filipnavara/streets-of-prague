"""What tells a track's height: its own surveyed heights or those on both sides of a deck, and then it is
no fallback (`corridors.lone`, `beside`, `reaches`); and what tells that a siding the survey lacks lies
under a viaduct (`beneath_it`). Places by hand.

    .venv/bin/python -m unittest test_terrain3_tracks
"""
import types
import unittest
from unittest import mock

import numpy as np
import shapely

import test_terrain3_build as T
from terrain3 import corridors as C, trace

X = np.arange(0.0, 201.0)


def axis(y, z, name=None, at=None, mode="tram"):
    """A track along y: heights `z` (a number, or one for each of `at`) at stations `at`, every 20 m."""
    at = np.arange(0.0, 201.0, 20) if at is None else np.asarray(at, float)
    return {"id": f"DI/{name or y}/0", "mode": mode, "name": None, "accuracy": [], "pts": np.column_stack([at, np.full(len(at), float(y)), np.broadcast_to(np.asarray(z, float), at.shape)])}


def tracks(*rails, ground=200.0, areas=(), ways=()):
    z = np.tile(np.broadcast_to(np.asarray(ground, float), X.shape), (101, 1))
    return {"manifest": {}, "rails": list(rails), "lines": [], "areas": list(areas), "ways": list(ways), "rooms": [], "lidar": {"x0": 0, "y0": 0, "z": z}}


def corridor(y=50.0, length=200.0, support="ground", z=200.0, name="DI/1/0", mode="tram", at=None):
    c = C.Corridor(name, mode, shapely.LineString([(0, y), (length, y)]), [name])
    n = len(c.s)
    c.rough, c.support, c.traced, c.blank, c.bare = np.full(n, float(z)), np.full(n, support, object), np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    return c


heights = lambda c, *sz: [(float(s), 0.0, float(z), 0.05, c.sources[0]) for s, z in sz]


class Told(unittest.TestCase):
    def test_how_far_apart_two_heights_tell_what_is_between(self):
        self.assertTrue(C.reaches(48.9))
        self.assertFalse(C.reaches(49.1))
        c = corridor()
        self.assertTrue(C.lone(c, []).all())
        k = np.flatnonzero(C.lone(c, heights(c, (20, 200), (60, 200), (120, 200))))
        self.assertEqual((k.min(), 70 < k[k > 10].min() <= 71, 109 <= k[(k > 60) & (k < 120)].max() < 110, 131 in k, 40 in k), (0, True, True, True, False))

    def test_a_track_is_told_by_the_one_beside_it(self):
        a, sz = corridor(), [(s, 200.0) for s in range(0, 201, 40)]
        for o, says in ((corridor(53.5, name="DI/2/0"), True), (corridor(55, name="DI/2/0"), False), (corridor(53.5, name="DI/2/0", support="deck"), False), (corridor(53.5, name="DI/2/0", z=204), False)):
            self.assertEqual(C.beside(a, [a, o], {id(a): [], id(o): heights(o, *sz)}).all(), says)
            self.assertEqual(C.beside(a, [a, o], {id(a): [], id(o): heights(o, *sz)}).any(), says)
        self.assertFalse(C.beside(a, [a], {id(a): heights(a, *sz)}).any())

    def test_only_what_nothing_tells_is_a_fallback(self):
        untold, cover = np.ones(201, bool), types.SimpleNamespace(rough=lambda c: c.rough)
        for sz, want in (([(0, 200), (40, 200), (80, 200), (200, 200)], [(90.5, 189.5)]), ([(s, 200) for s in range(0, 201, 40)], [])):
            c = corridor()
            own = heights(c, *sz)
            self.assertTrue(C.mend(c, C.UNDER, untold.copy(), own, [], [], cover, C.lone(c, own)))
            self.assertEqual([(a, b) for a, b, _ in C.stretches(c)] if c.fell or c.status else [], want)
            self.assertEqual(c.status, "fallback" if want else "")

    def deck(self, wide, *more):
        """A tram with no heights of its own under a street's deck `wide` across."""
        a, b = 100 - wide / 2, 100 + wide / 2
        ring = lambda *p: [np.array([*p, p[0]], float)]
        ways = [{"id": "OSM/tram", "tags": {"railway": "tram"}, "nodes": [], "pts": np.array([[0.0, 50], [200, 50]])}]
        lines = []
        d = tracks(axis(50, np.nan), areas=[{"id": "area/top", "kind": "deck", "level": 1, "rings": ring((a, 0), (b, 0), (b, 100), (a, 100))}, *more], ways=ways, ground=np.where(np.abs(X - 100) < wide / 2, 206.0, 200.0))
        d["lines"] = lines
        return d

    def test_a_short_deck_is_no_fallback(self):
        for wide, want in ((12, ""), (24, ""), (80, "fallback")):
            found, blind, *_ = T.evidence(self.deck(wide))
            c, = [c for c in found if "DI/50/0" in c.sources]
            self.assertEqual(c.status, want, wide)
            with mock.patch.object(trace, "reaches", lambda length: False):
                as_ever, = [c for c in T.evidence(self.deck(wide))[0] if "DI/50/0" in c.sources]
            self.assertEqual(as_ever.status, "fallback", wide)
            self.assertEqual((c.rough.tolist(), c.seen), (as_ever.rough.tolist(), as_ever.seen), wide)  # (a label moves no height)
            self.assertLess(np.abs(c.rough[60:141] - 200).max(), 0.05, wide)

    def test_a_building_over_it_is_one_still(self):
        house = {"kind": "building", "level": 0, "id": "area/house", "rings": [np.array([[90.0, 40], [110, 40], [110, 60], [90, 60], [90, 40]])]}
        found, *_ = T.evidence(self.deck(24, house))
        c, = [c for c in found if "DI/50/0" in c.sources]
        self.assertEqual(c.status, "fallback")


class Beneath(unittest.TestCase):
    def siding(self, up, x=60):
        """A mapped siding along y = 50, in the open west of x and under a viaduct's outline from
        there on, whose surveyed track, 4 m beside it, is `up` m over the ground."""
        c, over = corridor(name="OSM/w1", mode="rail"), corridor(54, name="DI/9/0", mode="rail", support="deck", z=200.0 + up)
        deck = c.s > x
        return c, deck, np.where(deck, np.nan, 200.0), over

    def test_a_siding_is_not_on_a_deck_it_could_not_climb_to(self):
        for up, x, under in ((15, 170, True), (-15, 170, True), (4, 170, False), (9, 100, False), (15, 100, True)):
            c, deck, open_, over = self.siding(up, x)
            got = C.beneath_it(c, deck, open_, [over])
            self.assertEqual((got == deck).all() if under else not got.any(), True, (up, x))

    def test_with_nothing_to_go_by_it_is_as_the_outline_has_it(self):
        c, deck, open_, over = self.siding(15, 170)
        self.assertFalse(C.beneath_it(c, deck, np.full(201, np.nan), [over]).any())
        self.assertFalse(C.beneath_it(c, deck, open_, []).any())
        over.support[:] = "ground"
        self.assertFalse(C.beneath_it(c, deck, open_, [over]).any())

    def test_only_a_track_of_its_own_kind_says_how_high_the_deck_is(self):
        c, deck, open_, over = self.siding(15, 170)
        over.mode = "tram"
        self.assertFalse(C.beneath_it(c, deck, open_, [over]).any())

    def test_its_height_in_the_open_is_none_where_lidar_is_smeared_or_hidden(self):
        """The last of it in the open is on a wall's smear, or under a street's bridge: that is not its
        height, and the ground before it is."""
        box = lambda x0, y0, x1, y1: [np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], float)]
        rail = {"id": "area/v", "kind": "rail", "level": 1, "rings": box(170, 40, 205, 60)}
        road = {"id": "area/r", "kind": "deck", "level": 1, "rings": box(150, 0, 160, 100)}
        way = {"id": "OSM/w1", "tags": {"railway": "rail", "service": "yard"}, "nodes": [], "pts": np.array([[0.0, 46], [200, 46]])}
        for ground, areas in ((np.interp(X, [153, 163], [200, 215]), [rail]), (np.where((X >= 150) & (X <= 170), 207.0, 200.0), [rail, road])):
            data = tracks(axis(52, 210.0, at=[150, 170, 180, 190, 200], mode="rail"), areas=areas, ways=[way], ground=ground)
            c, = [c for c in T.evidence(data)[0] if c.sources == ["OSM/w1"]]
            self.assertEqual(set(c.support[172:]), {"ground"})

    def test_a_siding_along_a_viaducts_foot_stays_on_the_ground(self):
        """Its line is 3 m outside the outline, and is drawn 1 m inside it at both ends."""
        z = np.full((101, 201), 200.0)
        z[44:57] = 215
        ring = [np.array([[-10.0, 44], [210, 44], [210, 56], [-10, 56], [-10, 44]])]
        way = {"id": "OSM/w1", "tags": {"railway": "rail", "service": "siding"}, "nodes": [], "pts": np.array([[0.0, 45], [30, 45], [34, 41], [166, 41], [170, 45], [200, 45]])}
        data = tracks(axis(53, 215.0, mode="rail"), areas=[{"id": "area/v", "kind": "rail", "level": 1, "rings": ring}], ways=[way])
        data["lidar"]["z"] = z
        c, = [c for c in T.evidence(data)[0] if "OSM/w1" in c.sources]
        along = (c.s > 45) & (c.s < 155)
        self.assertEqual(set(c.support[along]), {"ground"})
        self.assertLess(np.abs(c.rough[along] - 200).max(), 0.1)

    def test_whether_it_is_under_a_deck_is_not_asked_of_lidar_near_it(self):
        ring = [np.array([[170.0, 40], [205, 40], [205, 60], [170, 60], [170, 40]])]
        way = {"id": "OSM/w1", "tags": {"railway": "rail", "service": "yard"}, "nodes": [], "pts": np.array([[0.0, 46], [200, 46]])}
        for near in (200.0, 210.0, 190.0):
            data = tracks(axis(52, 210.0, at=[150, 170, 180, 190, 200], mode="rail"), areas=[{"id": "area/v", "kind": "rail", "level": 1, "rings": ring}], ways=[way], ground=np.where(X > 159.5, near, 200.0))
            c, = [c for c in T.evidence(data)[0] if c.sources == ["OSM/w1"]]
            self.assertEqual(set(c.support[172:]), {"ground"}, near)

    def test_it_runs_on_under_the_viaduct_unless_the_map_has_its_bridge(self):
        ring = [np.array([[170.0, 40], [205, 40], [205, 60], [170, 60], [170, 40]])]
        for bridge, end in ((None, 200.0), ("yes", 210.0)):
            way = {"id": "OSM/w1", "tags": {"railway": "rail", "service": "yard", **({"bridge": bridge} if bridge else {})}, "nodes": [], "pts": np.array([[0.0, 46], [200, 46]])}
            data = tracks(axis(52, 210.0, at=[150, 170, 180, 190, 200], mode="rail"), areas=[{"id": "area/v", "kind": "rail", "level": 1, "rings": ring}], ways=[way], ground=np.where(X > 168, 209.0, 200.0))
            c, = [c for c in T.evidence(data)[0] if c.sources == ["OSM/w1"]]
            self.assertEqual(set(c.support[180:]), {"deck"} if bridge else {"ground"})
            if not bridge:
                self.assertAlmostEqual(float(c.rough[-1]), end, 1)

    def test_a_mapped_bridge_is_a_deck_with_no_outline_at_all(self):
        way = {"id": "OSM/w1", "tags": {"railway": "rail", "service": "yard", "bridge": "yes"}, "nodes": [], "pts": np.array([[60.0, 46], [120, 46]])}
        on = {**way, "id": "OSM/w0", "tags": {"railway": "rail", "service": "yard"}, "pts": np.array([[0.0, 46], [60, 46]])}
        c, = [c for c in T.evidence(tracks(axis(80, 200.0, mode="rail"), ways=[on, way]))[0] if "OSM/w1" in c.sources]
        self.assertEqual((set(c.support[62:118]), set(c.support[:58])), ({"deck"}, {"ground"}))


if __name__ == "__main__":
    unittest.main()
