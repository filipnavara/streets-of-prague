"""ab2.py JOBS: the reviewer's own reading of step 2 (a) and (b), from the kept inputs of s2/in and the walls.py of the tree this runs in.
(a) each tuning tile: the walls from records read 100 m and 150 m past the tile, as geometry cut to tile + 72 m; metres in one and not the other.
(b) each tuning edge: the two tiles' walls (records at 100 m), cut to the ground within 50 m of both tiles; metres in one and not the other.
Also: stations by key inside the zone whose step differs at all (bits), or whose kind differs."""
import json, pickle, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, shapely
NEXT = Path(__file__).resolve().parents[2]
T = json.loads((NEXT / "tiles.json").read_text(encoding="utf-8"))
OUT = NEXT / "review-2-3/out/w"
def load(t, m):
    d = pickle.loads((NEXT / "s2/in" / f"{t}.{m}.pkl").read_bytes()); L = d["lidar"]
    assert np.isfinite(L.z).all(); L.stand = np.zeros(L.z.shape, bool); return d
def walls(t, m):
    from terrain3 import walls as W
    d = load(t, m); w = W.Walls(d["data"], d["lidar"], d["box"], d["over"])
    return dict(g=w.geometry(), key=w.keys(), p=w.p, step=w.step, kind=w.kind, L=w.before + w.after, box=d["box"], lack=w.lack, file=W.__file__)
def diff(a, b, zone):
    z = shapely.box(*zone); ga, gb = shapely.intersection(a["g"], z), shapely.intersection(b["g"], z)
    inz = lambda w: (w["p"][:, 0] >= zone[0]) & (w["p"][:, 0] <= zone[2]) & (w["p"][:, 1] >= zone[1]) & (w["p"][:, 1] <= zone[3])
    ia = {k: j for j, k in enumerate(a["key"]) if inz(a)[j]} if len(a["p"]) else {}
    ib = {k: j for j, k in enumerate(b["key"]) if inz(b)[j]} if len(b["p"]) else {}
    both = [k for k in ia if k in ib]; i = np.array([ia[k] for k in both], int); j = np.array([ib[k] for k in both], int)
    sa, sb = a["step"][i], b["step"][j]
    bits = ~((sa == sb) | (np.isnan(sa) & np.isnan(sb)))
    return dict(wall=float(shapely.length(ga)), differs=float(shapely.length(shapely.symmetric_difference(ga, gb, grid_size=0.001))),
                stations=len(both), one=len(ia) + len(ib) - 2 * len(both), step_bits=int(bits.sum()), step_mm=int((np.abs(np.nan_to_num(sa) - np.nan_to_num(sb)) > .001).sum() + (np.isnan(sa) != np.isnan(sb)).sum()),
                kind=int((a["kind"][i] != b["kind"][j]).sum()))
def one(t):
    a, b = walls(t, 100), walls(t, 150); x = a["box"]
    OUT.mkdir(parents=True, exist_ok=True); (OUT / f"{t}.pkl").write_bytes(pickle.dumps(a))
    return t, diff(a, b, [x[0] - 72, x[1] - 72, x[2] + 72, x[3] + 72]), max(a["lack"], b["lack"]), a["file"]
def edge(e):
    a, b = (pickle.loads((OUT / f"{t}.pkl").read_bytes()) for t in e); A, B = a["box"], b["box"]
    return tuple(e), diff(a, b, [max(A[0], B[0]) - 50, max(A[1], B[1]) - 50, min(A[2], B[2]) + 50, min(A[3], B[3]) + 50])
def say(name, R):
    tot = {k: round(sum(r[1][k] for r in R), 2) for k in R[0][1]}; print(name, len(R), tot)
    for r in R:
        if r[1]["differs"] > 1e-6 or r[1]["kind"] or r[1]["step_mm"]: print("   ", r[0], r[1])
if __name__ == "__main__":
    n = int(sys.argv[1]); assert n <= 10
    with ProcessPoolExecutor(n) as ex:
        A = list(ex.map(one, T["tuning"])); B = list(ex.map(edge, T["tuning edges"]))
    print("walls.py:", A[0][3]); print("largest lack of LiDAR:", max(r[2] for r in A))
    say("(a) tiles, 100 against 150 m of records, inside tile + 72 m:", A); say("(b) edges, within 50 m of both tiles:", B)
    print("stations whose step differs in any bit: (a)", sum(r[1]["step_bits"] for r in A), "(b)", sum(r[1]["step_bits"] for r in B))
