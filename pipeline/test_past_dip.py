"""A railway deck's end over a dip the map has no bridge for (structures.past_dip)."""
import unittest

import numpy as np
from shapely.geometry import LineString, box

import structures

LINE = LineString([(0.0, 0.0), (300.0, 0.0)])
POLY = box(100.0, -3.0, 123.0, 3.0)  # (the outline: 23 m of the track)


def ground(dip_to, low=187.0, high=193.7):
    """The street's level under the outline and on to x = dip_to, the embankment beyond."""
    return lambda xs, ys: np.where(np.asarray(xs) < dip_to, low, high)


class PastDipTests(unittest.TestCase):
    def test_the_embankment_past_the_part_of_the_bridge_the_map_leaves_out(self):
        # Holešovice: the bare earth stays at the street's level 56 m past the outline's north end.
        self.assertAlmostEqual(structures.past_dip(LINE, 123.0, 1, POLY, ground(179.0), None, 187.0), 193.7)

    def test_an_end_on_its_embankment_is_left_as_read(self):
        self.assertIsNone(structures.past_dip(LINE, 123.0, 1, POLY, ground(0.0), None, 193.7))

    def test_low_ground_as_far_as_is_looked_is_no_dip(self):
        self.assertIsNone(structures.past_dip(LINE, 123.0, 1, POLY, ground(1000.0), None, 187.0))

    def test_ground_on_another_bridge_is_not_the_embankment(self):
        elsewhere = lambda pts, poly: (pts[:, 0] > 140) & (pts[:, 0] < 160)  # noqa: E731
        hill = lambda xs, ys: np.where((np.asarray(xs) > 140) & (np.asarray(xs) < 160), 199.0, np.where(np.asarray(xs) < 160, 187.0, 193.7))  # noqa: E731
        self.assertAlmostEqual(structures.past_dip(LINE, 123.0, 1, POLY, hill, elsewhere, 187.0), 193.7)

    def test_a_gentle_fall_a_railway_can_follow_is_no_dip(self):
        slope = lambda xs, ys: 193.7 + (np.asarray(xs) - 123.0) * 0.02  # noqa: E731
        self.assertIsNone(structures.past_dip(LINE, 123.0, 1, POLY, slope, None, 193.8))


class EndsTests(unittest.TestCase):
    def test_a_railway_bridge_drawn_short_lies_at_its_embankments(self):
        lines = [LINE]
        from shapely import STRtree
        g = lambda xs, ys: np.where((np.asarray(xs) > 88) & (np.asarray(xs) < 179), 187.0, 193.7)  # noqa: E731
        axis, c = np.array([1.0, 0.0]), np.array([111.5, 0.0])
        plain = structures.track_ends(POLY, axis, c, g, (lines, STRtree(lines)))
        self.assertEqual(np.round(plain[1], 1).tolist(), [187.0, 187.0])
        got = structures.track_ends(POLY, axis, c, g, (lines, STRtree(lines)), dips=True)
        self.assertEqual(np.round(got[1], 1).tolist(), [193.7, 193.7])


if __name__ == "__main__":
    unittest.main()
