"""The inner ring's trains: stopping patterns, matching onto the rails, tunnels."""

import unittest

from shapely import LineString

import build_trains as bt


def trip(ref, stops, direction="0", dep=8 * 3600, to="End", days=("weekday",)):
    return {"kind": "train", "ref": ref, "dir": direction, "dep": dep, "to": to, "days": list(days),
            "stops": [[s, m] for s, m in stops]}


class LineTests(unittest.TestCase):
    def test_lines_with_the_same_inner_stations_merge_under_the_busiest(self):
        inner = {"A", "B", "C"}
        trips = [trip("S7", [("X", 0), ("A", 60), ("B", 300), ("C", 600)], to="Radotín") for _ in range(6)]
        trips += [trip("S7", [("C", 0), ("B", 300), ("A", 540), ("X", 600)], direction="1", to="Praha") for _ in range(6)]
        trips += [trip("R16", [("A", 0), ("B", 200), ("C", 500)], to="Plzeň") for _ in range(4)]
        lines = bt.lines_from({"trips": trips}, inner)
        self.assertEqual(len(lines), 1)
        line = lines[0]
        self.assertEqual(line["pattern"], ("A", "B", "C"))
        self.assertEqual(line["refs"], ["S7", "R16"])
        self.assertEqual(line["times"][0], 0)
        self.assertEqual(line["towards"], ["Praha", "Radotín"])
        # 16 trips at 8:00 (or the minutes after), both ways: 8 an hour each way.
        self.assertEqual(sum(bt.per_hour(line["runs"], "weekday")), 8)

    def test_a_rare_stopping_pattern_is_left_out(self):
        inner = {"A", "B", "C"}
        trips = [trip("S1", [("A", 0), ("B", 60), ("C", 120)]) for _ in range(20)]
        trips += [trip("S1", [("A", 0), ("C", 100)])]
        lines = bt.lines_from({"trips": trips}, inner)
        self.assertEqual([ln["pattern"] for ln in lines], [("A", "B", "C")])


class RailTests(unittest.TestCase):
    def setUp(self):
        # Two parallel tracks 50 m apart from (0, 0) to (1000, 0), joined at both ends;
        # the lower one in a tunnel from 300 to 600 m.
        xy, ways = {}, {}
        for k, x in enumerate(range(0, 1001, 100)):
            xy[k] = (x, 0)
            xy[100 + k] = (x, 50)
        xy[200] = (-100, 25)
        xy[201] = (1100, 25)
        lower = [200, *range(0, 11), 201]
        upper = [200, *range(100, 111), 201]
        ways[1] = ({"tunnel": "no"}, lower[:5])
        ways[2] = ({"tunnel": "yes"}, lower[4:8])
        ways[3] = ({"tunnel": "no"}, lower[7:])
        ways[4] = ({"tunnel": "no"}, upper)
        self.rails = bt.Rails(xy, ways)

    def test_follows_the_track_nearest_the_shape(self):
        for y, track in ((0, 0), (50, 100)):
            nodes, _ = self.rails.follow(200, 201, LineString([(-100, y), (1100, y)]))
            self.assertIn(track + 5, nodes)

    def test_tunnel_stretches_along_the_matched_track(self):
        nodes, edges = self.rails.follow(200, 201, LineString([(-100, 0), (1100, 0)]))
        line = LineString([self.rails.xy[n] for n in nodes])
        (a, b), = bt.tunnels_along(line, self.rails, edges)
        # From (-100, 25) to (0, 0) is 103 m; the tunnel is 300 to 600 m further on.
        self.assertAlmostEqual(a, 403.1, delta=1)
        self.assertAlmostEqual(b, 703.1, delta=1)


if __name__ == "__main__":
    unittest.main()
