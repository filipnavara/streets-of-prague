import unittest

import numpy as np
import shapely as s

from terrain_terrace_joins import adjust, edge_heights, pavement, separation


def flat(x, y):
    return np.full_like(x, 191.)


class SharedTerraceTests(unittest.TestCase):
    def setUp(self):
        self.seed = np.zeros(2)
        self.heights = np.array([190., 191.05])
        self.path = s.box(-10, -5, 10, 5)
        self.empty = s.Polygon()

    def test_need_a_continuous_bench_on_both_sides_and_two_scans(self):
        def fit(ground=flat, photo=flat, avoid=None, paving=None):
            return pavement(self.seed, 0, self.heights,
                            self.path if paving is None else paving, self.empty if avoid is None else avoid,
                            ground, photo)
        d, z = fit()
        self.assertEqual((d[0], d[-1]), (-5, 5))
        np.testing.assert_array_equal(z, 191.)
        self.assertIsNone(fit(ground=lambda x, y: np.where(x < 0, 190., 191.)))
        self.assertIsNone(fit(photo=lambda x, y: flat(x, y) + 3))
        self.assertIsNone(fit(paving=s.box(-1, -1, 1, 1)))
        self.assertIsNone(fit(avoid=s.box(-1, -.1, 1, .1)))
        self.heights -= 1
        self.assertIsNone(fit())

    def test_different_vertex_spacing_and_distinct_wall_heights(self):
        for axis in (0, 1):
            # The centre has two labels for the same top and one for the lower path.
            # At the last point a water label protects every height.
            xy = np.array([[0, -4], [0, 0], [0, 2], [0, 3], [0, 4], [2, 0.]])[:, ::1-2*axis]
            ids = np.array([0, 1, 2, 3, 4, 5, 1, 1, 4])
            sides = np.array([3, 3, 3, 3, 3, 3, 4, 5, 1])
            z = np.array([1000, 1000, 1000, 1000, 1000, 1000, 1000, 400, 200], '<u2')
            mesh = xy, ids, sides, 180., z[:6], z[6:]
            profile = pavement(self.seed, axis, self.heights, self.path, self.empty, flat, flat)
            self.assertEqual(adjust(mesh, self.seed, axis, profile, self.empty, flat), 6)
            np.testing.assert_array_equal(z, [1100, 1100, 1100, 1100, 1000, 1100, 1100, 400, 200])
            u, h = edge_heights(mesh, axis, 0)
            np.testing.assert_array_equal(u, [-4, 0, 2, 3])
            np.testing.assert_allclose(h, 191.)

    def test_intermediate_vertices_can_move_the_step(self):
        def edge(u, z):
            n = len(u)
            mesh = (np.column_stack([np.zeros(n), u]), np.arange(n), np.full(n, 2),
                    180., np.asarray(z, '<u2'), np.empty(0, '<u2'))
            return None, None, mesh
        pair = [edge([-4, 4], [1000, 1000]), edge([-4, 0, 4], [1000, 1100, 1000])]
        d, diff = separation(pair, 0, self.seed)
        np.testing.assert_array_equal(d, [-4, 0, 4])
        np.testing.assert_allclose(diff, [0., 1., 0.])
