import unittest

import numpy as np
import shapely

import road_ribbons as rr


def street(pts, half=4.0, ends=(False, False)):
    return dict(pts=np.asarray(pts, float), kl=half, kr=half, ends=ends)


def plane(a=0.0, b=0.0, h=200.0):
    return lambda xs, ys: h + a * np.asarray(xs, float) + b * np.asarray(ys, float)


class Fit(unittest.TestCase):
    def test_unsurveyed_hillside_uses_only_the_centreline(self):
        pieces = [street([[0, 0], [60, 0]])]
        missing = plane(h=np.nan)
        coarse = plane(a=.04, b=.45)
        rib, = rr.fit_network(pieces, missing, missing, fallback=coarse)
        np.testing.assert_allclose(rib["z"], 200 + .04 * rib["xy"][:, 0], atol=.01)
        np.testing.assert_allclose(rib["c"], 0, atol=.001)
        measured, = rr.fit_network(pieces, plane(h=205), fallback=coarse)
        np.testing.assert_allclose(measured["z"], 205, atol=.01)
        self.assertEqual(rr.fit_network(pieces, missing, missing, fallback=missing), [None])

    def test_a_street_over_an_underpass_takes_the_surface_model_over_the_scans_trench(self):
        # Jeremiášova: the bare-earth LiDAR has the underpass's floor across the street, 3 m
        # under it, 4 m wide; IPR's surface model has the street.
        road = plane(0.02)

        def lidar(xs, ys):
            xs = np.asarray(xs, float)
            return road(xs, ys) - np.where(np.abs(xs - 50) < 2, 3.0, 0.0)
        r = rr.fit_network([street([[0, 0], [100, 0]])], lidar, road)[0]
        want = road(r["xy"][:, 0], r["xy"][:, 1])
        self.assertLess(np.abs(r["z"] - want).max(), 0.05)

    def test_a_street_out_of_the_scans_ends_where_they_do(self):
        # By Řepy at the city's edge: the scans stop halfway along a street on a slope, and
        # the fit carried the slope on, 3 m down a metre for 100 m.
        road = plane(0.05)

        def scan(xs, ys):
            xs = np.asarray(xs, float)
            return np.where(xs < 50, road(xs, ys), np.nan)
        r = rr.fit_network([street([[0, 0], [150, 0]])], scan, scan)[0]
        self.assertLessEqual(r["xy"][:, 0].max(), 51.0, "the ribbon stops at the last reading")
        self.assertTrue(r["seen"][0] and r["seen"][-1])
        self.assertLess(np.abs(r["z"] - road(r["xy"][:, 0], r["xy"][:, 1])).max(), 0.05)

    def test_a_parked_car_counts_for_little(self):
        road = plane(0.0, 0.0)

        def scan(xs, ys):
            xs, ys = np.asarray(xs, float), np.asarray(ys, float)
            return road(xs, ys) + np.where((np.abs(xs - 40) < 2.5) & (ys < -1.5), 1.5, 0.0)
        r = rr.fit_network([street([[0, 0], [80, 0]])], scan, scan)[0]
        self.assertLess(np.abs(r["z"] - 200).max(), 0.1)
        self.assertLess(np.abs(r["c"]).max(), 0.03, "nor leans it")

    def test_crossfall_is_read_across(self):
        lean = plane(0.01, 0.03)  # (3 % to the left of a street running east)
        r = rr.fit_network([street([[0, 0], [60, 0]])], lean, lean)[0]
        self.assertAlmostEqual(float(np.median(r["c"])), 0.03, delta=0.005)

    def test_two_streets_crossing_meet_at_one_height(self):
        # Each scan has its own small offset under each street, so alone they'd differ.
        def scan(xs, ys):
            xs, ys = np.asarray(xs, float), np.asarray(ys, float)
            return 200 + 0.03 * xs + np.where(np.abs(ys) < 4, 0.25, 0.0)
        a = street([[-50, 0], [50, 0]])
        b = street([[0, -50], [0, 50]])
        ra, rb = rr.fit_network([a, b], scan, scan)
        za = np.interp(0, ra["xy"][:, 0], ra["z"])
        zb = np.interp(0, rb["xy"][:, 1], rb["z"])
        self.assertLess(abs(za - zb), 0.05)

    def test_pieces_meeting_at_a_node_meet(self):
        scan = plane(0.05)
        ra, rb = rr.fit_network([street([[0, 0], [40, 0]]), street([[40, 0], [80, 10]])], scan, scan)
        self.assertLess(abs(ra["z"][-1] - rb["z"][0]), 0.03)

    def test_an_end_at_a_deck_is_pinned_to_the_deck(self):
        scan = plane()
        decks = lambda x, y: [201.0] if x > 59 else []  # noqa: E731
        r = rr.fit_network([street([[0, 0], [60, 0]], ends=(False, True))], scan, scan, decks_at=decks)[0]
        self.assertAlmostEqual(float(r["z"][-1]), 201.0, delta=0.15)
        self.assertAlmostEqual(float(r["z"][0]), 200.0, delta=0.1)

    def test_a_bridge_overhead_at_an_end_is_no_pin(self):
        scan = plane()
        decks = lambda x, y: [205.0] if x > 59 else []  # noqa: E731
        r = rr.fit_network([street([[0, 0], [60, 0]], ends=(False, True))], scan, scan, decks_at=decks)[0]
        self.assertLess(np.abs(r["z"] - 200.0).max(), 0.05)

    def test_under_a_deck_the_surface_model_is_not_read(self):
        # The surface model sees the bridge over the street, 6 m up.
        road = plane()

        def dsm(xs, ys):
            xs = np.asarray(xs, float)
            return road(xs, ys) + np.where(np.abs(xs - 30) < 6, 6.0, 0.0)

        def lidar(xs, ys):
            xs = np.asarray(xs, float)
            return np.where(np.abs(xs - 30) < 6, np.nan, road(xs, ys))
        under = lambda xs, ys: np.abs(np.asarray(xs, float) - 30) < 6  # noqa: E731
        r = rr.fit_network([street([[0, 0], [60, 0]])], lidar, dsm, under_at=under)[0]
        self.assertLess(np.abs(r["z"] - 200).max(), 0.05)

    def test_under_a_deck_the_lidar_alone_is_the_street_even_between_higher_streets(self):
        # Two streets 3 m up meet this one's ends; under the deck in its middle the LiDAR
        # alone sees it, at 200, and the surface model sees the deck, at 204.
        def lidar(xs, ys):
            xs = np.asarray(xs, float)
            return np.where((xs < 10) | (xs > 50), 203.0, 200.0)
        dsm = lambda xs, ys: np.where((np.asarray(xs, float) < 10) | (np.asarray(xs, float) > 50), 203.0, 204.0)  # noqa: E731
        under = lambda xs, ys: (np.asarray(xs, float) >= 10) & (np.asarray(xs, float) <= 50)  # noqa: E731
        r = rr.fit_network([street([[0, 0], [60, 0]])], lidar, dsm, under_at=under)[0]
        self.assertLess(abs(float(r["z"][30]) - 200.0), 0.1)


class Widths(unittest.TestCase):
    def test_each_station_reads_the_surveyed_kerbs(self):
        # The surveyed carriageway: y from -3 to 5 (the map's line 1 m off its middle),
        # a lay-by to y = 7.5 for x in 20..30, a crossing street (x 50..60) running off
        # far to the north, and a gap at x 80..85 where the survey has nothing.
        carriage = shapely.union_all([shapely.box(0, -3, 80, 5), shapely.box(85, -3, 100, 5),
                                      shapely.box(20, 5, 30, 7.5), shapely.box(50, -40, 60, 40)])
        shapely.prepare(carriage)
        piece = street([[0, 0], [100, 0]], half=3.5)
        xy, u, nrm = rr.stations(piece)
        kl, kr = rr.station_widths(piece, xy, nrm, carriage)
        at = lambda x: int(np.argmin(np.abs(xy[:, 0] - x)))  # noqa: E731
        self.assertAlmostEqual(kl[at(10)], 5.0, delta=0.15, msg="left to the kerb at 5 m, not the map's 3.5 m")
        self.assertAlmostEqual(kr[at(10)], 3.0, delta=0.15)
        self.assertAlmostEqual(kl[at(25)], 7.5, delta=0.15, msg="the lay-by")
        self.assertLessEqual(kl[at(55)], 5.0 + rr.WIDER + 0.01, "a crossing street is not the street's own width")
        self.assertAlmostEqual(kl[at(82)], 3.5, msg="where the survey has nothing, the map's kerbs")
        flat_l, flat_r = rr.station_widths(piece, xy, nrm, None)
        self.assertTrue(np.all(flat_l == 3.5) and np.all(flat_r == 3.5))

    def test_in_a_junction_a_street_keeps_the_maps_widths(self):
        # Two streets crossing at x = 50: the carriageway runs on 20 m along the crossing
        # one, which isn't the first street's width.
        carriage = shapely.union_all([shapely.box(0, -3.5, 100, 3.5), shapely.box(46.5, -40, 53.5, 40)])
        shapely.prepare(carriage)
        flat = lambda xs, ys: np.full(np.shape(xs), 200.0)  # noqa: E731
        f, g = rr.fit_network([street([[0, 0], [100, 0]], half=3.5), street([[50, -40], [50, 40]], half=3.5)], flat, carriage=carriage)
        at = int(np.argmin(np.abs(f["xy"][:, 0] - 50)))
        self.assertAlmostEqual(f["kl"][at], 3.5)
        self.assertAlmostEqual(f["kl"][int(np.argmin(np.abs(f["xy"][:, 0] - 10)))], 3.5, delta=0.15)

    def test_the_fit_reads_across_the_surveyed_width(self):
        # LiDAR: the road at 200 m from y = -3 to 5, the pavement 0.15 m up past each kerb.
        lidar = lambda xs, ys: np.where((np.asarray(ys) >= -3) & (np.asarray(ys) <= 5), 200.0, 200.15)  # noqa: E731
        carriage = shapely.box(-10, -3, 110, 5)
        shapely.prepare(carriage)
        f, = rr.fit_network([street([[0, 0], [100, 0]], half=6.0)], lidar, carriage=carriage)
        self.assertLess(np.abs(f["z"] - 200.0).max(), 0.02, "no pavement read as road")
        # (On the map's 6 m either side the right edge's samples were the pavement: the
        # street leant 1.2 % that isn't there.)
        self.assertLess(abs(float(np.median(f["c"]))), 0.003)
        self.assertAlmostEqual(float(np.median(f["kl"])), 5.0, delta=0.15)

    def test_a_width_stops_at_the_street_beside_it(self):
        # Two streets side by side, their lines 8 m apart, the survey's surface running on
        # from one to the other; the lower one 2 m down a ramp's wall. The upper one's width
        # reaching over the lower one tied the two together.
        carriage = shapely.box(-10, -3, 110, 11)
        shapely.prepare(carriage)
        lidar = lambda xs, ys: np.where(np.asarray(ys) > 4.5, 198.0, 200.0)  # noqa: E731
        upper, lower = rr.fit_network([street([[0, 0], [100, 0]], half=3.0), street([[0, 8], [100, 8]], half=3.0)], lidar, carriage=carriage)
        mid = slice(2, -2)  # (an end station lies on the edge of the other's outline)
        self.assertLessEqual(float(upper["kl"][mid].max()), 5.0 + 0.15, "the upper one stops at the lower one's kerb")
        self.assertLessEqual(float(lower["kr"][mid].max()), 5.0 + 0.15)
        self.assertLess(np.abs(upper["z"] - 200.0).max(), 0.05)
        self.assertLess(np.abs(lower["z"] - 198.0).max(), 0.05)


class Network(unittest.TestCase):
    def test_both_directions_once_and_the_deck_left_out(self):
        tile = dict(box=[0, 0, 250, 250], drive=[
            dict(u="a", v="b", pts=[[0, 10], [100, 10]], width=8),
            dict(u="b", v="a", pts=[[100, 10], [0, 10]], width=8),
            dict(u="b", v="c", pts=[[100, 10], [160, 10]], width=8, bridge=True, level=1),
            dict(u="c", v="d", pts=[[160, 10], [200, 10], [240, 10]], width=8, levels=[[0, 0], [40, -1]]),
        ])
        pieces = rr.network(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertEqual(len(pieces), 2)
        first = [p for p in pieces if p["pts"][:, 0].min() < 1][0]
        self.assertEqual(first["ends"], (False, True), "it ends at the deck")
        other = [p for p in pieces if p is not first][0]
        self.assertEqual(other["ends"], (True, True), "between the deck and the tunnel")
        self.assertAlmostEqual(float(other["pts"][:, 0].max()), 200.0)

    def test_the_maps_kerbs_are_right_then_left(self):
        # build_tiles writes "kerb" as [right, left] (ground.ts): here 2 m to the right of
        # the way's direction and 5 m to its left.
        tile = dict(box=[0, 0, 250, 250], drive=[dict(u="a", v="b", pts=[[0, 10], [100, 10]], width=10, kerb=[2.0, 5.0])])
        piece, = rr.network(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertEqual((piece["kl"], piece["kr"]), (5.0, 2.0))

    def test_under_a_bridge_wider_than_its_way_the_surface_model_is_not_read(self):
        bridge = dict(u="p", v="q", pts=[[-20, 5], [80, 5]], width=4.0, kerb=[5.0, 5.0], bridge=True, level=1)
        tile = dict(box=[0, -125, 250, 125], drive=[dict(u="a", v="b", pts=[[0, 0], [60, 0]], width=8), bridge])
        tile_of = lambda k: tile if k == "0_0" else None  # noqa: E731
        over = rr.overhead(tile_of, 0, 0)
        self.assertTrue(over.contains(shapely.Point(30, -1.0)), "the deck reaches past the way's own width")
        seen = {}
        fit = rr.fit_network
        try:
            rr.fit_network = lambda pieces, lidar_at, dsm_at, under_at, *rest: seen.setdefault("under", under_at) and []  # noqa: E731
            rr.ribbons(tile_of, 0, 0, None, None)
        finally:
            rr.fit_network = fit
        self.assertTrue(seen["under"](np.array([30.0, 30.0]), np.array([-1.0, -4.0])).tolist() == [True, False])


class Apply(unittest.TestCase):
    def test_the_carriageway_takes_the_ribbon_and_the_ground_beside_it_follows(self):
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        new = np.where(np.abs(X) < 2, 197.0, 200.0)  # (a trench across the street)
        new = np.where(np.abs(Y) > 12, 201.0, new)
        xy = np.c_[np.arange(-30, 30.01, 1.0), np.zeros(61)]
        rib = dict(xy=xy, u=np.tile([1.0, 0.0], (61, 1)), n=np.tile([0.0, 1.0], (61, 1)),
                   z=np.full(61, 200.0), c=np.zeros(61), kl=4.0, kr=4.0)
        carriage = np.abs(Y) <= 4
        # A step line across the street (the lattice's outline of the trench), and a wall beside it.
        across = np.c_[np.full(17, -2.0), np.arange(-4, 4.01, 0.5), np.full(17, 197.0), np.full(17, 200.0), np.zeros(17), np.zeros(17)]
        lines = across
        got, lines, n = rr.apply(new, lines, X, Y, [rib], carriage, np.zeros(X.shape, bool), None, None)
        self.assertLess(np.abs(got[carriage] - 200.0).max(), 0.01)
        self.assertGreater(n, 0)
        inner = np.abs(lines[:, 1]) < 3
        self.assertTrue(np.allclose(lines[inner, 2], lines[inner, 3]), "the outline across it levelled")
        # Beside it the trench is carried up, ramped back further out.
        self.assertGreater(got[(np.abs(X) < 1) & (np.abs(Y - 4.5) < 0.3)].min(), 199.5)
        self.assertLess(got[(np.abs(X) < 1) & (np.abs(Y - 11.5) < 0.3)].max(), 197.1)

    def test_a_wall_away_from_the_street_is_left_alone(self):
        gx = gy = np.arange(-30.0, 30.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        new = np.where(Y > 20, 210.0, 200.5)  # (a terrace 16 m off the street, its wall at y = 20)
        xy = np.c_[np.arange(-40, 40.01, 1.0), np.zeros(81)]
        rib = dict(xy=xy, u=np.tile([1.0, 0.0], (81, 1)), n=np.tile([0.0, 1.0], (81, 1)),
                   z=np.full(81, 200.0), c=np.zeros(81), kl=4.0, kr=4.0)
        wx = np.arange(-30, 30.01, 0.5)
        walls = np.c_[wx, np.full(len(wx), 20.0), np.full(len(wx), 210.0), np.full(len(wx), 200.5), np.ones(len(wx)), np.zeros(len(wx))]
        lidar = np.where(Y > 20, 210.0, 200.5)
        got, _, _ = rr.apply(new, np.zeros((0, 6)), X, Y, [rib], np.abs(Y) <= 4, np.zeros(X.shape, bool), walls, lidar)
        self.assertLess(np.abs(got - new)[Y > 12].max(), 1e-6)
        self.assertLess(np.abs(got[np.abs(Y) <= 4] - 200.0).max(), 0.01)

    def test_the_floor_of_a_cutting_beside_the_street_stays_down(self):
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        lidar = np.where(Y < -6, 192.0, 200.0)  # (the cutting's floor 8 m down, 2 m out from the kerb)
        new = np.where(Y < -6, 192.0, 199.0)  # (the street a metre low before)
        xy = np.c_[np.arange(-30, 30.01, 1.0), np.zeros(61)]
        rib = dict(xy=xy, u=np.tile([1.0, 0.0], (61, 1)), n=np.tile([0.0, 1.0], (61, 1)),
                   z=np.full(61, 200.0), c=np.zeros(61), kl=4.0, kr=4.0)
        got, _, _ = rr.apply(new, np.zeros((0, 6)), X, Y, [rib], np.abs(Y) <= 4, np.zeros(X.shape, bool), None, lidar)
        self.assertLess(np.abs(got[Y < -6.5] - 192.0).max(), rr.AGREE)
        self.assertLess(np.abs(got[np.abs(Y) <= 4] - 200.0).max(), 0.01)
        self.assertGreater(got[(Y > -5.6) & (Y < -4.4)].min(), 199.85, "the pavement beside it comes up with it")

    def test_a_terrace_inside_the_surveys_kerb_is_left_alone(self):
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        scan = np.where(Y > 3, 206.0, 200.0)  # (6 m up from 3 m left of the line; the kerb says 7)
        new = np.where(Y > 3, 206.0, 200.6)
        xy = np.c_[np.arange(-30, 30.01, 1.0), np.zeros(61)]
        rib = dict(xy=xy, u=np.tile([1.0, 0.0], (61, 1)), n=np.tile([0.0, 1.0], (61, 1)),
                   z=np.full(61, 200.0), c=np.zeros(61), kl=7.0, kr=4.0)
        carriage = (Y <= 7) & (Y >= -4)
        got, _, _ = rr.apply(new, np.zeros((0, 6)), X, Y, [rib], carriage, np.zeros(X.shape, bool), None, scan, scan)
        self.assertLess(np.abs(got - new)[Y > 3.4].max(), rr.AGREE)
        self.assertLess(np.abs(got[(Y >= -4) & (Y <= 2.5)] - 200.0).max(), 0.01)

    def test_scans_either_side_of_the_street_dont_keep_a_trench(self):
        # The surface model 1.2 m over the ribbon, the LiDAR a trench 1.8 m under it, and
        # the ground before on the trench: the carriageway takes the ribbon.
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        lidar, dsm = np.full(X.shape, 200.2), np.full(X.shape, 203.2)
        rib = dict(xy=np.c_[np.arange(-30, 30.01, 1.0), np.zeros(61)], u=np.tile([1.0, 0.0], (61, 1)),
                   n=np.tile([0.0, 1.0], (61, 1)), z=np.full(61, 202.0), c=np.zeros(61), kl=4.0, kr=4.0)
        carriage = np.abs(Y) <= 4
        got, _, _ = rr.apply(lidar.copy(), np.zeros((0, 6)), X, Y, [rib], carriage, np.zeros(X.shape, bool), None, lidar, dsm)
        self.assertLess(np.abs(got[np.abs(Y) <= 3] - 202.0).max(), 0.01)

    def test_a_bank_with_trees_on_it_keeps_its_ground(self):
        # Jeřabinová: the survey's kerb 4 m into a bank, the LiDAR 4 m over the street there
        # and the surface model higher still (the trees): both over it, the bank stays.
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        lidar = np.where(Y > 3, 204.0, 200.0)
        dsm = np.where(Y > 3, 210.0, 200.0)
        new = np.where(Y > 3, 204.0, 200.6)
        rib = dict(xy=np.c_[np.arange(-30, 30.01, 1.0), np.zeros(61)], u=np.tile([1.0, 0.0], (61, 1)),
                   n=np.tile([0.0, 1.0], (61, 1)), z=np.full(61, 200.0), c=np.zeros(61), kl=7.0, kr=4.0)
        carriage = (Y <= 7) & (Y >= -4)
        got, _, _ = rr.apply(new, np.zeros((0, 6)), X, Y, [rib], carriage, np.zeros(X.shape, bool), None, lidar, dsm)
        self.assertLess(np.abs(got - new)[Y > 3.4].max(), rr.AGREE)
        self.assertLess(np.abs(got[(Y >= -4) & (Y <= 2.5)] - 200.0).max(), 0.01)

    def _bank(self, lidar, dsm, kl, kr):
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        rib = dict(xy=np.c_[np.arange(-30, 30.01, 1.0), np.zeros(61)], u=np.tile([1.0, 0.0], (61, 1)),
                   n=np.tile([0.0, 1.0], (61, 1)), z=np.full(61, 200.0), c=np.zeros(61), kl=kl, kr=kr)
        carriage = (Y <= kl) & (Y >= -kr)
        L, D = lidar(Y), dsm(Y)
        got, _, _ = rr.apply(L.copy(), np.zeros((0, 6)), X, Y, [rib], carriage, np.zeros(X.shape, bool), None, L, D)
        return got, Y

    def test_a_wall_blurred_onto_the_kerb_is_road(self):
        # V Borovičkách: a garden wall at the kerb 3.5 m out, which the scans' grid smears a
        # metre onto the road (trees over it): that strip is the street's.
        got, Y = self._bank(lambda Y: np.where(Y > 2.5, 203.0, 200.0), lambda Y: np.where(Y > 2.5, 208.0, 200.0), 3.5, 3.5)
        self.assertLess(np.abs(got[(Y >= -3.5) & (Y <= 3.5)] - 200.0).max(), 0.01)

    def test_a_bank_over_the_streets_line_is_road(self):
        # Žatecká: the map's line 3 m up the bank beside the road; cars drive the line, so
        # the carriageway within LANE of it is laid at the street's height.
        got, Y = self._bank(lambda Y: np.where(Y > -1, 202.5, 200.0), lambda Y: np.where(Y > -1, 207.0, 200.0), 2.75, 2.75)
        self.assertLess(np.abs(got[(Y >= -2.75) & (Y <= 2.75)] - 200.0).max(), 0.01)

    def test_overlapping_ribbons_far_apart_are_not_blended(self):
        # A bridge's approach at 206 beside the quay street at 200, their kerbs overlapping.
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        line = lambda y, z: dict(xy=np.c_[np.arange(-30, 30.01, 1.0), np.full(61, y)], u=np.tile([1.0, 0.0], (61, 1)),  # noqa: E731
                                 n=np.tile([0.0, 1.0], (61, 1)), z=np.full(61, z), c=np.zeros(61), kl=4.0, kr=4.0)
        scan = np.where(Y > 3.5, 206.0, 200.0)
        h, _ = rr.surface_at([line(0.0, 200.0), line(7.0, 206.0)], X, Y, np.abs(Y - 3.5) <= 7.5, scan)
        self.assertLess(np.nanmax(np.abs(h - scan)[np.abs(Y - 3.5) <= 7.5]), 1e-6)

    def test_under_a_deck_the_lidar_alone_doesnt_take_the_street_away(self):
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        scan = np.full(X.shape, 202.5)  # (the abutment's slope, 2.5 m up)
        dsm = np.full(X.shape, np.nan)  # (under the deck: not read)
        rib = dict(xy=np.c_[np.arange(-30, 30.01, 1.0), np.zeros(61)], u=np.tile([1.0, 0.0], (61, 1)),
                   n=np.tile([0.0, 1.0], (61, 1)), z=np.full(61, 200.0), c=np.zeros(61), kl=4.0, kr=4.0)
        carriage = np.abs(Y) <= 4
        got, _, _ = rr.apply(np.full(X.shape, 201.0), np.zeros((0, 6)), X, Y, [rib], carriage, np.zeros(X.shape, bool), None, scan, dsm)
        self.assertLess(np.abs(got[carriage] - 200.0).max(), 0.01)

    def test_the_ground_over_a_tunnel_beside_the_street_is_the_streets_out_to_its_mouth(self):
        # A footway's underpass under the street along x = 0, reaching 4 m past the kerb (y 4 to 8)
        # into its cutting; the LiDAR reads the underpass's floor 4 m down, the surface model the street.
        gx = gy = np.arange(-20.0, 20.01, 0.5)
        X, Y = np.meshgrid(gx, gy)
        tunnel = np.abs(X) <= 3
        scan = np.where(tunnel | ((Y > 8) & (np.abs(X) <= 3)), 196.0, 200.0)
        dsm = np.where(tunnel & (Y > 8), 196.0, 200.0)  # (the cutting past the mouth at y = 8)
        dsm = np.where(tunnel & (Y > 7) & (Y <= 8), 201.2, dsm)  # (the parapet over the mouth)
        roof = tunnel & (Y <= 8)
        new = np.where(tunnel & (Y > 4), 196.0, np.where(Y > 4, 199.6, 200.0))  # (beside it a little under the LiDAR)
        rib = dict(xy=np.c_[np.arange(-30, 30.01, 1.0), np.zeros(61)], u=np.tile([1.0, 0.0], (61, 1)),
                   n=np.tile([0.0, 1.0], (61, 1)), z=np.full(61, 200.0), c=np.zeros(61), kl=4.0, kr=4.0)
        carriage = np.abs(Y) <= 4
        got, _, _ = rr.apply(new, np.zeros((0, 6)), X, Y, [rib], carriage, np.zeros(X.shape, bool), None, scan, dsm, roof)
        self.assertLess(np.abs(got[roof] - 200.0).max(), 0.01, "over the tunnel, the street's height to its mouth")
        self.assertLess(np.abs(got[tunnel & (Y > 8.6)] - 196.0).max(), rr.AGREE, "the cutting past the mouth stays down")
        self.assertLess(got[~tunnel & (Y > 4.4)].max(), 200.01, "nor the ground beside it lifted with the roof")


    def test_two_tiles_carry_a_street_past_their_seam_alike(self):
        # Tile A south of y = 0, tile B north of it, a street along y = 6 in B (kerbs at
        # 2 and 10), its ribbon 1 m over the ground: the ground beside it, on both sides
        # of the seam, takes the change. Each tile applies it over itself and its margin.
        import tin_tiles
        g, pad = 0.5, 40
        def grid(y0, y1):
            gx = np.arange(-20.0 - pad * g, 20.0 + pad * g + 1e-9, g)
            gy = np.arange(y0 - pad * g, y1 + pad * g + 1e-9, g)
            return np.meshgrid(gx, gy)
        xy = np.c_[np.arange(-60, 60.01, 1.0), np.full(121, 6.0)]
        rib = dict(xy=xy, u=np.tile([1.0, 0.0], (121, 1)), n=np.tile([0.0, 1.0], (121, 1)),
                   z=np.full(121, 201.0), c=np.zeros(121), kl=4.0, kr=4.0)
        seam = {}
        for name, (y0, y1) in (("A", (-20.0, 0.0)), ("B", (0.0, 20.0))):
            PX, PY = grid(y0, y1)
            core = (slice(pad, -pad), slice(pad, -pad))
            own = np.full(PX[core].shape, 200.0)
            ground_p = np.full(PX.shape, 200.0)
            before = tin_tiles.margin_ground(own, ground_p, ground_p.copy(), np.zeros((0, 6)), PX, PY,
                                             np.zeros(PX.shape), set())
            got, _, _ = rr.apply(before, np.zeros((0, 6)), PX, PY, [rib], np.abs(PY - 6) <= 4,
                                 np.zeros(PX.shape, bool), None, None)
            row = got[core][0 if name == "B" else -1]
            seam[name] = row
            # (On the tile alone, as before 10 December: A saw no street and kept its ground.)
            if name == "A":
                alone, _, _ = rr.apply(own, np.zeros((0, 6)), PX[core], PY[core], [rib], np.abs(PY[core] - 6) <= 4,
                                       np.zeros(own.shape, bool), None, None)
                self.assertLess(np.abs(alone[-1] - 200.0).max(), 1e-6)
        self.assertGreater(seam["B"].min(), 200.5, "the ground at the seam, 2 m from the kerb, takes the change")
        self.assertLess(np.abs(seam["A"] - seam["B"]).max(), 0.01, "and both tiles have it alike")

    def test_the_surface_model_is_read_on_the_carriageway_cells_alone(self):
        import tin_tiles
        X, Y = np.meshgrid(np.arange(20.0), np.arange(10.0))
        carriage = (Y > 3) & (Y < 7)
        at = tin_tiles.dsm_cells(X, Y, carriage)
        self.assertEqual(at.dtype, bool, "a mask, even with no deck near: ~False is -1")
        self.assertEqual(int(at.sum()), int(carriage.sum()))
        roof = X > 15
        at = tin_tiles.dsm_cells(X, Y, carriage, roof, lambda xs, ys: xs < 5)
        self.assertEqual(at.dtype, bool)
        self.assertTrue(at[0, 18] and not at[5, 2] and at[5, 10], "over the tunnel too, not under the deck")
        self.assertEqual(X[at].shape, (int(at.sum()),))

    def test_the_surface_model_reads_no_points_as_none(self):
        import road_height_sources as rhs
        if not rhs.DSM.exists():
            self.skipTest("no surface model here")
        at = rhs.dsm_sampler(lambda x, y: (x, y))
        self.assertEqual(at(np.zeros(0), np.zeros(0)).shape, (0,), "a street all under a deck reads nothing")

    def test_what_is_over_a_street_stops_at_the_decks_end(self):
        # Pražský okruh by Slivenec: the street beyond a flyover's end lost its surface
        # model to the deck's round-ended outline, 11 m onwards.
        tile = {"drive": [dict(pts=[[0, 0], [60, 0]], bridge=True, level=1, width=12, kerb=[9.6, 6.7]),
                          dict(pts=[[60, 0], [120, 0]], width=12)]}
        over = rr.overhead(lambda k: tile if k == "0_0" else None, 0, 0)
        self.assertTrue(shapely.contains_xy(over, 55.0, 0.0))
        self.assertFalse(shapely.contains_xy(over, 63.0, 0.0), "the street past the end is in the open")
        self.assertTrue(shapely.contains_xy(over, 30.0, 10.0), "a kerb and more to the side")

    def test_an_end_the_surface_model_sees_on_its_deck_is_pinned_there(self):
        # Císařská louka: the LiDAR under the bridge's end has the bank, falling away to
        # the deck's end; the surface model sees the deck at its end, at the map's height.
        def lidar(xs, ys):
            xs = np.asarray(xs, float)
            return 205.0 - np.clip(10 - xs, 0, None) * 0.5

        def dsm(xs, ys):
            xs = np.asarray(xs, float)
            return np.where(xs < 1.0, 205.0, lidar(xs, ys))
        decks = lambda x, y: [205.0] if abs(x) < 0.5 else []  # noqa: E731
        under = lambda xs, ys: np.asarray(xs, float) < 1.0  # noqa: E731 (the deck's outline over the end)
        r = rr.fit_network([street([[0, 0], [60, 0]], ends=(True, False))], lidar, dsm, under_at=under, decks_at=decks)[0]
        self.assertLess(abs(r["z"][0] - 205.0), 0.3, "the end meets the deck")

if __name__ == "__main__":
    unittest.main()
