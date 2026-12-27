from pathlib import Path; from edlib import ed
ed(Path("pipeline/test_terrain3_slivers.py"), ("    def test_off_nothing_changes", '''    def test_a_cells_surfaces_are_those_where_it_was(self):
        """Told that a cell on the grass was one on the street before, it is the street's."""
        at = lambda cs, x, y: next(k for k, g in enumerate(cs) if shapely.contains_xy(g, x, y))

        def moved(cs, *_):
            was = list(cs)
            was[at(cs, 31.0, 81.0)] = cs[at(cs, 31.0, 51.0)]
            return cs, was
        owner = {}
        for name, how in (("as it is", lambda cs, *_: (cs, cs)), ("moved", moved)):
            with mock.patch.object(fill, "welded", how):
                r = B.solve_window(T.avenue(lidar=200.0), T.BOX, T.quiet, weld=True)
            t = np.array(r.mesh.t)
            owner[name] = {o.split("/")[0] for o, g, l in zip(r.mesh.owner, shapely.polygons(t[:, :, :2]), r.mesh.level) if l is not None and shapely.contains_xy(g, 31.0, 81.0)}
        self.assertEqual(owner, {"as it is": {"land"}, "moved": {"road"}})

    def test_a_street_is_read_on_the_side_of_the_middle_it_is_given(self):
        asked = []
        s = types.SimpleNamespace(kind="road", at=lambda xy: np.full(len(xy), 200.0), on_side=lambda xy, middle, *a: asked.append(tuple(middle)) or np.full(len(xy), 200.0))
        w = types.SimpleNamespace(two={id(s): True}, faces=types.SimpleNamespace(height=lambda face, p: np.full(len(p), 209.0)))
        xy = np.array([[0.0, 0], [4, 0], [4, 2], [0, 2]])
        with mock.patch.object(plan, "ahead", lambda w, s, xy, face: np.zeros((2, len(xy)))):
            plan.lie(w, s, xy, 0), plan.lie(w, s, xy, 0, np.array([1.0, 1.5]))
        self.assertEqual(asked, [(2.0, 1.0), (1.0, 1.5)])

    def test_off_nothing_changes'''), ("from terrain3 import build as B, fill\n", "from terrain3 import build as B, fill, plan\n"), ("import collections\nimport unittest\n", "import collections\nimport types\nimport unittest\n"))
