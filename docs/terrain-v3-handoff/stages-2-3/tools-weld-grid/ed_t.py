from pathlib import Path; from edlib import ed; P = Path("pipeline/terrain3")
ed(P / "fill.py", ('if v["tags"].get("highway") in C.WALKED and len(v["pts"]) > 1]))\n    w.face_tree', 'if v["tags"].get("highway") in C.WALKED and len(v["pts"]) > 1]), grid=w.grid)\n    w.face_tree'),
 ("made = made_of = cells(w.lines, out)", "made = made_of = cells(w.lines, out, w.grid)"))
ed(P / "ground.py", ("class Land:\n    def __init__(", "class Land:\n    grid = np.zeros(2)  # (a solve kept from before it had one)\n\n    def __init__("), ("sheer=None, benches=None):\n        \"\"\"`regions`", "sheer=None, benches=None, grid=(0.0, 0.0)):\n        \"\"\"`regions`"),
 ('steep within REACH of it is not read, and the land there is no face."""\n', 'steep within REACH of it is not read, and the land there is no face. `grid`: a point that\n        the metre grid the land is fitted on goes through: its nodes are (i, j) + `grid`."""\n        self.grid = np.asarray(grid, float)\n'),
 ("        f = np.floor(xy).astype(int)\n        t = xy - f\n", "        m = xy - self.grid\n        if self.grid.any():\n            m = np.where(np.abs(m - np.round(m)) < 1e-6, np.round(m), m)  # (on a line of the grid, but for rounding)\n        f = np.floor(m).astype(int)\n        t = m - f\n"))
ed(P / "solid.py", ('def cells(lines, window):\n    """The plan cut along lines and a grid: [polygon]."""', 'def cells(lines, window, at=(0.0, 0.0)):\n    """The plan cut along lines and a grid: [polygon]. `at`: a point the grid goes through."""'),
 ("np.arange(np.ceil(x0 / GRID) * GRID, x1, GRID)", "np.arange(np.ceil((x0 - at[0]) / GRID) * GRID + at[0], x1, GRID)"), ("np.arange(np.ceil(y0 / GRID) * GRID, y1, GRID)", "np.arange(np.ceil((y0 - at[1]) / GRID) * GRID + at[1], y1, GRID)"))
f = Path("pipeline/test_terrain3_grid.py")
ed(f, ('''        for one in (False, True):
            land = Land([shapely.box(20, 20, 60, 60)], Lidar(sampled(HILL, AT)), [], shapely.Polygon(), NONE, one=one, grid=AT)
            p = land.pieces[0]
            self.assertTrue(on(p["xy"][:, 0], AT[0], 1).all() and on(p["xy"][:, 1], AT[1], 1).all())
            if one:  # (else the last nodes before the rim are read by the nearest four)
                np.testing.assert_allclose(land.at(0, p["xy"]), p["z"], atol=1e-6)
            x = np.random.default_rng(1).uniform(22, 58, (300, 2))
            np.testing.assert_allclose(land.at(0, x), HILL(*x.T), atol=0.05)
''', '''        land = Land([shapely.box(20, 20, 60, 60)], Lidar(sampled(HILL, AT)), [], shapely.Polygon(), NONE, grid=AT)
        p = land.pieces[0]
        self.assertTrue(on(p["xy"][:, 0], AT[0], 1).all() and on(p["xy"][:, 1], AT[1], 1).all())
        inner = (np.abs(p["xy"] - 40) < 18).all(1)  # (the last nodes before the rim are read by the nearest four)
        np.testing.assert_allclose(land.at(0, p["xy"][inner]), p["z"][inner], atol=1e-6)
        x = np.random.default_rng(1).uniform(22, 58, (300, 2))
        np.testing.assert_allclose(land.at(0, x), HILL(*x.T), atol=0.05)

    def test_every_node_inside_a_piece_is_there_wherever_its_corner_lies(self):
        """The first column and the first row of nodes: x and y have each their own phase."""
        for x0, y0 in ((20.2, 20.7), (20.7, 20.2), (20.1, 20.1), (20.9, 20.9)):
            at = (0.05, 0.95)
            p = Land([shapely.box(x0, y0, x0 + 9, y0 + 9)], Lidar(sampled(HILL, at)), [], shapely.Polygon(), NONE, grid=at).pieces[0]
            self.assertEqual(len(p["xy"]), 81, (x0, y0))

    def test_a_point_on_a_line_of_the_grid_is_on_it_though_rounding_says_less(self):
        """A node of the last row is read by itself: a hair before it would ask for one past it."""
        land = Land([shapely.box(20, 20, 60, 60)], Lidar(sampled(HILL, AT)), [], shapely.Polygon(), NONE, grid=AT)
        p = land.pieces[0]
        k = p["index"][30, 30]
        p["z"] = np.zeros(len(p["z"]))
        for i, j in ((29, 30), (30, 29), (29, 29)):
            p["z"][p["index"][i, j]] = 1e6
        for d in (-1e-8, 1e-8):
            self.assertLess(abs(land.at(0, p["xy"][k][None] + d)[0]), 1e-3)
'''))
