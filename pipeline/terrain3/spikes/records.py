"""Records of any box, from a store of the survey read once (for the spikes of
docs/terrain-v3-city.md, Phase S).

`sources.read` opens every district's files for each window: fine for a site, slow for
hundreds of tiles. Here each package is read once into `.cache/terrain3/store/` (its
objects in S-JTSK, with their bounds), and `read_box` takes what reaches a box from there.
It gives what `sources.load` gives for a record: the same objects, rounded the same way,
with `tall` worked out over the box.

    python -m terrain3.spikes.records            # the store, once (all cores)
"""
import json
import pickle
from collections import Counter
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import shapely

from .. import sources as S

STORE = S.OUT / "store"
BBOX = [14.2244, 49.9419, 14.7068, 50.1774]  # the map's (its frame: index.json's bbox_wgs84)
EVERYWHERE = (-1e9, -1e9, 1e9, 1e9)
MAP = S.HERE.parents[1] / "public" / "data" / "praha_now"  # the built map (V1): its grid, never its heights
_cache = {}


def _package(path):
    out = STORE / f"{path.name}.pkl"
    if out.exists():
        return out
    if "_DI." in path.name:
        items = S.axes_in((path, EVERYWHERE))
        bounds = np.array([[*r["pts"][:, :2].min(0), *r["pts"][:, :2].max(0)] for r in items]).reshape(-1, 4)
    else:
        found = S.objects_in((path, EVERYWHERE))
        items = [(t, i, level, sort, shapely.to_wkb(g)) for t, i, level, sort, g in found]
        bounds = np.array([g.bounds for *_, g in found]).reshape(-1, 4)
    tmp = out.with_suffix(".part")
    tmp.write_bytes(pickle.dumps({"items": items, "bounds": bounds}, protocol=5))
    tmp.replace(out)
    return out


def prepare(jobs=16):
    STORE.mkdir(parents=True, exist_ok=True)
    files = [p for folder in ("DI", "ZPS_KR", "ZPS_OPL") for p in sorted((S.CACHE / "dtm" / folder).glob("*.zip"))]
    with ProcessPoolExecutor(jobs) as ex:
        for p in ex.map(_package, files):
            print(p.name, flush=True)
    print(json.dumps(S.city(census(_packs()))), flush=True)


def census(packs):
    """{package: {object code, or an axis' mode: objects}} of the store, for `sources.city`."""
    return {name: Counter(r["mode"] for r in d["items"]) if "_DI." in name else Counter(t for t, *_ in d["items"]) for name, d in packs.items()}


def _packs():
    if not _cache:
        for p in sorted(STORE.glob("*.pkl")):
            d = pickle.loads(p.read_bytes())
            _cache[p.name] = d
        # (Each package was checked as it was read; a class missing from all of them only here.)
        S.city(census(_cache))
    return _cache


def _near(d, k):
    b = d["bounds"]
    if not len(b):
        return []
    hit = (b[:, 0] <= k[2]) & (b[:, 2] >= k[0]) & (b[:, 1] <= k[3]) & (b[:, 3] >= k[1])
    return [d["items"][i] for i in np.flatnonzero(hit)]


def _round(d):
    """As a record's JSON round trip leaves it: 4 decimals, NaN for a missing height."""
    r = lambda a: np.round(np.asarray(a, float), 4)
    for x in d["rails"] + d["lines"] + d["ways"] + d["rooms"]:
        x["pts"] = r(x["pts"])
    for a in d["areas"]:
        a["rings"] = [r(q) for q in a["rings"]]
    d["lidar"]["z"] = r(d["lidar"]["z"])
    return d


def picked(box):
    """{package: its objects that may reach the box}: small enough to send to a worker."""
    k = S.Frame(BBOX).jtsk_box(box)
    return {name: _near(d, k) for name, d in _packs().items()}


def read_box(box, chosen=None):
    """A record of the box, as `sources.load` gives one: {rails, lines, areas, ways, rooms,
    lidar, tall, manifest}. `box` in the map's metres; integers keep the LiDAR on its grid.
    `chosen`: `picked(box)` (or of a larger box), when the store is read in another process."""
    sys.path.insert(0, str(S.HERE.parent))
    import ipr_lidar
    frame = S.Frame(BBOX)
    k = frame.jtsk_box(box)
    window = shapely.box(*box)
    chosen = chosen if chosen is not None else picked(box)
    rails, lines, areas = {}, {}, {}
    for name, items in chosen.items():
        if "_DI." in name:
            for r in items:
                r = dict(r, pts=frame.from_jtsk(r["pts"]))
                if shapely.LineString(r["pts"][:, :2]).intersects(window):
                    rails.setdefault(r["id"], r)
            continue
        for table, i, level, sort, wkb in items:
            g = shapely.from_wkb(wkb)
            if not g.intersects(shapely.box(*k)):
                continue
            for n, q in enumerate(shapely.get_parts(g)):
                c = shapely.get_coordinates(q, include_z=True)
                if table in S.LINES and q.geom_type == "LineString":
                    c = frame.from_jtsk(c)
                    c[~(c[:, 2] > S.LOWEST), 2] = np.nan
                    lines.setdefault(f"{i}/{n}", {"id": f"{i}/{n}", "kind": S.LINES[table], "sort": sort, "level": level, "pts": c})
                elif table in S.AREAS and q.geom_type == "Polygon":
                    rings = [frame.from_jtsk(shapely.get_coordinates(r)) for r in (q.exterior, *q.interiors)]
                    areas.setdefault(f"{i}/{n}", {"id": f"{i}/{n}", "kind": S.AREAS[table], "level": level, "rings": rings})
    x0, y0, x1, y1 = box
    lon, lat = frame.wgs.transform([x0, x0, x1, x1], [y0, y1, y0, y1], direction="INVERSE")
    ways = S.osm_ways(S.CACHE / "osm" / "praha.osm.pbf", (min(lon), min(lat), max(lon), max(lat)))
    for w in ways:
        w["pts"] = np.column_stack(frame.wgs.transform(*w["pts"].T)) if len(w["pts"]) else np.empty((0, 2))
    rooms = [w for w in ways if not any(t in w["tags"] for t in ("highway", "railway"))]
    ways = [w for w in ways if any(t in w["tags"] for t in ("highway", "railway"))]
    at, _ = ipr_lidar.sampler(ipr_lidar.CACHE, frame.crs)
    gx, gy = np.arange(x0, x1 + 1), np.arange(y0, y1 + 1)
    lidar = np.asarray(at(*np.meshgrid(gx, gy)), float)
    gaps = S.unread(rails.values(), ways, window)
    d = _round({"rails": list(rails.values()), "lines": list(lines.values()), "areas": list(areas.values()), "ways": ways, "rooms": rooms,
                "lidar": {"x0": x0, "y0": y0, "z": lidar}})
    cleaned = S.clean(d)["manifest"]["cleaned"]  # (as `sources.load` does)
    d["tall"] = S.tallest(d["ways"])
    d["manifest"] = {"cleaned": cleaned, "box": list(box), "crs": frame.crs, "store": str(STORE),
                     "counts": {**{f"{m} axes": sum(r["mode"] == m for r in d["rails"]) for m in S.AXES}, "lines": len(d["lines"]), "areas": len(d["areas"]),
                                "ways": len(d["ways"]), "rooms": len(d["rooms"]), "track metres in OSM, without an axis": gaps, "lidar": int(np.isfinite(lidar).sum())}}
    return d


def tile_box(i, j, index=None):
    """The map's tile (i, j) in its metres."""
    index = index or json.loads((MAP / "index.json").read_text(encoding="utf-8"))
    t, (ox, oy) = index["tile"], index["origin"]
    return [i * t - ox, j * t - oy, (i + 1) * t - ox, (j + 1) * t - oy]


if __name__ == "__main__":
    prepare()
