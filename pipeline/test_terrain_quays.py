"""Small synthetic sections. No street names or tile coordinates from the map."""
import unittest
from unittest.mock import patch

import numpy as np
import shapely as s

from terrain_edges import polygons
from terrain_quays import (connect, fit_quays, fit_underpasses, foot_width, free_band, inland_width, join_stair_walls,
                           level_approaches, lower_approach, lower_returns, measured_edges, traces, transition,
                           underpasses, wall_face)


def shelves(x, y):
    return np.where(y < 0, 187., 191.)


def run(a, b):
    x = np.arange(a, b + .01, .4)
    return np.column_stack([x, np.tile([0., 0., 1., 187., 191.], (len(x), 1))])


def poly(shape):
    return [list(shape.exterior.coords)]


class QuayTests(unittest.TestCase):
    def test_face_below_the_crest_needs_both_visible_benches(self):
        line = s.LineString([(0, 0, 189), (12, 0, 189)])
        self.assertFalse(list(measured_edges(line, shelves)))
        for side in (-1, 1):
            def canopy(x, y):
                return shelves(x, y) + np.where(y*side > 0, 5., 0.)
            self.assertFalse(list(measured_edges(line, shelves, canopy)))
        [(_, _, lo, hi)] = measured_edges(line, shelves, shelves)
        np.testing.assert_allclose(hi - lo, 4.)

    def test_partial_canopy_and_mixed_laser_pixel_do_not_interrupt_a_wall(self):
        line = s.LineString([(0, 0, 189), (12, 0, 189)])

        def partial(x, y):
            return shelves(x, y) + np.where((y >= 1.5) & (x > 4) & (x < 7), 6., 0.)

        def mixed(x, y):
            return shelves(x, y) - np.where((y <= 1.) & (y > 0) & (x > 7) & (x < 8), .37, 0.)

        [(xy, _, lo, hi)] = measured_edges(line, mixed, partial)
        np.testing.assert_allclose(xy[[0, -1], 0], [0, 12])
        np.testing.assert_allclose(hi-lo, 4.)
        self.assertFalse(list(measured_edges(line, mixed, lambda x, y: shelves(x, y) + (y >= 1.25))))

    def test_wide_foot_requires_continuous_clear_paving_at_the_lower_height(self):
        r = run(0, 20)
        area = s.box(-1, -8, 21, 8)
        empty = s.Polygon()
        width = foot_width(r, shelves, shelves, area, empty, area)
        self.assertGreater(width.min(), 6.)
        for check in [lambda x, y: shelves(x, y) + (y < -4),
                      lambda x, y: np.where(y < -4, np.nan, shelves(x, y))]:
            self.assertLessEqual(foot_width(r, shelves, check, area, empty, area).max(), 4.)
        for dropped, obstacle, paving in [(shelves, s.box(10, -5, 15, -3), area),
                                          (shelves, empty, s.box(-1, -3, 21, 5)),
                                          (lambda x, y: shelves(x, y) - (y < -3), empty, area)]:
            w = foot_width(r, dropped, shelves, paving, obstacle, area)
            self.assertLess(w[30], 3.)
            self.assertLessEqual(np.max(abs(np.diff(w))), .401)

    def test_promenade_continues_beside_steps_but_stops_before_crossing_them(self):
        area = s.box(-1, -8, 21, 8)
        r = run(0, 20)
        beside = s.box(20.5, -2, 24, 0)
        clear = foot_width(r, shelves, shelves, area, beside, area)
        self.assertGreater(clear.min(), 6.)
        # A narrow crosswise barrier in the first two metres is nearer
        # than the samples that establish the width of the far paving.
        across = s.box(17, -1.6, 24, -1.5)
        blocked = foot_width(r, shelves, shelves, area, across, area)
        self.assertLessEqual(blocked[-1], 1.25)
        self.assertLess(blocked[-10], 2.65)

        def obscured(x, y):
            return shelves(x, y) + np.where(y == -1., 3., 0.)
        for laser, photo in ((shelves, obscured), (obscured, shelves)):
            self.assertEqual(foot_width(r, laser, photo, area, beside, area)[-1], 1.)

    def test_lower_return_follows_the_promenade_without_extending_the_upper_wall(self):
        area = s.box(-20, -7, 45, 5)
        r = run(0, 20)
        empty = s.Polygon()

        def slope(x, y):
            return np.where(y < -1.5, 187. + .04*x, 191.)

        raw = np.full(len(r), 187.)
        raw[0] = 190.
        for height, photo in ((slope, shelves), (shelves, slope), (slope, slope)):
            wall = [dict(foot=5., shelf=1.) for _ in r]
            paths = lower_returns(r, wall, raw, height, photo, empty, area, area)
            self.assertTrue(all(p['shelf'] == 1 for p in wall))
            if photo is shelves or height is shelves:
                self.assertEqual(paths, [])
                self.assertFalse(any('lowerBlend' in p for p in wall))
                continue
            [path] = paths
            self.assertEqual(wall[0]['lowerBlend'], 0.)
            self.assertGreater(wall[4]['lowerBlend'], wall[2]['lowerBlend'])
            self.assertNotIn('lowerBlend', wall[-1])
            self.assertLess(path['pts'][0][0], 0.)
            self.assertGreater(path['pts'][-1][0], 0.)
            for x, y, z in path['pts']:
                self.assertAlmostEqual(z, slope(x, y))
                self.assertLess(y+path['w']/2, 0)

        obstacle = s.box(-4., -6., -3., -1.)
        hidden = lambda x, y: slope(x, y) + 3.
        for blocked, paving, photo in ((obstacle, area, slope), (empty, empty, slope), (empty, area, hidden)):
            self.assertIsNone(lower_approach(r, slope, photo, blocked, area, paving))

    def test_inland_extension_needs_paving_and_stops_before_a_second_drop(self):
        r = run(0, 8)
        area = s.box(-1, -8, 10, 8)
        free = s.Polygon()
        h = np.full(len(r), 190.)
        self.assertIsNone(inland_width(r, h+1, shelves, area, free, area))
        self.assertIsNone(inland_width(r, h, shelves, free, free, area))
        def slope(x, y):
            return np.where(y > 5, 188., 191.)
        back = inland_width(r, h, slope, area, s.box(4, 4.5, 10, 8), area)
        self.assertLessEqual(np.max(back[:, 1]), 5)
        self.assertGreater(back[0, 1], 4.9)
        self.assertLess(back[-1, 1], 4.5)

    @patch('terrain_quays.shore_lines')
    @patch('terrain_quays.surface_heights')
    def test_seam_uses_one_wall_and_two_local_cuts(self, sample, lines):
        class Grid:
            @staticmethod
            def tile_of(x, y):
                return int(x//20), int(y//20)

        tiles = {}
        for i in [0, 1]:
            box = [20*i, 0, 20*(i+1), 20]
            tiles[i, 0] = dict(box=box, roads={'pavement': [poly(s.box(*box))]})
        region = s.box(0, 0, 40, 20)
        lines.return_value = {'wall edge': [s.LineString([(8, 10, 191), (32, 10, 191)])], 'wall': [], 'railing': []}
        sample.side_effect = lambda out, paths: [np.where(abs(q[:, 0]-20) < 3, 190., 191.) for q in paths]
        def ground(x, y):
            return shelves(x, y-10)
        fitted = fit_quays(Grid(), tiles, region, ground, ground, None)
        self.assertEqual(len(fitted), 2)
        self.assertEqual(sum(map(len, fitted.values())), 1)
        [a], [b] = (t['corridorWalls'] for t in tiles.values())
        self.assertEqual(a[1:], b[1:])
        left, right = polygons(a[0]['cut']), polygons(b[0]['cut'])
        self.assertEqual(left.bounds[2], 20.)
        self.assertEqual(right.bounds[0], 20.)
        self.assertTrue(left.touches(right))
        self.assertGreater(left.union(right).area, 24*3.45)
        self.assertTrue(left.covers(s.Point(20, 16.25)))
        self.assertFalse(left.covers(s.Point(9, 15)))  # narrowing past the hollow

    def test_posts_on_one_crest_and_a_right_angle(self):
        parts = [s.LineString([(0, 0, 191), (3, 0, 191)]),
                 s.LineString([(3.55, 0, 191), (7, 0, 191), (7, 5, 191)])]
        result = traces(parts)
        self.assertEqual(len(result), 2)
        np.testing.assert_allclose(sorted(r.length for r in result), [5., 7.])

    def test_inland_side_is_independent_of_trace_order(self):
        for coords in [[(0, 0, 191), (12, 0, 191)], [(12, 0, 191), (0, 0, 191)]]:
            [(xy, normal, low, high)] = measured_edges(s.LineString(coords), shelves)
            np.testing.assert_allclose(normal[:, 1], 1.)
            np.testing.assert_allclose(high, 191.)
            np.testing.assert_allclose(low, 187.)

    def test_follow_a_wall_down_to_a_shallow_ramp_but_do_not_invent_one(self):
        line = s.LineString([(0, 0, 191), (12, 0, 191)])
        def slope(x, y):
            return np.where(y < 0, 189.4 + x/10, 191.)
        [(xy, _, low, high)] = measured_edges(line, slope)
        self.assertGreater(xy[-1, 0], 11)
        self.assertLess(high[-1]-low[-1], .6)
        self.assertFalse(list(measured_edges(line, lambda x, y: np.where(y < 0, 190.4, 191.))))

    def test_railing_moves_to_a_parallel_wall_only_with_evidence_on_either_side(self):
        parts = run(0, 12)
        walls = s.STRtree([s.LineString([(0, -.55), (12, -.55)])])
        clear = s.Polygon()
        def observed(x, y):
            return shelves(x, y+.55)
        moved = wall_face(parts, walls, observed, observed, clear)
        np.testing.assert_allclose(moved[6:-6, 1], -.55)
        np.testing.assert_allclose(moved[[0, -1]], parts[[0, -1]])
        np.testing.assert_allclose(moved[:, 2:], parts[:, 2:])
        for ground, photo, obstacle in [
                (observed, shelves, clear), (observed, None, clear),
                (observed, lambda x, y: observed(x, y)+4, clear),
                (lambda x, y: np.full_like(x, 191), observed, clear),
                (observed, observed, s.box(-1, -2, 14, -1.2))]:
            np.testing.assert_equal(wall_face(parts, walls, ground, photo, obstacle), parts)

    def test_mixed_edge_pixels_only_extend_an_established_parallel_face(self):
        flight = run(0, 16)
        walls = s.STRtree([s.LineString([(0, -.55), (16, -.55)])])
        clear = s.Polygon()

        def mixed(x, y):
            return 191 + 4*np.clip(y+.55, -1, 0)

        def observed(x, y):
            return np.where(x < 5, shelves(x, y+.55), mixed(x, y))

        moved = wall_face(flight, walls, observed, observed, clear)
        np.testing.assert_allclose(moved[6:-6, 1], -.55)
        np.testing.assert_equal(wall_face(flight, walls, mixed, mixed, clear), flight)

        # A low reading well beyond the line alone cannot confirm the
        # position of the drop. Both scans must see it at the line.
        def distant(x, y):
            return np.where(x < 5, shelves(x, y+.55), shelves(x, y+1.9))

        for laser, photo in ((distant, observed), (observed, distant)):
            short = wall_face(flight, walls, laser, photo, clear)
            np.testing.assert_allclose(short[15:, 1], 0.)
            self.assertLess(short[6, 1], -.5)

    def test_slope_or_unrelated_railing_is_not_a_crest(self):
        line = s.LineString([(0, 0, 191), (12, 0, 191)])
        for read in [lambda x,y: 191+y, lambda x,y: shelves(x,y)+2,
                     lambda x,y: np.full_like(x, np.nan), lambda x,y: x*0+191]:
            self.assertFalse(list(measured_edges(line, read)))

    def test_join_requires_clearance_and_two_supported_levels(self):
        a, b = run(0, 4), run(6, 10)
        paved, clear = s.box(-1, .2, 11, 5), s.Polygon()
        joined = connect(a, b, shelves, paved, clear)
        self.assertGreater(len(joined), len(a)+len(b))
        self.assertIsNone(connect(a, b, lambda x,y: np.full_like(x, 191), paved, clear))
        self.assertIsNone(connect(a, b, shelves, paved, s.box(4.6, 0, 5.4, 1)))
        self.assertIsNone(connect(a, b, shelves, clear, clear))
        self.assertIsNone(connect(a, run(4.34, 8.34), shelves, paved, s.box(4.1, 0, 4.2, 1)))

    def test_skip_a_break_in_the_railing_only_when_both_surveys_agree(self):
        a, b = run(0, 4), run(8, 12)
        paved, clear = s.box(-1, .2, 13, 5), s.Polygon()
        self.assertIsNone(connect(a, b, shelves, paved, clear))
        self.assertIsNotNone(connect(a, b, shelves, paved, clear, shelves))
        for read in [lambda x,y: np.where((x > 6) & (y < 0), 189., shelves(x,y)),
                     lambda x,y: np.where(y > 0, 190., shelves(x,y)),
                     lambda x,y: np.full_like(x, np.nan)]:
            self.assertIsNone(connect(a, b, shelves, paved, clear, read))

    def test_adjacent_faces_of_one_coping_need_a_verified_continuation(self):
        a, b = run(0, 4), run(4, 8)
        b[:, 1] = .25
        paved, clear = s.box(-1, .2, 9, 5), s.Polygon()
        joined = connect(a, b, shelves, paved, clear, shelves)
        self.assertIsNotNone(joined)
        self.assertTrue((np.diff(joined[:, 0]) > 0).all())
        self.assertIsNone(connect(a, b, shelves, paved, clear))
        self.assertIsNone(connect(a, b, shelves, paved, s.box(3.9, 0, 4.1, 2), shelves))
        opening = paved.difference(s.box(3.97, 0, 4.03, 2))
        self.assertIsNone(connect(a, b, shelves, opening, clear, shelves))
        self.assertIsNone(connect(a, b, shelves, paved, clear, lambda x, y: np.full_like(x, 191.)))
        b[:, 1] = 2.
        self.assertIsNone(connect(a, b, shelves, paved, clear, shelves))

    def test_keep_obstacles_clear_on_either_side(self):
        wall = run(0, 12)
        for y in [-.8, 1., 3.]:
            ok = free_band(wall[:, :2], wall[:, 2:4], s.box(3, y-.1, 5, y+.1))
            self.assertFalse(ok[10])
            self.assertTrue(ok[15])
        current = np.full(len(wall), 191.)
        current[10:20] -= 2.
        fit = transition(wall, current, s.box(0, -4, 4, -1.5))
        self.assertEqual([fit[k]['shelf'] for k in (0, 12, -1)], [0., 1., 0.])
        self.assertAlmostEqual(fit[4]['foot'], 1.25)
        self.assertAlmostEqual(fit[17]['foot'], 2.65)
        current[-1] -= 1.
        self.assertIsNone(transition(wall, current, s.Polygon()))

    def test_no_abrupt_return_at_the_end(self):
        wall = run(0, 10)
        current = np.full(len(wall), 191.)
        current[:4] = [190.45, 189, 189, 189]
        self.assertIsNone(transition(wall, current, s.Polygon()))


class StairReturnTests(unittest.TestCase):
    def setUp(self):
        self.wall = [dict(x=x, y=1.3, back=[x, 4.3], hi=103., lo=100., shelf=weight)
                     for x, weight in [(-6., 0.), (-3., 1.), (-1.5, .5), (-1., 0.)]]
        self.fit = dict(x=0., y=0., dx=1., dy=0., low=100., profile=[[0., 100.], [3., 101.5], [6., 103.]],
                        sideWidths=[0., 3.], edges=[[-1., 1.]]*3, sides=[None, [103.]*3])
        self.tile = dict(box=[-10, -10, 10, 10], corridorWalls=[self.wall], stairFits=[self.fit])

    def join(self):
        join_stair_walls({(0, 0): self.tile}, {(0, 0): [self.wall]}, s.box(*self.tile['box']))

    def test_return_keeps_the_rim_and_yields_the_foot_to_the_treads(self):
        self.join()
        self.assertEqual(self.fit['wallSide'], 1)
        self.assertEqual([p['shelf'] for p in self.wall[1:-1]], [1.]*(len(self.wall)-2))
        self.assertEqual(self.wall[-1]['shelf'], 0.)
        for p, (x, h) in zip(self.wall[-3:], self.fit['profile']):
            self.assertEqual(p['lowerBlend'], 0.)
            self.assertEqual([p['x'], p['y'], p['lo'], p['hi']], [x, 1.3, h, 103.])
            self.assertEqual(p['back'], [x, 4.])

    def test_reverse_a_wall_and_follow_the_other_shoulder(self):
        self.wall.reverse()
        for p in self.wall:
            p['y'] *= -1
            p['back'][1] *= -1
        self.fit.update(sideWidths=[3., 0.], sides=[[103.]*3, None])
        self.join()
        self.assertEqual(self.fit['wallSide'], 0)
        self.assertEqual(self.wall[0]['x'], 6.)
        self.assertEqual(self.wall[0]['y'], -1.3)

    def test_do_not_extend_across_traffic_or_another_flight(self):
        self.tile['drive'] = [dict(pts=[[4., 1.], [4., 5.]], width=2.)]
        self.join()
        self.tile.pop('drive')
        self.tile['stairFits'].append(dict(self.fit))
        self.join()
        self.assertEqual(len(self.wall), 4)
        self.assertNotIn('wallSide', self.fit)

    def test_do_not_join_unsupported_or_diverging_surfaces(self):
        for diff in [dict(sideWidths=[3., 0.]), dict(low=101.), dict(x=2.), dict(y=.5),
                     dict(sides=[None, [102.]*3]), dict(dx=0., dy=1.)]:
            with self.subTest(diff=diff):
                self.tile['stairFits'] = [dict(self.fit, **diff)]
                self.join()
                self.assertEqual(len(self.wall), 4)


class UnderpassTests(unittest.TestCase):
    def setUp(self):
        self.deck = s.box(15, 2, 23, 24)
        self.path = dict(hw='footway', pts=[[4, 12], [36, 12]], id='path')
        self.water = s.box(0, 18, 40, 26)
        self.region = s.box(0, 0, 40, 30)
        self.tile = dict(box=self.region.bounds, walk=[self.path], areas=dict(water=[poly(self.water)]),
                         structures=[dict(level=1, kind='bridge', polys=[poly(self.deck)])])
        self.tiles = {(0, 0): self.tile}

    @staticmethod
    def flat(x, y):
        return np.full_like(x, 187.)

    def test_only_a_ground_path_crossing_within_one_tile(self):
        water = s.STRtree([self.water])
        self.assertEqual(len(list(underpasses(self.tiles, water))), 1)
        for change in [dict(level=1), dict(bridge=True), dict(tunnel=True), dict(hw='steps'),
                       dict(pts=[[4, 12], [18, 12]]), dict(pts=[[4, 12], [36, 12], [4, 12]])]:
            self.tile['walk'] = [dict(self.path, **change)]
            self.assertFalse(list(underpasses(self.tiles, water)))

    def test_both_approaches_must_be_level_and_dry(self):
        line = s.LineString(self.path['pts'])
        for sampler, obstacle in [(self.flat, s.box(16, 11, 20, 13)),
                                  (lambda x,y: np.where(x < 20, 187, 190), self.water),
                                  (lambda x,y: x*0+np.nan, self.water)]:
            self.assertIsNone(level_approaches(line, 11, 19, sampler, obstacle))

    @patch('terrain_quays.surface_heights')
    @patch('terrain_bridge_stairs.deck_contacts')
    def test_open_only_a_pinched_lower_floor(self, contacts, surface):
        def probe(_, paths):
            return [np.where((p[:, 0] > 15) & (p[:, 0] < 23), 193., 187.) for p in paths]
        for deck, read in [(None, probe), (187.2, probe), (193., lambda _, ps: [p[:, 0]*0+187 for p in ps])]:
            contacts.return_value = [[None, None, deck]]
            surface.side_effect = read
            self.assertFalse(fit_underpasses(self.tiles, self.region, self.flat, None))
            self.assertNotIn('quayWalks', self.tile)
        surface.side_effect = probe
        result = fit_underpasses(self.tiles, self.region, self.flat, None)
        self.assertEqual(result[0, 0][0]['height'], 187)
        self.assertEqual(self.tile['quayWalks'][0]['pts'], [[4., 12., 187.], [36., 12., 187.]])


if __name__ == '__main__':
    unittest.main()
