"""Regression cases for terraces ending on a dry waterfront."""

import struct
import unittest

import numpy as np
import shapely as s

from terrain_shores import fit_shore, limit_slopes, terrace, tin_heights


class DryTerraces(unittest.TestCase):
    def setUp(self):
        self.tile = dict(box=[0., 0., 60., 60.], roads={})
        self.water = s.box(30., 0., 60., 60.)

    @staticmethod
    def flat(x, y):
        return np.full_like(x, 188.)

    def mesh(self, x, z, side):
        # A vertex on the lip has two different heights. Keep its
        # primary and extra values in the same order as tin.write.
        n = len(x)
        raw = bytearray(struct.pack('<4sHH5f4I', b'TIN1', 1, 0, *self.tile['box'], 180., n, len(z)-n, 0, 0))
        raw.extend(np.rint(np.array(x)/60*65535).astype('<u2').tobytes())
        raw.extend(np.array([25000]+[0]*(n-1), '<u2').tobytes())
        raw.extend(np.array(z[:n], '<u2').tobytes())
        raw.extend(bytes(side[:n]))
        raw.extend(bytes([0]*(n-1)+[len(z)-n]))
        raw.extend(np.array(z[n:], '<u2').tobytes())
        raw.extend(bytes(side[n:]))
        return tin_heights(raw, self.tile['box'])

    def test_false_crosswise_closure_on_a_level_cobbled_path(self):
        self.tile['roads']['sett'] = [[list(s.box(10., 0., 30., 60.).exterior.coords)]]
        mesh = self.mesh([12, 14, 16], [1130, 1170, 1180, 795], [0, 0, 0, 4])
        self.assertEqual(fit_shore(self.tile, self.water, mesh, self.flat, self.flat), 3)
        np.testing.assert_array_equal(mesh[4], [800, 800, 800])
        np.testing.assert_array_equal(mesh[5], [795])

    def test_unverified_water_edge_and_tile_seams_remain_unchanged(self):
        mesh = self.mesh([0, 29, 30], [1200, 1200, 1200, 725], [0, 0, 0, 1])
        fit_shore(self.tile, self.water, mesh, self.flat, self.flat)
        self.assertEqual(mesh[4][0], 1200)
        self.assertEqual(mesh[4][-1], 1200)
        self.assertEqual(mesh[5][0], 725)

    def test_a_paved_wharf_moves_only_the_dry_side_in_either_storage_order(self):
        tile = dict(self.tile, areas={'parking': [[list(s.box(10., 0., 30., 60.).exterior.coords)]]})
        for side in ([0, 1], [1, 0]):
            mesh = self.mesh([30], [725 if i else 1145 for i in side], side)
            self.assertEqual(fit_shore(tile, self.water, mesh, self.flat, self.flat), 1)
            np.testing.assert_array_equal(np.r_[mesh[4], mesh[5]], [725 if i else 800 for i in side])

    def test_verify_a_level_approach_and_clearance_above_water(self):
        paving = [list(s.box(10., 0., 30., 60.).exterior.coords)]
        tile = dict(self.tile, roads={'sett': [paving]})
        obstruction = [list(s.box(27., 21., 29., 23.).exterior.coords)]
        canopy = lambda x, y: np.full_like(x, 191.)
        for t, scan, view, water in [
                (tile, self.flat, canopy, 725),
                (tile, self.flat, self.flat, 795),
                (dict(tile, solid=[obstruction]), self.flat, self.flat, 725),
                (tile, lambda x, y: np.where(x < 27, 187., 188.), self.flat, 725),
                (tile, lambda x, y: np.full_like(x, np.nan), self.flat, 725),
                (tile, self.flat, lambda x, y: np.where(x > 28, 190., 188.), 725)]:
            mesh = self.mesh([30], [1180, water], [0, 1])
            self.assertEqual(fit_shore(t, self.water, mesh, scan, view), 0)
        multi = self.mesh([30], [1180, 820, 725], [0, 3, 1])
        self.assertEqual(fit_shore(tile, self.water, multi, self.flat, self.flat), 0)

    def test_local_occlusion_needs_exposed_paving_on_opposite_sides(self):
        paving = [list(s.box(10., 0., 30., 60.).exterior.coords)]
        tile = dict(self.tile, roads={'pavement': [paving]})
        for gap, expected in [(lambda x: abs(x-18.) < .8, 1), (lambda x: x > 17.9, 0)]:
            mesh = self.mesh([18], [1180], [0])
            view = lambda x, y: np.where(gap(x), 190., 188.)
            self.assertEqual(fit_shore(tile, self.water, mesh, self.flat, view), expected)

    def test_a_real_wall_can_be_offset_from_the_scan_pixel(self):
        # A 2 m offset leaves one scan source looking entirely at the
        # upper side of the wall. The outer ring still sees the foot.
        for z in [[1200, 800], [800, 1200]]:
            mesh = self.mesh([20], z, [0, 3])
            def high(x, y):
                return np.where(x < 21.55, 192., 188.)
            def low(x, y):
                return np.where(x < 18.45, 192., 188.)
            for source in [high, low]:
                self.assertEqual(fit_shore(self.tile, self.water, mesh, source, source), 0)

    def test_large_change_needs_a_visible_second_source(self):
        mesh = self.mesh([18], [1200], [0])
        canopy = lambda x, y: np.full_like(x, 209.)
        self.assertEqual(fit_shore(self.tile, self.water, mesh, self.flat, canopy), 0)
        self.assertEqual(mesh[4][0], 1200)

    def test_street_building_rail_flight_and_deck_are_protected(self):
        rings = [list(s.box(16., 0., 20., 60.).exterior.coords)]
        line = dict(hw='steps', width=2, pts=[[18., 0.], [18., 60.]])
        for overrides in [dict(roads=dict(road=[rings])), dict(walk=[line]), dict(solid=[rings]),
                          dict(rails=[line]), dict(structures=[dict(polys=[rings])]),
                          dict(flights=[dict(t=[[190., 16., 0., 20., 0., 20., 60., 16., 60.]])])]:
            with self.subTest(case=next(iter(overrides))):
                mesh = self.mesh([18], [1200], [0])
                self.assertEqual(fit_shore(dict(self.tile, **overrides), self.water, mesh, self.flat, self.flat), 0)

    def test_preserve_unsampled_and_steep_ground(self):
        xy = np.array([[0., 0.], [30., 40.]])
        _, weight, _ = terrace(xy, lambda x, y: np.where(x < 15, np.nan, 200+x), np.array([False, True]))
        np.testing.assert_array_equal(weight, [0., 0.])

    def test_one_side_cannot_drag_the_other_up_the_wall(self):
        xy = np.array([[0., 0.], [1., 0.], [2., 0.]])
        dz = limit_slopes(xy, np.array([0, 1, 2, 2]), np.array([0, 0, 0, 4]),
                          np.array([194., 194., 194., 187.]), np.array([0., -4., -4., 1.]))
        self.assertEqual(dz[0], 0.)
        np.testing.assert_allclose(dz[1:3], [-.615, -1.215], atol=.002)
        self.assertEqual(dz[3], 1.)


if __name__ == '__main__':
    unittest.main()
