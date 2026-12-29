"""A passage through a building that a subway leads into (terrain3/afoot.py, `subways`): the way out
where it comes out, cut open to the sky; a stretch of the subway like any other where both its
ends meet only ways below the ground.

Run: python -m unittest test_terrain3_ways_out"""
import unittest

import numpy as np
import shapely

import test_terrain3_build as T
from terrain3 import afoot as F

GROUND = 200.0
SHOP = {"highway": "footway", "tunnel": "building_passage"}


def ways(far, tags=SHOP):
    """Stairs down from the street at the west, a subway, and from its end the passage "p", from
    (50, 50) to (58, 50), where the ways `far` go on."""
    return [("street", {"highway": "footway"}, [(2, 50), (12, 50)]),
            ("stairs", {"highway": "steps", "level": "-1;0", "incline": "down", "step_count": "25"}, [(12, 50), (20, 50)]),
            ("subway", {"highway": "footway", "level": "-1", "tunnel": "yes"}, [(20, 50), (50, 50)]),
            ("p", tags, [(50, 50), (58, 50)]), *far]


DEEPER = ("deeper", {"highway": "steps", "level": "-2;-1"}, [(66, 50), (58, 50)])
BELOW = ("below", {"highway": "footway", "level": "-1", "tunnel": "yes"}, [(58, 50), (80, 50)])
OUT = ("path", {"highway": "footway"}, [(58, 50), (80, 50)])


class WaysOut(unittest.TestCase):
    def open(self, *far):
        """Whether the passage is taken for a cutting (None: for no part of the subway)."""
        data = T.town(lambda x, y: np.full_like(x, GROUND), ways(far))
        walks, left = F.subways(data, [], lambda p: np.full(len(p), GROUND), shapely.box(0, 0, 100, 100))
        return next((p.open for w in walks for p in ([w] if w.steps else w.parts) if p.id == "OSM/p"), None)

    def test_it_comes_out_onto_a_path(self):
        self.assertIs(self.open(OUT), True)

    def test_it_comes_out_where_nothing_is_mapped(self):
        # (A door to the street that the map has no path to.)
        self.assertIs(self.open(), True)

    def test_it_leads_to_stairs_further_down(self):
        # The main station: stairs from -1 to -2, which are not drawn.
        self.assertIs(self.open(DEEPER), False)

    def test_it_leads_from_one_subway_to_another(self):
        self.assertIs(self.open(BELOW), False)

    def test_a_path_beside_the_stairs_is_a_way_out(self):
        self.assertIs(self.open(DEEPER, OUT), True)

    def test_the_ground_over_it_stays(self):
        for far, pit in ((OUT, True), (DEEPER, False)):
            r = T.solve_window(T.town(lambda x, y: np.full_like(x, GROUND), ways([far])), T.BOX, T.quiet)
            t = np.array([q for q, l in zip(r.mesh.t, r.mesh.level) if l is not None])
            on = shapely.intersects_xy(shapely.polygons(t[:, :, :2]), 54.3, 50.2)
            z = t[on][:, :, 2].mean(1)
            if pit:  # (It climbs to the path, open to the sky.)
                self.assertLess(z.max(), GROUND - 0.5)
            else:
                self.assertAlmostEqual(z.max(), GROUND, delta=0.05)
                self.assertAlmostEqual(z.min(), GROUND - 4.0, delta=0.3)


if __name__ == "__main__":
    unittest.main()
