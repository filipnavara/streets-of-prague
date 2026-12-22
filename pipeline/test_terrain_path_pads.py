"""Pedestrian abutments must be supported by survey and gameplay evidence."""
import unittest

import numpy as np
import shapely as s

from terrain_path_pads import bank_profile, fit_pads


def flat(x, y):
    return np.full_like(x, 102., dtype=float)


def surface(queries):
    return [[[None, 106 if i == 0 else 102, 106 if i < 5 else 102]
             for i in range(len(points))] for level, points in queries]


class PathPadTests(unittest.TestCase):
    def setUp(self):
        self.tile = dict(
            box=[0, 0, 100, 100],
            terraces=[dict(label=3, h=106, polys=[[[[22, 28], [32, 28], [32, 32], [22, 32]]]])],
            structures=[dict(kind='bridge', level=1, polys=[[[[30, 28], [44, 28], [44, 32], [30, 32]]]])],
            pathBridges=[dict(level=1, hw='footway', pts=[[30, 30], [44, 30]], ends=[0])],
            walk=[dict(hw='footway', pts=[[30, 40], [30, 30]])])

    def fit(self, photo=flat, sample=surface):
        return fit_pads({(0, 0): self.tile}, s.box(*self.tile['box']), flat, photo, sample)

    def test_skew_landing(self):
        self.assertEqual(len(self.fit()), 1)
        self.assertEqual(self.tile['terraces'][0]['pathGrade'], [30, 30, 1, 0, 102, 8])
        self.assertEqual(self.tile['quayWalks'][0]['pts'][-1], [30, 40, 102])
        self.assertEqual(self.tile['structures'][0]['ramps'][0]['pts'][-1], [44, 30, 102])
        self.assertFalse(self.fit())

    def test_missing_survey_or_disagreement(self):
        self.assertFalse(self.fit(photo=lambda x, y: flat(x, y)*np.nan))
        self.assertFalse(self.fit(photo=lambda x, y: flat(x, y)-2))

    def test_protect_road_and_shared_pad(self):
        self.tile['drive'] = [dict(pts=[[23, 24], [23, 36]], width=5)]
        self.assertFalse(self.fit())
        del self.tile['drive']
        self.tile['terraces'][0]['polys'] *= 2
        self.assertFalse(self.fit())

    def test_keep_existing_gradual_or_disconnected_surface(self):
        for row, field, value in [(1, 1, 106), (-1, 2, 107), (0, 1, None)]:
            data = surface([(1, range(13))])
            data[0][row][field] = value
            self.assertFalse(self.fit(sample=lambda queries: data))
        self.assertFalse(self.fit(sample=lambda queries: [[[0, 106, 102], [0, 102, 102]] +
                                                         [[0, 102, 102]] * 11]))

    def test_stair_toe_uses_deck_above_water(self):
        line = s.LineString([[0, 0], [10, 0]])
        def shore(x, y):
            return np.where(x < 9, 97., 104.)
        def seen(x, y):
            return 102 + 2*np.maximum(0, x-1.6)/8.4
        _, grade = bank_profile(line, True, 102., shore, seen)
        self.assertEqual(list(grade[:2]), [102, 102])
        self.assertEqual(grade[-1], 104)
        self.assertIsNone(bank_profile(line, True, 102., shore, shore))

    def test_split_requires_unique_connected_footbridge(self):
        def high_end(queries):
            data = surface(queries)
            data[0][1][1] = 106
            return data
        other = dict(pts=[[48, 30, 102], [44, 30, 106]], w=3)
        self.tile['structures'].append(dict(kind='bridge', level=2, ramps=[other]))
        self.assertFalse(self.fit(sample=high_end))
        self.tile['pathBridges'].append(dict(pts=[[44, 30], [48, 30]], level=2, hw='footway', ends=[]))
        self.assertTrue(self.fit(sample=high_end))
        self.assertEqual(other['pts'], [[48, 30, 102], [44, 30, 102]])

    def test_trim_only_fade_across_path(self):
        flight = dict(x=35, y=35, dx=1, dy=0, length=5, fades=[[1, 7], [1, 7]])
        self.tile['stairFits'] = [flight]
        self.assertTrue(self.fit())
        self.assertEqual(flight['fades'], [[1, 3.7], [1, 7]])
