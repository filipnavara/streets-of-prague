"""plant.py: planted cases on synthetic ground"""
import sys; sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else ".")
import numpy as np, shapely
from terrain3 import walls as W
from terrain3.corridors import Lidar
def L(p, kind="wall"): p = np.array(p, float); return dict(id=str(p[:2]), kind=kind, level=0, pts=np.column_stack([p, np.full(len(p), np.nan)]))
def H(*b): return dict(id=str(b), kind="building", level=0, rings=[shapely.get_coordinates(shapely.box(*b))])
def run(z, lines, box, past=20., areas=(), over=shapely.Polygon(), reads=None, hide=None, **k):
    """records read `reads` past the box (None: just what reach asks)"""
    m = int(np.ceil(W.reach(past))) + 1 if reads is None else reads; x0, y0, x1, y1 = [int(v) for v in (box[0] - m, box[1] - m, box[2] + m, box[3] + m)]
    y, x = np.mgrid[y0:y1 + 1, x0:x1 + 1].astype(float); q = shapely.box(x0, y0, x1, y1)
    return W.Walls(dict(lines=[l for l in lines if shapely.LineString(l["pts"][:, :2]).intersects(q)], areas=[a for a in areas if shapely.Polygon(a["rings"][0]).intersects(q)]), Lidar(dict(x0=x0, y0=y0, z=np.asarray(z(x, y), float) * np.ones_like(x)), hide=hide), box, over, past=past, **k)
def say(n, *v): print(f"{n:58s}", *v, flush=True)
def seg(w): i, a, b = w.spans(); s, t = w.pieces[w.piece[i], :2], w.along[i]; return np.hstack([s + a[:, None] * t, s + b[:, None] * t])
def cut(w, z):
    q = seg(w); return shapely.unary_union(shapely.linestrings(q.reshape(-1, 2, 2))).intersection(shapely.box(*z)) if len(q) else shapely.LineString()
def diff(a, b, z): a, b = cut(a, z), cut(b, z); return round(a.length, 3), round(a.difference(b.buffer(.001)).length + b.difference(a.buffer(.001)).length, 4)
east = lambda h: lambda x, y: 200 + np.where(x > 0, h, 0.)
up = lambda x=0., a=-400, b=400, s=10: L([(x, y) for y in range(a, b + 1, s)])
# 1 a long wall seen partly: two tiles 40 m each, wall 800 m; the start bar passed only in the south, in ONE tile's own ground
z = lambda x, y: 200 + np.where(x > 0, np.where(y < -30, .9, .5), 0.)
A = run(z, [up()], [-20, -40, 20, 0], 72.); B = run(z, [up()], [-20, 0, 20, 40], 72.); say("1 long wall, 0.9 m south of -30 only; band differs", diff(A, B, [-60, -50, 60, 50]), "top", cut(A, [-60, -50, 60, 50]).bounds[3], cut(B, [-60, -50, 60, 50]).bounds[3])
r = np.random.default_rng(5); amp = r.uniform(.2, .9, 90)
zz = lambda x, y: 200 + np.where(x > 0, np.interp(y, np.arange(-450, 450, 10), amp), 0) + .1 * np.sin(x * 1.7 + y * .9)
bad = []
for n in range(60):
    o = r.uniform(-30, 30, 2); a = run(zz, [up(s=7)], [-20 + o[0], -40 + o[1], 20 + o[0], o[1]], 72.); b = run(zz, [up(s=7)], [-20, o[1], 20, 40 + o[1]], 72.); d = diff(a, b, [-60, o[1] - 50, 60, o[1] + 50]); bad.append(d[1])
say("1b 60 random windows on a wavy wall: worst difference", max(bad))
# 2 fade
for s in (.005, .02, .1):
    f = lambda x, y: 200 + np.where(x > 0, np.clip(1 - s * y, 0, 1), 0.); tops = [run(f, [up()], [-20, -20, 20, max(int(1 / s) // 1, 20)], shift=h).geometry().bounds[3] for h in (0, .25, .5)]; say(f"2 fades by {s} a m: 0.35 at", .65 / s, "ends", np.round(tops, 2), "(run limit from 0.7 at", .3 / s, "+20)")
# 3 wall end at a tile's rim: wall stops exactly on y=0, 0.01 past, 0.3 past
for e in (0., .01, .3, .5):
    l = [L([(0, -100), (0, e)])]; f = lambda x, y: 200 + np.where((x > 0) & (y < e), 1., 0.); a = run(f, l, [-20, -40, 20, 0], 72.); b = run(f, l, [-20, 0, 20, 40], 72.); say(f"3 wall ends {e} past the edge", diff(a, b, [-50, -50, 50, 50]), "top", cut(a, [-50, -50, 50, 50]).bounds[3])
# 4 dense curves
for n in (40, 400, 3000):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False); c = np.column_stack([15 * np.cos(t), 15 * np.sin(t)]); c = np.vstack([c, c[:1]]); w = run(lambda x, y: 200 + np.where(np.hypot(x, y) < 15, 1.2, 0.), [L(c)], [-20, -20, 20, 20]); say(f"4 circle of r 15, {n} vertices: wall / length", round(w.geometry().length, 2), round(2 * np.pi * 15, 2), "stations", len(w.p), "undecided", int(np.isnan(w.step).sum()))
for n in (10, 100, 1500):  # run along a dense curve must still be 20 m
    y = np.linspace(-60, 60, n); c = np.column_stack([3 * np.sin(y / 9), y]); f = lambda x, y: 200 + np.where(x > 3 * np.sin(y / 9), np.where(y < 0, .9, .5), 0.); w = run(f, [L(c)], [-20, -40, 20, 40]); hot = w.p[np.abs(w.step) > .7, 1].max(); say(f"4b wavy line, {n} vertices: runs on past the last hot station, m of line", round(shapely.LineString(c).project(shapely.Point(w.geometry().bounds[2] * 0, w.geometry().bounds[3])) - shapely.LineString(c).project(shapely.Point(0, hot)), 2))
# 5 two lines closer than a metre
for g in (.01, .03, .06, .2, .5, .9, 1.5, 2.5):
    w = run(lambda x, y: 200 + np.where(x > g / 2, 1.5, 0.), [up(), up(g, s=13)], [-20, -20, 20, 20]); q = seg(w); q = q[(q[:, 1] > -20) & (q[:, 3] < 20)]; say(f"5 two lines {g} apart, 1.5 m step: wall on low line / high line", round(np.hypot(*(q[q[:, 0] < g / 2, 2:] - q[q[:, 0] < g / 2, :2]).T).sum(), 1), round(np.hypot(*(q[q[:, 0] >= g / 2, 2:] - q[q[:, 0] >= g / 2, :2]).T).sum(), 1), "kinds", [np.bincount(w.kind[w.p[:, 0] == v], minlength=5).tolist() for v in np.unique(w.p[:, 0])])
# 5b same line with other vertices (outline and wall share the course)
w0 = run(zz, [up(s=10)], [-20, -20, 20, 20]); w1 = run(zz, [up(s=10), up(s=7, kind="transport edge") if 0 else L([(0, y) for y in range(-400, 401, 7)], "transport edge")], [-20, -20, 20, 20]); say("5b a course surveyed twice with other vertices", diff(w0, w1, [-30, -30, 30, 30]))
# 6 duplicate, reversed
o = L(up()["pts"][::-1, :2]); say("6 duplicated and reversed", diff(w0, run(zz, [o], [-20, -20, 20, 20]), [-40, -40, 40, 40]), diff(w0, run(zz, [o, up(), up()], [-20, -20, 20, 20]), [-40, -40, 40, 40]))
# 7 unseen strip over a slope
for wide in (2, 4, 8, 11):
    out = []
    for s in (.3, .5, .59, .65, .8):
        w = run(lambda x, y: 200 + s * x, [up(), up(wide)], [-20, -20, 20, 20], areas=[H(0, -390, wide, 390)]); out.append((s, round(cut(w, [-20, -20, 20, 20]).length, 1), round(float(np.nanmedian(np.abs(w.step))), 2)))
    say(f"7 {wide} m strip on an even slope: (slope, wall of 40, step)", out)
# 8 a line under a deck, LiDAR of the deck 6 m up; deck edges 0.5 either way and off-grid
for d in ((-4, 4), (-.4, 8), (0, 30), (.6, 9), (-1.3, 1.3)):
    k = shapely.box(d[0], -390, d[1], 390); f = lambda x, y: 200 + np.where((x > d[0] - .5) & (x < d[1] + .5), 6., 0.); w = run(f, [up()], [-20, -20, 20, 20], over=k, hide=k); w2 = run(f, [up()], [-20, -20, 20, 20], over=k); say(f"8 line at 0, deck {d}, LiDAR has the deck 0.5 m past its outline", "wall", round(cut(w, [-20, -20, 20, 20]).length, 1), "kinds", np.bincount(w.kind, minlength=5).tolist(), "| not hidden: wall", round(cut(w2, [-20, -20, 20, 20]).length, 1))
# 9 the median of the window: a hole's stand-in height comes in under a cover beside a readable node
def hole(hi):
    def f(x, y): v = np.where(y > 30, hi, 200.) + np.where(x > 0, 1., 0.); return np.where((x == 4), np.nan, v)
    return f
k = shapely.box(2.6, -390, 3.4, 390); lo, hh = run(hole(200.), [up()], [-20, -20, 20, 20], over=k, hide=k), run(hole(260.), [up()], [-20, -20, 20, 20], over=k, hide=k, reads=200)
base = run(hole(200.), [up()], [-20, -20, 20, 20], over=k, hide=k, reads=200); say("9 a hole beside a cover; ground past reach moved 60 m:", "steps the same below y=0", np.array_equal(base.step, lo.step, equal_nan=True), [sorted(set(w.q[(w.q[:, 0] > 0) & (w.q[:, 0] < 9), 0])) for w in (lo, base)])
# 10 a T: a wall that ends mid-piece of another; a run does not pass
z10 = lambda x, y: 200 + np.where(x > 0, np.where(y < 0, .9, .5), 0.)
say("10 run past a vertex that another line meets", round(cut(run(z10, [L([(0, -60), (0, 0)]), L([(0, 0), (0, 60)])], [-20, -20, 20, 40]), [-1, 0, 1, 40]).length, 2), "gap of 1 cm between ends", round(cut(run(z10, [L([(0, -60), (0, 0)]), L([(0, .01), (0, 60)])], [-20, -20, 20, 40]), [-1, 0, 1, 40]).length, 2))
