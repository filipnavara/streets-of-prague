"""build_cache.Eta: time left by items, or by work when the items' sizes are known."""

import unittest
from unittest.mock import patch

import build_cache


class EtaTest(unittest.TestCase):
    def left(self, eta, at, *args):
        with patch.object(build_cache.time, "monotonic", return_value=at):
            return eta(*args)

    def test_by_items(self):
        with patch.object(build_cache.time, "monotonic", return_value=0.0):
            eta = build_cache.Eta(10)
        self.assertEqual(self.left(eta, 5.0, 1), "")  # too early to say
        # 5 of 10 items in 10 min: 10 min more.
        self.assertIn("about 10 min left", self.left(eta, 600.0, 5))

    def test_by_work(self):
        with patch.object(build_cache.time, "monotonic", return_value=0.0):
            eta = build_cache.Eta(10, work=100.0)
        # The heavy items first: 5 of 10 items, but 80 of 100 units, in 16 min: 4 min more.
        self.assertIn("about 4 min left", self.left(eta, 960.0, 5, 80.0))

    def test_no_work_known_counts_items(self):
        with patch.object(build_cache.time, "monotonic", return_value=0.0):
            eta = build_cache.Eta(10, work=0)
        self.assertIn("about 10 min left", self.left(eta, 600.0, 5, 0))


if __name__ == "__main__":
    unittest.main()
