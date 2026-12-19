import gzip
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import shapely as s

from road_height_sources import DATA
from terrain_bridge_stairs import bridge_stairs, connections, flight_profile, offers, stair_width


def fixture():
    walk = [
        dict(id='bridge', u=1, v=2, hw='footway', level=1),
        dict(id='flight', u=2, v=3, hw='steps', width=2, pts=[[10, 0], [0, 0]]),
        dict(id='pavement', u=3, v=4, hw='footway'),
    ]
    host = dict(kind='bridge', level=1, polys=[[[[9, -5], [12, -5], [12, 5], [9, 5]]]])
    tile = dict(box=[-5, -5, 15, 5], structures=[host], walk=walk)
    m = SimpleNamespace(n=2, tile_of=lambda x, y: (0, 0))
    return m, {(0, 0): tile}, s.box(*tile['box'])


def photo(x, y):
    return 183 + .6 * np.minimum(x, 9)


class DeckStairs(unittest.TestCase):
    def test_requires_an_unambiguous_lower_and_upper_path(self):
        m, tiles, region = fixture()
        way, axis, level = next(connections(tiles))
        self.assertEqual((way['id'], axis.coords[0], level), ('flight', (0., 0.), 1))
        self.assertEqual(len(list(offers(m, tiles, region))), 1)
        tiles[0, 0]['walk'].append(dict(id='ground', u=2, v=5, hw='footway'))
        self.assertFalse(list(connections(tiles)))

    def test_disallow_a_second_stair_or_crossing_through_a_building(self):
        m, tiles, region = fixture()
        t = tiles[0, 0]
        t['solid'] = [[[[5, -2], [6, -2], [6, 2], [5, 2]]]]
        self.assertFalse(list(offers(m, tiles, region)))
        del t['solid']
        t['flights'] = [dict(t=[[184., 3., -2., 4., -2., 4., 1., 3., 1.]])]
        self.assertFalse(list(offers(m, tiles, region)))
        del t['flights']
        t['box'][0] = .25
        self.assertFalse(list(offers(m, tiles, region)))

    def test_upper_surface_has_to_confirm_the_climb(self):
        path = s.LineString([(0, 0), (10, 0)])
        self.assertIsNone(flight_profile(path, 1, 183, 188.4, 1, lambda x, y: x * 0 + 189))
        self.assertIsNone(flight_profile(path, 1, 183, 188.4, 1, lambda x, y: x * np.nan))
        self.assertIsNone(flight_profile(path, 1, 183, 191, 1, photo))
        result = flight_profile(path, 1, 183, 188.4, 1, photo)
        self.assertEqual(result, [[0, 0, 183], [9, 0, 188.4], [10, 0, 188.4]])

    def test_inside_of_a_return_cannot_cross_the_other_arm(self):
        self.assertAlmostEqual(stair_width(s.LineString([(0, 0), (8, 0), (8, 2), (0, 2)]), 3), .9)
        self.assertEqual(stair_width(s.LineString([(0, 0), (5, 0), (0, .4)]), 3), 0)

    def test_only_the_new_level_receives_the_stair(self):
        m, tiles, region = fixture()
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / DATA.name / 'tiles' / '0_0.levels.bin.gz'
            path.parent.mkdir(parents=True)
            path.write_bytes(gzip.compress(b'12345678'))
            with patch('terrain_bridge_stairs.deck_contacts', return_value=[[183, 188, 188.4]]):
                self.assertFalse(bridge_stairs(m, tiles, region, photo, photo, Path(root)))
            with patch('terrain_bridge_stairs.deck_contacts', return_value=[[183, 183, 188.4]]):
                records = bridge_stairs(m, tiles, region, photo, photo, Path(root))
            self.assertEqual(gzip.decompress(path.read_bytes()), b'12345678' + bytes(8))
            self.assertEqual(records[0]['level'], 2)
            host, extra = tiles[0, 0]['structures']
            self.assertNotIn('ramps', host)
            self.assertEqual(extra['ramps'][0]['stairTo'], 1)
            self.assertEqual(tiles[0, 0]['walk'][1]['level'], 2)
