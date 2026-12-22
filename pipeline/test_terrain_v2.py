import itertools
import unittest

import numpy as np
from terrain_v2 import solve


def edge(u, v, p, q):
    return {'id': f'{u}>{v}', 'u': u, 'v': v, 'pts': [p, q], 'width': 8, 'bridge': False}


class NetworkTests(unittest.TestCase):
    def test_canopy_cannot_lift_a_short_deck_and_its_approach(self):
        from types import SimpleNamespace

        import shapely as s
        from terrain_v2 import measurements

        m = SimpleNamespace(heights=lambda x, y, top=False: np.full_like(x, 210. if top else 205.))
        road = dict(u=0, v=1, axis=s.LineString([(0, 0), (12, 0)]), spans=[(0, 8, 1), (8, 12, 0)])
        sample = measurements(m, road, lambda x, y: np.full_like(x, 205.),
                              lambda x, y: np.array([224., 211., 222., 206.]),
                              [True, False], s.Polygon())
        np.testing.assert_allclose(sample(np.array([1., 5., 9., 11.]), np.zeros(4)), [210., 211., 205., 206.])

    def test_photograph_of_lower_road_cannot_pull_a_deck_down(self):
        from types import SimpleNamespace

        import shapely as s
        from terrain_v2 import measurements

        m = SimpleNamespace(heights=lambda x, y, top=False: np.full_like(x, 212. if top else 205.))
        road = dict(u=0, v=1, axis=s.LineString([(0, 0), (12, 0)]), spans=[(0, 12, 1)])
        sample = measurements(m, road, lambda x, y: np.full_like(x, 205.),
                              lambda x, y: np.array([205., 205.2, 211.8, 208.]),
                              [True, True], s.Polygon())
        np.testing.assert_allclose(sample(np.array([1., 5., 9., 11.]), np.zeros(4)), [212., 212., 211.8, 208.])

    def test_long_approach_uses_only_the_connected_high_end_of_a_surveyed_deck(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from shapely import LineString
        from terrain_v2 import ramp_surveys

        def ground(x, y):
            return 192 + .01*x

        def photo(x, y):
            return 200 + .01*x

        def check(sign=1, hi=photo, lo=ground, levels=(1,), cells=12, **changes):
            a, b = [0, 100][::sign]
            road = dict(id='link', u=a, v=b, axis=LineString([(a, 0), (b, 0)]), spans=[(0, 100, 0)],
                        width=6, oneway=True, hw='primary_link')
            road.update(changes)
            deck = {(x, 0): np.array([200 + .01*x]) for x in range(cells+1)}
            with (patch('structures.ipr_decks', return_value=deck),
                  patch('structures.bridge_shapefile', return_value=SimpleNamespace(is_file=lambda: True))):
                return ramp_surveys(SimpleNamespace(local='test'), [road], {0: levels, 100: ()}, lo, hi)

        for sign in (-1, 1):
            d, z = check(sign)['link']
            self.assertEqual(len(d), 7)
            np.testing.assert_array_equal(d, np.arange(0, 13, 2) if sign == 1 else np.arange(88, 101, 2))
            np.testing.assert_allclose(z[::sign], 200 + .01*np.arange(0, 13, 2))
        self.assertLessEqual(max(check(cells=100)['link'][0]), 35)
        self.assertFalse(check(lo=photo))
        self.assertFalse(check(levels=()))
        self.assertFalse(check(levels=(1, 2)))
        self.assertFalse(check(cells=4))
        self.assertFalse(check(hi=lambda x, y: photo(x, y)+6))
        self.assertFalse(check(hi=lambda x, y: np.where(x == 4, 192, photo(x, y))))
        self.assertFalse(check(underpasses=[(20, 40)]))
        self.assertFalse(check(oneway=False))

    def test_raised_junction_requires_an_upper_anchor_and_a_continuous_grade(self):
        from types import SimpleNamespace

        import shapely as s
        from terrain_v2 import discover, raised_junctions, road_inputs

        # A deck enters a junction via a short link. The ground road
        # underneath crosses all three but shares none of their nodes.
        roads = [edge(0, 1, (0, 0), (12, 0)), edge(2, 1, (20, 0), (12, 0)),
                 edge(2, 3, (20, 0), (38, 0)), edge(3, 4, (38, 0), (90, 0)),
                 edge(5, 6, (16, -24), (16, 24))]
        for r in roads:
            r.update(hw='tertiary', lanes=2, oneway=False)
        roads[0].update(bridge=True, level=1)
        tile = {'drive': roads, 'structures': [
            {'level': 1, 'polys': [[list(s.box(0, -6, 28, 6).exterior.coords)]]}]}
        tiles = {(0, 0): tile}
        graph = discover(tiles, s.box(-1, -25, 100, 25))
        low = lambda x, y: 200 + x*.015
        high = lambda x, y: low(x, y) + 7
        m = SimpleNamespace(heights=lambda x, y, top=False: low(x, y) + (7*(x <= 12) if top else 0))
        nodes = {0: {1}, 1: {1}}
        profiles = raised_junctions(m, list(graph.values()), nodes, low, high)
        self.assertIn('2>1', profiles)
        self.assertIn('2>3', profiles)
        self.assertNotIn('3>4', profiles)  # reach measured along the connected roads
        self.assertNotIn('5>6', profiles)
        for photo in [lambda x,y: high(x,y) + 6, lambda x,y: high(x,y) + 3*(x > 14),
                      lambda x,y: high(x,y) + np.where(x < 14, 0, y)]:
            self.assertNotIn('2>3', raised_junctions(m, list(graph.values()), nodes, low, photo))
        _, prepared = road_inputs(m, graph, low, high, tiles)
        sample = {e['id']:e['sample'] for e in prepared}
        x, y = np.array([16.]), np.array([0.])
        np.testing.assert_allclose(sample['2>1'](x, y), high(x, y))
        np.testing.assert_allclose(sample['5>6'](x, y), low(x, y))

    def test_follow_the_upper_surface_past_a_premature_deck_end(self):
        from types import SimpleNamespace
        import shapely as s
        from terrain_v2 import discover, raised_junctions

        # A long descending concrete deck becomes a short link, with a
        # gantry over one section and a separate road passing underneath.
        roads = [edge(0, 1, (0, 0), (80, 0)), edge(1, 2, (80, 0), (120, 0))]
        for r in roads:
            r.update(hw='trunk_link', lanes=1, oneway=True)
        roads[0].update(bridge=True, level=1)
        graph = discover({(0, 0): {'drive': roads}}, s.box(-1, -3, 125, 3))
        low = lambda x, y: 200 + x*0.
        deck = lambda x, y: 210 - .05*x
        height = lambda x, y, top=False: np.where(top & (x <= 54), deck(x,y), low(x,y))
        m = SimpleNamespace(heights=height)
        def locate(scan):
            return raised_junctions(m, list(graph.values()), {0: {1}, 1: {1}}, low, scan)
        profiles = locate(lambda x, y: deck(x,y) + 6*(x == 68))
        self.assertIn('1>2', profiles)
        d, z = profiles['0>1']
        self.assertGreater(d[0], 0)
        np.testing.assert_allclose(z, deck(d, d*0))
        for scan in (lambda x,y: deck(x,y) + 6,
                     lambda x,y: deck(x,y) + 6*((x >= 66) & (x <= 68)),
                     lambda x,y: deck(x,y) - 5*(x == 68),
                     lambda x,y: deck(x,y) + 4*(x > 92)):
            self.assertFalse(locate(scan))

    def test_descending_ramp_follows_the_survey_to_a_sustained_landing(self):
        from types import SimpleNamespace
        import shapely as s
        from terrain_survey import Requests
        from terrain_v2 import discover, raised_junctions

        # A high link runs out partway down the slope. The last link
        # ends well beyond the landing, and may face either way.
        deck = edge(0, 1, (0, 0), (12, 0))
        deck.update(bridge=True, level=1)
        link = edge(1, 2, (12, 0), (52, 0))
        ground = lambda x, y: 200 + x*0.
        top = lambda x, y: 200 + np.maximum(0., .07*(96-x))
        m = SimpleNamespace(heights=lambda x, y, top=False: 200 + (top & (x <= 12))*.07*(96-x))

        def locate(scan, extra=(), planning=False):
            graph = discover({(0, 0): {'drive': [*roads, *extra]}}, s.box(-1, -3, 135, 3))
            return raised_junctions(m, list(graph.values()), {0: {1}, 1: {1}}, ground, scan, planning=planning)

        for direction in (1, -1):
            last = edge(2, 3, (52, 0), (132, 0)) if direction == 1 else edge(3, 2, (132, 0), (52, 0))
            roads = [dict(r, hw='trunk_link', lanes=1, oneway=True) for r in (deck, link, last)]
            planned, needed = Requests(), Requests()
            locate(planned, planning=True)
            needed(np.arange(13., 97.), np.full(84, 4.5))
            self.assertTrue(needed.cells <= planned.cells)
            key = last['id']
            d, z = locate(lambda x, y: top(x, y) + 5*(x == 68))[key]
            self.assertTrue(np.all(np.diff(d) > 0))
            self.assertLess(d[-1]-d[0], 55)
            np.testing.assert_allclose(z, top(52 + (d if direction == 1 else 80-d), None))
            for scan in (lambda x,y: top(x,y) + 4*((x >= 68) & (x <= 70)),
                         lambda x,y: top(x,y) - 4*(x == 68),
                         lambda x,y: np.maximum(top(x,y), 200.6)):
                self.assertNotIn(key, locate(scan))
            branch = dict(edge(2, 4, (52, 0), (52, 20)), hw='primary')
            self.assertNotIn(key, locate(top, [branch]))

    def test_supported_ramp_uses_only_the_raised_part_and_respects_the_next_street(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        import shapely as s
        from terrain_crossings import extend_decks
        from terrain_edges import rings, polygons
        from terrain_passages import deck_grids

        ground = lambda x, y: np.full_like(x, 200.)
        top = lambda x, y: 200 + np.maximum(0., .07*(96-x))
        world = SimpleNamespace(heights=ground, n=151, step=1.)
        region = s.box(0, -15, 150, 135)

        def fit(reverse, support=4., room=8.):
            slab = dict(level=1, polys=rings(s.box(0, -4, 12, 4)))
            deck = edge(0, 1, (0, 0), (12, 0))
            deck.update(bridge=True, level=1)
            link = edge(1, 2, (12, 0), (52, 0))
            link.update(width=4.25, lanes=1, oneway=True)
            last = edge(3, 2, (132, 0), (52, 0)) if reverse else edge(2, 3, (52, 0), (132, 0))
            last.update(width=7.5, lanes=2, oneway=True, raisedJunction=(34., 80.) if reverse else (0., 46.))
            roads = [deck, link, last]
            for r in roads:
                axis = s.LineString(r['pts'])
                r.update(hw='trunk_link', axis=axis, spans=[(0, axis.length, r.get('level', 0))])
                r['parts'] = list(solve([dict(r, bridge=False, level=0)], top))
            street = edge(4, 5, (36, room), (122, room))
            street['width'] = 7.5
            tile = dict(i=0, j=0, box=region.bounds, structures=[slab], drive=[*map(dict, roads), street],
                        walk=[dict(last)])
            photo = lambda x, y: np.where(abs(y) <= support, top(x, y), ground(x, y))
            extend_decks(world, {(0, 0): tile}, roads, region, photo)
            return roads, tile, polygons(slab['polys'])

        for reverse in [False, True]:
            roads, tile, shape = fit(reverse)
            self.assertEqual(roads[1]['widening'][:2], (2, 7.5))
            self.assertGreater(roads[1]['widening'][2][0], 0.)
            self.assertTrue(shape.covers(s.box(15, -3.99, 97.9, 3.99)))
            self.assertAlmostEqual(shape.bounds[2], 98, places=4)
            self.assertLessEqual(shape.bounds[3], 4)
            for copy in [roads[-1], tile['drive'][2], tile['walk'][0]]:
                self.assertEqual(copy['levels'], [(0, 0), (34, 1)] if reverse else [(0, 1), (46, 0)])
            raw = np.zeros((1, world.n, world.n), dtype='<u2')
            with patch('terrain_passages.read', return_value=raw.tobytes()):
                grid = deck_grids(world, {(0, 0): tile}, roads)['0_0'][0]
            self.assertGreater(grid[15, 85], 10000)
            self.assertEqual(grid[15, 120], 0)
            for options in [dict(room=7.3), dict(support=3.5)]:
                roads, _, shape = fit(reverse, **options)
                self.assertNotIn('extension', roads[-1])
                self.assertNotIn('widening', roads[1])
                self.assertAlmostEqual(shape.bounds[2], 52)

    def test_duplicate_deck_crosses_tile_cut_and_updates_reversed_copies(self):
        import shapely as s
        from terrain_edges import rings
        from terrain_v2 import discover, reconcile

        def fragment(a, b):
            return [dict(level=1, polys=rings(s.box(a, -2, b, 2))),
                    dict(level=3, polys=rings(s.box(a, -4, b, 4)))]

        road = dict(edge(0, 1, (0, 0), (20, 0)), hw='primary', level=1)
        reverse = dict(edge(1, 0, (20, 0), (0, 0)), hw='primary', level=1)
        tiles = {0: dict(structures=fragment(0, 10), drive=[road]),
                 1: dict(structures=fragment(10, 20), drive=[reverse], walk=[road.copy()])}
        graph = discover(tiles, s.box(-1, -1, 21, 1))
        reconcile(tiles, graph)
        self.assertEqual(next(iter(graph.values()))['spans'], [(0, 20, 3)])
        self.assertEqual([road['level'], reverse['level'], tiles[1]['walk'][0]['level']], [3, 3, 3])
        self.assertTrue(all(not tile['structures'][0]['polys'] for tile in tiles.values()))

    def test_single_clipped_copy_cannot_delete_a_continuing_lower_crossing(self):
        import shapely as s
        from terrain_edges import rings
        from terrain_v2 import discover, reconcile

        slab = dict(level=1, polys=rings(s.box(0, -2, 10, 2)))
        upper = dict(level=2, polys=rings(s.box(0, -3, 10, 3)))
        through = dict(edge(0, 1, (-5, 0), (20, 0)), hw='secondary', level=1)
        tiles = {0: dict(structures=[slab, upper], drive=[through])}
        graph = discover(tiles, s.box(0, -1, 10, 1))
        reconcile(tiles, graph)
        self.assertEqual(through['level'], 1)
        self.assertTrue(slab['polys'])

    def test_condensed_network_retains_short_edges_forks_and_outlier_weights(self):
        roads = [
            edge('a', 'b', (0, 0), (3, 0)),
            edge('b', 'c', (3, 0), (9, 0)),
            edge('c', 'd', (9, 0), (17, .5)),
            edge('d', 'e', (17, .5), (117, 0)),
            edge('d', 'f', (17, .5), (30, 30)),
        ]

        def scan(x, y):
            z = 203 + .03*x + .01*y + np.where((x > 44) & (x < 48), 4, 0)
            return np.where((y > 11) & (y < 13), np.nan, z)

        direct = list(solve(roads, scan, shoulders=True))
        shared = list(solve(roads, scan, shoulders=True, condensed=True))
        np.testing.assert_allclose(shared, direct, atol=.0001, rtol=0)

    def test_distribution_includes_tangent_neighbours_and_preserves_vote_order(self):
        from terrain_crossings import by_tile, distribute

        tiles = {(i, j): dict(box=(i*10, j*10, i*10+10, j*10+10))
                 for i in range(-1, 2) for j in range(3)}
        planes = [[0, 1, 4, 4, 20200, 0, 6, 6, 20300, 0, 100, 100],
                  [1, 2, 5, 23, 21100, 1, 17, -2, 21200, 1, 100, 100, 10],
                  [0, 1, 18, 30, 20300, 0, 18, 28, 20200, 0, 100, 100]]
        for batch in (1, 2, 32):
            result = by_tile(tiles, planes, batch=batch)
            for key, tile in tiles.items():
                self.assertEqual(list(distribute(tile, planes)), result.get(key, []))

    def test_surveyed_fork_taper_follows_separation_in_either_direction(self):
        import shapely as s
        from terrain_v2 import taper_forks

        def run(reverse=False, width=3, level=0, angle=.6):
            main = edge('j', 'a', (0, 0), (40, 0))
            branch = edge('j', 'b', (0, 0), (32, 40 * angle))
            if reverse:
                branch['pts'].reverse()
                branch['u'], branch['v'] = branch['v'], branch['u']
            for r, w, z in [(main, 6, 0), (branch, width, level)]:
                r.update(kerb=[w / 2] * 2, spans=[(0, 40, z)], axis=s.LineString(r['pts']))
                r['parts'] = list(solve([r], lambda x, y: 200 + x * 0, shoulders=True))
                for p in r['parts']:
                    p[10:12] = [100, 100]
            taper_forks([main, branch])
            self.assertNotIn('forkWeights', main)
            self.assertTrue(all(p[10:] == [100, 100] for p in branch['parts']))
            weights = list(branch.get('forkWeights', np.ones(len(branch['parts']))))
            return weights[::-1] if reverse else weights

        self.assertEqual(run(), run(reverse=True))
        self.assertAlmostEqual(run()[0], (3 / 8) ** 2)
        self.assertEqual(run()[-1], 1)
        self.assertEqual(run(), sorted(run()))
        self.assertLess(run(angle=.4)[5], run()[5])
        self.assertEqual(min(run(width=6)), 1)
        self.assertEqual(min(run(level=1)), 1)

    def test_multipart_dash_keeps_phase_without_bridging_gap(self):
        import shapely as s
        from terrain_edges import dashed_parts

        parts = [s.LineString([(0, 0), (1, 0)]), s.LineString([(4, 0), (18, 0)])]
        dashes = list(dashed_parts(parts, 0, 0))
        self.assertEqual([g.bounds for g in dashes], [(0, 0, 1, 0), (4, 0, 6, 0), (12, 0, 15, 0)])
        solid = list(dashed_parts(parts, 9, 0))
        self.assertEqual([g.length for g in solid], [1, 8, 3])

    def test_markings_never_return_a_multipart_guide(self):
        import shapely as s
        from terrain_edges import markings

        class SplitAxis:
            def offset_curve(self, offset):
                return s.MultiLineString([[(0, offset), (1, offset)], [(4, offset), (18, offset)]])

        guides = list(markings(SplitAxis(), 10, 3))
        self.assertEqual(len(guides), 10)
        self.assertTrue(all(isinstance(g, s.LineString) and g.length > 0 for g in guides))
        self.assertTrue(all(g.bounds[2] <= 1 or g.bounds[0] >= 4 for g in guides))

    def test_distinct_hillside_roads_do_not_share_extended_shoulders(self):
        from terrain_v2 import separate_banks

        def fit(height, level=0, reverse=False, gap=10, kerb=None):
            upper = edge('a', 'b', (0, 0), (40, 0))
            lower = edge('c', 'd', (0, gap), (40, gap))
            lower['width'] = 10
            lower['kerb'] = kerb
            if reverse:
                lower['pts'].reverse()
            for road, z, floor in [(upper, 220, 0), (lower, height, level)]:
                road['spans'] = [(0, 40, floor)]
                road['parts'] = list(solve([road], lambda x, y, z=z: x * 0 + z, shoulders=True))
            separate_banks([upper, lower])
            return {round(p[1], 3) for p in lower['parts']}

        self.assertEqual(fit(218), {5})
        self.assertEqual(fit(218, reverse=True), {5})
        self.assertEqual(fit(218, kerb=[5.7, 4]), {5.7})
        self.assertEqual(fit(218, gap=11), {6.57})
        self.assertEqual(fit(220), {6.57})
        self.assertEqual(fit(218, level=1), {6.57})
        self.assertEqual(fit(218, gap=8), {6.57})
        self.assertEqual(fit(218, gap=14), {6.57})

    def test_banked_landing_is_independent_of_edge_direction(self):
        def join(reverse, level):
            a = dict(edge('west', 'join', (-24, 0), (0, 0)), spans=[(0, 24, 0)])
            b = edge('east', 'join', (24, 0), (0, 0)) if reverse else edge('join', 'east', (0, 0), (24, 0))
            b['spans'] = [(0, 24, level)]
            parts = list(solve([a, b], lambda x, y: 210 + .04 * x - .03 * y))
            return parts[11][9], -parts[-1][9] if reverse else parts[12][5], parts[9][5]

        for reverse in [True, False]:
            left, right, approach = join(reverse, 1)
            self.assertGreater(approach, 0)
            self.assertAlmostEqual(left, approach, delta=.01)
            self.assertAlmostEqual(left, right, places=2)
            self.assertLess(abs(join(reverse, 0)[0]), 1)

    def test_opposing_crossfalls_do_not_create_a_banked_landing(self):
        a = dict(edge('west', 'join', (-24, 0), (0, 0)), spans=[(0, 24, 0)])
        b = dict(edge('join', 'east', (0, 0), (24, 0)), spans=[(0, 24, 1)])
        parts = list(solve([a, b], lambda x, y: 210 + .03 * np.sign(x) * y))
        self.assertLess(abs(parts[11][9]), 1)
        self.assertLess(abs(parts[12][5]), 1)

    def test_parallel_slip_lane_keeps_a_continuous_bank_on_the_main_bridge(self):
        from terrain_v2 import fork_crossfall
        west, east = np.array([-1., 0.]), np.array([1., 0.])
        arms = [(0, west, 2), (1, east, 2), (2, np.array([.99, .1]), 2)]
        banks = [(0, 1, -.026, 14), (1, 0, .024, 10), (2, 0, 0, 4)]
        for order in itertools.permutations(range(3)):
            u, slope = fork_crossfall([arms[i] for i in order], [banks[i] for i in order])
            np.testing.assert_allclose(u*slope, [0, -.025])
        self.assertIsNone(fork_crossfall(arms, banks[:2]))
        for first in [(0, 1, .026, 14), (0, 0, -.026, 14), (0, 1, -.026, 4), (0, 1, -.003, 14)]:
            self.assertIsNone(fork_crossfall(arms, [first, *banks[1:]]))
        self.assertIsNone(fork_crossfall([*arms[:2], (2, np.array([0, 1]), 2)], banks))

    def test_junction_and_outlier(self):
        edges = [
            edge('a', 'b', (0, 0), (50, 0)),
            edge('b', 'c', (50, 0), (100, 0)),
            edge('b', 'd', (50, 0), (50, 50)),
        ]

        def scan(x, y):
            return 220 + 0.02 * x + 0.01 * y + 6 * ((x == 26) & (y == 0))

        parts = list(solve(edges, scan))
        self.assertEqual(parts[0][10], 0)
        self.assertEqual(parts[-1][11], 0)
        joint = []
        for part in parts:
            x, y, z, slope = part[2:6]
            self.assertAlmostEqual(z / 100, 220 + 0.02 * x + 0.01 * y, delta=0.025)
            self.assertLessEqual(abs(slope), 35)
            for i, weight in [(2, 10), (6, 11)]:
                if part[i : i + 2] == [50, 0]:
                    joint.append(part[i + 2])
                    self.assertEqual(part[weight], 100)
        self.assertEqual(len(joint), 3)
        self.assertEqual(len(set(joint)), 1)

    def test_turning_lane_tapers_at_both_through_roads(self):
        edges = [
            dict(edge('a', 'b', (0, 0), (0, 30)), hw='primary'),
            dict(edge('c', 'd', (40, 0), (40, 30)), hw='primary'),
            dict(edge('b', 'd', (0, 30), (40, 30)), hw='residential', width=3.75),
        ]
        grades = list(solve(edges, lambda x, y: 210 + 0.01 * x, shoulders=True))
        branch = [p for p in grades if p[3] == p[7] == 30]
        self.assertEqual(branch[0][10], 0)
        self.assertEqual(branch[-1][11], 0)
        self.assertEqual(branch[len(branch) // 2][10], 100)
        self.assertTrue(all(a[11] == b[10] for a, b in itertools.pairwise(branch)))
        self.assertEqual(grades[0][10], 0)
        self.assertEqual(grades[14][11], 100)

    def test_junction_projects_shared_grade_onto_turning_road(self):
        edges = [
            edge('a', 'b', (-40, 0), (0, 0)),
            edge('b', 'c', (0, 0), (40, 0)),
            edge('b', 'd', (0, 0), (0, 40)),
        ]
        for reverse in [False, True]:
            if reverse:
                edges[-1] = edge('d', 'b', (0, 40), (0, 0))
            parts = list(solve(edges, lambda x, y: 210 + 0.03 * x))
            turn = parts[-1][9] if reverse else parts[-20][5]
            self.assertAlmostEqual(turn, -30 if reverse else 30, delta=1)

    def test_exclude_bridge(self):
        with self.assertRaises(ValueError):
            list(solve([dict(edge('a', 'b', (0, 0), (50, 0)), bridge=True)], np.add))


class EdgeTests(unittest.TestCase):
    def test_lane_split_tapers_paint_and_paving_to_the_same_section(self):
        import shapely as s
        from terrain_edges import widening

        axis = s.LineString([(0, 0), (40, 0)])
        bed, guides = widening(axis, 4., 7.5, [3., 0.])
        widths = [bed.intersection(s.LineString([(x, -5.), (x, 5.)])).length for x in range(19, 41)]
        self.assertTrue(np.all(np.diff(widths) >= -1e-6))
        self.assertLess(max(np.diff(widths)), .3)
        self.assertAlmostEqual(widths[-1], 7.5)
        for guide, side in zip(guides, [-1., 1.]):
            self.assertEqual(guide.coords[0], (0., side*1.6))
            self.assertEqual(guide.coords[-1], (40., side*3.35))
            self.assertTrue(guide.is_simple)
            self.assertTrue(bed.covers(guide.intersection(s.box(19., -5., 40., 5.))))
        self.assertIsNone(widening(axis, 4., 7.5, [0., 0.]))

    def test_skew_deck_join_has_no_slit_and_leaves_other_slabs_separate(self):
        import shapely as s
        from terrain_crossings import lap_deck
        from terrain_edges import rings

        axis = s.LineString([(0, 0), (20, 0)])
        strip = axis.buffer(4, cap_style='flat')
        skew = s.Polygon([(-15, -4), (-.3, -4), (.3, 4), (-15, 4)])
        other = s.box(-.5, 4.5, 3., 6.)
        slabs = [dict(polys=rings(p)) for p in (skew, other)]
        self.assertFalse(skew.union(strip).contains(s.Point(-.1, -3.)))
        joined = skew.union(lap_deck(strip, axis, 4., slabs))
        self.assertTrue(joined.covers(s.box(-2., -3.99, 2., 3.99)))
        self.assertTrue(joined.disjoint(other))

    def test_surveyed_wall_halts_only_the_shoulder_on_that_side(self):
        from shapely import LineString
        from terrain_crossings import road_planes

        def limits(reverse, ground):
            pts = [(0, 0), (40, 0)]
            if reverse:
                pts.reverse()
            e = dict(edge('a', 'b', *pts), hw='secondary', lanes=2, oneway=True,
                     spans=[(0, 40, 0)], axis=LineString(pts), kerb=[3.5, 7] if reverse else [7, 3.5])
            e['parts'] = list(solve([e], lambda x, y: np.full_like(x, 201.), shoulders=True))
            return list(road_planes([e], e['axis'].buffer(10), ground))

        for reverse in [True, False]:
            road = limits(reverse, lambda x, y: np.where(y>4, 205, 201))
            for p in road:
                right, left = p[16][::-1] if reverse else p[16]
                self.assertIsNone(right)
                self.assertGreaterEqual(left, 3.5-.75)
                self.assertLess(left, 4)
            for probe in (lambda x, y: np.where((y>4) & (x<2), 205, 201),
                          lambda x, y: np.where(y>4, np.nan, 201),
                          lambda x, y: 201+.04*y):
                self.assertTrue(all(len(p) == 12 for p in limits(reverse, probe)))

    def test_route_checks_the_shared_endpoint(self):
        from terrain_edges import route

        tile = {'drive': [{'id': 'a>b>0', 'pts': [[0, 0], [1, 0]]}, {'id': 'b>c>0', 'pts': [[1, 0], [2, 1]]}]}
        self.assertEqual(list(route(tile, 'a', 'b', 'c').coords), [(0, 0), (1, 0), (2, 1)])
        tile['drive'][1]['pts'][0] = [1, 0.5]
        with self.assertRaisesRegex(ValueError, 'node b'):
            route(tile, 'a', 'b', 'c')

    def test_partial_deck_uses_same_fit_only_at_real_landing(self):
        from shapely import LineString
        from terrain_crossings import layer_spans, road_planes

        axis = LineString([(0, 0), (100, 0)])
        for start, end in [(0, 50), (50, 100)]:
            road = edge('a', 'b', (0, 0), (100, 0))
            road.update(
                axis=axis, hw='secondary', levels=[[0, 3], [end, 0]] if start == 0 else [[0, 0], [start, 3]]
            )
            road['spans'] = layer_spans(road, axis)
            road['parts'] = list(solve([dict(road, levels=None)], lambda x, y: 210 + 0.02 * x))
            parts = list(road_planes([road], axis.buffer(20)))
            ground, deck = [{p[2]: p[1:12] for p in parts if p[0] == level} for level in (0, 3)]
            extensions = [p for p in parts if len(p) > 14 and p[14]]
            self.assertTrue(extensions)
            self.assertTrue(all(p[0] == 0 and p[2] in deck for p in extensions))
            landing = [p for p in parts if p[0] == 3 and len(p) > 12 and p[12] is not None]
            self.assertTrue(landing)
            self.assertTrue(all(p[2] in ground and p[12] == 5 for p in landing))
            common = ground.keys() & deck.keys()
            self.assertTrue(common)
            for x in common:
                self.assertLessEqual(abs(x - 50), 6)
                self.assertEqual(ground[x], deck[x])
            self.assertTrue(all(x >= 44 if start == 0 else x <= 54 for x in ground))

    def test_through_lanes_follow_the_median_across_graph_edges(self):
        import shapely as s
        from terrain_edges import fit_axes, rings

        # The routing line runs too near the median, and a bay opens to
        # the right. Extra asphalt there should not pull the lanes sideways.
        surface = s.box(-4, 0, 8, 92).union(s.box(8, 30, 18, 60))
        tile = {
            'roads': {'road': rings(surface)},
            'drive': [edge('a', 'b', (0, 0), (0, 44)), edge('b', 'c', (0, 44), (0, 92))],
        }
        axes = fit_axes([tile], tile['drive'], 10.75)
        first, second = axes['a>b']['pts'], axes['b>c']['pts']
        self.assertEqual(first[-1], second[0])
        self.assertEqual(first[0], [0, 0])
        for x, y in first + second:
            if y > 12:
                self.assertAlmostEqual(x, 1.375, places=3)

    def test_portal_uses_same_plane_on_the_road_and_in_the_tunnel(self):
        from terrain_edges import portal_planes

        grade = [0, 4, 0, 0, 20000, 0, 2, 0, 20008, 0, 100, 100]
        for entrance in (True, False):
            from shapely import LineString

            path = LineString([(2, 0), (82, 0)] if entrance else [(0, 0), (-80, 0)])
            planes = list(portal_planes(grade, entrance, path, lambda x, y: 200 + 0.04 * x))
            *shoulder, ground, mouth = [p for p in planes if p[0] == 0]
            tunnel, *blend = [p for p in planes if p[0] == -1]
            tail = blend[-1]
            self.assertEqual(tail[11], 0)
            self.assertLess(tail[10], 8)
            self.assertGreater(blend[0][11], 99)
            for a, b in zip([tunnel, *blend], blend):
                self.assertEqual(a[6:10], b[2:6])
                self.assertEqual(a[11], b[10])
                self.assertGreaterEqual(b[10], b[11])
            self.assertEqual(len(shoulder), 2 if entrance else 0)
            for part in shoulder:
                self.assertEqual(part[0], 0)
                self.assertEqual(part[3], -10)
                self.assertEqual(part[7], -10)
                self.assertEqual(part[11], 100)
            self.assertEqual([ground[0], mouth[0], tunnel[0], tail[0]], [0, 0, -1, -1])
            self.assertEqual(mouth[10:12], tunnel[10:12])
            self.assertEqual(mouth[10:12], [100, 100])
            # A two-metre difference from the coarse floor must not
            # start blending away the connection inside the bore.
            self.assertTrue(all(p[12] / 2 >= 2 for p in (tunnel, *blend)))
            for segment in planes:
                for i in [2, 6]:
                    self.assertAlmostEqual(segment[i + 2], 20000 + 4 * segment[i])

    def test_tunnel_needs_the_full_fade_but_not_survey_from_the_next_grid(self):
        from shapely import LineString
        from terrain_edges import portal_planes

        grade = [0, 4, -2, 0, 19996, 0, 0, 0, 20000, 0, 100, 100]

        def floor(x, y):
            self.assertTrue(np.all(x <= length))
            self.assertTrue(np.all(np.diff(x) > 0))
            return 201 + .05*x

        for length in (72, 76.5, 78, 80):
            path = LineString([(0, 0), (length, 0)])
            tail = list(portal_planes(grade, True, path, floor))[-1]
            self.assertEqual(tail[6:9], [72, 0, 20460])
            self.assertEqual(tail[11], 0)
        with self.assertRaises(ValueError):
            list(portal_planes(grade, True, LineString([(0, 0), (71.9, 0)]), floor))

    def test_straight_opening_stops_at_a_corner_but_not_a_gentle_bend(self):
        from shapely import LineString
        from terrain_passages import straight_opening

        for sign in (-1, 1):
            turn = LineString([(0, 0), (0, 3.5), (40*sign, 4)])
            self.assertEqual(straight_opening(turn, [0, 2], [0, 14]), [0, 3.5])
            through = LineString([(0, 0), (0, 3.5), (sign, 16), (40*sign, 17)])
            self.assertEqual(straight_opening(through, [0, 2], [0, 14]), [0, 14])

    def test_portal_follows_bend_and_rejects_reversed_bore(self):
        from shapely import LineString
        from terrain_edges import portal_planes

        grade = [0, 4, -2, 0, 19996, 0, 0, 0, 20000, 0, 100, 100]
        path = LineString([(0, 0), (40, 0), (80, 30)])

        def floor(x, y):
            return 201 + 0.05 * np.where(x <= 40, x, 40 + (x - 40) / 0.8)

        parts = list(portal_planes(grade, True, path, floor))
        self.assertAlmostEqual(parts[-1][8], 20460)
        self.assertAlmostEqual(parts[-1][7], 19.2, delta=0.01)
        with self.assertRaises(ValueError):
            list(portal_planes(grade, True, path.reverse(), floor))

    def test_kerb_stays_flush_only_between_nearby_crossings(self):
        import shapely as s
        from terrain_edges import polygons, rings, short_aprons

        road = {'pts': [[0, 0], [100, 0]], 'width': 10}
        tile = {'structures': [{'polys': rings(s.box(x, -6, x + 5, 6))} for x in (10, 36, 80)]}
        aprons = polygons(list(short_aprons(tile, road)))
        self.assertTrue(aprons.equals(s.box(15, -5, 36, 5)))

    def test_tile_cut_is_shared_before_building_parapets(self):
        import shapely as s
        from terrain_edges import join_slabs, polygons, rings

        west = {'box': [-20, 0, 0, 20], 'structures': [{'level': 2, 'polys': rings(s.box(-8, 3, 0, 14))}]}
        for gap, level in ((0.07, 2), (0.07, 1), (0.5, 2)):
            area = s.Polygon([(gap, 2.66), (0, 14), (8, 14), (8, 2)])
            east = {'box': [0, 0, 20, 20], 'structures': [{'level': level, 'polys': rings(area)}]}
            join_slabs(west, east)
            result = polygons(east['structures'][0]['polys'])
            if level == 2 and gap < 0.1:
                self.assertTrue(result.covers(area))
                self.assertEqual(result.intersection(s.box(*west['box'])).length, 11)
                join_slabs(east, west)
                self.assertTrue(polygons(east['structures'][0]['polys']).equals(result))
            else:
                self.assertTrue(result.equals(area))

    def test_matching_tile_cut_preserves_the_sloping_end_of_a_slab(self):
        import shapely as s
        from terrain_edges import join_slabs, polygons, rings

        edge = s.LineString([(0, 3), (0, 14)])
        area = s.Polygon([(.01, 3), (0, 14), (8, 14), (8, 5)])
        self.assertFalse(s.snap(area, edge, .1).covers(area))
        west = dict(box=[-20, 0, 0, 20], structures=[dict(level=1, polys=rings(s.box(-8, 3, 0, 14)))])
        east = dict(box=[0, 0, 20, 20], structures=[dict(level=1, polys=rings(area))])
        join_slabs(west, east)
        result = polygons(east['structures'][0]['polys'])
        self.assertTrue(result.covers(edge))
        self.assertTrue(result.covers(area))
        self.assertTrue(edge.buffer(.1).covers(result.difference(area)))
        join_slabs(east, west)
        self.assertTrue(polygons(east['structures'][0]['polys']).equals(result))

    def test_one_anchor_repairs_a_whole_cut_split_at_lane_boundaries(self):
        import shapely as s
        from terrain_edges import join_slabs, polygons, rings

        edge = s.LineString([(0, 3), (0, 6), (0, 9), (0, 14)])
        source = s.Polygon([(-8, 3), *edge.coords, (-8, 14)])
        # Only the last of the three pieces touches the facing slab.
        area = s.Polygon([(.01, 3), (0, 14), (8, 14), (8, 5)])
        west = dict(box=[-20, 0, 0, 20], structures=[dict(level=1, polys=rings(source))])
        east = dict(box=[0, 0, 20, 20], structures=[dict(level=1, polys=rings(area))])
        join_slabs(west, east)
        result = polygons(east['structures'][0]['polys'])
        self.assertTrue(result.covers(edge))
        self.assertTrue(result.covers(area))
        self.assertTrue(edge.buffer(.1).covers(result.difference(area)))
        join_slabs(west, east)
        self.assertTrue(polygons(east['structures'][0]['polys']).equals(result))
        self.assertTrue(polygons(west['structures'][0]['polys']).equals(source))

    def test_local_repair_respects_paving_and_asymmetric_kerbs(self):
        import shapely as s
        from terrain_crossings import surfaces
        from terrain_edges import polygons, rings

        road = dict(
            edge('a', 'b', (0, 0), (30, 0)),
            hw='residential',
            lanes=None,
            oneway=False,
            axis=s.LineString([(0, 0), (30, 0)]),
            kerb=[1.8, 3],
            spans=[(0, 30, 0)],
        )
        paving = s.box(0, 2.4, 30, 4)
        tile = {'box': [0, -5, 30, 5], 'roads': {'pavement': rings(paving)}}
        surfaces({(0, 0): tile}, [road], {road['id']: road})
        asphalt = polygons(tile['roads']['road'])
        self.assertAlmostEqual(asphalt.area, 30 * (2.4 + 1.8))
        self.assertTrue(polygons(tile['roads']['pavement']).equals(paving))
        self.assertTrue(asphalt.covers(s.Point(10, 2.3)))

    def test_flat_road_ends_join_at_the_outer_kerb_in_either_direction(self):
        import shapely as s
        from terrain_crossings import surfaces
        from terrain_edges import polygons, rings

        # A bend with a width change. Closing it with a round cap would
        # move the kerb, and leaving it open runs kerbs across the lane.
        def segment(u, v, p, q, half):
            axis = s.LineString([p, q])
            return dict(edge(u, v, p, q), hw='primary', lanes=1, oneway=False, axis=axis,
                        kerb=[half, half], spans=[(0, axis.length, 0)])

        bend = s.Polygon([(0, 0), (0, -3), (1.2, -1.6)])
        a = segment('a', 'b', (-10, 0), (0, 0), 3)
        b = segment('b', 'c', (0, 0), (8, 6), 2)
        for reverse, surveyed in itertools.product((False, True), repeat=2):
            edges = [a, segment('c', 'b', (8, 6), (0, 0), 2) if reverse else b]
            road = {}
            if surveyed:
                # The actual ends can extend past the estimated lane.
                road['road'] = rings(a['axis'].buffer(4, cap_style='flat').union(
                    b['axis'].buffer(3, cap_style='flat')))
            tile = {'box': [-20, -20, 20, 20], 'roads': road}
            surfaces({(0, 0): tile}, edges, {e['id']: e for e in edges})
            shape = polygons(road['road'])
            self.assertLess(bend.difference(shape).area, .0001)
            self.assertEqual(shape.covers(s.Point(.5, -3)), surveyed)
            self.assertFalse(shape.covers(s.Point(.5, -4)))

    def test_road_join_keeps_refuges_and_skips_forks(self):
        import shapely as s
        from terrain_crossings import surfaces
        from terrain_edges import polygons, rings

        def arm(name, q):
            axis = s.LineString([(0, 0), q])
            return dict(edge('b', name, (0, 0), q), hw='primary', lanes=1, oneway=False,
                        axis=axis, kerb=[3, 3], spans=[(0, axis.length, 0)])

        edges = [arm('a', (-10, 0)), arm('c', (8, 6))]
        refuge = s.box(.2, -2.35, .6, -1.7)
        for fork in (False, True):
            road = {'pavement': rings(refuge)}
            tile = {'box': [-20, -20, 20, 20], 'roads': road}
            graph = {e['id']: e for e in edges}
            if fork:
                graph['side'] = arm('side', (0, 10))
            surfaces({(0, 0): tile}, edges, graph)
            shape = polygons(road['road'])
            self.assertEqual(shape.covers(s.Point(.25, -1)), not fork)
            self.assertEqual(shape.intersection(refuge).area, 0)
            self.assertTrue(polygons(road['pavement']).equals(refuge))

    def test_ribbon_clip_discards_edge_and_corner_contacts_only(self):
        import shapely as s
        from terrain_crossings import clipped_union

        bounds = s.box(0, 0, 10, 10)
        edge_touch = s.box(2, 10, 4, 12)
        corner_touch = s.box(10, -2, 12, 0)
        for contact in (edge_touch, corner_touch):
            self.assertTrue(clipped_union([contact])(bounds).is_empty)
        # A strip crossing the border by a millimetre still owns real surface.
        strip = s.box(-1, 3, .001, 6)
        ring = s.box(2, 1, 7, 8).difference(s.box(3, 3, 5, 6))
        area = clipped_union([strip, ring, edge_touch, corner_touch])(bounds)
        self.assertTrue(area.equals(ring.union(strip.intersection(bounds))))

    def test_tangent_neighbour_cannot_change_a_bend_or_its_protected_gap(self):
        import shapely as s
        from terrain_crossings import surfaces
        from terrain_edges import polygons, rings

        def segment(a, b, p, q):
            axis = s.LineString([p, q])
            return dict(edge(a, b, p, q), hw='primary', lanes=1, oneway=False,
                        axis=axis, kerb=[3, 3], spans=[(0, axis.length, 0)])

        bend = [segment('b', 'a', (0, 0), (-10, 0)), segment('b', 'c', (0, 0), (8, 6))]
        tangent = segment('d', 'e', (0, 23), (10, 23))
        for protected in (True, False):
            # With parking in the bend, the entire cap disappears before
            # subtracting the existing road. Otherwise it must be joined.
            areas = {'parking': rings(s.box(-1, -5, 4, 0))} if protected else {}
            results = []
            for edges in (bend, bend + [tangent]):
                tile = {'box': [-20, -20, 20, 20], 'roads': {}, 'areas': areas}
                surfaces({(0, 0): tile}, edges, {e['id']: e for e in edges})
                results.append(polygons(tile['roads']['road']))
            self.assertTrue(results[0].equals(results[1]))
            self.assertEqual(results[1].covers(s.Point(.25, -1)), not protected)

    def test_bend_subtraction_stops_when_covered_and_keeps_real_holes(self):
        import shapely as s
        from terrain_crossings import close_bends

        cap = s.box(0, 0, 3, 2)
        island = s.box(1, .5, 2, 1.5)
        road = s.GeometryCollection([cap.difference(island)])
        self.assertIsNone(close_bends(road, [cap], cap))
        self.assertIsNone(close_bends(road, [cap], island))
        self.assertTrue(close_bends(road, [cap], s.Polygon()).equals(cap))

    def test_bend_union_excludes_coincident_lines_left_after_subtraction(self):
        import shapely as s
        from terrain_crossings import close_bends

        # A coincident edge after subtracting another layer can leave a
        # line as well as a real polygon, even away from a tile boundary.
        base = s.box(-2, -2, 0, 2)
        line = s.LineString([(0, 0), (3, 0)])
        ground = s.GeometryCollection([base, line])
        gap = s.box(-1, -1, 2, 1)
        keep = s.box(.5, -.5, 1, .5)
        filled = close_bends(ground, [gap], keep)
        self.assertTrue(filled.equals(base.union(gap.difference(keep))))
        self.assertEqual(filled.geom_type, 'Polygon')

    def test_split_road_ends_follow_each_rounded_vertex(self):
        import shapely as s
        from terrain_crossings import cap_gaps, ground_turns

        # A surveyed shoulder stops a few millimetres off the centre
        # strip's normal. A triangle from the longest two ends alone
        # would leave a very narrow hole with its own pair of kerbs.
        joint = (0, 0)
        incoming = dict(edge('a', 'b', (-10, 0), joint), spans=[(0, 10, 0)])
        outgoing = dict(edge('b', 'c', joint, (8, 6)), spans=[(0, 10, 0)])
        degree = {'a': 1, 'b': 2, 'c': 1}
        turns = ground_turns([incoming, outgoing], degree)
        gap = [joint, (-.004, -1.5), (0, -3), (1.8, -2.4), (.9, -1.2)]
        for ring in (gap, gap[::-1]):
            [fill] = cap_gaps([[ring]], turns)
            self.assertTrue(fill.equals(s.Polygon(gap)))

        unrelated = [joint, (-.1, -3), (1.8, -2.4)]
        self.assertFalse(list(cap_gaps([[unrelated]], turns)))
        for layer in (-1, 1):
            crossing = dict(outgoing, spans=[(0, 3, layer), (3, 10, 0)])
            self.assertFalse(ground_turns([incoming, crossing], degree))

    def test_crossed_island_survives_lane_repair_across_tile_cuts(self):
        import shapely as s
        from terrain_crossings import surfaces
        from terrain_edges import polygons, rings

        # The crossing and paving are on the first tile. The grass nose
        # projects into the next. A separate hole in the asphalt is real
        # missing coverage and must still be filled by the travel lane.
        island = s.box(7, -1, 17, 1)
        paving = s.box(8, -1, 10, 1)
        missing = s.box(2, -.5, 4, .5)
        expected = s.box(0, -5, 24, 5).difference(island)
        for oneway, reverse in itertools.product((False, True), repeat=2):
            route = dict(edge('a', 'b', (0, 0), (24, 0)), hw='secondary', lanes=2, oneway=oneway,
                         axis=s.LineString([(0, 0), (24, 0)]), kerb=[4, 4], spans=[(0, 24, 0)])
            blocks = [s.box(0, -6, 11, 6), s.box(11, -6, 24, 6)]
            kind = 'pavement_asphalt' if reverse else 'pavement'
            tiles = {}
            for i in ([1, 0] if reverse else [0, 1]):
                block = blocks[i]
                tile = {'box': block.bounds, 'roads': {'road': rings(expected.difference(missing).intersection(block))}}
                if not i:
                    tile['roads'][kind] = rings(paving)
                    tile['crossings'] = [[(9, -5), (9, 0), (9, 5)]]
                tiles[i, 0] = tile
            surfaces(tiles, [route], {route['id']: route})
            result = polygons([q for t in tiles.values() for q in t['roads']['road']])
            self.assertTrue(result.equals(expected))
            self.assertTrue(polygons(tiles[0, 0]['roads'][kind]).equals(paving))

    def test_open_edges_and_broad_blocks_are_not_refuges(self):
        import shapely as s
        from terrain_refuges import surveyed_refuges
        from terrain_edges import rings

        # Even if the paving touches a mapped crossing, a thin fragment
        # can belong to a larger plaza across the tile boundary.
        boxes = [s.box(0, -9, 10, 9), s.box(10, -9, 20, 9)]
        for gap in (s.box(6, -1, 22, 1), s.box(5, -5, 15, 5)):
            tiles = [{'box': b.bounds, 'roads': {'road': rings(b.difference(gap))}} for b in boxes]
            tiles[0]['roads']['pavement'] = rings(s.box(7, -1, 9, 1))
            tiles[0]['crossings'] = [[(8, -7), (8, 7)]]
            self.assertFalse(surveyed_refuges({(i, 0): t for i, t in enumerate(tiles)}))

    def test_island_proof_can_read_beyond_the_output_window(self):
        import shapely as s
        from terrain_refuges import surveyed_refuges
        from terrain_edges import rings

        gap = s.box(2, -1, 25, 1)
        tiles = {}
        for i in range(3):
            block = s.box(i * 10, -5, (i + 1) * 10, 5)
            tiles[i, 0] = {'box': block.bounds, 'roads': {'road': rings(block.difference(gap))}}
        tiles[0, 0]['crossings'] = [[(6, -4), (6, 4)]]
        tiles[0, 0]['roads']['pavement'] = rings(s.box(4, -1, 8, 1))
        window = {(0, 0): tiles[0, 0]}
        self.assertFalse(surveyed_refuges(window))
        local = surveyed_refuges(window, lambda i, j: tiles.get((i, j)))
        self.assertEqual(local.keys(), window.keys())
        self.assertTrue(local[0, 0].equals(surveyed_refuges(tiles)[0, 0]))

    def test_refuge_keeps_staggered_legs_whole_and_visible_across_tiles(self):
        import shapely as s
        from terrain_edges import rings
        from terrain_refuges import crossing_legs

        # The lower arm straddles a tile cut. Its stripe ends reach a
        # third tile that has neither the footway nor the road centre.
        island = s.box(-4, -1, 4, 1)
        road = s.box(-6, -6, 6, 6).difference(island)
        boxes = [s.box(-6, -7, 1.75, -3), s.box(-6, -3, 1.75, 7), s.box(1.75, -7, 6, 7)]
        path = [[(1, -6), (1, -3)], [(1, -3), (1, 0), (-2, 0), (-2, 6)]]
        for reverse in [False, True]:
            tiles = {i: {'box': b.bounds, 'roads': {'road': rings(b.intersection(road))}}
                     for i, b in enumerate(boxes)}
            for i, pts in enumerate(path):
                tiles[i]['crossings'] = [pts[::-1] if reverse else pts]
            tiles[1]['crossings'].insert(0, [(-5, -2), (-5, 6)])
            tiles[1]['drive'] = [
                dict(edge('a', 'b', (-6, 0), (6, 0)), hw='secondary'),
                dict(edge('c', 'd', (-6, 3), (6, 3)), hw='primary', bridge=True),
                dict(edge('e', 'f', (-6, -3), (6, -3)), hw='primary', tunnel=True),
            ]
            crossing_legs(tiles, {1: island})
            lower, upper, side = [t['refugeCrossings'] for t in tiles.values()]
            self.assertEqual([lower['skip'], upper['skip'], side['skip']], [[0], [1], []])
            self.assertEqual(lower['legs'], side['legs'])
            [leg] = lower['legs']
            self.assertIn(leg, upper['legs'])
            self.assertEqual(sorted(leg[:2]), [[1, -6], [1, -1]])
            [other] = [a for a in upper['legs'] if a != leg]
            self.assertEqual(sorted(other[:2]), [[-2, 1], [-2, 6]])
            for item in (leg, other):
                self.assertEqual(item[2:], [[1, 0], 'secondary'])

    def test_refuge_needs_a_matching_ground_street_before_replacing_paint(self):
        import shapely as s
        from terrain_edges import rings
        from terrain_refuges import crossing_legs

        island = s.box(-2, -1, 2, 1)
        road = s.box(-5, -4, 5, 4).difference(island)
        t = {'box': road.bounds, 'roads': {'road': rings(road)}, 'crossings': [[(0, -4), (0, 4)]]}
        for e in [dict(edge('a', 'b', (0, -4), (0, 4)), hw='service'),
                  dict(edge('a', 'b', (-5, 0), (5, 0)), hw='primary', level=1)]:
            t['drive'] = [e]
            crossing_legs({0: t}, {0: island})
            self.assertNotIn('refugeCrossings', t)

    def test_road_rings_round_thin_holes_without_crossing_a_kerb(self):
        import shapely as s
        from terrain_crossings import road_rings

        ground = s.box(0, 0, 12, 4).difference(s.box(3, .00002, 6, 2)).difference(s.box(8, 1, 8.00001, 2))
        self.assertTrue(ground.is_valid)
        [part] = road_rings(ground)
        rounded = s.Polygon(part[0], part[1:])
        self.assertTrue(rounded.is_valid)
        self.assertTrue(rounded.equals(s.box(0, 0, 12, 4).difference(s.box(3, 0, 6, 2))))

    def test_pavement_overlap_leaves_one_travel_lane(self):
        import shapely as s
        from terrain_crossings import surfaces
        from terrain_edges import polygons, rings

        road = dict(
            edge('a', 'b', (0, 0), (20, 0)),
            hw='residential',
            lanes=None,
            oneway=False,
            axis=s.LineString([(0, 0), (20, 0)]),
            kerb=[2, 2],
            spans=[(0, 20, 0)],
        )
        tile = {'box': [0, -6, 20, 6], 'roads': {'pavement': rings(s.box(0, 0.5, 20, 4))}}
        surfaces({(0, 0): tile}, [road], {road['id']: road})
        self.assertTrue(polygons(tile['roads']['road']).covers(s.Point(10, 1.3)))
        self.assertTrue(polygons(tile['roads']['pavement']).covers(s.Point(10, 1.6)))

    def test_apron_reaches_skew_abutment_but_skips_separate_crossing(self):
        import shapely as s
        from terrain_crossings import landing_strips

        slab = s.Polygon([(-15, -5), (19, -5), (19, 5), (-9, 5)])
        other = s.box(-26, -5, -21, 5)
        outlines = {1: slab.union(other)}
        for reverse in [False, True]:
            axis = s.LineString([(-32, 0), (12, 0)])
            spans = [(0, 32, 0), (32, 44, 1)]
            if reverse:
                axis = axis.reverse()
                spans = [(0, 12, 1), (12, 44, 0)]
            parts = landing_strips([{'axis': axis, 'spans': spans}], 6, outlines)
            road = s.union_all([g for z, g in parts if z == 1])
            self.assertLess(slab.intersection(s.box(-16, -2.9, 12, 2.9)).difference(road).area, 1e-8)
            self.assertTrue(road.disjoint(other))

    def test_deck_width_requires_matching_bridge_and_measured_kerbs(self):
        import shapely as s
        from terrain_crossings import measured_beds, measured_infill
        from terrain_edges import polygons, rings

        road = {'axis': s.LineString([(0, 0), (40, 0)]), 'width': 6, 'kerb': [6, 5], 'spans': [(0, 40, 1)]}
        pieces = rings(s.box(0, -3, 40, 3)) + rings(s.box(0, 6, 40, 7))
        for level, divided, mapped, expected in [
            (1, False, True, True), (1, True, True, False), (1, False, False, False), (2, False, True, False)
        ]:
            slab = {'polys': pieces.copy(), 'level': level}
            bridge = rings(s.box(0, -4, 40, 7)) if mapped else []
            bed = measured_beds([dict(road, oneway=divided)]).get(level, s.Polygon())
            area = polygons(slab['polys'])
            outline = area.union(measured_infill(area, polygons(bridge), bed))
            self.assertEqual(outline.covers(s.Point(20, 4)), expected)
            self.assertFalse(outline.covers(s.Point(20, -5)))
            self.assertFalse(outline.covers(s.Point(20, 5.5)))

    def test_existing_bridge_uses_the_same_kerbs_on_both_sides_of_a_tile_edge(self):
        import shapely as s
        from terrain_crossings import deck_carriageways, surfaces
        from terrain_edges import polygons, rings

        edge = dict(id='u>v>0', u='u', v='v', axis=s.LineString([(0, 0), (40, 0)]),
                    pts=[[0, 0], [40, 0]], width=6, kerb=[5, 4], oneway=False,
                    hw='secondary', lanes=2, bridge=True, spans=[(0, 40, 1)],
                    deck=[[0, 0, 6, 4], [40, 0, 5, 6]])
        tiles = {}
        for i in range(2):
            x = i * 20
            slab = s.box(x, -8, x + 20, 8)
            physical = s.box(x, -6.5, x + 20, 5.5)
            tiles[i, 0] = dict(box=slab.bounds, drive=[], roads={'bridge': rings(physical)},
                               structures=[dict(level=1, kind='bridge', polys=rings(slab))])
        surfaces(tiles, [edge], {edge['id']: edge})
        for i, t in enumerate(tiles.values()):
            slab = t['structures'][0]
            self.assertAlmostEqual(polygons(slab['polys']).area, 320)
            surface = slab['deckSurface']
            street = polygons(surface['road'])
            self.assertAlmostEqual(street.intersection(s.LineString([(20, -8), (20, 8)])).length, 10.5)
            self.assertAlmostEqual(street.union(polygons(surface['pavement'])).area, 320)
            self.assertTrue(street.covers(s.Point(20*i+10, -5)))
            self.assertFalse(street.covers(s.Point(20*i+19, 5.8)))
        for unsupported in (dict(oneway=True), dict(kerb=[5, 2]), dict(deck=None), dict(surface='gravel')):
            self.assertEqual(deck_carriageways([dict(edge, **unsupported)]), {})

    def test_skew_deck_pavement_stops_at_carriageway(self):
        import shapely as s
        from terrain_edges import deck_partition, polygons

        # The end of the slab cuts through the road at a fractional
        # coordinate. A sliver along the end is visible even at zero area.
        area = s.Polygon([(0, 0), (12, 0), (12, 9.03), (0, 10)])
        left, right = s.box(0, -1, 5, 11), s.box(7, -1, 12, 11)
        for strips in ([left, right], [right, left]):
            surface = {}
            deck_partition(surface, area, strips)
            median = polygons(surface['pavement'])
            self.assertEqual(median.bounds[::2], (5, 7))
            self.assertEqual(len(surface['pavement'][0][0]), 4)
            self.assertEqual(median.intersection(polygons(surface['road'])).area, 0)

    def test_deck_partition_handles_touching_slab_and_corner(self):
        import shapely as s
        from terrain_edges import deck_partition, polygons

        deck = s.union_all([s.box(0, 0, 6, 6), s.box(8, 2, 10, 4), s.box(8, 6, 10, 8)])
        strip = s.box(2, 1, 8, 6)
        self.assertEqual(deck.intersection(strip).geom_type, 'GeometryCollection')
        surface = {}
        deck_partition(surface, deck, [strip])
        road, foot = (polygons(surface[key]) for key in ('road', 'pavement'))
        self.assertTrue(road.equals(s.box(2, 1, 6, 6)))
        self.assertTrue(road.union(foot).equals(deck))
        self.assertEqual(road.intersection(foot).area, 0)

    def test_deck_partition_preserves_existing_road_at_fork(self):
        import shapely as s
        from terrain_edges import deck_partition, polygons, rings

        surface = {'road': rings(s.box(0, 0, 3, 10)), 'continuation': ['a', 'b']}
        deck_partition(surface, s.box(0, 0, 12, 10), [s.box(6, -2, 10, 11)])
        self.assertEqual(polygons(surface['road']).area, 70)
        self.assertEqual(surface['pavement'], [])

    def test_merge_follows_outgoing_lanes_instead_of_graph_node(self):
        import shapely as s
        from terrain_edges import markings, merge_paint

        main = {'pts': [[0, -60], [0, -40], [0, 0]], 'width': 7.5}
        slip = {'pts': [[28, -65], [12, -50], [8, -38], [0, 0]], 'width': 4.25}
        axis = s.LineString([(0, 0), (0, 40)])
        approach = {'pts': [[0, -100], [0, -60]], 'kerb': [6.8, 3.5]}
        stripes = list(merge_paint(main, slip, axis, 10.75, approach))
        continuation = list(markings(axis, 10.75, 3))
        for i, p in enumerate(stripes):
            self.assertTrue(p.is_simple)
            for q in stripes[:i]:
                self.assertFalse(p.crosses(q))
        for stripe in continuation:
            if stripe.coords[0][1] == 0:
                gap = min(stripe.distance(p) for p in stripes if abs(p.coords[-1][0] - stripe.coords[0][0]) < 1)
                self.assertAlmostEqual(gap, 0 if stripe.length > 3 else 6, delta=0.02)

    def test_profile_fits_adjacent_tile_across_oblique_cut(self):
        from terrain_crossings import distribute

        profile = [[0, 5, x, 0, 21000, 0, x - 2, -1, 21000, 0, 100, 100] for x in range(8, -14, -2)]
        west = {'i': 59, 'j': 61, 'box': [-20, -20, 0, 20]}
        east = {'i': 60, 'j': 61, 'box': [0, -20, 20, 20]}
        for tile in (west, east):
            tile["magistrala"] = list(distribute(tile, profile))

        def shared(t):
            return [q for q in t['magistrala'] if abs(q[2]) < 8]

        self.assertTrue(shared(west))
        self.assertEqual(shared(west), shared(east))

    def test_approach_paint_ignores_tangencies_and_empty_deck_remainders(self):
        import shapely as s
        from terrain_crossings import approach_stripes

        bounds = s.box(-1, -3, 10, 3)
        ground = s.GeometryCollection([s.box(4, -1, 8, 1), s.LineString([(8, 0), (10, 0)])])
        marks = s.MultiLineString([[(0, 0), (3, 0)], [(4, 0), (11, 0)]])
        self.assertEqual(approach_stripes(marks, bounds, bounds, ground), [])
        self.assertEqual(approach_stripes(marks, bounds, s.box(-1, -2, 5, 2), ground), [[[5, 0], [8, 0]]])

    def test_stripes_continue_through_skew_joint(self):
        import shapely as s
        from terrain_edges import lines, markings

        axis = s.LineString([(0, 0), (20, 0), (45, 2)])
        deck = s.Polygon([(18, -10), (22, 10), (50, 10), (50, -10)])
        stripes = list(markings(axis, 10.75, 3))
        self.assertGreater(len(stripes), 4)
        for stripe in stripes:
            pieces = lines(stripe.intersection(deck)) + lines(stripe.difference(deck))
            self.assertAlmostEqual(sum(s.LineString(p).length for p in pieces), stripe.length, places=3)

    def test_ramp_wall_meets_the_oblique_face_only_on_its_own_slab(self):
        import shapely as s
        from terrain_edges import join_ramp_wall

        def join(slab, reverse=False):
            run = [dict(x=x, y=-3, hi=210+.01*x, lo=205, back=[x, -1]) for x in range(-10, 0)]
            join_ramp_wall(run[::-1] if reverse else run, slab, (0, 0))
            return run

        deck = s.Polygon([(-.4, -4), (15, -4), (15, 4), (.4, 4)])
        for reverse in [False, True]:
            run = join(deck, reverse)
            self.assertTrue(run[-1]['joined'])
            self.assertAlmostEqual(run[-1]['x'], -.3)
            self.assertAlmostEqual(run[-1]['back'][0], -.1)
            self.assertAlmostEqual(run[-1]['hi'], 209.997)
            self.assertEqual(run[-1]['lo'], 205)
            self.assertNotIn('joined', run[0])
        for slab in (s.box(4, -10, 8, 10), s.box(0, -4, 8, -2),
                     deck.difference(s.box(-1, -2.5, 2, -1.5)), s.GeometryCollection()):
            self.assertNotIn('joined', join(slab)[-1])

    def test_wall_stays_on_lower_side_and_follows_grade(self):
        from shapely import LineString
        from terrain_edges import ramp_wall

        axis = LineString([(0, 0), (120, 0)])
        parts = [[0, 4, i, 0, 21000 + i * 5, 0, i + 2, 0, 21010 + i * 5, 0, 100, 100] for i in range(0, 120, 2)]
        self.assertFalse(list(ramp_wall(parts, lambda x, y: 210 + 0.05 * x, axis=axis, offset=5.05)))
        (wall,) = ramp_wall(parts, lambda x, y: 205 + 0.05 * x, axis=axis, offset=5.05)
        self.assertGreater(len(wall), 60)
        for p in wall:
            self.assertAlmostEqual(p['hi'] - p['lo'], 5, delta=0.2)
            self.assertAlmostEqual(p['y'], 5.05)
            self.assertLess(p['back'][1], p['y'])

    def test_kerb_halo_includes_diagonal_ground_but_excludes_decks(self):
        from types import SimpleNamespace

        from shapely import box
        from terrain_edges import kerb_halo, polygons, rings

        corner = rings(box(10, 10, 12, 12))
        east = rings(box(10, 2, 15, 3))
        north = rings(box(3, 10, 5, 14))
        neighbours = {
            (1, 1): {'roads': {'road': corner}, 'areas': {}},
            (1, 0): {'roads': {'sett': east}, 'areas': {}},
            (0, 1): {'roads': {'bridge': rings(box(6, 10, 8, 12))}, 'areas': {'parking': north}},
        }
        m = SimpleNamespace(tile=lambda i, j: neighbours.get((i, j)))
        tile = {'i': 0, 'j': 0, 'box': [0, 0, 10, 10]}
        halo = polygons(kerb_halo(m, tile))
        self.assertTrue(halo.equals(polygons(corner + east + north).intersection(box(-.5, -.5, 10.5, 10.5))))
        self.assertEqual(polygons(corner).area, 4)

    def test_kerb_join_crosses_tile_edge_without_changing_structure(self):
        from types import SimpleNamespace

        from terrain_edges import kerb_joins, polygons

        shape = [[[[10, 4], [50, 4], [50, 6], [10, 6]]]]
        neighbor = {'roads': {}, 'areas': {}, 'structures': [{'polys': shape}]}
        m = SimpleNamespace(tile=lambda i, j: neighbor)
        tile = {'i': 0, 'j': 0, 'box': [0, 0, 10, 10]}
        self.assertEqual(kerb_joins(m, tile, [(0, 0)]), [])
        halo = kerb_joins(m, tile, [(0, 0), (1, 0)])
        self.assertEqual(polygons(halo).bounds, (10, 4, 35, 6))
        self.assertEqual(polygons(shape).area, 80)

    def test_wall_on_right_faces_out_and_keeps_crossfall(self):
        from shapely import LineString
        from terrain_edges import ramp_wall

        parts = [[0, 4, i, 0, 21000, 20, i + 2, 0, 21000, 20, 100, 100] for i in range(0, 80, 2)]
        axis = LineString([(0, 0), (80, 0)])
        (wall,) = ramp_wall(parts, lambda x, y: 205 + 0 * x, axis=axis, offset=-6)
        self.assertLess(wall[0]['x'], wall[-1]['x'])
        for p in wall:
            self.assertAlmostEqual(p['hi'], 210.12)
            self.assertGreater(p['back'][1], p['y'])

    def test_a_sloped_bank_needs_a_gradual_rise_in_both_surveys(self):
        from terrain_edges import sloped_bank

        for side in (-1, 1):
            run = [dict(x=x, y=0, hi=206, lo=204.5, back=[x, side*2]) for x in range(10)]
            grade = lambda x, y: np.minimum(206., 205.5 + .52*side*y)
            wall = lambda x, y: np.where(side*y < 0, 204, 206)
            self.assertTrue(sloped_bank(run, grade, grade))
            self.assertFalse(sloped_bank(run, wall, grade))
            self.assertFalse(sloped_bank(run, grade, wall))
            self.assertFalse(sloped_bank(run, grade, lambda x, y: np.full_like(x, np.nan)))

    def test_fork_shares_only_a_continuous_parallel_bank_at_the_same_height(self):
        from terrain_edges import outer_banks

        def wall(s, z=204, inward=-2, n=14):
            return [dict(x=x, y=s, hi=z, lo=200, graded=True, back=[x, s+inward]) for x in range(n)]

        lip = wall(1.2)
        for a in (wall(.5), wall(.5, n=13)[::-1]):
            self.assertEqual(outer_banks([a, lip]), [lip])
            self.assertEqual(outer_banks([lip, a]), [lip])
        for a in (wall(0, 203), wall(.5, inward=2), wall(.5, n=23), wall(-2)):
            self.assertEqual(outer_banks([lip, a]), [lip, a])

    def test_an_upper_link_needs_continuous_support_from_the_wheel_to_the_kerb(self):
        from shapely import LineString
        from terrain_crossings import ramp_shoulder

        parts = [[0, 5, x, 0, 20000, 0, x+2, 0, 20000, 0, 100, 100] for x in range(0, 24, 2)]
        road = dict(width=4.25, parts=parts)
        for side in (-1, 1):
            lip = LineString([(4, side*6), (16, side*6)])
            lower = lambda x, y: np.full_like(x, 194.)
            good = lambda x, y: np.where(y*side <= 5, 200., 194.)
            result = ramp_shoulder(road, side, 5, lip, lower, good)
            np.testing.assert_array_equal(result[2:8], 5.)
            self.assertFalse(result[9:].any())
            for photo in (lower, lambda x, y: np.where(x == 7, 200., 194.),
                          lambda x, y: np.where((y*side > 3) & (y*side < 4), 194., 200.)):
                self.assertFalse(ramp_shoulder(road, side, 5, lip, lower, photo).any())
            for outside, expected in [(201., 5.), (194., 4.21875), (206., 4.21875)]:
                photo = lambda x, y: np.where(y*side < 5, 200., outside)
                result = ramp_shoulder(road, side, 5, lip, lower, photo)
                np.testing.assert_allclose(result[2:8], expected)

    def test_only_a_continuous_outside_contour_can_replace_a_ramp_wall(self):
        import shapely as s
        from terrain_edges import follows_outer_face, rings

        for side in (-1, 1):
            run = [dict(x=x, y=10, back=[x, 10 + 2 * side], graded=True) for x in range(2, 17)]
            def matches(geometry):
                return follows_outer_face(run, dict(
                    box=[0, 0, 20, 20], terraces=[dict(polys=[]), dict(polys=rings(geometry))]))
            y = 10 - side
            self.assertTrue(matches(s.box(1, y, 18, y - 4 * side)))
            self.assertFalse(matches(s.box(1, 10 + side, 18, 10 + 4 * side)))
            self.assertFalse(matches(s.box(1, y, 10, y - 4 * side)))
            self.assertFalse(matches(s.box(1, y, 18, y - .5 * side)))
            self.assertFalse(matches(s.box(1, y, 18, y - 4 * side).union(s.box(8, y, 18, 10))))

    def test_bank_slopes_cross_the_tile_cut_without_a_second_wall(self):
        from terrain_crossings import share_bank_slopes

        def wall(x, graded=True):
            return [dict(x=x, y=y, lo=200, hi=205, back=[x-2, y], graded=graded) for y in range(0, 15)]

        lip = wall(19)
        owner = dict(box=[0, 0, 20, 20], corridorWalls=[lip, wall(17), wall(19.5, False)])
        east = dict(box=[20, 0, 40, 20])
        north = dict(box=[0, 20, 20, 40])
        share_bank_slopes({(0, 0): owner, (1, 0): east, (0, 1): north})
        self.assertEqual(east['corridorHalo'], [lip])
        self.assertNotIn('corridorWalls', east)
        self.assertNotIn('corridorHalo', north)
        self.assertNotIn('corridorHalo', owner)

    def test_a_graded_ramp_trims_the_same_contour_on_both_tiles(self):
        import shapely as s
        from terrain_crossings import share_bank_slopes
        from terrain_edges import polygons, rings, trim_overlaps

        lip = [dict(x=19, y=y, graded=True) for y in [0, 14]]
        owner = dict(box=[0, 0, 20, 20], corridorWalls=[lip])
        east = dict(box=[20, 0, 40, 20])
        share_bank_slopes({(0, 0): owner, (1, 0): east})
        for tile in [owner, east]:
            tile['terraces'] = [dict(label=1, polys=rings(s.box(*tile['box'])))]
            trim_overlaps(tile)
        seam = s.LineString([(20, 0), (20, 20)])
        west_cut, east_cut = [seam.intersection(polygons(t['terraces'][0]['polys'])) for t in (owner, east)]
        self.assertAlmostEqual(west_cut.length, east_cut.length, places=3)
        self.assertLess(east_cut.length, 5)

    def test_tunnel_tracks_share_sections_and_use_distinct_tips(self):
        from terrain_edges import tram_underpass

        def tile(ring, x):
            bore = {'level': -1, 'polys': [[ring]]}
            # The closer track ends first. Both sides would choose that
            # same tip if matched independently by distance.
            rails = [
                {'kind': 'tram', 'pts': [[x, 5], [2 * x, 5]]},
                {'kind': 'tram', 'pts': [[x * 1.1, 2], [2 * x, 2]]},
            ]
            return {
                'box': [min(2 * x, 0), 0, max(2 * x, 0), 10],
                'structures': [bore],
                'rails': rails,
                'deckRails': [],
            }

        west = tile([[0, 0], [-10, 0], [-10, 8], [0, 8]], -15)
        east = tile([[10, 0], [0, 0], [0, 8], [10, 8]], 15)
        services = [{'pts': [[-15, 5], [0, 5], [15, 5]]}, {'pts': [[16.5, 2], [0, 2], [-16.5, 2]]}]
        tram_underpass(west, east, services, lambda x, y: 200 + x * 0, 198)
        for t, end in [(west, 0), (east, -1)]:
            surface = {tuple(r['pts'][0]) for r in t['rails'][:2]}
            self.assertEqual(surface, {tuple(r['pts'][end]) for r in t['deckRails']})
            self.assertTrue(all(p[0] == -1 for p in t['magistrala']))
        self.assertEqual([r['pts'][-1] for r in west['deckRails']], [r['pts'][0] for r in east['deckRails']])

    def test_cutting_continues_across_tile_in_both_track_directions(self):
        from shapely import LineString
        from terrain_edges import tram_cutting

        def tile(a, b):
            return {
                'box': [a, -10, b, 10],
                'rails': [{'kind': 'tram', 'pts': [[a, 2], [b, 2]]}, {'kind': 'tram', 'pts': [[b, -2], [a, -2]]}],
            }

        first, second = tile(0, 30), tile(30, 80)
        tram_cutting(first, second, LineString([(0, -6), (0, 6)]), lambda x, y: 200 + x * 0.05 + (x < 3) * 4)
        for t in (first, second):
            for part in t['magistrala']:
                self.assertAlmostEqual(part[4], 20000 + 5 * part[2], delta=0.01)
        for y in (-2, 2):

            def seam(t, y=y):
                return [p for p in t['magistrala'] if p[3] == y and p[2] <= 34 and p[6] >= 26]

            self.assertTrue(seam(first))
            self.assertEqual(seam(first), seam(second))
            self.assertTrue(all(p[10:12] == [100, 100] for p in seam(first)))
        self.assertEqual(second['magistrala'][-1][11], 0)

    def test_tram_bed_preserves_seam_and_removes_side_notch(self):
        from shapely import Point
        from terrain_edges import polygons, straighten_bed

        ring = [[-3, 0], [-3, 3], [-3.9, 3.2], [-3.9, 5], [-3, 5.2], [-3, 20], [3, 20], [3, 0]]
        for order in (1, -1):
            bed = [[ring[::order]]]
            straighten_bed(bed, Point(-1.5, 0), 14)
            self.assertEqual(len(bed[0][0]), 4)
            self.assertEqual(polygons(bed).area, 120)
            self.assertIn([-3, 0], bed[0][0])
            self.assertIn([3, 0], bed[0][0])

    def test_portal_roof_ignores_outliers_and_tapers_back_to_hill(self):
        from terrain_edges import portal_roof

        def scan(x, y):
            return 220 - 0.1 * y + 8 * ((x == 4) | (y == 8))

        parts = list(portal_roof([[0, 0], [0, 20]], scan))
        narrow = list(portal_roof([[0, 0], [0, 20]], scan, width=7))
        self.assertEqual({p[1] for p in narrow}, {4.625})
        self.assertEqual({p[1] for p in parts}, {6.5})
        self.assertEqual(parts[0][10], 0)
        self.assertEqual(parts[-1][11], 0)
        for part in parts:
            self.assertEqual(part[0], 0)
            for i in [2, 6]:
                self.assertEqual(part[i + 2], 22000 - 10 * part[i + 1])
        self.assertEqual(parts[1][10:12], [100, 100])

    def test_roof_extrapolation_releases_only_a_sustained_hillside(self):
        from terrain_edges import portal_roof
        from terrain_passages import roof_shoulders

        def limits(scan):
            part = list(portal_roof([[0, 0], [0, 25]], lambda x,y: 200 + x*0))[-1]
            roof_shoulders(part, scan)
            return part[16:]

        self.assertEqual(limits(lambda x, y: np.where(x >= 5, 203, 200)), [[5., None]])
        self.assertEqual(limits(lambda x, y: np.where(x <= -6, 203, 200)), [[None, 6.]])
        self.assertEqual(limits(lambda x, y: np.where((x > 5) & (y < 17), 203, 200)), [])
        self.assertEqual(limits(lambda x, y: np.where(abs(x) > 8, 203, np.nan)), [])

    def test_roof_walk_requires_continuous_cover_across_both_shoulders(self):
        from terrain_edges import portal_roof
        from terrain_passages import distribute_cap, roof_surface

        def hillside(x, y):
            return 220 - .05 * y

        def tree(x, y):
            return hillside(x, y) + 8 * (x > 3)

        def slit(x, y):
            return hillside(x, y) - 7 * ((x < -6) & (y < 3))

        cap = dict(level=-1, start=[0., 2.], end=[0., 14.], half=4.)
        plane = list(portal_roof([[0, 0], [0, 30]], hillside, width=7))[1]
        self.assertIsNone(roof_surface(cap, plane, hillside, tree))
        self.assertIsNone(roof_surface(cap, plane, tree, hillside))
        self.assertIsNone(roof_surface(cap, plane, slit, slit))
        pad = roof_surface(cap, plane, hillside, hillside)
        self.assertTrue(pad['headwall'])
        self.assertEqual(pad['flushSides'], [True, True])

        def slope(x, y):
            return hillside(x, y) - 6*((x < -5) & (y < 2))

        self.assertEqual(roof_surface(cap, plane, slope, slope)['flushSides'], [True, False])
        np.testing.assert_allclose(pad['pts'], [[0, 2, 219.9], [0, 14, 219.3]])
        tiles = {
            (0, 0): {'box': [-20, -10, 5, 15], 'structures': [{'level': -1}]},
            (1, 0): {'box': [5, -10, 30, 15]},
            (2, 0): {'box': [30, -10, 55, 15]},
        }
        distribute_cap(tiles, cap, pad)
        self.assertEqual(tiles[0, 0]['tunnelCaps'], [cap])
        self.assertNotIn('tunnelCaps', tiles[1, 0])
        for key in [(0, 0), (1, 0)]:
            self.assertEqual(tiles[key]['tunnelRoofs'], [pad])
        self.assertNotIn('tunnelRoofs', tiles[2, 0])
        # A bend stops the lining before the tile cut. The surface above
        # the bend remains the full measured plane.
        beyond = {'box': [-5, 10, 5, 20]}
        distribute_cap({(0, 1): beyond}, dict(cap, end=[0, 3]), pad)
        self.assertEqual(beyond['tunnelRoofs'], [pad])

    def test_stripes_meet_bore_and_rejoin_original_approach(self):
        from shapely import LineString, Point
        from terrain_edges import portal_stripe

        for entering in (True, False):
            axis = [[0, 0], [0, 20]]
            tunnel = {'pts': axis if entering else axis[::-1]}
            road = LineString([[4, -50], [4, 0]])
            stripe = portal_stripe(road if entering else road.reverse(), tunnel, 5, entering)
            tip, far = (-1, 0) if entering else (0, -1)
            self.assertEqual(stripe.coords[tip], (5, 0))
            self.assertEqual(stripe.coords[far], (4, -50))
            self.assertLess(stripe.distance(Point(4, -30)), 1e-8)
            self.assertTrue(stripe.is_simple)

    def test_guard_rail_follows_the_crossfall_in_both_directions(self):
        from terrain_edges import guard_shoulder

        road = {'pts': [[0, 0], [0, 30]], 'kerb': [9, 6]}
        grades = [[0, 6.37, 0, 0, 21100, -20, 0, 30, 21010, -20, 0, 0]]
        for order in (-1, 1):
            fences = [{'kind': 'guard_rail', 'pts': [[9.5, 0], [9.5, 30]][::order]}]
            parts = list(guard_shoulder(road, grades, fences))
            self.assertEqual(parts[0][4], 21081)
            self.assertEqual(parts[-1][8], 20991)
            for a, b in itertools.pairwise(parts):
                self.assertEqual(a[6:10], b[2:6])

    def test_headwall_fills_narrow_notch_but_keeps_deep_recess(self):
        from terrain_edges import polygons, portal_face

        for depth in (0.2, 4):
            rim = [[-8, 2], [4, 2], [4, 2 + depth], [5, 2 + depth], [5, 2], [8, 2], [8, 10], [-8, 10]]
            terrace = {'label': 2, 'polys': [[rim]]}
            face = portal_face({'terraces': [terrace]}, [[0, 0], [0, 40]])
            self.assertEqual(face, [0, 2])
            self.assertAlmostEqual(polygons(terrace['polys']).area, 128 if depth < 1 else 124)


class DiscoveryTests(unittest.TestCase):
    def test_reverse_copies_tiles_and_disjoint_parallel_lanes(self):
        import shapely as s
        from terrain_v2 import discover

        for offset in (0, 350):

            def street(u, v, y, offset=offset):
                a = min(u, v)
                road = edge(u, v, (offset, y), (offset + 90, y))
                if u != a:
                    road['pts'].reverse()
                return dict(road, hw='secondary')

            streets = [street('x', 'y', 0), street('y', 'x', 0), street('p', 'q', 6), street('a', 'c', 30)]
            tiles = {(i, 0): {'drive': streets} for i in (0, 1)}
            graph = discover(tiles, s.Point(offset + 20, 0).buffer(10))
            self.assertEqual(len(graph), 2)
            self.assertEqual(sorted(e['pts'][0][1] for e in graph.values()), [0, 6])

    def test_chain_preserves_phase_and_ends_at_lane_change(self):
        import shapely as s
        from terrain_crossings import chains

        def section(u, v, p, q, lanes=2):
            return dict(edge(u, v, p, q), axis=s.LineString([p, q]), lanes=lanes)

        a = section('a', 'b', (10, 10), (10, 22))
        b = section('b', 'c', (10, 22), (10, 42))
        turn = section('b', 'd', (10, 22), (30, 22))
        c = section('c', 'e', (10, 42), (10, 52), 3)
        runs = list(chains([turn, c, b, a]))
        self.assertIn([a, b], runs)
        self.assertIn([turn], runs)
        self.assertIn([c], runs)

    def test_passage_needs_both_stairs_and_consistent_survey_gap(self):
        import shapely as s
        from terrain_passages import candidates

        walk = {
            e['id']: dict(e, hw='footway')
            for e in [
                edge('a', 'b', (0, 0), (12, 0)),
                edge('b', 'c', (12, 0), (16, 0)),
                edge('a', 'd', (0, 0), (-5, 0)),
            ]
        }
        roads = [{'axis': s.LineString([(6, -10), (6, 10)]), 'width': 8, 'spans': [(0, 20, 0)]}]

        def test(h):
            return list(candidates(walk, roads, lambda x, y: 200 + x * 0.01, h))

        self.assertFalse(test(lambda x, y: 203 + x * 0.01))
        walk['a>d']['hw'] = 'steps'
        self.assertFalse(test(lambda x, y: 200 + 3 * (x > 7)))
        self.assertEqual(len(test(lambda x, y: 203 + x * 0.01)), 1)

    def test_opposed_cuts_require_a_matching_return_ramp(self):
        import shapely as s
        from terrain_passages import garage_ramps, paired_cuts

        def photo(x, y):
            main = np.where((x <= 0) & (abs(y) < 2), 200 - 0.07 * np.maximum(0, x + 50), 200)
            return np.where((x > -20) & (abs(y - 6) < 2), 200 - 0.08 * np.maximum(0, 30 - x), main)

        args = np.array([0, 0]), np.array([1.0, 0.0]), 5
        self.assertFalse(paired_cuts(*args, lambda x, y: photo(x, np.minimum(y, 2))))
        apron, slots = paired_cuts(*args, photo)
        self.assertEqual(apron, 200)
        self.assertLess(slots[0]['slope'], 0)
        self.assertGreater(slots[1]['slope'], 0)
        tile = dict(walk=[dict(pts=[[0, 0], [10, 0]], width=5, hw='service', level=-1)],
                    roads={}, box=[-100, -100, 100, 100])
        ramps = list(garage_ramps({(0, 0): tile}, s.box(*tile['box']), photo))
        self.assertEqual(len(ramps), 2)
        self.assertEqual([t['label'] for t in tile['terraces'] if t.get('surveyedCut')],
                         [slot['label'] for slot in tile['roadCut']['slots']])

    def test_graph_fit_is_independent_of_place_names_and_coordinates(self):
        from types import SimpleNamespace

        import shapely as s
        from terrain_crossings import road_planes
        from terrain_v2 import discover, network

        def fit(name, xy, keys):
            def move(p):
                return np.add(xy, p).tolist()

            def terrain(x, y):
                return 200 + 0.02 * (x - xy[0])

            def lidar(x, y):
                return terrain(x, y) - np.where((x - xy[0] > 28) & (x - xy[0] < 52), 5, 0)

            # The bridge is at street height. Use the exposed deck in the
            # crossing and keep the valley height on the unconnected road.
            a, b, c, d, p, q = keys
            roads = [
                edge(a, b, move((0, 0)), move((28, 0))),
                edge(b, c, move((28, 0)), move((52, 0))),
                edge(c, d, move((52, 0)), move((80, 0))),
                edge(p, q, move((40, -30)), move((40, 30))),
            ]
            roads[1].update(bridge=True, level=1)
            for e in roads:
                e.update(hw='secondary', lanes=2, oneway=True, name=name)
            box = s.box(*move((28, -6)), *move((52, 6)))
            tile = {'drive': roads, 'structures': [{'level': 1, 'polys': [[list(box.exterior.coords)]]}]}
            region = s.Point(move((40, 0))).buffer(100)
            tiles = {(0, 0): tile}
            graph = discover(tiles, region)
            base = SimpleNamespace(heights=lambda x, y, top=False: terrain(x, y) if top else lidar(x, y))
            fitted = network(base, graph, lidar, terrain, tiles)
            parts = list(road_planes(fitted, region))
            return sorted((p[0], round(p[2] - xy[0], 2), round(p[3] - xy[1], 2), round(p[4], 2)) for p in parts)

        original = fit('A', (0, 0), 'abcdef')
        self.assertEqual(original, fit('B', (-356, 485), 'zyxwvu'))
        upper = next(z for level, x, y, z in original if level == 1 and x == 40 and y == 0)
        lower = next(z for level, x, y, z in original if level == 0 and x == 40 and y == 0)
        self.assertAlmostEqual(upper - lower, 500, delta=1)


class AreaTests(unittest.TestCase):
    def test_survey_blocks_cover_the_entire_rectangle_and_margin(self):
        import shapely as s
        from pyproj import Transformer
        from types import SimpleNamespace
        from terrain_v2 import survey_blocks

        m = SimpleNamespace(local='EPSG:3857')
        bounds = (14.39, 50.068, 14.407, 50.074)
        region, blocks = survey_blocks(m, bounds)
        f = Transformer.from_crs(4326, m.local, always_xy=True)
        self.assertEqual(region.bounds, f.transform_bounds(*bounds))
        self.assertGreater(len(blocks), 1)
        rasters = [s.Point(f.transform(lon, lat)).buffer(r + 45, cap_style='square') for lat, lon, r in blocks]
        self.assertTrue(s.union_all(rasters).covers(region.buffer(44)))
        with self.assertRaises(ValueError):
            survey_blocks(m, (14.4, 50, 14.3, 51))


class TransitionTests(unittest.TestCase):
    def test_floor_crosses_tiles_with_different_layer_order(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from terrain_passages import tunnel_floor

        m = SimpleNamespace(n=3, step=1, tile_of=lambda x, y: (int(x // 2), 0))
        tiles = {
            (0, 0): {'box': [0, 0, 2, 2], 'structures': [{'level': -1}]},
            (1, 0): {'box': [2, 0, 4, 2], 'structures': [{'level': 1}, {'level': -1}]},
        }
        left = np.tile([9000, 9010, 9020], (3, 1)).astype('<u2')
        right = np.stack([left + 800, left + 20])
        with patch('terrain_passages.read', side_effect=[left.tobytes(), right.tobytes()]):
            z = tunnel_floor(m, tiles, -1, np.array([1.5, 2, 2.5, 5]), np.ones(4))
        np.testing.assert_allclose(z, [190.15, 190.2, 190.25, np.nan])

    def test_tunnel_route_can_switch_grid_without_entering_a_parallel_bore(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from shapely import LineString, box
        from terrain_passages import bore_path, portals, tunnel_floor

        m = SimpleNamespace(n=3, step=1, tile_of=lambda x, y: (0, 0))
        tiles = {(0, 0): {'box': [0, 0, 100, 8], 'structures': [{'level': -1}, {'level': -2}]}}
        data = np.stack([np.full((3, 3), h, '<u2') for h in (9800, 9900)])
        with patch('terrain_passages.read', return_value=data.tobytes()):
            actual = tunnel_floor(m, tiles, [-2, -1], np.array([.5, 1.5]), np.ones(2))
        np.testing.assert_allclose(actual, [199., 198.])

        mouth = dict(id='b>a', u='b', v='a', tunnel=True, oneway=True, width=6, level=-2,
                     pts=[[1.3, 0], [0, 0]])
        inner = dict(mouth, id='c>b', u='c', v='b', level=-1, pts=[[110, 0], [1.3, 0]])
        graph = {'b>a': mouth, 'c>b': inner}
        main = dict(u='a', v='d', width=6, axis=LineString([(0, 0), (-30, 0)]),
                    spans=[(0, 30, 1)], parts=[[0, 3, 0, 0, 20000, 0, -2, 0, 20000, 0, 100, 100]])
        with patch('terrain_passages.tunnel_floor', return_value=np.full(41, 198.)) as read:
            parts = list(portals(m, tiles, [main], graph, box(-5, -5, 5, 5), None))
        np.testing.assert_equal(read.call_args.args[2], [-2] + [-1]*40)
        self.assertEqual({p[0] for p in parts}, {1, -2, -1})
        self.assertTrue(all(p[6] <= 4 for p in parts if p[0] == -2))
        for grid in (-1, -2):
            self.assertTrue(any(p[0] == grid and p[2] == 0 and p[4] == 20000 for p in parts))
        cap, = tiles[0, 0]['tunnelCaps']
        self.assertEqual(cap['level'], -2)
        self.assertEqual(cap['continuations'], [-1])
        self.assertEqual(cap['deck'], 1)
        self.assertEqual(cap['floor'][0], 200.)
        at_end = next(p[8] for p in parts if p[0] == -1 and p[6] == 14.)
        self.assertAlmostEqual(cap['floor'][1], at_end/100)
        for change in (dict(width=3), dict(tunnel=False), dict(oneway=False), dict(pts=[[1.3, 99], [1.3, 0]])):
            self.assertEqual(len(bore_path(mouth, {'c>b': dict(inner, **change)}, False)[0]), 2)
        self.assertEqual(len(bore_path(mouth, dict(graph, fork=dict(inner, u='f')), False)[0]), 2)

    def test_overhead_returns_need_both_wheel_tracks_and_a_sustained_gap(self):
        from terrain_crossings import raised_continuation

        road = edge('a', 'b', (0, 0), (40, 0))
        road['parts'] = list(solve([road], lambda x, y: 210 - 0.05 * x))
        ground = lambda x, y: 204 + 0 * x
        deck = lambda x, y: 210 - 0.05 * x
        self.assertTrue(raised_continuation(road, ground, deck))
        self.assertFalse(raised_continuation(road, ground, lambda x, y: np.where(y < 0, deck(x, y), 204)))
        self.assertFalse(raised_continuation(road, lambda x, y: 204 + 0.1 * x, deck))

    def test_direct_bore_to_bridge_keeps_the_street_below_untouched(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from shapely import LineString, box
        from terrain_passages import portals

        m = SimpleNamespace(tile_of=lambda x, y: (0, 0))
        tiles = {
            (0, 0): {'box': [-20, -1, 20, 20], 'structures': [{'level': -2}, {'level': 3}]},
            (0, -1): {'box': [-20, -20, 20, -1], 'structures': [{'level': -2}]},
            (1, 0): {'box': [20, -1, 60, 20], 'structures': [{'level': -2}]},
        }
        main = dict(u='a', v='b', width=6, axis=LineString([(-30, 0), (0, 0)]),
                    spans=[(0, 30, 3)], parts=[[0, 3, -2, 0, 21000, 0, 0, 0, 21000, 0, 100, 0]])
        main['parts'].insert(0, [0, 3, -4, 0, 21000, 0, -2, 0, 21000, 0, 22, 10])
        tunnel = dict(id='b>c', u='b', v='c', tunnel=True, oneway=True, width=6, level=-2,
                      pts=[[0, 0], [100, 0]])
        with patch('terrain_passages.tunnel_floor', return_value=np.full(41, 210.0)):
            parts = list(portals(m, tiles, [main], {'b>c': tunnel}, box(-5, -5, 5, 5), None))
        self.assertEqual({p[0] for p in parts}, {3, -2})
        cap, = tiles[0, 0]['tunnelCaps']
        self.assertEqual(tiles[0, -1]['tunnelCaps'], [cap])
        self.assertNotIn('tunnelCaps', tiles[1, 0])
        self.assertEqual(cap['level'], -2)
        self.assertEqual(cap['start'], [0, 0])
        np.testing.assert_allclose(cap['end'], [14, 0])
        np.testing.assert_allclose(cap['floor'], [210, 210])
        self.assertEqual([p[10:12] for p in main['parts']], [[100, 100], [100, 100]])

    def test_high_bank_needs_a_full_width_crest_and_exposed_lane(self):
        from terrain_passages import headwall_profile

        for sign in (1, -1):
            cap = dict(start=[0, 0], end=[12*sign, 0], half=5., floor=[200., 200.6])
            def high(x, y):
                return 206 + .55*x*sign
            def scan(x, y):
                return np.where(x*sign < 0, 200., high(x, y) + .25)
            self.assertEqual(headwall_profile(cap, high, scan), [6.5, 7., 7.5, 8., 8.5, 9.])
            for photo in (high, lambda x, y: scan(x, y)+6, lambda x, y: np.where(y < -4, np.nan, scan(x, y))):
                self.assertIsNone(headwall_profile(cap, high, photo))
            for bare in (lambda x, y: high(x, y) - 3, lambda x, y: np.full_like(x, 207.),
                         lambda x, y: np.where(y > 3, 202., high(x, y))):
                self.assertIsNone(headwall_profile(cap, bare, scan))

    def test_bridge_link_keeps_both_levels_and_the_lower_street(self):
        from unittest.mock import patch
        from shapely import LineString, box
        from terrain_passages import portals

        def cross(sign=1, deck=2, dz=0., lateral=0.):
            tile = dict(box=[-30, -10, 40, 10], structures=[dict(level=z) for z in (-1, 2)])
            bridge = dict(u='a', v='b', width=6, pts=[(-20, 0), (-1, 0)][::sign],
                          spans=[(0, 19, deck)])
            xy = [(-1, 0), (0, 0)][::sign]
            part = [0, 3, *xy[0], 20000, 0, *xy[1], 20000, 0, 4, 0]
            link = dict(u='b', v='c', width=6, oneway=True, pts=xy, axis=LineString(xy),
                        spans=[(0, 1, 0)], parts=[part])
            tunnel = dict(u='c', v='d', width=6, oneway=True, level=-1, tunnel=True,
                          pts=[(0, 0), (35, lateral)][::sign])
            if sign < 0:
                # Reverse all three edges, leaving the same physical joint.
                for e in (bridge, link, tunnel):
                    e['u'], e['v'] = e['v'], e['u']
            with patch('terrain_passages.tunnel_floor', lambda m, t, l, x, y: 200 + dz + .01*x):
                parts = list(portals(None, {(0, 0): tile}, [bridge, link], {'bore': tunnel}, box(-5,-5,5,5), None))
            return parts, part, tile

        for sign in (-1, 1):
            parts, joint, tile = cross(sign)
            self.assertEqual({p[0] for p in parts}, {-1})
            self.assertEqual(joint[10:], [100, 100])
            self.assertEqual(tile['tunnelCaps'][0]['deck'], 2)
            self.assertEqual(tile['tunnelLandings'][0]['pts'][1], [0, 0, 200])
            self.assertAlmostEqual(tile['tunnelLandings'][0]['pts'][2][0], 2.4)
            self.assertEqual(parts[-1][11], 0)
            self.assertAlmostEqual(parts[-1][8], 20030)
        for parts, joint, tile in (cross(deck=0), cross(dz=5), cross(lateral=20), cross(dz=np.nan)):
            self.assertFalse(parts)
            self.assertNotIn('tunnelLandings', tile)
            self.assertEqual(joint[10:], [4, 0])

    def test_bore_link_keeps_the_slab_gate_and_limits_the_street_end(self):
        from shapely import LineString, box
        from terrain_crossings import road_planes

        def road(u, v, a, b, level):
            pts = [(a, 0), (b, 0)]
            return dict(edge(u, v, *pts), hw='secondary', lanes=1, oneway=True,
                        axis=LineString(pts), spans=[(0, b-a, level)],
                        parts=[[level, 3, a, 0, 20000, 0, b, 0, 20000, 0, 100, 100]])

        deck, link = road('a', 'b', -20, -1, 2), road('b', 'c', -1, 0, 0)
        link['boreLink'] = True
        parts = list(road_planes([deck, link], box(-50, -50, 50, 50)))
        self.assertEqual({q[0]: q[12] for q in parts if q[2] == -1}, {0: 4.5, 2: 5.})
        self.assertEqual(len(link['parts'][0]), 12)

    def test_only_close_converging_lanes_share_an_opening(self):
        from terrain_passages import shared_opening
        a = dict(level=-1, deck=1, half=3, start=[0., 0.], end=[12., 1.], floor=[200., 201.])
        b = dict(level=-2, deck=2, half=3, start=[0., 5.], end=[12., 4.], floor=[200.2, 201.1])
        cap, = shared_opening([a, b])
        self.assertEqual(cap['start'], [0, 2.5])
        self.assertEqual(cap['half'], 5.5)
        self.assertEqual(cap['continuations'], [-2, 2])
        for other in (dict(b, floor=[206, 207]), dict(b, start=[0, 10], end=[12, 9]), dict(b, end=[12., -3.])):
            self.assertEqual(shared_opening([a, other]), [a, other])

    def test_shared_bore_lanes_grade_both_grids_only_when_the_floors_agree(self):
        from terrain_passages import common_floor
        left = dict(level=-1, deck=1, half=3, start=[0., 0.], end=[12., 1.], floor=[200., 201.])
        right = dict(level=-2, deck=1, half=3, start=[0., 5.], end=[12., 4.], floor=[200., 201.])
        a = [-1, 3, 0, 0, 20000, 0, 2, 0, 20020, 0, 100, 100, 10]
        b = [-2, 3, 0, 5, 20010, 0, 2, 5, 20030, 0, 100, 100, 10]
        links = [(left, [a]), (right, [b])]
        caps, shared = common_floor(links)
        self.assertEqual(len(caps), 1)
        self.assertEqual(shared, [[-1, *b[1:]], [-2, *a[1:]]])
        self.assertFalse(common_floor(links[:1])[1])
        self.assertFalse(common_floor([links[0], (dict(right, level=-1), [b])])[1])
        self.assertFalse(common_floor([links[0], (dict(right, start=[0, 12]), [b])])[1])
        b[8] += 150
        self.assertFalse(common_floor(links)[1])

    def test_only_extend_from_connected_slab_and_fill_missing_cells_on_its_layer(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from shapely import LineString, box
        from terrain_crossings import extend_decks
        from terrain_edges import rings
        from terrain_passages import deck_grids

        m = SimpleNamespace(n=51, step=1, heights=lambda x, y: np.full_like(x, 201))
        region = box(0, 0, 50, 50)
        road = edge('a', 'b', (5, 25), (45, 25))
        road.update(hw='primary_link', axis=LineString(road['pts']), spans=[(0, 40, 0)])

        def photo(x, y):
            return 210 - 0.05 * (x - 5)

        road['parts'] = list(solve([road], photo))
        roads = [road, dict(u='j', v='a', hw='primary', spans=[(0, 5, 2)]),
                 dict(u='b', v='k', hw='primary', spans=[(0, 5, 0)])]
        slab = {'level': 2, 'polys': rings(box(0, 0, 5, 10))}
        tile = dict(i=0, j=0, box=region.bounds, structures=[{'level': -1}, slab],
                    drive=[{'id': road['id']}], walk=[{'id': road['id']}])
        tiles = {(0, 0): tile}
        extend_decks(m, tiles, roads, region, photo)
        self.assertNotIn('extension', road)
        slab['polys'] = rings(box(0, 20, 6, 30))
        extend_decks(m, tiles, roads, region, photo)
        self.assertEqual(road['spans'], [(0, 40, 2)])
        for group in ('drive', 'walk'):
            self.assertEqual(tile[group][0]['level'], 2)
        original = np.zeros((2, m.n, m.n), dtype='<u2')
        original[1, 25, 5] = 11003
        with patch('terrain_passages.read', return_value=original.tobytes()):
            updated = deck_grids(m, tiles, roads)['0_0']
        np.testing.assert_array_equal(updated[0], original[0])
        self.assertEqual(updated[1, 25, 5], 11003)
        self.assertAlmostEqual(float(updated[1, 25, 25]), 10900, delta=1)
        self.assertEqual(updated[1, 0, 25], 0)
