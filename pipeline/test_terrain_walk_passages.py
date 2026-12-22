import copy
import unittest
from unittest.mock import patch

import numpy as np
import shapely as s
from terrain_edges import polygons, rings
from terrain_walk_passages import buried, opening, passages, walkway


class Map:
    def tile_of(self, x, y):
        return 0, 0


class MeasuredPassages(unittest.TestCase):
    def setUp(self):
        self.axis = s.LineString([[-30, 0], [30, 0]])
        self.region = s.box(-40, -40, 40, 40)
        self.span = (self.axis, 25, 35)
        self.queries = [('a>b', 1, *self.span)]
        self.ground = lambda x, y: np.where(abs(x) < 14, 215., 207.)
        self.lines = {
            'boundary': [s.LineString([[-15, 2, 207.1], [15, 2, 207.1]]),
                         s.LineString([[-16, -8, 205.5], [14, -8, 205.5]])],
            'kerb': [s.LineString([[-15, -1, 207.], [15, -1, 207.]])],
            'elevated': [s.LineString([[-15, 2, 212.], [-16, -8, 212.]]),
                         s.LineString([[14, -8, 212.], [15, 2, 212.]])],
        }
        road = rings(s.box(-5, -20, 5, 20))
        self.tiles = {(0, 0): dict(box=self.region.bounds, structures=[
            dict(kind='bridge', level=1, polys=road, deckSurface=dict(road=road, pavement=[]))])}

    def test_require_the_low_pavement_and_both_lips_regardless_of_digitising_order(self):
        for key in self.lines:
            lines = copy.deepcopy(self.lines)
            lines[key].pop()
            self.assertIsNone(opening(*self.span, lines, 207.))
        ends, lips = opening(*self.span, self.lines, 207.)
        reverse = {key: [s.reverse(line) for line in values[::-1]] for key, values in self.lines.items()}
        other, z = opening(s.reverse(self.axis), 25, 35, reverse, 207.)
        np.testing.assert_allclose(other, ends[::-1])
        np.testing.assert_allclose(z, lips[::-1])
        self.assertIsNone(opening(*self.span, self.lines, 209.))

    def test_no_cut_on_a_hillside_or_across_a_road(self):
        self.assertIsNone(buried(*self.span, lambda x, y: 207. + x/8))
        obs = buried(*self.span, self.ground)
        ends, _ = opening(*self.span, self.lines, obs[-1])
        self.assertIsNone(walkway(self.axis, obs, obs[2], ends, s.box(0, .8, 2, 3)))
        self.assertIsNone(walkway(self.axis, obs, obs[2] * 0 + 207., ends, s.Polygon()))
        bad = obs[2].copy()
        bad[:30] = 211.
        self.assertIsNone(walkway(self.axis, obs, bad, ends, s.Polygon()))

    def fit(self, z=215.):
        with patch('terrain_walk_passages.deck_contacts', return_value=[[207., 207., z]]*3), \
             patch('terrain_walk_passages.surface_heights',
                   side_effect=lambda out, paths: [self.ground(*xy.T) for xy in paths]):
            return passages(Map(), self.tiles, self.region, self.ground, None, self.queries,
                            survey=self.lines)

    def test_raise_only_the_fill_and_connect_the_underpass_on_both_sides(self):
        tile = self.tiles[0, 0]
        slab = tile['structures'][0]
        road = polygons(slab['polys'])
        self.assertFalse(self.fit(207.))
        self.assertNotIn('ramps', slab)
        self.assertTrue(self.fit())
        self.assertEqual(len(tile['quayWalks']), 1)
        path = tile['quayWalks'][0]['pts']
        self.assertEqual(path[0][2], 207.)
        self.assertEqual(path[-1][2], 207.)
        self.assertGreater(path[-1][0]-path[0][0], 36.)
        new = polygons(slab['polys'])
        self.assertTrue(road.difference(new).is_empty)
        grass = polygons(slab['deckSurface']['grass'])
        sample = polygons(slab['ramps'][0]['footprint'])
        self.assertLess(grass.symmetric_difference(new.difference(road)).area, .0001)
        self.assertLess(sample.intersection(road).area, .0001)
        self.assertLess(grass.buffer(.04).difference(road).difference(sample).area, .0001)
        self.assertLess(sample.difference(new.buffer(.15)).area, .0001)
        self.assertFalse(self.fit())

    def test_incomplete_or_occupied_frames_leave_both_levels_untouched(self):
        for change in (dict(box=[-12, -40, 40, 40]), dict(solid=rings(s.box(-2, -1, 2, 1))),
                       dict(areas={'water': rings(s.box(-2, -1, 2, 1))})):
            original = copy.deepcopy(self.tiles)
            self.tiles[0, 0].update(change)
            before = copy.deepcopy(self.tiles)
            self.assertFalse(self.fit())
            self.assertEqual(self.tiles, before)
            self.tiles = original

    def test_fill_requires_real_lips_and_observed_soil_on_the_same_side(self):
        tile = self.tiles[0, 0]
        # A long surveyed edge crosses the high bank on both sides,
        # but the scan sees a lower watercourse on the far side.
        self.lines['elevated'] = [
            s.LineString([[-14., 12., 212.], [-17., -18., 212.]]),
            s.LineString([[13., -18., 212.], [16., 12., 212.]])]
        self.ground = lambda x, y: np.where((abs(x) < 14) & (y >= -8),
                                           215 - .3 * np.maximum(0, abs(x) - 5), 207.)
        self.assertTrue(self.fit())
        wall, = tile['corridorWalls']
        self.assertTrue(all(q['section'] and q['back'][1] > 11 for q in wall))
        bank = polygons(tile['areas']['ipr_lawn'])
        floor = polygons(tile['quayWalks'][0]['footprint'])
        self.assertTrue(bank.contains(s.Point(9, 6)))
        self.assertTrue(floor.contains(s.Point(9, 0)))
        self.assertFalse(floor.intersects(bank))

    def test_side_opening_requires_low_sills_and_high_returns_at_both_ends(self):
        self.ground = lambda x, y: np.where(abs(x) < 5, 209., 207.)
        self.lines = {'boundary': [], 'elevated': [], 'kerb': [
            s.LineString([[-5., 2.2, 207.], [5., 2.2, 207.1]]),
            *[s.LineString([[x,-2.,207.], [x,2.2,207.], [x,5.,214.]]) for x in (-5.,5.)]]}
        tile = self.tiles[0,0]
        tracks = [[-1.,-9.], [-1.,5.]]
        tile['rails'] = [dict(kind='rail', pts=tracks)]
        base = copy.deepcopy(tile)
        self.assertFalse(self.fit())
        tile['bridgeTracks'] = [dict(level=2, pts=tracks)]
        self.assertFalse(self.fit())
        tile['bridgeTracks'][0]['level'] = 1
        rail = dict(kind='rail', pts=[[-10.,-.6],[10.,-.6]])
        tile['rails'].append(rail)
        self.assertFalse(self.fit())
        tile['rails'].remove(rail)
        last = self.lines['kerb'].pop()
        self.assertFalse(self.fit())
        self.lines['kerb'].append(last)
        self.assertFalse(self.fit(209.))
        self.assertTrue(self.fit())
        wall, = tile['corridorWalls']
        self.assertEqual(wall[0]['x'], -5.)
        self.assertEqual(wall[-1]['back'], [5.,5.])
        self.assertTrue(tile['quayWalks'][0]['walk'])
        self.assertLess(polygons(tile['quayWalks'][0]['footprint']).bounds[3], 3.2)
        seat, = tile['structures'][0]['bearingSeats']
        self.assertTrue(all(z == 214. for _, _, z in seat))
        # The seat fills the gap from below, leaving both railway grades
        # and the shape of the elevated slab untouched.
        self.assertEqual(tile['structures'], [dict(base['structures'][0], bearingSeats=[seat])])
        self.assertEqual(tile['rails'], base['rails'])
        self.assertFalse(self.fit())

    def test_the_survey_and_lower_strip_must_agree_for_a_bank_and_guardrail(self):
        def scan(x,y):
            return np.where(y < -3.8, 205., np.where(abs(x)<14,215.,207.))
        self.ground = scan
        self.lines['railing'] = [s.LineString([[-30.,-2.5,208.2], [30.,-2.5,208.2]])]
        tile = self.tiles[0,0]
        tile['fences'] = [dict(kind='railing', pts=[[x,-2.5], [x/5,-2.5]]) for x in (-25.,25.)]
        orig = copy.deepcopy(tile)
        self.assertTrue(self.fit())
        self.assertEqual(len(tile['corridorWalls']), 1)
        self.assertEqual(len(tile['fences']), 3)
        self.assertIn('no_trees',tile['areas'])
        self.assertTrue(all(f.get('quay') for f in tile['fences']))
        self.tiles[0,0] = orig
        self.ground = lambda x,y: np.where(abs(x)<14, 215.,207.)
        self.assertTrue(self.fit())
        self.assertNotIn('corridorWalls', orig)
        self.assertEqual(len(orig['fences']), 2)
