"""common.py: s2/tools/common.py's sets and kept inputs, with the repaired walls.py; what is made goes to repair/out"""
import importlib.util, json, pickle, sys
from pathlib import Path
import numpy as np
P = Path(__file__).resolve().parents[1]; S2 = P.parent; NEXT = S2.parent; PROBE = NEXT / "probe"
T = json.loads((NEXT / "tiles.json").read_text(encoding="utf-8")); TUNING, EDGES = T["tuning"], T["tuning edges"]
def module(name, f):
    if name not in sys.modules:
        import terrain3
        s = importlib.util.spec_from_file_location(name, f); m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m)
    return sys.modules[name]
def walls(): return module("terrain3.walls", P / "d20026251/pipeline/terrain3/walls.py")
def old_walls(): return module("terrain3.walls_before", S2 / "tree/pipeline/terrain3/walls.py")
def new_lidar(): return module("terrain3.corridors_new", P / "d20026251/pipeline/terrain3/corridors.py").Lidar
def old_sets():
    B = NEXT.parent / "build"; J = json.load(open(B / "ev-faces/tiles.json")); return list(dict.fromkeys(J["blocks"] + J["census"])), sorted(f.stem for f in (B / "ev-check/in190").glob("*.pkl"))
def load(t, m):
    """the kept inputs; their LiDAR was made before `stand` was: with no hole in it, none stands in"""
    d = pickle.loads((S2 / "in" / f"{t}.{m}.pkl").read_bytes()); L = d["lidar"]; assert np.isfinite(L.z).all(), (t, m); L.stand = np.zeros(L.z.shape, bool); return d
