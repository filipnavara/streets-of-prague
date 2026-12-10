"""The face over a tunnel's mouth (dtm_heights.FACE_RISE): Blanka's lanes by Trojský most ran
up the terrain model's ramp over the portal with their markings on, and the mouth was
buried. A wall across the tunnel's way, the hill on its far side, and the tunnel's outline
reaching a little past it (structures.FACE_PAST), so the game opens the wall over its floor."""
import unittest

import numpy as np
import shapely

import dtm_heights as dtm
import structures


def hill(face_x, road=180.0, top=190.0, wide=np.inf):
    # The road at `road` up to x = face_x, then the hill (a tunnel running east from x = 0),
    # `wide` m either side of the tunnel.
    def at(xy):
        xy = np.asarray(xy)
        return np.where((xy[:, 0] < face_x) | (np.abs(xy[:, 1]) > wide), road, top)
    return at


class PortalFace(unittest.TestCase):
    line = shapely.LineString([(0, 0), (100, 0)])

    def test_face_where_the_ground_starts_to_rise(self):
        s, road = dtm.portal_face(self.line, hill(5.0))
        self.assertEqual((s, road), (5.0, 180.0))
        # Out in front of OSM's portal too.
        self.assertEqual(dtm.portal_face(self.line, hill(-4.0))[0], -4.0)

    def test_no_face_on_the_level_or_up_a_gentle_slope(self):
        self.assertIsNone(dtm.portal_face(self.line, lambda xy: np.full(len(xy), 180.0)))
        slope = lambda xy: 180.0 + 0.1 * np.asarray(xy)[:, 0]  # noqa: E731
        self.assertIsNone(dtm.portal_face(self.line, slope))

    def test_wall_across_the_way_low_side_out_of_the_tunnel(self):
        (line, low, top, _), = dtm._faces([(self.line, 8.0)], hill(5.0, wide=9.0))
        self.assertEqual((low, top), (1, True))
        (x0, y0), (x1, y1) = line.coords
        self.assertAlmostEqual(x0, 5.0)
        self.assertAlmostEqual(x1, 5.0)
        # As far as the hill stands behind it (9 m either side of the tunnel).
        self.assertAlmostEqual(abs(y1 - y0), 18.0)
        # Its left (low = 1) is the road's side, west.
        left = np.array([-(y1 - y0), x1 - x0])
        self.assertLess(left[0], 0)

    def test_at_least_the_tunnels_width_and_at_most_face_wide_past_it(self):
        (line, _, _, _), = dtm._faces([(self.line, 8.0)], hill(5.0, wide=1.0))
        self.assertAlmostEqual(line.length, 8.0 + 2 * dtm.FACE_SIDE)
        (line, _, _, _), = dtm._faces([(self.line, 8.0)], hill(5.0))
        self.assertAlmostEqual(line.length, 8.0 + 2 * (dtm.FACE_SIDE + dtm.FACE_WIDE))

    def test_face_stops_where_the_ground_in_front_is_as_high(self):
        # Brusnický tunel by Patočkova: the trench's road at 180, the junction over the
        # mouth at 190 behind the face and, past 9 m either side, in front of it too.
        def at(xy):
            xy = np.asarray(xy)
            return np.where((xy[:, 0] < 5.0) & (np.abs(xy[:, 1]) < 9.0), 180.0, 190.0)
        (line, _, _, _), = dtm._faces([(self.line, 8.0)], at)
        ys = sorted(y for _, y in line.coords)
        self.assertAlmostEqual(ys[0], -8.0)  # (the last metre-step still over the trench)
        self.assertAlmostEqual(ys[1], 8.0)

    def test_face_stops_at_another_carriageway_not_at_its_own(self):
        own = (self.line, 4.0)
        beside = (shapely.LineString([(-50, 12), (50, 12)]), 3.0)  # a slip road beside the mouth
        (line, _, _, _), = dtm._faces([(self.line, 8.0)], hill(5.0), streets=[own, beside])
        ys = sorted(y for _, y in line.coords)
        self.assertAlmostEqual(ys[1], 9.0)  # (up to the slip road's lane, from y = 9)
        self.assertAlmostEqual(ys[0], -(4.0 + dtm.FACE_SIDE + dtm.FACE_WIDE))

    def test_face_stops_at_a_street_crossing_the_mouth(self):
        # Kralupská: the street crosses over the tunnel's mouth at an angle, its kerb 1.7 m
        # from the face's middle: not the tunnel's own road, so the face stops at it.
        across = (shapely.LineString([(-20, 30), (30, -20)]), 3.0)
        for walking in (False, True):
            (line, _, _, _), = dtm._faces([(self.line, 3.0, walking)], hill(5.0), streets=[across])
            self.assertLess(line.intersection(across[0].buffer(across[1], cap_style="flat")).length, 1e-6, walking)
            self.assertGreater(line.length, 1.0, walking)

    def test_a_footways_face_crosses_no_carriageway(self):
        # A footway's tunnel with a car street running on out of it along it: a way for
        # walking has no carriageway of its own, so the face stops at the street's.
        along = (self.line, 4.0)
        self.assertEqual(dtm._faces([(self.line, 3.0, True)], hill(5.0), streets=[along]), [])
        beside = (shapely.LineString([(-50, 9), (50, 9)]), 4.0)
        (line, _, _, _), = dtm._faces([(self.line, 3.0, True)], hill(5.0), streets=[beside])
        self.assertLess(line.intersection(beside[0].buffer(4.0, cap_style="flat")).length, 1e-6)

    def test_face_kept_inside_osms_portal_off_the_street_up_to_it(self):
        (line, _, _, _), = dtm._faces([(self.line, 8.0)], hill(-4.0))
        self.assertAlmostEqual(line.coords[0][0], dtm.FACE_IN)

    def test_no_face_by_a_drawn_floor(self):
        floor = shapely.box(-10, -5, -2, 5)
        self.assertEqual(dtm._faces([(self.line, 8.0)], hill(5.0), [floor]), [])

    def test_portals_are_the_tunnel_ends_on_the_ground(self):
        w = {"kind": "tunnel", "w": 7.0, "pts": [(0, 0), (50, 0), (100, 0)], "grade": [True, False, False]}
        (line, width, walk), = dtm.tunnel_portals([w, dict(w, kind="bridge")])
        self.assertEqual((list(line.coords)[0], width, walk), ((0.0, 0.0), 7.0, False))
        both = dtm.tunnel_portals([dict(w, grade=[True, False, True])])
        self.assertEqual([list(line.coords)[0] for line, _, _ in both], [(0.0, 0.0), (100.0, 0.0)])
        (_, _, walk), = dtm.tunnel_portals([dict(w, hw="footway")])
        self.assertTrue(walk)

    def test_a_footways_terrace_is_its_forecourt(self):
        # Žižkovský tunel: on the hill's side, the face's terrace ran across the railway
        # on the embankment over the tunnel.
        (_, low, top, _), = dtm._faces([(self.line, 4.0, True)], hill(5.0, wide=9.0))
        self.assertEqual((low, top), (1, False))


class FloorOnARamp(unittest.TestCase):
    """A listed floor that rises (Žižkovský tunel's ramp up to Tachovské náměstí), and a
    tunnel's portal on one."""
    floor = shapely.box(-2.5, -36.0, 2.5, 0.0)  # 5 m wide, 36 m long, running north-south

    def test_a_ramps_points_keep_its_slope(self):
        ys = np.array([-34.0, -26.0, -18.0, -10.0, -2.0])
        hs = 212.5 + 0.07 * -ys  # up 7 % to the south
        level = dtm._floor_fit(self.floor, np.zeros(5), ys, hs)
        np.testing.assert_allclose(level(np.zeros(5), ys), hs, atol=1e-6)

    def test_a_point_by_a_house_is_off_the_line(self):
        ys = np.array([-34.0, -26.0, -18.0, -10.0, -2.0])
        hs = np.array([212.5, 212.5, 216.0, 212.5, 212.5])  # (the scan's slope under a roof)
        level = dtm._floor_fit(self.floor, np.zeros(5), ys, hs)
        self.assertAlmostEqual(float(level(np.zeros(1), np.array([-18.0]))[0]), 212.5, delta=0.05)

    def test_a_short_floor_has_its_middle_height(self):
        level = dtm._floor_fit(self.floor, np.zeros(2), np.array([-2.0, -4.0]), np.array([212.0, 213.0]))
        self.assertEqual(float(level(np.zeros(1), np.zeros(1))[0]), 212.5)

    def test_a_tunnel_reaches_onto_a_level_floor_not_up_a_ramp(self):
        w = {"pts": [(0.0, 0.0), (100.0, 0.0)]}  # (out of end 0 is towards -x)
        level = lambda xs, ys, low=False: np.full(len(np.asarray(xs)), 212.5)  # noqa: E731
        ramp = lambda xs, ys, low=False: 212.5 + 0.07 * -np.asarray(xs)  # noqa: E731
        self.assertEqual(structures.floor_reach(w, 0, 212.5, level), structures.FLOOR_PORTAL)
        self.assertLess(structures.floor_reach(w, 0, 212.5, ramp), 3.0)
        self.assertGreaterEqual(structures.floor_reach(w, 0, 212.5, ramp), structures.FACE_PAST)

    def test_a_portal_on_a_floor_has_the_floors_height(self):
        def ground(xs, ys, dry=False, low=False):
            xs = np.asarray(xs)
            # The floor's lattice point at 212.5; the plain ground round it, over the walls, at 218.
            return np.full(len(xs), 212.5 if low else 218.0)
        self.assertEqual(structures.floor_portal(ground, 0.0, 0.0), 212.5)
        self.assertEqual(structures.portal(ground, 0.0, 0.0), 218.0)


class OutlineAtTheFace(unittest.TestCase):
    w = {"id": 1, "kind": "tunnel", "pts": [(0.0, 0.0), (100.0, 0.0)], "grade": [True, True]}
    face = shapely.LineString([(5, -6), (5, 6)])

    def test_face_found_along_the_way_or_out_in_front(self):
        self.assertAlmostEqual(structures.face_at(self.w, 0, [self.face]), 5.0)
        self.assertAlmostEqual(structures.face_at(self.w, 0, [shapely.LineString([(-4, -6), (-4, 6)])]), -4.0)
        self.assertAlmostEqual(structures.face_at(self.w, -1, [shapely.LineString([(97, -6), (97, 6)])]), 3.0)
        self.assertIsNone(structures.face_at(self.w, 0, []))

    def test_the_other_mouths_face_is_not_this_ends(self):
        # A 34 m underpass with a face at one mouth only: from the other end that face
        # stands 32 m in, past the way's middle, and isn't its own.
        w = dict(self.w, pts=[(0.0, 0.0), (34.0, 0.0)])
        face = shapely.LineString([(2, -6), (2, 6)])
        self.assertAlmostEqual(structures.face_at(w, 0, [face]), 2.0)
        self.assertIsNone(structures.face_at(w, -1, [face]))
        self.assertAlmostEqual(structures.face_at(w, -1, [face, shapely.LineString([(30, -6), (30, 6)])]), 4.0)

    def test_a_short_tunnel_with_one_face_keeps_its_outline(self):
        w = dict(self.w, pts=[(0.0, 0.0), (34.0, 0.0)], layer=-1, mapped_layer=-1, hw="residential", w=6.0, nodes=[10, 11])
        prof = (np.array([0.0, 34.0]), np.array([180.0, 180.0]))
        hill = lambda xs, ys: np.full(len(np.asarray(xs)), 190.0)  # noqa: E731
        out, _ = structures.pieces([w], [prof], [], hill, {}, None, faces=[shapely.LineString([(2, -6), (2, 6)])])
        shape = out[0].shape
        for x in (2.0, 17.0, 33.0):
            self.assertTrue(shape.contains(shapely.Point(x, 0.0)), x)

    def test_outline_starts_face_past_in_front_of_it(self):
        w = dict(self.w, layer=-1, mapped_layer=-1, hw="trunk", w=8.0, nodes=[10, 11])
        prof = (np.array([0.0, 100.0]), np.array([180.0, 180.0]))
        flat = lambda xs, ys: np.full(len(np.asarray(xs)), 180.2)  # noqa: E731
        out, _ = structures.pieces([w], [prof], [], flat, {}, None, faces=[self.face])
        self.assertAlmostEqual(out[0].shape.bounds[0], 5.0 - structures.FACE_PAST)

    def test_outline_runs_along_a_face_at_an_angle(self):
        # The way meets the face at 30°: the outline's end is FACE_PAST in front of the
        # face all along it, not a square end that stops short of it on one side.
        w = dict(self.w, layer=-1, mapped_layer=-1, hw="service", w=4.5, nodes=[10, 11])  # (3.75 m either side)
        face = shapely.LineString([(5 - 6 * np.tan(np.radians(30)), -6), (5 + 6 * np.tan(np.radians(30)), 6)])
        prof = (np.array([0.0, 100.0]), np.array([180.0, 180.0]))
        flat = lambda xs, ys: np.full(len(np.asarray(xs)), 180.2)  # noqa: E731
        out, _ = structures.pieces([w], [prof], [], flat, {}, None, faces=[face])
        shape = out[0].shape
        for y in (-3.5, 0.0, 3.5):
            x_face = 5 + y * np.tan(np.radians(30))
            self.assertTrue(shape.contains(shapely.Point(x_face - 1.0, y)), y)
            self.assertFalse(shape.contains(shapely.Point(x_face - structures.FACE_PAST / np.cos(np.radians(30)) - 0.3, y)), y)

    def test_the_cut_in_front_of_a_face_spares_the_ways_own_course(self):
        # Simbirská: out of its mouth (south) the tunnel turns 90° 3 m in and runs on west
        # just behind the face; the cut in front of the face took the front half of its
        # outline along it, and its street lay on the plaza over its floor.
        w = dict(self.w, pts=[(0.0, 0.0), (0.0, 3.0), (-60.0, 0.5)], layer=-1, mapped_layer=-1, hw="residential", w=8.0, nodes=[10, 11, 12])
        prof = (np.array([0.0, 63.0]), np.array([180.0, 180.0]))
        hill = lambda xs, ys: np.full(len(np.asarray(xs)), 190.0)  # noqa: E731
        face = shapely.LineString([(8, -1), (-30, -1)])
        out, _ = structures.pieces([w], [prof], [], hill, {}, None, faces=[face])
        shape = out[0].shape
        self.assertTrue(shape.contains(shapely.Point(-40.0, -3.0)))  # (its outline's front half, 40 m along)
        self.assertFalse(shape.contains(shapely.Point(0.0, -1.0 - structures.FACE_PAST - 0.5)))  # (cut at the mouth)

    def test_a_footways_tunnel_is_its_own_width(self):
        prof = (np.array([0.0, 100.0]), np.array([180.0, 180.0]))
        flat = lambda xs, ys: np.full(len(np.asarray(xs)), 180.2)  # noqa: E731
        width = lambda hw, w: structures.pieces([dict(self.w, grade=[False, False], layer=-1, mapped_layer=-1, hw=hw, w=w, nodes=[10, 11])],  # noqa: E731
                                                [prof], [], flat, {}, None)[0][0].shape.area / 100
        self.assertAlmostEqual(width("pedestrian", 4.5), 4.5, places=1)  # (Žižkovský tunel: width=4.5)
        self.assertAlmostEqual(width("pedestrian", 6.0), 9.0, places=1)  # (no width: walkways too)
        self.assertAlmostEqual(width("secondary", 8.0), 11.0, places=1)


class DeadEnds(unittest.TestCase):
    """A tunnel's dead end is no portal where its tunnels meet the ground elsewhere
    (structures.merge_ways): the shelter's passages beside Žižkovský tunel."""

    def way(self, ident, nodes, ground=(), kind="tunnel"):
        return {"id": ident, "kind": kind, "w": 3.0, "pts": [(float(n), 0.0) for n in nodes], "nodes": list(nodes),
                "on_ground": [n in ground for n in nodes], "grade": [n in ground for n in nodes]}

    def test_passage_off_a_tunnel_with_a_portal_ends_inside(self):
        main = self.way(1, [10, 11, 12], ground=(10,))
        passage = self.way(2, [11, 20])
        merged = {w["id"]: w for w in structures.merge_ways([main, passage])}
        self.assertEqual(merged[1]["grade"], [True, False, False])
        self.assertEqual(merged[2]["grade"], [False, False])

    def test_tunnels_meeting_the_ground_nowhere_keep_their_dead_ends(self):
        merged = {w["id"]: w for w in structures.merge_ways([self.way(1, [10, 11]), self.way(2, [11, 20])])}
        self.assertEqual(merged[1]["grade"], [True, False])
        self.assertEqual(merged[2]["grade"], [False, True])

    def test_a_bridges_dead_end_is_still_on_the_ground(self):
        merged = {w["id"]: w for w in structures.merge_ways([self.way(1, [10, 11], ground=(10,), kind="bridge")])}
        self.assertEqual(merged[1]["grade"], [True, True])


if __name__ == "__main__":
    unittest.main()
