import copy
import json
import unittest

import numpy as np
import shapely as s
from terrain_edges import polygons, rings
from terrain_tram_passages import link_single_bore, open_ends, paired_routes, request_cuttings


def ground(x, y):
    grade = 190 + .05 * np.maximum(0, x-100)
    return np.where((x > 98) & (abs(y-50) > 5), 195., grade)


def photo(x, y):
    return np.where((x > 98) & (abs(y-50) >= 4.25), 195., ground(x, y))


def floor(m, tiles, level, x, y):
    return 190 + 0*x


class TramPassageTests(unittest.TestCase):
    def setUp(self):
        self.bore = s.box(50, 46, 100, 54)
        self.slab = dict(level=-2, kind='tunnel', polys=rings(self.bore))
        # One timetable simplifies a straight at the exposed end. The
        # other travels in reverse. Both continue through another tile.
        self.services = [dict(pts=[[5, 48.56], [75, 48.56], [190, 48.56]]),
                         dict(pts=[[200, 51.5], [100, 51.5], [50, 51.5], [5, 51.5]])]
        self.tile = dict(box=[0, 0, 106, 100], structures=[self.slab], rails=[],
                         walk=[dict(level=-2, pts=[[50, 50], [100, 50]])])
        self.neighbour = dict(box=[106, 0, 212, 100], rails=[],
                              magistrala=[[0, 5, 107, 58, 19500, 0, 150, 58, 19500, 0]])
        self.tiles = {(0, 0): self.tile, (1, 0): self.neighbour}
        for y in [48.5, 51.5]:
            self.tile['rails'].extend([dict(kind='tram', pts=[[5, y], [50, y]]),
                                       dict(kind='tram', pts=[[106, y], [100, y]])])
            self.neighbour['rails'].append(dict(kind='tram', pts=[[106, y], [206, y]]))

    def apply(self, sampler=floor):
        link_single_bore(None, self.tiles, ground, photo, sampler, lambda: self.services)

    def test_two_services_and_one_bore_reconnect_without_closing_the_upper_road(self):
        self.apply()
        self.assertEqual(len(self.tile['deckRails']), 2)
        mask = polygons(self.slab['polys'])
        for rail in self.tile['deckRails']:
            self.assertEqual(rail['level'], -2)
            self.assertTrue(mask.covers(s.LineString(rail['pts'])))
            for p in (rail['pts'][0], rail['pts'][-1]):
                self.assertEqual(sum(tuple(p) in (tuple(r['pts'][0]), tuple(r['pts'][-1]))
                                     for r in self.tile['rails']), 2)
        self.assertTrue(mask.covers(s.LineString(self.tile['walk'][0]['pts'])))
        self.assertEqual(len(self.tile['tunnelCaps']), 2)
        self.assertTrue(all(np.allclose(c['floor'], 190.)
                            for c in self.tile['tunnelCaps']))
        self.assertTrue(all(p[0] == -2 for p in self.tile['magistrala']))
        self.assertTrue(all(abs(p[4] - 19000) < .1 for p in self.tile['magistrala']))
        self.assertEqual(len(self.neighbour['corridorWalls']), 2)
        for t in (self.tile, self.neighbour):
            for wall in t['corridorWalls']:
                self.assertTrue(s.box(*t['box']).covers(polygons(wall[0]['cut'])))
        self.assertEqual(self.neighbour['tunnelLandings'][0], self.tile['tunnelLandings'][1])
        self.assertEqual(self.neighbour['magistrala'][0][16], [3.75, None])
        previous = json.dumps(self.tile, allow_nan=False)
        self.apply()
        self.assertEqual(json.dumps(self.tile), previous)

    def test_survey_reaches_beyond_the_short_approach(self):
        boxes = []

        class Requests:
            def rectangle(self, bounds, margin):
                boxes.append(s.box(*bounds).buffer(margin))

        request_cuttings(self.tiles, Requests())
        self.assertTrue(any(b.covers(s.Point(160, 56)) for b in boxes))

    def test_no_guess_when_segment_is_a_switch_or_clip(self):
        self.tile['rails'].append(dict(kind='tram', pts=[[100, 51.5], [92, 48.5]]))
        ends = open_ends(self.tile, self.bore)
        self.assertNotIn((100, 51.5), ends)
        self.assertNotIn((106, 51.5), ends)
        self.apply()
        self.assertNotIn('deckRails', self.tile)

    def test_conflicting_services_do_not_choose_a_branch(self):
        self.services.append(dict(pts=[[50, 48.5], [75, 51.5], [100, 48.5]]))
        tips = list(open_ends(self.tile, self.bore))
        self.assertIsNone(paired_routes(tips, self.services, self.bore))

    def test_incomplete_or_unrelated_evidence_leaves_original_geometry(self):
        for case in ('one_route', 'road', 'unrelated', 'level_gap', 'no_floor', 'clipped'):
            with self.subTest(case=case):
                self.setUp()
                if case == 'one_route':
                    self.services.pop()
                if case == 'road':
                    self.tile['drive'] = [dict(level=-2)]
                if case == 'unrelated':
                    self.tile['walk'][0]['pts'].append([101, 65])
                if case == 'clipped':
                    self.slab['polys'] = rings(s.box(50, 46, 106, 54))
                prior = copy.deepcopy(self.tiles)
                z = {'level_gap': 188., 'no_floor': np.nan}.get(case, 190.)
                self.apply(lambda m, tiles, level, x, y: z + 0*x)
                self.assertEqual(self.tiles, prior)
