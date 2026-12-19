"""Small synthetic spans and the independent ground paths underneath."""

import unittest

import numpy as np
import shapely as s

from terrain_bridge_paths import (corner_ramp, correction, exposed_surface, extend_landing, flat_bank,
                                  path_axis, paved_corners, shared_landing, walkway_ramp)
from terrain_edges import rings


class BridgePathTests(unittest.TestCase):
    def setUp(self):
        self.xy = np.column_stack([np.arange(11), np.zeros(11)])
        self.surface = np.full(11, 205.)
        self.old = np.full(11, 203.)
        self.lower = np.full(11, 198.)

    def test_short_link_between_two_deck_labels_has_one_shared_landing(self):
        area = s.box(-20, -20, 20, 20)
        slabs = [dict(level=k, kind='bridge', polys=rings(area)) for k in (1, 2)]
        way = dict(u=0, v=1, level=2, hw='footway', pts=[[-10, 0], [0, 0]])
        link = dict(u=2, v=1, level=1, hw='footway', pts=[[6, 0], [0, 0]])
        tile = dict(box=area.bounds, structures=slabs, walk=[way, link])
        survey = lambda x, y: x*0+205
        other, slab, xy = shared_landing(tile, way, 'v', 205, area, survey, survey)
        self.assertIs(slab, slabs[0])
        self.assertIs(other, link)
        samples = np.tile([204., 204., 198.], (2, len(xy), 1))
        ramp = walkway_ramp(way, [204.8, 205.], 3)
        self.assertTrue(extend_landing(way, ramp, 'v', link, slab, samples))
        self.assertEqual(ramp['pts'][-3:], [[0., 0., 205.], [6., 0., 205.], [7.5, 0., 205.]])
        self.assertTrue(all(p[2] == 205 for p in slab['ramps'][0]['pts']))
        self.assertFalse(extend_landing(way, ramp, 'v', link, slab, samples))
        tile['walk'].append(dict(link, u=3))
        self.assertIsNone(shared_landing(tile, way, 'v', 205, area, survey, survey))

    def test_a_crossing_below_the_pavement_must_not_be_lifted(self):
        way = dict(u=1, v=0, pts=[[0, 0], [10, 0]])
        link = dict(u=1, v=2, pts=[[0, 0], [-4, 0]])
        ramp = walkway_ramp(way, [205., 205.], 3)
        lower = {}
        samples = np.tile([204., 204., 198.], (2, 9, 1))
        samples[1, :, 1] = 201.
        self.assertFalse(extend_landing(way, ramp, 'u', link, lower, samples))
        self.assertNotIn('ramps', lower)
        self.assertEqual(ramp, walkway_ramp(way, [205., 205.], 3))

    def test_paved_nose_needs_a_matching_bank_away_from_the_carriageway(self):
        area = s.box(-15, -20, 40, 20)
        slab = s.Polygon([(0, 0), (12, 4), (30, 4), (30, -4), (12, -4)])
        surface = dict(pavement=rings(slab), road=rings(s.box(10, -1, 25, 1)))
        deck = dict(kind='bridge', level=2, polys=rings(slab), deckSurface=surface)
        tile = dict(box=area.bounds, roads={'pavement': rings(s.box(-5, -6, 8, 6))}, structures=[deck])

        def detect(ground):
            return list(paved_corners({(1, 2): tile}, area, ground, lambda x, y: 205.+x*.05))

        self.assertFalse(detect(lambda x, y: 198. + x*.05))
        [(_, _, xy, expected)] = detect(lambda x, y: 205. + x*.05)
        np.testing.assert_allclose(xy[0], [0, 0])
        np.testing.assert_allclose(expected[[0, -1]], [205, 205.25])
        surface['road'] = rings(s.box(5, -1, 25, 1))
        self.assertFalse(detect(lambda x, y: 205. + x*.05))

    def test_only_adjust_the_top_of_an_ungraded_overhang(self):
        slab = np.full(11, 205.32)
        samples = np.column_stack([slab, slab, self.surface])
        ramp = corner_ramp(self.xy, self.surface, samples)
        self.assertEqual(ramp['pts'][1], [0., 0., 205.])
        self.assertGreater(ramp['feather'], 0)
        self.assertIsNone(corner_ramp(self.xy, self.surface, np.column_stack([slab, slab, self.lower])))
        self.assertIsNone(corner_ramp(self.xy, self.surface, np.column_stack([slab, self.old, self.surface])))
        self.assertIsNone(corner_ramp(self.xy, slab, samples))

    def test_require_ground_and_exposed_bank_at_the_same_level(self):
        def height(x, y):
            return 205. + .03*x

        start = np.zeros(2)
        direction = np.array([1., 0.])
        self.assertAlmostEqual(flat_bank(start, direction, height, height), 204.932, places=2)
        # A retaining wall, a canopy and a falling approach are not flat banks.
        for top, ground in [(lambda x, y: height(x,y)+6., height),
                            (lambda x, y: height(x,y)+10., height),
                            (height, lambda x, y: 205.+.4*x)]:
            self.assertIsNone(flat_bank(start, direction, ground, top))

    def test_robust_photo_trace_rejects_an_occluded_bridge(self):
        axis = s.LineString([(0, 0), (12, 0)])
        def heights(x,y):
            return np.where(abs(x - 5) < 1, 214., 205. + .05*x)
        xy, z = exposed_surface(axis, heights)
        np.testing.assert_allclose(z, 205. + .05*xy[:, 0])
        self.assertIsNone(exposed_surface(axis, lambda x, y: np.where(x < 6, 201., 210.)))

    def test_ends_meet_road_and_bank_in_either_direction(self):
        road = np.where(self.xy[:, 0] > 8, 205., 203.)
        samples = np.column_stack([self.old, road, self.lower])
        for order in [1, -1]:
            ends = correction(self.xy[::order], self.surface, [False, False],
                              [204.96, None][::order], samples[::order])
            np.testing.assert_allclose(ends[::order], [204.96, 205.])
        # Without a matching bank do not force a 2 m rise on a short path.
        self.assertIsNone(correction(self.xy, self.surface, [False]*2, [None]*2, samples))
        # A roof does not win over both the slab and the survey.
        self.assertIsNone(correction(self.xy, self.surface+5, [False]*2, [None]*2, samples))

    def test_stair_ties_the_pavement_without_moving_an_unconnected_span(self):
        raw = self.old + 1.25
        road = raw + np.linspace(0, .7, len(raw))
        ground = self.lower.copy()
        ground[0] = 204.91
        samples = np.column_stack([raw, road, ground])
        self.assertIsNone(correction(self.xy, self.surface, [False]*2, [None]*2, samples))
        ends = correction(self.xy, self.surface, [True, False], [None]*2, samples)
        np.testing.assert_allclose(ends, [204.91, 204.95])

    def test_feather_extends_beyond_actual_path_and_excludes_degenerate_lines(self):
        way = dict(pts=[[0,0],[4,0],[4,6]], hw='footway', level=1)
        ramp = walkway_ramp(way, [205., 206.], 3)
        self.assertEqual(ramp['pts'][1:-1], [[0,0,205.], [4,0,205.4], [4,6,206.]])
        self.assertEqual(ramp['pts'][0][0], -ramp['feather'])
        self.assertEqual(ramp['pts'][-1][1], 6+ramp['feather'])
        self.assertIsNotNone(path_axis(way))
        for changed in [dict(level=0), dict(pts=[[0,0],[0,0],[4,6]]), dict(hw='steps'), dict(tunnel=True)]:
            self.assertIsNone(path_axis(way | changed))
