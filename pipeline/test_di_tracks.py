import unittest

import numpy as np

from di_tracks import match
from rail_alignment import retained_links, runs


class MatchTest(unittest.TestCase):
    # Two surveyed tracks 3 m apart along x, at y = 0 and y = 3.
    AXES = [np.array([[0.0, 0.0], [100.0, 0.0]]), np.array([[0.0, 3.0], [100.0, 3.0]])]

    def test_moves_onto_its_own_axis(self):
        # OSM's track at y = 0.4 moves onto the axis at y = 0.
        nodes = {1: (10.0, 0.4), 2: (20.0, 0.4)}
        got = match(nodes, [[1, 2]], self.AXES)
        self.assertAlmostEqual(got[1][1], 0.0)

    def test_drawn_towards_its_neighbour_keeps_its_own_axis(self):
        # Track A drawn 2 m off towards B: B's axis is nearer to it, but nearer still to
        # B's own line, so A goes to its own axis.
        nodes = {1: (10.0, 2.0), 2: (20.0, 2.0), 3: (10.0, 3.1), 4: (20.0, 3.1)}
        got = match(nodes, [[1, 2], [3, 4]], self.AXES)
        self.assertAlmostEqual(got[1][1], 0.0)
        self.assertAlmostEqual(got[3][1], 3.0)

    def test_crossing_axis_is_not_taken(self):
        # A surveyed axis across the track (another line at a crossing) is left alone.
        nodes = {1: (50.0, 10.0), 2: (50.0, 20.0)}
        got = match(nodes, [[1, 2]], [np.array([[0.0, 11.0], [100.0, 11.0]])])
        self.assertNotIn(1, got)

    def test_far_track_stays(self):
        nodes = {1: (10.0, 8.0), 2: (20.0, 8.0)}
        self.assertEqual(match(nodes, [[1, 2]], self.AXES), {})


class RailwayTest(unittest.TestCase):
    def fitted(self, points, axes, ways=None):
        nodes = dict(enumerate(points))
        got = match(nodes, ways or [list(nodes)], [np.array(axis, float) for axis in axes], railway=True)
        return np.array([got.get(n, p) for n, p in nodes.items()])

    def test_follow_one_branch_across_reversed_way_and_bridge_ends(self):
        # A missing siding runs closer to five middle vertices. Moving each
        # to its nearest surveyed axis would jump sideways at the first one.
        points = [(i * 8., 0.) for i in range(-6, 7)]
        axes = [[(-60, 1.5), (60, 1.5)], [(-30, -2.5), (30, 1.5)]]
        ways = [[0, 1, 2, 3, 4], [8, 7, 6, 5, 4], [8, 9, 10, 11, 12]]
        result = self.fitted(points, axes, ways)
        np.testing.assert_allclose(result[:, 1], 1.5)
        np.testing.assert_allclose(self.fitted(points, axes[::-1], ways[::-1]), result)

    def test_real_switch_has_one_shared_node_and_retains_the_diverging_track(self):
        points = [(-12, .3), (0, .3), (12, .3), (24, .3), (12, 1.5), (24, 2.7)]
        axes = [[(-14, 0), (26, 0)], [(0, 0), (25, 2.5)]]
        result = self.fitted(points, axes, [[0, 1], [1, 2, 3], [5, 4, 1]])
        np.testing.assert_allclose(result[:4, 1], 0, atol=.05)
        np.testing.assert_allclose(result[4:, 1], [1.2, 2.4], atol=.05)

    def test_one_survey_axis_cannot_collapse_two_parallel_tracks(self):
        points = [(10, 0), (20, 0), (10, 4), (20, 4)]
        result = self.fitted(points, [[(0, 2), (30, 2)]], [[0, 1], [2, 3]])
        self.assertGreater(np.min(result[2:, 1] - result[:2, 1]), 3.)

    def test_tracks_can_move_apart_to_their_own_axes(self):
        points = [(10, 2.), (20, 2.), (10, 3.1), (20, 3.1)]
        result = self.fitted(points, MatchTest.AXES, [[0, 1], [2, 3]])
        np.testing.assert_allclose(result[:, 1], [0, 0, 3, 3])

    def test_osm_kink_can_still_straighten(self):
        points = [(0, 0), (20, .2), (21, -.1), (40, 0)]
        result = self.fitted(points, [[(0, 0), (40, 0)]])
        np.testing.assert_allclose(result[:, 1], 0, atol=.001)

    def test_survey_edge_eases_out_before_the_unmeasured_nodes(self):
        points = [(i * 5., 0.) for i in range(14)]
        result = self.fitted(points, [[(-5, 1.6), (30, 1.6)]])
        self.assertGreater(result[0, 1], .9)
        self.assertLess(np.abs(np.diff(result[:, 1])).max(), .23)
        self.assertLess(np.abs(np.diff(result[:, 1], 2)).max(), .06)
        np.testing.assert_array_equal(result[7:], points[7:])

    def test_no_axis_within_reach_or_only_repeated_points(self):
        points = [(0, 0), (1, 0), (1, 0)]
        np.testing.assert_array_equal(self.fitted(points, [[(-5, 4), (30, 4)]]), points)
        np.testing.assert_array_equal(self.fitted(points, MatchTest.AXES, [[1, 2]]), points)

    def test_rings_and_shared_ways_are_traversed_once(self):
        graph = {0: {1, 2}, 1: {0, 2}, 2: {0, 1}, 3: {4}, 4: {3}}
        self.assertEqual(list(runs(graph)), [[3, 4], [0, 1, 2, 0]])
        points = [(0, 0), (10, 0), (10, 10), (0, 10)]
        axes = [[(-5, .2), (15, .2)]]
        loop = [[0, 1, 2, 3, 0]]
        np.testing.assert_allclose(self.fitted(points, axes, loop), self.fitted(points, axes, loop * 2))


class RetainedRailwayTest(unittest.TestCase):
    def setUp(self):
        self.points = {k: (10 * k, 0.) for k in range(7)}
        live = {"railway": "rail"}
        self.closed = {"railway": "disused", "disused:railway": "rail", "usage": "main"}
        self.building = {"railway": "construction", "construction:railway": "rail", "usage": "main"}
        self.ways = {0: (live, [0, 1]), 1: (self.closed, [1, 2, 3]),
                     2: (self.closed, [4, 3]), 3: (live, [4, 5])}
        self.survey = [np.array([[10., .2], [40., .2]])]

    def test_surveyed_railway_during_closure_has_two_live_connections(self):
        self.assertEqual(retained_links(self.points, self.ways, self.survey), {1, 2})
        del self.ways[3]
        self.assertFalse(retained_links(self.points, self.ways, self.survey))

    def test_no_invented_joins_through_an_unsurveyed_gap(self):
        crossings = [np.array([[x, -10.], [x, 10.]]) for x in (10., 20., 30., 40.)]
        for survey in ([], crossings, [self.survey[0] + [0., 3.]]):
            self.assertFalse(retained_links(self.points, self.ways, survey))

    def test_reconstruction_cannot_supply_a_missing_live_connection(self):
        self.ways[1] = self.building, [1, 2, 3]
        self.assertFalse(retained_links(self.points, self.ways, self.survey))

    def test_only_a_surveyed_mainline_can_extend_a_confirmed_route(self):
        self.points.update({7: (30., 20.), 8: (30., 40.), 9: (30., 60.)})
        self.survey.append(np.array([[30., 0.], [30., 60.]]))
        self.ways[4] = self.building, [3, 7]
        self.ways[5] = {**self.building, "service": "yard"}, [7, 8]
        self.ways[6] = {**self.closed, "railway": "abandoned"}, [7, 9]
        self.assertEqual(retained_links(self.points, self.ways, self.survey), {1, 2, 4})


if __name__ == "__main__":
    unittest.main()
