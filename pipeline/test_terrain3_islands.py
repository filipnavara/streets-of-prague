"""An island in a street too small for a square of LiDAR (terrain3/ground.py, Land._fit): as high
as the survey's lines on it, but not where they are those of a road below the street.

Run: python -m unittest test_terrain3_islands"""
import unittest

import numpy as np
import shapely

from terrain3.ground import Land

STREET = 210.4


class Lidar:
    """Flat LiDAR at one height."""
    def __init__(self, z):
        self.z = z

    def at(self, xy):
        return np.full(len(np.atleast_2d(xy)), self.z)


def island(line, seen, rim=STREET, over=None):
    """The height given to an island of 0.6 x 0.4 m in a street at `rim` (one height, or one for
    each point of the island's edge), with a surveyed line at `line` across it and LiDAR at `seen`."""
    g = shapely.box(10.2, 10.3, 10.8, 10.7)
    edge = shapely.get_coordinates(shapely.segmentize(g.exterior, 0.2))
    lines = [{"pts": np.array([[10.25, 10.5, line], [10.75, 10.5, line]])}] if line is not None else []
    rim = rim(edge) if callable(rim) else np.full(len(edge), rim)
    land = Land([g], Lidar(seen), lines, over or shapely.Polygon(), (edge, rim))
    assert land.pieces[0]["xy"] is None
    return land.pieces[0]["z"]


class Islands(unittest.TestCase):
    def test_kerb(self):
        self.assertAlmostEqual(island(STREET + 0.12, STREET), STREET + 0.12)

    def test_line_of_the_road_below(self):
        # Wilsonova by the main station: a pit 4.8 m deep in the carriageway.
        self.assertAlmostEqual(island(205.6, STREET), STREET)
        self.assertAlmostEqual(island(205.6, STREET, over=shapely.box(0, 0, 20, 20)), STREET)

    def test_hole_lidar_sees(self):
        # A light well or a stair: LiDAR has the bottom too.
        self.assertAlmostEqual(island(205.6, 205.7), 205.6)

    def test_street_under_a_deck(self):
        # LiDAR has the deck: it says nothing of the street.
        self.assertAlmostEqual(island(205.6, 216.0), 205.6)

    def test_top_of_a_wall(self):
        # Higher than the street: a wall's top or a pier, too thin for LiDAR, not what is below.
        self.assertAlmostEqual(island(STREET + 2.4, STREET), STREET + 2.4)

    def test_foot_of_a_wall(self):
        # The lower street comes up to it too: it is at the foot of a step, no pit.
        step = lambda edge: np.where(edge[:, 1] < 10.35, 206.0, STREET)
        self.assertAlmostEqual(island(206.0, STREET, rim=step), 206.0)

    def test_no_line(self):
        self.assertIsNone(island(None, STREET))


if __name__ == "__main__":
    unittest.main()
