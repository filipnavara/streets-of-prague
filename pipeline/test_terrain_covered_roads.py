import unittest
from unittest.mock import patch

import numpy as np
import shapely as s

from terrain_covered_roads import (covered_profiles, ground_chains, lower_samples, obscured,
                                   retaining_faces, spans, surveyed_profile, wall_traces)
from terrain_crossings import road_planes


def road(a, b, level=0):
    pts = [(a, 0), (b, 0)]
    return dict(id=f'{a}>{b}', u=a, v=b, axis=s.LineString(pts), pts=pts,
                width=4., hw='residential', spans=[(0., abs(b-a), level)])


def graph(*edges):
    return {e['id']: e for e in edges}


def ground(x, y):
    return 100 + .02*x + np.where((x > 12) & (x < 32), 6, 0)


class Surface:
    def heights(self, x, y, top=False):
        assert top
        return 106 + .02*x


class CoveredRoadTests(unittest.TestCase):
    def test_degree_two_can_reverse_but_fork_and_layer_end_the_chain(self):
        edges = graph(road(15, 30), road(15, 0), road(45, 30),
                      road(45, 60), road(45, 61), road(61, 70, 1))
        chains = [[(e['id'], forward) for e, forward in chain] for chain in ground_chains(edges)]
        self.assertEqual(chains, [[('15>0', False), ('15>30', True), ('45>30', False)],
                                  [('45>60', True)], [('45>61', True)]])

    def test_merge_sister_decks_only_when_both_approaches_are_open(self):
        line = road(0, 60)['axis']
        decks = s.union_all([s.box(x, -5, x+8, 5) for x in (10, 22, 46)])
        self.assertEqual(list(spans(line, decks)), [(10., 30.), (46., 54.)])
        self.assertEqual(list(spans(road(7, 54)['axis'], decks)), [])

    def test_open_ground_missing_clearance_and_incompatible_ends_do_not_trigger(self):
        line = road(0, 45)['axis']
        level = lambda x, y: 100 + .02*x
        top = lambda x, y: level(x, y) + 6
        for g, d in ((level, top), (ground, level), (lambda x,y: ground(x,y)+.12*x, top),
                     (lambda x, y: level(x, y)+6*(abs(x-20)<1), top)):
            self.assertIsNone(obscured(line, 12, 32, g, d))

    def test_short_approach_needs_a_consistent_lower_grade_and_upper_returns(self):
        line = road(0, 60)['axis']
        floor = lambda x, y: 120 + .012*x
        top = lambda x, y: floor(x, y) + 6
        scan = lambda x, y: floor(x, y) + 6*((x > 12) & (x < 57))
        grade = lambda x, y: floor(x, y) + 5*((x > 22) & (x < 28))
        d, xy, _, base = obscured(line, 12, 55, scan, top, grade)
        np.testing.assert_allclose(base[2:-2], floor(*xy.T)[2:-2])
        self.assertTrue(np.all((d >= 0) & (d <= line.length)))
        # A true embankment, a roof above the visible road, and an
        # unconfirmed exit must all be left alone.
        self.assertIsNone(obscured(line, 12, 55, scan, top, scan))
        self.assertIsNone(obscured(line, 12, 55, scan, lambda x, y: top(x, y) + 4, floor))
        self.assertIsNone(obscured(line, 12, 55, lambda x, y: scan(x, y) + (x >= 57), top, floor))

    def test_matching_ground_kerbs_recover_a_sag_without_using_the_deck(self):
        values = obscured(road(0, 45)['axis'], 12, 32, ground, lambda x, y: Surface().heights(x, y, top=True))
        d, xy, normal, base = values

        def kerb(y, z):
            return s.LineString(np.column_stack((d, np.full_like(d, y), z)))

        actual = base - .48*np.maximum(0, 1-abs(d-22)/10)
        right = kerb(-5, actual+.12)
        left = kerb(2, actual+.16)
        high = kerb(-2, actual+6)
        fitted = surveyed_profile(s.STRtree([left, high, right]), *values)
        self.assertLess(abs(fitted[len(d)//2] - actual[len(d)//2]), .08)
        np.testing.assert_array_equal(surveyed_profile(s.STRtree([left, high]), *values), base)
        different = kerb(2, actual+.65)
        np.testing.assert_array_equal(surveyed_profile(s.STRtree([right, different]), *values), base)

    def test_correction_follows_both_directions_and_preserves_good_observations(self):
        edges = graph(road(0, 22), road(45, 22))
        with patch('terrain_covered_roads.survey_lines', return_value={'kerb': []}):
            profiles = covered_profiles(Surface(), edges, s.box(12, -6, 32, 6), ground)
        for key, edge in edges.items():
            d = np.array([0., 14., 18., 20., 22.])
            x = edge['u'] + d*np.sign(edge['v']-edge['u'])
            good = 100. + .02*x
            z = good + np.array([4., 5., .14, -.25, 6.])
            np.testing.assert_allclose(lower_samples(d, z, profiles[key]),
                                       good + [4., 0., .14, -.25, 0.])

    def test_lower_station_uses_its_kerbs_despite_returns_from_the_deck(self):
        e = road(0, 12)
        e.update(kerb=[4.6, 2.1], underpasses=[(3., 9.)],
                 parts=[[0, 2., x, 0, 10000., 0, x+2, 0, 10000., 0, 100., 100.]
                        for x in range(0, 12, 2)])
        planes = list(road_planes([e], s.box(-50,-50,60,50), lambda x,y: x*0+106))
        self.assertEqual([len(q) for q in planes], [17, 18, 18, 18, 18, 17])
        for q in planes[1:-1]:
            self.assertEqual(q[16:], [[4.6, 2.1], True])
            self.assertEqual(q[1], 4.6)

    def test_wall_needs_coincident_traces_and_a_matching_lower_road(self):
        d, xy, normal, base = obscured(road(0, 45)['axis'], 12, 32, ground, lambda x, y: 106+.02*x)
        foot = s.LineString([(10, 2, 100.2), (36, 2, 100.72)])
        cap = s.LineString([(36, 2, 106.72), (10, 2, 106.2)])
        offset = s.LineString([(10, 2.4, 106.2), (36, 2.4, 106.72)])
        pairs = list(wall_traces(dict(kerb=[foot, offset], deck=[cap])))
        self.assertEqual(pairs, [(foot, cap)])
        self.assertFalse(list(wall_traces(dict(kerb=[foot, offset]))))
        self.assertFalse(list(retaining_faces(pairs, xy, normal, base-3)))
        run, = retaining_faces(pairs, xy, normal, base)
        for p in run:
            self.assertAlmostEqual(p['hi'] - p['lo'], 6)
            self.assertGreater(p['back'][1], p['y'])


if __name__ == '__main__':
    unittest.main()
