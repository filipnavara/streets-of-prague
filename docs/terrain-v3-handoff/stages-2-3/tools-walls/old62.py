"""today's Faces and AF (measured) for tiles the probe has no copy of, 6 m window as in probe/tools/old.py, on ev-faces/code2 (read only)"""
import pickle, shapely
from pathlib import Path
P = Path(__file__).resolve().parents[1]; (P / "out/old").mkdir(exist_ok=True)
from terrain3 import faces as F, faces_local as L
for t in ("62_62", "61_62"):
    d = pickle.loads((P / "in" / f"{t}.100.pkl").read_bytes()); win = shapely.box(*d["box"]).buffer(20).buffer(-14)
    a = F.Faces(d["data"], d["lidar"], win, d["over"]); b = L.Faces(d["data"], d["lidar"], win, d["over"], rule="measured")
    (P / "out/old" / f"{t}.pkl").write_bytes(pickle.dumps(dict(today=a.walls, af=b.walls))); q = P.parent / "probe/out/old" / f"{t}.pkl"
    print(t, a.walls.length, b.walls.length, [g.length for g in pickle.loads(q.read_bytes()).values()] if q.exists() else None)
