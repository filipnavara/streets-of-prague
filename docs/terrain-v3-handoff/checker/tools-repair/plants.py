"""plants.py JOBS V1,V2.. [tiles]: local plants. In each tile, up to PER stretches of 24 m for each kind (walk, street, track, tram; open, covered,
flight, underpass), drawn by a seed; the floors of the stretch taken away or moved, all stretches of a tile at once (they lie 45 m apart or more),
and each variant asked. The floor that is moved is found by its owner under ground and by HEAD's own clean ride elsewhere. Kept in X/runs/plants/V-TILE.json."""
import json, sys, time, zlib, collections
from concurrent.futures import ProcessPoolExecutor
import numpy as np, shapely
import kit, plantlib as L
TILES = {**{k: "nine" for k in ("60_62", "59_61", "61_62", "61_63", "60_61")}, **{k: "regions" for k in ("58_64", "59_59", "61_65", "65_65", "55_59", "61_66")}, **{k: "census" for k in ("76_39", "45_65", "60_76", "51_53", "72_54")}}
SHIFTS = [None, .6, -.6, .9, -.9, 1.6, -1.6]
PER, LONG, APART = 4, 24.0, 45.0
FLOOR = ("wall", "kerb", "lining", "soffit")
def places(key, data, out, r, m, rep):
    """[(kind, route, stretch, triangles)]"""
    E = kit.variant("head")[0]; T = np.asarray(r.mesh.t, float).reshape(-1, 3, 3); kinds = np.array([str(k) for k in r.mesh.kind], object); own = L.owners(r)
    floor = ~np.isin(kinds, FLOOR); under = np.array([o.startswith("walk/") for o in own])
    bad = collections.defaultdict(list)
    for p in rep["problems"]: bad[p[0]].append(p[3:5])
    tags = {w["id"]: w["tags"] for w in data["ways"]}; cand = collections.defaultdict(list)
    dark = {i for c in r.found for i in c.sources if c.support is not None and np.mean([str(s) == "covered" for s in c.support]) > .3}
    for rid, mode, line, z, _ in E.evidence(data, shapely.union_all([shapely.box(*b) for b in out])):
        if line.length < 6 or mode == "platform": continue
        for n in range(max(1, int(line.length // 30))):
            a = n * 30.0; g = shapely.ops.substring(line, a, min(a + LONG, line.length))
            if g.length < 5: continue
            p = E.points(g); t = tags.get(rid.split("#")[0], {})
            hs = m.heights_many(p)
            below = [[h for h, k in q if under[k] and floor[k]] for q in hs]
            hid = mode == "walk" and np.mean([bool(b) for b in below]) > .8 and E.floors(t)[0] < 0 or mode == "walk" and t.get("highway") == "steps" and np.mean([bool(b) for b in below]) > .8
            if hid:
                at, last = [], None
                for b in below:
                    h = min(b, key=lambda h: abs(h - last)) if b and last is not None else (min(b) if b else last if last is not None else np.nan); last = h if np.isfinite(h) else last; at.append(h)
                kind = "walk, " + ("flight" if t.get("highway") == "steps" else "underpass")
            else:
                near = np.array(bad[rid], float).reshape(-1, 2)
                if len(near) and min(shapely.distance(g, shapely.points(near))) < 10: continue   # (only where HEAD finds it clean: else its floor is not known)
                pts, probs, _, hidden = E.ride(m, line, z, *(kit.variant("head")[0].VEHICLE[mode][4:6]), mode != "rail")
                q = E.points(line); at = [pts[int(np.hypot(*(q - v).T).argmin()), 2] - kit.variant("head")[0].VEHICLE[mode][4] for v in p]
                cov = rid.split("#")[0] in dark or (t.get("tunnel", "no") != "no" or t.get("covered", "no") != "no")
                kind = {"walk": "walk", "road": "street", "rail": "track", "tram": "tram"}[mode] + (", covered" if cov else ", open")
            at = np.array(at, float)
            if not np.isfinite(at).all(): continue
            cand[kind].append((rid, g, at))
    rng = np.random.default_rng(zlib.crc32(f"27122026 {key}".encode())); got = []
    for kind in sorted(cand, key=lambda k: len(cand[k])):
        c = cand[kind]; n = 0
        for i in rng.permutation(len(c)):
            rid, g, at = c[i]
            if n >= PER: break
            if any(g.distance(o[2]) < APART for o in got): continue
            p = E.points(g); half = 1.0 if kind.startswith("walk") else 2.2
            k = np.unique(np.concatenate([m.near((*(g.bounds[:2] - np.array([half] * 2)), at.min() - 1), (*(g.bounds[2:] + np.array([half] * 2)), at.max() + 1))]))
            k = k[floor[k]]
            if not len(k): continue
            tri = shapely.polygons(T[k][:, :, :2]); k = k[shapely.distance(tri, g) < half]
            if not len(k): continue
            # (of the floor that is ridden: at the ridden height where the triangle is nearest the line)
            c_ = T[k].mean(1); j = np.array([int(np.hypot(*(p - v[:2]).T).argmin()) for v in c_]); lo, hi = T[k][:, :, 2].min(1), T[k][:, :, 2].max(1)
            k = k[(lo - .35 <= at[j]) & (hi + .35 >= at[j]) & (hi - lo < 3)]
            if len(k): got.append((kind, rid, g, k)); n += 1
    return got
def told(rep, zone, route, lines):
    s = {"same": [], "any": []}
    for f in rep["features"]:   # (a walk that is not drawn, where its line goes through the stretch)
        if f["status"] == "absent" and any(zone.intersects(g) for g in lines[f["route"]]):
            v = [f["route"], "+".join(f["clusters"][0]["checks"]), *f["at"][:2], None]; s["any"].append(v)
            if f["route"] == route.split("#")[0].split("~")[0]: s["same"].append(v)
    for q in rep["problems"]:
        if q[3] is None or len(q) < 9: continue
        if zone.intersects(shapely.Point(q[3], q[4])):
            v = [q[0], q[2], q[3], q[4], abs(q[6]) if q[6] is not None else None]; s["any"].append(v)
            if q[0].split("#")[0] == route.split("#")[0]: s["same"].append(v)
    return s
def one(j):
    key, vs = j; f = {v: kit.X / f"runs/plants/{v}-{key}.json" for v in vs}; vs = [v for v in vs if not f[v].exists()]
    if not vs: return key, "kept"
    t0 = time.time(); u, data, out, kept = kit.tile(TILES[key], key); r = kept["r"]; m = kit.Mesh(r.mesh.t, r.mesh.owner)
    lines = collections.defaultdict(list)
    for w in data["ways"]:
        if len(w["pts"]) > 1: lines[w["id"].split("~")[0]].append(shapely.LineString(w["pts"][:, :2]))
    base = {v: kit.judge(v, u, data, out, r, m) for v in {*vs, "head"}}
    P = places(key, data, out, r, m, base["head"]); res = {v: [] for v in vs}
    zones = [g.buffer(6) for _, _, g, _ in P]
    for dz in SHIFTS:
        q = L.moved(r, np.unique(np.concatenate([k for *_, k in P])), dz); mq = kit.Mesh(q.mesh.t, q.mesh.owner)
        for v in vs:
            rep = kit.judge(v, u, data, out, q, mq)
            if "problems" not in rep: res[v].append({"dz": dz, "crash": rep}); continue
            for n, (kind, rid, g, k) in enumerate(P):
                res[v].append({"n": n, "kind": kind, "route": rid, "at": np.round(g.interpolate(.5, True).coords[0], 1).tolist(), "m": round(g.length, 1), "triangles": len(k), "dz": dz, "was": told(base[v], zones[n], rid, lines), "now": told(rep, zones[n], rid, lines)})
    for v in vs: f[v].write_text(json.dumps(res[v]), encoding="utf-8")
    return key, collections.Counter(k for k, *_ in P), round(time.time() - t0)
if __name__ == "__main__":
    (kit.X / "runs/plants").mkdir(parents=True, exist_ok=True); import shapely.ops
    keys = sys.argv[3].split(",") if len(sys.argv) > 3 else list(TILES)
    assert int(sys.argv[1]) <= 10
    with ProcessPoolExecutor(int(sys.argv[1])) as ex:
        for x in ex.map(one, [(k, sys.argv[2].split(",")) for k in keys]): print(*x, flush=True)
