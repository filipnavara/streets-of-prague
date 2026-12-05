"""A track's last metres off a deck over a notch in the ground brought to the deck
(structures.track_pads): at Malešice one of two tram tracks came off the bridge over the
railway cutting onto the cutting's floor, 6 m down, for 8 m."""
import unittest

import numpy as np
from shapely.geometry import LineString, Point, box

import structures


class Deck:
    def __init__(self, shape, h):
        self.kind, self.level, self.shape = "bridge", 1, shape
        self.height = lambda xs, ys: np.full(len(xs), h)


def cutting(floor_to):
    """The ground: 262 m, with the cutting's floor (256 m) from x = 0 to `floor_to`."""
    def ground(xs, ys):
        xs = np.asarray(xs, float)
        return np.where((xs > 0) & (xs < floor_to), 256.0, 262.0)
    return ground


class TrackPadTests(unittest.TestCase):
    def setUp(self):
        self.deck = Deck(box(0, -5, 10, 5), 262.0)  # (over the cutting, but short of its edge)

    def pad_at(self, pads, x):
        return [h for poly, h in pads if poly.contains(Point(x, 0))]

    def test_a_track_off_the_deck_over_the_cutting_s_floor_gets_a_pad(self):
        track = [LineString([(-30, 0), (50, 0)])]
        pads = structures.track_pads([self.deck], track, cutting(18))
        self.assertEqual(self.pad_at(pads, 14), [262.0])
        self.assertEqual(self.pad_at(pads, 9), [262.0])  # (and back under the deck's end)
        self.assertEqual(self.pad_at(pads, 30), [])

    def test_on_past_a_switch(self):
        track = [LineString([(-30, 0), (13, 0)]), LineString([(13, 0), (50, 0)]), LineString([(13, 0), (40, 20)])]
        pads = structures.track_pads([self.deck], track, cutting(18))
        self.assertEqual(self.pad_at(pads, 16), [262.0])

    def test_no_pad_where_the_track_runs_on_low(self):
        # (Down off a viaduct onto lower ground, or on under the deck: no notch.)
        track = [LineString([(-30, 0), (80, 0)])]
        self.assertEqual(structures.track_pads([self.deck], track, cutting(60)), [])

    def test_in_a_street_as_wide_as_the_street(self):
        # (Letná: a strip under the tracks alone stood 4 m over the rest of the road.)
        track = [LineString([(-30, 0), (50, 0)])]
        street = (LineString([(-30, 1), (50, 1)]), 5.0)
        pads = structures.track_pads([self.deck], track, cutting(18), [street])
        self.assertTrue(any(poly.contains(Point(14, 5.5)) for poly, _ in pads))


if __name__ == "__main__":
    unittest.main()
