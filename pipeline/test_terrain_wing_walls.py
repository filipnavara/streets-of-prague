import unittest

import numpy as np
import shapely as s
from terrain_wing_walls import abutment, backfill, bearing_seats, raise_fill, replace_wing_traces, settle_bank, wing


def edge(*points):
    return s.LineString(points)


class WingWalls(unittest.TestCase):
    def setUp(self):
        self.corner = np.array([4., 1.8, 201.])
        self.crest = np.array([4.3, 5., 207.])
        self.along = np.array([1., 0.])
        self.survey = dict(kerb=[
            edge(self.corner, (5, 2, 201.6)),
            edge((11., 3., 201.3), (5, 2, 201.6)),
            edge(self.crest, (7., 4.9, 204.4), (11., 3.8, 201.5)),
        ])
        self.frame = (np.array([[-4., 1.8, 201.], self.corner]),
                      np.array([[-4., -2., 201.], [4., -2., 201.]]),
                      np.array([[-4., 5., 207.], self.crest]))
        self.region = s.box(-25, -25, 25, 25)

    def test_bearing_stays_on_the_wall_under_a_skew_slab(self):
        wall, _ = abutment(self.frame, self.survey, self.region, s.Polygon())
        slab = s.Polygon([(-3, -5), (3, -5), (6, 3), (-3, 3)])
        seats = list(bearing_seats(wall, slab))
        self.assertEqual(len(seats), 1)
        shape = s.Polygon(seats[0])
        self.assertTrue(shape.exterior.is_ccw)
        self.assertTrue(slab.contains_properly(shape))
        self.assertGreater(shape.bounds[0], -3)
        self.assertGreater(shape.bounds[1], 1.8)
        self.assertLess(min(z for _, _, z in seats[0]), 207)
        self.assertEqual(max(z for _, _, z in seats[0]), 207)
        self.assertFalse(list(bearing_seats(wall, s.box(-1, -3, 2, 1.8))))

    def test_only_a_second_trace_on_the_fitted_wing_disappears(self):
        _, wings = abutment(self.frame, self.survey, self.region, s.Polygon())
        duplicate = dict(kind='wall', pts=[[9., 3.2], [6., 3.4]])
        keep = [dict(duplicate, kind='fence'), dict(duplicate, name='Gallery'),
                dict(kind='wall', pts=[[7, 2.5], [7, 4]]),
                dict(kind='wall', pts=[[6, 3.4], [12, 3.2]])]
        tile = dict(walls=[duplicate, *keep])
        replace_wing_traces(tile, wings)
        self.assertEqual(tile['walls'], keep)

    def test_paired_falling_traces_work_in_both_digitising_directions(self):
        def read(frame, lines):
            return abutment(frame, lines, self.region, s.Polygon())
        wall, wings = read(self.frame, self.survey)
        self.assertEqual(len(wings), 1)
        self.assertEqual(wall[0]['x'], -4)
        self.assertEqual(wall[-1]['x'], 11)
        self.assertEqual(wall[-1]['back'], [11., 3.8])
        self.assertLess(max(v['lo'] for v in wall), 201.31)
        rev, _ = read([a[::-1] for a in self.frame],
                      dict(kerb=[s.reverse(row) for row in self.survey['kerb'][::-1]]))
        self.assertEqual(rev, wall[::-1])

    def test_recover_a_suppressed_bank_without_lifting_the_low_floor_or_a_street(self):
        xy = np.array([[0., y] for y in (0, 2, 7, 9, 10, 11, 24.9)])
        ids = np.array([0, 1, 2, 3, 4, 5, 6, 2])
        side = np.array([0, 0, 0, 0, 0, 0, 0, 2])
        first = np.array([500, 500, 500, 500, 1060, 500, 500], dtype=np.uint16)
        more = np.array([300], dtype=np.uint16)
        mesh = xy, ids, side, 200., first, more
        ground = lambda x, y: np.where(y == 11, np.nan, 210.)
        raised = raise_fill(mesh, [s.box(-6, 2, 6, 24)], s.box(-6, -2, 6, 2), ground,
                            s.box(-1, 8.9, 1, 9.1), self.region)
        self.assertEqual(raised, 1)
        np.testing.assert_array_equal(first, [500, 500, 992, 500, 1060, 500, 500])
        np.testing.assert_array_equal(more, [300])

    def test_no_extension_through_a_fork_hole_or_unrelated_high_bank(self):
        low, high, axis = self.corner, self.crest, self.along
        rows = self.survey['kerb']
        self.assertIsNone(wing(low, high, axis, dict(kerb=rows[:-1])))
        self.assertIsNone(wing(low, high, axis, dict(kerb=rows+[edge((5, 2, 201.6), (9, .8, 201.))])))
        self.assertIsNone(wing(low, high, axis, dict(kerb=rows[:-1]+[edge(high, (11., 4., 206.9))])))
        self.assertIsNone(wing(low, high, axis, dict(kerb=rows[:-1]+[edge(high, (11., 6., 201.4))])))
        wall, wings = abutment(self.frame, self.survey, self.region, s.box(8, 1, 9, 5))
        self.assertFalse(wings)
        self.assertEqual(wall[-1]['x'], 4.)

    def test_only_the_conflicting_high_terrace_is_lowered(self):
        run = wing(self.corner, self.crest, self.along, self.survey)
        xy = np.array([[11.,3.8], [11.,4.], [11.,5.], [11.,6.], [11.,21.], [4.3,5.]])
        ids = np.array([0,1,2,3,4,5,0])
        side = np.array([4,4,4,4,4,4,2])
        first = np.repeat(1700, len(xy)).astype(np.uint16)
        more = np.array([1120], np.uint16)
        mesh = xy, ids, side, 190., first, more
        ground = lambda x, y: np.full_like(x, 201.5)
        self.assertFalse(settle_bank(mesh, [run], lambda x, y: x*0+207., s.Polygon(), self.region))
        count = settle_bank(mesh, [run], ground, s.box(10.,5.75,12.,6.25), self.region)
        self.assertEqual(count, 3)
        np.testing.assert_array_equal(first, [1150,1150,1150,1700,1700,1700])
        np.testing.assert_array_equal(more, [1120])
        self.assertFalse(settle_bank(mesh, [run], ground, s.Polygon(), self.region))

    def test_a_break_inside_the_wall_becomes_one_bank(self):
        wall, _ = abutment(self.frame, self.survey, self.region, s.Polygon())
        xy = np.array([[0., 4.], [1., 1.9], [0., 7.25], [2., 4.], [-1., 4.], [-2., 4.]])
        ids = np.array([0, 1, 2, 3, 4, 5, 0, 3])
        side = np.array([2, 0, 3, 0, 0, 0, 3, 1])
        first = np.repeat(1100, len(xy)).astype(np.uint16)
        more = np.array([1750, 1100], np.uint16)
        mesh = xy, ids, side, 190., first, more
        ground = lambda x, y: np.where(x < -1.5, 220., 206.)
        avoid = s.box(-1.1, 3.9, -.9, 4.1)
        self.assertFalse(backfill(mesh, wall, ground, avoid, s.box(-4, 0, 4, 7)))
        self.assertFalse(backfill(mesh, wall, lambda x, y: x*np.nan, avoid, self.region))
        self.assertEqual(backfill(mesh, wall, ground, avoid, self.region), 3)
        # Two copies of a terrace vertex coincide, the pavement,
        # water, obstacle and unsupported return keep their heights.
        np.testing.assert_array_equal(first, [1600, 1100, 1350, 1100, 1100, 1100])
        np.testing.assert_array_equal(more, [1600, 1100])
