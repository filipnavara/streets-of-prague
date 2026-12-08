"""A bridge with only tram tracks on it gets its ends where they come off it, as a railway
viaduct does (structures.own_profile): the tram viaduct over Krejcárek in Libeň, falling
22 m along its 465 m, lay flat at IPR's top, 10-25 m over the streets at either end."""
import unittest

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, box

import structures


def slope(xs, ys):
    """The street the tracks run on into: 228 m at x = 0, falling to 208 m at x = 400."""
    return 228.0 - 0.05 * np.clip(np.asarray(xs, float), 0, 400)


class TramBridgeTests(unittest.TestCase):
    def setUp(self):
        self.outline = box(20, -8, 380, 8)
        self.trams = [LineString([(-40, -2), (440, -2)]), LineString([(440, 2), (-40, 2)])]
        # IPR's top over all of it, at one height (the road bridge over it taken in).
        self.decks = {(x, y): np.array([223.5], dtype=np.float32) for x in range(20, 381) for y in range(-8, 9)}

    def test_its_ends_are_where_the_tracks_come_off_it(self):
        height = structures.own_profile(self.outline, slope, {}, None, None, (self.trams, STRtree(self.trams)))
        h = height(np.array([20.0, 200.0, 380.0]), np.zeros(3))
        np.testing.assert_allclose(h, [227.0, 218.0, 209.0], atol=0.6)

    def test_ipr_s_top_doesn_t_flatten_it(self):
        height = structures.own_profile(self.outline, slope, self.decks, None, None, (self.trams, STRtree(self.trams)))
        h = height(np.array([20.0, 380.0]), np.zeros(2))
        # (IPR's face counts within 4 m under and 3 m over the line between the ends: at the
        # high end, not at the low one 14 m under it.)
        self.assertAlmostEqual(h[0], 223.5, places=1)
        self.assertLess(h[1], 212.0)

    def test_without_trams_it_still_takes_ipr_s_top(self):
        height = structures.own_profile(self.outline, slope, self.decks, None)
        np.testing.assert_allclose(height(np.array([20.0, 380.0]), np.zeros(2)), 223.5)


if __name__ == "__main__":
    unittest.main()
