"""Small, symmetric survey fixtures for stairs between two levels of a quay."""
import copy
import unittest

import numpy as np
import shapely as s

from terrain_quay_stairs import join_quay_sides, join_quay_turns, quay_railings, railing_span


def flight(x, y, dx, dy, low):
    return dict(x=x, y=y, dx=dx, dy=dy, length=5.1, half=.76, count=13, low=low, high=low+2,
                profile=[[0., low], [2.55, low+1], [5.1, low+2]], path='walk',
                approaches=[[.9, low], [.9, low+2]], fades=[[.9, 2.], [.9, 2.]])


def wall(xy, inward):
    return [dict(x=x, y=y, hi=194., lo=190., back=[x+3.45*inward[0], y+3.45*inward[1]],
                 shelf=weight, foot=1.) for (x, y), weight in zip(xy, (1., 1., .5, 0.))]


class QuaySideTests(unittest.TestCase):
    def setUp(self):
        self.fit = dict(flight(0., 0., 1., 0., 190.), wallSide=0, sideWidths=[3., 0.],
                        edges=[[-.76, .76]]*3, sides=[[192.]*3, [190.]*3])
        self.next = [dict(x=x, y=1., lo=190., hi=192., shelf=weight, foot=4., back=[x, -1.])
                     for x, weight in [(8., 0.), (8.5, .5), (9., 1.), (12., 1.)]]
        self.region = s.box(-6, -7, 18, 8)
        self.rails = s.STRtree([s.LineString([(5., .9, 192.), (8., .9, 192.)])])
        self.tile = dict(box=self.region.bounds, corridorWalls=[self.next], stairFits=[self.fit],
                         roads={'sett': [[list(self.region.exterior.coords)]]})
        self.walls = {(0, 0): [self.next]}

    def apply(self, photo=None):
        def surface(x, y):
            return np.where(y < 1, 192., 190.)
        join_quay_sides({(0, 0): self.tile}, self.walls, self.region, surface, photo or surface, self.rails)

    def test_outlet_shares_the_cut_and_both_heights(self):
        self.apply()
        self.assertEqual(self.fit['lowerWall'], 1)
        _, face = self.walls[0, 0]
        self.assertIs(face, self.tile['corridorWalls'][1])
        self.assertEqual([p['hi'] for p in face[:3]], [190., 191., 192.])
        self.assertTrue(all(p['lo'] == 190. for p in face))
        self.assertEqual([p['shelf'] for p in self.next], [1.]*4)
        for key in ('x', 'y', 'back', 'lo', 'hi', 'joined'):
            self.assertEqual(face[-1][key], self.next[0][key])
        self.apply()
        self.assertEqual(len(self.tile['corridorWalls']), 2)

    def test_no_extension_through_another_flight_or_an_unseen_path(self):
        self.apply(lambda x, y: np.full_like(x, 192.))
        self.assertNotIn('lowerWall', self.fit)
        self.tile['walk'] = [dict(hw='steps', id='other', pts=[[6., -.3], [6., 6.]], width=1.5)]
        self.apply()
        self.assertNotIn('lowerWall', self.fit)
        self.assertEqual(self.next[0]['shelf'], 0.)
        self.assertEqual(len(self.tile['corridorWalls']), 1)

    def test_lower_walk_stops_before_a_second_kerb(self):
        self.apply(lambda x, y: np.where((y < 1) | (y > 4.6), 192., 190.))
        _, face = self.walls[0, 0]
        self.assertTrue(all(3.45 < p['foot'] <= 4.6-p['y'] for p in face))

    def test_return_behind_the_face_does_not_narrow_the_lower_path(self):
        self.tile['solid'] = [[list(s.box(1., -2., 4., -.2).exterior.coords)]]
        self.apply()
        _, face = self.walls[0, 0]
        self.assertTrue(all(p['foot'] >= 2.45 for p in face))

    def test_free_foot_needs_both_handrails_a_level_back_wall_and_a_visible_outlet(self):
        # A horizontal first tread projects onto the lower path. The
        # sides of the smoothed height field follow the stair incorrectly.
        self.fit.pop('wallSide')
        self.fit.pop('sideWidths')
        profile = [[0., 190.]]+[[.6+i*.375, 190.+i*1.82/12] for i in range(13)]
        self.fit.update(high=191.82, profile=profile, edges=[[-.62,.62]]*14,
                        sides=[[h for _,h in profile]]*2, half=.62)
        rear = s.LineString([(0., -.95, 192.), (5.1, -.96, 192.)])
        outer = s.LineString([(.6, 1., 192.), (8., 1., 192.)])
        inner = s.LineString([(.6, -1., 190.), (5.1, -1., 192.)])
        original = copy.deepcopy(self.fit)

        def surface(x, y):
            return np.where(y < 1, 192., 190.)

        def build(rails, edges, photo=surface):
            join_quay_sides({(0,0): self.tile}, self.walls, self.region, surface, photo,
                            s.STRtree(rails), s.STRtree(edges))

        build([outer], [rear])
        build([inner, outer], [])
        build([inner, outer], [rear], lambda x,y: np.full_like(x, 192.))
        self.assertEqual(self.fit, original)
        build([inner, outer], [rear])
        _, face = self.walls[0, 0]
        self.assertAlmostEqual(face[0]['x'], .6)
        self.assertEqual(self.fit['high'], 192.)
        self.assertEqual(self.fit['profile'][1], [.6, 190.])
        self.assertEqual(self.fit['lowerWall'], 1)
        self.assertEqual(face[-1]['back'], self.next[0]['back'])

    def test_only_a_measured_landing_or_transverse_return_finishes_the_stair(self):
        self.tile['corridorWalls'].clear()
        self.walls[0, 0].clear()
        self.apply()
        self.assertNotIn('lowerWall', self.fit)
        self.tile['terraces'] = [dict(polys=[[list(s.box(8., .7, 11., 2.).exterior.coords)]])]
        self.apply()
        face, = self.walls[0, 0]
        self.assertEqual(face[-1]['x'], 8.)
        self.assertEqual(face[-1]['shelf'], 0.)
        self.assertNotIn('joined', face[-1])


class QuayTurnTests(unittest.TestCase):
    def setUp(self):
        self.lo, self.hi = flight(-6., 0., 1., 0., 190.), flight(0., -.9, 0., -1., 192.)
        self.a = wall([(x, 1.3) for x in (-11., -10., -9., -8.)], (0., 1.))
        self.b = wall([(-1.3, y) for y in (-11., -10., -9., -8.)], (1., 0.))[::-1]
        self.tile = dict(box=[-15., -15., 15., 15.], stairFits=[self.hi, self.lo],
                         corridorWalls=[self.a, self.b], walk=[])
        self.walls = {(0, 0): [self.a, self.b]}
        self.rails = [s.LineString(pts) for pts in [
            [(-11., 1.3, 194.), (.85, 1.3, 194.)],
            [(-6., -1.3, 190.), (-1., -1.3, 192.)],
            [(1.3, 1., 194.), (1.3, -6., 194.)],
            [(-1.3, -1., 192.), (-1.3, -6., 194.)]]]

    @staticmethod
    def heights(x, y):
        return np.where((y >= 1.3) | (x >= 1.3) | ((y < -5.99) & (x > -1.3)), 194., 190.)

    def apply(self, *, ground=None, photo=None):
        join_quay_turns({(0, 0): self.tile}, self.walls, s.box(*self.tile['box']),
                        ground or self.heights, photo or self.heights, s.STRtree(self.rails))

    def test_shared_landing_and_both_wall_ends(self):
        self.apply()
        for i, f in enumerate([self.lo, self.hi]):
            self.assertEqual(f['turn']['end'], 1-i)
            self.assertEqual(f['turn']['side'], 1)
            self.assertAlmostEqual(f['half'], .88)
            self.assertEqual(f['sides'], [[190.]*3, [194.]*3])
            self.assertAlmostEqual(f['length']+f['approaches'][1-i][0], 6.)
            self.assertAlmostEqual(f['profile'][-1][0], f['length'])
            self.assertEqual(f['profile'][-1][1], f['high'])
        self.assertAlmostEqual(self.hi['y'], -1.34)
        for run, tip in [(self.a, -1), (self.b, 0)]:
            self.assertTrue(run[tip]['joined'])
            self.assertTrue(run[0]['cut'])
            self.assertEqual(run[tip]['shelf'], 0.)
            self.assertEqual(run[tip-1 if tip else 1]['shelf'], 1.)
        previous = copy.deepcopy(self.tile)
        self.apply()
        self.assertEqual(self.tile, previous)

    def test_mirrored_bend_preserves_both_levels(self):
        self.hi.update(y=.9, dy=1.)
        for w in self.tile['corridorWalls']:
            for p in w:
                p['y'] *= -1
                p['back'][1] *= -1
        self.rails = [s.LineString([(x, -y, z) for x, y, z in g.coords]) for g in self.rails]
        def mirror(x, y):
            return self.heights(x, -y)
        self.apply(ground=mirror, photo=mirror)
        self.assertEqual(self.hi['turn']['side'], 0)
        self.assertEqual(self.lo['sides'][0], [194.]*3)
        self.assertAlmostEqual(self.hi['y'], 1.34)

    def test_clipped_tile_cut_keeps_full_length_record(self):
        original = self.a
        self.a = [dict(original[0], cut=[[[(-10., 1.3), (-8., 1.3), (-8., 4.75), (-10., 4.75)]]]),
                  *original[1:]]
        self.tile['corridorWalls'][0] = self.a
        self.apply()
        self.assertIn('cut', self.a[0])
        self.assertNotIn('cut', original[0])
        self.assertEqual(self.a[-1], original[-1])
        self.assertTrue(original[-1]['joined'])

    def test_no_partial_edits_if_one_side_is_unconfirmed(self):
        for case in ('no rail', 'not stairs', 'wrong grade', 'ambiguous', 'narrow', 'road',
                     'different landing', 'across tile', 'water', 'buried', 'flat'):
            with self.subTest(case=case):
                self.setUp()
                if case == 'no rail':
                    self.rails.pop()
                if case == 'not stairs':
                    self.rails[1] = s.LineString([(-6., -1.3, 191.), (-1., -1.3, 191.)])
                if case == 'wrong grade':
                    self.b[0]['hi'] += .6
                if case == 'ambiguous':
                    self.tile['corridorWalls'].append(copy.deepcopy(self.a))
                if case == 'narrow':
                    self.hi['count'] = 35
                if case == 'road':
                    self.tile['drive'] = [dict(pts=[[-4., -1.], [-4., 1.]], width=2.)]
                if case == 'different landing':
                    self.hi['y'] = -1.4
                if case == 'across tile':
                    self.tile['box'][0] = -9.
                if case == 'water':
                    self.tile['areas'] = dict(water=[[[[-4., 1.], [-4., 2.], [-5., 2.], [-5., 1.]]]])
                original = copy.deepcopy(self.tile)
                def roof(x, y):
                    return np.full_like(x, 197.)
                self.apply(photo=roof if case == 'buried' else None, ground=roof if case == 'flat' else None)
                self.assertEqual(self.tile, original)

    def test_duplicate_short_sections_cannot_prove_a_station(self):
        rail = s.LineString([(-6., 1.3, 194.), (-4., 1.3, 194.)])
        self.assertIsNone(railing_span(self.lo, 1, [rail]*4))

    def test_rails_follow_the_bend_and_respect_existing_fences(self):
        self.apply()
        barrier = dict(pts=[[-11., 1.3], [-9., 1.3]], kind='railing')
        self.tile['fences'] = [barrier]
        quay_railings({(0, 0): self.tile}, self.walls, s.STRtree(self.rails))
        rails = self.tile['fences'][1:]
        self.assertGreaterEqual(len(rails), 5)
        for r in rails:
            self.assertTrue(r['quay'])
            self.assertGreater(s.LineString(r['pts']).distance(s.LineString(barrier['pts'])), .47)
        c, d, a, b = rails[-4:]
        self.assertEqual(a['pts'][-1], c['pts'][0])
        self.assertEqual(b['pts'][-1], d['pts'][0])


if __name__ == '__main__':
    unittest.main()
