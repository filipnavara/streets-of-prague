import copy
import unittest

import shapely as s

from terrain_stairs import clear_stair_routes, stair_obstacles


class StairRouteTests(unittest.TestCase):
    def setUp(self):
        self.tile = dict(
            box=[-5, -5, 15, 8],
            walk=[dict(id='link', hw='steps', width=3., pts=[[0., 0.], [6., 0.], [10., -1.]])],
            solid=[[[[5.5, -3.], [5.5, .15], [7., .15], [7., -3.]]]],
            stairFits=[dict(x=1., y=0., dx=1., dy=0.,
                            profile=[[.3*i, 200+.15*i] for i in range(16)],
                            edges=[[-1.2, 1.2]]*16)],
        )

    def repair(self, tile):
        clear_stair_routes({0: tile}, s.box(-20, -20, 20, 20), stair_obstacles({0: tile}))

    def test_partial_window_or_shared_edge_is_unchanged(self):
        tile = copy.deepcopy(self.tile)
        tiles = {0: tile}
        obstacles = stair_obstacles(tiles)
        clear_stair_routes(tiles, s.box(-4, -4, 8, 8), obstacles)
        self.assertEqual(tile, self.tile)
        tiles[1] = dict(walk=copy.deepcopy(tile['walk']))
        clear_stair_routes(tiles, s.box(-4, -4, 14, 8), obstacles)
        self.assertEqual(tile, self.tile)

    def test_move_the_bend_around_the_wall_both_ways(self):
        first = None
        for reverse in [False, True]:
            tile = copy.deepcopy(self.tile)
            way = tile['walk'][0]
            if reverse:
                way['pts'].reverse()
            original = s.LineString(way['pts'])
            self.repair(tile)
            route = s.LineString(way['pts'])
            self.assertTrue(route.boundary.equals(original.boundary))
            self.assertGreater(route.distance(s.Polygon(tile['solid'][0][0])), .5)
            self.assertTrue(original.buffer(way['width']/2).covers(route))
            self.assertEqual(self.tile['solid'], tile['solid'])
            if first is None:
                first = way['pts']
            else:
                self.assertEqual(way['pts'], first[::-1])
            before = copy.deepcopy(tile)
            self.repair(tile)
            self.assertEqual(tile, before)

    def test_no_detour_when_the_clearance_or_level_is_uncertain(self):
        for case in ('bridge', 'level', 'tunnel', 'wall', 'narrow', 'end', 'tile', 'road', 'unconfirmed'):
            with self.subTest(case=case):
                tile = copy.deepcopy(self.tile)
                if case == 'narrow':
                    tile['stairFits'][0]['edges'][14] = [-1., .5]
                elif case == 'end':
                    tile['walk'][0]['pts'][-1] = [6.8, 0.]
                elif case == 'tile':
                    tile['box'][0] = -.3
                elif case == 'wall':
                    tile['walls'] = [dict(pts=[[5.4, .45], [5.4, 2.]])]
                elif case == 'road':
                    tile['roads'] = dict(road=[[[[2., .1], [4., .1], [4., 1.], [2., 1.]]]])
                elif case == 'unconfirmed':
                    tile['stairFits'][0]['path'] = 'mapped-only'
                else:
                    tile['walk'][0][case] = 1
                before = copy.deepcopy(tile)
                self.repair(tile)
                self.assertEqual(tile, before)
