"""roofs.py A B: plan area under a roof or deck soffit in one run and not in the other, by place (connected areas over 0.5 m2)"""
import sys, collections
import numpy as np, shapely
import walls as W
A, B = sys.argv[1:3]; tot = collections.Counter(); rows = []
for s in ("census", "regions"):
    for f in sorted((W.T3 / A / s / "mesh").glob("*_*.pkl")):
        a, b = W.load(A, s, f.stem), W.load(B, s, f.stem)
        if a is None or b is None: continue
        def cov(m, kind):
            T = np.asarray(m.mesh.t, float); k = np.array([o.startswith(kind + "/") for o in m.mesh.owner]) & (np.array(m.mesh.kind, object) == "soffit"); g = shapely.polygons(T[k][:, :, :2]); return shapely.union_all(g[shapely.area(g) > 1e-7], grid_size=.001) if k.any() else shapely.Polygon()
        for kind in ("roof", "deck"):
            u, v = cov(a, kind), cov(b, kind); tot[kind + " " + A] += u.area; tot[kind + " " + B] += v.area
            for w, d in (("lost", u.difference(v)), ("gained", v.difference(u))):
                for g in shapely.get_parts(d.buffer(-.02).buffer(.02)):
                    if g.area > .5: tot[f"{kind} {w}"] += g.area; tot[f"{kind} {w} places"] += 1; c = g.representative_point(); rows.append((kind, w, s, f.stem, round(c.x, 1), round(c.y, 1), round(g.area, 1)))
print({k: round(v, 1) for k, v in tot.items()}); [print(*r) for r in sorted(rows, key=lambda r: -r[6])[:24]]
