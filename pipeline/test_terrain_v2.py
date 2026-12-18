import itertools
import unittest

import numpy as np
from terrain_v2 import solve


def edge(u, v, p, q):
    return {'id': f'{u}>{v}', 'u': u, 'v': v, 'pts': [p, q], 'width': 8, 'bridge': False}


class NetworkTests(unittest.TestCase):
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
            for segment in planes:
                for i in [2, 6]:
                    self.assertAlmostEqual(segment[i + 2], 20000 + 4 * segment[i])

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
        self.assertEqual(parts[0][10], 0)
        self.assertEqual(parts[-1][11], 0)
        for part in parts:
            self.assertEqual(part[0], 0)
            for i in [2, 6]:
                self.assertEqual(part[i + 2], 22000 - 10 * part[i + 1])
        self.assertEqual(parts[1][10:12], [100, 100])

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
        from terrain_passages import paired_cuts

        def photo(x, y):
            main = np.where((x <= 0) & (abs(y) < 2), 200 - 0.07 * np.maximum(0, x + 50), 200)
            return np.where((x > -20) & (abs(y - 6) < 2), 200 - 0.08 * np.maximum(0, 30 - x), main)

        args = np.array([0, 0]), np.array([1.0, 0.0]), 5
        self.assertFalse(paired_cuts(*args, lambda x, y: photo(x, np.minimum(y, 2))))
        apron, slots = paired_cuts(*args, photo)
        self.assertEqual(apron, 200)
        self.assertLess(slots[0]['slope'], 0)
        self.assertGreater(slots[1]['slope'], 0)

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
