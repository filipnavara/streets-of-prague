import subprocess
from pathlib import Path
old = Path(r"$S/seams/next/s3-check/code/S/pipeline/test_terrain3_slivers.py").read_bytes().decode().replace("\r\n", "\n")
g = old[old.index("def ground(z):"):old.index("class Welded")]
one, meets = old[old.index("class OneSurface"):old.index("class Meets")], old[old.index("class Meets"):old.index("def doubled():")]
def s(t, a, b): assert t.count(a) == 1, (t.count(a), a); return t.replace(a, b)
one = s(one, "    def test_across_a_thin_wall_it_is_not_read(self):\n", '''    def corner(self, set_, q=(40, 40)):
        """What a missing corner `q` is told, the nodes `set_` round it left: {side: height}."""
        land = Land([shapely.box(20, 20, 60, 60)], ground(lambda x, y: np.full_like(x, 200.0)), [], shapely.Polygon(), NONE, one=True)
        p = land.pieces[0]
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                k = p["index"].pop((q[0] + i, q[1] + j))
                if (i, j) in set_:
                    p["index"][q[0] + i, q[1] + j], p["z"][k] = k, set_[i, j]
        return {c: land.corner(p, q, c) for c in ((1, 1), (-1, 1), (-1, -1), (1, -1))}

    def test_between_two_nodes_beside_it_it_is_in_the_middle(self):
        """Not as high as the higher, nor as the lower."""
        self.assertEqual(set(self.corner({(1, 0): 201.0, (1, 1): 205.0, (0, 1): 204.0}).values()), {202.5})

    def test_with_none_beside_it_those_cornerwise_say(self):
        self.assertEqual(set(self.corner({(1, 1): 203.0}).values()), {203.0})

    def test_on_a_grid_elsewhere_the_nearest_are_those_nearest_there(self):
        """(A corner with no node round it: the nearest four, by where the grid's corner is.)"""
        at = (0.9, 0.9)
        p = {"index": {}, "xy": np.array([[40.0, 43], [40, 37], [43, 40], [37, 40]]) + at, "z": np.array([200.0, 201, 202, 203])}
        p["tree"] = cKDTree(p["xy"])
        land = Land([], ground(lambda x, y: np.full_like(x, 200.0)), [], shapely.Polygon(), NONE, one=True, grid=at)
        self.assertAlmostEqual(land.corner(p, (40, 40), (1, 1)), 201.5, places=9)

    def test_across_a_thin_wall_it_is_not_read(self):
''')
i = meets.index("    def met(self"); j = meets.index("    def test_the_corners_near")
meets = meets[:i] + '''    def met(self, one, apart=0.3, other=None, more=(), walls=(), left=shapely.box(20, 20, 40, 60)):
        """`more`: corners of the left piece besides; `walls`: lines besides the one between."""
        right = shapely.box(40, 20, 60, 60)
        land = Land([left, right], ground(lambda x, y: np.where(x < 40, 200.0, 200.0 + apart)), [], shapely.Polygon(), NONE, walls=shapely.multilinestrings([[(40, 20), (40, 60)], *walls]), one=one)
        land.known = {0: {(40.0, 30.0): 200.0, (40.0, 30.1): 200.0, (39.96, 30.0): 200.0, (39.85, 30.0): 200.0, (37.5, 30.0): 200.0, **{p: 200.0 for p in more}},
                      1: {(40.0, 30.0): 200.0 + apart, (40.0, 30.1): 200.0 + (apart if other is None else other), (42.5, 30.0): 200.0 + apart}}
        land.meet()
        return land.known

''' + meets[j:]
meets = meets.rstrip("\n") + '''

    def test_a_corner_further_than_the_reach_stays(self):
        self.assertEqual(self.met(True, more=[(39.75, 30.0), (39.79, 30.0)])[0][39.75, 30.0], 200.0)
        self.assertEqual(self.met(True, more=[(39.79, 30.0)])[0][39.79, 30.0], 200.0)

    def test_a_corner_across_a_wall_stays(self):
        """The far side of a wall 10 cm thick that ends in the piece, or of a strip cut out of it."""
        wall = [[(39.9, 25), (39.9, 35)]]
        k = self.met(True, walls=wall)[0]
        self.assertEqual(k[39.85, 30.0], 200.0)
        self.assertGreater(k[39.96, 30.0], 200.1)
        k = self.met(True, left=shapely.box(20, 20, 40, 60).difference(shapely.box(39.87, 25, 39.93, 35)))[0]
        self.assertEqual(k[39.85, 30.0], 200.0)
        self.assertGreater(k[39.96, 30.0], 200.1)

    def test_a_corner_on_the_wall_the_pieces_meet_at_goes_along(self):
        """Its line passes some millimetres beside where the corners have it."""
        k = self.met(True, more=[(39.99, 30.05)], walls=[[(39.994, 25), (39.994, 35)]])[0]
        self.assertGreater(k[39.99, 30.05], 200.1)

    def test_it_goes_with_the_nearest_it_can_get_to(self):
        """Its nearest is across a wall; one a little further off is not."""
        land = Land([shapely.box(20, 20, 40, 60)], ground(lambda x, y: np.full_like(x, 200.0)), [], shapely.Polygon(), NONE, walls=shapely.LineString([(39.9, 29.95), (39.9, 30.05)]), one=True)
        land.known = {0: {(39.85, 30.0): 200.0}}
        land._carry(0, {(39.95, 30.0): 0.1, (39.85, 30.15): 0.04})
        self.assertAlmostEqual(land.known[0][39.85, 30.0], 200 + 0.04 * (1 - 0.15 / CARRY))

    def test_a_piece_without_a_height_there_does_not_spread_it(self):
        third = shapely.box(20, 60, 60, 80)
        for order in ((0, 1, 2), (0, 2, 1), (2, 1, 0)):
            land = Land([shapely.box(20, 20, 40, 60), shapely.box(40, 20, 60, 60), third], ground(lambda x, y: np.full_like(x, 200.0)), [], shapely.Polygon(), NONE, one=True)
            known = {0: {(40.0, 60.0): 200.0, (39.9, 60.0): 200.0}, 1: {(40.0, 60.0): 200.2}, 2: {(40.0, 60.0): np.nan, (40.1, 60.0): 201.0}}
            land.known = {k: known[k] for k in order}
            land.meet()
            self.assertAlmostEqual(land.known[0][40.0, 60.0], 200.1)
            self.assertAlmostEqual(land.known[1][40.0, 60.0], 200.1)
            self.assertAlmostEqual(land.known[0][39.9, 60.0], 200.05)
            self.assertTrue(np.isnan(land.known[2][40.0, 60.0]))
            self.assertEqual(land.known[2][40.1, 60.0], 201.0)


'''
head = '''"""A piece of land read as one surface up to its rim (`solve_window`'s `one`, ground.Land's), and
that with the switch off nothing changes.

    .venv/bin/python -m unittest test_terrain3_rim
"""
import unittest

import numpy as np
import shapely
from scipy.spatial import cKDTree

import test_terrain3_build as T
from terrain3 import build as B
from terrain3.corridors import Lidar
from terrain3.ground import CARRY, MEET, Land
from terrain3_compare.area import digest

NONE = (np.empty((0, 2)), np.empty(0))


'''
tail = '''class Solve(unittest.TestCase):
    def test_off_nothing_changes_and_on_it_is_said(self):
        z = lambda x, y: 200 + 0.4 * np.sin(x / 5) + 0.3 * np.cos(y / 4)
        def scene():
            data = T.avenue(lidar=200.0)
            data["lidar"]["z"] = z(*np.meshgrid(*(np.arange(n, dtype=float) for n in data["lidar"]["z"].shape[::-1])))
            return data
        plain, off, on, welded = (B.solve_window(scene(), T.BOX, T.quiet, **k) for k in ({}, {"one": False}, {"one": True}, {"weld": True}))
        self.assertEqual(digest(plain), digest(off))
        self.assertNotEqual(digest(plain), digest(on))
        self.assertEqual([(r.one, r.weld, r.land.one) for r in (plain, off, on, welded)], [(False, False, False), (False, False, False), (True, False, True), (False, True, False)])


if __name__ == "__main__":
    unittest.main()
'''
t = head + g + one + meets.rstrip("\n") + "\n\n\n" + tail
Path("test_terrain3_rim.py").write_bytes(t.replace("\n", "\r\n").encode())
