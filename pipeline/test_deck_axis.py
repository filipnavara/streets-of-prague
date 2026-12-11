"""A bridge outline's axis from the tracks it carries (structures._deck_axis)."""
import unittest

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, box

import structures


def tracks(*lines):
    return list(lines), STRtree(list(lines))


class DeckAxisTests(unittest.TestCase):
    def test_a_yard_s_bridge_wider_than_long_runs_the_way_its_tracks_do(self):
        # Hostivice: five tracks side by side over a street, 12 m of bridge by 25 m of tracks' beds.
        poly = box(0, 0, 25, 12)
        on = tracks(*[LineString([(2.5 + 5 * k, -50), (2.5 + 5 * k, 60)]) for k in range(5)])
        axis, _ = structures._deck_axis(poly, on)
        self.assertAlmostEqual(abs(axis[1]), 1.0)
        self.assertAlmostEqual(structures._span_along(poly, axis), 12.0)
        got = structures.track_ends(poly, axis, np.array([12.5, 6.0]), lambda xs, ys: np.where(ys > 6, 354.7, 354.5), on)
        self.assertIsNotNone(got)
        self.assertEqual(sorted(np.round(got[1], 1).tolist()), [354.5, 354.7])

    def test_a_long_bridge_keeps_its_long_axis(self):
        poly = box(0, 0, 5, 40)
        axis, _ = structures._deck_axis(poly, tracks(LineString([(2.5, -20), (2.5, 60)])))
        self.assertAlmostEqual(abs(axis[1]), 1.0)

    def test_one_tagged_track_crossing_a_long_outline_is_not_what_it_carries(self):
        poly = box(0, 0, 31, 5)
        axis, _ = structures._deck_axis(poly, tracks(LineString([(15, -20), (15, 30)])))
        self.assertAlmostEqual(abs(axis[0]), 1.0)

    def test_without_tagged_tracks_the_long_axis(self):
        axis, _ = structures._deck_axis(box(0, 0, 25, 12), None)
        self.assertAlmostEqual(abs(axis[0]), 1.0)


if __name__ == "__main__":
    unittest.main()
