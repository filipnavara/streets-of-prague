"""A tram's track settled where its levels left a step in it (structures.settle_levels)."""
import math
import unittest

from structures import settle_levels, settle_tracks


def line(n, step=4.0):
    """n pieces of `step` metres along x."""
    return [((k * step, 0.0), ((k + 1) * step, 0.0)) for k in range(n)]


def heights(ground, decks):
    """`ground(x)`; `decks` {level: (x0, x1, h(x))}: each level only between x0 and x1."""
    def height(level, x, y):
        if level == 0:
            return ground(x)
        x0, x1, h = decks[level]
        return h(x) if x0 <= x <= x1 else math.nan
    return height


class SettleTests(unittest.TestCase):
    def test_a_tram_crossing_under_a_flyover_is_on_the_ground(self):
        # (Těšnov: three pieces on a flyover 7 m up, the street flat under it.)
        levels = [0] * 5 + [2] * 3 + [0] * 5
        height = heights(lambda x: 188.0, {2: (10, 40, lambda x: 195.0)})
        self.assertEqual(settle_levels(line(13), levels, height), [0] * 13)

    def test_a_gap_in_a_deck_is_on_the_deck(self):
        # (Štvanice: the street on Hlávkův most taken for one on the ground under it.)
        levels = [1] * 6 + [0] * 4 + [1] * 6
        height = heights(lambda x: 86.0, {1: (0, 64, lambda x: 92.0 + 0.01 * x)})
        self.assertEqual(settle_levels(line(16), levels, height), [1] * 16)

    def test_a_bridge_that_meets_the_ground_stays(self):
        levels = [0] * 4 + [1] * 5 + [0] * 4
        ground = lambda x: 10.0 if x <= 16 or x >= 36 else 4.0
        height = heights(ground, {1: (14, 38, lambda x: 10.0)})
        self.assertEqual(settle_levels(line(13), levels, height), levels)

    def test_no_ground_under_a_deck_but_a_dip(self):
        # Ends that step, but the ground under the deck falls away: a tram can't run there.
        levels = [0] * 4 + [1] * 5 + [0] * 4
        ground = lambda x: 10.0 if x <= 16 or x >= 36 else 10.0 - 3 * min(x - 16, 36 - x)
        height = heights(ground, {1: (14, 38, lambda x: 13.0)})
        self.assertEqual(settle_levels(line(13), levels, height), levels)

    def test_a_long_deck_run_out_to_the_tile_s_edge_stays(self):
        # (The foot of the ramp up to Barrandov: the deck goes on in the next tile.)
        levels = [1] * 13 + [0] * 4
        height = heights(lambda x: 196.0, {1: (0, 80, lambda x: 211.0)})
        self.assertEqual(settle_levels(line(17), levels, height, after=[0]), levels)

    def test_a_short_one_doesn_t(self):
        levels = [1] * 6 + [0] * 8
        height = heights(lambda x: 237.8, {1: (0, 30, lambda x: 248.0)})
        self.assertEqual(settle_levels(line(14), levels, height), [0] * 14)

    def test_inside_runs_settle_before_one_out_to_the_edge(self):
        # A short deck run out to the edge, a gap, then the deck: the gap closes.
        levels = [1] * 5 + [0] * 6 + [1] * 10
        height = heights(lambda x: 100.0, {1: (0, 90, lambda x: 110.0)})
        self.assertEqual(settle_levels(line(21), levels, height), [1] * 21)

    def test_two_decks_end_to_end_come_down_as_one(self):
        # (Under Barrandovský most's ramps: a piece on one level, the rest on another.)
        levels = [0] * 5 + [1] + [2] * 6 + [0] * 5
        height = heights(lambda x: 194.4, {1: (18, 26, lambda x: 201.7), 2: (20, 48, lambda x: 202.7)})
        self.assertEqual(settle_levels(line(17), levels, height), [0] * 17)

    def test_a_level_s_outline_short_of_a_piece_s_end_reads_a_piece_in(self):
        levels = [0] * 5 + [1] * 2 + [0] * 5
        height = heights(lambda x: 194.4, {1: (22, 26, lambda x: 201.5)})
        self.assertEqual(settle_levels(line(12), levels, height), [0] * 12)


class TrackTests(unittest.TestCase):
    def test_a_track_s_end_is_held_by_the_one_it_meets(self):
        # Libeň: a track on a deck 25 m up meets one on the ground. Settled alone, its short
        # ground run at that end went up onto the deck, and the step moved to the junction.
        height = heights(lambda x: 200.0, {1: (-1, 400, lambda x: 225.0)})
        a = [(p, q, None) for p, q in line(30)]
        b = [((120.0, 0.0), (124.0, 0.0), None), ((124.0, 0.0), (128.0, 0.0), None)]
        tracks = [(a, [1] * 24 + [0] * 6), (b, [0, 0])]
        settle_tracks(tracks, height)
        self.assertEqual(tracks[0][1], [1] * 24 + [0] * 6)

    def test_and_by_one_it_meets_partway_along(self):
        height = heights(lambda x: 194.4, {1: (18, 26, lambda x: 201.5)})
        a = [(p, q, None) for p, q in line(12)]
        branch = [((20.0, 0.0), (22.0, 10.0), None)]  # (off a's piece boundary at x = 20)
        tracks = [(branch, [0]), (a, [0] * 5 + [1] * 2 + [0] * 5)]
        settle_tracks(tracks, height)
        self.assertEqual(tracks[1][1], [0] * 12)


if __name__ == "__main__":
    unittest.main()
