"""A step's line gets each side's height where the scan says it is: a wall's top and foot,
a slope's own height, and none across a car street (step_lines.py)."""
import unittest

import numpy as np

import step_lines as sl

# A terrace 20 m square in a 250 m tile; the line runs along its outline.
BOX = (0.0, 0.0, 250.0, 250.0)
SQUARE = [{"label": 2, "polys": [[[(100, 100), (120, 100), (120, 120), (100, 120)]]]}]


def inside(xs, ys):
    return (xs > 100) & (xs < 120) & (ys > 100) & (ys < 120)


def lines_for(read, driven=None):
    return sl.for_tile(BOX, [], SQUARE, read, driven)


def heights_at(lines, x, y):
    """Each side's height at the line's point nearest (x, y), by label."""
    best = None
    for line in lines:
        for p in line["pts"]:
            d = (p[0] - x) ** 2 + (p[1] - y) ** 2
            if best is None or d < best[0]:
                best = (d, {line["l"]: p[2], line["r"]: p[3]})
    return best[1]


class CarriedInTests(unittest.TestCase):
    def test_wall_keeps_top_and_foot(self):
        # Flat on both sides, the scan blurring the 3 m wall across the line.
        top = sl._carried_in(np.full(len(sl.OUT), 203.0), 201.5)
        foot = sl._carried_in(np.full(len(sl.OUT), 200.0), 201.5)
        self.assertAlmostEqual(top, 203.0, places=2)
        self.assertAlmostEqual(foot, 200.0, places=2)

    def test_bank_rising_away_gets_no_pit(self):
        # Level for a metre from the line, then rising: carried in straight it would land
        # 3 m below the line's own height.
        bank = 263.4 + np.maximum(0, sl.OUT - 1.0) * 2.0
        self.assertAlmostEqual(sl._carried_in(bank, 263.4), 263.4, places=2)

    def test_battered_face_keeps_its_foot(self):
        # A face rising 4 m per metre right from the line: the line has its foot.
        face = 216.0 + sl.OUT * 4.0
        self.assertAlmostEqual(sl._carried_in(face, 216.0), 216.0, places=1)

    def test_nothing_read_takes_the_line(self):
        self.assertEqual(sl._carried_in(np.full(len(sl.OUT), np.nan), 214.6), 214.6)


class SmoothedTests(unittest.TestCase):
    def test_not_across_a_cliff(self):
        # Round a corner the low side goes from a hill to a cutting's floor, 5 m down.
        s = np.arange(0.0, 40.0, 2.0)
        h = np.where(s < 20, 210.4, 205.4)
        np.testing.assert_allclose(sl._smoothed(s, h), h)

    def test_one_reading_off_is_no_cliff(self):
        s = np.arange(0.0, 40.0, 2.0)
        h = np.full(len(s), 210.0)
        h[10] = 214.0
        self.assertEqual(sl._parts(s, h)[-1], 0)
        self.assertLess(sl._smoothed(s, h)[10], 212.0)

    def test_a_steep_slope_is_no_cliff(self):
        s = np.arange(0.0, 40.0, 2.0)
        self.assertEqual(sl._parts(s, 200 + s * 1.2)[-1], 0)


class ForTileTests(unittest.TestCase):
    def test_terrace_wall(self):
        read = lambda xs, ys, label: np.where(inside(xs, ys), 203.0, 200.0)  # noqa: E731
        got = heights_at(lines_for(read), 110, 100)
        self.assertAlmostEqual(got[2], 203.0, places=1)
        self.assertAlmostEqual(got[0], 200.0, places=1)

    def test_hardly_a_step_is_level(self):
        read = lambda xs, ys, label: np.where(inside(xs, ys), 200.2, 200.0)  # noqa: E731
        got = heights_at(lines_for(read), 110, 100)
        self.assertEqual(got[2], got[0])

    def test_car_street_across_the_line_keeps_the_lattice(self):
        read = lambda xs, ys, label: np.where(inside(xs, ys), 203.0, 200.0)  # noqa: E731
        street = lambda xs, ys: (xs > 106) & (xs < 114)  # noqa: E731  a street crossing the south side
        got = heights_at(lines_for(read, street), 110, 100)
        self.assertIsNone(got[2])
        self.assertIsNone(got[0])
        # Along the west side, which no street crosses, the wall stays.
        west = heights_at(lines_for(read, street), 100, 110)
        self.assertAlmostEqual(west[2], 203.0, places=1)

    def test_a_cut_end_runs_level(self):
        # The square's south side is where a top strip was cut, not a wall: no step
        # there (Podolí, a wall across a path); the west side keeps its wall.
        from shapely.geometry import LineString
        read = lambda xs, ys, label: np.where(inside(xs, ys), 203.0, 200.0)  # noqa: E731
        lines = sl.for_tile(BOX, [], SQUARE, read, None, LineString([(102, 100), (118, 100)]))
        got = heights_at(lines, 110, 100)
        self.assertAlmostEqual(got[2], got[0])
        self.assertAlmostEqual(got[2], 201.5, places=1)
        west = heights_at(lines, 100, 110)
        self.assertAlmostEqual(west[2] - west[0], 3.0, places=1)



class SidedTests(unittest.TestCase):
    def test_the_lattice_reader_takes_only_corners_on_the_reading_s_side(self):
        # One plain-ground tile: a street at 20 m west of x = 8, the low side at 10 m east
        # of it. A wall's line at x = 9.9 passes close by the street's last points; its
        # foot, read on the east side, is the low ground's, not a share of the street's.
        N, step = 4, 4.0
        arr = np.where(np.arange(N + 1)[None, :] * step <= 8, 20.0, 10.0).repeat(N + 1, axis=0)
        read = sl.lattice_reader({(0, 0): arr}, {}, N, N * step, step, 0.0, 0.0)
        xs, ys = np.array([9.9]), np.array([6.0])
        assert abs(read(xs, ys, 0)[0] - 15.25) < 0.01
        assert read(xs, ys, 0, away=(xs, ys, np.array([1.0]), np.array([0.0])))[0] == 10.0
        assert read(xs, ys, 0, away=(xs, ys, np.array([-1.0]), np.array([0.0])))[0] == 20.0

    def test_the_lattice_reader_knows_a_terrace_by_its_number_in_the_next_tile(self):
        # Two tiles side by side. A wall's top strip is terrace 7 (label 3 in the west
        # tile, 2 in the east one); the east tile's label 3 is another wall's foot.
        # Read from the west tile past the edge, label 3 is the top, not that foot.
        N, step = 4, 4.0
        west, east = np.full((N + 1, N + 1), 30.0), np.full((N + 1, N + 1), 30.0)
        east[:, 2:] = 5.0
        lw, le = np.full((N + 1, N + 1), 3, np.uint8), np.full((N + 1, N + 1), 2, np.uint8)
        le[:, 2:] = 3
        ids = {(0, 0): {3: 7}, (1, 0): {2: 7, 3: 9}}
        read = sl.lattice_reader({(0, 0): west, (1, 0): east}, {(0, 0): lw, (1, 0): le}, N, N * step, step, 0.0, 0.0, ids)
        read.home = (0, 0)
        xs, ys = np.array([20.0, 26.0]), np.array([6.0, 6.0])
        assert np.allclose(read(xs, ys, 3), 30.0)

    def test_a_street_under_a_bridge_s_deck_crosses_no_line(self):
        # The carriageway is drawn up to where its bridge begins; under the deck it's the
        # bridge's, and a wall there keeps its heights.
        from shapely.geometry import LineString, box
        driven = sl.crossing([(LineString([(0, 0), (10, 0)]), 3.0)], [box(8, -5, 20, 5)])
        assert driven(np.array([5.0, 9.0, 15.0]), np.array([0.0, 0.0, 0.0])).tolist() == [True, False, False]

    def test_the_scan_reader_keeps_the_lattice_for_water_decks_flat_terraces_and_gaps(self):
        # The scan is the ground wherever it has a height, except the water, under a
        # deck and on a flat terrace, which keep the lattice's own side.
        from shapely.geometry import box
        own = lambda xs, ys, label, away=None: np.full(len(xs), 1.0)  # noqa: E731
        scan = lambda xs, ys: np.where(np.asarray(xs) < 50, 5.0, np.nan)  # noqa: E731
        read = sl.scan_reader(own, scan, [box(20, -1, 30, 1)])
        xs, ys = np.array([10.0, 25.0, 60.0]), np.zeros(3)
        assert read(xs, ys, 0).tolist() == [5.0, 1.0, 1.0]
        assert read(xs, ys, sl.WATER).tolist() == [1.0, 1.0, 1.0]
        assert read.lattice is own and read.sided
        # A flat terrace's side reads the lattice: the square's side is 3, the scan 5.
        lattice = lambda xs, ys, label, away=None: np.where(inside(xs, ys), 3.0, 0.0)  # noqa: E731
        flat = [{**SQUARE[0], "h": 3.0}]
        read = sl.scan_reader(lattice, lambda xs, ys: np.full(len(xs), 5.0))
        got = heights_at(sl.for_tile(BOX, [], flat, read), 110, 100)
        assert got[2] == 3.0 and got[0] == 5.0


    def test_the_walk_takes_the_top_past_the_scan_s_slope_over_a_wall(self):
        # The bare-earth scan bridges a wall with a slope: 254 m at the line, rising
        # 1.6 m a metre for 5 m, 262 m beyond (the terrace is the high side, inside
        # the square). Read at 1.5-4 m, the top lands on the slope; walked, it's 262.
        def scan(xs, ys):
            d = np.minimum.reduce([xs - 100, 120 - xs, ys - 100, 120 - ys])  # inside: > 0
            return np.where(d <= 0, 254.0, np.minimum(254.0 + 1.6 * d, 262.0))
        lattice = lambda xs, ys, label, away=None: np.full(len(xs), 258.0 if label == 2 else 254.0)  # noqa: E731
        read = sl.walk_reader(lattice, scan)
        lines = sl.for_tile(BOX, [], SQUARE, read)
        hi = [max(p[2], p[3]) for ln in lines for p in ln["pts"]]
        lo = [min(p[2], p[3]) for ln in lines for p in ln["pts"]]
        # (Near the square's corners the scan's slope is narrower than the walk's
        # metre of flat: those points take less.)
        self.assertAlmostEqual(max(hi), 262.0, delta=0.3)
        self.assertGreater(float(np.median(hi)), 260.0)
        self.assertAlmostEqual(float(np.median(lo)), 254.0, delta=0.3)


if __name__ == "__main__":
    unittest.main()
