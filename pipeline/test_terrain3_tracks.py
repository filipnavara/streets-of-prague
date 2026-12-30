"""What tells that a siding the survey lacks lies under a viaduct (`corridors.beneath_it`). Places by hand.

    .venv/bin/python -m unittest test_terrain3_tracks
"""
import unittest

import numpy as np
import shapely

import test_terrain3_build as T
from terrain3 import corridors as C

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
