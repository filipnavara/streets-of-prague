"""Survey errors must not become interpolated spikes or cross-tile seams."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import shapely
from shapely.geometry import LineString, MultiLineString, box
import dtm_heights as dh


class Identity:
    def transform(self, x, y):
        return x, y


class SurveyVertexTests(unittest.TestCase):
    def samples(self, lines, at=lambda p: np.full(len(p), 194.0)):
        return dh._survey_points([np.array(c, dtype=float) for c in lines], Identity(), at)

    def test_reject_before_interpolation_without_bridging_missing_vertex(self):
        points, rejected = self.samples([[(0, 0, 194), (6, 0, 294), (12, 0, 194)]])
        np.testing.assert_array_equal(points, [[0, 0, 194], [12, 0, 194]])
        self.assertEqual(rejected, 1)

    def test_connected_valid_runs_keep_surveyed_gradient(self):
        points, rejected = self.samples([[(0, 0, 194), (6, 0, 197), (12, 0, 294), (18, 0, 203), (24, 0, 206)]])
        self.assertEqual(rejected, 1)
        self.assertFalse(np.any((points[:, 0] > 6) & (points[:, 0] < 18)))
        np.testing.assert_allclose(points[:, 2], 194 + points[:, 0] / 2)

    def test_quay_ramp_and_underpass_corrections_retained(self):
        for height in [187.0, 201.0, 220.0]:
            with self.subTest(height=height):
                points, rejected = self.samples([[(0, 0, height), (8, 0, height)]])
                self.assertEqual(rejected, 0)
                self.assertGreater(len(points), 2)
                np.testing.assert_array_equal(points[:, 2], height)

    def test_steep_coherent_hillside_retained(self):
        points, rejected = self.samples([[(0, 0, 194), (10, 0, 224), (20, 0, 254)]], lambda p: 194 + p[:, 0] * 3)
        self.assertEqual(rejected, 0)
        np.testing.assert_allclose(points[:, 2], 194 + points[:, 0] * 3)

    def test_sunk_below_flat_ground_rejected(self):
        # náměstí Míru: a kerb whose every other vertex is 21 m below the square.
        flat = lambda p: np.full(len(p), 243.0)  # noqa: E731
        points, rejected = dh._survey_points([np.array([(0, 0, 243.6), (1, 0, 222.5), (3, 0, 243.8), (4, 0, 222.7)], dtype=float)],
                                             Identity(), flat, flat)
        self.assertEqual(rejected, 2)
        np.testing.assert_array_equal(points[:, 2], [243.6, 243.8])

    def test_stairs_down_to_sunk_floor_rejected(self):
        # náměstí Míru: stairs from the square (243 m) to the metro vestibule (222 m); the
        # floor is SUNK deep, the flight's middle vertices aren't, and both must go.
        flat = lambda p: np.full(len(p), 243.0)  # noqa: E731
        stairs = np.array([(0, 0, 243.5), (2, 0, 235.8), (4, 0, 229.9), (6, 0, 224.0), (8, 0, 222.5)], dtype=float)
        points, rejected = dh._survey_points([stairs], Identity(), flat, flat)
        self.assertEqual(rejected, 4)
        np.testing.assert_array_equal(points[:, 2], [243.5])

    def test_top_of_flight_joined_to_rejected_stairs_rejected(self):
        # náměstí Míru: the flight's top step (239.9 m, 2 m down) is 11 m from the nearest
        # rejected vertex, but a surveyed line joins them; the kerb it starts from stays.
        flat = lambda p: np.full(len(p), 242.0)  # noqa: E731
        lines = [np.array([(0, 0, 242.1), (2, 0, 239.9)], dtype=float),
                 np.array([(2, 0, 239.9), (13, 0, 228.8)], dtype=float),
                 np.array([(13, 0, 228.8), (16, 0, 225.6)], dtype=float)]
        points, rejected = dh._survey_points(lines, Identity(), flat, flat)
        self.assertEqual(rejected, 5)
        np.testing.assert_array_equal(points[:, 2], [242.1])

    def test_low_vertex_not_joined_to_stairs_retained(self):
        # A kerb 2 m down with no rejected stairs on its lines is left to the other rules.
        flat = lambda p: np.full(len(p), 242.0)  # noqa: E731
        lines = [np.array([(0, 0, 242.0), (4, 0, 240.0)], dtype=float),
                 np.array([(30, 0, 242.0), (40, 0, 225.0)], dtype=float)]
        points, rejected = dh._survey_points(lines, Identity(), flat, flat)
        self.assertEqual(rejected, 1)
        self.assertAlmostEqual(points[:, 2].min(), 240.0)

    def test_underpass_ramp_without_sunk_floor_retained(self):
        # A ramp 8 m down with nothing SUNK deep beside it is an underpass, not stairs.
        flat = lambda p: np.full(len(p), 243.0)  # noqa: E731
        ramp = np.array([(0, 0, 243.0), (10, 0, 239.0), (20, 0, 235.0)], dtype=float)
        points, rejected = dh._survey_points([ramp], Identity(), flat, flat)
        self.assertEqual(rejected, 0)
        self.assertAlmostEqual(points[:, 2].min(), 235.0)

    def test_sunk_near_lower_ground_retained(self):
        # A quay 21 m below the street 10 m away is low ground nearby, not an error.
        points, rejected = dh._survey_points([np.array([(0, 0, 222.0), (8, 0, 222.0)], dtype=float)], Identity(),
                                             lambda p: np.full(len(p), 243.0), lambda p: np.full(len(p), 221.0))
        self.assertEqual(rejected, 0)
        self.assertGreater(len(points), 2)

    def test_under_the_scan_moved_up(self):
        # Svornosti: a kerb's corner 2.2 m under the junction the scan has at 194.3–194.5 m.
        scan = lambda xs, ys, reach: (np.full(len(xs), 194.3), np.full(len(xs), 194.5))  # noqa: E731
        counts = {}
        points, rejected = dh._survey_points([np.array([(0, 0, 194.6), (6, 0, 192.1), (12, 0, 194.5)], dtype=float)],
                                             Identity(), lambda p: np.full(len(p), 194.0), None, scan, counts)
        self.assertEqual(rejected, 0)
        self.assertEqual(counts["off_scan"], 1)
        self.assertAlmostEqual(points[np.argmin(np.abs(points[:, 0] - 6)), 2], 194.3)
        self.assertGreater(points[:, 2].min(), 194.2)

    def test_under_the_scan_by_a_bridge_kept(self):
        # A quay street under a bridge's end, where the scan has the abutment over it.
        scan = lambda xs, ys, reach: (np.full(len(xs), 194.2), np.full(len(xs), 194.4))  # noqa: E731
        counts = {}
        points, _ = dh._survey_points([np.array([(0, 0, 191.0), (8, 0, 191.0)], dtype=float)], Identity(),
                                      lambda p: np.full(len(p), 192.0), None, scan, counts,
                                      lambda p: p[:, 0] > 4)
        self.assertEqual(counts["off_scan"], 1)
        self.assertEqual(points[0, 2], 194.2)
        self.assertEqual(points[-1, 2], 191.0)

    def test_between_vertices_under_the_scan_moved_up(self):
        # Lidická at Palackého most: a line from a vertex on the street (195.8 m) straight
        # to one on the ground under the bridge (190.8 m) 68 m on, both on the scan; the
        # street between is at 197 m, and the line's points there cut 4 m under it.
        def scan(xs, ys, reach):
            lo = np.where(xs < 60, 196.9, 190.8)
            return lo, lo + 0.2
        counts = {}
        points, _ = dh._survey_points([np.array([(0, 0, 196.9), (68, 0, 190.8)], dtype=float)],
                                      Identity(), lambda p: np.full(len(p), 196.0), None, scan, counts)
        street = points[points[:, 0] < 59]
        self.assertGreater(street[:, 2].min(), 196.9 - dh.OFF_SCAN - 1e-6)
        self.assertAlmostEqual(points[-1, 2], 190.8)
        self.assertGreater(counts.get("off_scan_between", 0), 0)

    def test_over_the_scan_kept(self):
        # An elevated road surveyed as ground: left as it was (its bridge's joins need it).
        scan = lambda xs, ys, reach: (np.full(len(xs), 200.0), np.full(len(xs), 200.4))  # noqa: E731
        points, rejected = dh._survey_points([np.array([(0, 0, 206.0), (8, 0, 206.0)], dtype=float)],
                                             Identity(), lambda p: np.full(len(p), 201.0), None, scan, {})
        self.assertEqual(rejected, 0)
        np.testing.assert_array_equal(points[:, 2], 206.0)

    def test_kerb_by_a_wall_within_the_scans_range_retained(self):
        # The scan has the wall's foot and top within 2 m: a kerb at either is on the ground.
        scan = lambda xs, ys, reach: (np.full(len(xs), 200.0), np.full(len(xs), 203.0))  # noqa: E731
        points, rejected = dh._survey_points([np.array([(0, 0, 200.2), (8, 0, 202.9)], dtype=float)],
                                             Identity(), lambda p: np.full(len(p), 201.5), None, scan)
        self.assertEqual(rejected, 0)
        self.assertGreater(len(points), 2)
        self.assertAlmostEqual(points[0, 2], 200.2)

    def test_no_scan_there_does_not_reject(self):
        scan = lambda xs, ys, reach: (np.full(len(xs), np.nan), np.full(len(xs), np.nan))  # noqa: E731
        points, rejected = dh._survey_points([np.array([(0, 0, 192.1), (8, 0, 192.1)], dtype=float)],
                                             Identity(), lambda p: np.full(len(p), 194.0), None, scan)
        self.assertEqual(rejected, 0)

    def test_unknown_lowest_does_not_reject(self):
        points, rejected = dh._survey_points([np.array([(0, 0, 222.0), (8, 0, 222.0)], dtype=float)], Identity(),
                                             lambda p: np.full(len(p), 243.0), lambda p: np.full(len(p), np.nan))
        self.assertEqual(rejected, 0)

    def test_unknown_terrain_does_not_reject_finite_survey(self):
        points, rejected = self.samples([[(0, 0, 294), (8, 0, 295)]], lambda p: np.full(len(p), np.nan))
        self.assertEqual(rejected, 0)
        self.assertGreater(len(points), 2)

    def test_nonfinite_vertices_split_runs(self):
        points, rejected = self.samples([[(0, 0, 194), (3, 0, np.nan), (6, 0, 194), (np.inf, 0, 194)]])
        self.assertEqual(rejected, 2)
        np.testing.assert_array_equal(points, [[0, 0, 194], [6, 0, 194]])

    def test_all_rejected_and_empty_sources(self):
        points, rejected = self.samples([[(0, 0, 294), (8, 0, 294)]])
        self.assertEqual(points.shape, (0, 3))
        self.assertEqual(rejected, 2)
        self.assertEqual(dh._survey_points([], Identity(), None)[0].shape, (0, 3))

    def test_multiline_components_remain_separate_in_source_cache(self):
        line = MultiLineString([[(0, 0, 194), (6, 0, 194)], [(20, 0, 200), (26, 0, 200)]])
        wall = MultiLineString([[(0, 8), (6, 8)], [(20, 8), (26, 8)]])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packages, lines = root / 'ZPS_OPL', root / 'ZPS_KR'
            packages.mkdir(); lines.mkdir()
            (packages / 'surfaces.zip').touch(); (lines / 'lines.zip').touch()
            def tables(package, codes):
                if package.parent == packages:
                    return [('surface', 0, box(0, -1, 26, 1))]
                return [('010000030402', 0, line), ('010000016802', 0, wall)]
            with patch.object(dh, 'CACHE', root), patch.object(dh, 'PACKAGES', packages), patch.object(dh, 'LINES', lines), \
                    patch.object(dh, '_tables', new=tables), patch.object(dh, '_inside', new=lambda g, _: g):
                _, raw, walls = dh.survey('test', (14.4, 50.08, 14.41, 50.09))
                self.assertEqual(len(raw), 2)
                self.assertEqual(len(walls), 2)
                points, _ = dh._survey_points(raw, Identity(), lambda p: np.full(len(p), 194.0))
                self.assertFalse(np.any((points[:, 0] > 6) & (points[:, 0] < 20)))
                _, cached, _ = dh.survey('test', (14.4, 50.08, 14.41, 50.09))
                np.testing.assert_array_equal(cached[0], raw[0])


class TerrainApplyTests(unittest.TestCase):
    def build(self, lines):
        xx, yy = np.meshgrid(np.arange(9) * 4, np.arange(9) * 4)
        water = shapely.Polygon([(18, -1), (33, -1), (33, 33), (23, 33)])
        bare = np.where(shapely.contains_xy(water, xx, yy), 184.0, 194.0).astype(np.float32)
        tiles = {(i, j): bare[j * 4:j * 4 + 5, i * 4:i * 4 + 5].copy() for i in range(2) for j in range(2)}
        boxes = {(i, j): box(i * 16, j * 16, (i + 1) * 16, (j + 1) * 16) for i, j in tiles}
        with patch.object(dh, 'survey', return_value=([box(7, -1, 13, 33)], [np.array(c, float) for c in lines], [])):
            out = dh.apply('test', None, Identity(), tiles, 4, 4.0, 0, 0, water, boxes)
        return tiles, out

    def test_spike_does_not_spread_to_street_bank_or_water_and_seams_match(self):
        tiles, out = self.build([[(7, 0, 194), (7, 12, 294), (7, 20, 194), (7, 32, 194)], [(13, 0, 194), (13, 32, 194)]])
        self.assertEqual(out['survey_rejected_vertices'], 1)
        self.assertGreater(out['street_points'], 0)
        self.assertGreater(out['water_points'], 0)
        for k, grid in tiles.items():
            self.assertTrue(np.isfinite(grid).all())
            self.assertLessEqual(grid.max(), 194.0)
            np.testing.assert_array_equal(grid[out['labels'][k] == 1], 184.0)
            self.assertGreater(grid[out['labels'][k] == 0].min(), 184.0)
        for j in range(2):
            np.testing.assert_array_equal(tiles[0, j][:, -1], tiles[1, j][:, 0])
        for i in range(2):
            np.testing.assert_array_equal(tiles[i, 0][-1], tiles[i, 1][0])

    def test_water_still_processed_when_all_vertices_rejected(self):
        tiles, out = self.build([[(7, 0, 294), (7, 32, 294)]])
        self.assertEqual(out['street_points'], 0)
        self.assertEqual(out['survey_rejected_vertices'], 2)
        self.assertGreater(out['water_points'], 0)
        for k, grid in tiles.items():
            np.testing.assert_array_equal(grid[out['labels'][k] == 1], 184.0)


class UnderpassTests(unittest.TestCase):
    """A street over a short underpass, both one surveyed surface (Na Veselí under
    5. května): the street's kerbs at 200 m along y = 18, the underpass road's at 194.5 m
    along y = 2, in the map's tunnel."""

    def build(self, tunnels):
        bare = np.full((17, 17), 200.0, dtype=np.float32)
        tiles = {(0, 0): bare.copy()}
        boxes = {(0, 0): box(0, 0, 64, 64)}
        lines = [[(2, 18, 200), (62, 18, 200)], [(2, 2, 194.5), (62, 2, 194.5)]]
        with patch.object(dh, 'survey', return_value=([box(2, 2, 62, 18)], [np.array(c, float) for c in lines], [])):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, boxes, tunnels=tunnels)
        return tiles[0, 0], out

    def test_the_street_over_an_underpass_keeps_its_own_kerbs(self):
        before, _ = self.build(())
        after, out = self.build([(shapely.LineString([(10, 2), (54, 2)]), 2.0)])
        self.assertLess(before[2, 8], 197.0)  # (32, 8): the road's kerbs were nearest
        self.assertGreater(out['sunk_kerbs'], 0)
        self.assertAlmostEqual(float(after[2, 8]), 200.0, delta=0.3)


    def test_a_street_under_a_railway_by_a_tunnel_keeps_its_kerbs(self):
        # Čuprova under the railway, a cycle path's tunnel beside it: the railway's edges
        # cut the street's survey into pieces, the one between them 4 m wide (deck kerbs
        # at 209 m along x = 30 and x = 34), the street's kerbs at 200 m along y = 24, all
        # in the tunnel's strip. The railway isn't a bridge of the map's; the LiDAR has
        # the street, 200 m.
        tiles = {(0, 0): np.full((17, 17), 200.0, dtype=np.float32)}
        boxes = {(0, 0): box(0, 0, 64, 64)}
        lines = [[(2, 24, 200), (62, 24, 200)], [(30, 12, 209), (30, 24, 209)], [(34, 12, 209), (34, 24, 209)]]
        polys = [box(2, 12, 30, 24), box(30, 12, 34, 24), box(34, 12, 62, 24)]
        flat = lambda xs, ys, reach: (np.full(len(xs), 200.0, dtype=np.float32), np.full(len(xs), 200.0, dtype=np.float32))  # noqa: E731
        with patch.object(dh, 'survey', return_value=(polys, [np.array(c, float) for c in lines], [])):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, boxes,
                           tunnels=[(shapely.LineString([(2, 17), (62, 17)]), 8.0)],
                           streets=[(LineString([(0, 18), (64, 18)]), 12.0)], scan=flat)
        self.assertEqual(out['sunk_kerbs'], 0)
        self.assertGreater(out['over_kerbs'], 0)
        for j in (4, 5):  # (32, 16) and (32, 20)
            self.assertAlmostEqual(float(tiles[0, 0][j, 8]), 200.0, delta=0.3)


    def test_a_street_over_a_footway_tunnel_keeps_its_kerbs(self):
        # Modřanská at Zlíchov: a footway's tunnel crosses under the street, whose lattice
        # points are in the tunnel's strip; the underpass's floor (196 m) is surveyed too,
        # and the terrain model dips over it.
        tiles = {(0, 0): np.full((17, 17), 200.0, dtype=np.float32)}
        tiles[0, 0][6:10, :] = 197.0
        boxes = {(0, 0): box(0, 0, 64, 64)}
        lines = [[(28, 2, 200), (28, 62, 200)], [(36, 2, 200), (36, 62, 200)],
                 [(2, 26, 196), (62, 26, 196)], [(2, 34, 196), (62, 34, 196)]]
        polys = [box(28, 2, 36, 26), box(28, 26, 36, 34), box(28, 34, 36, 62)]  # (the underpass's lines cut the street's surface)
        with patch.object(dh, 'survey', return_value=(polys, [np.array(c, float) for c in lines], [])):
            dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, boxes,
                     tunnels=[(shapely.LineString([(2, 30), (62, 30)]), 8.0)],
                     streets=[(LineString([(32, 0), (32, 64)]), 4.0)], level_across=False)
        for j in (7, 8):  # (32, 28) and (32, 32): not 196.3, a pit
            self.assertAlmostEqual(float(tiles[0, 0][j, 8]), 200.0, delta=0.3)

    def test_a_street_over_a_footway_tunnel_isnt_put_back_on_the_scans_floor(self):
        # Jeremiášova by Stodůlky: the bare-earth LiDAR reads the underpass's floor under the
        # street too, flat, and the street's points over it went back down to it after the
        # street rules (scan_held, which leaves the tunnels alone): a trench 4 m deep across
        # both carriageways. The points on a street crossing over a tunnel are marked apart.
        x_of = lambda i: i * 4.0  # noqa: E731
        points = np.array([[32.0, 10.0, 200.0]])
        _, tunnelled, over = dh._sunk_in_tunnels(points, [(shapely.LineString([(2, 30), (62, 30)]), 4.0)], (17, 17), x_of, x_of, 4.0,
                                                 streets=[(LineString([(32, 0), (32, 64)]), 4.0)])
        self.assertTrue(over[7, 8] and over[8, 8])  # (32, 28), (32, 32): on the street over it
        self.assertFalse(tunnelled[7, 8] or over[7, 2])  # (8, 28): in the tunnel's cutting beside the street
        self.assertTrue(tunnelled[7, 2])


class DeckKerbTests(unittest.TestCase):
    """A road in a cutting under an overpass, one surveyed surface (the D0 under Na
    Radosti): the road's kerbs at 200 m along y = 20 and y = 44, the overpass's deck
    kerbs at 209 m along x = 28 and x = 36, surveyed as ground. The LiDAR has no bridges:
    200 m everywhere."""

    def build(self, bridges, scan, ends=()):
        bare = np.full((17, 17), 200.0, dtype=np.float32)
        tiles = {(0, 0): bare.copy()}
        boxes = {(0, 0): box(0, 0, 64, 64)}
        lines = [[(2, 20, 200), (62, 20, 200)], [(2, 44, 200), (62, 44, 200)],
                 [(28, 2, 209), (28, 62, 209)], [(36, 2, 209), (36, 62, 209)]]
        flat = lambda xs, ys, reach: (np.full(len(xs), 200.0, dtype=np.float32), np.full(len(xs), 200.0, dtype=np.float32))  # noqa: E731
        # (One surface with its kerbs across its middle, more than SURVEY_REACH from many of
        # its points: here they're its own, not across a wall, so no reach.)
        with patch.object(dh, 'survey', return_value=([box(2, 2, 62, 62)], [np.array(c, float) for c in lines], [])), \
                patch.object(dh, 'SURVEY_REACH', 1e9), patch.object(dh, 'SURVEY_GONE', 2e9):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, boxes, bridges=bridges,
                           scan=flat if scan else None, level_across=False, bridge_ends=ends)
        return tiles[0, 0], out

    def test_the_road_under_a_bridge_takes_no_kerbs_of_its_deck(self):
        bridge = [box(30, 0, 34, 64)]
        before, _ = self.build(bridge, scan=False)
        after, out = self.build(bridge, scan=True)
        self.assertGreater(before[8, 8], 207.0)  # (32, 32): the upper level, the deck's
        self.assertGreater(out['deck_kerbs'], 0)
        self.assertAlmostEqual(float(after[8, 8]), 200.0, delta=0.3)

    def test_without_a_bridge_the_deck_s_kerbs_are_still_a_deck_s(self):
        before, _ = self.build((), scan=False)
        after, out = self.build((), scan=True)
        self.assertGreater(before[8, 7], 201.0)  # (28, 32): the two levels averaged
        self.assertEqual(out['deck_kerbs'], 0)
        self.assertGreater(out['over_kerbs'], 0)
        self.assertAlmostEqual(float(after[8, 7]), 200.0, delta=0.3)

    def test_past_the_end_the_map_gives_a_bridge_its_deck_is_still_over_the_road(self):
        # The bridge ends 4 m short of (32, 32), and the deck's kerbs past its end are as
        # far over the road's as the others.
        after, _ = self.build([box(30, 0, 34, 28)], scan=True)
        self.assertAlmostEqual(float(after[8, 8]), 200.0, delta=0.3)

    def test_a_bridge_s_last_metres_keep_its_deck_kerbs(self):
        # The bridge comes down to the ground at (32, 2), the deck's kerbs (28, 2) and
        # (36, 2) 4.5 m from it: the street's on from the bridge (Malovanka's slip road).
        # The road under the middle of the bridge still takes none of them.
        before, _ = self.build([box(30, 0, 34, 64)], scan=True)
        after, out = self.build([box(30, 0, 34, 64)], scan=True, ends=[(32, 2)])
        self.assertLess(float(before[1, 8]), 201.0)  # (32, 4)
        self.assertGreater(float(after[1, 8]), 207.0)
        self.assertAlmostEqual(float(after[8, 8]), 200.0, delta=0.3)  # (32, 32)

    def test_a_deck_the_map_does_not_draw_is_not_the_street_s_height(self):
        # The railway over Čuprova: a deck surveyed as ground over the street, its edges
        # across it cutting the street's surface in three, and no bridge in the map.
        tiles = {(0, 0): np.full((17, 17), 200.0, dtype=np.float32)}
        lines = [[(2, y, 200), (62, y, 200)] for y in (20, 44)] + [[(x, 20, 209), (x, 44, 209)] for x in (28, 36)]
        polys = [box(2, 20, 28, 44), box(28, 20, 36, 44), box(36, 20, 62, 44)]
        flat = lambda xs, ys, reach: (np.full(len(xs), 200.0, dtype=np.float32), np.full(len(xs), 200.0, dtype=np.float32))  # noqa: E731
        for scan in (None, flat):
            with patch.object(dh, 'survey', return_value=(polys, [np.array(c, float) for c in lines], [])):
                dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, {(0, 0): box(0, 0, 64, 64)}, scan=scan, level_across=False)
            if scan is None:
                self.assertGreater(float(tiles[0, 0][8, 8]), 207.0)  # (32, 32)
                tiles[0, 0] = np.full((17, 17), 200.0, dtype=np.float32)
        self.assertAlmostEqual(float(tiles[0, 0][8, 8]), 200.0, delta=0.3)

    def test_a_deck_between_two_bridge_outlines_is_still_a_deck(self):
        # Na Botiči under the railway at Michle: the decks' edges surveyed along the street,
        # 9 m over its kerbs, and OSM's two outlines with a gap between them. With no kerb
        # of the deck's surface on the ground, those in the gap were carried, and the
        # street under them a ridge.
        tiles = {(0, 0): np.full((17, 17), 200.0, dtype=np.float32)}
        lines = [[(2, y, 200), (62, y, 200)] for y in (10, 54)] + [[(2, y, 209), (62, y, 209)] for y in (24, 40)]
        polys = [box(2, 10, 62, 54), box(2, 24, 62, 40)]
        bridges = [box(0, 20, 22, 44), box(42, 20, 64, 44)]
        flat = lambda xs, ys, reach: (np.full(len(xs), 200.0, dtype=np.float32), np.full(len(xs), 200.0, dtype=np.float32))  # noqa: E731
        with patch.object(dh, 'survey', return_value=(polys, [np.array(c, float) for c in lines], [])), \
                patch.object(dh, 'SURVEY_REACH', 1e9), patch.object(dh, 'SURVEY_GONE', 2e9):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, {(0, 0): box(0, 0, 64, 64)},
                           bridges=bridges, scan=flat, streets=[(LineString([(0, 32), (64, 32)]), 22.0)])
        self.assertGreater(out['over_kerbs'], 0)
        self.assertAlmostEqual(float(tiles[0, 0][8, 8]), 200.0, delta=0.3)  # (32, 32)

    def test_a_viaduct_running_on_from_a_bridge_s_end_keeps_its_kerbs(self):
        # Jižní spojka over the tram and busway at Michle: the deck's edges run on past the
        # outline's end, and those kerbs have the deck on one side only.
        xs = np.arange(0.0, 31.0, 2.0)
        points = np.array([(x, y, 209.0) for y in (0.0, 14.0) for x in xs])
        deck = points[:, 0] <= 20
        up = ~deck
        self.assertTrue(dh._carried(points, up, np.zeros(len(points), bool), deck)[up].all())
        # (With a second outline from x = 30 on, those between the two are the deck's.)
        gap = (points[:, 0] > 20) & (points[:, 0] < 30)
        deck = ~gap
        self.assertFalse(dh._carried(points, gap, np.zeros(len(points), bool), deck)[gap].any())

    def test_a_street_climbing_onto_a_viaduct_the_map_does_not_draw_keeps_its_kerbs(self):
        # Its kerbs rise from 200 m to 206 m, 10 %, and leave the scan (200 m) at x = 32.
        tiles = {(0, 0): np.full((17, 17), 200.0, dtype=np.float32)}
        lines = [[(2, y, 200), (62, y, 206)] for y in (20, 44)]
        flat = lambda xs, ys, reach: (np.full(len(xs), 200.0, dtype=np.float32), np.full(len(xs), 200.0, dtype=np.float32))  # noqa: E731
        with patch.object(dh, 'survey', return_value=([box(2, 20, 62, 44)], [np.array(c, float) for c in lines], [])):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, {(0, 0): box(0, 0, 64, 64)}, scan=flat, level_across=False)
        self.assertEqual(out['over_kerbs'], 0)
        self.assertGreater(float(tiles[0, 0][8, 14]), 204.5)  # (56, 32): 205.4 m on the survey

    def test_a_bridge_s_ends_are_where_no_other_bridge_way_goes_on(self):
        ends = dh.bridge_ends([LineString([(0, 0), (10, 0)]), LineString([(10, 0), (30, 0)]), LineString([(20, 0), (20, 15)])])
        self.assertEqual(sorted(map(tuple, ends.tolist())), [(0.0, 0.0), (20.0, 15.0), (30.0, 0.0)])


def _river(length=200, width=12):
    """A straight river on a 4 m lattice: `width` points across (48 m), land either side."""
    wet = np.zeros((width + 8, length), dtype=bool)
    wet[4:4 + width] = True
    return wet


class CuttingTests(unittest.TestCase):
    # 5. května over Hvězdova: a bridge 10 m wide along y = 50, a street 7 m wide along
    # x = 50 under it, in a cutting 6 m deep (the ground at 264 m from 6 m off its middle).
    bridge = [(LineString([(0, 50), (100, 50)]), 10.0)]
    street = (LineString([(50, -50), (50, 150)]), 3.5)

    @staticmethod
    def cut(p):
        return np.where(np.abs(p[:, 0] - 50) < 6, 258.0, 264.0)

    def test_a_street_in_a_cutting_under_a_bridge_has_a_wall_either_side(self):
        walls = dh._cuttings(self.bridge, [self.street], self.cut)
        self.assertEqual(len(walls), 2)
        for line, low, top in walls:
            xy = shapely.get_coordinates(line)
            self.assertTrue(np.allclose(np.abs(xy[:, 0] - 50), 3.5 + dh.CUT_OUT))
            # From under the deck out to CUT_RUN past it either way.
            self.assertAlmostEqual(xy[:, 1].min(), 45 - dh.CUT_RUN, delta=dh.PIECE)
            self.assertAlmostEqual(xy[:, 1].max(), 55 + dh.CUT_RUN, delta=dh.PIECE)
            # The street is on the lower side.
            (x0, y0), (x1, y1) = xy[0], xy[-1]
            left = (x1 - x0) * (50 - y0) - (y1 - y0) * (50 - x0) > 0
            self.assertEqual(low, 1 if left else -1)
            self.assertTrue(top)

    def test_no_wall_in_a_valley_or_along_a_bridge(self):
        valley = lambda p: 258.0 + 0.2 * np.abs(p[:, 0] - 50)  # noqa: E731
        self.assertEqual(dh._cuttings(self.bridge, [self.street], valley), [])
        along = (LineString([(-50, 50), (150, 50)]), 3.5)
        self.assertEqual(dh._cuttings(self.bridge, [along], lambda p: np.where(np.abs(p[:, 1] - 50) < 6, 258.0, 264.0)), [])

    def test_the_wall_stops_where_a_street_joins(self):
        joining = (LineString([(53, 80), (120, 80)]), 2.0)
        walls = dh._cuttings(self.bridge, [self.street, joining], self.cut)
        east = [shapely.get_coordinates(line) for line, _, _ in walls if shapely.get_coordinates(line)[0, 0] > 50]
        self.assertEqual(len(east), 1)
        self.assertLess(east[0][:, 1].max(), 80)  # (short of its middle; its lane is out of the terrace)
        self.assertGreater(east[0][:, 1].min(), 45 - dh.CUT_RUN - dh.PIECE)


class WaterLevelTests(unittest.TestCase):
    def test_water_stands_no_higher_than_the_water_it_is_joined_to(self):
        wet = _river()
        level = np.where(wet, 5.0, np.inf).astype(np.float32)
        level[:, 120:] = np.where(wet[:, 120:], 45.0, np.inf)  # past the terrain model's edge: the plateau's height
        level[4:7, 40:60] = 9.0  # a bank's ramp the lowest terrain nearby didn't clear
        out, lowered = dh.level_water(level, wet, 4.0)
        assert lowered > 900
        assert out[wet].max() < 5.0 + 800 * dh.POOL_FALL + 0.3
        assert np.all(np.abs(np.diff(out[10])) < 0.05)

    def test_a_weir_keeps_the_pools_apart(self):
        wet = _river()
        level = np.where(wet, 5.0, np.inf).astype(np.float32)
        level[:, :100] = np.where(wet[:, :100], 7.5, np.inf)  # the pool above the weir
        weir = dh.weir_points([[[398.0, 0.0], [398.0, 120.0]]], wet.shape, lambda i: i * 4.0, lambda j: j * 4.0, 4.0)
        assert weir[:, 99].all() and not weir[:, 90].any()
        out, _ = dh.level_water(level, wet, 4.0, weir)
        assert np.allclose(out[wet & ~weir][:1], 7.5) and np.allclose(out[10, :95], 7.5) and np.allclose(out[10, 105:], 5.0)
        # Without the weir the upper pool would drain into the lower one.
        drained, _ = dh.level_water(level, wet, 4.0)
        assert drained[10, 50] < 5.5

    def test_a_sluice_between_two_pieces_of_a_weir_is_part_of_it(self):
        pieces = [[[400.0, 0.0], [400.0, 40.0]], [[400.0, 60.0], [400.0, 120.0]]]
        weir = dh.weir_points(pieces, (30, 200), lambda i: i * 4.0, lambda j: j * 4.0, 4.0)
        assert weir[12, 100] and weir[13, 100]

    def test_a_brook_keeps_its_fall(self):
        wet = np.zeros((9, 200), dtype=bool)
        wet[4] = True  # one point wide: narrow water
        level = np.where(wet, 5.0 + np.arange(200) * 4.0 * 0.03, np.inf).astype(np.float32)  # 3 % uphill
        out, lowered = dh.level_water(level, wet, 4.0)
        assert lowered == 0 and np.allclose(out[wet], level[wet])

    def test_a_lock_beside_a_weir_does_not_drain_the_upper_pool(self):
        wet = _river()
        wet[18:20, 80:120] = True  # a lock two points wide, round the weir
        wet[16:18, 80:82] = wet[16:18, 118:120] = True
        level = np.where(wet, 5.0, np.inf).astype(np.float32)
        level[:, :100] = np.where(wet[:, :100], 7.5, np.inf)
        weir = np.zeros(wet.shape, dtype=bool)
        weir[4:16, 98:102] = True
        out, _ = dh.level_water(level, wet, 4.0, weir)
        assert np.allclose(out[10, :95], 7.5) and np.allclose(out[10, 105:], 5.0)
        assert out[18, 81] > 7.0 and out[18, 119] < 5.1  # the lock's ends at their pools' levels

    def test_a_ramp_along_the_bank_comes_down_to_the_pool(self):
        wet = _river()
        level = np.where(wet, 5.0, np.inf).astype(np.float32)
        level[4:6, 40:60] = 9.0  # the terrain model's bank, in the water's first two rows
        out, lowered = dh.level_water(level, wet, 4.0)
        assert lowered == 40 and out[4:6, 40:60].max() < 5.5


class LidarGroundTests(unittest.TestCase):
    """The LiDAR as the ground (`sharp`): the scan is bare earth, 200 m everywhere, and
    one street surveyed along y = 32, its kerbs along y = 20 and y = 44, from x = 2 at
    `west` to x = 62 at `east` (m)."""

    def build(self, west, east=None, deck=None, bridges=()):
        east = west if east is None else east
        tiles = {(0, 0): np.full((17, 17), 200.0, dtype=np.float32)}
        boxes = {(0, 0): box(0, 0, 64, 64)}
        lines = [[(2, y, west), (62, y, east)] for y in (20, 44)]
        polys = [box(2, 20, 62, 44)]
        if deck:
            # A bridge's deck over the street at `deck`, surveyed as ground: its two edges
            # across the street cut the street's surface in three, as in the survey.
            lines += [[(x, 20, deck), (x, 44, deck)] for x in (28, 36)]
            polys = [box(2, 20, 28, 44), box(28, 20, 36, 44), box(36, 20, 62, 44)]
        flat = lambda xs, ys, reach: (np.full(len(xs), 200.0, dtype=np.float32), np.full(len(xs), 200.0, dtype=np.float32))  # noqa: E731
        with patch.object(dh, 'survey', return_value=(polys, [np.array(c, float) for c in lines], [])):
            dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, boxes, sharp=True, scan=flat, bridges=bridges)
        return tiles[0, 0]

    def test_a_street_near_the_scan_is_the_scan(self):
        self.assertAlmostEqual(float(self.build(200.3)[8, 8]), 200.0, delta=0.01)

    def test_a_street_on_a_viaduct_the_map_does_not_draw_keeps_the_survey(self):
        self.assertAlmostEqual(float(self.build(209.0)[8, 8]), 209.0, delta=0.01)

    def test_a_street_climbing_onto_one_keeps_the_survey_up_there(self):
        # Its kerbs leave the scan at x = 22 and carry on at the street's grade, 15 %.
        h = self.build(200.0, 209.0)
        self.assertGreater(float(h[8, 8]), 204.0)
        self.assertAlmostEqual(float(h[8, 2]), 200.0, delta=0.01)

    def test_a_little_over_the_scan_it_is_a_mix(self):
        h = float(self.build(202.5)[8, 8])
        self.assertGreater(h, 200.5)
        self.assertLess(h, 202.0)

    def test_under_one_of_the_map_s_bridges_the_street_is_the_survey_s(self):
        # The scan fills in under the deck at 200 m, over a road 1.5 m lower.
        self.assertAlmostEqual(float(self.build(198.5)[8, 8]), 200.0, delta=0.01)
        self.assertAlmostEqual(float(self.build(198.5, bridges=[box(0, 0, 64, 64)])[8, 8]), 198.5, delta=0.01)

    def test_a_deck_s_kerbs_over_a_street_are_not_its_height(self):
        # (The railway over Čuprova.)
        self.assertAlmostEqual(float(self.build(200.0, deck=209.0)[8, 8]), 200.0, delta=0.01)


class BelowAWallTests(unittest.TestCase):
    """A surveyed surface that reaches over a retaining wall (the Strahov tunnel's exit
    under Patočkova): its kerbs at 206 m along y = 42 and up its sides, on the terrace
    the scan has from y = 38; south of that the scan has the road below the wall, 200 m."""

    def build(self, scan, ends=()):
        tiles = {(0, 0): np.full((17, 17), 200.0, dtype=np.float32)}
        boxes = {(0, 0): box(0, 0, 64, 64)}
        lines = [[(2, 30, 206), (2, 42, 206), (62, 42, 206), (62, 30, 206)]]

        def terrace(xs, ys, reach):
            ys = np.asarray(ys)
            lo = np.where(ys - reach >= 38, 206.0, 200.0).astype(np.float32)
            hi = np.where(ys + reach >= 38, 206.0, 200.0).astype(np.float32)
            return lo, hi
        with patch.object(dh, 'survey', return_value=([box(2, 30, 62, 42)], [np.array(c, float) for c in lines], [])):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, boxes,
                           scan=terrace if scan else None, level_across=False, no_feather=True,
                           bridge_ends=ends)
        return tiles[0, 0], out

    def test_the_ground_below_the_wall_is_the_scan_s(self):
        before, _ = self.build(scan=False)
        after, out = self.build(scan=True)
        self.assertGreater(float(before[8, 8]), 205.0)  # (32, 32): the kerbs' height
        self.assertGreater(out['below_wall'], 0)
        self.assertAlmostEqual(float(after[8, 8]), 200.0, delta=0.01)
        self.assertGreater(float(after[10, 8]), 205.0)  # (32, 40): on the terrace, the survey's

    def test_not_by_a_bridge_s_end(self):
        # A bridge coming down at (32, 30): the scan's road there is under its deck.
        after, _ = self.build(scan=True, ends=[(32.0, 30.0)])
        self.assertGreater(float(after[8, 8]), 205.0)
        self.assertAlmostEqual(float(after[8, 4]), 200.0, delta=0.01)  # (16, 32): 16 m from it



class FloorTests(unittest.TestCase):
    """A street running north into an underpass's mouth at y = 30, between walls at
    x = 26 and x = 38 (terrain_floors.json): the ground on top is at 205 m, the street at
    200 m. The build has the street right up to y = 6 and the top's height on it from
    there to the mouth, and the first row on top over the mouth sags to 203 m."""

    def build(self, floors):
        ys, xs = np.mgrid[0:17, 0:17] * 4.0
        bare = np.full((17, 17), 205.0, dtype=np.float32)
        bare[(ys <= 4) & (xs >= 28) & (xs <= 36)] = 200.0
        bare[(ys <= 4) & (xs >= 20) & (xs <= 24)] = 201.0  # (beside the street out of the open end)
        bare[(ys == 32) & (xs >= 28) & (xs <= 36)] = 203.0
        tiles = {(0, 0): bare.copy()}

        def scan(xs, ys, reach):
            xs, ys = np.asarray(xs), np.asarray(ys)
            low = (xs + reach >= 26) & (xs - reach <= 38) & (ys - reach <= 30)
            high = ~((xs - reach >= 26) & (xs + reach <= 38) & (ys + reach <= 30))
            return np.where(low, 200.0, 205.0).astype(np.float32), np.where(high, 205.0, 200.0).astype(np.float32)
        lines = [[(2, 50, 205), (10, 50, 205)]]
        with patch.object(dh, 'survey', return_value=([box(2, 50, 10, 58)], [np.array(c, float) for c in lines], [])):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, {(0, 0): box(0, 0, 64, 64)},
                           floors=floors, scan=scan, scan_levels=False, level_across=False, no_feather=True)
        return tiles[0, 0], out

    def test_a_listed_floor_is_the_scans_street_and_a_terrace(self):
        before, _ = self.build(())
        after, out = self.build([box(26, 6, 38, 30)])
        self.assertAlmostEqual(float(before[5, 8]), 205.0, delta=0.01)  # (32, 20): the bank
        self.assertEqual(out['floor_points'], 18)  # x = 28, 32, 36 by y = 8 … 28
        for j in range(2, 8):
            for i in (7, 8, 9):
                self.assertAlmostEqual(float(after[j, i]), 200.0, delta=0.01)
                self.assertGreaterEqual(int(out['labels'][0, 0][j, i]), 2)
        self.assertEqual(int(out['labels'][0, 0][1, 8]), 0)  # (32, 4): the street out of its open end
        self.assertEqual(int(out['labels'][0, 0][8, 8]), 0)  # (32, 32): on top over the mouth
        self.assertEqual(len(out['terraces'][0, 0]), 1)

    def test_the_ground_on_top_beside_it_is_lifted_but_not_at_its_open_end(self):
        before, _ = self.build(())
        after, out = self.build([box(26, 6, 38, 30)])
        for i in (7, 8, 9):
            self.assertAlmostEqual(float(before[8, i]), 203.0, delta=0.01)
            self.assertAlmostEqual(float(after[8, i]), 205.0, delta=0.01)  # (28 … 36, 32)
        self.assertGreaterEqual(out['floor_rim'], 3)
        # (24, 4) and (20, 4): beside the street past the floor's open end, 205 m ground
        # not far off. Lifted, they tilt the street beside them.
        self.assertAlmostEqual(float(after[1, 6]), 201.0, delta=0.01)
        self.assertAlmostEqual(float(after[1, 5]), 201.0, delta=0.01)
        self.assertAlmostEqual(float(after[1, 8]), 200.0, delta=0.01)


class PortalFaceTerraceTests(unittest.TestCase):
    """A way coming east out of a hill (205 m from x = 36, 200 m below it) onto a car
    street running north-south at x = 28, 8 m wide: the wall across its mouth has its
    terrace on the street's side."""

    def build(self, walk):
        ys, xs = np.mgrid[0:17, 0:17] * 4.0
        tiles = {(0, 0): np.where(xs >= 36, 205.0, 200.0).astype(np.float32)}
        kerbs = [[(x, y, 200) for y in range(0, 65, 8)] for x in (24, 32)]
        with patch.object(dh, 'survey', return_value=([box(24, 0, 32, 64)], [np.array(c, float) for c in kerbs], [])):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, {(0, 0): box(0, 0, 64, 64)},
                           streets=[(LineString([(28, -10), (28, 74)]), 4.0)],
                           portals=[(LineString([(33, 32), (64, 32)]), 3.0, walk)],
                           scan_levels=False, level_across=False, no_feather=True)
        return tiles[0, 0], out

    def test_a_footways_forecourt_leaves_the_street_out(self):
        # Mezi Vodami: an underpass's forecourt took in the carriageway beside it and bent
        # it 2 m.
        after, out = self.build(True)
        self.assertEqual(out['portal_faces'], 1)
        self.assertGreater(out['terrace_off_streets_m2'], 0)
        self.assertEqual(out['wall_tops'], 0)  # (no strip on top, like a road tunnel's)
        np.testing.assert_allclose(after[:, 6:9], 200.0, atol=0.01)  # x = 24 … 32

    def test_a_road_tunnels_terrace_is_behind_its_face_clear_of_the_street_in_front(self):
        _, out = self.build(False)
        self.assertEqual(out['portal_faces'], 1)
        self.assertEqual(out['terrace_off_streets_m2'], 0)


class StreetOverATunnelTests(unittest.TestCase):
    """A road tunnel coming east out of a hill (205 m from x = 36, 200 m below it), and a
    car street in a cutting at 203 m crossing over it 6 m behind its mouth, north-south
    between x = 38 and x = 46."""

    def test_only_the_tunnels_own_street_takes_the_tops_heights(self):
        # Florenc: a primary link crossing over a service road's tunnel was lifted where it
        # came within REACH of the mouth's wall and stepped 3-4 m where it left.
        ys, xs = np.mgrid[0:17, 0:17] * 4.0
        tiles = {(0, 0): np.where(xs >= 36, 205.0, 200.0).astype(np.float32)}
        kerbs = [[(x, y, 203) for y in range(0, 65, 8)] for x in (38, 46)]
        with patch.object(dh, 'survey', return_value=([box(38, 0, 46, 64)], [np.array(c, float) for c in kerbs], [])):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, {(0, 0): box(0, 0, 64, 64)},
                           streets=[(LineString([(42, -10), (42, 74)]), 4.0)],
                           portals=[(LineString([(33, 32), (64, 32)]), 5.0, False)],
                           scan_levels=False, level_across=False, no_feather=True)
        self.assertEqual(out['portal_faces'], 1)
        np.testing.assert_allclose(tiles[0, 0][1:16, 10:12], 203.0, atol=0.01)  # x = 40, 44
        self.assertGreater(out['terrace_off_streets_m2'], 0)  # (and it isn't in the terrace on top)

    def test_a_street_over_the_tunnels_own_keeps_its_ground(self):
        # Komořanská over the Komořany tunnel: the tunnel's own road runs on under it, and
        # where the two overlap the terrace on top took the crossing street too, leaning
        # it 32 % (December 2026).
        ys, xs = np.mgrid[0:17, 0:17] * 4.0
        tiles = {(0, 0): np.where(xs >= 36, 205.0, 200.0).astype(np.float32)}
        kerbs = [[(x, y, 203) for y in range(0, 65, 8)] for x in (38, 46)]
        with patch.object(dh, 'survey', return_value=([box(38, 0, 46, 64)], [np.array(c, float) for c in kerbs], [])):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, {(0, 0): box(0, 0, 64, 64)},
                           streets=[(LineString([(42, -10), (42, 74)]), 4.0), (LineString([(0, 32), (64, 32)]), 2.5)],
                           portals=[(LineString([(33, 32), (64, 32)]), 5.0, False)],
                           scan_levels=False, level_across=False, no_feather=True)
        self.assertEqual(out['portal_faces'], 1)
        np.testing.assert_allclose(tiles[0, 0][1:16, 10:12], 203.0, atol=0.01)  # x = 40, 44

    def test_a_street_over_the_mouth_comes_up_to_its_own_level(self):
        # Komořanská over the Komořany tunnel: the terrain model's cells on its
        # carriageway beside the face read part of the mouth's cutting, 2 m low, and with
        # no face lifting a crossing street they stayed as dips across it (December 2026).
        ys, xs = np.mgrid[0:17, 0:17] * 4.0
        grid = np.where(xs >= 36, 205.0, 200.0).astype(np.float32)
        grid[7:10, 10] = 203.0  # x = 40, y = 28-36: the cutting's edge on the street
        tiles = {(0, 0): grid}
        with patch.object(dh, 'survey', return_value=([], [], [])):
            out = dh.apply('test', None, Identity(), tiles, 16, 4.0, 0, 0, None, {(0, 0): box(0, 0, 64, 64)},
                           streets=[(LineString([(42, -10), (42, 74)]), 4.0)],
                           portals=[(LineString([(33, 32), (64, 32)]), 5.0, False)],
                           scan_levels=False, level_across=False, no_feather=True)
        self.assertEqual(out['portal_faces'], 1)
        np.testing.assert_allclose(tiles[0, 0][7:10, 10], 205.0, atol=0.05)
        self.assertLessEqual(tiles[0, 0][:, 10:12].max(), 205.01)  # and no higher


if __name__ == '__main__':
    unittest.main()



class MouthTerraceTests(unittest.TestCase):
    """A mouth's terrace stands at its hill's height at least (dtm_heights._stand): the
    face is wider than the bore, and behind it beside the bore's strip the terrain model's
    slope down to the cutting was left in the terrace."""

    def test_a_terrace_s_low_points_come_up_and_nothing_else_moves(self):
        grid = np.array([[206.0, 204.5, 207.0, 204.5, np.nan], [200.0, 203.0, 205.0, 209.0, 201.0]], dtype=np.float32)
        terrace = np.array([[2, 2, 2, 0, 2], [0, 3, 3, 3, 4]], dtype=np.int32)
        self.assertEqual(dh._stand(grid, terrace, {2: 206.0, 3: 205.0, 4: np.inf}), 2)
        np.testing.assert_array_equal(grid, np.array([[206.0, 206.0, 207.0, 204.5, np.nan], [200.0, 205.0, 205.0, 209.0, 201.0]], dtype=np.float32))

    def test_no_terraces(self):
        grid = np.full((2, 2), 200.0, dtype=np.float32)
        self.assertEqual(dh._stand(grid, np.zeros((2, 2), dtype=np.int32), {}), 0)
