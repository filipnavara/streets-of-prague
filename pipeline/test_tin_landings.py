import unittest

import numpy as np
from shapely.geometry import LineString, Point

from tin_tiles import fit_portals, fit_walks, held_ground


class TinLandings(unittest.TestCase):
    def test_portal_hump_needs_support_across_the_lane(self):
        road = LineString([(0, 0), (20, 0)])
        gx, gy = np.arange(21), np.arange(-5, 6)
        ground = lambda x, y: 190. + np.maximum(0., 3 - abs(x - 5))
        for wall in (False, True):
            new = ground(*np.meshgrid(gx, gy))
            scan = lambda x, y: np.where(((y > 0) & wall) | (y < -3), 195., 190.)
            lines = np.array([[5., 0, 193., 193., 0, 1]])
            fit_portals(new, lines, gx, gy, [road], scan, ground, np.zeros_like(new, bool))
            self.assertEqual(new[5, 5], 193. if wall else 190.)
            self.assertEqual(lines[0, 2], new[5, 5])
            self.assertEqual(new[0, 5], 193.)
            self.assertEqual(new[-1, 5], 193. if wall else 190.)

    def test_high_path_needs_a_surveyed_drop_and_leaves_the_lower_street_alone(self):
        path = [(LineString([(0, 0), (12, 0)]), 3)]
        gx, gy = np.arange(13), np.arange(-5, 6)
        for drop in (0., 4.):
            new = np.full((11, 13), 193.)
            fit_walks(new, np.empty((0, 6)), gx, gy, path,
                      lambda x, y: np.where(y < -2, 196. - drop, 196.),
                      lambda x, y: np.full_like(x, 193.), np.zeros_like(new, bool), steps=False)
            np.testing.assert_allclose(new[5], 196. if drop else 193.)
            np.testing.assert_allclose(new[1], 193.)

    def test_scanned_steps_cross_the_wall_on_both_sides_of_a_tile_seam(self):
        stairs = [(LineString([(0, 0), (12, 0)]), 3)]
        ground = lambda x, y: np.where(x < 6, 200., 204.)
        scan = lambda x, y: 200 + x / 3
        for start in [0, 6]:
            gx, gy = np.arange(start, start + 7), np.arange(-5, 6)
            new = ground(*np.meshgrid(gx, gy))
            lines = np.array([[6., 0, 200, 204, 0, 2], [6., 5, 200, 204, 0, 2]])
            fit_walks(new, lines, gx, gy, stairs, scan, ground, np.zeros_like(new, bool))
            np.testing.assert_allclose(new[5], scan(gx, 0))
            np.testing.assert_allclose(lines[:, 2:4], [[202, 202], [200, 204]])
            np.testing.assert_allclose(new[-1], ground(gx, 0))

    def test_stair_shoulders_preserve_the_upper_walk_and_the_lower_landing(self):
        steps = [(LineString([(0, 0), (12, 0)]), 3)]

        def scan(x, y):
            return np.where(y < -1, 200., np.where(y > 1, 204., 200. + x / 3))

        def ground(x, y):
            return np.where(x < 6, 200., 204.)

        for start in [0, 6]:
            gx, gy = np.arange(start, start + 7), np.arange(-3, 4)
            new = ground(*np.meshgrid(gx, gy))
            new[1], new[5] = 199., 205.
            lines = np.array([[6., -2, 200, 199, 0, 2], [6., 0, 200, 204, 0, 2],
                              [6., 2, 205, 204, 0, 2]])
            fit_walks(new, lines, gx, gy, steps, scan, ground, np.zeros_like(new, bool))
            at = 6 - start
            np.testing.assert_allclose(new[1:6, at], [200, 202, 202, 202, 204])
            np.testing.assert_allclose(lines[:, 2:4], [[200, 200], [202, 202], [204, 204]])

    def test_a_partial_side_scan_leaves_the_original_blend_and_water_intact(self):
        steps = [(LineString([(0, 0), (12, 0)]), 3)]
        gx, gy = np.arange(13), np.arange(-3, 4)
        new = np.full((7, 13), 200.)
        water = np.zeros_like(new, bool)
        water[1] = True
        fit_walks(new, np.empty((0, 6)), gx, gy, steps,
                  lambda x, y: np.where(y == 0, 200. + x / 3, np.nan),
                  lambda x, y: x * 0. + 200, water)
        np.testing.assert_allclose(new[[1, 3, 5, 6], 6], [200, 202, 202, 200 + 2 / 3])
        self.assertTrue(np.isfinite(new).all())

    def test_a_vertical_scan_face_is_not_a_stair_profile(self):
        stairs = [(LineString([(0, 0), (12, 0)]), 3)]
        new = np.full((5, 13), 200.)
        fit_walks(new, np.empty((0, 6)), np.arange(13), np.arange(5), stairs,
                      lambda x, y: np.where(x < 6, 200., 204.), lambda x, y: x * 0 + 200, new == 0)
        self.assertTrue((new == 200).all())

    def test_internal_bridge_landing_holds_all_lanes_at_its_new_position(self):
        tile = dict(drive=[dict(u="a", v="b", pts=[[0, 0], [40, 0]], width=12, levels=[[0, 1], [11, 0]])])
        result = held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        landing = result["landings"]
        self.assertTrue(landing.contains(Point(14, 4)), "the outside lane meets the deck too")
        self.assertTrue(landing.contains(Point(14, -4)))
        self.assertFalse(landing.contains(Point(19, 0)), "the held approach ends after its landing")
        self.assertFalse(landing.contains(Point(2, 0)), "the old endpoint is no longer the landing")

    def test_internal_tunnel_transition_is_not_a_bridge_landing(self):
        tile = dict(drive=[dict(u="a", v="b", pts=[[0, 0], [40, 0]], width=12, levels=[[0, -1], [11, 0]])])
        result = held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertIsNone(result["landings"])

    def test_street_over_a_cutting_is_not_held_at_its_deck_ends(self):
        tile = dict(drive=[dict(u="a", v="b", pts=[[0, 0], [40, 0]], width=12, levels=[[0, 0], [6, 1], [30, 0]], overCutting=True)])
        result = held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertIsNone(result["landings"])

    def test_a_tracks_deck_over_a_footways_cutting_holds_nothing_round_it(self):
        # Mezi Vodami: the tram's deck over the footway's underpass, a path beside it.
        deck = [[-2, -6], [-2, 6]]
        tile = dict(structures=[dict(kind="bridge", level=1, polys=[[[[-4, -6], [0, -6], [0, 6], [-4, 6], [-4, -6]]]])],
                    walk=[dict(u="a", v="b", pts=[[-6, -20], [-6, 20]], width=3)])
        held = held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertTrue(held["middles"].contains(Point(-6, 0)), "a bridge holds the path beside it")
        tile["deckRails"] = [dict(level=1, pts=deck, cut=True)]
        held = held_ground(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertTrue(held["middles"] is None or not held["middles"].contains(Point(-6, 0)))
        self.assertTrue(held["decks"].contains(Point(-2, 0)), "it is still a deck over the ground")

class FootwayCutting(unittest.TestCase):
    def test_faces_and_floor_of_a_footways_cutting_under_a_tracks_deck(self):
        # Mezi Vodami: the footway along y = 0, 3 m wide, through an embankment 3.9 m high
        # between x = -6 and 6, its cutting 5 m wide, a hump on its floor the scan hasn't.
        import numpy as np
        import tin_tiles
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        bank = (np.abs(X) <= 6) & (np.abs(Y) > 2.5)
        new = np.where(bank, 194.2, 190.3) + np.where((np.abs(X) < 1) & (np.abs(Y) < 2.5), 1.3, 0)
        scan = np.where(bank, 194.2, 190.2)
        got, rows = tin_tiles.path_cuttings(new, gx, gy, [(np.array([[-5.0, 0.0], [5.0, 0.0]]), 3.0)], scan, np.zeros(new.shape, np.uint8))
        self.assertLess(got[(np.abs(X) < 1) & (np.abs(Y) < 2)].max(), 190.31, "the floor the scan's")
        self.assertEqual(len(rows), 4, "a top and a foot along each face")
        for r in rows:
            self.assertAlmostEqual(float(np.abs(r[:, 1]).mean()), 2.75, delta=0.3)  # (between the samples at 2.5 and 3)
            self.assertLess(r[:, 0].min(), -5.0)
            self.assertGreater(r[:, 0].max(), 5.0)
            self.assertLess(r[:, 0].max() - r[:, 0].min(), 13.5, "no further than the embankment")
            top = np.abs(r[:, 1]).mean() > 2.75
            self.assertAlmostEqual(float(np.median(r[:, 2])), 194.2 if top else 190.2, delta=0.15)

    def test_none_beside_a_terraces_outline(self):
        # (The east end at Mezi Vodami: the floor a terrace of its own, its edge an outline.)
        import numpy as np
        import tin_tiles
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        bank = (np.abs(X) <= 6) & (np.abs(Y) > 2.5)
        new = np.where(bank, 194.2, 190.3)
        side = np.where(~bank & (X > 0), 7, 0).astype(np.uint8)
        edge = np.c_[np.arange(0, 6.01, 0.5), np.full(13, 2.75), np.full(13, 190.3), np.full(13, 194.2), np.full(13, 7), np.zeros(13)]
        _, rows = tin_tiles.path_cuttings(new, gx, gy, [(np.array([[-5.0, 0.0], [5.0, 0.0]]), 3.0)], None, side, edge)
        north = [r for r in rows if r[:, 1].mean() > 0]
        self.assertTrue(north)
        self.assertTrue(all(r[:, 0].max() < 0 for r in north), "the face along the outline keeps the outline alone")
