import importlib.util, json, pickle, sys, traceback
from pathlib import Path
import numpy as np, shapely, shapely.ops
import cache as C
from terrain3 import verdict as V
from terrain3.oracle import Mesh
X = Path(__file__).resolve().parents[1]; S = X.parents[1]
NINE = [f"{i}_{j}" for i in (59, 60, 61) for j in (61, 62, 63)]
VERDICT = str(V.VERDICT / f"store-{V.store_key()[0]}")
MESH = {"nine": X.parent / "s1-parity/runs/G/mesh", "regions": S / "build/ev-viaduct/runs/G-parts/regions/mesh/regions", "census": S / "build/ev-viaduct/runs/G-parts/census/mesh/300"}
_u = {}
def units(w):
    if w not in _u: _u[w] = {u[1]: u for u in C.units({"census": "300"}.get(w, "regions"))}
    return _u[w]
def load(name, pkg, path):
    sp = importlib.util.spec_from_file_location(f"{pkg}.{name}", path); m = importlib.util.module_from_spec(sp); sys.modules[f"{pkg}.{name}"] = m; sp.loader.exec_module(m); return m
_v = {}
def variant(t):
    if t not in _v:
        root = Path(t) if "/" in t else X / t
        n = "".join(c if c.isalnum() else "_" for c in t)
        _v[t] = load(f"expect_{n}", "terrain3", root / "pipeline/terrain3/expect.py"), load(f"area_{n}", "terrain3_compare", root / "pipeline/terrain3_compare/area.py")
    return _v[t]
def tile(w, k):
    u = units(w)[k]; kept = pickle.loads((MESH[w] / f"{k}.pkl").read_bytes())
    if "error" in kept: return u, None, None, None
    data, out = C.read(u, VERDICT, None)
    return u, data, out, kept["r"]
def judge(t, u, data, out, r, m=None):
    E, A = variant(t); m = m or Mesh(r.mesh.t, r.mesh.owner)
    j = E.judge(data, out, m, m); found = A.scored([p for p in j["problems"] if p.mesh != "render"], r)
    return json.loads(json.dumps(A.report(data, out, r, j, found, E.unsurveyed(data, out, m, A.service(r))), default=str))
def builder(v, w, k): return json.loads((X.parent / f"s1c/runs/{v}/{w}/reports/{k}.json").read_text(encoding="utf-8"))
