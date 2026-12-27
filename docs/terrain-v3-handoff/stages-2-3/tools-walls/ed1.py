from pathlib import Path
f=Path(__file__).resolve().parents[1]/"tree/pipeline/terrain3/walls.py"; s=f.read_text(encoding="utf-8")
def r(a,b):
    global s
    assert s.count(a)==1,a; s=s.replace(a,b)
r("SPACING = 2.0   # m between stations, at most\n","SPACING = 1.0   # m between stations, at most (at 2 m, where they happened to fall moved 6 % of all wall)\n")
r("PAST = LAND + RUN + SPACING  # m past a tile that walls are decided, for all in LAND to be whole","PAST = LAND + RUN + 2.0  # m past a tile that walls are decided, for all in LAND to be whole (a run, and the stations at its two ends)")
r("from .faces import CLEAR, KINDS, LINES, NEAR, SMEAR, STEP, outline, plane\n","from .faces import CLEAR, KINDS, LINES, NEAR, SMEAR, STEP, outline\n")
r('''        ends = np.searchsorted(a, np.arange(len(at) + 1))
        for j in np.flatnonzero(np.diff(ends) >= FEW):
            i = m[ends[j]:ends[j + 1]]
            clear = i[self.off[i] > CLEAR]
            i = clear if len(clear) >= FEW else i
            z[j] = plane(self.q[i], self.z[i], at[j])
        return z
''','''        # (Those nearer a line than CLEAR only where too few are further.)
        clear = self.off[m] > CLEAR
        ok = clear | (np.bincount(a[clear], minlength=len(at)) < FEW)[a]
        a, m = a[ok], m[ok]
        ok = (np.bincount(a, minlength=len(at)) >= FEW)[a]
        if ok.any():
            who, k = np.unique(a[ok], return_inverse=True)
            z[who] = planes(self.q[m[ok]] - at[a[ok]], self.z[m[ok]], k, len(who))
        return z
''')
r('''class Walls:
    """The walls on''','''def planes(d, z, k, n):
    """`faces.plane` for n places at once: `d` the points from the place each is seen beside, `z`
    their heights, `k` (in order) which place that is. Each sum is over a place's own points, in
    their order, so that none depends on what others are asked for with it."""
    add = lambda v: np.bincount(k, v, n)
    count = add(np.ones(len(k)))
    o = np.lexsort((z, k))
    first = np.r_[0, np.cumsum(count).astype(int)[:-1]]
    half = (count.astype(int) - 1) // 2
    out = (z[o][first + half] + z[o][first + count.astype(int) // 2]) / 2  # (the median)
    c = d - np.column_stack([add(d[:, 0]), add(d[:, 1])])[k] / count[k, None]
    xx, yy, xy = add(c[:, 0] ** 2), add(c[:, 1] ** 2), add(c[:, 0] * c[:, 1])
    fit = np.flatnonzero((count >= 5) & ((xx + yy) / 2 - np.sqrt(((xx - yy) / 2) ** 2 + xy ** 2) > 1.0))  # (spread both ways)
    if not len(fit):
        return out
    A, w = np.column_stack([d, np.ones(len(d))]), np.ones(len(d))
    for _ in range(4):
        M = np.empty((n, 3, 3))
        for i in range(3):
            for j in range(i, 3):
                M[:, i, j] = M[:, j, i] = add(w * A[:, i] * A[:, j])
        b = np.column_stack([add(w * A[:, i] * z) for i in range(3)])
        x = np.zeros((n, 3))
        x[fit] = np.linalg.solve(M[fit], b[fit][:, :, None])[:, :, 0]
        w = 1 / (1 + (((A * x[k]).sum(1) - z) / 0.15) ** 2)
    fit = fit[np.hypot(*x[fit, :2].T) < 0.7]
    out[fit] = x[fit, 2]
    return out


class Walls:
    """The walls on''')
f.write_text(s,encoding="utf-8",newline="\n")
g=f.parents[1]/"test_terrain3_walls.py"; s=g.read_text(encoding="utf-8")
r('''W.places(np.array([4.0]))[2], [1, 3])''','''W.places(np.array([4.0]), spacing=2.0)[2], [1, 3])''')
r('''W.places(np.array([4.0]), shift=0.5)[2]''','''W.places(np.array([4.0]), spacing=2.0, shift=0.5)[2]''')
r("< 40 - W.RUN - W.SPACING}","< 40 - W.RUN - 2}")
r('''    def test_stations_stand''','''    def test_many_planes_are_each_as_faces_fits_it(self):
        r = np.random.default_rng(1)
        k = np.repeat(np.arange(60), r.integers(3, 40, 60))
        d = r.uniform(-5, 5, (len(k), 2)) * np.where(k % 5 == 0, [1, 0.02], [1, 1.0].copy() if False else [1.0, 1.0]) if False else r.uniform(-5, 5, (len(k), 2))
        d[k % 5 == 0, 1] *= 0.02  # (all but on one line: no plane)
        z = 200 + d @ [0.1, -0.2] + np.where(k % 7 == 0, d[:, 0], 0) + r.normal(0, 0.05, len(k)) + (r.random(len(k)) < 0.1) * 2
        at = np.array([10.0, 20.0])
        np.testing.assert_allclose(W.planes(d, z, k, 60), [plane(d[k == n] + at, z[k == n], at) for n in range(60)], atol=1e-6)

    def test_stations_stand''')
s=s.replace('''        d = r.uniform(-5, 5, (len(k), 2)) * np.where(k % 5 == 0, [1, 0.02], [1, 1.0].copy() if False else [1.0, 1.0]) if False else r.uniform(-5, 5, (len(k), 2))\n''','''        d = r.uniform(-5, 5, (len(k), 2))\n''')
r("from terrain3.corridors import Lidar\n","from terrain3.corridors import Lidar\nfrom terrain3.faces import plane\n")
g.write_text(s,encoding="utf-8",newline="\n")
