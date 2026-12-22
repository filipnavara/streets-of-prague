import unittest

import numpy as np
import shapely as s
from terrain_stair_grades import preserve_climbs, stair_margin


class StairGrades(unittest.TestCase):
    def setUp(self):
        self.xy = np.column_stack((np.linspace(0, 10, 41), np.zeros(41)))
        self.z = 210 + .4 * self.xy[:, 0]
        self.road = s.box(-1, .95, 11, 3)
        self.grades = np.column_stack((self.z, self.z + 2))

    def test_only_a_new_sustained_error_can_suppress_the_shoulder(self):
        original = self.grades.copy()
        for before in (self.z + 2, self.z + .2, self.z):
            trial = np.column_stack((before, self.z))
            self.assertIsNone(stair_margin(self.xy, self.z, trial, 1.5, []))
        original[15, 0] += .35
        self.assertIsNone(stair_margin(self.xy, self.z, original, 1.5, []))
        single = np.column_stack((self.z, self.z))
        single[13, 1] += 2
        self.assertIsNone(stair_margin(self.xy, self.z, single, 1.5, []))

    def test_all_clearance_discs_stop_before_both_carriageways(self):
        junction = s.box(8.5, -2, 20, 2)
        nearby = [self.road, junction]
        margin = stair_margin(self.xy, self.z, self.grades, 1.5, nearby)
        self.assertIsNotNone(margin)
        for x, y, radius, weight in margin:
            for street in nearby:
                self.assertGreater(street.distance(s.Point(x, y)), radius)
            self.assertTrue(0 < weight <= 1)
        self.assertTrue(any(0 < w < 1 for *_, w in margin))
        self.assertTrue(any(w == 1 for *_, w in margin))
        self.assertIsNone(stair_margin(self.xy, self.z, self.grades, 1.5, [s.box(-1, -3, 11, 3)]))

    def test_cross_tile_climb_fitted_only_once_and_only_on_the_ground(self):
        way = dict(id='u>v>0', hw='steps', width=3, pts=[[0, 0], [10, 0]])
        tiles = {(i, 0): dict(box=[-5 + i*10, -5, 5 + i*10, 5], walk=[way], roadGrades=[[0]])
                 for i in range(2)}
        args = tiles, s.box(-10, -10, 20, 10), s.STRtree([self.road]), lambda x, y: 210 + x*.4
        for record in (dict(level=1), dict(bridge=True), dict(levels=[[0, 0], [5, 1]]), dict(tunnel=True)):
            way.update(record)
            preserve_climbs(*args, lambda xy: self.fail('unexpected survey query'))
            for name in record:
                del way[name]

        def verify(paths):
            self.assertEqual(len(paths), 1)
            np.testing.assert_allclose(paths[0], self.xy)
            return [self.grades]

        preserve_climbs(*args, verify)
        self.assertEqual(len(tiles[0, 0]['pathMargins']), 1)
        self.assertEqual(tiles[0, 0]['pathMargins'], tiles[1, 0]['pathMargins'])

    def test_follow_both_arms_of_a_flat_landing_only_until_they_rejoin_the_grade(self):
        steps = dict(id='u>v>0', u='u', v='v', hw='steps', width=3, pts=[[0, 0], [10, 0]])
        walk = [steps, dict(id='a>v>0', u='a', v='v', hw='path', pts=[[10, -8], [10, 0]]),
                dict(id='v>b>0', u='v', v='b', hw='footway', pts=[[10, 0], [10, 8]]),
                dict(id='v>c>0', u='v', v='c', hw='footway', level=1, pts=[[10, 0], [10, 4]])]
        tile = dict(box=[-1, -9, 15, 9], walk=walk, roadGrades=[[0]])

        def measure(paths):
            if len(paths) == 1:
                return [self.grades]
            self.assertEqual(len(paths), 2)
            return [np.column_stack((214 + y*0 + .2, 214 + np.maximum(.2, 2 - abs(y)*.5)))
                    for _, y in (a.T for a in paths)]

        preserve_climbs({(0, 0): tile}, s.box(-1, -9, 15, 9), s.STRtree([]),
                        lambda x, y: 210 + x*.4, measure)
        runs = tile['pathMargins']
        self.assertEqual(len(runs), 3)
        for r in runs[1:]:
            self.assertEqual(r[0][:2], [10, 0])
            self.assertTrue(3.5 < abs(r[-1][1]) < 5)

    def test_reject_covered_or_unmeasured_landing_and_an_unresolved_conflict(self):
        z = np.full(len(self.xy), 210.)
        for before, after in [(z, z + 2), (z + .4, z + .4), (z, z)]:
            samples = np.column_stack((before, after))
            self.assertIsNone(stair_margin(self.xy, z, samples, 1, [], landing=True))
        samples = np.column_stack((z, np.where(self.xy[:, 0] < 2, z + 1, z)))
        self.assertIsNone(stair_margin(self.xy, z, samples, 1, [s.box(.9, -.1, 2, .1)], landing=True))
        samples[6] = np.nan
        self.assertIsNone(stair_margin(self.xy, z, samples, 1, [], landing=True))
