"""road_model.accept: a change that fills a pit on a street is kept, one that lifts a
street into a plateau with a cliff at its end is put back."""
import unittest

import numpy as np

import road_model

G = 0.5  # m: the tile pass's grid
N = 200  # samples a side: 100 m


def street():
    """A flat street along x through the middle of the grid, 7 m wide."""
    return [(np.array([[2.0, 50.0], [98.0, 50.0]]), 3.5, 3.5, 7.0)]


def grid():
    y, x = np.mgrid[0:N, 0:N] * G
    return x, y


class Accept(unittest.TestCase):
    def test_filling_a_pit_is_kept(self):
        x, y = grid()
        before = np.where(np.abs(x - 50) < 8, -4.0, 0.0)  # a 4 m pit 16 m long
        after = np.zeros((N, N))
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G))
        self.assertEqual(refused, [])
        np.testing.assert_allclose(out, after)

    def test_a_plateau_with_a_cliff_is_put_back(self):
        x, y = grid()
        before = np.zeros((N, N))
        after = np.where((np.abs(x - 50) < 10) & (np.abs(y - 50) < 15), 6.0, 0.0)  # lifted 6 m
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G))
        self.assertEqual(len(refused), 1)
        np.testing.assert_allclose(out, before)

    def test_a_lean_is_put_back(self):
        x, y = grid()
        before = np.zeros((N, N))
        after = np.where(np.abs(x - 50) < 10, (y - 50) * 0.3, 0.0)  # leaning 30 % across
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G))
        self.assertEqual(len(refused), 1)
        self.assertEqual(refused[0][4], "lean")

    def test_a_change_off_the_streets_is_kept(self):
        x, y = grid()
        before = np.zeros((N, N))
        after = np.where((np.abs(x - 50) < 5) & (y > 80), 3.0, 0.0)  # 30 m from the street
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G))
        self.assertEqual(refused, [])


if __name__ == "__main__":
    unittest.main()
