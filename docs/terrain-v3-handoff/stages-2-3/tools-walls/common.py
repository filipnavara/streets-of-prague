"""common.py: the tile sets, each tile's inputs (its own read of the records, M m past it) and walls.py from s2/tree under its real name."""
import importlib.util, json, pickle, sys, time
from pathlib import Path
import numpy as np, shapely
P = Path(__file__).resolve().parents[1]
NEXT = P.parent
T = json.loads((NEXT / "tiles.json").read_text(encoding="utf-8"))
TUNING, EDGES = T["tuning"], T["tuning edges"]
PROBE = NEXT / "probe"


def walls():
    if "terrain3.walls" not in sys.modules:
        import terrain3
        s = importlib.util.spec_from_file_location("terrain3.walls", P / "tree/pipeline/terrain3/walls.py")
        m = importlib.util.module_from_spec(s); sys.modules["terrain3.walls"] = m; s.loader.exec_module(m)
    return sys.modules["terrain3.walls"]


def old_sets():
    """ev-faces' 67 tiles, and ev-check's 40"""
    B = NEXT.parent / "build"
    J = json.load(open(B / "ev-faces/tiles.json"))
    return list(dict.fromkeys(J["blocks"] + J["census"])), sorted(f.stem for f in (B / "ev-check/in190").glob("*.pkl"))


def load(t, m):
    f = P / "in" / f"{t}.{m}.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    assert t in TUNING, t
    from terrain3 import build as B, corridors as C, verdict as V
    from terrain3.spikes import records as R
    import run as RUN
    tb = [R.tile_box(*map(int, t.split("_")), RUN.index())]; h = RUN.whole(tb, m)
    box = [int(np.floor(h[0])), int(np.floor(h[1])), int(np.ceil(h[2])), int(np.ceil(h[3]))]
    data = B.restrict(R.read_box(box, chosen=R.picked(RUN.whole(tb, m + 2))), box); V.attach(data, str(V.VERDICT / f"store-{V.store_key()[0]}"), box)
    w = B.Work(data, tb, max(m - 90, 6), None); B.evidence(w)
    dark = shapely.union_all([w.over.buffer(C.SLOT / 2).buffer(-C.SLOT / 2), w.aloft])  # (as plan.py gives it to Faces)
    d = {"box": tb[0], "rec": box, "data": {k: w.data[k] for k in ("lines", "areas")}, "lidar": w.lidar, "over": shapely.union_all([dark, w.roofs])}
    tmp = f.with_suffix(".part"); tmp.write_bytes(pickle.dumps(d, protocol=5)); tmp.replace(f)
    return d
