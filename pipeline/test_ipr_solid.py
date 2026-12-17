"""The ground IPR's houses stand on keeps archways open but not pavements along a wall."""

import unittest

import shapely
from shapely.geometry import LineString, Point, Polygon

from ipr_buildings import solid_ground

BOX = shapely.box(-50, -50, 50, 50)
# A house 20 m along the street and 12 m deep, its front at y = 0.
HOUSE = Polygon([(-10, 0), (10, 0), (10, 12), (-10, 12)])


def solid(walk=(), drive=()):
    return shapely.union_all([Polygon(r[0], r[1:]) for r in solid_ground(BOX, [HOUSE], list(drive), list(walk))])


class SolidGroundTests(unittest.TestCase):
    def test_pavement_just_inside_the_front_leaves_the_wall_solid(self):
        # Vítězná: the footway is mapped along the front and strays 0.3 m inside for 9 m.
        pavement = LineString([(-30, -1.5), (-6, -0.2), (-4.5, 0.3), (4.5, 0.3), (6, -0.2), (30, -1.5)])
        ground = solid(walk=[(pavement, 3)])
        self.assertAlmostEqual(ground.area, HOUSE.area, delta=0.5)
        self.assertTrue(ground.contains(Point(0, 0.5)))

    def test_archway_through_the_house_stays_open(self):
        passage = LineString([(0, -10), (0, 22)])
        ground = solid(walk=[(passage, 3)])
        self.assertFalse(ground.contains(Point(0, 6)))
        self.assertTrue(ground.contains(Point(5, 6)))

    def test_house_over_a_street_lets_the_street_through(self):
        street = LineString([(-30, 6), (30, 6)])
        ground = solid(drive=[(street, 6)])
        self.assertFalse(ground.contains(Point(0, 6)))
        self.assertTrue(ground.contains(Point(0, 11)))

    def test_driveway_ending_inside_stays_solid(self):
        drive = LineString([(0, -10), (0, 5)])
        ground = solid(drive=[(drive, 3)])
        self.assertTrue(ground.contains(Point(0, 3)))


if __name__ == "__main__":
    unittest.main()
