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

    def test_a_small_ripple_is_put_back_where_it_harms(self):
        """Changes under PATCH are judged too: a 4 m ripple of 0.049 m and one of 0.14 m
        each make a street wave; the ripple is put back there, and a smooth small rise
        40 m away on the same street is kept."""
        x, y = grid()
        for amp in (0.049, 0.14):
            before = np.zeros((N, N))
            ripple = np.where(np.abs(x - 25) < 6, amp * np.cos(2 * np.pi * x / 4), 0.0)
            rise = np.where(np.abs(x - 75) < 15, 0.1 * np.cos(np.pi * (x - 75) / 30) ** 2, 0.0)
            after = before + ripple + rise
            out, refused, back = road_model.accept(before, after, street(), (0.0, 0.0, G, G))
            self.assertEqual(refused, [])
            self.assertLess(np.abs(out - before)[96:105, 30:70].max(), 0.01, amp)  # the ripple on the carriageway: back
            np.testing.assert_allclose(out[90:110, 140:160], after[90:110, 140:160])  # the rise: kept

    def test_a_neighbours_refusal_puts_back_small_change(self):
        x, y = grid()
        before = np.zeros((N, N))
        after = np.where(np.abs(x - 50) < 20, 0.1, 0.0)
        forced = np.zeros((N, N), bool)
        forced[:, 90:110] = True
        out, _, back = road_model.accept(before, after, street(), (0.0, 0.0, G, G), forced=forced)
        np.testing.assert_allclose(out[:, 90:110], 0.0)

    def test_a_neighbours_small_change_put_back_takes_no_patch(self):
        """`forced_small` puts back the small change there only: a patch it touches stays."""
        x, y = grid()
        before = np.where(np.abs(x - 50) < 8, -4.0, 0.0)  # the pit a patch fills
        after = np.zeros((N, N))
        forced = np.zeros((N, N), bool)
        forced[100, 100] = True
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G), forced_small=forced)
        self.assertEqual(refused, [])
        np.testing.assert_allclose(out, after)

    def test_its_own_refusals_again_change_nothing(self):
        """A tile given back what it put back last round puts back the same, no more: the
        seam rounds settle (with the fade round the small change read as put back, they grew
        a cell and a half a round; council #11)."""
        x, y = grid()
        before = np.zeros((N, N))
        ripple = np.where(np.abs(x - 25) < 6, 0.14 * np.cos(2 * np.pi * x / 4), 0.0)
        plateau = np.where(np.abs(x - 70) < 6, 2.0, 0.0)  # a cliff each side: refused
        after = before + ripple + plateau
        info = {}
        out, refused, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G), info=info)
        self.assertTrue(info["whole"].any() and info["gone"].any())
        again = {}
        out2, _, _ = road_model.accept(before, after, street(), (0.0, 0.0, G, G), info=again,
                                       forced=info["whole"], forced_small=info["gone"])
        np.testing.assert_array_equal(again["whole"], info["whole"])
        np.testing.assert_array_equal(again["gone"], info["gone"])
        np.testing.assert_allclose(out2, out)


class Seen(unittest.TestCase):
    def test_change_fades_far_from_what_was_measured(self):
        """`fade`: whole within SEEN_NEAR of a measured cell, none past SEEN_NEAR + SEEN_FADE."""
        which = np.zeros((60, 60), np.uint8)
        which[:, :5] = 1
        f = road_model.fade(which)
        self.assertEqual(f[30, 8], 1.0)
        self.assertEqual(f[30, 40], 0.0)
        self.assertTrue(0 < f[30, 16] < 1)


if __name__ == "__main__":
    unittest.main()
