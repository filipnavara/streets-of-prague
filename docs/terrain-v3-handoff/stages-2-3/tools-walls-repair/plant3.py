import sys; sys.argv = sys.argv[:1] + ["."]; 
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open(__file__.replace("plant3", "plant")).read())
def g(top, h):
    return lambda x, y: np.where(x == h, np.nan, np.where(np.abs(y) > 62, top, 200.) + np.where(x > 0, .9, .0))
for h, k in ((4, (2.6, 3.4)), (-4, (-3.4, -2.6)), (-3, (-2.4, -1.6)), (-5, (-4.4, -3.6))):
    kk = shapely.box(k[0], -390, k[1], 390); a = run(g(260., h), [up()], [-20, -20, 20, 20], over=kk, hide=kk); b = run(g(260., h), [up()], [-20, -20, 20, 20], over=kk, hide=kk, reads=150)
    s = lambda w: sorted(set(w.q[(np.abs(w.q[:, 0]) < 9) & (np.abs(w.q[:, 1]) < 5), 0].tolist())); say(f"9 LiDAR hole at x={h}, cover {k}: columns read", s(a), s(b), "wall in common ground, differs", diff(a, b, [-30, -30, 30, 30]), "steps differ", int((np.nan_to_num(a.step, nan=9) != np.nan_to_num(b.step, nan=9)).sum()), "of", len(a.p), "wall m", round(a.geometry().length), round(b.geometry().length))
kk = shapely.unary_union([shapely.box(-2.4, -390, -.6, 390), shapely.box(-4.4, -390, -3.6, 390)]); a = run(g(260., -5), [up()], [-20, -20, 20, 20], over=kk, hide=kk); b = run(g(260., -5), [up()], [-20, -20, 20, 20], over=kk, hide=kk, reads=150)
say("9b hole at -5, covers at -4 and -2..-1: wall, differs by read depth", diff(a, b, [-30, -30, 30, 30]), "steps", np.unique(np.round(a.step, 2)), np.unique(np.round(b.step, 2)), "lack", a.lack, b.lack)
