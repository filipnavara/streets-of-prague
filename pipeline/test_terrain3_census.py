"""The census's tile sets as the fixture holds them: gate G1's fresh and wide tiles beside the 300."""
import collections
import unittest

from terrain3.spikes import census as C


class Sets(unittest.TestCase):
    def test_scaled_keeps_the_proportions(self):
        self.assertEqual(C.scaled(300), C.QUOTA)
        for n in (60, 100):
            q = C.scaled(n)
            self.assertEqual(sum(q.values()), n)
            for s, v in q.items():
                self.assertLess(abs(v - C.QUOTA[s] * n / 300), 1)

    def test_fresh_tiles_are_new(self):
        census, fresh = C.tiles("census"), C.tiles("g1")
        self.assertEqual(len(census), 300)
        self.assertEqual(len(fresh), C.FRESH)
        self.assertEqual({m for *_, m in census + fresh}, {C.AROUND})
        keys = [k for k, *_ in fresh]
        self.assertEqual(len(set(keys)), len(keys))
        self.assertFalse(set(keys) & {k for k, *_ in census})
        self.assertFalse({tuple(map(int, k.split("_"))) for k in keys} & C.R1)
        self.assertEqual(dict(collections.Counter(s for _, s, _ in fresh)), C.scaled(C.FRESH))

    def test_wide_tiles_are_census_tiles_at_their_margin(self):
        census = {(k, s) for k, s, _ in C.tiles("census")}
        wide = C.tiles("g1wide")
        self.assertEqual(len(wide), C.WIDE_TILES)
        self.assertTrue({(k, s) for k, s, _ in wide} <= census)
        self.assertEqual({m for *_, m in wide}, {C.WIDE})


if __name__ == "__main__":
    unittest.main()
