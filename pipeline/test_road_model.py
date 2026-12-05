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
        after = np.where(np.abs(x - 50) < 45, (y - 50) * 0.3, 0.0)  # leaning 30 % across, end to end
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G))
        self.assertEqual(len(refused), 1)
        self.assertEqual(refused[0][4], "lean")

    def test_a_step_at_the_kerb_of_a_wide_road_is_put_back(self):
        """A 30 m road: the step is at its kerb, 13 m from its middle (the council's case)."""
        x, y = grid()
        before = np.zeros((N, N))
        after = np.where((np.abs(x - 50) < 8) & (y > 61) & (y < 70), 6.0, 0.0)
        wide = [(np.array([[2.0, 50.0], [98.0, 50.0]]), 15.0, 15.0, 30.0)]
        out, refused, _ = road_model.accept(before, after, wide, (0.0, 0.0, G, G))
        self.assertEqual(len(refused), 1)
        np.testing.assert_allclose(out, before)

    def test_only_the_patch_that_harms_is_put_back(self):
        """Two patches 10 m apart on one street: a filled pit is kept, a hump beside it isn't."""
        x, y = grid()
        before = np.where(np.abs(x - 30) < 4, -3.0, 0.0)
        after = np.where(np.abs(x - 60) < 3, 2.0, 0.0)  # the pit filled, a 2 m hump made
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G))
        self.assertEqual(len(refused), 1)
        np.testing.assert_allclose(out[:, x[0] < 45], after[:, x[0] < 45])
        np.testing.assert_allclose(out[:, x[0] > 50], before[:, x[0] > 50])

    def test_a_neighbours_refusal_is_put_back(self):
        x, y = grid()
        before = np.where(np.abs(x - 50) < 8, -4.0, 0.0)
        after = np.zeros((N, N))
        forced = np.zeros((N, N), bool)
        forced[100, 100] = True
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G), forced=forced)
        self.assertEqual(refused[0][4], "seam")
        np.testing.assert_allclose(out, before)

    def test_a_change_at_a_decks_end_is_put_back(self):
        """The deck's end stays at the ground's old height: lifting the ground under it opens a step."""
        x, y = grid()
        before = np.zeros((N, N))
        after = np.where(np.abs(x - 80) < 15, 1.0, 0.0) * np.clip((x - 65) / 15, 0, 1)  # a 1 m ramp up
        out, refused, _ = road_model.accept(before, after, [], (0.0, 0.0, G, G), joins=[(80.0, 50.0)])
        self.assertEqual(refused[0][4], "deckJoin")
        np.testing.assert_allclose(out, before)

    def test_a_street_lifted_to_its_decks_end_is_kept(self):
        """The deck's end is 1 m over the ground (sunk ground): lifting the street to it closes the join."""
        x, y = grid()
        before = np.zeros((N, N))
        after = np.where(np.abs(x - 80) < 15, 1.0, 0.0) * np.clip((x - 65) / 15, 0, 1)
        out, refused, _ = road_model.accept(before, after, [], (0.0, 0.0, G, G), joins=[(80.0, 50.0, [1.0, 9.0])])
        self.assertEqual(refused, [])

    def test_a_change_off_the_streets_is_kept(self):
        x, y = grid()
        before = np.zeros((N, N))
        after = np.where((np.abs(x - 50) < 5) & (y > 80), 3.0, 0.0)  # 30 m from the street
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G))
        self.assertEqual(refused, [])


if __name__ == "__main__":
    unittest.main()
