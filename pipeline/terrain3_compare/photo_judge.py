"""The photo mesh as a judge of a checker change (report only: never an input of a rule):

    python -m terrain3_compare.photo_judge BEFORE AFTER [--regions R1,R2] [--json OUT]

BEFORE and AFTER are two judgements of the same meshes (census-style report folders) by two
checkers. Every cluster AFTER lacks is "removed", every one BEFORE lacks "added" (the diff's
matching: route, kind, checks, 2 m), in the tiles of the test regions only, where the photo mesh
is fetched (`photo_fetch`). At each cluster's worst point the floor h is the solved floor the
report gives there; the mesh's ground m is read round it where the photo mesh sees an open floor:

  - cells within RADIUS of the point; any more than UNDER above the floor are a tree, a roof or
    a vehicle's top and are dropped (as `photo.region` does); if fewer than SEEN of the cells
    are left, the floor is not open to the photo mesh there ("covered": unverifiable);
  - vehicles lower than UNDER: the ground is the LOW-th percentile of the cells left (a car or
    a van covers less than half a disc of RADIUS beside the kerb it stands at);
  - unverifiable too where no mesh node is cached, or the mesh's ground is more than UNDER
    below the floor ("no open floor").

d = h - m. A removed cluster is confirmed if |d| is within its limit (the floor was right: the
old checker's fault was false); an added one if |d| is over it (the floor is off the ground: the
new checker's fault is real). The survey's height there (the checker's rule, `verify_scope`) and
open LiDAR are compared with the mesh at the same points, for the report only.

The gate on the checker (with --mesh, the kept solves): each added cluster is classed by
`verify_scope.added`, and the lines that attribute its height are read against the mesh at their
own vertices within VERTEX of the point (each vertex's mesh ground as above, at the vertex's own
height). A told hidden fault whose attributing lines all lie on the mesh at their own vertices is
a height the checker's rule makes up, not one the survey records: the gate wants none. The rest
are told apart: "lines off the mesh and LiDAR" (every attributing line off both at its own
vertices: the survey against the 2023 data, the owner's question), "attribution in doubt" (the
records alone doubt it, `verify_scope`), "mixed".
"""
import argparse
import collections
import json
from pathlib import Path

import numpy as np

from terrain3 import verdict as V

from . import diff as D
from . import verify_scope as VS

RADIUS = 1.0   # m round the point the mesh's ground is read in
UNDER = 2.0    # m: mesh this far above the floor is not the floor (photo.UNDER); nor a floor this far above the mesh
# (A cluster's point reads the ground beside a vehicle by LOW below. The region's open-floor numbers,
# `photo.numbers`, leave out the vehicle band photo.VEHICLE_LOW-VEHICLE_HIGH instead: owner, 25 December.)
SEEN = 0.5     # share of the disc's cells that must be left for the floor to be open to the mesh
LOW = 20       # percentile of the cells left: the ground beside a vehicle lower than UNDER
LIMITS = {"road": 0.35, "walk": 0.6, "rail": 0.35, "tram": 0.3, "platform": 0.4}


def region_units(names):
    """The tile keys of the test regions."""
    from .photo_drawn import tiles
    return {f"{i}_{j}" for r in names for i, j in tiles(r)}


def ground(top, box, xy, h, cell):
    """(mesh ground or None, why not) at a point, from `photo.top`'s grid over `box`."""
    ny, nx = top.shape
    xs = box[0] + (np.arange(nx) + 0.5) * cell
    ys = box[1] + (np.arange(ny) + 0.5) * cell
    X, Y = np.meshgrid(xs, ys)
    disc = np.hypot(X - xy[0], Y - xy[1]) <= RADIUS
    z = top[disc]
    if not np.isfinite(z).any():
        return None, "not seen"
    left = z[np.isfinite(z) & (z - h <= UNDER)]
    if len(left) < SEEN * disc.sum():
        return None, "covered"
    m = float(np.percentile(left, LOW))
    if h - m > UNDER:
        return None, "no open floor"
    return m, None


def worst_points(rep):
    """{(route, kind, checks, x, y): (floor, mode)} of a report's clusters."""
    out = {}
    mode = {f["route"]: f.get("mode") for f in rep.get("features", [])}
    for f in rep.get("features", []):
        for c in f.get("clusters", []):
            if len(c["at"]) >= 3:
                out[(f["route"], f["kind"], tuple(sorted(c["checks"])), c["at"][0], c["at"][1])] = (c["at"][2], mode.get(f["route"]), c["worst"], c.get("detail"))
    return out


def lines_on_mesh(data, scope, ids, xy, crs, reach=VS.VERTEX, lim=0.35):
    """{line: {vertices, seen, "on mesh", "on LiDAR", "median d"}}: each attributing line's own
    vertices within `reach` of the point against the mesh's ground there (report only)."""
    from .photo import CELL, photo
    geo = {l["id"]: l for l in data["lines"]}
    out = {}
    for i in sorted(ids):
        l = geo.get(i)
        if l is None:
            continue
        p = l["pts"][np.isfinite(l["pts"][:, 2])]
        p = p[np.hypot(p[:, 0] - xy[0], p[:, 1] - xy[1]) <= reach]
        ds, dl = [], []
        for v in p:
            box = (v[0] - 2, v[1] - 2, v[0] + 2, v[1] + 2)
            top, _ = photo(box, crs)
            m, _ = ground(top, box, (v[0], v[1]), v[2], CELL)
            if m is not None:
                ds.append(float(v[2] - m))
            L = scope.lidar(v[:2])
            if np.isfinite(L):
                dl.append(float(v[2] - L))
        out[i] = {"vertices": int(len(p)), "seen": len(ds), "on mesh": bool(ds) and all(abs(d) <= lim for d in ds),
                  "off mesh": bool(ds) and all(abs(d) > lim for d in ds), "off LiDAR": bool(dl) and all(abs(d) > lim for d in dl),
                  "median d": None if not ds else round(float(np.median(ds)), 2)}
    return out


def gate_class(rec):
    """The gate's class of an added cluster with its attributing lines read against the mesh."""
    lines = rec.get("lines on mesh") or {}
    seen = [v for v in lines.values() if v["seen"]]
    if rec.get("class") == "attribution in doubt":
        return "attribution in doubt"
    if seen and len(seen) == len(lines) and all(v["on mesh"] for v in seen):
        return "lines on the mesh"
    if seen and len(seen) == len(lines) and all(v["off mesh"] and v["off LiDAR"] for v in seen):
        return "lines off the mesh and LiDAR"
    if not seen:
        return "lines not seen"
    return "mixed"


def judge(before, after, units, verdict, crs, mesh_dir=None):
    """[record] of every removed and added cluster in `units`."""
    from .photo import CELL, photo
    rows = []
    for u in sorted(units):
        if u not in before or u not in after:
            continue
        b, a = before[u], after[u]
        cb, ca = D.clusters(b), D.clusters(a)
        gone, new = [], []
        for k in D.KINDS:
            _, g, n = D.match([c for c in cb if c[1] == k], [c for c in ca if c[1] == k], 2.0)
            gone += g
            new += n
        if not gone and not new:
            continue
        wb, wa = worst_points(b), worst_points(a)
        data, boxes = VS.unit_data("census", u, b, verdict)
        scope = VS.Scope(data)
        classed = {}
        if mesh_dir is not None and new:
            for x in VS.added(u, b, a, lambda: (data, boxes), lambda d, o: VS.mesh_of(u, mesh_dir, d, o)):
                classed[(x["route"], tuple(x["at"]))] = x
        streets = {w["id"]: w["tags"].get("highway") for w in data["ways"]}
        for side, cs, w in (("removed", gone, wb), ("added", new, wa)):
            for c in cs:
                rid, kind, checks, x, y, worst, n = c
                if not np.isfinite(x):
                    continue
                h, mode, _, detail = w.get((rid, kind, checks, x, y), (np.nan, None, None, None))
                vk = VS.route_kind(rid, mode, streets)
                lim = LIMITS.get(vk)
                rec = {"unit": u, "side": side, "route": rid, "kind": kind, "checks": list(checks), "at": [round(x, 2), round(y, 2)], "worst": worst, "n": n,
                       "detail": detail, "floor": None if not np.isfinite(h) else round(float(h), 2), "limit": lim}
                box = (x - 3, y - 3, x + 3, y + 3)
                top, missing = photo(box, crs)
                m, why = (None, "no floor") if not np.isfinite(h) else ground(top, box, (x, y), h, CELL)
                if missing and m is None:
                    why = "not cached"
                rec["mesh"], rec["unverifiable"] = (None if m is None else round(m, 2)), why
                # The survey by the checker's rule and open LiDAR, against the mesh (report only).
                S = None
                line, _ = VS.geometry(rid, data)
                if line is not None and vk in ("road", "walk", "tram"):
                    at = line.project(VS.shapely.Point(x, y))
                    S, _ = VS.blend(scope, vk, rid, line, at)
                L = scope.lidar(np.array([x, y]))
                rec["survey"] = None if S is None else round(S, 2)
                rec["lidar"] = None if not np.isfinite(L) else round(float(L), 2)
                if m is not None:
                    d = float(h) - m
                    rec["d"] = round(d, 2)
                    rec["confirmed"] = bool(abs(d) <= lim) if side == "removed" else bool(abs(d) > lim)
                    rec["survey - mesh"] = None if S is None else round(S - m, 2)
                    rec["lidar - mesh"] = None if not np.isfinite(L) else round(float(L) - m, 2)
                x_ = classed.get((rid, (round(x, 2), round(y, 2))))
                if side == "added" and x_ is not None:
                    rec["class"], rec["ids"] = x_.get("class"), x_.get("ids", [])
                    if rec["class"] in ("told hidden fault", "told fault", "attribution in doubt") and rec["ids"]:
                        rec["lines on mesh"] = lines_on_mesh(data, scope, rec["ids"], (x, y), crs, lim=lim or 0.35)
                    rec["gate"] = gate_class(rec) if "lines on mesh" in rec else None
                rows.append(rec)
    return rows


def summary(rows):
    out = {}
    for side in ("removed", "added"):
        r = [x for x in rows if x["side"] == side]
        seen = [x for x in r if x.get("d") is not None]
        conf = [x for x in seen if x["confirmed"]]
        out[side] = {"clusters": len(r), "seen by the mesh": len(seen), "confirmed": len(conf),
                     "rate": None if not seen else round(len(conf) / len(seen), 3),
                     "unverifiable": dict(collections.Counter(x["unverifiable"] for x in r if x.get("d") is None)),
                     "by kind": {k: [sum(1 for x in seen if x["kind"] == k and x["confirmed"]), sum(1 for x in seen if x["kind"] == k)] for k in sorted({x["kind"] for x in seen})}}
        if side == "added":
            out[side]["classes"] = dict(collections.Counter(x.get("class") for x in r if x.get("class")))
            out[side]["gate classes"] = {c: dict(collections.Counter(x["gate"] for x in r if x.get("class") == c and x.get("gate"))) for c in sorted({x.get("class") for x in r if x.get("gate")})}
            out[side]["gate: told hidden faults with their lines on the mesh"] = sum(1 for x in r if x.get("class") == "told hidden fault" and x.get("gate") == "lines on the mesh")
        for what in ("survey - mesh", "lidar - mesh"):
            v = np.array([x[what] for x in seen if x.get(what) is not None], float)
            out[side][what] = None if not len(v) else {"n": int(len(v)), "median": round(float(np.median(v)), 2), "median |d|": round(float(np.median(np.abs(v))), 2),
                                                        "within its limit": int(sum(abs(x[what]) <= x["limit"] for x in seen if x.get(what) is not None))}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--regions", default="R1,R2")
    ap.add_argument("--json")
    ap.add_argument("--mesh", help="kept solves, DIR/<unit>.pkl: class each added cluster and gate on the mesh")
    a = ap.parse_args()
    from terrain3 import sources as S
    from terrain3.spikes.records import BBOX
    before, after = VS.read(a.before), VS.read(a.after)
    units = region_units(a.regions.split(",")) & (set(before) | set(after))
    rows = judge(before, after, units, str(V.ensure_store()), S.Frame(BBOX).crs, a.mesh)
    out = {"before": a.before, "after": a.after, "regions": a.regions, "units": len(units), "summary": summary(rows), "clusters": rows}
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
