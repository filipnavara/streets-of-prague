"""structures.to_wall: a bridge outline with no street on it that the map ends short of the
wall it comes off is carried on to that wall. The tram's bridge by Mezi Vodami ended 1.5 m in
front of its ramp, the street 6.5 m down between them, and its trams ran down into the gap
(December 2026)."""
import unittest

import numpy as np
from shapely import STRtree
from shapely.geometry import Point, box

import structures

DECK = 201.4
RAMP = box(-2, 31.5, 10, 60)  # the ramp's terrace, its end wall 1.5 m past the deck's end at y = 30


def ground(top):
    def at(xs, ys):
        xs, ys = np.asarray(xs, float), np.asarray(ys, float)
        return np.where((ys >= 31.5) & (xs >= -2) & (xs <= 10), top, 195.0)
    return at


def deck(xs, ys):
    return np.full(np.shape(xs), DECK)


def carried(top, ramp=RAMP):
    poly = box(0, 0, 8, 30)
    return structures.to_wall(poly, deck, ground(top), np.array([0.0, 1.0]), ([ramp], STRtree([ramp])))


class ToWall(unittest.TestCase):
    def test_the_deck_reaches_the_ramps_end_wall(self):
        out = carried(201.2)
        for x in (0.5, 4.0, 7.5):
            self.assertTrue(out.contains(Point(x, 31.0)), f"the gap at x = {x}")
        self.assertLess(out.bounds[3], 32.0, "no further than a little onto the ramp's top")
        self.assertGreater(out.bounds[1], -0.01, "the other end, over the street, stays")

    def test_a_wall_whose_top_is_far_off_the_decks_height_is_not_its(self):
        self.assertTrue(carried(198.0).equals(box(0, 0, 8, 30)))

    def test_a_wall_too_far_away_is_not_its(self):
        far = box(-2, 30 + structures.WALL_REACH + 1, 10, 60)
        self.assertTrue(carried(201.2, far).equals(box(0, 0, 8, 30)))

    def test_the_scans_give_the_walls_top_where_the_lattice_reads_it_low(self):
        # The lattice put the ramp's top by its end at 195.8 m, the scans at 200.7 m.
        def scan(xs, ys):
            ys = np.asarray(ys, float)
            return np.where(ys >= 31.5, 201.2, np.nan)
        poly = box(0, 0, 8, 30)
        low = structures.to_wall(poly, deck, ground(196.0), np.array([0.0, 1.0]), ([RAMP], STRtree([RAMP])))
        self.assertTrue(low.equals(poly), "(the lattice alone)")
        out = structures.to_wall(poly, deck, ground(196.0), np.array([0.0, 1.0]), ([RAMP], STRtree([RAMP])), scan)
        self.assertTrue(out.contains(Point(4.0, 31.0)))
        blind = structures.to_wall(poly, deck, ground(196.0), np.array([0.0, 1.0]), ([RAMP], STRtree([RAMP])),
                                   lambda xs, ys: np.full(np.shape(xs), np.nan))
        self.assertTrue(blind.equals(poly), "too little seen: the lattice")

    def test_without_terraces_nothing_changes(self):
        poly = box(0, 0, 8, 30)
        self.assertIs(structures.to_wall(poly, deck, ground(201.2), np.array([0.0, 1.0]), None), poly)


if __name__ == "__main__":
    unittest.main()
