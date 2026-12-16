"""What the trams' tracks lie in: ballast, grass, or the street's own asphalt or setts.

    uv run --group cover tram_beds.py build praha     # → .cache/layers/praha/beds.json, then the tiles

Where a track has a bed of its own comes from IPR Praha's technical map, in three ways: its
tram beds (tramvajová dráha), which it draws in only some places; its edges of the kind
that runs along a bed between kerbs (TypDopravniStavbyNeboPlochy 9, KERB_KIND) where the bed
itself is left in the carriageway; and a narrow strip the map has as pavement with a track
running along it (Patočkova's ballast between its carriageways is "pavement" in it). What a
bed is made of the map never says, so that comes from IPR's aerial photographs, compared with
the carriageway beside the bed: greener in the infrared photograph is grass, warmer (brown
stone and rusty sleepers against grey asphalt; ballast is often lighter than the asphalt, so
not darkness) or lighter is ballast, and like the street, the street's own paving with the tracks let
into it. The photographs alone can't tell a bed: granite paving round tracks let into the
street (Národní, Korunní) is warmer than its asphalt too.

Every tram track is looked at along its length, in pieces of PIECE metres of a strip CORRIDOR
wide either side of it, together with those beds and strips. Each piece's numbers are evened
out with the pieces round it (SMOOTH) before it is decided, as a few metres of shadow, a tram
or a car over the track would otherwise make it flicker; the crowns of trees over a track
(IPR's surface model) are left out, and a piece in a house's shadow takes the class of the
nearest piece of its bed in the sun (BORROW).

A tile gets (layers.merge_beds), in its `roads`:
  trambed        the technical map's beds and those found between kerbs in the carriageway,
                 which the game keeps its lanes beside
  bed_gravel     the part of those that is ballast (the game lays sleepers and raised rails in
                 it, and edges it with granite)
  bed_grass      grass
  bed_sett       the part of the technical map's beds that is the cobbled street's setts;
                 the rest of a bed is asphalt
  raised_gravel, raised_grass   ballast or grass on a strip the map has as pavement (it
                 stays a pavement's height, with its kerbs)
The photographs are IPR Praha's orthophoto 2024, colour and colour-infrared, 0.25 m a pixel
as ground_cover.py keeps them, and its 2025 surface model (CC BY 4.0, © IPR Praha); the
technical map is DTM kraje – ZPS (CC BY 4.0, © IPR Praha).
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import LineString, Polygon, box

import build_cache
import layers
from dtm import CACHE as DTM_CACHE, _wkb

HERE = Path(__file__).parent
PIECE = 8.0       # m: a piece of track looked at on its own (a whole fraction of the tile)
CORRIDOR = 1.8    # m each side of a track's axis: a double track's two strips meet
BESIDE = (2.6, 7.5)  # m from the axis: the street beside the track it is compared with
SMOOTH = 20.0     # m: a piece's measures are the mean over the pieces this near
BORROW = 60.0     # m: a piece the photographs can't judge (a house's shadow) takes the class
                  # of the nearest judged piece of the same bed or track this near
LEAST = 60        # photo pixels a piece, or the street beside it, needs to be judged
WARMER = 0.07     # red minus blue, as a share of the brightness, over the street's: ballast
LIGHTER = 0.08    # brighter than the street by this, in a bed: grey granite ballast (Vinohradská
                  # below the Museum; light concrete in a bed is rare in Prague)
LIGHT = 0.38      # this bright in the sun is ballast whatever the street beside is (asphalt
                  # comes to 0.2-0.35), unless that street is setts, as light as the stone
# Grass: its NDVI this much over the street's and not below GREEN_ALONE (dry in the summer's
# photographs, but greener than stone; ballast with weeds in it comes about as much over the
# street's, but stays lower), or CLEARLY_GREENER over the street's whatever it is.
GREENER = 0.08
CLEARLY_GREENER = 0.15
GREEN_ALONE = -0.04  # NDVI above which a piece may be grass (alone where no street is beside it)
TOO_BRIGHT = 0.35  # lighter than the street by this: a roof or a canopy over the track
OVER = 1.5        # m above the lowest of a piece: something standing over it, not its ground
LEAST_AREA = 20.0  # m2: smaller bits of a class are left to the street
INSIDE = 2.0      # m of a car road in a bed: cars drive over it there
SLIVER = 2.5      # m: a strip of a bed this narrow, left between its classes and its edge,
                  # is a piece's square or smoothing, not asphalt in the bed
# The technical map's edges of a tram bed between kerbs, in its line set (ZPS_KR): the
# "transport edge" table's kind 9. Seen along Evropská, Bělohorská and Vinohradská's beds,
# 1.5 to 3.6 m from the nearest track; none in Národní, Korunní or Vodičkova, where the
# tracks lie in the street.
EDGE_TABLE = "010000030402"
KERB_KIND = 9
KERBED = 4.0      # m of such an edge within KERB_REACH of a piece: the piece is in a bed
KERB_REACH = 2.5  # m round a piece (the edges lie up to 3.6 m from a track, past the strip)
# A strip the map has as pavement is a bed where a track runs along it for STRIP_TRACK metres
# and most of it (STRIP_SHARE) is within STRIP_NEAR of a track: not a pavement a track crosses.
STRIP_TRACK, STRIP_SHARE, STRIP_NEAR = 20.0, 0.6, 4.5
KERBS = DTM_CACHE / "tram_bed_edges.pkl"


def processing():
    return [build_cache.digest(Path(__file__).read_bytes())]


def _polys(rings_list):
    out = []
    for rings in rings_list or []:
        if len(rings[0]) < 3:
            continue
        g = shapely.make_valid(Polygon(rings[0], [r for r in rings[1:] if len(r) >= 3]))
        out += [p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and p.area > 0]
    return out


def _rings(g, clip):
    g = shapely.make_valid(g.intersection(clip))
    return [[[[round(x, 2), round(y, 2)] for x, y in ring.coords] for ring in (p.exterior, *p.interiors)]
            for p in shapely.get_parts(g) if p.geom_type == "Polygon" and p.area > 0.5]


def kerb_edges():
    """The technical map's edges of tram beds between kerbs on the ground, for all of Prague,
    as WGS84 lines (read from the line set's packages once, kept until they change)."""
    import pickle
    import sqlite3
    import tempfile
    import zipfile
    from pyproj import Transformer
    from dtm_heights import LINES
    packages = sorted(LINES.glob("*.zip"))
    key = [[build_cache.identity(p) for p in packages], EDGE_TABLE, KERB_KIND, build_cache.function_key(kerb_edges)]
    got = build_cache.load_pickle(KERBS, key)
    if got:
        return got["lines"]
    to_wgs = Transformer.from_crs("EPSG:5514", "EPSG:4326", always_xy=True)
    lines = []
    for p in packages:
        with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(p) as z:
            name = next(n for n in z.namelist() if n.endswith(".gpkg"))
            db = sqlite3.connect(z.extract(name, tmp))
            for (table,) in db.execute("select table_name from gpkg_contents").fetchall():
                if table.split("#")[-1][:12] != EDGE_TABLE:
                    continue
                for (blob,) in db.execute(f'select shape from "{table}" where shape is not null and '
                                          f'TypDopravniStavbyNeboPlochy = {KERB_KIND} and coalesce(UrovenUmisteniObjektuZPS, 0) = 0'):
                    g = shapely.from_wkb(_wkb(blob))
                    if g is not None and not g.is_empty:
                        lines.extend(shapely.get_parts(g))
            db.close()
    lines = shapely.transform(np.array(lines, dtype=object), lambda c: np.column_stack(to_wgs.transform(c[:, 0], c[:, 1])))
    KERBS.parent.mkdir(parents=True, exist_ok=True)
    build_cache.atomic(KERBS, pickle.dumps({"key": key, "lines": lines}, protocol=5))
    return lines


def strips_of(t, T):
    """The tile's pavements that are a tram's bed: narrow strips a track runs along."""
    out = []
    if T.is_empty:
        return out
    near = T.buffer(STRIP_NEAR)
    for key in ("pavement", "pavement_asphalt"):
        for p in _polys(t["roads"].get(key)):
            if T.intersection(p).length >= STRIP_TRACK and p.intersection(near).area >= STRIP_SHARE * p.area:
                out.append(p)
    return out


def measures(t, photo, kerbs=None):
    """[(piece, {numbers})] for the tile: the photographs' numbers on each piece of the strip
    along its tram tracks, of its surveyed beds and of the pavements that are beds, and on the
    street beside it; with the beds and the street. `kerbs`: the bed edges (kerb_edges) in the
    tile's metres."""
    tracks = [LineString(r["pts"]) for r in t.get("rails", []) if r["kind"] == "tram" and len(r["pts"]) > 1]
    surveyed = _polys(t["roads"].get("trambed"))
    if not tracks and not surveyed:
        return [], None, None, None
    T = shapely.union_all(tracks) if tracks else LineString()
    corridor = T.buffer(CORRIDOR, cap_style="flat") if tracks else Polygon()
    beds = shapely.union_all(surveyed) if surveyed else Polygon()
    found = strips_of(t, T)
    strips = shapely.union_all(found) if found else Polygon()
    kerbs = kerbs if kerbs is not None and len(kerbs) else None
    kerb_tree = STRtree(kerbs) if kerbs is not None else None
    look = shapely.union_all([corridor, beds, strips])
    setts = shapely.union_all(_polys(t["roads"].get("sett")))
    street = shapely.union_all(_polys(t["roads"].get("road")) + [setts])
    reach = T.buffer(BESIDE[1]) if tracks else beds.buffer(BESIDE[1] - BESIDE[0])
    beside = street.intersection(reach).difference(T.buffer(BESIDE[0]) if tracks else beds).difference(beds)
    rgb, cir, dsm = photo(t, "rgb"), photo(t, "cir"), photo(t, "dsm")
    if rgb is None:
        return [], None, None, None
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    warm = rgb[..., 0] - rgb[..., 2]
    ndvi = (cir[..., 0] - cir[..., 1]) / (cir[..., 0] + cir[..., 1] + 1e-3) if cir is not None else None
    x0, y0, x1, y1 = t["box"]
    res = (x1 - x0) / rgb.shape[1]
    X, Y = np.meshgrid(x0 + (np.arange(rgb.shape[1]) + 0.5) * res, y1 - (np.arange(rgb.shape[0]) + 0.5) * res)
    out = []
    for gx in np.arange(x0, x1, PIECE):
        for gy in np.arange(y0, y1, PIECE):
            cell = box(gx, gy, gx + PIECE, gy + PIECE)
            piece = look.intersection(cell)
            if piece.geom_type not in ("Polygon", "MultiPolygon"):  # (with lines along the cell's edge)
                piece = shapely.union_all([g for g in shapely.get_parts(piece) if g.geom_type == "Polygon"] or [Polygon()])
            if piece.area < 6:
                continue
            m = shapely.contains_xy(piece, X, Y) & (lum > 0.02)
            if dsm is not None and m.any():
                # (Not the crowns of the trees over the track, a pole or a tram: the surface
                # model has them standing over the bed.)
                m &= dsm <= np.percentile(dsm[m], 10) + OVER
            if m.sum() < LEAST:
                continue
            share = lambda g: float(piece.intersection(g).area / piece.area) if not g.is_empty else 0.0
            f = {"n": int(m.sum()), "lum": float(np.median(lum[m])), "warm": float(np.median(warm[m])),
                 "ndvi": float(np.median(ndvi[m])) if ndvi is not None else None,
                 "shade": float(np.mean(lum[m] < 0.25)), "surveyed": share(beds), "strip": share(strips), "kerbed": False}
            if kerb_tree is not None:
                reach_ = piece.buffer(KERB_REACH)
                hits = kerbs[kerb_tree.query(reach_, predicate="intersects")]
                f["kerbed"] = bool(len(hits)) and float(shapely.length(shapely.intersection(hits, reach_)).sum()) >= KERBED
            near = beside.intersection(cell.buffer(6))
            ref = shapely.contains_xy(near, X, Y) & (lum > 0.02)
            if dsm is not None and ref.any():
                ref &= dsm <= np.percentile(dsm[ref], 10) + OVER
            if ref.sum() >= LEAST:
                # (Warmth as a share of the brightness, so that a bed and its street both in a
                # house's shadow compare as they would in the sun.)
                rl = float(np.median(lum[ref]))
                f.update(dlum=f["lum"] - rl, dwarm=f["warm"] / max(f["lum"], 0.05) - float(np.median(warm[ref])) / max(rl, 0.05),
                         rshade=float(np.mean(lum[ref] < 0.25)),
                         rsett=float(near.intersection(setts).area / max(near.area, 1e-6)),
                         dndvi=f["ndvi"] - float(np.median(ndvi[ref])) if ndvi is not None else None)
            out.append((piece, f))
    return out, beds, strips, street


def _usable(f):
    """Whether a piece's numbers say what it is: not a roof or a canopy over the track, and in
    the sun."""
    if f.get("dlum", 0) > TOO_BRIGHT:
        return False
    # (In a house's shadow ballast and asphalt are both as dark and blue: nothing to tell,
    # even with the street beside in the shadow too.)
    return f["shade"] <= 0.5


def decide(pieces):
    """Each piece's class: "gravel", "grass" or None (the street's own paving), its measures
    first evened out with the pieces round it."""
    if not pieces:
        return []
    centres = np.array([[p.centroid.x, p.centroid.y] for p, _ in pieces])
    out = []
    for k, (piece, f) in enumerate(pieces):
        near = np.where(np.hypot(*(centres - centres[k]).T) <= SMOOTH)[0]
        if not _usable(f):
            near = near[near != k]  # (its own numbers say nothing; the pieces round it decide)
        usable = [pieces[n][1] for n in near if _usable(pieces[n][1])]
        compared = [g for g in usable if "dwarm" in g]
        if compared:
            w = np.array([g["n"] for g in compared], float)
            dwarm = float(np.average([g["dwarm"] for g in compared], weights=w))
            dlum = float(np.average([g["dlum"] for g in compared], weights=w))
            sunny = [g for g in compared if g["shade"] <= 0.5 and g.get("rsett", 0) < 0.5]
            light = bool(sunny) and float(np.average([g["lum"] for g in sunny], weights=[g["n"] for g in sunny])) >= LIGHT
            greens = [(g["dndvi"], g["n"]) for g in compared if g.get("dndvi") is not None]
            dndvi = float(np.average([v for v, _ in greens], weights=[n for _, n in greens])) if greens else 0.0
            ndvi = float(np.average([g["ndvi"] for g in compared if g.get("dndvi") is not None],
                                    weights=[n for _, n in greens])) if greens else -1.0
            grass = dndvi >= GREENER and ndvi >= GREEN_ALONE or dndvi >= CLEARLY_GREENER
            cls = "grass" if grass else "gravel" if dwarm >= WARMER or dlum >= LIGHTER or light else None
        elif usable:
            # Nothing paved beside it: a bed through a park or along its own way.
            greens = [g["ndvi"] for g in usable if g["ndvi"] is not None]
            cls = "grass" if greens and np.median(greens) >= GREEN_ALONE else "gravel"
        else:
            cls = UNJUDGED
        out.append(cls)
    # A piece in deep shadow is as dark and blue as asphalt whatever it is: it is what the
    # same bed or track is nearest it in the sun.
    shapes = [p for p, _ in pieces]
    joined = shapely.get_parts(shapely.union_all([p.buffer(0.3) for p in shapes]))
    group = STRtree(joined).query(shapely.points(centres), predicate="within")
    of = dict(zip(group[0], group[1]))
    judged = [k for k, c in enumerate(out) if c is not UNJUDGED]
    for k, c in enumerate(out):
        if c is not UNJUDGED:
            continue
        near = [(np.hypot(*(centres[n] - centres[k])), n) for n in judged if of.get(n) == of.get(k)]
        near = [x for x in near if x[0] <= BORROW]
        out[k] = out[min(near)[1]] if near else None
    return out


UNJUDGED = object()


def _shape(parts):
    g = shapely.union_all(parts).buffer(0.6, join_style="mitre").buffer(-0.6, join_style="mitre")
    return shapely.union_all([p for p in shapely.get_parts(g) if p.area >= LEAST_AREA] or [Polygon()])


def crossings(t, bed):
    """Where cars drive over a tram's bed (Legerova across the bed at Vinohradská): the
    street's width along every car road that runs through the bed for INSIDE metres, at
    any angle. That is asphalt, whatever the bed is either side of it."""
    out = []
    if bed.is_empty:
        return Polygon()
    for d in t.get("drive", []):
        line = LineString(d["pts"])
        if len(d["pts"]) < 2 or line.intersection(bed).length < INSIDE:
            continue
        half = float(d["width"]) / 2 if d.get("width") else 1.6 * int(d["lanes"]) if d.get("lanes") else 3.5
        out.append(line.buffer(max(half, 3.0) + 0.5, cap_style="flat"))  # (and its gutters)
    return shapely.union_all(out) if out else Polygon()


def fit(shapes, bed):
    """The classes cut to the bed the game draws, its edges theirs: the pieces' squares and
    their smoothing otherwise leave strips of the bed uncovered (drawn as asphalt, teeth along
    a lawn) and bits of lawn on the road. A strip of the bed narrower than SLIVER, or smaller
    than LEAST_AREA, goes to the class it shares the longest edge with."""
    if bed.is_empty or not shapes:
        return shapes
    polygonal = lambda g: shapely.union_all([p for p in shapely.get_parts(shapely.make_valid(g)) if p.geom_type == "Polygon"] or [Polygon()])
    shapes = {cls: polygonal(g.intersection(bed)) for cls, g in shapes.items()}
    left = bed.difference(shapely.union_all(list(shapes.values())))
    for part in shapely.get_parts(left):
        if part.geom_type != "Polygon" or not (part.area < LEAST_AREA or part.buffer(-SLIVER / 2).is_empty):
            continue
        edge = part.boundary.buffer(0.05)
        touch = {cls: g.boundary.intersection(edge).length for cls, g in shapes.items() if not g.is_empty}
        if touch and max(touch.values()) > 0:
            cls = max(touch, key=touch.get)
            shapes[cls] = polygonal(shapes[cls].union(part))
    return {cls: shapely.union_all([p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and p.area > 0.5] or [Polygon()])
            for cls, g in shapes.items()}


def tile_beds(t, photo, kerbs=None):
    """{"trambed": the beds to add, "bed_gravel", "bed_grass", "bed_sett", "raised_gravel",
    "raised_grass": [rings]} for a tile."""
    pieces, beds, strips, street = measures(t, photo, kerbs)
    if not pieces:
        return {}
    classes = decide(pieces)
    clip = box(*t["box"])
    found = {}
    for (piece, f), cls in zip(pieces, classes):
        # Only in a bed: the survey's, one between the map's bed edges, or a strip of pavement
        # along the track. Elsewhere the tracks lie in the street, whatever the photographs say.
        if cls is None or not (f["surveyed"] > 0.5 or f["strip"] > 0.5 or f["kerbed"]):
            continue
        found.setdefault(cls, []).append(piece)
    out = {}
    shapes = {cls: _shape(parts) for cls, parts in found.items()}
    if "grass" in shapes and "gravel" in shapes:
        shapes["gravel"] = shapes["gravel"].difference(shapes["grass"])
    # On a strip of pavement the bed stays as high as the pavement, its kerbs the pavement's;
    # the rest lies in the carriageway, as low as the street.
    for cls, g in shapes.items():
        up = g.intersection(strips) if not strips.is_empty else Polygon()
        down = g.difference(strips) if not strips.is_empty else g
        if up.area >= LEAST_AREA:
            out[f"raised_{cls}"] = _rings(_shape([up]), clip)
        shapes[cls] = _shape([down]) if down.area >= LEAST_AREA else Polygon()
    every = shapely.union_all(list(shapes.values())) if shapes else Polygon()
    new = every.difference(beds) if not beds.is_empty else every
    new = shapely.union_all([p for p in shapely.get_parts(new) if p.area >= LEAST_AREA] or [Polygon()])
    if not new.is_empty:
        out["trambed"] = _rings(new, clip)
    shapes = fit(shapes, shapely.union_all([beds, new]))
    across = crossings(t, shapely.union_all([beds, new]))
    if not across.is_empty:
        shapes = {cls: shapely.union_all([p for p in shapely.get_parts(g.difference(across)) if p.geom_type == "Polygon" and p.area >= 1] or [Polygon()])
                  for cls, g in shapes.items()}
    for cls, g in shapes.items():
        if not g.is_empty:
            out[f"bed_{cls}"] = _rings(g, clip)
    # The survey's beds that are neither: the street's own paving, setts where they meet setts.
    rest = beds.difference(every) if not beds.is_empty else Polygon()
    setts = shapely.union_all(_polys(t["roads"].get("sett")))
    if not rest.is_empty and not setts.is_empty:
        cobbled = [p for p in shapely.get_parts(rest) if p.boundary.intersection(setts.buffer(0.5)).length
                   > p.boundary.intersection(street.difference(setts).buffer(0.5)).length]
        if cobbled:
            out["bed_sett"] = _rings(shapely.union_all(cobbled), clip)
    return {k: v for k, v in out.items() if v}


def _photo(area):
    import ground_cover as gc

    def photo(t, kind):
        if kind == "dsm":
            return gc.ipr_dsm(area, t, gc.RES) if gc.IPR_DSM.exists() else None
        try:
            return gc.photo(gc.RGB if kind == "rgb" else gc.CIR, kind, area, t, gc.RES)
        except Exception as e:  # (outside the infrared pictures, or IPR's server down)
            if kind == "rgb":
                raise
            print(f"  {t['i']}_{t['j']}: no infrared photograph ({e})", flush=True)
            return None
    return photo


_kerbs = None


def local_kerbs(crs, bounds):
    """The bed edges within a box of the area's metres, in those metres."""
    global _kerbs
    from pyproj import Transformer
    if _kerbs is None:
        lines = kerb_edges()
        _kerbs = (lines, STRtree(lines), Transformer.from_crs("EPSG:4326", crs, always_xy=True),
                  Transformer.from_crs(crs, "EPSG:4326", always_xy=True))
    lines, tree, to_local, to_wgs = _kerbs
    x0, y0, x1, y1 = bounds
    lon, lat = to_wgs.transform([x0, x1, x0, x1], [y0, y0, y1, y1])
    hits = lines[tree.query(box(min(lon), min(lat), max(lon), max(lat)), predicate="intersects")]
    return shapely.transform(hits, lambda c: np.column_stack(to_local.transform(c[:, 0], c[:, 1]))) if len(hits) else hits


def _job(job):
    area, crs, raw = job
    t = json.loads(raw)
    x0, y0, x1, y1 = t["box"]
    return t["i"], t["j"], tile_beds(t, _photo(area), local_kerbs(crs, (x0 - 10, y0 - 10, x1 + 10, y1 + 10)))


def build(area, jobs=6, only=None):
    from concurrent.futures import ProcessPoolExecutor
    meta = layers.read_meta(area)
    if not meta:
        raise SystemExit(f"{area}: run build_tiles.py {area} first")
    started = time.time()
    work = []
    for i, j, t in layers.tiles(area, meta):
        if only and (i, j) not in only:
            continue
        if any(r["kind"] == "tram" for r in t.get("rails", [])) or t["roads"].get("trambed"):
            work.append((area, meta["crs"], layers.dumps({k: t[k] for k in ("i", "j", "box", "roads", "areas", "rails", "drive") if k in t})))
    print(f"{area}: {len(work)} tiles with tram tracks or beds", flush=True)
    print(f"{area}: {len(kerb_edges())} edges of tram beds in the technical map", flush=True)
    before = (layers.read_layer(area, "beds") or {}).get("tiles", {}) if only else {}
    tiles, counts = dict(before), {}
    with ProcessPoolExecutor(jobs) as pool:
        for n, (i, j, got) in enumerate(pool.map(_job, work, chunksize=2)):
            tiles.pop(f"{i}_{j}", None)
            if got:
                tiles[f"{i}_{j}"] = got
            for k, v in got.items():
                counts[k] = counts.get(k, 0) + sum(Polygon(r[0]).area for r in v)
            if n % 100 == 99:
                print(f"  {n + 1}/{len(work)} in {time.time() - started:.0f} s", flush=True)
    layers.write_layer(area, "beds", {"tile": meta["tile"], "tiles": tiles, "processing": processing(), "sources": {}})
    print(f"{area}: " + ", ".join(f"{k} {v / 1e4:.1f} ha" for k, v in sorted(counts.items())) + f", {time.time() - started:.0f} s")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("area", choices=("ujezd", "centrum", "praha"))
    ap.add_argument("tiles", nargs="*", type=int, metavar="I0 I1 J0 J1", help="only these tiles (a trial; the rest stay as they are)")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--no-assemble", action="store_true", help="leave the game's tiles alone")
    args = ap.parse_args()
    only = None
    if args.tiles:
        i0, i1, j0, j1 = args.tiles
        only = {(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)}
    build(args.area, args.jobs, only)
    if not args.no_assemble:
        layers.assemble(args.area)


if __name__ == "__main__":
    main()
