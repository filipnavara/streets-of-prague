from pathlib import Path
P=Path(__file__).resolve().parents[1]; g=P/"tree/pipeline/test_terrain3_walls.py"; s=g.read_text(encoding="utf-8")
a=s.index("    def test_it_does_not_run_on_where"); b=s.index("    def test_spans_are")
s=s[:a]+'''    def test_it_does_not_run_on_where_the_other_side_is_the_high_one(self):
        # (The steps are set: LiDAR beside the line would put a low one between the two.)
        w = scene(east(1.0), [upright()])
        for north, top in ((0.5, 120 + W.RUN), (-0.5, 120)):
            w.step = np.where(w.p[:, 1] < 120, -0.9, -north)
            w._runs(W.START, W.GO)
            self.assertAlmostEqual(w.geometry().bounds[3], top, delta=1)

'''+s[b:]
k="    def test_many_planes_are"; assert s.count(k)==1
s=s.replace(k,'''    def test_lidar_nearer_the_line_than_clear_is_not_read_where_there_is_other(self):
        w = scene(lambda x, y: 200 + np.where(x == 119, 0.4, 0.0), [upright(119.75)])
        np.testing.assert_allclose(w.side, 200, atol=1e-6)

'''+k)
g.write_text(s,encoding="utf-8",newline="\n")
m=P/"tools/mut.py"; t=m.read_text(encoding="utf-8").replace("self.off[m] > 3","self.off[m] > 0.5"); m.write_text(t,encoding="utf-8")
