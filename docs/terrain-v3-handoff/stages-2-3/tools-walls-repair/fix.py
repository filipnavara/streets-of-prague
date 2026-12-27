"""fix.py TREE: the repair of step 2, put into a tree that has walls.diff (CRLF kept)"""
import sys
from pathlib import Path
T = Path(sys.argv[1]) / "pipeline"
def sub(f, pairs):
    s = (T / f).read_bytes().decode().replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (f, s.count(a), a[:60]); s = s.replace(a, b)
    (T / f).write_bytes(s.replace("\n", "\r\n").encode())
sub("terrain3/corridors.py", [
('''        outside it, so neither a height nor a spread read beside it reaches in."""
        self.x0, self.y0, self.z = d["x0"], d["y0"], d["z"]
        z = np.where(np.isfinite(self.z), self.z, np.nanmedian(self.z))
''', '''        outside it, so neither a height nor a spread read beside it reaches in.
        `stand`: the cells whose `filled` is no height LiDAR has anywhere near, but the whole
        window's median: where it has nothing, and hidden cells that took such a one."""
        self.x0, self.y0, self.z = d["x0"], d["y0"], d["z"]
        self.stand = ~np.isfinite(self.z)
        z = np.where(self.stand, np.nanmedian(self.z), self.z)
'''),
('''                z = z[k[0], k[1]]
''', '''                z, self.stand = z[k[0], k[1]], self.stand[k[0], k[1]]
''')])
sub("terrain3/walls.py", [
('''        # (A node beside one LiDAR has nothing at: its spread is with a stand-in, not a height.)
        hole = np.pad(~np.isfinite(z), 1)
''', '''        # (A node beside one LiDAR has nothing at: its spread is with a stand-in, not a height.
        # So is one beside a hidden cell that took such a stand-in, which the window decides.)
        hole = np.pad(~np.isfinite(z) | lidar.stand, 1)
''')])
sub("test_terrain3_walls.py", [
('''def house(x0, y0, x1, y1):
    return {"id": f"house/{x0}/{y0}", "kind": "building", "level": 0, "rings"''', '''def house(x0, y0, x1, y1, kind="building", level=0):
    return {"id": f"house/{x0}/{y0}", "kind": kind, "level": level, "rings"'''),
('''def scene(z, lines, areas=(), over=NONE, box=BOX, past=20.0, x0=0, **k):
    """Walls of a scene; `z`(x, y): the ground."""
''', '''def scene(z, lines, areas=(), over=NONE, box=BOX, past=20.0, x0=0, hide=None, **k):
    """Walls of a scene; `z`(x, y): the ground; `hide`: where LiDAR is hidden."""
'''),
('''np.asarray(z(x + x0, y), float) * np.ones_like(x)})
''', '''np.asarray(z(x + x0, y), float) * np.ones_like(x)}, hide=hide)
'''),
('''class Stations(unittest.TestCase):
''', '''class Pieces(unittest.TestCase):
    """Which lines are cut, and into what."""

    @staticmethod
    def of(lines=(), areas=()):
        return W.pieces({"lines": list(lines), "areas": list(areas)}, [0, 0, N, N]).tolist()

    def test_only_lines_on_the_ground_that_may_part_it_are_judged(self):
        self.assertEqual(self.of([line((10, 10), (10, 20))]), [[10, 10, 10, 20]])
        self.assertEqual(self.of([line((10, 10), (10, 20), level=1), line((30, 10), (30, 20), level=-1), line((50, 10), (50, 20), kind="no such kind")]), [])

    def test_the_outlines_of_areas_on_the_ground_are_judged_too(self):
        kind = sorted(W.KINDS)[0]
        self.assertEqual(self.of(areas=[house(10, 10, 20, 30, kind)]), [[10, 10, 10, 30], [10, 10, 20, 10], [10, 30, 20, 30], [20, 10, 20, 30]])
        self.assertEqual(self.of(areas=[house(10, 10, 20, 30, kind, level=1), house(50, 10, 60, 30, "no such kind")]), [])

    def test_ends_are_to_the_centimetre(self):
        self.assertEqual(self.of([line((10.044, 10.036), (10.044, 20))]), [[10.04, 10.04, 10.04, 20]])

    def test_no_station_stands_past_the_window(self):
        w = scene(east(1.0), [line((120, 43), (120, 97), (120, 203))])
        self.assertTrue(((w.p >= 80) & (w.p <= 160)).all() and len(w.p) >= 79)


class Stations(unittest.TestCase):
'''),
('''        np.testing.assert_allclose(W.places(np.array([4.0]), spacing=2.0)[2], [1, 3])
''', '''        np.testing.assert_allclose(W.places(np.array([4.0]))[2], [0.5, 1.5, 2.5, 3.5])  # (one a metre)
        np.testing.assert_allclose(W.places(np.array([4.0]), spacing=2.0)[2], [1, 3])
'''),
('''    def test_ground_past_another_line_is_not_read(self):
''', '''    def test_a_side_is_read_four_metres_each_way_along(self):
        # (All south of y = 118 is under a deck: the last station to see the nodes there is 3.5 m off.)
        w = scene(east(1.0), [upright()], over=shapely.box(0, 0, N, 117.5))
        self.assertEqual(w.p[np.isfinite(w.side).all(1), 1].min(), 114.5)

    def test_fewer_than_three_nodes_do_not_make_a_side_seen(self):
        for n, seen in ((2, False), (3, True)):
            deck = shapely.box(120.5, 0, N, N) - shapely.box(122.5, 119.5, 122.5 + n, 120.5)
            w = scene(east(1.0), [upright()], over=deck)
            self.assertEqual(bool(np.isfinite(w.side[np.abs(w.p[:, 1] - 120) < 1, 1]).all()), seen, n)

    def test_lidar_that_mixes_two_levels_or_lies_on_a_line_is_not_read(self):
        w = scene(lambda x, y: 200 + np.where(x > 123, 10.0, 0.0), [upright()])
        self.assertEqual(set(w.q[(w.q[:, 0] > 118) & (w.q[:, 0] < 127), 0]), {119, 121, 122, 125, 126})

    def test_ground_past_another_line_is_not_read(self):
'''),
('''    def test_it_does_not_run_on_where_the_other_side_is_the_high_one(self):
''', '''    def test_it_does_not_run_on_into_a_line_that_ends_near_by(self):
        # (The two ends are 0.4 m apart; the north line is never over START.)
        z = lambda x, y: 200 + np.where(x > 120.2, np.where(y < 115, 0.9, 0.5), 0.0)
        w = scene(z, [line((120, 60), (120, 120)), line((120.4, 120), (120.4, 180))])
        self.assertAlmostEqual(w.geometry().bounds[3], 120, delta=0.01)
        self.assertGreater(scene(z, [line((120, 60), (120, 120)), line((120, 120), (120.4, 180))]).geometry().bounds[3], 125)

    def test_it_ends_half_way_to_a_station_that_tells_nothing(self):
        w = scene(east(1.0), [upright()])
        w.step = np.where(w.p[:, 1] < 120, w.step, np.nan)  # (stations at 119.5 and 120.5)
        w._runs(W.START, W.GO)
        self.assertAlmostEqual(w.geometry().bounds[3], 120, delta=0.01)

    def test_it_does_not_run_on_where_the_other_side_is_the_high_one(self):
'''),
('''    def test_wider_than_across_nothing_is_told(self):
''', '''    def test_with_no_line_beyond_it_ends_a_metre_before_the_ground_seen(self):
        w = scene(east(5.0), [upright()], over=shapely.box(120.5, 0, 126.6, N))  # (first node: 127)
        np.testing.assert_allclose(w.width[:, 1], 5.5)
        self.assertGreater(w.geometry().length, 79)

    def test_unseen_on_both_sides_the_two_strips_count_together(self):
        for each, seen in ((5, True), (8, False)):
            w = scene(east(20.0), [upright()], over=shapely.box(120 - each, 0, 120 + each, N))
            self.assertEqual((bool(np.isfinite(w.step).all()), w.geometry().length > 79), (seen, seen), each)
            self.assertTrue(np.isfinite(w.far).all())

    def test_wider_than_across_nothing_is_told(self):
'''),
('''    def test_lidar_under_cover_is_never_read(self):
''', '''    def test_a_side_is_under_cover_where_most_of_it_is(self):
        for wide, kind in ((2.2, W.BLIND), (3.2, W.EDGE)):
            w = scene(lambda x, y: np.where(x > 120, np.nan, 200.0), [upright()], over=shapely.box(120, 0, 120 + wide, N))
            self.assertTrue((w.kind == kind).all(), wide)

    def test_a_building_covers_whatever_its_level(self):
        for level in (-1, 0, 1):
            w = scene(east(1.0), [upright()], [house(122.5, 0, 125.5, N, level=level)])
            self.assertFalse(((w.q[:, 0] > 122.5) & (w.q[:, 0] < 125.5)).any(), level)

    def test_lidar_under_cover_is_never_read(self):
'''),
('''    def test_walls_past_a_tile_are_whole_where_its_land_is_fitted_and_reach_is_told(self):
''', '''    def test_a_strip_at_the_windows_rim_is_read_whole(self):
        # (Uneven ground past a deck 10 m wide: all of what is read there counts.)
        z = lambda x, y: 200 + 4 * np.sin(x * 1.3) * (x > 170) * 0.1 + 0.1 * (x - 159) * (x > 170)
        a, b = (scene(z, [upright(159.0)], over=shapely.box(159.5, 0, 170.5, N), past=past) for past in (20.0, 40.0))
        b = told(b)
        self.assertTrue(len(a.p) and np.isfinite(a.step).all())
        self.assertEqual({k: v[3] for k, v in told(a).items()}, {k: b[k][3] for k in a.keys()})

    def test_a_hole_in_lidar_beside_a_cover_does_not_let_the_window_in(self):
        # (Nothing at x = 115; the hidden cells at 116 take what stands in for it: the median of
        # all the window, which the ground far off decides. The node at 117 is the only one
        # left west of the line but for that at 114 and further.)
        deck = shapely.box(115.6, 0, 116.4, N) | shapely.box(117.6, 0, 119.4, N)
        far = lambda x, y, top: np.where((np.abs(x - 120) > 75) | (np.abs(y - 120) > 75), top, 0.0)
        w = [scene(lambda x, y: np.where(x == 115, np.nan, east(0.9)(x, y) + far(x, y, top)), [upright()], over=deck, hide=deck) for top in (0.0, 60.0)]
        self.assertEqual(w[0].q.tolist(), w[1].q.tolist())
        self.assertEqual(told(w[0]), told(w[1]))
        self.assertFalse((w[0].q[:, 0] == 117).any())

    def test_lidar_tells_which_cells_stand_in_for_nothing(self):
        z = np.full((5, 9), 200.0)
        z[:, 2] = np.nan
        self.assertEqual(np.flatnonzero(Lidar({"x0": 0, "y0": 0, "z": z}).stand[2]).tolist(), [2])
        # (3 is hidden and takes 2's; 7 is hidden and takes a height; a hidden hole, too.)
        z[:, 7] = np.nan
        hide = shapely.box(2.5, -1, 3.4, 9) | shapely.box(6.5, -1, 7.5, 9)
        self.assertEqual(np.flatnonzero(Lidar({"x0": 0, "y0": 0, "z": z}, hide=hide).stand[2]).tolist(), [2, 3])

    def test_walls_past_a_tile_are_whole_where_its_land_is_fitted_and_reach_is_told(self):
''')])
