import pickle, sys, numpy as np, shapely
from pathlib import Path
from terrain3.spikes import records as R
x, y = -137.72, 6166.82; b = (-200, 6100, -80, 6230); d = R.read_box(b, chosen=R.picked(b))
for w in d["ways"]:
    if w["id"].endswith("w537653024"):
        for q in np.asarray(w["pts"])[[0, -1]]: print("end", q)
        e = min(np.asarray(w["pts"])[[0, -1]][:, :2], key=lambda q: np.hypot(*(q - [x, y])))
for r in ("G", "W"):
    m = pickle.loads((Path(sys.argv[1]) / r / "census/mesh/68_76.pkl").read_bytes())["r"].mesh; T = np.asarray(m.t, float); g = shapely.polygons(T[:, :, :2]); a = shapely.area(g); d_ = shapely.distance(g, shapely.points(e))
    for i in np.flatnonzero((d_ < .012) & (a > 1e-7)): print(r, m.owner[i], "%.6f m off" % d_[i], T[i, :, 2].round(2))
