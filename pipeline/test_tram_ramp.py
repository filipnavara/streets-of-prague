"""Which stretches of a tram track are on a bridge's deck (structures.OnLevels.rails)."""
import math
import unittest

from shapely.geometry import box

import structures


class TramsOnTheirRampTests(unittest.TestCase):
    """A tram on its ramp stays on the deck where a path on the ground crosses under it (the
    ramp up to Barrandov had a few metres of both tracks laid 20–29 m down at each path), and
    is under a deck where it runs along a street on the ground."""

    def levels(self):
        tiles = {"0_0": [{"kind": "bridge", "level": 1, "polys": [[list(box(0, -5, 200, 5).exterior.coords)]]}]}
        return structures.OnLevels([{"kind": "bridge", "level": 1, "pts": [[0.0, 2.0], [200.0, 2.0]]}], tiles)

    def stretches(self, roads):
        return self.levels().rails("0_0", [{"kind": "tram", "pts": [[0.0, 0.0], [200.0, 0.0]]}], roads)

    def test_a_path_crossing_under_leaves_the_track_on_the_deck(self):
        path = [list(box(98, -20, 102, 20).exterior.coords)]
        out = self.stretches({"pavement_asphalt": [path], "bridge": []})
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["level"], 1)
        self.assertLess(out[0]["pts"][0][0], 5)
        self.assertGreater(out[0]["pts"][-1][0], 195)

    def test_a_street_the_track_runs_in_puts_it_under_the_deck(self):
        street = [list(box(120, -3, 160, 3).exterior.coords)]
        out = self.stretches({"road": [street], "bridge": []})
        self.assertEqual(len(out), 2)
        on_deck = sum(math.dist(a, b) for r in out for a, b in zip(r["pts"], r["pts"][1:]))
        self.assertLess(on_deck, 170)

    def test_a_street_run_cut_by_the_tile_s_edge_still_counts(self):
        street = [list(box(-10, -3, 8, 3).exterior.coords)]
        out = self.stretches({"road": [street], "bridge": []})
        self.assertGreater(min(r["pts"][0][0] for r in out), 6)

    def test_a_track_tagged_as_on_a_bridge_stays_on_it_over_the_streets_under_it(self):
        # The tram over Mezi Vodami: the street and its footways under the deck cover the
        # track along its whole span, and the street on the ground had taken it down.
        under = [list(box(-10, -20, 210, 20).exterior.coords)]
        out = self.levels().rails("0_0", [{"kind": "tram", "pts": [[0.0, 0.0], [200.0, 0.0]], "bridge": True}],
                                  {"road": [under], "pavement": [under], "bridge": []})
        self.assertEqual([r["level"] for r in out], [1])
        self.assertEqual(self.stretches({"road": [under], "bridge": []}), [])


if __name__ == "__main__":
    unittest.main()
