"""A railway OSM doesn't tag as on a bridge, beside one it does (structures.OnLevels.rails)."""
import unittest

import structures

OUTLINE = [[[0.0, -6.0], [200.0, -6.0], [200.0, 6.0], [0.0, 6.0]]]
VIADUCT = [[0.0, 0.0], [200.0, 0.0]]
UNDER = [[0.0, 0.6], [200.0, 0.6]]  # (on the ground under it, 0.6 m beside its track in plan)


def levels(tracks):
    tiles = {"0_0": [{"kind": "bridge", "level": 1, "polys": [OUTLINE]}]}
    return structures.OnLevels([], tiles, [{"level": 1, "pts": VIADUCT}] if tracks else [])


class UntaggedTests(unittest.TestCase):
    def test_an_untagged_track_beside_the_bridges_tagged_one_is_under_it(self):
        rails = [{"kind": "rail", "bridge": True, "pts": VIADUCT}, {"kind": "rail", "pts": UNDER}]
        got = levels(True).rails("0_0", rails, kind="rail")
        self.assertEqual([(s["level"], s["pts"][0], s["pts"][-1]) for s in got], [(1, VIADUCT[0], VIADUCT[1])])

    def test_with_no_tags_in_the_map_both_are_the_bridges(self):
        rails = [{"kind": "rail", "pts": VIADUCT}, {"kind": "rail", "pts": UNDER}]
        self.assertEqual(len(levels(True).rails("0_0", rails, kind="rail")), 2)

    def test_an_untagged_track_far_from_any_tagged_one_stays_on_its_bridge(self):
        rails = [{"kind": "rail", "bridge": True, "pts": [[0.0, 500.0], [200.0, 500.0]]}, {"kind": "rail", "pts": VIADUCT}]
        got = levels(True).rails("0_0", rails, kind="rail")
        self.assertEqual([s["level"] for s in got], [1])


if __name__ == "__main__":
    unittest.main()
