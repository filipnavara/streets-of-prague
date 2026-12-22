"""Open and covered halves of pedestrian passages must meet on the correct floor."""

import unittest
from unittest.mock import patch

import numpy as np
import shapely as s
from terrain_edges import polygons, rings
from terrain_pedestrian_tunnels import exposed_landing, fit_canopies, fit_landings, open_links


class Grid:
    def tile_of(self, x, y):
        return int(x >= 0), 0


def walk(u, v, x, y, level=0):
    return dict(id=str(u), u=u, v=v, pts=[[x, 0], [y, 0]], width=3, hw='footway', level=level)


def bare(x, y):
    return x * 0 + 202


def photo(x, y):
    return np.where((x > 3) & (x < 10), 202., 206.)


class TunnelPathTests(unittest.TestCase):
    def setUp(self):
        self.open = walk(1, 2, 1.8, 12)
        self.ways = [self.open, walk(3, 1, -6.2, 1.8, -1), walk(2, 4, 12, 21, -1)]
        self.walk = {w['id']: w for w in self.ways}
        self.area = s.box(-22, -10, 22, 10)
        self.tiles = {}
        outer = s.union_all([s.box(-6.2, -2, 1.3, 2), s.box(12.5, -2, 21, 2)])
        for k, x in enumerate([-22, 0]):
            box = s.box(x, -10, x + 22, 10)
            host = dict(kind='tunnel', level=-1, polys=rings(box.intersection(outer)))
            self.tiles[k, 0] = dict(box=box.bounds, structures=[host], walk=self.ways,
                                     roads=dict(road=rings(s.box(-5, -3, 1.7, 3))))

    def test_require_two_unambiguous_lower_connections(self):
        self.assertEqual(len(list(open_links(self.walk))), 1)
        self.ways[1]['level'] = -2
        self.assertEqual(list(open_links(self.walk)), [])
        self.ways[1]['level'] = -1
        self.walk['other'] = walk(9, 1, -9, 1.8, -1)
        self.assertEqual(list(open_links(self.walk)), [])

    def test_exposed_floor_needs_both_surveys_and_clear_pavement(self):
        _, _, line, _, half = next(open_links(self.walk))
        roads = s.box(-5, -3, 1.7, 3)
        xy, h = exposed_landing(line, half, roads, bare, photo)
        self.assertEqual(h, 202)
        self.assertGreater(s.LineString(xy).distance(roads), half)
        for floor, mesh in [(bare, lambda x, y: 206+x*0), (lambda x, y: 202+y, photo),
                            (lambda x, y: x*np.nan, photo)]:
            self.assertIsNone(exposed_landing(line, half, roads, floor, mesh))
        self.assertIsNone(exposed_landing(line, half, self.area, bare, photo))

    def fit(self, street=206, lower=202.15):
        def read(out, pts):
            return [(street, street, lower) for _ in pts]

        with patch('terrain_pedestrian_tunnels.deck_contacts', side_effect=read):
            return fit_landings(Grid(), self.tiles, self.area, bare, photo, None)

    def test_join_across_a_seam_leaves_the_street_outside_the_landing(self):
        self.assertEqual(set(self.fit()), set(self.tiles))
        a, b = [t['structures'][0] for t in self.tiles.values()]
        self.assertEqual(a['ramps'], b['ramps'])
        self.assertEqual(a['ramps'][0]['pts'][0][2], 202)
        self.assertEqual(a['ramps'][0]['pts'][-1][2], 202.15)
        self.assertTrue(polygons(b['polys']).covers(s.Point(1.8, 0)))
        self.assertFalse(polygons(b['polys']).covers(s.Point(6, 0)))
        ramp, = self.tiles[1, 0]['tunnelLandings']
        self.assertGreater(ramp['pts'][0][0] - ramp['w']/2, 1.7)

    def test_no_excavation_under_a_canopy_or_at_an_unrelated_floor(self):
        self.assertFalse(self.fit(street=202.1))
        self.assertFalse(self.fit(lower=199))
        self.tiles[0, 0]['structures'] = []
        self.assertFalse(self.fit())
        self.assertNotIn('tunnelLandings', self.tiles[1, 0])

    def test_straddling_collision_cells_do_not_return_to_the_old_tunnel_grade(self):
        self.assertTrue(self.fit())
        host = self.tiles[1, 0]['structures'][0]
        left, right = sorted(polygons(host['polys']).geoms, key=lambda g: g.bounds[0])
        a, b = [r['pts'][0] for r in host['ramps']]
        self.assertGreater(a[0] - left.bounds[2], np.hypot(.5, .5))
        self.assertGreater(right.bounds[0] - b[0], np.hypot(.5, .5))
        self.assertEqual(a[2], b[2])
        self.assertLess(left.bounds[2], right.bounds[0])

    def test_unrelated_traffic_and_water_block_the_cut(self):
        self.tiles[1, 0]['drive'] = [walk(6, 9, 4, 6, -1)]
        self.assertFalse(self.fit())
        self.tiles[1, 0]['drive'] = []
        self.tiles[1, 0]['areas'] = dict(water=rings(s.box(4, -1, 6, 1)))
        self.assertFalse(self.fit())


class CoveredPavementTests(unittest.TestCase):
    def setUp(self):
        left = walk(1, 2, 4, 12, -1)
        left['pts'] = [[4, 3], [4, 0], [12, 0]]
        ways = [left, walk(2, 3, 12, 20), walk(3, 4, 20, 28, -1)]
        mask = s.union_all([s.LineString(w['pts']).buffer(1.5) for w in [left, ways[-1]]])
        self.host = dict(kind='tunnel', level=-1, polys=rings(mask))
        self.tile = dict(box=[0, -10, 32, 10], structures=[self.host], walk=ways, roads={})
        self.links = list(open_links({w['id']: w for w in ways}))

    def fit(self, roof=3, floor=202, tunnel=201):
        def read(out, pts):
            return [(floor, floor, tunnel) for _ in pts]

        def canopy(x, y):
            return np.where((x < 12) | (x > 20), 202+roof, 202.)

        with patch('terrain_pedestrian_tunnels.deck_contacts', side_effect=read):
            return fit_canopies(Grid(), {(1, 0): self.tile}, s.box(*self.tile['box']),
                                bare, canopy, None, self.links)

    def test_raise_both_covered_arms_including_bend_without_cutting_the_street(self):
        self.assertTrue(self.fit())
        a, b = self.host['ramps']
        self.assertIn([4, 0, 202], a['pts'])
        self.assertTrue(all(p[2] == 202 for r in (a, b) for p in r['pts']))
        self.assertGreater(a['pts'][0][0], 12.71)
        self.assertLess(b['pts'][0][0], 19.29)
        self.assertNotIn('tunnelLandings', self.tile)
        self.assertFalse(self.fit())

    def test_require_a_roof_and_a_false_descent_below_the_survey(self):
        for args in [dict(roof=0), dict(roof=8), dict(floor=205), dict(tunnel=202), dict(tunnel=None)]:
            self.assertFalse(self.fit(**args))
        self.assertNotIn('ramps', self.host)

    def test_preserve_underpasses_and_adjacent_bores(self):
        self.tile['roads']['road'] = rings(s.box(5, -3, 8, 3))
        self.assertFalse(self.fit())
        self.tile['roads'].clear()
        self.tile['rails'] = [dict(pts=[[22, -4], [22, 4]])]
        self.assertFalse(self.fit())
        self.tile['rails'].clear()
        self.tile['walk'].append(walk(4, 5, 28, 30, -1))
        self.assertFalse(self.fit())

    def test_fit_includes_flared_exit_and_outer_collision_cells(self):
        flare = s.box(25, -3, 28, 3)
        self.host['polys'] = rings(polygons(self.host['polys']).union(flare))
        self.assertTrue(self.fit())
        right = self.host['ramps'][1]
        self.assertGreaterEqual(right['w']/2, 3 + np.hypot(.5, .5))
        self.assertGreater(right['pts'][-1][0], 28.71)

    def test_reject_mask_continuing_into_another_corridor(self):
        branch = s.box(24, 0, 27, 8)
        self.host['polys'] = rings(polygons(self.host['polys']).union(branch))
        self.assertFalse(self.fit())
