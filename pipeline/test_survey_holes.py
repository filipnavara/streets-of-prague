"""osm_area._survey_holes reads the survey's surface through _Cells; it finds the same
holes as it did overlaying the whole surface, also where streets and holes cross the
squares' edges."""

import unittest

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, box

import osm_area
from osm_area import HOLE_BARE, HOLE_MIN, HOLE_STEP, _Cells, _survey_holes


def whole(ls, left, right, surface):
    """_survey_holes as it was: the street's surroundings cut from the whole surface."""
    if surface.is_empty or ls.length < HOLE_MIN:
        return None
    near = surface.intersection(ls.buffer(max(left, right) + 1))
    half = min(left, right)
    runs, run = [], []
    for a in np.arange(0, ls.length, HOLE_STEP):
        b = min(a + HOLE_STEP, ls.length)
        strip = shapely.ops.substring(ls, a, b).buffer(half, cap_style="flat")
        bare = strip.area > 0 and near.intersection(strip).area < HOLE_BARE * strip.area
        if bare:
            run.append((a, b))
        if (not bare or b >= ls.length) and run:
            runs.append((run[0][0], run[-1][1]))
            run = []
    holes = [shapely.ops.substring(ls, a, b).buffer(half, cap_style="flat") for a, b in runs if b - a >= HOLE_MIN]
    return holes or None


STREETS = [
    (LineString([(-20, 50), (330, 50)]), 5.0, 4.0),           # along the grid, across three squares' edges
    (LineString([(99.2, -10), (100.8, 310)]), 3.5, 3.5),      # along a squares' edge
    (LineString([(10, 290), (290, 10)]), 4.0, 6.0),           # diagonally through the corners
    (LineString([(150, 120), (200, 160), (260, 130)]), 3.0, 3.0),
    (LineString([(40, 200), (60, 200)]), 3.0, 3.0),           # short, with one hole
    (LineString([(400, 400), (420, 400)]), 3.0, 3.0),         # away from the surface
    (LineString([(0, 0), (2, 0)]), 3.0, 3.0),                 # shorter than HOLE_MIN
]


def surface():
    """The streets' carriageways, with holes crossing the squares' edges at 100 and 200."""
    roads = shapely.union_all([ls.buffer(max(l, r) + 0.5) for ls, l, r in STREETS[:5]])
    holes = shapely.union_all([box(90, 40, 125, 60), box(195, 40, 206, 60), box(285, 40, 290, 60),
                               box(95, 150, 106, 210), box(44, 195, 54, 205),
                               Polygon([(140, 140), (165, 140), (165, 175)])])
    return roads.difference(holes)


def area(holes):
    return round(sum(h.area for h in holes), 6) if holes else 0.0


class SurveyHoles(unittest.TestCase):
    def test_same_as_whole_surface(self):
        g = surface()
        for cell in (100.0, 37.0):
            cells = _Cells(g, cell)
            for ls, left, right in STREETS:
                with self.subTest(cell=cell, street=ls.wkt[:40]):
                    old, new = whole(ls, left, right, g), _survey_holes(ls, left, right, cells)
                    self.assertEqual(old is None, new is None)
                    self.assertEqual(len(old or []), len(new or []))
                    self.assertAlmostEqual(area(old), area(new), places=4)
        self.assertGreaterEqual(sum(1 for ls, l, r in STREETS if whole(ls, l, r, g)), 3)

    def test_empty_surface(self):
        cells = _Cells(Polygon())
        self.assertIsNone(_survey_holes(STREETS[0][0], 4.0, 4.0, cells))

    def test_squares_keep_the_area(self):
        g = surface()
        self.assertAlmostEqual(sum(p.area for p in _Cells(g, 100.0).pieces), g.area, places=3)


if __name__ == "__main__":
    unittest.main()
