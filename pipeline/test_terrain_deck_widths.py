import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import shapely as s
from terrain_deck_widths import (
    abutment_line, approach_gaps, deck_carriageways, join_abutment, measured_span,
    notch_patch, reserve, support_abutments, support_decks, walking_margins,
)
from terrain_edges import polygons, rings
from terrain_passages import deck_grids


def crossing():
    return dict(width=6, kerb=[5, 6], spans=[(0, 40, 1)],
                axis=s.LineString([(0, 0), (40, 0)]), deck=[[0, 0, 5, 6], [40, 0, 6, 9]],
                parts=[[1, 3, i, 0, 21000 + i, 0, i + 1, 0, 21001 + i, 0] for i in range(40)])


def top(x, y):
    return 210 + x / 100


class SkewDecks(unittest.TestCase):
    @staticmethod
    def survey():
        # A metre grid whose two ends are oblique, over a lower road.
        return {(x, y): np.array([202., 210.]) for y in range(-4, 5) for x in range(-3 + y, 44 + y)}

    @staticmethod
    def edge():
        e = dict(crossing(), u='a', v='b', oneway=True, lanes=2, kerb=[3, 3])
        for p in e['parts']:
            p[4] = p[8] = 21000
        return e

    def test_require_one_continuous_well_observed_end(self):
        def ends(grid):
            return abutment_line(grid, np.array([40., 0]), np.array([1., 0]), 3., 210)

        grid = self.survey()
        np.testing.assert_allclose(ends(grid), [6.5, .5], atol=.5)
        for bad in [{}, {k: v for k, v in grid.items() if k[1] >= 0},
                    {k: v for k, v in grid.items() if k[0] != 37},
                    {k: v for k, v in grid.items() if k[0] < 41 or k[1] != 0},
                    {k: v - 4 for k, v in grid.items()}]:
            self.assertIsNone(ends(bad))

    def test_only_plan_the_end_adjoining_ground(self):
        regions = []
        req = SimpleNamespace(rectangle=lambda b, radius: regions.append((b, radius)))
        e = self.edge()
        for road in [dict(e, lanes=1), dict(e, spans=[(0, 30, 1), (30, 40, 0)]), e]:
            reserve(road, [[0, 0], [40, 0]], req, at_grade={'b'})
        (box, radius), = regions
        self.assertEqual(box, (40, 0, 40, 0))
        self.assertGreaterEqual(radius, 18)

    def test_both_ends_of_one_slab_and_independent_surveys(self):
        e = self.edge()
        road = dict(u='a', v='b', spans=[(0, 80, 0)])
        core = s.box(0, -3, 40, 3)
        slab = dict(level=1, polys=rings(core))
        lower = dict(level=-1, polys=rings(s.box(39, -10, 43, 10)))
        tile = dict(i=0, j=0, box=(-10, -10, 50, 10), structures=[slab, lower], roads={})

        def low(x, y):
            return np.where((x < -4) | (x > 44), 210., 202.)

        def high(x, y):
            return np.full_like(x, 210.)

        def fit(ground, photo):
            with patch('structures.bridge_shapefile') as source, patch('structures.ipr_decks', return_value=self.survey()):
                source.return_value.is_file.return_value = True
                support_abutments(SimpleNamespace(local='survey'), {0: tile}, [e, road], ground, photo)

        fit(low, high)
        self.assertNotIn('deckFill', e)  # No mapped bridge.
        tile['roads']['bridge'] = rings(s.box(-8, -3, 48, 3))
        fit(high, high)
        fit(low, None)
        fit(low, lambda x, y: np.where(y < 0, 202., 210.))
        self.assertNotIn('deckFill', e)
        fit(low, high)
        result = polygons(slab['polys'])
        self.assertTrue(result.covers(core))
        self.assertTrue(result.covers(s.Point(-4, -2)))
        self.assertFalse(result.covers(s.Point(-4, 2)))
        self.assertTrue(result.covers(s.Point(44, 2)))
        self.assertFalse(result.covers(s.Point(44, -2)))
        self.assertEqual(len(s.get_parts(e['deckFill'][0, 0])), 2)
        self.assertEqual(polygons(lower['polys']).area, 80)
        fit(low, high)
        self.assertTrue(polygons(slab['polys']).equals(result))

    def test_do_not_bridge_detached_spans_or_stop_on_a_tile_boundary(self):
        first, second = s.box(-10, -3, 0, 3), s.box(7, -3, 10, 3)
        fill = s.box(0, -3, 6, 3)
        a = dict(i=0, j=0, box=(-10, -4, 3, 4))
        b = dict(i=1, j=0, box=(3, -4, 12, 4))
        left, right = dict(polys=rings(first)), dict(polys=rings(second))
        old = first.union(second)
        edge = self.edge()
        parts = [(a, left), (b, right)]
        join_abutment(edge, parts[:1], old, fill, (-1, 0))
        join_abutment(edge, parts, old, s.box(0, -3, 7, 3), (-1, 0))
        join_abutment(edge, parts, old, fill, (8, 0))
        self.assertNotIn('deckFill', edge)
        self.assertTrue(polygons(left['polys']).equals(first))
        join_abutment(edge, parts, old, fill, (-1, 0))
        self.assertEqual(set(edge['deckFill']), {(0, 0), (1, 0)})
        self.assertTrue(polygons(left['polys'] + right['polys']).equals(old.union(fill)))


class DeckWidths(unittest.TestCase):
    def test_fill_a_notch_between_kerbs_across_tiles_and_a_reversed_edge(self):
        span = dict(crossing(), id='span', u='a', v='b', hw='secondary')
        deck_carriageways([span], top)
        bank = dict(id='bank', u='c', v='b', hw='secondary', width=6, kerb=[6.1, 5.1],
                    pts=[[60, 0], [40, 0]], spans=[(0, 20, 0)])
        graph = {'bank': bank, 'span': span}
        notch = s.Polygon([(44, -5), (46, -5), (44, 2)])
        road = s.box(40, -5, 60, 6).difference(notch)
        bounds = [s.box(0, -20, 45, 20), s.box(45, -20, 90, 20)]
        blocks = [dict(roads=dict(road=rings(road.intersection(b)))) for b in bounds]

        def repairs():
            return list(approach_gaps([span], graph, blocks, s.STRtree(bounds)))
        patch, = repairs()
        self.assertAlmostEqual(patch.difference(road).area, notch.area, places=5)
        self.assertLessEqual(patch.bounds[3], 2.001)
        graph['branch'] = dict(bank, u='d', id='branch')
        self.assertFalse(repairs())
        del graph['branch']
        bank['spans'] = [(0, 20, 2)]
        self.assertFalse(repairs())
        bank['spans'] = [(0, 20, 0)]
        del span['measuredDeck']
        self.assertFalse(repairs())

    def test_long_gaps_ends_and_missing_far_banks_are_not_notches(self):
        window = s.box(0, -5, 13, 5)
        for gap in (s.box(3, -6, 8, 6), s.box(0, -4, 1, 5), s.box(4, 4, 5, 6)):
            self.assertFalse(list(notch_patch(window.difference(gap), window, 3)))
        self.assertFalse(list(notch_patch(s.Polygon(), window, 3)))

    def test_only_a_supported_shoulder_on_the_same_street_reaches_walkers(self):
        edge = dict(crossing(), u='a', v='b')
        deck_carriageways([edge], top)
        walk = dict(u='b', v='a', width=6, bridge=True, level=1, pts=[[40, 0], [0, 0]])
        others = [dict(walk, level=0), dict(walk, level=2), dict(walk, width=9),
                  dict(walk, pts=[[40, 0], [5, .2], [0, 0]]), dict(walk, levels=[[0, 1], [6, 0]])]
        copies = [walk, dict(walk)]
        tiles = {0: dict(walk=[walk, *others]), 1: dict(walk=copies[1:])}
        slab = s.box(.02, -5, 39.98, 6)
        walking_margins(tiles, [edge], {1: slab.difference(s.box(10, -6, 11, -4))})
        self.assertNotIn('deckMargin', walk)
        walking_margins(tiles, [edge], {1: slab})
        self.assertEqual([w['deckMargin'] for w in copies], [5, 5])
        self.assertFalse(any('deckMargin' in w for w in others))

    def test_only_extend_the_supported_side_of_a_flare(self):
        edge = crossing()
        road = deck_carriageways([edge], lambda x, y: np.where(y < 6, top(x, y), 201))[1]
        self.assertAlmostEqual(road.area, 40 * (5.5 + 6))
        self.assertTrue(road.covers(s.Point(38, -5.9)))
        self.assertFalse(road.covers(s.Point(38, 6.1)))
        # A continuous flat pavement extends the grade but never the asphalt.
        self.assertAlmostEqual(edge['deckReach'][0, 0], 5 + .5 / 40 + 1.5)
        np.testing.assert_equal(edge['deckReach'][:, 1], 6)

    def test_missing_data_or_clear_lower_crossing_cannot_widen_a_bridge(self):
        for photo in (
            lambda x, y: np.full_like(x, np.nan),
            lambda x, y: np.where(y > 5, 204, top(x, y)),
            # Even with >80% good observations the side is missing for 5 m.
            lambda x, y: np.where((y < -4) & (x > 12) & (x < 19), 200, top(x, y)),
        ):
            edge = crossing()
            self.assertFalse(deck_carriageways([edge], photo))
            self.assertNotIn('deckReach', edge)
        car = lambda x, y: np.where((x > 12) & (x < 19), 212, top(x, y))
        self.assertTrue(deck_carriageways([crossing()], car))

    def test_footprint_stops_at_mapped_bridge_without_covering_the_road_below(self):
        edge = crossing()
        deck_carriageways([edge], top)
        core = s.box(0, -3, 20, 3)
        other = s.box(0, 10, 20, 12)
        mapped = s.union_all([s.box(0, -5, 20, 4), s.box(0, 5, 20, 7)])
        slab = dict(level=1, polys=rings(core.union(other)))
        tile = dict(i=0, j=0, box=[0, -10, 20, 10], structures=[slab, dict(level=2, polys=rings(core))],
                    roads=dict(road=rings(s.box(8, -10, 12, 10)), bridge=rings(mapped)))
        tiles = {(0, 0): tile}
        support_decks(tiles, [edge])
        self.assertTrue(polygons(slab['polys']).equals(s.box(0, -5, 20, 4).union(other)))
        self.assertEqual(polygons(tile['roads']['road']).area, 80)
        self.assertTrue(polygons(tile['structures'][1]['polys']).equals(core))
        old = np.zeros((2, 21, 21), dtype='<u2')
        old[0, 14, 5] = 12345
        old[1, :, :] = 13500
        with patch('terrain_passages.read', return_value=old.tobytes()):
            new = deck_grids(SimpleNamespace(n=21, step=1), tiles, [edge])['0_0']
        self.assertEqual(new[0, 14, 5], 12345)
        self.assertEqual(new[0, 14, 7], 11007)
        self.assertEqual(new[0, 17, 7], 0)
        self.assertEqual(new[0, 10, 7], 0)
        np.testing.assert_equal(new[1], old[1])

    def test_ramp_apron_excludes_pavement_a_survey_gap_and_an_isolated_row(self):
        from terrain_deck_widths import approach_lane, ramp_apron

        road = dict(crossing(), rampDeck=(0, 15, 2))
        def on_road(xy):
            return (xy[:, :, 1] > -3.1) & ((xy[:, :, 0] < 14) | (xy[:, :, 1] < 2))

        def profile(x, y):
            return np.where(y == 3.75, 204, top(x, y))

        ramp_apron(road, on_road, profile)
        self.assertEqual(set(road['aprons']), set(range(15)))
        self.assertEqual(road['aprons'][0], (0, 3., 3.5))
        self.assertEqual(road['aprons'][14], (0, 3., 1.75))
        self.assertEqual(approach_lane([1, 4], (0, 3., 3.5), [2., 2.]), [0, 3., 4])
        self.assertEqual(approach_lane(None, (0, 3., 3.5), [None, 2.]), [1, 3.5])
        self.assertIsNone(approach_lane(None, (0, 3., 3.5), [4., None]))
        ramp_apron(road, lambda xy: (xy[:, :, 0] >= 5) & (xy[:, :, 0] < 6), top)
        self.assertEqual(road['aprons'][5], (0, 0., 0.))

    def test_shifted_lane_on_each_side_has_to_reach_a_real_deck(self):
        from terrain_crossings import road_planes

        # The nominal lanes are shifted two metres from the mapped line.
        # LiDAR falls to the low road. The upper survey follows the bank.
        for sign in (-1, 1):
            kerb = [8, 4] if sign == 1 else [4, 8]
            side = int(sign < 0)
            road = dict(crossing(), id='bank', u='a', v='b', kerb=kerb, lanes=3, width=12, oneway=True,
                        hw='primary', spans=[(0, 40, 0)])
            road['parts'] = [[0, 6, *p[2:], 100, 100] for p in road['parts']]
            deck = dict(crossing(), id='span', u='b', v='c', hw='primary', lanes=3, oneway=True)
            deck['parts'] = [[1, 6, *p[2:], 100, 100] for p in deck['parts']]

            def ground(x, y):
                return np.where(y * sign < -5.5, top(x, y)-5, top(x, y))

            def plans(graph, photo):
                parts = road_planes(graph, s.box(-20, -20, 60, 20), ground, photo=photo)
                return {p[2]: p for p in parts if len(p) > 18}

            self.assertFalse(plans([road], top))
            self.assertFalse(plans([road, deck], None))
            self.assertFalse(plans([road, deck], ground))
            supported = plans([road, deck], top)
            self.assertEqual(set(supported), set(range(5, 40)))
            for p in supported.values():
                self.assertEqual(p[0], 0)
                self.assertEqual(p[16][side], 5.75)
                self.assertEqual(p[18], [side, 7.75])

            # A lone high pixel, a transverse hole, or a wall above the
            # running lane cannot justify reaching the farther kerb.
            for photo in (lambda x, y: np.where((x > 12) & (x < 13), top(x, y), np.nan),
                          lambda x, y: np.where(abs(abs(y)-6.75) < .1, top(x, y)-5, top(x, y))):
                self.assertFalse(plans([road, deck], photo))
            self.assertFalse(plans([dict(road, kerb=[13, 4]), deck], top))

    def test_near_side_flare_needs_continuous_asphalt_and_upper_survey(self):
        from terrain_deck_widths import landing_aprons

        m = SimpleNamespace(tile_of=lambda x, y: (int(x >= 39), 0))
        deck = dict(crossing(), u='b', v='c')

        def flare(sign, *, height=top, paving=(), low=True):
            kerbs = [8, 4] if sign > 0 else [4, 8]
            road = dict(crossing(), u='a', v='b', kerb=kerbs, oneway=True, width=12, lanes=3, spans=[(0, 40, 0)])
            tiles = {(i, 0): dict(roads=dict(road=rings(s.box(a, -10, b, 10)), pavement=paving))
                     for i, (a, b) in enumerate([(0, 39), (39, 50)])}
            landing_aprons(m, tiles, [road, deck], lambda x, y: top(x, y)-(5 if low else 0), height)
            return road.get('aprons', {})

        for sign in (-1, 1):
            side = int(sign > 0)
            self.assertEqual(flare(sign), {38: (side, 6), 39: (side, 6)})
            self.assertFalse(flare(sign, low=False))
            self.assertFalse(flare(sign, height=lambda x, y: np.where(x < 39, np.nan, top(x, y))))
            self.assertFalse(flare(sign, paving=rings(s.box(39, -5, 40, 5))))
            self.assertFalse(flare(sign, height=lambda x, y: np.where(abs(y) == 4.25, 205, top(x, y))))

    def test_planning_checks_only_the_offset_approach_at_a_bridge_end(self):
        from terrain_deck_widths import shifted_lane

        road = dict(crossing(), u='a', v='b', kerb=[8, 4], oneway=True, width=12, lanes=3, spans=[(0, 40, 0)])
        self.assertEqual(shifted_lane(road), (0, 5.75, 7.75))
        self.assertEqual(shifted_lane(dict(road, kerb=[4, 7])), (1, 5.75, 6.75))
        for changes in (dict(kerb=[8, 7]), dict(kerb=[9, 0]), dict(oneway=False), dict(lanes=1)):
            self.assertIsNone(shifted_lane(dict(road, **changes)))
        calls = []
        req = SimpleNamespace(rectangle=lambda b, radius: calls.append((b, radius)))
        centres = np.column_stack([np.arange(0, 41, 2), np.zeros(21)])
        reserve(road, centres, req)
        self.assertFalse(calls)
        reserve(road, centres, req, {'b'})
        self.assertTrue(calls)
        self.assertTrue(all(b[0] > 0 and radius >= 8 for b, radius in calls))
        self.assertEqual(calls[-1][0][0], 40)

    def test_only_plan_single_level_undivided_crossings(self):
        for spans in ([], [(0, 40, 0)], [(0, 15, 1), (15, 40, 2)]):
            self.assertFalse(measured_span(dict(crossing(), spans=spans)))
        requests = []
        reserve(crossing(), [[0, 0], [1, 0]],
                SimpleNamespace(rectangle=lambda b, radius: requests.append((b, radius))))
        self.assertEqual(requests, [((0, 0, 0, 0), 13), ((1, 0, 1, 0), 13)])
