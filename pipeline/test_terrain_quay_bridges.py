"""Reversed shared wall, orthogonal bridge and two exposed returns."""
import unittest

import numpy as np
import shapely as s

from terrain_edges import polygons, rings
from terrain_quay_bridges import join_quay_bridges, lower_walk, stair_supports


def scene(sign=1, *, reverse=False, deck_end=18, obstruct=False, stair_to=1, finish=True,
          low=190., foot=193., gap=0., wall_height=194., clip=False):
    # The visible coping is one metre above the through walk.
    edge = [[(0.25, 0), (1, 2)], [(4, 4), (1, 2)], [(18., 4), (21, 0)]]
    edge[2][0] = (18.+gap, 4)
    lines = s.STRtree([s.LineString([(x, sign*y, wall_height) for x, y in path]) for path in edge])
    wall = [dict(x=i/2, y=0., hi=193., lo=190., back=[i/2, -3*sign],
                 foot=1., shelf=min(1., -i*.5)) for i in range(-20, 1)]
    if reverse:
        wall.reverse()
    # The first station is a distinct clipped copy for each tile.
    def local():
        return [dict(wall[0], cut=[]), *wall[1:]]
    tile = dict(box=[-5, -20, 40, 20], corridorWalls=[local()],
                terraces=[dict(polys=rings(s.box(21, -1, 25, 1)))] if finish else [],
                structures=[dict(kind='bridge', level=1, polys=rings(s.box(3, -18, deck_end, 18)))])
    for i, x in enumerate([4., 17.]):
        ramp = dict(stairTo=stair_to if i else 1, pts=[[x, -7.*sign, foot], [x, -2.*sign, 200.]])
        tile['structures'].append(dict(kind='bridge', level=i+2, ramps=[ramp], polys=[]))
    if obstruct:
        tile['areas'] = dict(water=rings(s.box(7, 4, 9, 7)))
    other = dict(box=[-35, -20, -5, 20], corridorWalls=[local()])
    tiles = {0: other, 1: tile}
    walls = {0: [wall], 1: []}
    region = s.box(-35, -20, 15 if clip else 40, 20)

    def ground(x, y):
        return np.where(y*sign < 0, 193., low)

    join_quay_bridges(tiles, walls, lines, region, ground)
    return walls, tiles


class QuayBridgeTests(unittest.TestCase):
    def test_support_clearance_under_stairs(self):
        stair = dict(w=2., pts=[[0., 0., 100.], [0., 6., 104.]])
        path = dict(pts=[[-2., 4.], [2., 4.]])
        stair_supports(dict(walk=[path]), [stair])
        self.assertNotIn('pier', stair)
        path['pts'] = [[-3., 0.], [3., 0.]]
        stair_supports(dict(walk=[path]), [stair])
        pier = polygons(stair['pier'])
        self.assertFalse(pier.contains(s.Point(0., .5)))
        self.assertTrue(pier.contains(s.Point(0., 4.)))

    def test_service_chord_follows_only_confirmed_paving(self):
        bend = [dict(x=x, y=y, back=[x, -2.], lo=190.) for x, y in
                [(0., 0.), (3., 4.), (20., 4.), (23., 0.)]]
        path = dict(id='w', hw='service', width=4., pts=[[-14., 3.5], [38., 3.5]])
        tile = dict(walk=[path], roads=dict(sett=rings(s.box(-15, 0, 40, 9))))

        def ground(x, y):
            return np.full_like(x, 190.)

        for _ in range(2):
            key, pts = next(lower_walk(tile, bend, ground))
            self.assertEqual(key, path['id'])
            self.assertEqual([pts[0], pts[-1]], path['pts'])
            face = s.LineString([(p['x'], p['y']) for p in bend])
            self.assertGreaterEqual(face.distance(s.LineString(pts)), path['width']/2)
            path['pts'].reverse()
        self.assertFalse(list(lower_walk(tile, bend, lambda x, y: ground(x, y)+1)))
        self.assertFalse(list(lower_walk(dict(tile, drive=[path]), bend, ground)))
        tile['areas'] = dict(water=rings(s.box(8, 5, 10, 9)))
        self.assertFalse(list(lower_walk(tile, bend, ground)))

    def test_level_between_measured_returns(self):
        for sign in (-1, 1):
            for reverse in (True, False):
                with self.subTest(sign=sign, reverse=reverse):
                    walls, tiles = scene(sign, reverse=reverse)
                    self.assertEqual(len(walls[1]), 1)
                    curve = walls[1][0]
                    self.assertIs(curve, tiles[1]['corridorWalls'][1])
                    self.assertEqual(curve[0]['shelf'], 1.)
                    self.assertTrue(curve[0]['joined'])
                    self.assertEqual(curve[-1]['shelf'], 0.)
                    self.assertAlmostEqual(max(p['y']*sign for p in curve), 4.)
                    for p in curve:
                        self.assertTrue(p['section'])
                        self.assertEqual(p['hi'], 193.)
                        self.assertEqual(p['lo'], 190.)
                        self.assertAlmostEqual(p['back'][0], p['x'], places=3)
                    for w in [walls[0][0], *(t['corridorWalls'][0] for t in tiles.values())]:
                        tip = w[0 if reverse else -1]
                        self.assertTrue(tip['joined'])
                        self.assertEqual(tip['shelf'], 1.)
                        self.assertEqual(tip['back'], curve[0]['back'])

    def test_no_invented_span_or_obstructed_apron(self):
        for case in [dict(deck_end=15), dict(obstruct=True), dict(stair_to=3), dict(finish=False),
                     dict(low=191.), dict(foot=197.), dict(wall_height=200.), dict(gap=1.), dict(clip=True)]:
            with self.subTest(**case):
                walls, tiles = scene(**case)
                self.assertFalse(walls[1])
                self.assertEqual(len(tiles[1]['corridorWalls']), 1)
                self.assertEqual(walls[0][0][-1]['shelf'], 0)
                self.assertNotIn('joined', walls[0][0][-1])
