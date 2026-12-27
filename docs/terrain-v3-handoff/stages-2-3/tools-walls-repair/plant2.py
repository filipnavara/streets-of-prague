import sys; sys.argv = sys.argv[:1] + ["."]; 
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open(__file__.replace("plant2", "plant")).read())
# a stand-in for LiDAR's holes (the window's median) that comes in under a cover
def g(top): 
    def f(x, y): v = np.where(y > 45, top, 200.) + np.where(x > 0, .9, .0); return np.where((x - 1) + ((y % 4)) >= 4, np.nan, v)
    return f
for kk in (shapely.unary_union([shapely.Polygon([(1.6, y + .6), (3.6, y - 1.4), (3.6, y + 2.4), (1.6, y + 2.4)]) for y in range(-392, 392, 4)]),):
    a = run(g(200.), [up()], [-20, -20, 20, 20], over=kk, hide=kk, reads=60); b = run(g(260.), [up()], [-20, -20, 20, 20], over=kk, hide=kk, reads=200); c = run(g(260.), [up()], [-20, -20, 20, 20], over=kk, hide=kk, reads=60)
    s = lambda w: sorted(map(tuple, w.q[(w.q[:, 0] > 0) & (w.q[:, 0] < 9) & (np.abs(w.q[:, 1]) < 5)].tolist())); say("9 hole+cover: nodes read, reads 60 / 200", len(s(a)), len(s(b)), len(s(c)), "steps", np.unique(np.round(a.step, 2)), np.unique(np.round(b.step, 2)), "wall diff", diff(a, b, [-30, -30, 30, 30]))
# one line on an even slope, both sides seen
for s in (.3, .6, .69, .72, .8, 1.): w = run(lambda x, y: 200 + s * x, [up()], [-20, -20, 20, 20]); say(f"11 one line on an even slope of {s}, all seen", "wall of 40:", round(cut(w, [-20, -20, 20, 20]).length, 1), "step", round(float(np.median(np.abs(w.step))), 2))
# records' order: many crossing lines, random subset order
r = np.random.default_rng(2); ls = [L(r.uniform(-60, 60, 2) + np.cumsum(r.uniform(-6, 6, (12, 2)), 0)) for _ in range(60)]; ar = [H(*(b := r.integers(-60, 60, 2)), *(b + r.integers(3, 12, 2))) for _ in range(12)]; f = lambda x, y: 200 + 1.5 * np.sin(x / 5) * np.cos(y / 7) + .05 * x
w0 = run(f, ls, [-20, -20, 20, 20], areas=ar); dm = 0; bits = True
for n in range(40):
    p = r.permutation(60); q = r.permutation(12); w = run(f, [dict(ls[i], pts=ls[i]["pts"][::-1] if r.random() < .5 else ls[i]["pts"]) for i in p], [-20, -20, 20, 20], areas=[ar[i] for i in q]); dm = max(dm, diff(w0, w, [-40, -40, 40, 40])[1]); bits &= np.array_equal(w0.step, w.step, equal_nan=True) and np.array_equal(w0.own, w.own)
say("12 tangle, 40 orders and directions: wall, worst difference, bits equal", round(cut(w0, [-40, -40, 40, 40]).length, 1), dm, bits)
dm = 0
for n in range(40):
    o = r.uniform(-15, 15, 2); a = run(f, ls, [-20 + o[0], -20 + o[1], 20 + o[0], 20 + o[1]], 40., areas=ar); b = run(f, ls, [-20, -20, 20, 20], 40., areas=ar, reads=130); z = [max(-20, -20 + o[0]) - 18, max(-20, -20 + o[1]) - 18, min(20, 20 + o[0]) + 18, min(20, 20 + o[1]) + 18]; dm = max(dm, diff(a, b, z)[1])
say("12b tangle, 40 windows and read depths: worst difference", dm)
# a wall that fades and comes again; and a weak wall between two strong ones 45 m apart
w = run(lambda x, y: 200 + np.where(x > 0, np.where(np.abs(y) > 22, .9, .5), 0), [up()], [-20, -40, 20, 40], 30.); say("13 0.5 m between strong walls at |y| > 22: gap left", 44 + 0 - round(cut(w, [-1, -22, 1, 22]).length, 2))
