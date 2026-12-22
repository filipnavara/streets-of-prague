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
LINES = {"010000030402": "transport edge", "010000016802": "wall", "010000019502": "terrain edge",
         "010000030002": "building edge", "010000019902": "railing"}
AREAS = {"010000000503": "road", "010000032003": "road", "010000001103": "road", "010000001703": "road",
         "010000000703": "pavement", "010000001303": "pavement", "010000005303": "pavement", "010000000903": "cycleway",
         "010000001503": "median", "010000002403": "tram", "010000031203": "rail", "010000005803": "bridge",
         "010000021503": "green", "010000000103": "building"}
INDOORS = ("indoor", "stairwell")  # OSM's outlines of halls, subways and the stairs in them
LOWEST = 100.0  # m Bpv: Prague is nowhere lower; under it a height is a missing one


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


def objects_in(job):
    path, box = job
    out = []
    with tempfile.TemporaryDirectory() as t, zipfile.ZipFile(path) as z:
        db = sqlite3.connect(z.extract(next(n for n in z.namelist() if n.endswith(".gpkg")), t))
        db.row_factory = sqlite3.Row
        for (name,) in db.execute("select table_name from gpkg_contents").fetchall():
            table = code_of(name)
            if table not in LINES and table not in AREAS:
                continue
            for r in db.execute(f'select * from "{name}" where shape is not null'):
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
    """Roads, paths, rails and bridges of an OSM extract in a WGS84 box, as mapped."""
    with tempfile.TemporaryDirectory() as t:
        part = Path(t) / "part.osm.pbf"
        subprocess.run([OSMIUM, "extract", "-s", "complete_ways", "-b", ",".join(map(str, bbox)), str(pbf), "-o", str(part)], check=True, capture_output=True)
        text = subprocess.run([OSMIUM, "cat", str(part), "-f", "opl"], check=True, capture_output=True, encoding="utf-8").stdout
    nodes, ways = {}, []
    unquote = lambda v: re.sub(r"%([0-9a-fA-F]+)%", lambda m: chr(int(m[1], 16)), v)
    for line in text.splitlines():
        f = {p[0]: p[1:] for p in line.split(" ")[1:] if p}
        if line[0] == "n" and f.get("x"):
            nodes[line.split(" ")[0][1:]] = (float(f["x"]), float(f["y"]))
        elif line[0] == "w":
            tags = {unquote(k): unquote(v) for k, v in (t.split("=", 1) for t in f.get("T", "").split(",") if "=" in t)}
            if any(k in tags for k in ("highway", "railway", *INDOORS)):
                ways.append((f"OSM/{line.split(' ')[0]}", tags, [n.split("x")[0][1:] for n in f["N"].split(",") if n]))
    return [{"id": i, "tags": t, "nodes": n, "pts": np.array([nodes[k] for k in n if k in nodes])} for i, t, n in ways]


def unread(rails, ways, window):
    """{mode: metres} of OSM's tracks on the surface with no surveyed axis within 5 m: a run
    dropped on the way in shows here, before it can pass as a street without a tram."""
    out = {}
    for mode in AXES:
        tracks = [shapely.LineString(w["pts"]) for w in ways if w["tags"].get("railway") == mode and len(w["pts"]) > 1]
        axes = shapely.union_all([shapely.LineString(r["pts"][:, :2]) for r in rails if r["mode"] == mode])
        out[mode] = [round(shapely.union_all(tracks).intersection(window).length, 1),
                     round(shapely.union_all(tracks).intersection(window).difference(axes.buffer(5)).length, 1)]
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
    for mode, (all_, missing) in gaps.items():
        if missing > 0.1 * all_ + 5:
            raise ValueError(f"{missing} m of {all_} m of {mode} tracks have no surveyed axis: was an input run missed?")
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


def load(path):
    d = json.loads(gzip.decompress(Path(path).read_bytes()))
    arr = lambda v: np.array(v, float)
    for r in d["rails"] + d["lines"] + d["ways"] + d.setdefault("rooms", []):
        r["pts"] = arr(r["pts"])
    for a in d["areas"]:
        a["rings"] = [arr(r) for r in a["rings"]]
    d["lidar"]["z"] = arr(d["lidar"]["z"])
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
