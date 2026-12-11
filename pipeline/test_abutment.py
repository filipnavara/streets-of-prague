"""How far the street's last metres before a bridge are brought up to it
(structures.abutment): out to where the ground comes within STEP of the street, not just
past the steepest rise. The D0's north-east end at Řepy comes off its bridge 6 m over a
slope that reaches the street 9 m on, and the street dipped 3 m into it."""
import unittest

import numpy as np

from structures import abutment


class Abutment(unittest.TestCase):
    def test_a_slope_up_to_the_street(self):
        # The ground climbs evenly from 332.5 at the end to 338.6 at 10 m and stays there.
        ground = lambda xs, ys: np.minimum(332.5 + 0.61 * np.asarray(xs, float), 338.6)  # noqa: E731
        height, far = abutment(ground, (0.0, 0.0), (1.0, 0.0), 332.5)
        self.assertAlmostEqual(height, 338.6)
        self.assertGreaterEqual(far, 9.0)

    def test_a_wall(self):
        # A quay wall 3 m on: the street is up there from the wall's edge.
        ground = lambda xs, ys: np.where(np.asarray(xs, float) < 3.0, 330.0, 336.0)  # noqa: E731
        height, far = abutment(ground, (0.0, 0.0), (1.0, 0.0), 330.0)
        self.assertEqual(height, 336.0)
        self.assertLessEqual(far, 4.0)

    def test_level_ground(self):
        ground = lambda xs, ys: np.full(len(xs), 336.0)  # noqa: E731
        self.assertEqual(abutment(ground, (0.0, 0.0), (1.0, 0.0), 336.0), (336.0, 0.0))


class Ramp(unittest.TestCase):
    """A car street's bridge drawn short of an abutment the terrain has as a ramp
    (structures.abutment_ramp): Spojovací over Čuprova, 199.2 m to 205.4 m in 14 m."""
    # (Every 2 m, as the terrain's lattice has it: no 2 m of it rise a metre.)
    SPOJOVACI = [199.2, 199.7, 200.4, 201.2, 202.1, 203.0, 203.9, 204.7, 205.3, 205.6, 205.7, 205.7, 205.6, 205.7, 205.7, 205.6, 205.6, 205.5, 205.5, 205.4]

    def ground(self, xs, ys):
        return np.interp(np.asarray(xs, float), np.arange(len(self.SPOJOVACI)) * 2.0, self.SPOJOVACI)

    def test_the_street_on_its_embankment_past_the_ramp(self):
        self.assertEqual(abutment(self.ground, (0.0, 0.0), (1.0, 0.0), 199.2), (199.2, 0.0))  # (no step in it)
        height, far = abutment(self.ground, (0.0, 0.0), (1.0, 0.0), 199.2, ramp=lambda h: True)
        self.assertAlmostEqual(height, 205.5, delta=0.3)
        self.assertTrue(12.0 <= far <= 18.0, far)

    def test_no_deck_of_iprs_at_that_height_over_the_end(self):
        self.assertEqual(abutment(self.ground, (0.0, 0.0), (1.0, 0.0), 199.2, ramp=lambda h: False), (199.2, 0.0))

    def test_a_steep_street_is_no_ramp(self):
        hill = lambda xs, ys: 200.0 + 0.12 * np.asarray(xs, float)  # noqa: E731
        self.assertEqual(abutment(hill, (0.0, 0.0), (1.0, 0.0), 200.0, ramp=lambda h: True), (200.0, 0.0))

    def test_a_ramp_that_never_levels_off_is_a_hillside(self):
        slope = lambda xs, ys: 200.0 + 0.3 * np.asarray(xs, float)  # noqa: E731
        self.assertEqual(abutment(slope, (0.0, 0.0), (1.0, 0.0), 200.0, ramp=lambda h: True), (200.0, 0.0))


if __name__ == "__main__":
    unittest.main()
