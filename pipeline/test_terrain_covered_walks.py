"""A ground walk under a road must stay on the lower floor across tile seams."""

import unittest
from unittest.mock import patch

import numpy as np
import shapely as s
from terrain_covered_walks import correction, crossings, fit_walks, observations, write_floor
from terrain_edges import rings


def flat(x, y):
    return x * 0. + 182.


def mesh(x, y):
    return np.where((x > -12) & (x < 12), 187., 182.)


class Map:
    def tile_of(self, x, y):
        return int(x >= 0), 0


class CoveredWalkTests(unittest.TestCase):
    def setUp(self):
        self.area = s.box(-32, -14, 32, 14)
        self.walk = {k: dict(id=k, u=k, v=k+1, hw='footway', pts=[[x, 0], [x+25, 0]])
                     for k, x in enumerate([-25, 0])}
        self.tiles = {}
        for i, x in enumerate([-32, 0]):
            box = s.box(x, -14, x+32, 14)
            deck = s.box(-12, -14, 12, 14).intersection(box)
            self.tiles[i, 0] = dict(box=box.bounds, walk=[self.walk[i]], drive=[],
                structures=[dict(kind='bridge', level=1, polys=rings(deck))])
        self.axis = s.LineString([[-25, 0], [25, 0]])

    def test_only_join_degree_two_ground_paths(self):
        def offers():
            return list(crossings(self.tiles, self.walk))
        _, level, line, a, b = offers()[0]
        self.assertEqual((level, line.length, a, b), (1, 50., 13., 37.))
        for flag in ['level', 'bridge', 'tunnel', 'levels']:
            self.walk[0][flag] = 1
            self.assertFalse(offers())
            del self.walk[0][flag]
        self.walk[2] = dict(id=2, u=1, v=3, hw='path', pts=[[0, 0], [0, 4]])
        self.assertFalse(offers())

    def test_both_exits_require_independent_agreement(self):
        for photo in [lambda x,y: 187.-x*0, lambda x,y: np.where(x < 0, np.nan, 182.)]:
            self.assertIsNone(observations(self.axis, 13, 37, flat, photo))
        for scan in [lambda x,y: x*.05+182., lambda x,y: y+182., lambda x,y: x*np.nan]:
            self.assertIsNone(observations(self.axis, 13, 37, scan, mesh))

    def test_do_not_move_a_working_floor_or_cut_through_an_obstruction(self):
        obs = observations(self.axis, 13, 37, flat, mesh)
        for z in [np.full(len(obs[0]), v) for v in [182., 183., 187.]]:
            self.assertIsNone(correction(obs, z, s.Polygon()))
        old = mesh(*obs[0].T)
        self.assertIsNone(correction(obs, old, s.box(-2, 1, 2, 8)))
        self.assertTrue(correction(obs, old, s.Polygon()))

    def test_share_one_profile_and_do_not_change_the_deck(self):
        def surfaces(root, paths):
            return [mesh(*q.T) for q in paths]
        def probe(z):
            with patch('terrain_covered_walks.deck_contacts', return_value=[[187., 187., z]]*3), \
                 patch('terrain_covered_walks.surface_heights', side_effect=surfaces):
                return fit_walks(Map(), self.tiles, self.area, flat, mesh, None)
        self.assertFalse(probe(184.))
        self.assertEqual(set(probe(187.)), set(self.tiles))
        a, b = self.tiles.values()
        self.assertEqual(a['quayWalks'], b['quayWalks'])
        self.assertTrue(all(p[2] == 182. for p in a['quayWalks'][0]['pts']))
        self.assertNotIn('ramps', a['structures'][0])
        self.assertFalse(probe(187.))

    def test_endpoint_limiter_only_applies_to_adjacent_survey_profiles(self):
        road = [0, 4., 1, 5, 18700, 0, 1, 15, 18700, 0]
        profiles = [road, [1, *road[1:]], [0, 4., 1, 12, *road[4:]], [*road, 100, 100]]
        tile = dict(magistrala=profiles)
        write_floor(tile, dict(w=3.), self.axis)
        self.assertEqual([len(x) for x in profiles], [13, 10, 10, 12])
