"""Tests of the whole-surface check (terrain3_compare/surface_check.py): synthetic surfaces only.

    PYTHONPATH=. python -m unittest test_terrain3_surface
"""
import types
import unittest

import numpy as np

from terrain3_compare import surface_check as SC

BOX = [0.0, 0.0, 40.0, 40.0]  # 20 x 20 cells of 2 m


def flat(z, box=BOX):
    nx, ny = SC.shape(box)
    return np.full((ny, nx), float(z))


def square(x0, y0, x1, y1, z):
    """Two triangles over [x0, x1] x [y0, y1] at height z (a callable z(x, y) for a slope)."""
    f = z if callable(z) else (lambda x, y: z)
    a, b, c, d = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
    return [[(*p, f(*p)) for p in tri] for tri in ((a, b, c), (a, c, d))]


class Grids(unittest.TestCase):
    def test_top_is_the_plane_at_each_cell_middle(self):
        t = square(0, 0, 40, 40, lambda x, y: 200 + 0.1 * x + 0.05 * y)
        g = SC.top(t, BOX)
        X, Y = SC.centres(BOX)
        np.testing.assert_allclose(g, 200 + 0.1 * X + 0.05 * Y, atol=1e-9)

    def test_top_is_nan_where_no_triangle_is_and_the_highest_where_two_are(self):
        t = square(0, 0, 20, 40, 200) + square(10, 0, 20, 40, 205)
        g = SC.top(t, BOX)
        self.assertTrue(np.isnan(g[:, 10:]).all())
        self.assertTrue((g[:, :5] == 200).all() and (g[:, 5:10] == 205).all())

    def test_nearest_floor_picks_the_floor_nearest_the_level_in_each_cell(self):
        hi, hz = SC.hits(square(0, 0, 40, 40, 200) + square(0, 0, 40, 40, 209.6) + square(0, 0, 40, 40, 215), BOX)
        want = np.full(400, 210.0)
        want[0] = np.nan
        val, dist = SC.nearest_floor(hi, hz, want, 400)
        self.assertTrue(np.isnan(val[0]) and np.isinf(dist[0]))
        np.testing.assert_allclose(val[1:], 209.6)
        np.testing.assert_allclose(dist[1:], 0.4, atol=1e-9)

    def test_lidar_is_bilinear_and_nan_beside_a_missing_node(self):
        z = np.add.outer(np.arange(11.0), 2 * np.arange(11.0))  # z = y + 2x on a 1 m grid
        z[5, 5] = np.nan
        L = SC.lidar_at({"x0": 0, "y0": 0, "z": z}, np.array([1.5, 4.5, 8.25]), np.array([2.5, 4.5, 1.75]))
        self.assertAlmostEqual(L[0], 2.5 + 3.0)
        self.assertTrue(np.isnan(L[1]))
        self.assertAlmostEqual(L[2], 1.75 + 16.5)


class Signals(unittest.TestCase):
    def test_a_signal_on_one_surface_sides_with_it(self):
        v3, v1 = np.full(10, 205.0), np.full(10, 200.0)
        self.assertEqual(SC.side(v3, v1, np.full(10, 200.2), 10)[0], "V1")
        self.assertEqual(SC.side(v3, v1, np.full(10, 204.6), 10)[0], "V3")

    def test_a_signal_between_or_far_from_both_does_not_side(self):
        v3, v1 = np.full(10, 205.0), np.full(10, 200.0)
        self.assertEqual(SC.side(v3, v1, np.full(10, 202.5), 10)[0], "neither")
        self.assertEqual(SC.side(v3, v1, np.full(10, 190.0), 10)[0], "neither")
        self.assertEqual(SC.side(np.full(10, 201.6), v1, np.full(10, 200.8), 10)[0], "unclear")

    def test_a_signal_reading_too_few_cells_has_no_vote(self):
        v3, v1 = np.full(20, 205.0), np.full(20, 200.0)
        ref = np.full(20, np.nan)
        ref[:3] = 200.0  # 3 of 20 < SEEN
        self.assertIsNone(SC.side(v3, v1, ref, 20)[0])
        ref[:4] = 200.0
        self.assertEqual(SC.side(v3, v1, ref, 20)[0], "V1")
        self.assertIsNone(SC.side(v3[:2], v1[:2], np.full(2, 200.0), 2)[0])  # fewer than MIN_SEEN

    def test_the_photo_mesh_ranks_and_lidar_only_votes_against_v3(self):
        # verdict(lidar, photo)
        self.assertEqual(SC.verdict("V1", "V1"), "likely V3 fault")
        self.assertEqual(SC.verdict(None, "V1"), "V3 fault (photo)")
        self.assertEqual(SC.verdict("V3", "V1"), "V3 fault (photo)")        # the photo mesh ranks over LiDAR
        self.assertEqual(SC.verdict(None, "V3"), "V1 fault (photo)")
        self.assertEqual(SC.verdict("V3", "V3"), "V1 fault (photo)")        # LiDAR on V3 adds nothing: V3 is fitted to it
        self.assertEqual(SC.verdict("V1", "V3"), "signals disagree")        # LiDAR against V3 still counts
        self.assertEqual(SC.verdict("V1", None), "V3 fault? (LiDAR only)")
        self.assertEqual(SC.verdict("V1", "neither"), "V3 fault? (LiDAR only)")
        self.assertEqual(SC.verdict("neither", None), "neither surface")
        self.assertEqual(SC.verdict(None, None), "unverified")

    def test_lidar_alone_on_v3_never_makes_a_v1_fault(self):
        for photo in (None, "neither", "unclear"):
            v = SC.verdict("V3", photo)
            self.assertNotIn("V1 fault", v)
            self.assertEqual(v, "LiDAR fits V3 (circular)")

    def test_the_photo_ground_drops_trees_and_reads_under_a_low_car(self):
        high = np.array([[200.0, 200.0]])
        fine = np.full((8, 16), 200.1)
        fine[:, :4] = 215.0           # a tree over half the first cell: dropped
        fine[0:3, 4:8] = 201.5        # a car (lower than UNDER): under the 20th percentile
        fine[:, 8:] = np.nan          # the second cell: unseen
        g = SC.photo_ground(fine, high, 8)
        self.assertAlmostEqual(g[0, 0], 200.1)
        self.assertTrue(np.isnan(g[0, 1]))
        fine[:5, :8] = 215.0          # more than half of it a tree: not open to the mesh
        self.assertTrue(np.isnan(SC.photo_ground(fine, high, 8)[0, 0]))


class Surface(unittest.TestCase):
    def test_patches_over_off_by_sign_with_area_max_median_and_votes(self):
        v1 = flat(200)
        v3 = v1.copy()
        v3[2:5, 2:5] = 205.0      # 9 cells, +5
        v3[3, 3] = 207.0          # its max
        v3[2:5, 5:7] = 197.0      # beside it, -3: a patch of its own
        v3[10:14, 10:14] = 201.5  # 1.5 m: under OFF, no patch
        L = v1.copy()             # LiDAR on V1 everywhere
        P = np.full_like(v1, np.nan)
        P[2:5, 2:5] = 205.0       # the photo mesh on V3 over the first
        ps = SC.surface_patches(v3, v1, BOX, L, P)
        self.assertEqual(len(ps), 2)
        a, b = ps
        self.assertEqual((a["cells"], a["m2"], a["max"], a["median"]), (9, 36.0, 7.0, 5.0))
        self.assertEqual((b["cells"], b["m2"], b["max"], b["median"]), (6, 24.0, -3.0, -3.0))
        self.assertEqual((a["lidar"]["vote"], a["photo"]["vote"], a["verdict"]), ("V1", "V3", "signals disagree"))
        self.assertEqual((b["lidar"]["vote"], b["photo"]["vote"], b["verdict"]), ("V1", None, "V3 fault? (LiDAR only)"))
        self.assertAlmostEqual(a["x"], 7.0)
        self.assertAlmostEqual(a["y"], 7.0)

    def test_a_patch_both_signals_put_on_v1_is_a_likely_v3_fault_and_the_reverse(self):
        v1, v3 = flat(200), flat(200)
        v3[5:8, 5:8] = 210.0
        self.assertEqual(SC.surface_patches(v3, v1, BOX, v1.copy(), v1.copy())[0]["verdict"], "likely V3 fault")
        self.assertEqual(SC.surface_patches(v3, v1, BOX, v3.copy(), v3.copy())[0]["verdict"], "V1 fault (photo)")
        self.assertEqual(SC.surface_patches(v3, v1, BOX, v3.copy(), None)[0]["verdict"], "LiDAR fits V3 (circular)")

    def test_cells_touching_at_a_corner_are_one_patch(self):
        v1, v3 = flat(200), flat(200)
        for k in range(5):
            v3[3 + k, 3 + k] = 204.0  # a diagonal ridge, one cell wide
        ps = SC.surface_patches(v3, v1, BOX)
        self.assertEqual([p["cells"] for p in ps], [5])

    def test_the_maps_water_is_left_to_the_water_check_and_cover_is_told(self):
        v1, v3 = flat(200), flat(200)
        v3[5:8, 5:8] = 196.0          # the bed under the water's surface
        water = np.zeros_like(v1, bool)
        water[5:8, 5:8] = True
        self.assertEqual(SC.surface_patches(v3, v1, BOX, water=water), [])
        deck = np.zeros_like(v1, bool)
        deck[5:8, 5:7] = True
        ps = SC.surface_patches(v3, v1, BOX, under={"v1 level": deck})
        self.assertAlmostEqual(ps[0]["under"]["v1 level"], 0.67)

    def test_a_cell_without_one_surface_is_no_patch(self):
        v1, v3 = flat(200), flat(200)
        v3[5:8, 5:8] = 210.0
        v1[5:8, 5:8] = np.nan
        self.assertEqual(SC.surface_patches(v3, v1, BOX), [])


class Flags(unittest.TestCase):
    """Patches where V3 is far from what is seen, whatever V1 does (Fable's gate, 24 December)."""

    def patch(self, v3z, lidar=None, photo=None, v1z=200.0):
        v1, v3 = flat(v1z), flat(v1z)
        v3[5:9, 5:9] = v3z  # 16 cells
        grid = lambda z: None if z is None else np.where(v3 != v1, z, np.nan) if np.isscalar(z) else z
        return SC.surface_patches(v3, v1, BOX, grid(lidar), grid(photo))[0]

    def test_v3_off_both_signals_is_told_though_neither_sides_with_v1(self):
        # V3 5 m up; both signals 1.4 m over V1: neither within AGREE of V1 (no vote), V3 3.6 m off both
        p = self.patch(205.0, lidar=201.4, photo=201.4)
        self.assertEqual((p["lidar"]["vote"], p["photo"]["vote"]), ("neither", "neither"))
        self.assertIn("V3 off both", p["flags"])
        self.assertEqual(p["off both by"], "photo+lidar")

    def test_v3_near_one_read_signal_is_not_off_both(self):
        self.assertNotIn("V3 off both", self.patch(205.0, lidar=201.4, photo=203.5)["flags"])  # 1.5 m off the mesh
        self.assertNotIn("V3 off both", self.patch(205.0, lidar=203.2, photo=201.4)["flags"])  # 1.8 m off LiDAR
        self.assertNotIn("V3 off both", self.patch(205.0)["flags"])                           # nothing read

    def test_off_both_counts_the_signals_that_read(self):
        p = self.patch(205.0, lidar=202.5)
        self.assertIn("V3 off both", p["flags"])
        self.assertEqual(p["off both by"], "lidar")
        p = self.patch(195.0, photo=198.5)  # below V1 too: the sign does not matter
        self.assertIn("V3 off both", p["flags"])
        self.assertEqual(p["off both by"], "photo")

    def test_photo_with_v1_is_told_whatever_lidar_says(self):
        # 63_64's kind: the mesh 0.9 m from V1, V3 3.9 m from it; LiDAR on V3
        p = self.patch(196.1, lidar=196.1, photo=199.1)
        self.assertIn("photo with V1", p["flags"])
        self.assertEqual(p["verdict"], "V3 fault (photo)")
        self.assertNotIn("photo with V1", self.patch(196.1, photo=198.9)["flags"])   # 1.1 m from V1
        self.assertIn("photo with V1", self.patch(197.9, photo=200.0)["flags"])      # V3 2.1 m from it
        self.assertNotIn("photo with V1", self.patch(198.1 - 0.2, photo=199.8)["flags"])  # V3 1.9 m from the mesh

    def test_a_flag_needs_the_signal_to_read_enough_cells(self):
        v1, v3 = flat(200.0), flat(200.0)
        v3[5:9, 5:9] = 205.0
        P = flat(np.nan)
        P[5, 5:7] = 200.1  # 2 of 16 cells: fewer than MIN_SEEN
        p = SC.surface_patches(v3, v1, BOX, None, P)[0]
        self.assertEqual(p["flags"], [])
        P[5, 5:9] = 200.1  # 4 of 16 = SEEN share, MIN_SEEN cells
        self.assertEqual(sorted(SC.surface_patches(v3, v1, BOX, None, P)[0]["flags"]), ["V3 off both", "photo with V1"])

    def test_a_patch_carries_its_misplaced_volume(self):
        p = self.patch(205.0)
        self.assertEqual(p["m3"], 16 * 4.0 * 5.0)


class PhotoMask(unittest.TestCase):
    def test_the_photo_mesh_is_shut_only_on_what_stands_over_the_ground_not_round_it(self):
        X, Y = SC.centres(BOX)
        house = np.zeros(X.shape, bool)
        house[4:8, 4:8] = True
        level = flat(np.nan)
        level[12, 2:10] = 210.0
        deck = flat(np.nan)
        deck[15, 15] = 205.0
        bridge = [SC.shapely.box(30.0, 30.0, 34.0, 34.0)]
        m = SC.photo_shut(X, Y, house, {1: level}, deck, bridge)
        self.assertTrue(m[4:8, 4:8].all() and m[12, 2:10].all() and m[15, 15] and m[15:17, 15:17].all())
        self.assertFalse(m[3, 4:8].any() or m[8, 4:8].any() or m[4:8, 3].any() or m[11, 2:10].any() or m[13, 2:10].any())
        self.assertEqual(int(m.sum()), 16 + 8 + 4)


class Levels(unittest.TestCase):
    def deck(self, z=210.0):
        h = flat(np.nan)
        h[9:11, 2:18] = z  # a deck 4 m wide, 32 m long
        return {1: h}

    def test_a_v1_deck_with_no_v3_floor_at_its_height_is_missing(self):
        hi, hz = SC.hits(square(0, 0, 40, 40, 200), BOX)  # V3: the ground only
        way = {"id": "OSM/w1", "tags": {"highway": "footway", "bridge": "yes"}, "pts": np.array([[4.0, 20.0], [36.0, 20.0]])}
        other = {"id": "OSM/w2", "tags": {"highway": "footway"}, "pts": np.array([[4.0, 20.0], [36.0, 20.0]])}
        ps, tot = SC.missing_levels(self.deck(), hi, hz, BOX, ways=[way, other])
        self.assertEqual(len(ps), 1)
        self.assertEqual((ps[0]["level"], ps[0]["m2"], ps[0]["v1 median"], ps[0]["ways"]), (1, 128.0, 210.0, ["OSM/w1"]))
        self.assertAlmostEqual(ps[0]["length"], 32.0, delta=0.01)
        self.assertEqual(ps[0]["v3 nearest floor off (median)"], -10.0)
        self.assertEqual(tot["level 1 missing m2"], 128.0)

    def test_a_v3_deck_within_tolerance_is_the_level_and_one_beyond_is_not(self):
        hi, hz = SC.hits(square(0, 0, 40, 40, 200) + square(4, 18, 36, 22, 210.8), BOX)
        self.assertEqual(SC.missing_levels(self.deck(), hi, hz, BOX)[0], [])
        hi, hz = SC.hits(square(0, 0, 40, 40, 200) + square(4, 18, 36, 22, 211.3), BOX)
        self.assertEqual(SC.missing_levels(self.deck(), hi, hz, BOX)[0][0]["m2"], 128.0)

    def test_half_a_deck_leaves_the_other_half_missing_and_a_tiny_piece_is_counted_not_listed(self):
        hi, hz = SC.hits(square(0, 0, 40, 40, 200) + square(0, 18, 20, 22, 210), BOX)
        ps, _ = SC.missing_levels(self.deck(), hi, hz, BOX)
        self.assertEqual([p["m2"] for p in ps], [64.0])
        small = flat(np.nan)
        small[3, 3] = 210.0
        ps, tot = SC.missing_levels({2: small}, hi, hz, BOX)
        self.assertEqual((ps, tot["small pieces"]), ([], 1))

    def test_a_bridge_way_without_its_deck_in_v3_is_a_missing_stretch(self):
        way = {"id": "OSM/w1", "tags": {"highway": "footway", "bridge": "yes", "layer": "1"}, "pts": np.array([[4.0, 20.0], [36.0, 20.0]])}
        hi, hz = SC.hits(square(0, 0, 40, 40, 200) + square(0, 18, 20, 22, 210), BOX)
        ps, tot = SC.bridge_stretches([way], hi, hz, self.deck(), BOX)
        self.assertEqual(len(ps), 1)
        self.assertEqual(ps[0]["way"], "OSM/w1")
        self.assertAlmostEqual(ps[0]["m"], 14.0, delta=2.0)  # (a cell's reach either side of where the V3 deck ends)
        self.assertEqual(ps[0]["v1 deck"], 210.0)
        self.assertEqual(tot["bridge m"], 32.0)

    def test_the_photo_mesh_votes_on_a_deck_height(self):
        v1d = np.full(10, 210.0)
        self.assertEqual(SC.deck_vote(np.full(10, 208.5), v1d, np.full(10, 208.6)), "V3")
        self.assertEqual(SC.deck_vote(np.full(10, 208.5), v1d, np.full(10, 210.2)), "V1")
        self.assertEqual(SC.deck_vote(np.full(10, np.nan), v1d, np.full(10, 210.2)), "V1")    # no V3 floor: is V1's deck there?
        self.assertEqual(SC.deck_vote(np.full(10, np.nan), v1d, np.full(10, 200.0)), "neither")
        self.assertIsNone(SC.deck_vote(np.full(10, 208.5), v1d, np.full(10, np.nan)))

    def test_a_missing_deck_and_a_missing_stretch_carry_the_photo_vote(self):
        hi, hz = SC.hits(square(0, 0, 40, 40, 200) + square(4, 18, 36, 22, 208.5), BOX)  # V3's deck 1.5 m low
        on_v3 = lambda high: np.where(np.isfinite(high), 208.6, np.nan)
        on_v1 = lambda high: np.where(np.isfinite(high), 210.1, np.nan)
        self.assertEqual(SC.missing_levels(self.deck(), hi, hz, BOX, photo=on_v3)[0][0]["photo"], "V3")
        self.assertEqual(SC.missing_levels(self.deck(), hi, hz, BOX, photo=on_v1)[0][0]["photo"], "V1")
        way = {"id": "OSM/w1", "tags": {"highway": "footway", "bridge": "yes", "layer": "1"}, "pts": np.array([[4.0, 20.0], [36.0, 20.0]])}
        self.assertEqual(SC.bridge_stretches([way], hi, hz, self.deck(), BOX, photo=on_v1)[0][0]["photo"], "V1")
        self.assertEqual(SC.bridge_stretches([way], hi, hz, self.deck(), BOX, photo=on_v3)[0][0]["photo"], "V3")

    def test_a_bridge_way_with_no_v1_deck_is_not_judged_and_a_way_not_a_bridge_is_not_read(self):
        hi, hz = SC.hits(square(0, 0, 40, 40, 200), BOX)
        way = {"id": "OSM/w1", "tags": {"highway": "footway", "bridge": "yes"}, "pts": np.array([[4.0, 30.0], [36.0, 30.0]])}
        road = {"id": "OSM/w2", "tags": {"highway": "residential"}, "pts": np.array([[4.0, 20.0], [36.0, 20.0]])}
        ps, tot = SC.bridge_stretches([way, road], hi, hz, self.deck(), BOX)
        self.assertEqual(ps, [])
        self.assertEqual((tot["bridge m"], tot["not judged m"]), (32.0, 32.0))


class Inventory(unittest.TestCase):
    """Missing levels told by what they are: footbridge, road bridge, rail bridge, other deck;
    underground: road tunnel, metro/rail tunnel, service tunnel, foot tunnel, building basement, unknown."""

    def piece(self, level, z):
        h = flat(np.nan)
        h[9:11, 2:18] = z
        return {level: h}

    def way(self, i, **tags):
        return {"id": f"OSM/w{i}", "tags": tags, "pts": np.array([[4.0, 20.0], [36.0, 20.0]])}

    def cls(self, level, ways, inside=None):
        z = 210.0 if level > 0 else 190.0
        hi, hz = SC.hits(square(0, 0, 40, 40, 200), BOX)
        ps, tot = SC.missing_levels(self.piece(level, z), hi, hz, BOX, ways=ways, inside=inside)
        return ps[0]["class"], tot

    def test_a_deck_is_a_road_bridge_before_a_rail_bridge_before_a_footbridge(self):
        foot = self.way(1, highway="footway", bridge="yes", layer="1")
        tram = self.way(2, railway="tram", bridge="yes", layer="1")
        road = self.way(3, highway="busway", bridge="yes", layer="1")
        self.assertEqual(self.cls(1, [foot])[0], "footbridge")
        self.assertEqual(self.cls(1, [foot, tram])[0], "rail bridge")
        self.assertEqual(self.cls(1, [foot, tram, road])[0], "road bridge")
        self.assertEqual(self.cls(1, [])[0], "other deck")
        self.assertEqual(self.cls(1, [self.way(4, highway="footway")])[0], "other deck")  # not a bridge way
        c, tot = self.cls(2, [foot])
        self.assertEqual((tot["class footbridge m2"], tot["class footbridge missing m2"]), (128.0, 128.0))
        hi, hz = SC.hits(square(0, 0, 40, 40, 200) + square(0, 18, 20, 22, 210), BOX)  # V3 has half the deck
        ps, tot = SC.missing_levels(self.piece(1, 210.0), hi, hz, BOX, ways=[foot])
        self.assertEqual((tot["class footbridge m2"], tot["class footbridge missing m2"], ps[0]["class"]), (128.0, 64.0, "footbridge"))

    def test_an_underground_level_is_told_by_what_v1_has_there(self):
        road = self.way(1, highway="trunk", tunnel="yes", layer="-1")
        metro = self.way(2, railway="subway", tunnel="yes", layer="-2")
        service = self.way(3, highway="service", tunnel="yes", layer="-1")
        foot = self.way(4, highway="footway", tunnel="yes", layer="-1")
        self.assertEqual(self.cls(-1, [road, metro, service, foot])[0], "road tunnel")
        self.assertEqual(self.cls(-1, [metro, service, foot])[0], "metro/rail tunnel")
        self.assertEqual(self.cls(-1, [service, foot])[0], "service tunnel")
        self.assertEqual(self.cls(-1, [foot])[0], "foot tunnel")
        self.assertEqual(self.cls(-1, [])[0], "unknown")
        self.assertEqual(self.cls(-1, [self.way(5, highway="footway", tunnel="building_passage")])[0], "unknown")

    def test_a_tunnel_level_inside_a_building_is_a_basement_not_a_tunnel(self):
        road = self.way(1, highway="trunk", tunnel="yes", layer="-1")
        inside = flat(0).astype(bool)
        inside[:, :12] = True  # 10 of the piece's 16 columns
        self.assertEqual(self.cls(-1, [road], inside)[0], "building basement")
        inside[:, :] = False
        inside[:, :6] = True   # 4 of 16
        self.assertEqual(self.cls(-1, [road], inside)[0], "road tunnel")

    def test_a_missing_bridge_stretch_is_told_by_its_way(self):
        hi, hz = SC.hits(square(0, 0, 40, 40, 200), BOX)
        deck = self.piece(1, 210.0)
        for tags, want in ((dict(highway="footway", bridge="yes"), "footbridge"), (dict(highway="primary", bridge="yes"), "road bridge"),
                           (dict(railway="rail", bridge="yes"), "rail bridge")):
            self.assertEqual(SC.bridge_stretches([self.way(1, **tags)], hi, hz, deck, BOX)[0][0]["class"], want)


class Water(unittest.TestCase):
    def test_v3_ground_over_water_above_its_level_is_a_patch(self):
        water = flat(np.nan)
        water[:, :10] = 190.0
        v3 = flat(190.2)          # at the water's level: the bed under it
        v3[4:6, 4:6] = 191.0      # 1 m above
        v3[10:12, 4:6] = 190.45   # under WATER_ABOVE
        v3[4:6, 12:14] = 195.0    # dry land: not water
        ps, tot = SC.water_patches(v3, water, BOX)
        self.assertEqual(len(ps), 1)
        self.assertEqual((ps[0]["m2"], ps[0]["max"], ps[0]["water"]), (16.0, 1.0, 190.0))
        self.assertEqual(tot["water m2"], 800.0)

    def test_the_photo_mesh_says_whether_the_ground_or_the_water_is_wrong(self):
        water = flat(190.0)
        v3 = flat(190.0)
        v3[4:7, 4:7] = 195.0
        self.assertEqual(SC.water_patches(v3, water, BOX, photo=flat(190.1))[0][0]["photo"]["vote"], "water")
        self.assertEqual(SC.water_patches(v3, water, BOX, photo=flat(195.2))[0][0]["photo"]["vote"], "V3")


class Mesh(unittest.TestCase):
    def test_v3_ground_takes_level_0_and_ground_decks_and_hits_skip_walls(self):
        t = square(0, 0, 20, 40, 200) + square(20, 0, 40, 40, 206) + square(0, 0, 20, 40, 210) + square(0, 0, 40, 40, 230)
        mesh = types.SimpleNamespace(t=t, level=[0, 0, 1, 1, 1, 1, None, None], kind=["earth"] * 6 + ["wall"] * 2, ground=[False, False, True, True, False, False, False, False])
        g, hi, hz, decks = SC.v3_surfaces(mesh, BOX)
        self.assertTrue((g[:, :10] == 200).all() and (g[:, 10:] == 206).all())  # (the ground deck is the ground)
        self.assertTrue((decks[:, :10] == 210).all() and (decks[:, 10:] == 206).all())
        self.assertFalse(np.isclose(hz, 230).any())


class Summary(unittest.TestCase):
    def test_a_unit_in_two_sets_counts_once(self):
        r = {"key": "52_61", "box": [0.0, 0.0, 250.0, 250.0], "set": "300", "stratum": "river", "status": "ok",
             "surface": [{"m2": 40.0, "m3": 120.0, "verdict": "unverified", "flags": [], "median": 3.0, "under": {"building": 0.0}}],
             "surface totals": {"compared m2": 100.0, "off m2": 40.0, "no v3 ground m2": 0.0},
             "levels": [], "level totals": {}, "bridges": [], "bridge totals": {}, "water": [], "water totals": {}}
        s = SC.summarize([r, dict(r, set="regions", stratum="R2")])
        self.assertEqual((s["units"], s["duplicates dropped"], s["surface"]["patches"]), (1, 1, 1))


class Classes(unittest.TestCase):
    def report(self, key, patches, levels=(), bridges=()):
        return {"key": key, "box": [0.0, 0.0, 250.0, 250.0], "set": "300", "stratum": "river", "status": "ok",
                "surface": list(patches), "surface totals": {"compared m2": 100.0, "off m2": 40.0, "no v3 ground m2": 0.0},
                "levels": list(levels), "level totals": {}, "bridges": list(bridges), "bridge totals": {}, "water": [], "water totals": {}}

    def p(self, m2, m3, verdict="unverified", flags=(), building=0.0, by=None):
        q = {"m2": m2, "m3": m3, "max": 9.0, "median": m3 / m2, "verdict": verdict, "flags": list(flags), "under": {"building": building},
             "at": [50.0, 14.0], "lidar": {"vote": None}, "photo": {"vote": None}, "v3 median": 0.0, "v1 median": 0.0, "length": 10.0}
        if by:
            q["off both by"] = by
        return q

    def test_the_summary_counts_each_class_per_unit(self):
        a = self.report("1_1", [self.p(40, 120, "V3 fault (photo)", ["photo with V1", "V3 off both"], by="photo"), self.p(8, 30, "unverified", ["V3 off both"], by="lidar"),
                                self.p(30, 60, "LiDAR fits V3 (circular)")])
        b = self.report("2_2", [self.p(50, 100, "V3 fault? (LiDAR only)", ["V3 off both"], by="lidar", building=0.9)])
        s = SC.summarize([a, b])
        u = s["per unit"]
        self.assertEqual(u["1_1"]["all"], {"V3 fault (photo)": 1, "unverified": 1, "LiDAR fits V3 (circular)": 1,
                                           "photo with V1": 1, "V3 off both (photo)": 1, "V3 off both (lidar)": 1})
        self.assertEqual(u["1_1"][">= 20 m2"], {"V3 fault (photo)": 1, "LiDAR fits V3 (circular)": 1, "photo with V1": 1, "V3 off both (photo)": 1})
        self.assertEqual(u["2_2"]["all"], {"V3 fault? (LiDAR only)": 1, "V3 off both (lidar)": 1})
        self.assertEqual(u["2_2"][">= 20 m2"], {})  # (inside a building)
        self.assertEqual(s["surface"]["flags"]["all"], {"photo with V1": 1, "V3 off both (photo)": 1, "V3 off both (lidar)": 2})

    def test_the_worst_30_are_by_misplaced_volume_outside_buildings(self):
        ps = [self.p(100 - k, 10.0 * k) for k in range(40)] + [self.p(500, 100000.0, building=0.8)]  # (the largest are the shallowest)
        s = SC.summarize([self.report("1_1", ps)])
        w = s["worst 30"]
        self.assertEqual(len(w), 30)
        self.assertEqual([q["m3"] for q in w], [10.0 * k for k in range(39, 9, -1)])
        for k in ("at", "m2", "max", "lidar", "photo", "verdict", "flags", "unit"):
            self.assertIn(k, w[0])

    def test_the_level_inventory_is_by_class(self):
        lv = [{"level": 1, "m2": 40.0, "class": "footbridge"}, {"level": 1, "m2": 60.0, "class": "road bridge"}, {"level": -1, "m2": 16.0, "class": "building basement"}]
        r = self.report("1_1", [], levels=lv)
        r["level totals"] = {"class footbridge m2": 100.0, "class footbridge missing m2": 40.0, "class road bridge m2": 60.0, "class road bridge missing m2": 60.0,
                             "class building basement m2": 16.0, "class building basement missing m2": 16.0}
        s = SC.summarize([r])
        inv = s["levels"]["inventory"]
        self.assertEqual(inv["decks"]["footbridge"], {"v1 m2": 100, "missing m2": 40, "pieces": 1})
        self.assertEqual(inv["underground"]["building basement"], {"v1 m2": 16, "missing m2": 16, "pieces": 1})
        self.assertNotIn("building basement", inv["decks"])


class Sample(unittest.TestCase):
    def test_the_draw_is_seeded_and_inside_the_units(self):
        us = [{"key": f"{i}_0", "set": "300", "box": [250.0 * i, 0.0, 250.0 * i + 250, 250.0]} for i in range(10)]
        a, b = SC.draw(us, 6), SC.draw(us, 6)
        self.assertEqual(a, b)
        self.assertNotEqual(a, SC.draw(us, 6, seed=1))
        for p in a:
            box = next(u["box"] for u in us if u["key"] == p["unit"])
            self.assertTrue(box[0] + 20 <= p["x"] <= box[2] - 20 and box[1] + 20 <= p["y"] <= box[3] - 20)

    def test_a_place_script_has_a_top_view_and_eye_height_views(self):
        s = SC.place_script({"at": [50.08, 14.41]}, "x")
        self.assertIn('"top": 120', s)
        self.assertEqual(s.count('"eye": 1.6'), 4)
        self.assertIn("t.heights([50.08, 14.41])", s)


class OpenFloors(unittest.TestCase):
    """The photo mesh's open-floor numbers (terrain3_compare/photo.py): the vehicle band left out
    (owner, 25 December), the floor-above-mesh area and its clusters. A 20 m square of 0.25 m
    cells, floor 10 m and the mesh 2 cm under it but where a test puts something."""
    BOX = (0.0, 0.0, 20.0, 20.0)

    def judge(self, floor_at=(), mesh_at=(), names=("open streets",)):
        import tempfile
        from pathlib import Path
        from unittest import mock

        import shapely

        from terrain3_compare import photo as P
        n = int(20 / P.CELL)
        floor, mesh = np.full((n, n), 10.0), np.full((n, n), 9.98)
        cells = lambda x0, y0, x1, y1: (slice(int(y0 / P.CELL), int(y1 / P.CELL)), slice(int(x0 / P.CELL), int(x1 / P.CELL)))
        for (x0, y0, x1, y1), z in floor_at:
            floor[cells(x0, y0, x1, y1)] = z
        for (x0, y0, x1, y1), z in mesh_at:
            mesh[cells(x0, y0, x1, y1)] = z
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "0_0.npy"
            np.save(f, floor.astype(np.float32))
            shapes = {c: shapely.to_wkb(shapely.box(*self.BOX)) for c in names}
            with mock.patch.object(P, "photo", return_value=(mesh, 0)):
                res = [P._tile(("0_0", self.BOX, f, None, shapes))]
        return {c: P.summarize(c, res) for c in names}

    CAR = ((0.0, 0.0, 4.0, 8.0), 11.4)  # 32 m2 of car roofs 1.4 m over the street (8 % of it)

    def test_a_car_height_bump_is_left_out_of_p95_and_its_area_reported(self):
        n = self.judge(mesh_at=[self.CAR])["open streets"]
        self.assertAlmostEqual(n["p95 |d|"], 0.02, places=3)
        self.assertAlmostEqual(n["p95 |d| with the vehicle band"], 1.4, places=3)
        self.assertEqual(n["vehicle band dropped m2"], 32)
        self.assertEqual(n["m2"], 400 - 32)
        self.assertEqual(n["floor above mesh m2"], 0)
        self.assertTrue(n["meets the open-floor bar"])

    def test_decks_and_rail_beds_keep_the_vehicle_band(self):
        n = self.judge(mesh_at=[self.CAR], names=("decks", "rail beds", "footpaths", "other open ground", "open streets away from it"))
        for c in ("decks", "rail beds"):
            self.assertAlmostEqual(n[c]["p95 |d|"], 1.4, places=3)
            self.assertNotIn("vehicle band dropped m2", n[c])
        for c in ("footpaths", "other open ground", "open streets away from it"):
            self.assertEqual(n[c]["vehicle band dropped m2"], 32)

    def test_a_floor_raised_0_6_m_is_caught_as_floor_above_mesh_and_not_hidden(self):
        n = self.judge(floor_at=[((2.0, 12.0, 5.0, 14.0), 10.62)], mesh_at=[self.CAR])["open streets"]
        self.assertEqual(n["floor above mesh m2"], 6.0)
        self.assertEqual(n["floor above mesh clusters"], 1)
        c = n["floor above mesh, clusters"][0]
        self.assertEqual(c["m2"], 6.0)
        self.assertAlmostEqual(c["x"], 3.5, places=1)
        self.assertAlmostEqual(c["y"], 13.0, places=1)
        self.assertAlmostEqual(c["median d"], 0.64, places=2)
        self.assertAlmostEqual(n["over 0.5 m"], 96 / (6400 - 512), places=4)  # counted, not dropped
        self.assertEqual(n["vehicle band dropped m2"], 32)

    def test_a_floor_raised_on_a_patch_under_2_m2_is_counted_but_no_cluster(self):
        n = self.judge(floor_at=[((2.0, 12.0, 3.0, 13.0), 10.62)])["open streets"]
        self.assertEqual(n["floor above mesh m2"], 1.0)
        self.assertEqual(n["floor above mesh clusters"], 0)

    def test_mesh_2_5_m_up_stays_dropped_as_before(self):
        n = self.judge(mesh_at=[((10.0, 2.0, 14.0, 10.0), 12.5)])["open streets"]  # a tree's crown, 32 m2
        self.assertEqual(n["m2"], 400 - 32)
        self.assertEqual(n["vehicle band dropped m2"], 0)
        self.assertAlmostEqual(n["p95 |d| with the vehicle band"], 0.02, places=3)

    def test_a_floor_1_m_too_low_under_no_car_is_hidden_by_the_vehicle_band_and_shown_only_as_dropped_area(self):
        # The filter can't tell a car from a floor sunk 0.8-2 m: the sunk floor leaves the numbers
        # and the bar, and only the dropped area tells it. On a deck it would still count.
        sunk = ((0.0, 0.0, 6.0, 6.0), 9.0)  # 36 m2, 9 % of the street, the mesh 1 m over it
        n = self.judge(floor_at=[sunk], names=("open streets", "decks"))
        self.assertAlmostEqual(n["open streets"]["p95 |d|"], 0.02, places=3)
        self.assertTrue(n["open streets"]["meets the open-floor bar"])
        self.assertEqual(n["open streets"]["vehicle band dropped m2"], 36)
        self.assertAlmostEqual(n["open streets"]["p95 |d| with the vehicle band"], 0.98, places=3)
        self.assertEqual(n["open streets"]["floor above mesh m2"], 0)
        self.assertAlmostEqual(n["decks"]["p95 |d|"], 0.98, places=3)
        self.assertIsNone(n["decks"]["meets the open-floor bar"])  # decks have their own bar

    BLOCK = 64  # cells per value below: 4 m2 at 0.25 m cells, so no count is lost to rounding

    def values(self, *pairs):
        """d per cell (floor - mesh), each value on `count` blocks of BLOCK cells."""
        return np.concatenate([np.full(count * self.BLOCK, d) for d, count in pairs])

    def test_the_band_edges_are_in_it(self):
        # In the band: mesh 0.8, 1.5, 1.9 and 2.0 m above the floor. Out of it: 0.6, 0.79 and
        # 2.01 m above (2.01 is dropped earlier, by the tile, not here), and a floor 0.9 m above.
        from terrain3_compare import photo as P
        m2 = self.BLOCK * P.CELL ** 2
        v = self.values((-0.6, 1), (-0.79, 1), (-0.8, 1), (-1.5, 1), (-1.9, 1), (-2.0, 1), (-2.01, 1), (0.9, 1), (0.0, 12))
        n = P.numbers(v, vehicles=True)
        self.assertEqual(n["vehicle band dropped m2"], round(4 * m2))
        self.assertEqual(n["m2"], round(16 * m2))
        self.assertEqual(n["floor above mesh m2"], round(m2, 1))
        self.assertEqual(P.numbers(v)["m2"], round(20 * m2))

    def test_the_band_never_drops_a_floor_above_the_mesh(self):
        # A floor 0.8-2 m ABOVE the mesh is a fault the band must not hide: it stays in p95.
        from terrain3_compare import photo as P
        v = self.values((0.9, 1), (1.5, 1), (0.0, 8))
        n = P.numbers(v, vehicles=True)
        self.assertEqual(n["vehicle band dropped m2"], 0)
        self.assertGreaterEqual(n["p95 |d|"], 1.4)
        self.assertFalse(P.meets(n))

    def test_the_bar_is_p95_half_a_metre(self):
        from terrain3_compare import photo as P
        self.assertTrue(P.meets(P.numbers(self.values((0.45, 1), (0.0, 9)), vehicles=True)))
        self.assertFalse(P.meets(P.numbers(self.values((0.55, 1), (0.0, 9)), vehicles=True)))


if __name__ == "__main__":
    unittest.main()
