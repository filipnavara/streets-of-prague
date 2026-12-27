"""outline.py JOBS: how much of the covers' own outline (decks, roofs, survey buildings) runs where no surveyed line of the net is within 1 m, so that no station can call it the edge of a cover. 107 tiles, and three of the station's alone."""
import sys, numpy as np, shapely, common as K
from concurrent.futures import ProcessPoolExecutor
rim = lambda g: shapely.union_all([p.boundary for p in shapely.get_parts(g) if p.geom_type == "Polygon"])
def one(t):
    W = K.walls(); D = K.load(t, 100); w = W.Walls(D["data"], D["lidar"], D["box"], D["over"], past=2.); b = shapely.box(*D["box"]); g = rim(w.cover).intersection(b); far = g.difference(shapely.union_all(w.net.geometries[w.net.query(b)]).buffer(1.0)); return t, g.length, far.length, far.intersection(rim(D["over"]).buffer(.05)).length
if __name__ == "__main__":
    a, b = K.old_sets()
    with ProcessPoolExecutor(int(sys.argv[1])) as ex: R = list(ex.map(one, a + b))
    print("outline m; of it with no surveyed line within 1 m; of that a deck's or roof's:", np.array([r[1:] for r in R]).sum(0).round()); print([(r[0], *np.round(r[1:])) for r in R if r[0] in ("60_62", "60_61", "61_62")])
