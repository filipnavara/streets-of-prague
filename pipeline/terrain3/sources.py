"""Raw survey records of a window, in the map's local metres and Bpv heights.

Read straight from the files as published, not from anything V2 derived from them
(di_tracks.moved shifts OSM's tracks, survey_skip.json drops places, the terrain lists
add walls). Every record keeps its source and id. A height that is missing is NaN: the
rail axes write 0 for it.
"""
import argparse
import gzip
import hashlib
import heapq
import json
import re
import sqlite3
import struct
import subprocess
import tempfile
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / ".cache"
OUT = CACHE / "terrain3"
SITES = HERE.parent / "fixtures" / "terrain3_sites.json"
AXES = {"rail": "OsaKolejeZeleznicniTrate", "tram": "OsaKolejeTramvajoveDrahy"}
# The technical map's objects this reads, by its object code.
# (010000019502 is a culvert's course, Průběh propustku: where a culvert runs, not an edge of
# the ground, so never a crest, a cut or a surface's height. Its heights are not yet measured
# as anything: on the 10 tiles of the step-4 culvert check, median 0.24 m over LiDAR, 7 % of
# vertices more than 0.5 m under it and 38 % more than 0.5 m over it, as on a deck or a fill.)
LINES = {"010000030402": "transport edge", "010000016802": "wall", "010000019502": "culvert course",
         "010000030002": "building edge", "010000019902": "railing"}
NO_EDGE = ("culvert course",)  # line kinds that are no edge of any surface
AREAS = {"010000000503": "road", "010000032003": "road", "010000001103": "road", "010000001703": "road",
         "010000000703": "pavement", "010000001303": "pavement", "010000005303": "pavement", "010000000903": "cycleway",
         "010000001503": "median", "010000002403": "tram", "010000031203": "rail", "010000005803": "bridge",
         "010000021503": "green", "010000000103": "building"}
INDOORS = ("indoor", "stairwell")  # OSM's outlines of halls, subways and the stairs in them
LOWEST = 100.0  # m Bpv: Prague is nowhere lower; under it a height is a missing one
# Classes every district's package has (all 57 of the 2026-11-30 issue): a package with none
# of one was read wrong. The rest (tram and rail areas, cycleways, bridges, ...) are missing
# from whole districts, so they are only checked over the city, as the axes are.
EVERY = {"010000016802", "010000019502", "010000019902", "010000030002", "010000030402",
         "010000000103", "010000000503", "010000000703", "010000001103", "010000021503"}
JOIN = 0.6      # m: axes' ends this close are one point (as corridors.JOIN)
REPEAT = 0.2    # m: an axis this near another all along, both ways, is the same axis twice
SLIVER = 0.01   # m²: a piece of an outline smaller than this is a fold in it, not a place


def crs(bbox):
    w, s, e, n = bbox
    return f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m"


class Frame:
    """S-JTSK and WGS84 into the map's metres."""

    def __init__(self, bbox):
        self.crs = crs(bbox)
        self.wgs = Transformer.from_crs(4326, self.crs, always_xy=True)
        self.jtsk = Transformer.from_crs(5514, 4326, always_xy=True)

    def from_jtsk(self, c):
        c = np.asarray(c, float)
        xy = np.column_stack(self.wgs.transform(*self.jtsk.transform(c[:, 0], c[:, 1])))
        return np.column_stack([xy, c[:, 2]]) if c.shape[1] > 2 else xy

    def jtsk_box(self, box, margin=5.0):
        x0, y0, x1, y1 = box
        x, y = np.meshgrid(np.linspace(x0, x1, 5), np.linspace(y0, y1, 5))
        k = self.jtsk.transform(*self.wgs.transform(x.ravel(), y.ravel(), direction="INVERSE"), direction="INVERSE")
        return min(k[0]) - margin, min(k[1]) - margin, max(k[0]) + margin, max(k[1]) + margin


def axes_in(job):
    path, box = job
    out = []
    with zipfile.ZipFile(path) as z:
        text = z.read(next(n for n in z.namelist() if n.endswith(".xml"))).decode()
    for mode, tag in AXES.items():
        a, b = text.find(f"<objtyp:{tag}>"), text.find(f"</objtyp:{tag}>")
        if a < 0:
            continue
        # (Each object type writes its records under a prefix of its own.)
        records = re.split(r"<\w+:ZaznamObjektu\w*>", text[a:b])[1:]  # (ZaznamObjektuRefV since the 2026-11-30 issue)
        if sum(r.count("<gml:posList>") for r in records) != text[a:b].count("<gml:posList>"):
            raise ValueError(f"{path.name}: some {mode} axes are outside every record")
        for record in records:
            def value(name):
                m = re.search(rf"<atr:{name}>([^<]*)<", record)
                return m and m[1]
            for k, pos in enumerate(re.findall(r"<gml:posList>([^<]+)<", record)):
                p = np.array(pos.split(), float).reshape(-1, 3)
                if p[:, 0].max() < box[0] or p[:, 0].min() > box[2] or p[:, 1].max() < box[1] or p[:, 1].min() > box[3]:
                    continue
                p[p[:, 2] < LOWEST, 2] = np.nan
                out.append({"id": f"DI/{value('ID')}/{k}", "mode": mode, "pts": p, "name": value("PopisObjektu"),
                            "accuracy": [value("TridaPresnostiPoloha"), value("TridaPresnostiVyska")]})
    return out


def _geometry(blob):
    size = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(blob[3] >> 1) & 7]
    return shapely.from_wkb(blob[8 + size:])


def code_of(table):
    """A table's object code: the table is named by it, or (since the 2026-11-30 issue)
    "Category#Subcategory#<code>_Name"."""
    m = re.search(r"(?:^|#)(\d{12})(?:_|$)", table)
    return m[1] if m else table


def sort_of(r):
    """What kind of transport edge (a kerb, a lane's edge, ...), as a string: TypDopStPl,
    TypDopravniStavbyNeboPlochy and an integer since the 2026-11-30 issue."""
    for k in ("TypDopStPl", "TypDopravniStavbyNeboPlochy"):
        if k in r.keys():
            return None if r[k] is None else str(r[k])
    return None


def bounds_of(path):
    """The box a survey package covers: from its contents table, or where that leaves them
    out (since the 2026-11-30 issue), from the objects this reads."""
    with tempfile.TemporaryDirectory() as t, zipfile.ZipFile(path) as z:
        db = sqlite3.connect(z.extract(next(n for n in z.namelist() if n.endswith(".gpkg")), t))
        rows = db.execute("select min(min_x), min(min_y), max(max_x), max(max_y) from gpkg_contents where min_x > -1e7 and max_x < -1e5").fetchone()
        if rows[0] is None:
            box = [np.inf, np.inf, -np.inf, -np.inf]
            for (table,) in db.execute("select table_name from gpkg_contents").fetchall():
                if code_of(table) not in LINES and code_of(table) not in AREAS:
                    continue
                blobs = [b for (b,) in db.execute(f'select shape from "{table}" where shape is not null')]
                if blobs:
                    x0, y0, x1, y1 = shapely.total_bounds([_geometry(b) for b in blobs])
                    box = [min(box[0], x0), min(box[1], y0), max(box[2], x1), max(box[3], y1)]
            rows = tuple(box) if np.isfinite(box[0]) else (None,) * 4
        db.close()
    return path.name, rows


def counted(name, counts):
    """Raises if a package yielded no objects, or none of a class every district has among
    the kind it holds (lines or areas). `counts`: {object code: objects}, of the whole package."""
    if not sum(counts.values()):
        raise ValueError(f"{name}: no objects read")
    for kinds in (LINES, AREAS):
        if any(counts.get(t) for t in kinds):
            missing = sorted(t for t in EVERY & set(kinds) if not counts.get(t))
            if missing:
                raise ValueError(f"{name}: no {', '.join(f'{kinds[t]} ({t})' for t in missing)}, which every district has: was it read wrong?")


def city(counts):
    """{class: objects} over the city, raising if a class is missing from all of it.
    `counts`: {package: {object code, or an axis' mode: objects}}, of every package."""
    total = {t: 0 for t in (*LINES, *AREAS, *AXES)}
    for c in counts.values():
        for t, n in c.items():
            total[t] = total.get(t, 0) + n
    missing = sorted(t for t, n in total.items() if not n)
    if missing:
        raise ValueError(f"no {', '.join(LINES.get(t) or AREAS.get(t) or f'{t} axes' for t in missing)} in the whole city ({', '.join(missing)}): was a package read wrong?")
    return total


def objects_in(job):
    path, box = job
    out, counts = [], {}
    with tempfile.TemporaryDirectory() as t, zipfile.ZipFile(path) as z:
        db = sqlite3.connect(z.extract(next(n for n in z.namelist() if n.endswith(".gpkg")), t))
        db.row_factory = sqlite3.Row
        for (name,) in db.execute("select table_name from gpkg_contents").fetchall():
            table = code_of(name)
            if table not in LINES and table not in AREAS:
                continue
            for r in db.execute(f'select * from "{name}" where shape is not null'):
                counts[table] = counts.get(table, 0) + 1
                blob = r["shape"]
                if (blob[3] >> 1) & 7:
                    x0, x1, y0, y1 = struct.unpack("<4d", blob[8:40])
                    if x1 < box[0] or x0 > box[2] or y1 < box[1] or y0 > box[3]:
                        continue
                g = _geometry(blob)
                if g is None or g.is_empty or not g.intersects(shapely.box(*box)):
                    continue
                out.append((table, f"ZPS/{r['ID']}", int(r["UrovenUmisteniObjektuZPS"] or 0), sort_of(r), g))
        db.close()
    counted(path.name, counts)
    return out


def packages(folder, box):
    """The packages that reach into a box (their bounds are kept, by name)."""
    files = sorted(folder.glob("*.zip"))
    index = OUT / "packages.json"
    known = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    new = [p for p in files if p.name not in known]
    if new:
        with ProcessPoolExecutor(6) as ex:
            known |= dict(ex.map(bounds_of, new))
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text(json.dumps(known), encoding="utf-8")
    return [p for p in files if known[p.name][0] is not None and known[p.name][0] <= box[2] and known[p.name][2] >= box[0]
            and known[p.name][1] <= box[3] and known[p.name][3] >= box[1]]


# (By name, not by its full path: on Windows the full path ends in ".EXE", which osmium
# refuses as the name of a command.)
OSMIUM = "osmium"


def osm_ways(pbf, bbox):
    """Roads, paths, rails and bridges of an OSM extract in a WGS84 box, as mapped. From the
    extract's index where one is built (`osm_index`: the same ways, without osmium; it refuses
    to be read if the extract or this code changed since), else from osmium."""
    from . import osm_index  # (it imports this module)
    ix = osm_index.find(pbf)
    return osm_index.ways(ix, bbox) if ix is not None else _osmium_ways(pbf, bbox)


def _osmium_ways(pbf, bbox):
    """`osm_ways` by osmium: the extract cut to the box (each way with a node in it, whole), read."""
    with tempfile.TemporaryDirectory() as t:
        part = Path(t) / "part.osm.pbf"
        subprocess.run([OSMIUM, "extract", "-s", "complete_ways", "-b", ",".join(map(str, bbox)), str(pbf), "-o", str(part)], check=True, capture_output=True)
        text = subprocess.run([OSMIUM, "cat", str(part), "-f", "opl"], check=True, capture_output=True, encoding="utf-8").stdout
    nodes, ways = {}, []
    for kind, i, a, b in _opl(text.splitlines()):
        if kind == "n":
            nodes[i] = (a, b)
        else:
            ways.append((i, a, b))
    return [{"id": i, "tags": t, "nodes": n, "pts": np.array([nodes[k] for k in n if k in nodes])} for i, t, n in ways]


def _kept(tags):
    """Whether `osm_ways` keeps a way with these tags: roads, paths, rails, and the outlines of
    halls, subways and their stairs."""
    return any(k in tags for k in ("highway", "railway", *INDOORS))


def _opl(lines):
    """`osmium cat -f opl`'s lines read, in their order: ("n", id, lon, lat) for each node with a
    location, ("w", "OSM/w<id>", tags, [node id]) for each way `_kept`. The one reading of OPL:
    `_osmium_ways` and `osm_index.build` both go through it."""
    unquote = lambda v: re.sub(r"%([0-9a-fA-F]+)%", lambda m: chr(int(m[1], 16)), v)
    for line in lines:
        line = line.rstrip("\n")
        if not line:
            continue
        f = {p[0]: p[1:] for p in line.split(" ")[1:] if p}
        if line[0] == "n" and f.get("x"):
            yield "n", line.split(" ")[0][1:], float(f["x"]), float(f["y"])
        elif line[0] == "w":
            tags = {unquote(k): unquote(v) for k, v in (t.split("=", 1) for t in f.get("T", "").split(",") if "=" in t)}
            if _kept(tags):
                yield "w", f"OSM/{line.split(' ')[0]}", tags, [n.split("x")[0][1:] for n in f["N"].split(",") if n]


def _near_all(seen, lines, reach, step=0.5):
    """Whether every point of `seen` lies inside `lines`' buffer of `reach`, so that the
    difference is empty, without making the buffer (a tram junction's took seconds). The buffer
    (shapely's default: GEOS with 16 segments a quarter circle) is polygonal: its arcs' chords
    come in to reach x cos(pi / 64) of a line, so it holds every point within reach x cos(pi / 32)
    of one (the bound for 8 segments a quarter, kept as a margin). `seen` is sampled every
    `step`, and a point between two samples is at most step / 2 farther than the nearer, so
    every sample within reach x cos(pi / 32) - step / 2 - 1 mm of a line answers yes; any sample
    farther: no answer, the buffer decides."""
    pts = shapely.get_coordinates(shapely.segmentize(seen, step))
    if not len(pts):
        return False
    hit, _ = shapely.STRtree(lines).query(shapely.points(pts), predicate="dwithin", distance=reach * np.cos(np.pi / 32) - step / 2 - 1e-3)
    return len(np.unique(hit)) == len(pts)


def unread(rails, ways, window):
    """{mode: [metres, metres with no surveyed axis within 5 m]} of OSM's running track (service
    track has no axis to be read). Told, not refused: `corridors.unsurveyed` makes each such
    route a fallback, a fault of its own."""
    from .corridors import track_class  # (corridors imports this module)
    out = {}
    for mode in AXES:
        tracks = [shapely.LineString(w["pts"]) for w in ways if w["tags"].get("railway") == mode and len(w["pts"]) > 1 and track_class(w["tags"]) == "running"]
        seen = shapely.union_all(tracks).intersection(window)
        if seen.is_empty:
            out[mode] = [0.0, 0.0]  # (as before: no track, so no axes to buffer)
            continue
        lines = [shapely.LineString(r["pts"][:, :2]) for r in rails if r["mode"] == mode]
        if lines and _near_all(seen, lines, 5):
            out[mode] = [round(seen.length, 1), 0.0]  # (what the buffer would give: see _near_all)
            continue
        axes = shapely.union_all(lines)
        out[mode] = [round(seen.length, 1), round(seen.difference(axes.buffer(5)).length, 1)]
    return out


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while part := f.read(1 << 22):
            h.update(part)
    return h.hexdigest()


def read(site, box, cache=CACHE):
    """({rails, lines, areas, ways, lidar}, manifest) of a window (local metres)."""
    import sys
    sys.path.insert(0, str(HERE.parent))
    import ipr_lidar
    frame = Frame(site["bbox_wgs84"])
    k = frame.jtsk_box(box)
    window = shapely.box(*box)
    di = sorted((cache / "dtm" / "DI").glob("*DI*.zip"))
    with ProcessPoolExecutor(6) as ex:
        found = list(ex.map(axes_in, [(p, k) for p in di]))
    rails, used = {}, {p for p, f in zip(di, found) if f}
    for f in found:
        for r in f:
            # (A track along a district's border is in both districts' files.)
            r["pts"] = frame.from_jtsk(r["pts"])
            if shapely.LineString(r["pts"][:, :2]).intersects(window):
                rails.setdefault(r["id"], r)
    packs = [p for folder in ("ZPS_KR", "ZPS_OPL") for p in packages(cache / "dtm" / folder, k)]
    used |= set(packs)
    lines, areas = {}, {}
    with ProcessPoolExecutor(6) as ex:
        for part in ex.map(objects_in, [(p, k) for p in packs]):
            for table, i, level, sort, g in part:
                for n, q in enumerate(shapely.get_parts(g)):
                    c = shapely.get_coordinates(q, include_z=True)
                    if table in LINES and q.geom_type == "LineString":
                        c = frame.from_jtsk(c)
                        c[~(c[:, 2] > LOWEST), 2] = np.nan
                        lines.setdefault(f"{i}/{n}", {"id": f"{i}/{n}", "kind": LINES[table], "sort": sort, "level": level, "pts": c})
                    elif table in AREAS and q.geom_type == "Polygon":
                        rings = [frame.from_jtsk(shapely.get_coordinates(r)) for r in (q.exterior, *q.interiors)]
                        areas.setdefault(f"{i}/{n}", {"id": f"{i}/{n}", "kind": AREAS[table], "level": level, "rings": rings})
    x0, y0, x1, y1 = box
    lon, lat = frame.wgs.transform([x0, x0, x1, x1], [y0, y1, y0, y1], direction="INVERSE")
    pbf = cache / "osm" / "praha.osm.pbf"
    ways = osm_ways(pbf, (min(lon), min(lat), max(lon), max(lat)))
    for w in ways:
        w["pts"] = np.column_stack(frame.wgs.transform(*w["pts"].T))
    rooms = [w for w in ways if not any(k in w["tags"] for k in ("highway", "railway"))]
    ways = [w for w in ways if any(k in w["tags"] for k in ("highway", "railway"))]
    at, _ = ipr_lidar.sampler(ipr_lidar.CACHE, frame.crs)
    gx, gy = np.arange(x0, x1 + 1), np.arange(y0, y1 + 1)
    lidar = np.asarray(at(*np.meshgrid(gx, gy)), float)
    used |= {pbf, *ipr_lidar.source_paths(ipr_lidar.CACHE)}
    gaps = unread(rails.values(), ways, window)
    manifest = {"box": list(box), "crs": frame.crs, "vertical": "Bpv, metres",
                "datasets": {"DI": "DTM kraje, dopravní infrastruktura: rail axes, EPSG:5514 + Bpv", "ZPS_KR, ZPS_OPL": "DTM kraje, základní prostorová situace: lines and areas, EPSG:5514 + Bpv (areas without heights)",
                             "ipr_lidar": "IPR Praha, digitální model terénu 2023, 1 m bare earth, EPSG:5514 + Bpv", "osm": "OpenStreetMap, WGS84, no heights"},
                "counts": {**{f"{m} axes": sum(r["mode"] == m for r in rails.values()) for m in AXES}, "lines": len(lines), "areas": len(areas), "ways": len(ways), "rooms": len(rooms), "track metres in OSM, without an axis": gaps, "lidar": int(np.isfinite(lidar).sum())},
                "files": {p.name: {"bytes": p.stat().st_size, "sha256": digest(p)} for p in sorted(used)}}
    return {"rails": list(rails.values()), "lines": list(lines.values()), "areas": list(areas.values()), "ways": ways, "rooms": rooms,
            "lidar": {"x0": x0, "y0": y0, "z": lidar}}, manifest


def _plain(o):
    if isinstance(o, np.ndarray):
        return np.where(np.isfinite(o), np.round(o, 4), None).tolist() if o.dtype.kind == "f" else o.tolist()
    raise TypeError(type(o))


def save(path, data, manifest):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(path, "wb", mtime=0) as f:
        f.write(json.dumps({"manifest": manifest, **data}, default=_plain).encode())


STREETS = {"primary", "secondary", "tertiary", "residential", "unclassified", "service", "living_street", "primary_link", "secondary_link", "tertiary_link"}


def tallest(ways):
    """{way's id: the posted height that whatever drives there has passed under}, of the streets
    that can't be reached from the public ones but past a sign, or have one themselves."""
    def sign(w):
        try:
            return float(w["tags"].get("maxheight", ""))
        except ValueError:
            return np.inf  # ("default", or none)
    streets = [w for w in ways if w["tags"].get("highway") in STREETS and len(w["pts"]) > 1]
    at = {}
    for k, w in enumerate(streets):
        for p in w["pts"]:
            at.setdefault(tuple(np.round(p[:2], 1)), []).append(k)
    best = [np.inf if w["tags"]["highway"] != "service" and sign(w) == np.inf else 0.0 for w in streets]
    queue = [(-b, k) for k, b in enumerate(best) if b]
    heapq.heapify(queue)
    while queue:
        b, k = heapq.heappop(queue)
        if -b < best[k]:
            continue
        for p in streets[k]["pts"]:
            for j in at[tuple(np.round(p[:2], 1))]:
                n = min(-b, sign(streets[j]))
                if n > best[j]:
                    best[j] = n
                    heapq.heappush(queue, (-n, j))
    # (0: the records do not show how one gets there. Then its own sign, if any.)
    out = {w["id"]: b or sign(w) for w, b in zip(streets, best)}
    return {k: float(v) for k, v in out.items() if v < np.inf}


def _polygons(g):
    if g.geom_type == "Polygon":
        return [g]
    return [p for q in shapely.get_parts(g) for p in (_polygons(q) if q.geom_type in ("MultiPolygon", "GeometryCollection") else [q] if q.geom_type == "Polygon" else [])]


def mended(areas):
    """Outlines as polygons, and only as polygons: one that crosses or folds back on itself
    is made valid and keeps its polygonal parts (each a record of its own, the first under its
    id), without the lines and points it collapsed to or pieces under SLIVER. ([areas], ids)"""
    out, ids = [], []
    for a in areas:
        p = shapely.Polygon(a["rings"][0], a["rings"][1:])
        if p.is_valid and p.area >= SLIVER:
            out.append(a)
            continue
        ids.append(a["id"])
        parts = [q for q in _polygons(shapely.make_valid(p)) if q.area >= SLIVER]
        for n, q in enumerate(parts):
            rings = [shapely.get_coordinates(r) for r in (q.exterior, *q.interiors)]
            out.append({**a, "id": a["id"] if n == 0 else f"{a['id']}~{n}", "rings": rings})
    return out, ids


def pointed(rails):
    """Axes shorter than JOIN are the point they are, not an axis (a district's or a sheet's
    border cuts a track into one): taken out, and the ends of others they met moved onto
    their middle, so a route still runs through. An end with no height takes theirs.
    ([rails], ids)"""
    length = lambda r: float(np.hypot(*np.diff(r["pts"][:, :2], axis=0).T).sum())
    short = [r for r in rails if length(r) < JOIN]
    if not short:
        return rails, []
    gone = {r["id"] for r in short}
    out = [dict(r, pts=r["pts"].copy()) for r in rails if r["id"] not in gone]
    for s in short:
        p = s["pts"]
        mid = (p[0, :2] + p[-1, :2]) / 2
        z = p[np.isfinite(p[:, 2]), 2]
        for r in out:
            if r["mode"] != s["mode"]:
                continue
            for e in (0, -1):
                if min(np.hypot(*(r["pts"][e, :2] - p[0, :2])), np.hypot(*(r["pts"][e, :2] - p[-1, :2]))) < JOIN:
                    r["pts"][e, :2] = mid
                    if not np.isfinite(r["pts"][e, 2]) and len(z):
                        r["pts"][e, 2] = z.mean()
    return out, sorted(gone)


def _within(line, other):
    """Whether `line` runs within REPEAT of `other` all along (within JOIN at its ends: two
    copies may stop a little apart, as JOIN allows)."""
    s = np.r_[np.arange(0, line.length, 0.5), line.length]
    tol = np.where(np.minimum(s, line.length - s) < JOIN, JOIN, REPEAT)
    return bool((shapely.distance(other, shapely.line_interpolate_point(line, s)) <= tol).all())


def _heights(keep, other):
    """`keep`'s points with `other`'s heights where it has none near: at its own vertex if one
    is that near, otherwise at a vertex added on its line (its course is never moved)."""
    p = keep.copy()
    line = shapely.LineString(p[:, :2])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]
    add = []
    for v in other[np.isfinite(other[:, 2])]:
        t = line.project(shapely.Point(v[:2]))
        j = int(np.argmin(np.abs(s - t)))
        if abs(s[j] - t) < REPEAT and not np.isfinite(p[j, 2]):
            p[j, 2] = v[2]
        elif not (np.isfinite(p[:, 2]) & (np.abs(s - t) < 2 * REPEAT)).any() and not any(abs(a - t) < 2 * REPEAT for a, _ in add):
            add.append((t, np.r_[shapely.get_coordinates(line.interpolate(t))[0], v[2]]))
    if not add:
        return p
    at = np.r_[s, [t for t, _ in add]]
    return np.vstack([p, [q for _, q in add]])[np.argsort(at, kind="stable")]


def once(rails):
    """An axis recorded twice is kept once (the 2026-11-30 issue adds a copy with heights of
    many tram axes, some in pieces): where others of its mode each run within REPEAT of an axis
    and together cover it, they are one axis. A single copy: the record with more heights is
    kept, with the other's heights where it has none; pieces: the whole axis is kept, with
    theirs. ([rails], {gone: kept})"""
    lines = [shapely.LineString(r["pts"][:, :2]) for r in rails]
    tree = shapely.STRtree(lines)
    known = [int(np.isfinite(r["pts"][:, 2]).sum()) for r in rails]
    order = sorted(range(len(rails)), key=lambda k: (-known[k], -len(rails[k]["pts"]), rails[k]["id"]))
    gone, pts = {}, {}
    for k in order:
        if k in gone:
            continue
        near = [j for j in sorted(tree.query(lines[k], predicate="dwithin", distance=REPEAT))
                if j != k and j not in gone and rails[j]["mode"] == rails[k]["mode"] and _within(lines[j], lines[k])]
        if not near or not _within(lines[k], shapely.union_all([lines[j] for j in near])):
            continue
        keep, rest = k, near
        if len(near) == 1 and known[near[0]] > known[k]:
            keep, rest = near[0], [k]
        for j in rest:
            gone[j] = keep
            pts[keep] = _heights(pts.get(keep, rails[keep]["pts"]), pts.get(j, rails[j]["pts"]))
    return ([dict(r, pts=pts[k]) if k in pts else r for k, r in enumerate(rails) if k not in gone],
            {rails[j]["id"]: rails[k]["id"] for j, k in gone.items()})


def clean(d):
    """The record as the survey means it, at read time: outlines made polygons (`mended`),
    axes shorter than JOIN made points (`pointed`), and an axis recorded twice kept once with
    the heights of both (`once`). What was changed is listed in the manifest, under "cleaned"."""
    d["areas"], areas = mended(d["areas"])
    d["rails"], points = pointed(d["rails"])
    d["rails"], twice = once(d["rails"])
    d.setdefault("manifest", {})["cleaned"] = {"outlines mended": areas, "axes shorter than JOIN": points, "axes recorded twice": twice}
    return d


def load(path):
    d = json.loads(gzip.decompress(Path(path).read_bytes()))
    arr = lambda v: np.array(v, float)
    for r in d["rails"] + d["lines"] + d["ways"] + d.setdefault("rooms", []):
        r["pts"] = arr(r["pts"])
    for a in d["areas"]:
        a["rings"] = [arr(r) for r in a["rings"]]
    d["lidar"]["z"] = arr(d["lidar"]["z"])
    clean(d)
    # (Of the whole record: what a window leaves out may be the way there.)
    d["tall"] = tallest(d["ways"])
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default="prague")
    ap.add_argument("--window", default="larger", help="a box of the site's in the fixtures")
    a = ap.parse_args()
    site = json.loads(SITES.read_text(encoding="utf-8"))[a.site]
    data, manifest = read(site, site[a.window])
    save(OUT / f"{a.site}.json.gz", data, manifest)
    (OUT / f"{a.site}.manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(manifest["counts"]), OUT / f"{a.site}.json.gz")


if __name__ == "__main__":
    main()
