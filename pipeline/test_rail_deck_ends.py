"""A railway deck carried on along its tracks to where its embankment meets it
(structures.rail_deck_ends): west of Balabenka the yard's deck ended over the slope down
to the street under it, the ground a metre lower 2 m on and at the deck's height 6 m on,
and the tracks stepped there under the deck's parapet."""
import unittest

import numpy as np
import shapely
from shapely.geometry import LineString, Point, box

import structures


class Deck:
    def __init__(self, shape, h, tracks=()):
        self.kind, self.level, self.shape, self.tracks = "bridge", 1, shape, list(tracks)
        self.height = lambda xs, ys: np.full(len(xs), h)


def slope(meets):
    """The ground: 28 m (the deck's height) from x = `meets` on, falling 1 m in 4 m before it."""
    def ground(xs, ys):
        xs = np.asarray(xs, float)
        return np.where(xs >= meets, 28.0, 28.0 - (meets - xs) / 4)
    return ground


def lines(*ls):
    ls = list(ls)
    return ls, shapely.STRtree(ls)


class RailDeckEndTests(unittest.TestCase):
    def test_carried_on_along_its_tracks_to_the_embankment(self):
        deck = Deck(box(0, -10, 20, 10), 28.0)
        tracks = lines(LineString([(-30, -2), (60, -2)]), LineString([(-30, 2.5), (60, 2.5)]))
        self.assertEqual(structures.rail_deck_ends([deck], slope(26), tracks), 2)
        # (Out to where the ground comes within RAIL_DECK_MEET of it, 24.8 m, and a metre on.)
        self.assertTrue(deck.shape.contains(Point(25, -2)))
        self.assertFalse(deck.shape.contains(Point(28, -2)))
        self.assertTrue(deck.shape.contains(Point(23, 0.25)))  # (one end, between the tracks too)
        self.assertFalse(deck.shape.contains(Point(-1, 0)))  # (the other end met it already)

    def test_the_deck_s_own_tracks_go_with_it(self):
        own = LineString([(0, 0), (20, 0)])
        deck = Deck(box(0, -10, 20, 10), 28.0, [own])
        structures.rail_deck_ends([deck], slope(26), lines(LineString([(-30, 0), (60, 0)])))
        self.assertGreater(max(x for t in deck.tracks for x, _ in t.coords), 25)

    def test_not_where_the_ground_never_meets_it(self):
        # (A track that passes under a bridge, or runs down off a viaduct.)
        deck = Deck(box(0, -10, 20, 10), 34.0)
        self.assertEqual(structures.rail_deck_ends([deck], slope(26), lines(LineString([(-30, 0), (60, 0)]))), 0)
        self.assertEqual(deck.shape, box(0, -10, 20, 10))

    def test_not_onto_another_bridge(self):
        deck, next_one = Deck(box(0, -10, 20, 10), 28.0), Deck(box(22, -10, 40, 10), 28.0)
        self.assertEqual(structures.rail_deck_ends([deck, next_one], slope(26), lines(LineString([(-30, 0), (60, 0)]))), 0)

    def test_a_deck_in_two_parts(self):
        # (Pieces may be MultiPolygons: praha's build stopped on one.)
        deck = Deck(shapely.MultiPolygon([box(0, -10, 20, 10), box(-40, -10, -35, 10)]), 28.0)
        self.assertEqual(structures.rail_deck_ends([deck], slope(26), lines(LineString([(-30, 0), (60, 0)]))), 1)
        self.assertTrue(deck.shape.contains(Point(25, 0)))


if __name__ == "__main__":
    unittest.main()
