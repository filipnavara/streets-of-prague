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

    def test_none_where_the_deck_ends_on_its_wall_s_top(self):
        # Mezi Vodami: the deck runs onto its ramp's top (a terrace at the deck's height),
        # which the lattice reads 1.5 m low by its edge. A pad there cut across the ramp's
        # end wall with no walls of its own.
        ramp = box(10, -10, 60, 10)

        def ground(xs, ys):
            xs = np.asarray(xs, float)
            return np.where(xs < 10, 256.0, np.where(xs < 13, 260.5, 262.0))
        track = [LineString([(-30, 0), (50, 0)])]
        self.assertTrue(structures.track_pads([self.deck], track, ground), "without the terraces, a notch")
        self.assertEqual(structures.track_pads([self.deck], track, ground, (), ([ramp], structures.STRtree([ramp]))), [])

    def test_none_where_the_deck_ends_on_a_top_over_its_height(self):
        # The ramp at the deck's other end: its top read 1.1 m over the deck.
        ramp = box(10, -10, 60, 10)

        def ground(xs, ys):
            xs = np.asarray(xs, float)
            return np.where(xs < 10, 256.0, np.where(xs < 13, 263.2, 262.3))
        track = [LineString([(-30, 0), (50, 0)])]
        self.assertTrue(structures.track_pads([self.deck], track, ground), "without the terraces, a pad")
        self.assertEqual(structures.track_pads([self.deck], track, ground, (), ([ramp], structures.STRtree([ramp]))), [])

    def test_the_cutting_s_floor_still_gets_one_with_terraces_about(self):
        far = box(100, -10, 150, 10)
        pads = structures.track_pads([self.deck], [LineString([(-30, 0), (50, 0)])], cutting(18), (), ([far], structures.STRtree([far])))
        self.assertEqual(self.pad_at(pads, 14), [262.0])

    def test_none_over_a_street_passing_under_the_deck_s_end(self):
        # Palackého most: Hořejší nábřeží passes under the deck's west end, 6.5 m down,
        # and a track's pad buried it.
        def ground(xs, ys):
            xs = np.asarray(xs, float)
            return np.where((xs > 10) & (xs < 18), 256.0, 262.0)
        track = [LineString([(-30, 0), (50, 0)])]
        self.assertTrue(structures.track_pads([self.deck], track, ground), "without the street, a pad")
        street = (LineString([(14, -40), (14, 40)]), 3.0)
        pads = structures.track_pads([self.deck], track, ground, [street])
        self.assertFalse(any(poly.contains(Point(14, 0)) for poly, _ in pads), "the street keeps its height")
        # Its line short of the strip, its carriageway on it: still clear of it. (Down off the
        # track's line; the lattice by the track runs up to the deck.)
        def ground_by(xs, ys):
            xs, ys = np.asarray(xs, float), np.asarray(ys, float)
            return np.where(((xs > 10) & (xs < 18)) | ((xs > 17) & (xs < 23) & (np.abs(ys) > 2.5)), 256.0, 262.0)
        near = (LineString([(20, -40), (20, 40)]), 3.0)
        self.assertTrue(any(poly.contains(Point(17, 0)) for poly, _ in structures.track_pads([self.deck], track, ground_by)))
        pads = structures.track_pads([self.deck], track, ground_by, [near])
        self.assertFalse(any(poly.contains(Point(17, 0)) for poly, _ in pads), "its kerb clear too")

    def test_a_street_along_the_track_still_takes_the_pad(self):
        street = (LineString([(-30, 1), (50, 1)]), 5.0)
        pads = structures.track_pads([self.deck], [LineString([(-30, 0), (50, 0)])], cutting(18), [street])
        self.assertTrue(any(poly.contains(Point(14, 0)) for poly, _ in pads))

    def test_none_for_a_track_under_the_deck_rather_than_on_it(self):
        # Nádraží Hostivař: the trams pass under Průmyslová's bridge, between walls, and
        # the lattice there reads up towards the deck: a track's pad stood 2.5-5 m over
        # the floor. Only the trams the map puts on a bridge are on a deck.
        track = [LineString([(-30, 0), (50, 0)])]
        self.assertTrue(structures.track_pads([self.deck], track, cutting(18)), "without the tagged tracks, a pad")
        elsewhere = LineString([(-30, 40), (50, 40)])
        self.assertEqual(structures.track_pads([self.deck], track, cutting(18), (), None, elsewhere), [])
        on = structures.track_pads([self.deck], track, cutting(18), (), None, LineString([(-5, 0), (15, 0)]))
        self.assertEqual(self.pad_at(on, 14), [262.0])


class JoinedTests(unittest.TestCase):
    def test_overlapping_pads_at_one_height_are_one(self):
        out = structures.joined_pads([(box(0, 0, 4, 2), 197.48), (box(2, 0, 6, 2), 197.49), (box(20, 0, 24, 2), 197.48)])
        self.assertEqual(len(out), 2)
        self.assertAlmostEqual(out[0][1], 197.485, places=3)
        self.assertTrue(out[0][0].contains(Point(5, 1)))

    def test_pads_far_apart_in_height_stay_apart(self):
        self.assertEqual(len(structures.joined_pads([(box(0, 0, 4, 2), 197.0), (box(2, 0, 6, 2), 199.0)])), 2)

    def test_pads_side_by_side_at_one_height_are_one_with_the_gap_closed(self):
        # Palackého most's west end: pads side by side over the drop to the embankment road
        # under the deck, one pair 1.4 m apart (a notch 4 m deep between them), each meeting
        # the next along an edge with slits in the mesh where three met.
        pads = [(box(0, 0, 5, 6), 197.36), (box(0, 7.4, 4, 12), 197.48), (box(4, 7.4, 6, 10), 197.35), (box(20, 0, 24, 2), 197.4)]
        out = structures.joined_pads(pads, gap=structures.PAD_GAP)
        self.assertEqual(len(out), 2)
        one = out[0][0]
        self.assertTrue(one.contains(Point(2, 6.7)), "the notch between them filled")
        self.assertTrue(one.contains(Point(5.5, 8)))
        self.assertAlmostEqual(one.bounds[0], 0.0, places=6, msg="square corners, no further than the pads")
        self.assertEqual(tuple(round(v, 6) for v in one.bounds), (0.0, 0.0, 6.0, 12.0), "no further than the pads")
        self.assertAlmostEqual(out[0][1], (197.36 * 30 + 197.48 * 18.4 + 197.35 * 5.2) / 53.6, places=2)
        self.assertEqual(len(structures.joined_pads(pads[:2])), 2, "(without a gap: only those that overlap)")

    def test_a_joined_pad_s_narrow_bays_are_filled_and_wide_ones_kept(self):
        # A notch 2.5 m across between the street's pad and the tracks' (Palackého most),
        # and a bay 6 m across that a lattice cell can hold (a path down beside the end).
        street, tracks = box(0, 6, 5, 12), box(2.5, 0, 5, 6)
        out = structures.joined_pads([(street, 197.36), (tracks, 197.4)], gap=structures.PAD_GAP)
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0][0].contains(Point(2.0, 4.0)), "the notch")
        wide = structures.joined_pads([(box(0, 8, 10, 12), 197.36), (box(8, 0, 10, 8), 197.4)], gap=structures.PAD_GAP)
        self.assertFalse(wide[0][0].contains(Point(3, 3)), "the wide bay")

    def test_no_gap_closed_or_bay_filled_over_a_street_well_under_the_pads(self):
        # By the main station: a slip road 5 m down runs through the 4 m between two pads.
        pads = [(box(0, 0, 4, 4), 199.7), (box(5.5, 0, 9.5, 4), 199.7)]
        road = [(LineString([(4.75, -20), (4.75, 20)]), 0.6)]
        low = lambda xs, ys: np.full(len(xs), 194.3)  # noqa: E731
        apart = structures.joined_pads(pads, gap=structures.PAD_GAP, streets=road, ground=low)
        self.assertEqual(len(apart), 2, "the gap over the road stays open")
        self.assertFalse(any(p.contains(Point(4.75, 2)) for p, _ in apart))
        level = lambda xs, ys: np.full(len(xs), 199.5)  # noqa: E731
        self.assertEqual(len(structures.joined_pads(pads, gap=structures.PAD_GAP, streets=road, ground=level)), 1,
                         "a street at the pads' height doesn't keep them apart")
        # A bay over it the same.
        l_shape = box(0, 0, 5, 2).union(box(0, 2, 2, 5))
        self.assertTrue(structures.joined_pads([(l_shape, 199.7)], gap=structures.PAD_GAP)[0][0].contains(Point(2.5, 2.5)))
        road = [(LineString([(-5, 3), (15, 3)]), 0.5)]
        out = structures.joined_pads([(l_shape, 199.7)], gap=structures.PAD_GAP, streets=road, ground=low)
        self.assertFalse(out[0][0].contains(Point(2.5, 2.5)), "the bay over the road stays open")

    def test_the_street_s_own_pad_is_cut_out(self):
        out = structures.off_streets([(box(0, 0, 10, 2), 197.48)], [(box(6, -1, 12, 3), 197.36)])
        self.assertEqual(len(out), 1)
        self.assertFalse(out[0][0].contains(Point(8, 1)))
        self.assertTrue(out[0][0].contains(Point(3, 1)))


if __name__ == "__main__":
    unittest.main()
