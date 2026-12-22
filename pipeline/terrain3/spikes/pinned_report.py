"""The numbers of spike (b), from what `pinned.py` wrote: edges, profiles against the joint
solve, and (with --full runs) the decisions made after the solve."""
import json
import pickle

import numpy as np
import shapely

from .pinned import HERE, jobs, spec, stage, tile_box

T = 0.02   # m: a point this near a profile's axis is on it


def spline(coef, step, s):
    k = np.clip(np.floor(s / step).astype(int), 0, len(coef) - 4)
    t = s / step - k
    return (coef[k] * (1 - t) ** 3 + coef[k + 1] * (3 * t ** 3 - 6 * t * t + 4) + coef[k + 2] * (-3 * t ** 3 + 3 * t * t + 3 * t + 1) + coef[k + 3] * t ** 3) / 6


class P:
    def __init__(self, d):
        self.__dict__.update(d)
        self.geom = shapely.LineString(d["line"])
        self.chain = d["frame"][0] if d["frame"] else None

    def at(self, s):
        return shapely.get_coordinates(shapely.line_interpolate_point(self.geom, s))

    def locate(self, xy):
        p = shapely.points(xy)
        s = shapely.line_locate_point(self.geom, p)
        a, b = self.at(np.maximum(s - 0.25, 0)), self.at(np.minimum(s + 0.25, self.geom.length))
        u = (b - a) / np.maximum(np.hypot(*(b - a).T), 1e-9)[:, None]
        d = np.asarray(xy) - self.at(s)
        return s, u[:, 0] * d[:, 1] - u[:, 1] * d[:, 0], shapely.distance(self.geom, p)

    def z(self, s, t=0.0):
        s = np.asarray(s, float)
        out = spline(self.h, self.step, s + self.shift)
        if len(self.f):
            out = out + spline(self.f, self.cross, s + self.cshift) * np.clip(t, -self.sheet, self.sheet)
        return out


def load(key, full=False):
    path = HERE / f"{key}.{'full' if full else 'transport'}.pkl"
    if not path.exists():
        return None
    rec = pickle.loads(path.read_bytes())
    rec["P"] = [P(p) for p in rec.get("profiles", ())]
    return rec


def match(prof, sol, xy, part):
    """The profiles of another solve that the points lie on, the same chain first."""
    out = []
    for q in sol["P"]:
        if q.chain is None or q.chain != prof.chain or q.geom.distance(shapely.MultiPoint(xy)) > T:
            continue
        out.append(q)
    out.sort(key=lambda q: q.part != part)
    return out


def compare(prof, sol, xy):
    """|dz| at points of `prof` against the matching profile of `sol`, at t = 0 and the
    outer edges of its lane: (max, where, matched)."""
    s, t, _ = prof.locate(xy)
    worst, where, ok = 0.0, None, np.zeros(len(xy), bool)
    for q in match(prof, sol, xy, prof.part):
        sq, tq, dq = q.locate(xy)
        on = (dq < T) & ~ok
        if not on.any():
            continue
        for off in (-prof.half, 0.0, prof.half):
            dz = np.abs(prof.z(s[on], t[on] + off) - q.z(sq[on], tq[on] + off))
            k = int(np.argmax(dz))
            if dz[k] > worst:
                worst, where = float(dz[k]), xy[on][k].tolist()
        ok |= on
    return worst, where, ok


def edges_of(tiles):
    out = []
    for a in tiles:
        for b in tiles:
            if a < b and abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1:
                first, then = sorted((a, b), key=lambda t: stage(*t))
                x0, y0, x1, y1 = tile_box(*first)
                X0, Y0, X1, Y1 = tile_box(*then)
                seg = shapely.LineString([(max(x0, X0), max(y0, Y0)), (min(x1, X1), min(y1, Y1))])
                out.append((first, then, seg))
    return out


def key_of(t):
    return f"{stage(*t)}_{t[0]}_{t[1]}"


def report(full=False):
    out = {"windows": {}, "edges": [], "profiles": [], "unmatched": [], "free vs joint": [], "pinned vs free": []}
    sols = {k: load(k, full) for k in jobs()}
    for k, rec in sols.items():
        if rec is None:
            out["windows"][k] = "missing"
            continue
        out["windows"][k] = {x: rec.get(x) for x in ("status", "cls", "why", "solve s", "read s", "ms", "fit", "window")} | \
                            {"pin": {x: (len(v) if isinstance(v, list) else v) for x, v in (rec.get("pin") or {}).items()},
                             "missing": (rec.get("pin") or {}).get("missing", [])[:20], "bent": (rec.get("pin") or {}).get("bent", [])[:20],
                             "witnesses": rec.get("witnesses")}
    for name, b in spec()["blocks"].items():
        tiles = [tuple(t) for t in b["tiles"]]
        joint = sols.get(f"J_{name}")
        for first, then, seg in edges_of(tiles):
            s1, s2 = sols.get(key_of(first)), sols.get(key_of(then))
            if not s1 or not s2 or s1.get("status") != "solved" or s2.get("status") != "solved":
                continue
            for p in s1["P"]:
                x = p.geom.intersection(seg)
                if x.is_empty:
                    continue
                xy = shapely.get_coordinates(x)
                worst, where, ok = compare(p, s2, xy)
                row = {"block": name, "edge": f"{key_of(first)}|{key_of(then)}", "route": p.id, "mode": p.mode, "dz": round(worst, 5), "at": where}
                if not ok.all():
                    out["unmatched"].append({**row, "points": xy[~ok].round(2).tolist()})
                if ok.any():
                    out["edges"].append(row)
        if not joint or joint.get("status") != "solved":
            continue
        for t in tiles:
            free = sols.get(f"F_{t[0]}_{t[1]}")
            for what, sol, other in (("pinned vs joint", sols.get(key_of(t)), joint), ("free vs joint", free, joint), ("pinned vs free", sols.get(key_of(t)), free)):
                if not sol or sol.get("status") != "solved" or not other or other.get("status") != "solved":
                    continue
                square = shapely.box(*tile_box(*t))
                for p in sol["P"]:
                    s = np.arange(0, p.geom.length, 0.5)
                    xy = p.at(s)
                    xy = xy[shapely.contains_xy(square, *xy.T)]
                    if not len(xy):
                        continue
                    worst, where, ok = compare(p, other, xy)
                    out["profiles" if what == "pinned vs joint" else what].append(
                        {"block": name, "tile": key_of(t), "route": p.id, "mode": p.mode, "metres": round(0.5 * int(ok.sum()), 1),
                         "unmatched m": round(0.5 * int((~ok).sum()), 1), "dz": round(worst, 5), "at": where})
    e = [r["dz"] for r in out["edges"]]
    out["summary"] = {
        "edge crossings": len(e), "edge max dz": max(e, default=None), "edge over 1 mm": [r for r in out["edges"] if r["dz"] > 0.001],
        "edge unmatched": len(out["unmatched"]),
    }
    for mode in ("rail", "tram", "road"):
        for kind in ("A", "B", "C"):
            v = [r for r in out["profiles"] if r["mode"] == mode and r["tile"][0] == kind and r["metres"] > 0]
            if v:
                out["summary"][f"{mode} in {kind} tiles"] = {"routes": len(v), "max dz": max(r["dz"] for r in v), "p50": float(np.median([r["dz"] for r in v])),
                                                             "over target": sum(r["dz"] > (0.002 if mode == "rail" else 0.01) for r in v), "over 5 cm": sum(r["dz"] > 0.05 for r in v)}
    for what in ("free vs joint", "pinned vs free"):
        v = [r for r in out[what] if r["metres"] > 0]
        out["summary"][what] = {"routes": len(v), "max dz": max((r["dz"] for r in v), default=None),
                                "over 1 cm": [(r["tile"], r["mode"], r["dz"], r["at"]) for r in sorted(v, key=lambda r: -r["dz"]) if r["dz"] > 0.01]}
    (HERE / f"report.{'full' if full else 'transport'}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps(out["summary"], indent=1, default=str)[:6000])
    return out


def floors_at(floors, xy):
    """{point: sorted floor heights} from a mesh's floor triangles."""
    t, owner, level = floors
    if not len(t):
        return [[] for _ in xy]
    tri = shapely.polygons(t[:, :, :2])
    a, b = shapely.STRtree(tri).query(shapely.points(xy), predicate="intersects")
    out = [[] for _ in xy]
    for i, k in zip(a, b):
        p, q = t[k, :, :2], t[k, :, 2]
        m = np.array([[p[1, 0] - p[0, 0], p[2, 0] - p[0, 0]], [p[1, 1] - p[0, 1], p[2, 1] - p[0, 1]]])
        try:
            u, v = np.linalg.solve(m, xy[i] - p[0])
        except np.linalg.LinAlgError:
            continue
        out[i].append((float(q[0] + u * (q[1] - q[0]) + v * (q[2] - q[0])), owner[k], level[k]))
    return [sorted(set((round(z, 4), o, l) for z, o, l in f)) for f in out]


def grow(tile, sol, joint):
    """The decisions made after the solve, in one tile, by the tile's own window and by the
    joint window: what differs."""
    D, J = sol["decisions"], joint["decisions"]
    box = tile_box(*tile)
    square = shapely.box(*box)
    out = {}
    reach = square.buffer(14.0)
    near = lambda lines: {i for i, l in enumerate(lines) if shapely.LineString(l).intersects(reach)}
    js = [(s, {tuple(k) for n, k in enumerate(s["member keys"]) if n in near(s["lines"])}) for s in J["surfaces"]]
    diffs = []
    for s in D["surfaces"]:
        mine = {tuple(k) for n, k in enumerate(s["member keys"]) if n in near(s["lines"])}
        if not mine:
            continue
        o, theirs = max(js, key=lambda q: len(q[1] & mine))
        d = {}
        if theirs != mine:
            d["members only here"] = sorted(map(str, mine - theirs))
            d["members only in joint"] = sorted(map(str, theirs - mine))
        for k in ("name", "extra", "two", "kind"):
            if s[k] != o[k]:
                d[k] = (s[k], o[k])
        if d:
            diffs.append({"surface": s["name"], **d})
    out["surfaces"] = diffs
    union = lambda items: shapely.union_all([shapely.from_wkb(w) for _, w in items]).intersection(square) if items else shapely.Polygon()
    for k in ("decks", "ground"):
        a, b = union(D[k]), union(J[k])
        x = shapely.symmetric_difference(a, b)
        parts = sorted((p for p in shapely.get_parts(x) if p.area > 0.5), key=lambda p: -p.area)
        out[k] = {"area here": round(a.area, 1), "area joint": round(b.area, 1), "differ m2": round(x.area, 2),
                  "largest": [(round(p.area, 1), np.round(p.representative_point().coords[0], 1).tolist()) for p in parts[:8]]}
    names = {n for n, w in D["decks"] if shapely.from_wkb(w).intersects(square)}
    out["levels"] = {n: (D["levels"].get(n), J["levels"].get(n)) for n in sorted(names) if D["levels"].get(n) != J["levels"].get(n)}
    inside = lambda pts: [p for p in pts if square.contains(shapely.Point(p[0]))]
    fa, fb = inside(D["flights"]), inside(J["flights"])
    out["flights"] = {"here": len(fa), "joint": len(fb),
                      "only here": [f for f in fa if not any(np.hypot(*np.subtract(f[0], g[0])) < 2 and abs(f[1] - g[1]) < 0.05 for g in fb)],
                      "only joint": [g for g in fb if not any(np.hypot(*np.subtract(f[0], g[0])) < 2 and abs(f[1] - g[1]) < 0.05 for f in fa)]}
    pa = [p for p in D["dropped piers"] if square.contains(shapely.Point(p))]
    pb = [p for p in J["dropped piers"] if square.contains(shapely.Point(p))]
    out["dropped piers"] = {"here": pa, "joint": pb}
    from .pinned import union_record
    ways = {w["id"]: w for w in union_record()["ways"]}
    mine = lambda n: (w := ways.get("OSM/" + n.split("/")[1])) is not None and shapely.LineString(w["pts"][:, :2]).intersects(square)
    pa, pb = ({(n, t, o) for n, t, o in X["platforms"] if mine(n)} for X in (D, J))
    out["platforms"] = {"in tile": len(pa), "here only": sorted(pa - pb, key=str), "joint only": sorted(pb - pa, key=str)}

    def nodes(land):
        out_ = {}
        for _, xy, z in land:
            k = shapely.contains_xy(square, *xy.T)
            out_.update({(int(a), int(b)): float(v) for (a, b), v in zip(xy[k], z[k])})
        return out_
    na, nb = nodes(D["land"]), nodes(J["land"])
    both = sorted(set(na) & set(nb))
    dz = np.array([abs(na[k] - nb[k]) for k in both]) if both else np.zeros(0)
    out["land"] = {"nodes here": len(na), "nodes joint": len(nb), "only here": len(set(na) - set(nb)), "only joint": len(set(nb) - set(na)),
                   "dz p50": float(np.median(dz)) if len(dz) else None, "dz p99": float(np.quantile(dz, 0.99)) if len(dz) else None,
                   "dz max": float(dz.max()) if len(dz) else None, "over 5 cm": int((dz > 0.05).sum()), "over 5 cm away from edges": int(sum(
                       d > 0.05 and min(k[0] - box[0], box[2] - k[0], k[1] - box[1], box[3] - k[1]) > 25 for k, d in zip(both, dz)))}
    # on_side: the same cell, asked of the same surface
    ja = {}
    for c in joint["calls"]:
        ja.setdefault(tuple(np.round(c["centre"], 2)), []).append(c)
    n = differ = level = 0
    worst = []
    for c in sol["calls"]:
        if not square.contains(shapely.Point(c["centre"])):
            continue
        n += 1
        other = [q for q in ja.get(tuple(np.round(c["centre"], 2)), ()) if len(q["xy"]) == len(c["xy"]) and np.allclose(q["xy"], c["xy"], atol=1e-3) and (q["seen"] == c["seen"] or np.isnan(q["seen"]) and np.isnan(c["seen"]) or abs(q["seen"] - c["seen"]) < 1e-6)]
        if not other:
            continue
        dz = min(np.abs(np.subtract(q["z"], c["z"])).max() for q in other)
        if dz > 0.01:
            differ += 1
            worst.append((round(float(dz), 3), np.round(c["centre"], 1).tolist(), c["surface"]))
        if dz > 0.3:
            level += 1
    out["on_side"] = {"calls here": n, "matched": n - 0, "over 1 cm": differ, "over 0.3 m (another level)": level, "worst": sorted(worst, reverse=True)[:15]}
    # the floors themselves, every metre
    x, y = np.meshgrid(np.arange(box[0] + 0.5, box[2] - 0.4, 1.0), np.arange(box[1] + 0.5, box[3] - 0.4, 1.0))
    xy = np.column_stack([x.ravel(), y.ravel()])
    fa, fb = floors_at(D["floors"], xy), floors_at(J["floors"], xy)
    gaps, count, shape = [], 0, 0
    for p, a, b in zip(xy, fa, fb):
        if not a or not b:
            continue
        count += 1
        if len(a) != len(b):
            shape += 1
        za, zb = np.array([v[0] for v in a]), np.array([v[0] for v in b])
        d = np.abs(za[:, None] - zb[None]).min(1).max() if len(zb) else np.inf
        gaps.append((float(d), p.tolist(), a[np.abs(za[:, None] - zb[None]).min(1).argmax()][1]))
    d = np.array([g[0] for g in gaps])
    out["floors"] = {"points": count, "different count of floors": shape, "p50": float(np.median(d)), "p99": float(np.quantile(d, 0.99)), "max": float(d.max()),
                     "over 1 cm": int((d > 0.01).sum()), "over 5 cm": int((d > 0.05).sum()), "over 0.3 m": int((d > 0.3).sum()),
                     "worst": [(round(g[0], 3), np.round(g[1], 1).tolist(), g[2]) for g in sorted(gaps, key=lambda g: -g[0])[:25]]}
    return out


def report_grow():
    out = {}
    for name, b in spec()["blocks"].items():
        joint = load(f"J_{name}", True)
        if not joint or joint.get("status") != "solved":
            out[name] = "joint not solved: " + str(joint and joint.get("why"))
            continue
        for t in [tuple(t) for t in b["tiles"]]:
            sol = load(key_of(t), True)
            if not sol or sol.get("status") != "solved":
                out[f"{name} {key_of(t)}"] = "not solved: " + str(sol and sol.get("why"))
                continue
            out[f"{name} {key_of(t)}"] = grow(t, sol, joint)
    (HERE / "report.grow.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps(out, indent=1, default=str)[:20000])
    return out


if __name__ == "__main__":
    import sys
    if "--grow" in sys.argv:
        report_grow()
    else:
        report("--full" in sys.argv)
