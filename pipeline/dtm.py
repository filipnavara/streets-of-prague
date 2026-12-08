"""Prague's streets surveyed kerb to kerb, from the digital technical map (DTM kraje,
"základní prostorová situace", set 2: the surfaces as polygons).

    uv run dtm.py            # download what's new and read it (build_tiles.py does this too)

IPR publishes the map every month as one GeoPackage per city district (57 of them,
about 130 MB zipped), downloaded into pipeline/.cache/dtm/ZPS_OPL/. Each is read
once: carriageways, lay-bys, parking, courtyards, selected greenery, pavements, traffic
islands and the trams' own beds, with the level each is on (0 the ground,
1, 2, … bridges and decks, -1, … under the ground), go into dtm/surfaces.pkl in
WGS84, the same for every area. The map covers the city only; past its limits
streets() finds nothing and the pipeline sizes streets from OSM as before. land()
returns the surveyed ground polygons without rounding their corners, and walks() the
pavements, islands and tram beds one by one.

Source: DTM kraje – ZPS, datový podklad © IPR Praha (CC BY 4.0).
"""

import json
import pickle
import sqlite3
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from pyproj.aoi import AreaOfInterest
from shapely import STRtree
from shapely.geometry import Polygon, box
import build_cache

CACHE = Path(__file__).parent / ".cache" / "dtm"
PACKAGES = CACHE / "ZPS_OPL"
PARSED = CACHE / "surfaces.pkl"
# Surfaces the survey has wrong, left out (docs/hand-fixes.md): each names a kind and a
# point inside the polygon, so it keeps working when the next month's map moves its edges.
SKIP = Path(__file__).parent / "survey_skip.json"
BOXES = CACHE / "boxes"  # streets(), land() and parking() of a box, kept until the map or this code changes
LIST = "https://geoportalpraha.cz/api/get-dtm-download-metadata?code=02"
FILE = "https://isdtmk.dtm-praha-sck.cz/api/istem/vydej/download/path/"
LIST_TIMEOUT = 30  # s: a listing is small; when IPR's server hangs, a build goes on with the map it has

# The DTM's object types the pipeline uses, by their code (the start of each table's
# last name part, e.g. "010000000503_Provozní_plocha_pozemní_komunikace"). Pavements,
# traffic islands and medians are what's left between them and the buildings.
KINDS = {
    "010000000503": "road",       # provozní plocha pozemní komunikace: the carriageway
    "010000032003": "roadside",   # přidružená plocha pozemní komunikace: lay-bys, bus bays
    "010000001103": "parking",    # parkoviště, odstavná plocha: parking bays and car parks
    "010000018903": "yard",       # dvůr, nádvoří
    "010000021503": "green",      # udržovaná plocha zeleně
    "010000020903": "garden",     # zahrada
    "010000015203": "pitch",      # hřiště
    "010000021103": "wood",       # les
    "010000000703": "pavement",   # chodník
    "010000001703": "driveway",   # nájezd: where cars cross the pavement to a gate
    "010000000903": "cycleway",   # cyklostezka
    "010000001303": "island",     # dopravní ostrůvek: a refuge or a junction's island
    "010000001503": "median",     # dělící pás, between two carriageways
    "010000005303": "platform",   # nástupiště: a tram stop's island, a station's platform
    "010000002403": "trambed",    # tramvajová dráha: tracks on a bed of their own
}
VERSION = 4  # bump when what surfaces() keeps changes
STREET_KINDS = ("road", "roadside", "parking")
LAND_KINDS = ("yard", "green", "garden", "pitch", "wood")
# What people walk on beside and between the carriageways, and the trams' own beds.
# (The survey's "prevailing surface" of a pavement is nearly always "not stated", so
# what each is paved with comes from OSM: pavements.py.)
WALK_KINDS = ("pavement", "driveway", "cycleway", "island", "median", "platform", "trambed")
# The survey draws a street corner's curve as a few straight pieces, and where two
# surfaces meet their edges often miss by a hand's width. Gaps and spikes narrower
# than twice SLIVER go, then each corner is cut ROUNDS times, at most CUT metres
# along each side and never more than a quarter of the shorter side: a corner between
# long kerbs comes out round, while a parking bay's short sides stay nearly square.
SLIVER = 0.3
CUT, ROUNDS = 1.5, 3
MARGIN = 0.0005  # degrees (~40 m) past the box, so neighbouring boxes round alike

_index = None  # per process: (STRtree, polygons on the ground in WGS84)
_land_index = None  # per process: (STRtree, polygons, kind labels)
_parking_index = None  # per process: (STRtree, parking polygons on the ground in WGS84)
_raised_index = None  # per process: (STRtree, carriageways above the ground in WGS84)
_walk_index = None  # per process: (STRtree, polygons, kind labels) of WALK_KINDS


def _kept(name, bbox, transform, compute):
    """compute(), or its result for this box from the last time. Joining and smoothing a
    chunk's surveyed surfaces takes a quarter of the chunk's time and depends on nothing
    the rest of the pipeline changes, only on the map's packages, the box, the local
    frame and this module's own code. Not kept when the packages can't be identified."""
    packages = [build_cache.identity(p) for p in sorted(PACKAGES.glob("*.zip"))]
    if not packages or None in packages:
        return compute()
    # (The whole file, not the functions used: any change to this module starts afresh.)
    skip = build_cache.digest(SKIP.read_bytes()) if SKIP.exists() else None
    source = build_cache.key([packages, build_cache.digest(Path(__file__).read_bytes()), skip, build_cache.runtime_key()])
    w, s, e, n = bbox
    # The frame, by where it puts the box's corners.
    frame = [[round(float(v), 3) for v in transform(x, y)] for x, y in ((w, s), (e, n))]
    key = [source, name, [round(v, 7) for v in bbox], frame]
    path = BOXES / f"{name}_{build_cache.key(key)[:24]}.pkl"
    got = build_cache.load_pickle(path, key)
    if got:
        return got["value"]
    value = compute()
    BOXES.mkdir(parents=True, exist_ok=True)
    build_cache.atomic(path, pickle.dumps({"key": key, "value": value}, protocol=5))
    return value


def download():
    """Fetch the districts' packages that aren't here yet (a new month's have new names),
    removing the ones they replace."""
    global _index, _land_index, _parking_index, _walk_index, _raised_index
    listing = json.loads(_get(LIST, LIST_TIMEOUT))
    _index = _land_index = _parking_index = _walk_index = _raised_index = None
    PACKAGES.mkdir(parents=True, exist_ok=True)
    keep = set()
    for district in listing:
        for f in district["formats"]:
            if f["format"] != "GPKG" or f["kraj"] != "CZ010":
                continue
            path = PACKAGES / f["soubor_nazev"]
            keep.add(path)
            if path.exists() and path.stat().st_size == int(f["velikost"]):
                continue
            print(f"dtm: downloading {district['obec']} ({int(f['velikost']) / 1e6:.1f} MB)", flush=True)
            tmp = path.with_suffix(".part")
            tmp.write_bytes(_get(FILE + f["kod_stazeni"]))
            with zipfile.ZipFile(tmp) as z:
                if z.testzip() is not None:
                    raise RuntimeError(f"{path.name} came broken")
            tmp.replace(path)
    if keep:
        for old in set(PACKAGES.glob("*.zip")) - keep:
            old.unlink()


def surfaces():
    """{kind: (levels, polygons in WGS84)} for all of Prague, read from the packages once
    and kept in surfaces.pkl until they change."""
    packages = sorted(PACKAGES.glob("*.zip"))
    key = [VERSION, [build_cache.identity(p) for p in packages], KINDS,
           [build_cache.function_key(f) for f in (surfaces, _read, _wkb)], build_cache.runtime_key()]
    got = build_cache.load_pickle(PARSED, key)
    if got:
        print("dtm: parsed cache hit", flush=True)
        return got["kinds"]
    to_wgs = Transformer.from_crs("EPSG:5514", "EPSG:4326", always_xy=True,
                                  area_of_interest=AreaOfInterest(14.2, 49.9, 14.8, 50.2))
    found = {k: ([], []) for k in KINDS.values()}
    print(f"dtm: reading the {len(packages)} districts' maps", flush=True)
    for p in packages:
        for kind, level, geom in _read(p):
            found[kind][0].append(level)
            found[kind][1].append(geom)
    kinds = {}
    for kind, (levels, geoms) in found.items():
        geoms = shapely.transform(np.array(geoms, dtype=object),
                                  lambda c: np.column_stack(to_wgs.transform(c[:, 0], c[:, 1])))
        kinds[kind] = (np.array(levels, dtype=np.int8), geoms)
    CACHE.mkdir(parents=True, exist_ok=True)
    if [build_cache.identity(p) for p in sorted(PACKAGES.glob("*.zip"))] != key[1]:
        raise RuntimeError("DTM packages changed while parsing")
    build_cache.atomic(PARSED, pickle.dumps({"key": key, "kinds": kinds}, protocol=5))
    return kinds


def _indexes():
    """The worker indexes from one unpickle; of the upper levels only the carriageways."""
    global _index, _land_index, _parking_index, _walk_index, _raised_index
    if _index is not None and _land_index is not None and _parking_index is not None and _walk_index is not None \
            and _raised_index is not None:
        return
    kinds = _skipped(surfaces()) if any(PACKAGES.glob("*.zip")) else {}
    street = [kinds[k][1][kinds[k][0] == 0] for k in STREET_KINDS if k in kinds]
    geoms = np.concatenate(street) if street else np.array([], dtype=object)
    _index = (STRtree(geoms), geoms)
    raised = kinds["road"][1][kinds["road"][0] > 0] if "road" in kinds else np.array([], dtype=object)
    _raised_index = (STRtree(raised), raised)
    groups = [(k, kinds[k][1][kinds[k][0] == 0]) for k in LAND_KINDS if k in kinds]
    geoms = np.concatenate([g for _, g in groups]) if groups else np.array([], dtype=object)
    labels = np.concatenate([np.full(len(g), k, dtype=object) for k, g in groups]) if groups else np.array([], dtype=object)
    _land_index = (STRtree(geoms), geoms, labels)
    parking = kinds["parking"][1][kinds["parking"][0] == 0] if "parking" in kinds else np.array([], dtype=object)
    _parking_index = (STRtree(parking), parking)
    groups = [(k, kinds[k][1][kinds[k][0] == 0]) for k in WALK_KINDS if k in kinds]
    geoms = np.concatenate([g for _, g in groups]) if groups else np.array([], dtype=object)
    labels = np.concatenate([np.full(len(g), k, dtype=object) for k, g in groups]) if groups else np.array([], dtype=object)
    _walk_index = (STRtree(geoms), geoms, labels)


def _skipped(kinds):
    """kinds without the polygons survey_skip.json lists (each the one of its kind that
    holds its point). Says so when a listed place has no such polygon any more: the
    survey may have been put right, and the entry can go.

    An entry with `as` isn't dropped but counted as that kind, on the ground: what the
    survey has on level 1 over an underpass the game keeps as a tunnel. The survey's
    ground there is the underpass's own floor, and its carriageway and pavements were
    painted on the street above (Národní over Divadelní)."""
    places = json.loads(SKIP.read_text(encoding="utf-8")) if SKIP.exists() else []
    out = dict(kinds)
    for place in places:
        if place["kind"] not in out:
            continue
        levels, geoms = out[place["kind"]]
        hit = STRtree(geoms).query(shapely.Point(place["at"]), predicate="within")
        if not len(hit):
            print(f"dtm: survey_skip.json: no {place['kind']} at {place['name']} any more; check it and drop the entry", flush=True)
            continue
        keep = np.ones(len(geoms), bool)
        keep[hit] = False
        out[place["kind"]] = (levels[keep], geoms[keep])
        if place.get("as"):
            to_levels, to_geoms = out.get(place["as"], (np.array([], dtype=np.int8), np.array([], dtype=object)))
            out[place["as"]] = (np.concatenate([to_levels, np.zeros(len(hit), dtype=np.int8)]), np.concatenate([to_geoms, geoms[hit]]))
    return out


REACH_CELL = (0.001, 0.00065)  # degrees of longitude and latitude: about 70 m
_reach = None


def covered(lon, lat):
    """Whether the technical map reaches each place (arrays of WGS84 degrees): a coarse
    picture of where it has surveyed anything at all, its gaps of a few hundred metres
    closed. False everywhere before the map has been downloaded."""
    global _reach
    kept = CACHE / "reach.pkl"  # (small; a worker need not read every surface to know it)
    key = [VERSION, REACH_CELL, build_cache.identity(PARSED) if PARSED.exists() else None, build_cache.function_key(covered)]
    if _reach is None:
        got = build_cache.load_pickle(kept, key)
        if got:
            _reach = got["reach"]
    if _reach is None:
        from scipy import ndimage
        kinds = surfaces() if any(PACKAGES.glob("*.zip")) else {}
        xy = [shapely.get_coordinates(geoms) for _, geoms in kinds.values() if len(geoms)]
        if not xy:
            # Not kept on disk: an empty answer cached before the download stuck for
            # weeks (its key doesn't see the packages arriving), so ask again next run.
            _reach = (0.0, 0.0, np.zeros((1, 1), bool))
        else:
            xy = np.concatenate(xy)
            x0, y0 = xy.min(axis=0)
            cx, cy = ((xy[:, 0] - x0) / REACH_CELL[0]).astype(int), ((xy[:, 1] - y0) / REACH_CELL[1]).astype(int)
            grid = np.zeros((cy.max() + 1, cx.max() + 1), bool)
            grid[cy, cx] = True
            grid = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(grid, 4), iterations=3))[4:-4, 4:-4]
            _reach = (x0, y0, grid)
            CACHE.mkdir(parents=True, exist_ok=True)
            build_cache.atomic(kept, pickle.dumps({"key": key, "reach": _reach}, protocol=5))
    x0, y0, grid = _reach
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    cx, cy = np.floor((lon - x0) / REACH_CELL[0]).astype(int), np.floor((lat - y0) / REACH_CELL[1]).astype(int)
    ok = (cx >= 0) & (cx < grid.shape[1]) & (cy >= 0) & (cy < grid.shape[0])
    out = np.zeros(lon.shape, bool)
    out[ok] = grid[cy[ok], cx[ok]]
    return out


def streets(bbox, transform):
    """The street surfaces on the ground (carriageways, lay-bys and parking) that reach
    into a WGS84 box, joined into one geometry in the local metres that `transform`
    (lon, lat arrays → x, y arrays) gives. Empty where the map has nothing (past the
    city limits, or before the map has been downloaded)."""
    def compute():
        _indexes()
        tree, geoms = _index
        w, s, e, n = bbox
        hits = geoms[tree.query(box(w - MARGIN, s - MARGIN, e + MARGIN, n + MARGIN))]
        if not len(hits):
            return Polygon()
        local = shapely.transform(hits, lambda c: np.column_stack(transform(c[:, 0], c[:, 1])))
        return _smooth(shapely.union_all(shapely.make_valid(local), grid_size=0.01))
    return _kept("streets", bbox, transform, compute)


def raised(bbox, transform):
    """The carriageways the survey puts above the ground (on a bridge, a deck or a
    structure's roof) that reach into a WGS84 box, as separate polygons in local metres.
    Some carry a street OSM has on the ground: 5. května runs over the roof of
    Pražského povstání station, the survey's ground there is the green under the deck."""
    def compute():
        _indexes()
        tree, geoms = _raised_index
        w, s, e, n = bbox
        hits = geoms[np.sort(tree.query(box(w - MARGIN, s - MARGIN, e + MARGIN, n + MARGIN), predicate="intersects"))]
        if not len(hits):
            return np.array([], dtype=object)
        local = shapely.make_valid(shapely.transform(hits, lambda c: np.column_stack(transform(c[:, 0], c[:, 1]))))
        parts = shapely.get_parts(local)
        return parts[np.isin(shapely.get_type_id(parts), (3, 6)) & (shapely.area(parts) > 0)]
    return _kept("raised", bbox, transform, compute)


def land(bbox, transform):
    """Ground-level DTM yards and greenery in local metres, without kerb rounding."""
    def compute():
        _indexes()
        tree, geoms, labels = _land_index
        w, s, e, n = bbox
        hits = tree.query(box(w - MARGIN, s - MARGIN, e + MARGIN, n + MARGIN), predicate="intersects")
        out = {}
        for kind in LAND_KINDS:
            chosen = geoms[hits[labels[hits] == kind]]
            if not len(chosen):
                continue
            local = shapely.transform(chosen, lambda c: np.column_stack(transform(c[:, 0], c[:, 1])))
            out[kind] = shapely.union_all(shapely.make_valid(local), grid_size=0.01)
        return out
    return _kept("land", bbox, transform, compute)


def parking(bbox, transform):
    """The surveyed parking bays and car parks on the ground that reach into a WGS84
    box, in local metres like land(), without the kerb rounding streets() does."""
    def compute():
        _indexes()
        tree, geoms = _parking_index
        w, s, e, n = bbox
        hits = geoms[tree.query(box(w - MARGIN, s - MARGIN, e + MARGIN, n + MARGIN), predicate="intersects")]
        if not len(hits):
            return Polygon()
        local = shapely.transform(hits, lambda c: np.column_stack(transform(c[:, 0], c[:, 1])))
        return shapely.union_all(shapely.make_valid(local), grid_size=0.01)
    return _kept("parking", bbox, transform, compute)


def walks(bbox, transform):
    """The surveyed pavements, driveways across them, cycle paths, traffic islands,
    medians, platforms and tram beds on the ground that reach into a WGS84 box:
    {kind: array of polygons in local metres}, each as surveyed (not joined, not
    rounded), so each can be given its own paving. Kinds with nothing are left out."""
    def compute():
        _indexes()
        tree, geoms, labels = _walk_index
        w, s, e, n = bbox
        hits = np.sort(tree.query(box(w - MARGIN, s - MARGIN, e + MARGIN, n + MARGIN), predicate="intersects"))
        out = {}
        for kind in WALK_KINDS:
            chosen = geoms[hits[labels[hits] == kind]]
            if not len(chosen):
                continue
            local = shapely.make_valid(shapely.transform(chosen, lambda c: np.column_stack(transform(c[:, 0], c[:, 1]))))
            parts = shapely.get_parts(local)
            out[kind] = parts[np.isin(shapely.get_type_id(parts), (3, 6)) & (shapely.area(parts) > 0)]
        return out
    return _kept("walks", bbox, transform, compute)


def _smooth(g):
    """The surfaces with slivers closed, spikes gone and corners rounded (see CUT)."""
    g = g.buffer(SLIVER, join_style="round").buffer(-2 * SLIVER, join_style="round").buffer(SLIVER, join_style="round")
    polys = [Polygon(_round(p.exterior), [_round(r) for r in p.interiors])
             for p in shapely.get_parts(g) if p.geom_type == "Polygon"]
    return shapely.union_all(shapely.make_valid(np.array(polys, dtype=object)), grid_size=0.01) if polys else Polygon()


def _round(ring):
    """A ring with its corners cut, Chaikin's way but limited to CUT."""
    p = shapely.get_coordinates(ring)[:-1]
    for _ in range(ROUNDS):
        d = np.roll(p, -1, axis=0) - p
        length = np.linalg.norm(d, axis=1, keepdims=True)
        u = d / np.maximum(length, 1e-9)
        c = np.minimum(np.minimum(length, np.roll(length, 1, axis=0)) / 4, CUT)
        p = np.stack([p - np.roll(u, 1, axis=0) * c, p + u * c], axis=1).reshape(-1, 2)
    return p


def _read(package):
    """(kind, level, polygon in S-JTSK) of every surface of the kinds wanted in a package."""
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(package) as z:
        name = next(n for n in z.namelist() if n.endswith(".gpkg"))
        db = sqlite3.connect(z.extract(name, tmp))
        for (table,) in db.execute("select table_name from gpkg_contents").fetchall():
            kind = KINDS.get(table.split("#")[-1][:12])
            if not kind:
                continue
            cols = {r[1] for r in db.execute(f'pragma table_info("{table}")')}
            level = "UrovenUmisteniObjektuZPS" if "UrovenUmisteniObjektuZPS" in cols else "0"
            for blob, lv in db.execute(f'select shape, {level} from "{table}" where shape is not null'):
                g = shapely.from_wkb(_wkb(blob))
                if g is not None and not g.is_empty:
                    yield kind, int(lv or 0), g
        db.close()


def _wkb(blob):
    """The WKB inside a GeoPackage geometry: a header, an optional envelope, then WKB."""
    envelope = (0, 32, 48, 48, 64)[(blob[3] >> 1) & 7]
    return blob[8 + envelope:]


def _get(url, timeout=300):
    req = urllib.request.Request(url, headers={"User-Agent": "streets-of-prague pipeline"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


if __name__ == "__main__":
    download()
    for kind, (levels, geoms) in surfaces().items():
        counts = dict(zip(*(v.tolist() for v in np.unique(levels, return_counts=True))))
        print(f"{kind:9s} {len(geoms):6d} polygons, by level {counts}")
