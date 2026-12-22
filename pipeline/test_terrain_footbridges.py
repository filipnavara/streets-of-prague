import unittest

import numpy as np
import shapely as s
from terrain_edges import polygons, rings
from terrain_footbridges import bank_grade, candidates, clear_hedges, fit_spans, protect_floor


class Footbridges(unittest.TestCase):
    def setUp(self):
        self.region = s.box(-20, -20, 20, 20)
        self.foot = s.box(-5, -1.5, 5, 1.5)
        self.road = s.box(-5, 1.7, 5, 10)
        self.slab = dict(level=1, kind='bridge', polys=rings(self.road.union(self.foot)),
                         deckSurface=dict(road=rings(self.road)))
        self.path = dict(level=1, id=1, hw='footway', pts=[[-5.,0.], [5.,0.]], ends=[0,1])
        self.tile = dict(
            box=self.region.bounds, structures=[self.slab], pathBridges=[self.path],
            drive=[dict(level=1, pts=[[-5.,5.], [5.,5.]])],
            walk=[dict(hw='footway', pts=[[x, 0.], [2*x, .3]]) for x in (-5., 5.)]+[self.path])
        self.tiles = {(2,3): self.tile}

    def query(self, rows):
        def read(points):
            floor = self.bank(*np.asarray(points).T)
            return [[200., 201.1, h, h] for h in floor]
        return [read(row[1]) for row in rows]

    @staticmethod
    def bank(x, y):
        return 200. + np.clip(x, -5, 5)*.05

    def test_isolated_piece_ties_to_both_walks_in_either_direction(self):
        for direction in (1, -1):
            self.slab.pop('ramps', None)
            self.path['pts'].sort(reverse=direction<0)
            rows = fit_spans(self.tiles, self.region, self.bank, self.bank, self.query)
            self.assertEqual(len(rows), 1)
            np.testing.assert_allclose(rows[0]['z'], [200.-.25*direction, 200.+.25*direction])
            ramp, = self.slab['ramps']
            self.assertTrue(ramp['detached'])
            mask = polygons(ramp['footprint'])
            self.assertTrue(mask.covers(self.foot))
            self.assertTrue(mask.disjoint(self.road))
            self.assertTrue(mask.covers(s.Point(-5.6, 0)))
            self.assertFalse(list(candidates(self.tiles, self.region)))

    def test_both_approaches_and_clearance_from_other_surfaces_are_required(self):
        def eligible():
            return bool(list(candidates(self.tiles, self.region)))
        self.assertTrue(eligible())
        self.tile['walk'][0]['hw'] = 'steps'
        self.assertFalse(eligible())
        self.tile['walk'][0]['hw'] = 'path'
        self.tile['deckRails'] = [dict(level=1, pts=[[2, 1.4], [4, 1.4]])]
        self.assertFalse(eligible())
        del self.tile['deckRails']
        self.slab['polys'] = rings(self.road.union(self.foot).convex_hull)
        self.assertFalse(eligible())
        self.slab['polys'] = rings(self.foot)
        self.tile['box'] = [-6, -6, 6, 6]
        self.assertFalse(eligible())

    def test_survey_rejections_and_unchanged_joins(self):
        _, _, _, _, ds, xy, split = next(candidates(self.tiles, self.region))
        samples = np.array(self.query([(1,xy)])[0])
        def solve(laser=self.bank, photo=self.bank):
            return bank_grade(ds, xy, split, samples, laser, photo)
        self.assertIsNone(solve(lambda x,y: self.bank(x,y)+.5))
        self.assertIsNone(solve(photo=lambda x,y: x*0+201.1))
        self.assertIsNone(solve(lambda x,y: self.bank(x,y)-3*(abs(x)<5),lambda x,y: x*np.nan))
        samples[0,1] = np.nan
        self.assertIsNone(solve())
        samples[:,1] = self.bank(*xy.T)
        self.assertIsNone(solve())
        samples[:,1] = 201.1
        samples[-8:,2] += 1
        self.assertIsNone(solve())

    def test_only_a_supported_floor_below_the_deck_is_restored(self):
        x = np.arange(-5., 5.1, .5)
        xy = np.column_stack((x, x*0))
        deck = x*0+200.
        old = x*0+199.5
        raised = x*0+201.
        query = np.column_stack((deck, deck, raised, old))
        def run(z):
            return protect_floor(self.tile, xy, deck, query, lambda x, y: x*0+z)
        np.testing.assert_array_equal(run(199.), raised)
        self.tile['roads'] = dict(road=rings(s.box(-1., -2., 1., 2.)))
        np.testing.assert_array_equal(run(199.5), raised)
        self.assertNotIn('pathMargins', self.tile)
        self.tile['roads'] = dict(road=rings(self.road))
        np.testing.assert_array_equal(run(199.5), old)
        self.assertLess(max(v[2] for v in self.tile['pathMargins'][0]), 1.7)

    def test_hedge_opening_checks_the_actual_floor_and_deck(self):
        axis = s.LineString(self.path['pts'])
        hedge = dict(kind='hedge', h=1., pts=[[0.,-5.],[0.,5.]])
        keep = [dict(hedge, kind='fence'), dict(hedge, level=1),
                dict(hedge, pts=[[-5., .3], [5., .3]])]
        self.tile['fences'] = [*keep, hedge]
        def run(z):
            clear_hedges(self.tile, axis, [0.,10.], np.array([202., 202.]), np.array([z,z]))
        run(200.)
        self.assertEqual(self.tile['fences'], [*keep, hedge])
        run(201.25)
        self.assertEqual(self.tile['fences'][:3], keep)
        pieces = self.tile['fences'][3:]
        self.assertEqual(len(pieces), 2)
        for line in pieces:
            self.assertGreater(s.LineString(line['pts']).distance(axis), 1.5)
