"""Spike (a) of docs/terrain-v3-city.md, "decision reach": how far from a 250 m tile its
decisions reach. Each centre tile is solved with today's `solve_window` in windows with
margins of 150, 300, 450 and 600 m, output = the tile, and what was decided inside the
tile is compared between margins.

    python -m terrain3.spikes.reach seed                  # fixtures/terrain3_spikes.json["reach"]
    python -m terrain3.spikes.reach run [--jobs 8] [--only 60_62,...] [--margins 600,450]
    python -m terrain3.spikes.reach diff                  # table and differences, from the runs

Decisions are keyed by place, never by a window's own ids: points every 0.5 m along each
OSM way or survey axis inside the tile (its id with restrict's "~n" dropped, the part of it
in the tile, the point's number), and walls and levels by where they are.
Outputs: .cache/terrain3/spikes/reach/{tile}_{margin}.pkl, out.jsonl and diff.json.
"""
import argparse
import collections
import json
import os
import pickle
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import shapely
from scipy.spatial import cKDTree

from .. import sources as S
from . import records as R

FIXTURE = S.HERE.parent / "fixtures" / "terrain3_spikes.json"
OUT = S.OUT / "spikes" / "reach"
MARGINS = (150, 300, 450, 600)
STEP = 0.5        # m between the points a route's decisions are read at
LATTICE = 2.0     # m between the points levels and floors are read at
NEAR = 0.3        # m: two wall points this close are one wall
KINDS = ("chain (local)", "chain (members)", "support", "support (±1 m)", "group", "walls", "wall side", "wall or kerb", "patch walls",
         "owner kind", "levels", "names", "flights", "transport dz", "floor dz")

# The centres: tiles of the map's grid. Chosen from the plan's regions and V1's tile JSONs
# (rails, structures, flights, buildings): V1 chooses places here, never heights.
CENTRES = {
    "hard": {
        "60_62": "R1 Wilsonova: the street on a deck over the station's throat, rail tunnels, the 2.54 m seam of the seam finding",
        "61_62": "R1 platforms: its west edge is the cut x = -2063.84 of the seam finding; 26 rail axes, platforms",
        "59_54": "R3 Nuselský most mid-span: a deck 40 m over the valley with the metro in its girder, streets and tram below",
        "51_65": "R4 Malá Strana, Thunovská: terraces, walls, stairs, trams on Nerudova/Letenská side (V1 showed a crumpled sheet)",
        "59_76": "R11 Bubenečský tunnel ramp: Blanka portal, 2 tunnels and a bridge in V1",
        "73_43": "R12 5. května over Ryšavého: a flyover whose upper lanes leave before the deck, a tunnel under it",
        "50_57": "R5 Kartouzská ramp: a tunnel portal and 18 tram axes (added: 59_76 refused at every margin)",
        "45_65": "R14 Brusnice: Blanka west, tunnel faces crossing streets, 3 tunnels (added: 50_57 refused at every margin)",
        "59_53": "R3 Vyšehrad: two tunnels under the ramparts, Nuselský most south end (added: as 45_65)",
    },
    "deck end": {
        "59_56": "R3 Nuselský most north end (Z16, 13 flights, tram, tunnel): the deck meets the street",
        "54_55": "R2 Výtoň rail bridge's east end, trams along the embankment (21 tram axes, 2 bridges)",
        "61_74": "R11 Holešovice: rail and tram bridges' north ends at Bubny (15 rail, 4 tram axes)",
        "61_67": "R6 Hlávkův most onto Štvanice: tram on a deck, a tunnel under the island's end",
        "52_43": "R13 Barrandovský most and the tram ramp: deck ends, water (added: 61_67 refused from 300 m on)",
    },
    "dense street": {
        "56_64": "Old Town south: 104 buildings, setts squares, passages",
        "56_65": "Old Town: 101 buildings, the densest street grid",
        "57_64": "New Town north: 87 buildings, square",
        "63_60": "Vinohrady: 75 buildings, trams, 6 flights",
    },
    "suburban": {
        "37_35": "suburban stratum of spike (c): 10 buildings, fields",
        "20_53": "suburban stratum of spike (c): 13 buildings, gardens, west of the city",
        "28_43": "suburban stratum of spike (c): 16 buildings, a small bridge",
    },
    "river": {
        "56_67": "R15 Staroměstská náplavka: the quay wall along the tile edge (the known one-tile wall seam), tram",
        "54_58": "R2 Rašínovo nábřeží and the Palackého pit: quay, 48 tram axes, a bridge end",
        "53_60": "R2 Dětský ostrov: an island, water both sides, no buildings",
        "55_66": "R15 Old Town embankment at Mánesův most: quay, bridge end, tram, 9 flights (added: 54_58 refused at every margin)",
        "52_61": "R2 Malá Strana bank opposite Dětský ostrov: water, quay (river stratum of spike (c); added: 55_66 refused at every margin)",
        "54_56": "R2 Rašínovo nábřeží south of Palackého: quay, trams (added: as 52_61)",
    },
}


def seed():
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    index = json.loads((R.MAP / "index.json").read_text(encoding="utf-8"))
    fixture["reach"] = {"rule": "terrain3/spikes/reach.py: chosen by hand from the plan's regions R1-R15 and V1 tile JSONs (places only)",
                        "built map": index["built"], "margins": list(MARGINS), "centres": CENTRES}
    FIXTURE.write_text(json.dumps(fixture, indent=1, ensure_ascii=False), encoding="utf-8")


def box_of(tile, m):
    return [int(np.floor(tile[0] - m)), int(np.floor(tile[1] - m)), int(np.ceil(tile[2] + m)), int(np.ceil(tile[3] + m))]


def base(i):
    return i.split("~")[0]


def extract(r, raw, tile):
    """What was decided inside the tile, keyed by place."""
    cell = shapely.box(*tile)
    found = r.found
    by_member = collections.defaultdict(list)
    for n, c in enumerate(found):
        for m in c.sources:
            by_member[base(m)].append(n)
    keys, xy, owner = [], [], []
    for mid in sorted(by_member):
        pts = raw.get(mid)
        if pts is None or len(pts) < 2:
            continue
        inside = shapely.LineString(np.asarray(pts)[:, :2]).intersection(cell)
        for part, g in enumerate(q for q in shapely.get_parts(shapely.line_merge(inside) if inside.geom_type == "MultiLineString" else inside) if q.geom_type == "LineString"):
            s = np.arange(0, g.length, STEP)
            p = shapely.get_coordinates(shapely.line_interpolate_point(g, s))
            cand = by_member[mid]
            d = np.array([shapely.distance(found[n].line, shapely.points(p)) for n in cand])
            best = d.argmin(0)
            for k in range(len(p)):
                keys.append((mid, part, k))
                xy.append(p[k])
                owner.append(cand[best[k]] if d[best[k], k] < 1.0 else -1)
    xy = np.array(xy).reshape(-1, 2)
    owner = np.array(owner, int)
    support, z = np.full(len(xy), "", object), np.full(len(xy), np.nan)
    for n in np.unique(owner[owner >= 0]):
        c, k = found[n], owner == n
        s = shapely.line_locate_point(c.line, shapely.points(xy[k]))
        support[k] = c.support[np.clip(np.round(s / max(c.line.length, 1e-9) * (len(c.s) - 1)).astype(int), 0, len(c.s) - 1)]
        z[k] = r.profiles[n].running(s)
    routes = {int(n): {"id": found[n].id, "members": sorted({base(m) for m in found[n].sources}), "part": found[n].id.split("@")[1] if "@" in found[n].id else "",
                       "group": int(r.group[n]), "mode": found[n].mode} for n in np.unique(owner[owner >= 0])}
    # Groups: every corridor of each group seen in the tile, by members.
    in_groups = collections.defaultdict(set)
    for n, c in enumerate(found):
        if c.line.intersects(cell):
            in_groups[int(r.group[n])] |= {base(m) for m in c.sources}
    # Walls in the solved mesh: vertical quads, their foot, and the side that is open (low).
    walls = []
    t = np.asarray(r.mesh.t, float).reshape(-1, 3, 3) if len(r.mesh.t) else np.zeros((0, 3, 3))
    kind = np.array(r.mesh.kind, object)
    # (Kerbs too: a step just over or under 0.35 m is a wall in one window and a kerb in the
    # other when the heights beside it differ by a centimetre. What decides is whether there is a step.)
    for q in np.flatnonzero((kind == "wall") | (kind == "kerb")):
        tri = t[q]
        if np.ptp(tri[:, 2]) < 0.05:
            continue
        foot = np.unique(np.round(tri[:, :2], 3), axis=0)
        if len(foot) != 2:
            continue
        nrm = np.cross(tri[1] - tri[0], tri[2] - tri[0])[:2]
        nrm = nrm / max(np.hypot(*nrm), 1e-9)
        seg = shapely.LineString(foot).intersection(cell)
        if seg.is_empty or seg.length < 1e-3:
            continue
        walls.append((*shapely.get_coordinates(seg)[[0, -1]].ravel(), *nrm, tri[:, 2].min(), tri[:, 2].max(), float(kind[q] == "wall"), r.mesh.owner[q]))
    # Levels and floors on a lattice: every floor over each point, from below.
    floors = np.array([k not in ("wall", "kerb", "lining", "soffit") for k in kind], bool)
    gx, gy = np.meshgrid(np.arange(tile[0] + LATTICE / 2, tile[2], LATTICE), np.arange(tile[1] + LATTICE / 2, tile[3], LATTICE))
    grid = np.column_stack([gx.ravel(), gy.ravel()])
    stack = [[] for _ in grid]
    fi = np.flatnonzero(floors)
    if len(fi):
        tris = t[fi]
        poly = shapely.polygons(tris[:, :, :2])
        ok = shapely.area(poly) > 1e-8
        fi, tris, poly = fi[ok], tris[ok], poly[ok]
        a, b = shapely.STRtree(poly).query(shapely.points(grid), predicate="intersects")
        for g, f in zip(a, b):
            p0, p1, p2 = tris[f]
            m = np.array([[p1[0] - p0[0], p2[0] - p0[0]], [p1[1] - p0[1], p2[1] - p0[1]]])
            try:
                u, v = np.linalg.solve(m, grid[g] - p0[:2])
            except np.linalg.LinAlgError:
                continue
            zz = p0[2] + u * (p1[2] - p0[2]) + v * (p2[2] - p0[2])
            stack[g].append((round(float(zz), 3), r.mesh.level[fi[f]], r.mesh.owner[fi[f]]))
    stack = [sorted({(round(z_, 2), lv, o) for z_, lv, o in s}) for s in stack]
    patch = shapely.get_coordinates(shapely.line_interpolate_point(w, np.arange(0, w.length, 0.25))) if not (w := r.faces.walls.intersection(cell)).is_empty and w.geom_type == "LineString" else \
        np.vstack([shapely.get_coordinates(shapely.line_interpolate_point(q, np.arange(0, q.length, 0.25))) for q in shapely.get_parts(w) if q.geom_type == "LineString"] or [np.zeros((0, 2))])
    flights = [f for f in r.flights if cell.contains(shapely.Point(f[0]))]
    return {"keys": keys, "xy": xy, "owner": owner, "support": support, "z": z, "routes": routes, "groups": {g: sorted(v) for g, v in in_groups.items()},
            "walls": np.array([w[:9] for w in walls], float).reshape(-1, 9), "wall owners": [w[9] for w in walls], "grid": grid, "stack": stack,
            "patch walls": patch, "flights": flights, "levels": dict(r.levels), "crossings": [c for c in r.crossings if cell.contains(shapely.Point(c["at"]))] if r.crossings and "at" in r.crossings[0] else []}


def _broken(a):
    from terrain3 import faces as FC
    return a["level"] == 0 and a["kind"] in FC.KINDS and shapely.make_valid(shapely.Polygon(a["rings"][0], a["rings"][1:])).boundary is None


class _Safe:
    pass


def SafeFaces(data, lidar, window, over):
    """`Faces`, less the surveyed areas it would crash on (their repair is a GeometryCollection,
    which has no boundary): today any one of them anywhere in the window stops the solve.
    Which were dropped, and whether near the tile, goes in the record."""
    from terrain3.faces import Faces
    bad = [a for a in data["areas"] if _broken(a)]
    _Safe.dropped = [(a["id"], a["kind"], bool(shapely.Polygon(a["rings"][0]).intersects(window))) for a in bad]
    if bad:
        data = {**data, "areas": [a for a in data["areas"] if not _broken(a)]}
    return Faces(data, lidar, window, over)


def one(job):
    key, margin, chosen = job
    os.environ.setdefault("PYTHONHASHSEED", "0")
    from terrain3 import build
    from terrain3.build import restrict, solve_window
    from terrain3.corridors import Unresolved
    build.Faces, _Safe.dropped = SafeFaces, []
    from terrain3.fit import Infeasible
    i, j = map(int, key.split("_"))
    tile = R.tile_box(i, j)
    box = box_of(tile, margin)
    rec = {"tile": key, "margin": margin, "box": box}
    t0 = time.perf_counter()
    try:
        # (The check for tracks with no axis is the census's business: a big window round a
        # surveyed tile often reaches where the survey has none. Its numbers are kept.)
        whole = R.read_box(box, check_gaps=False, chosen=chosen)
        rec["read s"] = round(time.perf_counter() - t0, 1)
        rec["tracks without an axis"] = whole["manifest"]["counts"]["track metres in OSM, without an axis"]
        raw = {base(w["id"]): w["pts"] for w in whole["ways"]}
        raw.update({r_["id"]: r_["pts"] for r_ in whole["rails"]})
        data = restrict(whole, box)
        rec["routes in"] = {"ways": len(data["ways"]), "rails": len(data["rails"]), "lines": len(data["lines"]), "areas": len(data["areas"])}
        t1 = time.perf_counter()
        r = solve_window(data, [tile], log=lambda *a: None)
        rec["solve s"], rec["ms"] = round(time.perf_counter() - t1, 1), r.ms
        rec["faces dropped"] = getattr(_Safe, "dropped", [])
    except (Unresolved, Infeasible) as e:
        rec.update(status="refused", cls=type(e).__name__, why=str(e)[:600], s=round(time.perf_counter() - t0, 1), **{"faces dropped": getattr(_Safe, "dropped", [])})
        return rec
    except Exception as e:
        rec.update(status="crash", cls=type(e).__name__, why=str(e)[:600], where=traceback.format_exc()[-2000:], s=round(time.perf_counter() - t0, 1))
        return rec
    try:
        d = extract(r, raw, tile)
        d["rec"] = rec
        (OUT / f"{key}_{margin}.pkl").write_bytes(pickle.dumps(d, protocol=5))
        rec.update(status="ok", points=len(d["keys"]), walls=len(d["walls"]), routes=len(r.found), triangles=len(r.mesh.t))
    except Exception as e:
        rec.update(status="crash in extract", cls=type(e).__name__, why=str(e)[:600], where=traceback.format_exc()[-2000:])
    rec["s"] = round(time.perf_counter() - t0, 1)
    return rec


def _init():
    os.environ["OPENBLAS_NUM_THREADS"] = os.environ["MKL_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
    try:
        import psutil
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    except Exception:
        pass


def run(jobs, only=None, margins=MARGINS):
    OUT.mkdir(parents=True, exist_ok=True)
    tiles = [k for group in CENTRES.values() for k in group if not only or k in only]
    out = OUT / "out.jsonl"
    done = {(x["tile"], x["margin"]) for x in map(json.loads, out.read_text(encoding="utf-8").splitlines())} if out.exists() else set()
    todo = [(k, m) for m in sorted(margins, reverse=True) for k in tiles if (k, m) not in done]
    print(len(todo), "windows to do", flush=True)
    picks = {}
    for k in tiles:
        i, j = map(int, k.split("_"))
        picks[k] = R.picked(box_of(R.tile_box(i, j), max(MARGINS) + 2))
    with ProcessPoolExecutor(jobs, initializer=_init) as ex, out.open("a", encoding="utf-8") as f:
        futs = {ex.submit(one, (k, m, picks[k])): (k, m) for k, m in todo}
        for n, fu in enumerate(as_completed(futs), 1):
            try:
                rec = fu.result()
            except Exception as e:  # (a worker that died)
                k, m = futs[fu]
                rec = {"tile": k, "margin": m, "status": "crash", "cls": type(e).__name__, "why": str(e)[:400]}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            print(n, rec["tile"], rec["margin"], rec["status"], rec.get("cls", ""), rec.get("s", ""), flush=True)


# --- comparing ---------------------------------------------------------------------------

def _load(k, m):
    p = OUT / f"{k}_{m}.pkl"
    return pickle.loads(p.read_bytes()) if p.exists() else None


def _signatures(d):
    """Per route point: (local chain, members, support, group) by place."""
    local, grouped = collections.defaultdict(set), collections.defaultdict(set)
    for key, o in zip(d["keys"], d["owner"]):
        if o >= 0:
            local[o].add(key[0])
            grouped[d["routes"][int(o)]["group"]].add(key[0])
    out = {}
    for n, (key, o) in enumerate(zip(d["keys"], d["owner"])):
        if o < 0:
            out[key] = (None, None, "", None, np.nan, n)
            continue
        rt = d["routes"][int(o)]
        out[key] = ((tuple(sorted(local[o])), rt["part"] != ""), tuple(rt["members"]), d["support"][n], tuple(sorted(grouped[rt["group"]])), d["z"][n], n)
    return out


def _wall_diff(a, b):
    """Of the walls in `a` (vertical faces of 0.35 m or more): metres with no step at all in
    `b` near them (wall against join), metres with the high side flipped, and metres where `b`
    has only a kerb there (a wall by height, not by decision)."""
    def pts(w, walls_only):
        out, nrm, cls = [], [], []
        for x0, y0, x1, y1, nx, ny, zl, zh, isw in w:
            if walls_only and not isw:
                continue
            L = np.hypot(x1 - x0, y1 - y0)
            s = np.arange(0.125, L, 0.25) / max(L, 1e-9)
            out.append(np.column_stack([x0 + s * (x1 - x0), y0 + s * (y1 - y0)]))
            nrm.append(np.tile([nx, ny], (len(s), 1)))
            cls.append(np.full(len(s), isw))
        return (np.vstack(out), np.vstack(nrm), np.concatenate(cls)) if out else (np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0))
    pa, na, _ = pts(a, True)
    pb, nb, cb = pts(b, False)
    if not len(pa):
        return 0.0, 0.0, 0.0, []
    if not len(pb):
        return 0.25 * len(pa), 0.0, 0.0, [pa.mean(0).round(1).tolist()]
    hits = cKDTree(pb).query_ball_point(pa, NEAR)
    missing, flipped, kerb = np.zeros(len(pa), bool), np.zeros(len(pa), bool), np.zeros(len(pa), bool)
    for k, h in enumerate(hits):
        if not h:
            missing[k] = True
            continue
        dots = nb[h] @ na[k]
        flipped[k] = not (dots > 0.5).any() and (dots < -0.5).any()
        kerb[k] = not flipped[k] and not cb[h][dots > 0.5].any()
    where = [p.round(1).tolist() for p in pa[missing | flipped][::40]]
    return 0.25 * missing.sum(), 0.25 * flipped.sum(), 0.25 * kerb.sum(), where


def _line_diff(a, b, near=0.1):
    if not len(a):
        return 0.0, []
    if not len(b):
        return 0.25 * len(a), [a.mean(0).round(1).tolist()]
    d, _ = cKDTree(b).query(a)
    far = d > near
    return 0.25 * far.sum(), [p.round(1).tolist() for p in a[far][::40]]


def compare(a, b):
    """{kind: (count or metres differing, [where], detail)} between two windows' extracts."""
    out = {}
    sa, sb = _signatures(a), _signatures(b)
    common = sorted(set(sa) & set(sb))
    xy = a["xy"]

    def diff(name, f, tol=None):
        bad = [k for k in common if f(sa[k]) != f(sb[k])]
        if tol is not None:
            bad = [k for k in bad if not tol(k)]
        ids = collections.Counter(k[0] for k in bad)
        out[name] = (len(bad) * STEP, [xy[sa[k][5]].round(1).tolist() for k in bad[::max(1, len(bad) // 8)]][:8], dict(ids.most_common(6)))

    diff("chain (local)", lambda v: v[0])
    diff("chain (members)", lambda v: v[1])
    diff("support", lambda v: v[2])
    # (Support is read per metre of a chain's own stations: where a chain starts moves its
    # stations, so a change of support can move by a metre with nothing decided otherwise.)
    seq = collections.defaultdict(dict)
    for k in common:
        seq[k[:2]][k[2]] = k

    def near_change(k):
        around = [seq[k[:2]].get(k[2] + d) for d in (-2, -1, 1, 2)]
        return any(q is not None and (sa[q][2] == sb[k][2] or sb[q][2] == sa[k][2]) for q in around)
    diff("support (±1 m)", lambda v: v[2], near_change)
    diff("group", lambda v: v[3])
    dz = [abs(sa[k][4] - sb[k][4]) for k in common if np.isfinite(sa[k][4]) and np.isfinite(sb[k][4])]
    worst = max(common, key=lambda k: abs(sa[k][4] - sb[k][4]) if np.isfinite(sa[k][4]) and np.isfinite(sb[k][4]) else -1, default=None)
    out["transport dz"] = (round(float(max(dz, default=0.0)), 4), [xy[sa[worst][5]].round(1).tolist()] if worst else [], {worst[0]: 1} if worst else {})
    out["unmatched route points"] = (len(set(sa) ^ set(sb)) * STEP, [], {})
    m1, f1, k1, w1 = _wall_diff(a["walls"], b["walls"])
    m2, f2, k2, w2 = _wall_diff(b["walls"], a["walls"])
    out["walls"] = (m1 + m2, (w1 + w2)[:8], {"only in first": m1, "only in second": m2})
    out["wall or kerb"] = (k1 + k2, [], {"wall in first, kerb in second": k1, "kerb in first, wall in second": k2})
    out["wall side"] = (f1 + f2, (w1 + w2)[:8] if f1 + f2 else [], {})
    p1, q1 = _line_diff(a["patch walls"], b["patch walls"])
    p2, q2 = _line_diff(b["patch walls"], a["patch walls"])
    out["patch walls"] = (p1 + p2, (q1 + q2)[:8], {})
    lv = [g for g in range(len(a["grid"])) if [s[1] for s in a["stack"][g]] != [s[1] for s in b["stack"][g]]]
    nm = [g for g in range(len(a["grid"])) if [s[2] for s in a["stack"][g]] != [s[2] for s in b["stack"][g]]]
    # (Who owns each floor, by kind: land, road, rail, tram, platform, roof ... and its level. A
    # surface's name is from its window; its kind is the ownership decision.)
    ok_ = lambda st: [(o.split("/")[0], l) for _, l, o in st]
    ow = [g for g in range(len(a["grid"])) if ok_(a["stack"][g]) != ok_(b["stack"][g])]
    out["owner kind"] = (len(ow) * LATTICE ** 2, [a["grid"][g].round(1).tolist() for g in ow[::max(1, len(ow) // 8)]][:8], {})
    out["levels"] = (len(lv) * LATTICE ** 2, [a["grid"][g].round(1).tolist() for g in lv[::max(1, len(lv) // 8)]][:8], {})
    out["names"] = (len(nm) * LATTICE ** 2, [a["grid"][g].round(1).tolist() for g in nm[::max(1, len(nm) // 8)]][:8], {})
    fz, at = 0.0, None
    for g in range(len(a["grid"])):
        if len(a["stack"][g]) == len(b["stack"][g]):
            for p, q in zip(a["stack"][g], b["stack"][g]):
                if abs(p[0] - q[0]) > fz:
                    fz, at = abs(p[0] - q[0]), a["grid"][g].round(1).tolist()
    out["floor dz"] = (round(fz, 3), [at] if at else [], {})
    fa = {(round(p[0][0]), round(p[0][1])) for p in a["flights"]}
    fb = {(round(p[0][0]), round(p[0][1])) for p in b["flights"]}
    out["flights"] = (len(fa ^ fb), [list(p) for p in sorted(fa ^ fb)][:8], {})
    return out


# A kind differs when over these: metres of route, of wall, square metres of lattice, metres of height.
LIMIT = {"transport dz": 0.01, "floor dz": 0.05, "walls": 1.0, "wall side": 0.5, "wall or kerb": 1.0, "patch walls": 0.5}


def differs(kind, v):
    return v > LIMIT.get(kind, 0)


def table():
    recs = {}
    out = OUT / "out.jsonl"
    for x in map(json.loads, out.read_text(encoding="utf-8").splitlines()):
        recs[(x["tile"], x["margin"])] = x
    result = {}
    for group, centres in CENTRES.items():
        for k in centres:
            ex = {m: _load(k, m) for m in MARGINS}
            ref = ex[600]
            row = {"group": group, "status": {m: recs.get((k, m), {}).get("status", "missing") for m in MARGINS},
                   "s": {m: recs.get((k, m), {}).get("s") for m in MARGINS}, "why": {m: recs[(k, m)].get("why") for m in MARGINS if (k, m) in recs and recs[(k, m)].get("why")}}
            if ref is None:
                row["settle"] = {kd: "no 600 m result" for kd in KINDS}
                result[k] = row
                continue
            diffs = {m: compare(ex[m], ref) if ex[m] is not None else None for m in MARGINS if m != 600}
            row["diffs"] = {m: ({kd: v for kd, v in d.items()} if d else None) for m, d in diffs.items()}
            settle = {}
            for kd in [*KINDS, "unmatched route points"]:
                s = 600
                for m in (450, 300, 150):
                    d = diffs[m]
                    if d is None or differs(kd, d[kd][0]):
                        break
                    s = m
                settle[kd] = s if s < 600 else "never"
            row["settle"] = settle
            result[k] = row
    (OUT / "diff.json").write_text(json.dumps(result, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)), encoding="utf-8")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["seed", "run", "diff"])
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--only")
    ap.add_argument("--margins", default=",".join(map(str, MARGINS)))
    a = ap.parse_args()
    if a.what == "seed":
        seed()
    elif a.what == "run":
        run(a.jobs, set(a.only.split(",")) if a.only else None, [int(m) for m in a.margins.split(",")])
    else:
        t = table()
        for k, row in t.items():
            print(k, row["group"], row["status"], row["settle"])
