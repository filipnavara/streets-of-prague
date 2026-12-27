from pathlib import Path
f = Path("test_terrain3_slivers.py"); t = f.read_bytes().decode().replace("\r\n", "\n")
i, j = t.index("class OneSurface"), t.index("def doubled():")
t = t[:i] + t[j:]
def s(a, b, n=1):
    global t; assert t.count(a) == n, (t.count(a), a); t = t.replace(a, b)
s('"""No slivers in the plan and no jumps in a piece of land (`solve_window`\'s `weld`): solid.welded,\nground.Land\'s `one`, and that with the switch off nothing changes.\n', '"""No slivers in the plan (`solve_window`\'s `weld`, solid.welded), and that with the switch off\nnothing changes.\n')
s("from terrain3 import build as B\nfrom terrain3.corridors import Lidar\nfrom terrain3.ground import CARRY, MEET, Land\n", "from terrain3 import build as B, fill\n")
s('NONE = (np.empty((0, 2)), np.empty(0))\n', '')
a = t.index("def ground(z):"); b = t.index("class Welded"); t = t[:a] + t[b:]
s("import collections\nimport unittest\n", "import collections\nimport unittest\nfrom unittest import mock\n")
s("    def cut(self, *lines, weld=WELD):\n        return cells([shapely.LineString(l) for l in lines], self.WINDOW, weld)\n", "    def cut(self, *lines, weld=WELD):\n        cs = cells([shapely.LineString(l) for l in lines], self.WINDOW)\n        return welded(cs, weld)[0] if weld else cs\n")
s("            got = welded(list(order))\n", "            got = welded(list(order))[0]\n")
s("welded([track, land, thin])[1]", "welded([track, land, thin])[0][1]"); s("welded([track, land, thin], whose=whose)[0].area", "welded([track, land, thin], whose=whose)[0][0].area")
s("        got = welded([a, s1, s2, b])\n", "        got = welded([a, s1, s2, b])[0]\n")
s("""        self.assertEqual(len(welded([shapely.box(0, 0, 0.01, 5)])), 1)
        self.assertEqual(welded([]), [])
""", """        self.assertEqual(len(welded([shapely.box(0, 0, 0.01, 5)])[0]), 1)
        self.assertEqual(welded([]), ([], []))

    def test_a_strip_under_the_bound_goes_though_wider_than_the_plans_precision(self):
        a, b = shapely.box(0, 0, 2, 5), lambda w: shapely.box(2 + w, 0, 4, 5)
        for w, n in ((0.012, 2), (0.018, 2), (0.021, 3)):
            self.assertEqual(len(welded([a, shapely.box(2, 0, 2 + w, 5), b(w)])[0]), n, w)

    def test_slivers_that_touch_a_cell_only_with_a_corner_between_them_are_not_one_part(self):
        \"\"\"What joined would be two parts stays as it was: a cell is one polygon.\"\"\"
        whole, near, off = shapely.box(0, 0, 2, 2), shapely.box(2, 0, 2.01, 2), shapely.box(5, 5, 5.01, 7)
        with mock.patch.object(shapely, "coverage_union_all", lambda gs: shapely.union_all([*gs, off])):
            self.assertEqual([g.geom_type for g in welded([whole, near])[0]], ["Polygon", "Polygon"])

    def test_beside_each_cell_it_gives_the_cell_without_what_it_took_in(self):
        a, thin, b = shapely.box(0, 0, 2, 5), shapely.box(2, 0, 2.01, 5), shapely.box(2.01, 0, 3, 4)
        now, was = welded([a, thin, b])
        self.assertEqual(len(now), 2)
        self.assertIs(was[0], a)
        self.assertGreater(now[0].area, a.area)
        self.assertIs(was[1], b)
        self.assertIs(now[1], b)
""")
i = t.index("    def test_off_nothing_changes")
t = t[:i] + '''    def test_a_cell_that_takes_in_a_sliver_is_decided_where_it_was(self):
        """52_55: a corner more moved the middle of a street's cell, by which `lie` takes one street
        of two, and the street went 1.1 m down; and its patch is that of its own middle too."""
        data, seen = doubled(), {}
        for y in (44.01, 55.99):
            data["areas"].append({"kind": "green", "level": 0, "rings": [np.array([[0, y], [100, y], [100, 50], [0, 50], [0, y]], float)]})
        lie = fill.lie
        for weld in (False, True):
            def told(w, s, xy, face, middle=None):
                seen.setdefault(weld, set()).add((*np.round(xy.mean(0) if middle is None else middle, 6), face))
                return lie(w, s, xy, face, middle)
            with mock.patch.object(fill, "lie", told):
                B.solve_window(data, T.BOX, T.quiet, weld=weld)
        self.assertLess(len(seen[True]), len(seen[False]))
        self.assertLessEqual(seen[True], seen[False])

''' + t[i:]
s("        self.assertFalse(plain.land.one)\n        self.assertTrue(on.land.one)\n", "")
f.write_bytes(t.replace("\n", "\r\n").encode())
