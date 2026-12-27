"""Shared: a tile's records and kept solve, and any variant of the checker (variants/expect_V.py with area_V.py) on it."""
import importlib.util, json, pickle, sys, time, types, traceback
from pathlib import Path
import numpy as np, shapely
import cache as C
from terrain3 import verdict as V
from terrain3.oracle import Mesh
X = Path(__file__).resolve().parents[1]
S = X.parents[1]
NINE = [f"{i}_{j}" for i in (59, 60, 61) for j in (61, 62, 63)]
VERDICT = str(V.VERDICT / f"store-{V.store_key()[0]}")
MESH = {"nine": X.parent / "s1-parity/runs/G/mesh", "regions": S / "build/ev-viaduct/runs/G-parts/regions/mesh/regions", "census": S / "build/ev-viaduct/runs/G-parts/census/mesh/300"}
_units = {}
def units(which):
    if which not in _units: _units[which] = {u[1]: u for u in C.units({"census": "300"}.get(which, "regions"))}
    return _units[which]
def load(name, pkg, path):
    spec = importlib.util.spec_from_file_location(f"{pkg}.{name}", path); m = importlib.util.module_from_spec(spec); sys.modules[f"{pkg}.{name}"] = m; spec.loader.exec_module(m); return m
_v = {}
def variant(v):
    if v not in _v:
        _v[v] = load(f"expect_{v}", "terrain3", X / f"variants/expect_{v}.py"), load(f"area_{v}", "terrain3_compare", X / f"variants/area_{v}.py")
    return _v[v]
def tile(which, key, mesh=None):
    """(unit, records, output boxes, kept)"""
    u = units(which)[key]
    kept = pickle.loads((Path(mesh or MESH[which]) / f"{key}.pkl").read_bytes())
    if "error" in kept: return u, None, None, kept
    data, out = C.read(u, VERDICT, None)
    return u, data, out, kept
def judge(v, u, data, out, r, m=None, extra=None):
    """The report of variant v, as cache._judge_one writes it."""
    E, A = variant(v)
    try:
        m = m or Mesh(r.mesh.t, r.mesh.owner)
        j = E.judge(data, out, m, m)
        found = A.scored([p for p in j["problems"] if p.mesh != "render"], r)
        rep = A.report(data, out, r, j, found, E.unsurveyed(data, out, m, A.service(r)))
    except Exception as e:
        rep = {"status": "crashed", "cls": type(e).__name__, "why": str(e)[:400], "where": traceback.format_exc()[-1500:]}
    return json.loads(json.dumps({"unit": u[1], **rep, "stratum": u[2], **{k: w for k, w in (extra or {}).items() if k == "mesh sha"}, "box": list(u[3][0])}, ensure_ascii=False, default=str))
