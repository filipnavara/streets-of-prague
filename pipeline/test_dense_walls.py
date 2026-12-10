"""Wall lines from IPR's dense terrain model (dense_walls.py): the top edge of a strip of
steep triangles is a line, a gentle slope isn't, and a line along one of the survey's
walls is left to the survey."""
import unittest
from unittest import mock

import numpy as np

import dense_walls


def wall_strip(x0=0.0, x1=30.0, y=0.0, top=106.0, foot=100.0, depth=0.3, every=1.0):
    """A wall along x at `y`: its face a strip of triangles from the top edge (at y) down
    to the foot (`depth` m south), every `every` m, as the dense model has one."""
    tris = []
    for a in np.arange(x0, x1, every):
        b = a + every
        ta, tb = (a, y, top), (b, y, top)
        fa, fb = (a, y - depth, foot), (b, y - depth, foot)
        tris += [(ta, fa, tb), (tb, fa, fb)]
    return np.array(tris, float)


def slope(x0=0.0, x1=30.0, y0=10.0, y1=20.0, rise=2.0):
    """A bank rising `rise` m over 10 m: not steep."""
    tris = []
    for a in np.arange(x0, x1, 2.0):
        b = a + 2.0
        p = [(a, y0, 100.0), (b, y0, 100.0), (a, y1, 100.0 + rise), (b, y1, 100.0 + rise)]
        tris += [(p[0], p[1], p[2]), (p[1], p[3], p[2])]
    return np.array(tris, float)


class DenseWallTests(unittest.TestCase):
    def test_the_top_edges_of_a_wall_and_none_of_a_slope(self):
        edges = dense_walls.top_edges(np.concatenate([wall_strip(), slope()]))
        self.assertGreater(len(edges), 20)
        self.assertTrue(np.allclose(edges[:, :, 1], 0.0), "all on the wall's top edge")

    def test_walls_join_the_edges_into_a_line_and_leave_the_surveys_alone(self):
        edges = dense_walls.top_edges(np.concatenate([wall_strip(), wall_strip(y=50.0)]))
        with mock.patch.object(dense_walls, "sheets", return_value=["X"]), \
                mock.patch.object(dense_walls, "sheet_edges", return_value=edges):
            lines = dense_walls.walls((-10, -10, 40, 60))
            self.assertEqual(len(lines), 2)
            self.assertAlmostEqual(float(np.ptp(lines[0][:, 0])), 30.0, delta=0.01)
            surveyed = [np.array([[-5.0, 50.5], [35.0, 50.5]])]  # the second wall, half a metre off
            lines = dense_walls.walls((-10, -10, 40, 60), surveyed)
            self.assertEqual(len(lines), 1)
            self.assertTrue(np.allclose(lines[0][:, 1], 0.0))

    def test_a_line_on_a_carriageway_goes_and_one_beside_it_stays(self):
        from shapely.geometry import LineString
        street = [(LineString([(0, 0), (100, 0)]), 4.0)]  # a carriageway 8 m wide along y = 0
        bank = np.array([[10.0, 1.0], [60.0, 1.0]])  # along the carriageway
        wall = np.array([[10.0, 6.0], [60.0, 6.0]])  # beside it, 2 m past the kerb
        across = np.array([[50.0, -40.0], [50.0, 40.0]])  # crossing it
        mostly = np.array([[90.0, 1.0], [110.0, 1.0], [110.0, 8.0]])  # 10 of 27 m on it: goes whole
        kept = dense_walls.off_streets([bank, wall, across, mostly], street)
        self.assertEqual(len(kept), 3, "the wall, and the crossing line either side of the street")
        self.assertTrue(np.allclose(kept[0][:, 1], 6.0))
        for part in kept[1:]:
            self.assertTrue((np.abs(part[:, 1]) >= 4.0 + dense_walls.STREET - 1e-6).all())


if __name__ == "__main__":
    unittest.main()
