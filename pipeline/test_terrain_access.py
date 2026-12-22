import unittest

import numpy as np
import shapely as s

from terrain_access import clear_ballast, fit_rails
from terrain_stairs import Run, distinct_flights, fit_steps, measured_run, paved_sides, separate_edges, stair_fit, stair_profile, survey_run


def staircase(count=19, length=6., taper=0., half=1.):
    cuts = np.linspace(0, length, count+1)
    t = [[100 + .16*(k+1), a, -half, a, half+taper*a, b, half+taper*b, b, -half]
         for k, (a, b) in enumerate(zip(cuts, cuts[1:]))]
    return dict(t=t, n=[])


def climb(x, y):
    return 100+np.clip(x, 0, 6)*3.04/6


def fit(flight=None, blocked=(), buildings=(), paths=(), lidar=climb, photo=None):
    obstacles = tuple(s.STRtree(geoms) for geoms in (blocked, buildings, paths))
    return stair_fit(flight or staircase(), s.box(-10, -10, 20, 10), obstacles, lidar, photo)



class AccessTests(unittest.TestCase):
    def test_deck_returns_only_cleared_on_supported_plain_rail_beds(self):
        # A plain vertex under the deck, a wall with two sides, water,
        # a bank, ground already below track level and a point off the deck.
        xy = np.array([[0, 0], [1, 0], [2, 0], [3, 0], [4, 0], [5, 0]], float)
        first = np.array([1600, 1600, 1600, 1600, 350, 1600], np.uint16)
        extra = np.array([700], np.uint16)
        mesh = xy, np.r_[np.arange(6), 1], np.array([0, 0, 1, 0, 0, 0, 2]), 190, first, extra
        cover = s.box(-1, -2, 4.5, 2)
        grades = [[0, 1.15, x, 0, 19600, 0, x+2, 0, 19600, 0, 100, 100, 5]
                  for x in range(0, 6, 2)]

        def scan(x, y):
            return np.where(x == 3, 198, 196.02)

        self.assertEqual(clear_ballast(mesh, grades, cover, scan), 1)
        np.testing.assert_array_equal(first, [602, 1600, 1600, 1600, 350, 1600])
        np.testing.assert_array_equal(extra, [700])
        self.assertEqual(clear_ballast(mesh, grades, cover, scan), 0)

    def test_rail_bed_keeps_unmeasured_and_fading_ends(self):
        first = np.array([900, 900], np.uint16)
        mesh = np.array([[0., 0.], [8., 0.]]), np.arange(2), np.zeros(2), 190, first, np.array([])
        cover = s.box(-1, -2, 9, 2)
        grades = [[0, 1.15, 0, 0, 19500, 0, 2, 0, 19500, 0, 95, 100, 5],
                  [0, 1.15, 6, 0, 19500, 0, 8, 0, 19500, 0, 100, 100, 5]]
        scan = lambda x, y: np.where(x > 5, np.nan, 195.)
        self.assertEqual(clear_ballast(mesh, grades, cover, scan), 0)
        np.testing.assert_array_equal(first, [900, 900])

    def test_overlapping_tread_layouts_use_the_better_measured_rise_in_either_order(self):
        precise = staircase()
        other = staircase(count=17, half=1.006)
        for flights in ([other, precise], [precise, other]):
            tile = dict(box=[-5, -5, 12, 5], flights=flights)
            rows = fit_steps({(0, 0): tile}, s.box(*tile['box']), climb)
            self.assertEqual(tile['flights'], [precise])
            self.assertEqual(len(rows), 1)
            self.assertEqual([f['index'] for f in tile['stairFits']], [0])

    def test_matching_boxes_do_not_merge_stacked_or_different_stair_outlines(self):
        same, upper, corner = staircase(), staircase(), staircase()
        for t in upper['t']:
            t[0] += 4
        corner['t'][3][4] -= .5
        flights = [same, upper, corner]
        self.assertEqual(distinct_flights(flights, climb), flights)

    def test_clipped_tread_with_orphan_hole_still_checks_the_full_footprint(self):
        from unittest.mock import patch
        # A clipped corner sometimes survives simplification outside the shell.
        bad = s.Polygon(s.box(0, -1, 6, 1).exterior, [[(6,1), (6.02,1), (6,1.01)]])
        self.assertFalse(bad.is_valid)
        with patch.object(s.Polygon, 'simplify', return_value=bad):
            run, error = survey_run(staircase())
        self.assertIsNone(error)
        self.assertAlmostEqual(run.length, 5.97)

    def test_isolated_step_path_requires_agreement_in_height_and_width(self):
        axis = s.LineString([(6, 0), (0, 0)])
        run = measured_run(axis, 3, climb, climb)
        np.testing.assert_array_equal(run.origin, [0, 0])
        self.assertAlmostEqual(run.high - run.low, 3.04)
        self.assertIsNone(measured_run(axis, 3, climb, lambda x, y: climb(x, y) + 1))
        self.assertIsNone(measured_run(axis, 3, climb, lambda x, y: climb(x, y) + (y > .15) * 2))
        self.assertIsNone(measured_run(axis, 3, climb, lambda x, y: x * np.nan))
        self.assertIsNone(measured_run(axis, 3, lambda x, y: x * 0, lambda x, y: x * 0))

    def test_partial_canopy_needs_a_matching_surveyed_rail_and_an_unbroken_ground_strip(self):
        axis = s.LineString([(0, 0), (6, 0)])

        def canopy(x, y):
            return climb(x, y) + 6 * (x < 3)

        def index(*pts):
            return s.STRtree([s.LineString(pts)])

        rail = index((0, 1.2, 100), (3, 1.2, 101.52), (6, 1.3, 103.04))
        for line in (axis, axis.reverse()):
            run = measured_run(line, 3, climb, canopy, railings=rail)
            self.assertTrue(run.railing)
            np.testing.assert_allclose(run.edges[0], [-.95, .95])
            self.assertGreater(len(run.edges), 2)
            np.testing.assert_allclose(run.origin, [0, 0])
        self.assertFalse(measured_run(axis, 3, climb, climb, railings=rail).railing)
        for unsuitable in (None, s.STRtree([]),
                           index((0, 1, 100), (2, 1, 101)),
                           index((0, 1, 100), (6, 1, 100)),
                           index((0, .9, 100), (6, 1.9, 103)),
                           index((0, 1, 100), (3, 1, 102.5), (6, 1, 103))):
            self.assertIsNone(measured_run(axis, 3, climb, canopy, railings=unsuitable))
        for photo in (lambda x, y: climb(x, y) + 6,
                      lambda x, y: climb(x, y) - 6 * (x < 3),
                      lambda x, y: np.where(x < 3, np.nan, climb(x, y))):
            self.assertIsNone(measured_run(axis, 3, climb, photo, railings=rail))
        bank = lambda x, y: climb(x, y) + (y > .35) * 1.5
        self.assertIsNone(measured_run(axis, 3, bank, canopy, railings=rail))

    @staticmethod
    def rim(y=0., z=200.):
        return dict(x=0., y=y, dx=1., dy=0., profile=[[0., z], [1., z+.16], [2., z+.32]],
                    edges=[[-1., 1.], [-1., 1.], [-1., 1.]])

    def test_slight_overlap_trims_only_the_meeting_sides(self):
        a, b = self.rim(), self.rim(1.995, 200.18)
        separate_edges([a, b])
        for (_, right), (left, _) in zip(a['edges'], b['edges']):
            self.assertTrue(.002 < 1.995+left-right < .005)
        self.assertEqual(a['profile'][0][1], 200.)
        self.assertTrue(all(left == -1 for left, _ in a['edges']))
        self.assertTrue(all(right == 1 for _, right in b['edges']))
        before = [f['edges'] for f in (a, b)]
        separate_edges([a, b])
        self.assertEqual(before, [a['edges'], b['edges']])

    def test_overlapping_landing_shaves_only_the_edge_inside_the_other_path(self):
        a = self.rim()
        b = dict(self.rim(z=200.45), x=2., y=.81, dx=0., dy=1.)
        a['edges'][2][0] = -.12  # a taper with little width to spare
        separate_edges([a, b])
        self.assertLess(a['edges'][1][1], b['y'])
        self.assertGreaterEqual(a['edges'][2][1]-a['edges'][2][0], .9)
        self.assertEqual(a['edges'][0], [-1., 1.])

    def test_stacked_or_wide_intersections_do_not_shrink_either_flight(self):
        for other in (self.rim(1.98, 204.), self.rim(1.2), self.rim(2.)):
            first = self.rim()
            separate_edges([first, other])
            self.assertEqual(first['edges'], self.rim()['edges'])
            self.assertEqual(other['edges'], self.rim()['edges'])

    @staticmethod
    def bent_stair(pts=None):
        tile = dict(i=0, j=0, box=[-15, -15, 25, 30], walk=[
            dict(id='turn', hw='steps', width=1.6, pts=pts or [[0, 0], [6, 0], [6, 6]])])
        return tile

    @staticmethod
    def two_runs(x, y):
        return 100 + .4*np.clip(x, 0, 4.9) + .4*np.clip(y-1.1, 0, 4.9)

    def test_isolated_bend_uses_one_level_landing_in_both_directions(self):
        for path in (None, [[6, 6], [6, 0], [0, 0]]):
            tile, mapped = self.bent_stair(path), []
            records = fit_steps({(0, 0): tile}, s.box(*tile['box']), self.two_runs, self.two_runs, mapped=mapped)
            self.assertEqual(records, [])
            self.assertEqual([(r['way'], r['bend'], r['index']) for r in mapped],
                             [('turn', 1, 0), ('turn', 0, 1)])
            a, b = tile['stairFits']
            self.assertAlmostEqual(a['high'], b['low'])
            self.assertEqual(a['approaches'][1], b['approaches'][0])
            self.assertLess(a['fades'][1][1], 2.2)
            self.assertEqual(a['fades'][1], b['fades'][0])

    def test_bend_needs_two_rises_and_a_visible_flat_landing(self):
        def crown(x, y):
            return self.two_runs(x, y)+.34*(np.hypot(x-6, y)<.32)
        for bare, top in [(self.two_runs, crown), (crown, crown), (climb, climb)]:
            tile, mapped = self.bent_stair(), []
            fit_steps({(0, 0): tile}, s.box(*tile['box']), bare, top, mapped=mapped)
            self.assertFalse(mapped)
            self.assertFalse(tile.get('stairFits'))

    def test_bend_rejects_both_flights_if_one_landing_fails(self):
        from unittest.mock import patch

        def reject(flights, *_):
            flights[1][1]['result'] = 'unconfirmed landing'

        tile, mapped = self.bent_stair(), []
        with patch('terrain_stairs.finish_landings', side_effect=reject):
            fit_steps({(0, 0): tile}, s.box(*tile['box']), self.two_runs, self.two_runs,
                      ground=lambda _: (), mapped=mapped)
        self.assertEqual([r['result'] for r in mapped], ['unconfirmed landing']*2)
        self.assertFalse(tile.get('stairFits'))

    def test_stair_from_walk_has_one_owner_and_no_extra_survey_records(self):
        tile = dict(i=0, j=0, box=[-10, -10, 25, 30], walk=[
            dict(id=str(y), hw='steps', width=3, pts=[[0, y], [6, y]]) for y in (0, 12)])
        region = s.box(*tile['box'])
        mapped = []
        self.assertEqual(fit_steps({(0, 0): tile}, region, climb, climb, mapped=mapped), [])
        self.assertEqual([(r['survey'], r['index']) for r in mapped], [(False, 0), (False, 1)])
        self.assertEqual([f['path'] for f in tile['stairFits']], ['0', '12'])
        tile['flights'] = [staircase()]
        mapped = []
        records = fit_steps({(0, 0): tile}, region, climb, climb, mapped=mapped)
        self.assertEqual(len(records), 1)
        self.assertEqual([r['way'] for r in mapped], ['12'])
        self.assertEqual([f['index'] for f in tile['stairFits']], [0, 1])
        tile['walk'][1]['level'] = 1
        mapped = []
        fit_steps({(0, 0): tile}, region, climb, climb, mapped=mapped)
        self.assertEqual(mapped, [])

    def test_walk_alongside_flight_must_be_continuous_dry_and_visible(self):
        d = np.array([0., 4.])
        edges = np.array([[-1., 1.], [-1., 1.]])
        flight = Run(np.array([0., 0.]), np.array([1., 0.]), d, edges, 100., 102.)
        def find(objects=(), photo=102., ground=102.):
            return paved_sides(flight, d, edges, [None, [102., 102.]], s.box(-6,-6,6,6),
                               [s.STRtree(objects)], lambda x,y: np.full_like(x, ground),
                               lambda x,y: np.full_like(x, photo))
        self.assertEqual(find(), [0., 3.])
        self.assertEqual(find([s.box(0, 3.7, 2, 5)]), [0., 2.4])
        self.assertEqual(find([s.box(0, 2.5, 2, 5)]), [0., 0.])
        self.assertEqual(find(photo=108.), [0., 0.])
        self.assertEqual(find(ground=100.), [0., 0.])

    def test_corrected_stair_elevations_keep_the_lower_walk_at_the_foot(self):
        for offset in (0., 1.25):
            def observed(x, y):
                return np.where(y > 1., 100., climb(x, y)) + offset

            result, _, reason = fit(lidar=observed, photo=observed)
            self.assertEqual(reason, 'survey lidar')
            self.assertAlmostEqual(result['low'], 100. + offset, places=2)
            self.assertNotIn('sideWidths', result)
            self.assertEqual(result['lowerSides'], [False, True])

    def test_lower_walk_needs_evidence_beside_the_stone_and_past_the_high_landing(self):
        d = np.array([0., 5.])
        edges = np.array([[-1., 1.], [-1., 1.]])
        flight = Run(np.array([0., 0.]), np.array([1., 0.]), d, edges, 100., 103.)
        def flat(x, y):
            return np.full_like(x, 100.)
        def find(lidar=flat, photo=flat, obstacles=(), shelf=100.):
            return paved_sides(flight, d, edges, [[shelf, shelf], None], s.box(-9,-9,9,9),
                               [s.STRtree(obstacles)], lidar, photo, lower=True)
        self.assertEqual(find(), [2.4, 0.])
        self.assertEqual(find(lidar=lambda x,y: 100. + (x > 6)), [0., 0.])
        self.assertEqual(find(lidar=lambda x,y: 100. + (y > -2)), [0., 0.])
        self.assertEqual(find(photo=lambda x,y: 100. + (y > -2)), [0., 0.])
        self.assertEqual(find(obstacles=[s.box(5.5, -4, 6, -2)]), [0., 0.])
        self.assertEqual(find(photo=None), [0., 0.])
        self.assertEqual(find(shelf=99.5, lidar=lambda x,y: flat(x,y)-.5,
                              photo=lambda x,y: flat(x,y)-.5), [0., 0.])

    def test_long_flight_with_a_level_landing(self):
        d = np.linspace(0, 20, 81)
        z = np.interp(d, [0, 9, 11, 20], [100, 103, 103, 106])
        profile = np.array(stair_profile(d, z, 100, 106))
        run, rise = np.diff(profile, axis=0).T
        self.assertGreater(len(run), 32)
        self.assertEqual(len(run[rise == 0]), 1)
        self.assertGreater(run[rise == 0][0], 1)
        self.assertTrue(np.all((rise >= 0) & (rise < .2)))
        np.testing.assert_allclose(profile[[0, -1]], [[0, 100], [20, 106]])

    def test_survey_taper_and_split_paths(self):
        flight = staircase(taper=.1)
        paths = [s.LineString([(-1, 0), (3, .15)]), s.LineString([(3, .15), (7, .3)])]
        result, _, reason = fit(flight, paths=paths)
        self.assertEqual(reason, 'mapped lidar')
        widths = np.diff(result['edges'], axis=1)
        self.assertGreater(widths[-1, 0], widths[0, 0] + .4)
        self.assertEqual(result['approaches'][0], [3, 100])
        # Tread one records its top, not the height of the lower landing.
        self.assertEqual(result['low'], 100)
        self.assertAlmostEqual(result['high'], 103.04)
        self.assertEqual(fit(flight)[2], 'survey lidar')

    def test_two_steps_need_a_real_climb_and_clear_ground(self):
        short = staircase(count=2, length=.8)
        def lidar(x, y):
            return 100+np.clip(x, 0, .8)*.4
        result, _, _ = fit(short, lidar=lidar)
        self.assertEqual(result['count'], 2)
        for z in [lambda x,y: lidar(x,y)+6., lambda x,y: 200-lidar(x,y),
                  lambda x,y: x*0+100., lambda x,y: x*np.nan]:
            self.assertEqual(fit(short, lidar=z)[2], 'unconfirmed height')
        self.assertEqual(survey_run(staircase(1))[1], 'single tread')
        self.assertEqual(fit(short, lidar=lidar, buildings=[s.box(.2,-1,.3,1)])[2], 'building')

    def test_wide_flight_uses_the_fronts_when_centres_shift_sideways(self):
        shape = s.box(0, -5, 1.8, 5)
        cuts = [-1, .3, .6, .9, 1.2, 1.5, 3]
        treads, noses = [], []
        for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
            ring = s.Polygon([(a-.35,-5), (b-.35,-5), (b+.35,5), (a+.35,5)])
            level = 100+.16*(i+1)
            treads.append([level, *s.get_coordinates(shape.intersection(ring))[:-1].ravel()])
            if i:
                edge = shape.intersection(s.LineString([(a-.35,-5), (a+.35,5)]))
                noses.append([level, *s.get_coordinates(edge).ravel()])
        flight = dict(t=treads, n=noses)
        run, _ = survey_run(flight)
        self.assertGreater(run.axis[0], .99)
        self.assertAlmostEqual(run.length, 1.8, delta=.05)
        self.assertGreater(np.ptp(run.edges,axis=1).min(), 9.9)
        from terrain_stair_audit import route
        path = route(flight)[0]
        self.assertGreater(path[-1,0]-path[0,0], 3)
        self.assertLess(np.ptp(path[:,1]), .1)

    def test_distinct_kerbs_limit_lane_buffer_but_never_cut_back_road_polygons(self):
        from terrain_stairs import stair_obstacles
        road = dict(pts=[[0,-10],[0,10]], width=8, kerb=[1.6,4.0])
        tile = dict(drive=[road], roads=dict(road=[[[[1,2],[3,2],[3,5],[1,5]]]]))
        hard, _, _ = stair_obstacles({0:tile})
        def blocked(x,y):
            return bool(len(hard.query(s.Point(x,y), predicate='intersects')))
        self.assertFalse(blocked(2,0))
        self.assertTrue(blocked(-2,0))
        self.assertTrue(blocked(2,4))

    def test_photo_must_connect_to_a_landing_at_the_same_level(self):
        def floating(x, y):
            return np.where((x>=0) & (x<=6), climb(x,y), 110)
        self.assertEqual(fit(lidar=lambda x,y: 95+x*0, photo=floating)[2], 'unconfirmed landing')

    def test_clipped_corner_keeps_all_blends_off_traffic(self):
        obstacle = s.box(2, 1.12, 4, 3)
        result, strip, _ = fit(blocked=[obstacle])
        self.assertGreaterEqual(strip.distance(obstacle), result['margin'] * 1.41)
        self.assertGreater(strip.area, 10.)
        self.assertEqual(fit(blocked=[s.box(2, -2, 4, 2)])[2], 'traffic or water')
        result, _, _ = fit(blocked=[s.box(-2, -2, -1.6, 2)])
        self.assertLess(result['approaches'][0][0] + result['margin'], 1.61)

    def test_independent_landing_above_a_scan_drop(self):
        def dip(x, y):
            return climb(x, y) - 4*(x>6.7)
        lost = fit(lidar=dip)[0]
        self.assertLess(lost['approaches'][1][0], 1)
        matched = fit(lidar=dip, photo=climb)[0]
        self.assertEqual(matched['approaches'][1], [3, 103.04])
        self.assertEqual(fit(lidar=dip, photo=lambda x,y: climb(x,y)+7)[0], lost)
        self.assertEqual(fit(lidar=lambda x,y: x*np.nan, photo=climb)[2], 'survey photo')

    def test_tile_cut_propagates_grade_once_even_without_walk_tags(self):
        flight = staircase()
        a = dict(box=[-10,-10,3,10], flights=[flight, flight])
        b = dict(box=[3,-10,15,10])
        tiles = {(0,0): a, (1,0): b}
        region = s.box(-10,-10,15,10)
        for _ in range(2):
            self.assertEqual(len(fit_steps(tiles, region, climb)), 1)
            self.assertEqual(len(a['flights']), 1)
            self.assertNotIn('stairFits', b)
            self.assertEqual(b['stairHalo'], [dict(a['stairFits'][0], index=-1)])
        # A road beyond a tile edge is still an obstacle.
        b['drive'] = [dict(pts=[[5,-2],[5,2]], width=1)]
        self.assertEqual(fit_steps(tiles, region, climb)[0]['result'], 'traffic or water')
        self.assertNotIn('stairFits', a)
        self.assertNotIn('stairHalo', b)
        b['drive'][0]['tunnel'] = True
        self.assertEqual(fit_steps(tiles, region, climb)[0]['result'], 'survey lidar')
        self.assertEqual(fit_steps(tiles, s.box(12,0,15,10), climb)[0]['result'], 'outside region')

    def test_connections_require_a_clear_matching_survey_in_both_directions(self):
        from terrain_stair_landings import D
        a, b = staircase(), staircase()
        for tread in b['t']:
            tread[0] += 3.84
            tread[1::2] = [x+14 for x in tread[1::2]]
        region = s.box(-16, -12, 35, 12)

        def sample(ends):
            # A false terrace occupies the whole gap in the input mesh.
            return [np.full((len(D), 3), e.height+5) for e in ends]

        def ground(x, y):
            return np.interp(x, [0, 6, 14, 20], [100, 103.04, 103.84, 106.88])

        def run(mid, road=False):
            left = dict(box=[-16, -12, 10, 12], flights=[a])
            right = dict(box=[10, -12, 35, 12], flights=[b])
            if road:
                left['drive'] = [dict(pts=[[10, -6], [10, 6]], width=2)]
            records = fit_steps({(0, 0):left, (1, 0):right}, region, mid, ground=sample)
            return left, right, records

        left, right, records = run(ground)
        self.assertEqual(records[0]['connects'], ['1_0', 0])
        self.assertGreater(records[0]['gapError'], 4)
        for t, side in [(left, 1), (right, 0)]:
            stair = t['stairFits'][0]
            self.assertGreater(stair['approaches'][side][0], 4)
            self.assertGreater(stair['fades'][side][1], 5)
            self.assertAlmostEqual(stair['approaches'][side][1], 103.44, delta=.06)
            self.assertEqual(t['stairHalo'][0]['index'], -1)
        self.assertNotIn('connects', run(lambda x, y: ground(x, y)+2*(abs(x-10) < 1))[2][0])
        left, _, records = run(ground, road=True)
        self.assertNotIn('connects', records[0])
        self.assertLess(left['stairFits'][0]['fades'][1][1], 3.01)

    def test_landing_reaches_the_other_side_of_a_false_terrace(self):
        from terrain_stair_landings import D

        def sample(ends):
            base = np.array([np.full((len(D), 3), e.height) for e in ends])
            base[1, D < 4] -= 5
            return base

        tile = dict(box=[-20,-20,35,20], flights=[staircase()])
        fit_steps({(0, 0):tile}, s.box(*tile['box']), climb, ground=sample)
        fitted = tile['stairFits'][0]
        self.assertAlmostEqual(fitted['approaches'][1][0], 4)
        self.assertAlmostEqual(fitted['approaches'][1][1], fitted['high'])

    def test_short_landing_ends_on_the_pavement_before_a_drop(self):
        from terrain_stair_landings import D, landing_at, transition

        def land(side, *, steep=True, flat=True, paired=False):
            e = landing_at(fit()[0], side, s.box(-20,-20,35,20),
                           s.STRtree([]), s.STRtree([]), s.STRtree([]), climb, None)
            sign = 1 - 2*side
            e.approach[:] = [1., e.height+sign*.35]
            e.scans = np.array([sign*np.maximum(0, D[::2]-.5)*(.8 if steep else .15)])
            e.ground = np.full((len(D), 3), e.height+.04)
            e.ground[:, 0] += .9
            if not flat:
                e.ground[:, 2] += .9
            transition(e, paired)
            return e.approach[1]-e.height

        for side in (0, 1):
            with self.subTest(side=side):
                self.assertAlmostEqual(land(side), .04, places=4)
                for kwargs in (dict(steep=False), dict(flat=False), dict(paired=True)):
                    self.assertAlmostEqual(abs(land(side, **kwargs)), .35)

    def test_return_to_the_path_between_scan_stations_before_the_kerb(self):
        from terrain_stair_landings import D, landing_at, measured_exit
        fitted = fit()[0]
        e = landing_at(fitted, 1, s.box(-20,-20,35,20),
                       s.STRtree([]), s.STRtree([]), s.STRtree([]), climb, None)
        e.ground = np.full((len(D), 3), e.height)
        e.ground[D < 3.125] -= 3
        self.assertIsNone(measured_exit(e, 3.1))
        self.assertEqual(measured_exit(e, 3.24), (3.125, 3.24))
        self.assertAlmostEqual(e.approach[1], e.height)
        e.scans[:, 6:8] += 2
        self.assertIsNone(measured_exit(e, 3.24))

    def test_do_not_extend_an_already_level_path_off_the_next_bank(self):
        from terrain_stair_landings import D, landing_at, transition
        fitted = fit()[0]
        e = landing_at(fitted, 1, s.box(-20,-20,35,20),
                       s.STRtree([]), s.STRtree([]), s.STRtree([]), climb, None)
        e.ground = np.full((len(D), 3), e.height)
        e.ground[D >= 3] -= 4
        self.assertLess(transition(e, False)[1], 3)
        self.assertGreaterEqual(transition(e, True)[1], 3)

    def test_long_stair_return_leaves_the_lower_path_on_its_own_terrace(self):
        from terrain_stair_landings import D, landing_at, transition
        fitted = fit()[0]
        empty = s.STRtree([])
        e = landing_at(fitted, 1, s.box(-20,-20,35,20), empty, empty, empty, climb, None)
        e.approach[:] = [3., e.height]
        bank = -3*np.clip(D-3.5, 0, 1)
        e.ground = np.repeat((e.height+bank)[:, None], 3, axis=1)
        normal = e.axis[::-1]*[-1, 1]
        paths = s.STRtree([s.LineString([e.origin+5*e.axis+u*normal for u in (-3, 3)])])
        e.scans[0] = bank[::2]
        self.assertGreater(transition(e, True)[1], 5)
        start, end = transition(e, True, paths)
        self.assertGreaterEqual(start, 1)
        self.assertLessEqual(end, 3.5)
        # A false bank in the mesh alone still needs the longer fade.
        e.scans[0] = 0
        self.assertGreater(transition(e, True, paths)[1], 5)

    def test_reject_unsupported_end_next_to_water(self):
        from terrain_stair_landings import D

        def sample(ends):
            return [np.full((len(D), 3), e.height+3) for e in ends]

        pond = [[[[-10,-5], [-.65,-5], [-.65,5], [-10,5]]]]
        tile = dict(box=[-20,-20,35,20], flights=[staircase()], areas=dict(water=pond))
        records = fit_steps({(0, 0):tile}, s.box(*tile['box']), climb, ground=sample)
        self.assertEqual(records[0]['result'], 'unconfirmed landing')
        self.assertNotIn('stairFits', tile)

    def test_kerb_correction_respects_riser_limits_and_keeps_other_end(self):
        from terrain_stair_landings import D, landing_at, match_short_end
        fitted = fit()[0]
        e = landing_at(fitted, 0, s.box(-20,-20,35,20),
                       s.STRtree([]), s.STRtree([]), s.STRtree([]), climb, None)
        e.ground = np.full((len(D), 3), e.height-.85)
        match_short_end(e)
        self.assertAlmostEqual(fitted['high'], 103.04)
        self.assertLess(fitted['low'], 99.5)
        self.assertEqual(fitted['approaches'][0][1], fitted['low'])
        self.assertLessEqual(np.max(np.diff(np.array(fitted['profile'])[:,1])), .2001)

    def test_lower_tunnel_approach_leaves_the_upper_plaza_alone(self):
        from terrain_passages import stair_entrances
        from terrain_stair_landings import D, landing_at
        from unittest.mock import patch
        stairs = dict(id='stairs', u=1, v=2, hw='steps', width=2, pts=[[0,0],[6,0]])
        way = dict(id='passage', u=1, v=3, hw='footway', width=2, pts=[[0,0],[-10,0]], level=-1, tunnel=True)
        layer = dict(kind='tunnel', level=-1, polys=[[[[0,-2], [-10,-2], [-10,2], [0,2]]]])
        tile = dict(box=[-12,-10,12,10], walk=[way, stairs], structures=[layer])
        fitted = fit()[0]
        e = landing_at(fitted, 0, s.box(*tile['box']), s.STRtree([]), s.STRtree([]), s.STRtree([]), climb, None)
        e.ground = np.broadcast_to(np.where(D[:,None] >= 1.5, 104., 100.), (len(D), 3))
        connect = stair_entrances(None, {(0,0):tile})
        with patch('terrain_passages.tunnel_floor', return_value=np.array([100.7, 101.5])):
            tile['drive'] = [dict(level=-1, width=3, pts=way['pts'])]
            self.assertIsNone(connect(e, D))
            tile.pop('drive')
            self.assertEqual(connect(e, D), (.5, 1.4))
            ramp, = layer['ramps']
            self.assertEqual(ramp['pts'][1][2], fitted['low'])
            self.assertEqual(ramp['pts'][-1][2], 101.5)
            self.assertIsNone(connect(e, D))  # never stack on an existing ramp
        layer.pop('ramps')
        way['u'] = 7
        self.assertIsNone(stair_entrances(None, {(0,0):tile})(e, D))

    def test_flared_landing_keeps_the_continuous_stair_run(self):
        flight = staircase(count=19)
        for t in flight['t'][-4:]:
            a, b = t[1], t[5]
            t[4], t[6] = 1+1.5*(a-4.7), 1+1.5*(b-4.7)
            t[2], t[8] = -t[4], -t[6]
        fitted, _, reason = fit(flight)
        self.assertEqual(reason, 'survey lidar')
        self.assertGreater(np.ptp(fitted['edges'][-1]), 2.2*np.ptp(fitted['edges'][0]))

    def test_parallel_survey_offset_requires_vertical_and_transverse_support(self):
        def lower(x,y):
            return climb(x,y)-1.4
        self.assertEqual(fit(lidar=lower)[2], 'unconfirmed height')
        self.assertEqual(fit(lidar=lower, photo=climb)[2], 'survey photo')
        self.assertEqual(fit(lidar=lower, photo=lower)[2], 'survey lidar')
        result = fit(lidar=lower, photo=lower)[0]
        self.assertAlmostEqual(result['low'], 98.6, delta=.02)
        self.assertEqual(fit(lidar=lambda x,y: lower(x,y)+2*y, photo=lower)[2],
                         'unconfirmed height')

    def test_ground_rail_crosses_tile_cut_but_stops_at_road_and_deck(self):
        tiles = {
            1: dict(rails=[dict(kind='rail', pts=[[0, 0], [50, 0]])]),
            2: dict(rails=[dict(kind='rail', pts=[[50, 0], [200, 0]]),
                           dict(kind='tram', pts=[[0, 20], [200, 20]])],
                    drive=[dict(width=8, pts=[[100, -15], [100, 15]])],
                    bridgeTracks=[dict(level=1, pts=[[160, 0], [200, 0]])]),
        }
        def lidar(x, y):
            return 200 + x*.01 + 5*(x == 20)
        grades = list(fit_rails(tiles, s.box(-30, -30, 230, 30), lidar))
        self.assertTrue(any(g[2] <= 50 <= g[6] and min(g[10:12]) == 100 for g in grades))
        for g in grades:
            self.assertEqual(g[3], 0)
            self.assertTrue(g[6] <= 92 or 108 <= g[2] < 155)
            self.assertLess(abs(g[8]-g[4]), 8)

    def test_only_confirmed_missing_ballast_is_recovered(self):
        from terrain_access import rail_profile

        line = s.LineString([(0, 0), (100, 0)])
        def lidar(x, y):
            return 205. - (abs(x - 50) <= 4) * 4
        def weight(height):
            planes = rail_profile(line, lidar, lambda x, y: np.full_like(x, height))
            return max([p[10] for p in planes if p[2] == 50] + [0])
        self.assertEqual(weight(205), 100)
        self.assertEqual(weight(201), 0)
        self.assertEqual(weight(211), 0)

    def test_turnout_does_not_fade_at_the_internal_node(self):
        tracks = [dict(kind='rail', pts=[[0, 0], p]) for p in ([-40, 0], [40, 0], [40, 6])]
        planes = list(fit_rails({1: dict(rails=tracks)}, s.box(-60, -30, 60, 30),
                                lambda x, y: np.full_like(x, 180.)))
        weights = [p[j] for p in planes for i, j in [(2, 10), (6, 11)] if p[i] == 0]
        self.assertEqual(weights, [100, 100, 100])

    def test_parallel_sleeper_beds_share_support_only_at_the_same_level(self):
        from terrain_access import share_ballast

        def track(y, z, w):
            return [0, 1.15, 0, y, z, 0, 2, y, z, 0, w, w, 5]
        planes = [track(0, 20900, 100), track(2, 20901, 0),
                  track(1, 20200, 0), track(4, 20901, 0)]
        share_ballast(planes)
        self.assertEqual(planes[1][10:12], [83, 83])
        self.assertEqual(planes[2][10:12], [0, 0])
        self.assertEqual(planes[3][10:12], [67, 67])


class StairDirectionTests(unittest.TestCase):
    def setUp(self):
        # The boundary plane suggests an eastbound ascent, but both
        # independent height sources climb south along the mapped stairs.
        self.flight = staircase(count=10, length=4, half=1.5)
        self.path = s.LineString([(0, 4), (2, 4), (2, -4)])

    @staticmethod
    def slope(x, y):
        return 95 - np.clip(y, -1.5, 1.5)*.5

    def test_follow_the_crossing_segment_uphill_in_either_mapping_direction(self):
        for path in [self.path, self.path.reverse()]:
            f, shape, reason = fit(self.flight, paths=[path], lidar=self.slope, photo=self.slope)
            self.assertTrue(reason.startswith('reoriented '))
            self.assertAlmostEqual(f['dy'], -1)
            self.assertAlmostEqual(f['x'], 2)
            self.assertAlmostEqual(f['high']-f['low'], 1.5, delta=.04)
            self.assertGreater(shape.area, 11)
            self.assertLessEqual(max(np.diff(np.array(f['profile'])[:, 1])), .2)

    def test_reject_occlusion_wrong_direction_and_short_intersections(self):
        for path, photo in [(self.path, None), (self.path, lambda x, y: x*0+101),
                            (self.path, lambda x, y: self.slope(x, -y)),
                            (s.LineString([(2, 2), (2, 0)]), self.slope)]:
            f, _, _ = fit(self.flight, paths=[path], lidar=self.slope, photo=photo)
            self.assertIsNone(f)
        self.assertIsNone(fit(self.flight, lidar=self.slope, photo=self.slope)[0])

    def test_keep_a_confirmed_survey_despite_a_crossing(self):
        def along(x, y):
            return 100 + .4*x
        f, _, reason = fit(self.flight, paths=[self.path], lidar=along, photo=along)
        self.assertAlmostEqual(f['dx'], 1)
        self.assertFalse(reason.startswith('reoriented '))

    def test_keep_road_clearance(self):
        f, _, _ = fit(self.flight, paths=[self.path], lidar=self.slope, photo=self.slope,
                      blocked=[s.box(-1, -3, 5, 3)])
        self.assertIsNone(f)
