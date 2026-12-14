"""The tile pass of the terrain (docs/terrain-tin-plan.md, "The move off the lattice"):
each tile's ground as a triangulated mesh fitted to a surface every 0.5 m, written as
tiles/<k>.tin.bin.gz beside the lattice. The game draws the ground from it wherever a
tile has one.

    uv run tin_tiles.py ujezd [--data ../public/data] [--no-lidar] [--tiles i_j,…] [--jobs N]

The target and the tiles are made in --jobs processes side by side (all cores but one
by default), each taking blocks of BLOCK tiles.

Run it on a built map whose terrain came from `ipr_terrain.py --tin` (the city pass: the
walls' outlines with straight tops, which the mesh keeps as breaklines). Per tile:

1. scripts/tin-target.mjs reads the built tile through the game's own sampler, so the
   city pass comes as the game draws it: every 0.5 m the height on its own side of each
   step, the side, whether it is paved, and the steps' outlines with each side's height.
2. The surface (`surface`):
   - water flat at its level, and pads (the flat terraces at bridge ends) flat at theirs;
     the ground over a railway tunnel's mouth (a terrace with "cover") the city pass's;
   - paved ground the 2023 LiDAR as it is; within NEAR m of it on unpaved ground the
     LiDAR smoothed over SMOOTH m (as it is, the grass and hedges beside a street came
     out in scribbles). Without the LiDAR (`--no-lidar`) the city pass's streets;
   - open ground IPR's dense terrain model, its own triangles, from NEAR + BLEND m off
     paved ground, blending between; and within STEEP_NEAR m of a face the LiDAR has and
     the city pass hasn't (Smetanovo nábřeží's quay wall, a ramp on the lattice), IPR's
     dense model on paved ground too: it has the wall's top along a straight breakline,
     where the LiDAR's 1 m cells make a sawtooth of it;
   - where the LiDAR is more than AGREE m off the city pass (wholly from twice that) and
     IPR's dense model doesn't bear it out, the city pass: a hole in the scan (4 m deep on
     Československého exilu). And the city pass, whatever the dense model says, on each
     patch where the two are more than AGREE m apart that reaches a face in the LiDAR
     across the middle of a car street, or of any street or path within BRIDGE_NEAR m of
     a bridge or of any way near a tunnel's mouth (MOUTH: the face over the portal, the
     walls and plants beside Thámova's forecourt in the scan, which ramped the paving up
     to it), out to HELD_REACH m from the face: a wall both models have, which OSM
     draws a street across (Sekaninova), and the ground under a deck where OSM ends a
     bridge short of its abutment (the ends of Hlávkův most, Čechův most and 5. května
     over Hvězdova came out 3–4.5 m below their decks). A patch with no such face is the
     city pass's own mistake and keeps the LiDAR (a pit 2 m deep in Národní). Divadelní,
     down its cutting to the car park, has its walls beside the street, not across it,
     but the dense model hasn't the cutting either, so the first rule gives it the city
     pass's ground, as on the lattice (which has the LiDAR's road down to the underpass
     since November 2026: dtm_heights._scan_streets). A patch is held the same way, face or not, where a
     car street's middle has the city pass more than ALOFT m over the LiDAR away from
     tunnels (a deck the map calls ground; its patch out to ALOFT_REACH m, the slip roads
     coming down off it), and within LANDING m of where a bridge's way
     comes down onto a way on the ground (the decks are the city pass's); a held patch is
     the city pass off paved ground too, but only on the ways themselves (their paved
     footprint, and a car street's whole carriageway) or where the LiDAR and the dense
     model disagree: off the ways, where the two agree, the lattice's 4 m was all that was
     wrong (the tram's walled ramp by Mezi Vodami came out as a mound held from the paths
     beside and under it). A patch reaches only so far from its seed, along the ground
     where the two part, and a tile near a deck the map calls ground reads that far round
     itself, so neighbours hold the same at their seam (`held_patches`). And a car street's carriageway (from kerb to
     kerb, not under decks or in tunnels) is the city pass plus the LiDAR's small offsets
     from it, smoothed over ROAD_SMOOTH m along the road; where the LiDAR is more than
     AGREE m off and IPR's dense model bears it out, the LiDAR (the city pass wrong, Pod
     Stárkou), and where the dense model doesn't, the road round it (a bank or a ramp
     beside the road inside OSM's width); a stretch more than ROAD_FAR m off along the
     road is left to the rules above;
   - within PUSH m of a wall, on each side, what the rules above give PUSH m out on that
     side, square to the wall: its top and its foot level up to it, and its face is the
     breakline's (`wall_sides`). The lattice smeared a wall over its 4 m: the foot of the
     tram's ramp by Mezi Vodami stood 2–3 m up the face, and the mesh made a wavy grass
     bank of it. Where that reading doesn't bear the wall out (a side whose label isn't
     the outline's there, a terrace narrower than PUSH, water, a flat terrace, a step
     the other way or none), the city pass within NEAR m of the wall, blending over
     BLEND m, as before. Never on paved ground, whose height is the road model's and
     the LiDAR's, nor on a wall's street side (paved ground within about PUSH[0] m of
     it), which keeps its heights, outline and ground alike, while the other side takes
     its reads: moving the ground there and not the outline left a 2.5 m step along
     nábřeží Kapitána Jaroše (December 2026). Fading out within EDGE m of the tile's edge: the sides' labels are
     each tile's own, so two tiles judged the same wall apart and broke the ground at
     their seam by metres (December 2026);
3. The breaklines: the walls' outlines with each side's height (those of step 2's
   reading where it bore the wall out, on the sides away from a street and from the
   tile's edge as there, else the lattice's). Step 2's reading bears out a wall the
   lattice has and never makes one: an outline flat in the target stays flat. A street
   side keeps its height unless the lattice smeared it more than STREET_SMEAR m up the
   face, where it takes the street's STREET_OUT m out. A point whose side stands more
   than STREET_SMEAR m off its neighbours' along the outline (FILL_RUN m either way, the
   same label) takes theirs (`lone_jumps`). An outline whose sides are less than
   STEP_REAL m apart (a terrace's edge along a kerb, not a wall), or were in the target,
   takes the surface's height on both, or at a corner it shares with a wall the wall's
   height on the side they share; the survey's kerbs with the surface's height on both
   sides (raised kerbs wait for a gameplay pass). A footway's cutting under a tram's own
   deck (structures.cuttings) has its floor from the LiDAR and a line along the top and
   the foot of each face, as kerbs (`path_cuttings`).
4. `tin.build` fits the mesh, TOL m on paved ground and LOOSE m elsewhere, and
   `tin.write` writes the tile's file (its format is there).

The surfaces are kept in .cache/tin/<map>/surface for looking at. The mesh files go
straight into the assembled map and index.json lists them under `tin`; the map's own
assembly (layers.assemble) doesn't know them yet, so run this again after it.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import shutil
import subprocess
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import warnings

import numpy as np
import shapely
import shapely.ops
from pyproj import Transformer
from pyproj.aoi import AreaOfInterest
from pyproj.enums import TransformDirection
from scipy.ndimage import (binary_dilation, distance_transform_edt, gaussian_filter, generate_binary_structure,
                           map_coordinates, maximum_filter, maximum_filter1d, median_filter, minimum_filter,
                           minimum_filter1d)
from scipy.spatial import cKDTree

import build_cache
import tin_record
import dtm_heights
import ipr_lidar
import ipr_terrain
import road_model
import rail_reach
import rail_ribbons
import road_ribbons
import tram_ribbons
import tin
from ipr_buildings import krovak_to_local, sheet, sheet_name
from osm_area import AREAS, OUT

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WATER = 1
NEAR = 2.0  # m: from paved ground (the LiDAR) and from a wall (the city pass)
BLEND = 2.0  # m over which each gives way to what is further out
SMOOTH = 1.5  # m: the Gaussian over the LiDAR on unpaved ground
PUSH = (2.0, 3.0, 4.0, 5.0, 6.0)  # m out from a wall's outline, either side: where its top's and its foot's heights are read, the top's highest and the foot's lowest (`wall_sides`)
FILL_RUN = 2.0  # m along an outline: its wall's heights are a median over this, and gaps this long are filled (`wall_sides`)
OUTLINE_EVERY = 0.25  # m between an outline's points (tin-target.mjs's LINE)
LEVEL = 0.5  # m between a side's two outer reads, at most: further out the ground is level, a wall's top or foot, not a bank's slope (`wall_sides`)
STRAY = (1.0, 0.5)  # a wall side's read this far off the lattice's, in m or as a share of its step, whichever is more, is wrong (`wall_sides`)
SMEAR = (0.2, 0.5)  # m off a wall side's height, near the wall: the ground there gives way to it, wholly from the second
EDGE = (6.0, 10.0)  # m from the tile's edge: `wall_sides` changes nothing nearer than the first, wholly from the second
# Beside the ground over a railway tunnel's mouth (a terrace with "cover", held at the city
# pass's), the unpaved ground is the city pass's too, which has the hill carry on from it
# (dtm_heights.MOUTH_BESIDE): the LiDAR's cutting between Libeň's two bores was a pit 5 m
# deep with a wall round it, and its few decimetres off the strip a crack along its sides.
COVER_NEAR = 6.0  # m
STEP_REAL = 0.3  # m between an outline's two sides: less, and it is no wall
STREET_OUT, STREET_SMEAR = 0.75, 1.0  # m: a street side's outline takes the ground this far out where it is this far off it
PAD = 40  # samples read past the tile for the smoothing and the held patches (HELD_REACH and some; ALOFT_REACH more where one may reach, `aloft_wide`), so neighbours come out alike
STEEP = 1.0  # m: the LiDAR rising this much within a metre is a wall's face (one the city pass has no outline for)
STEEP_NEAR = 1.5  # m round such a face where IPR's dense model takes over from the LiDAR
AGREE = 0.5  # m: the LiDAR further than this from the city pass (and IPR's dense model) gives way, wholly from twice it
ROAD_SMOOTH = 2.0  # m: the Gaussian along a carriageway over how far the LiDAR is off the city pass
ROAD_FAR = 2.5  # m: the LiDAR further than this off the city pass along a carriageway is left to the other rules
ROAD_RAMP = 12.0  # m past a bridge's landing over which a carriageway comes back to the city pass
HELD_GROW = 1.0  # m round where it gives way that it does so too, so the change lies where the two agree
BRIDGE_NEAR = 8.0  # m round the map's bridges where a face in the LiDAR holds the city pass (both models are bare earth)
HELD_REACH = 15.0  # m from such a face (or one across a car street) that the patch it holds reaches
ALOFT = 3.0  # m: the city pass this far over the LiDAR on a car street's middle is a deck the map calls ground
TUNNEL_NEAR = 15.0  # m round a tunnel where it is not: the ramp down to the portal, in its cutting
ALOFT_REACH = 60.0  # m from such a middle that its patch reaches: the slip roads coming down off it
ABUTMENT = dtm_heights.IPR_ABUTMENT  # m of a deck on IPR's bridge from its end that the ground under it is the lattice's
LANDING = 6.0  # m round where a bridge's way comes down onto a way on the ground: the city pass, to meet the deck
DECK_EDGE = 1.0  # m past a deck way's width that it still lies over the ground (its parapets and edges)
RAIL_DECK = 5.0  # m: a track's deck, where the map gives no width
MOUTH = 20.0  # m round where a tunnel's way meets a way on the ground: a face in the LiDAR across a way's middle there holds the city pass
MIDDLE = 1.0  # m either side of a street's line: a face there crosses it (one further out runs beside it)
FOOT_EDGE = 1.0  # m past a car street's kerbs (a path's MIDDLE) that a held patch still holds where both models agree
KERB = "010000030402"  # the survey's kerb (DTM ZPS, set 3)
KERB_EVERY = 0.5  # m between the points taken along a kerb
KERB_CLEAR = 0.5  # m: a kerb this near a step's outline is the outline's
KERB_LEAST = 1.0  # m: shorter pieces of kerb are left out
TOL, LOOSE = 0.10, 0.25


def local_crs(area: str) -> str:
    w, s, e, n = AREAS[area]
    return f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m"


class LocalToKrovak:
    """The game's local metres → S-JTSK, the reverse of ipr_buildings.krovak_to_local."""

    def __init__(self, local):
        self.to_wgs = Transformer.from_crs(local, "EPSG:4326", always_xy=True)
        self.wgs_krovak = Transformer.from_crs("EPSG:5514", "EPSG:4326", always_xy=True,
                                               area_of_interest=AreaOfInterest(14.2, 49.9, 14.8, 50.2))

    def transform(self, x, y):
        lon, lat = self.to_wgs.transform(x, y)
        return self.wgs_krovak.transform(lon, lat, direction=TransformDirection.INVERSE)


class DenseSheets:
    """IPR's dense terrain model (its Shapefile sheets), each sheet's triangles in local
    metres once it's asked for; the last KEEP sheets asked for are kept (a city's don't
    fit in memory in every process)."""

    KEEP = 12

    def __init__(self, local):
        self.to_local = krovak_to_local(local)
        self.to_krovak = LocalToKrovak(local)
        self.sheets: OrderedDict[str, tuple[np.ndarray, np.ndarray] | None] = OrderedDict()

    def names(self, box, margin=5.0):
        x0, y0, x1, y1 = box
        xs = np.linspace(x0 - margin, x1 + margin, 6)
        ys = np.linspace(y0 - margin, y1 + margin, 6)
        X, Y = np.meshgrid(xs, ys)
        kx, ky = self.to_krovak.transform(X.ravel(), Y.ravel())
        return sorted({n for n in (sheet_name(*sheet(a, b)) for a, b in zip(kx, ky)) if n})

    def sheet(self, name):
        if name in self.sheets:
            self.sheets.move_to_end(name)
        else:
            while len(self.sheets) >= self.KEEP:
                self.sheets.popitem(last=False)
            path = ipr_terrain.CACHE / f"TER_{name}_shp.zip"
            if not path.exists():
                print(f"  (no dense sheet {path.name})")
                self.sheets[name] = None
            else:
                t = ipr_terrain.shp_triangles(path)
                lx, ly = self.to_local.transform(t[:, :, 0].ravel(), t[:, :, 1].ravel())
                t = np.stack([np.reshape(lx, t.shape[:2]), np.reshape(ly, t.shape[:2]), t[:, :, 2]], axis=2)
                lo, hi = t[:, :, :2].min(1), t[:, :, :2].max(1)
                self.sheets[name] = (t, np.c_[lo, hi])
        return self.sheets[name]

    def heights(self, box, nx, ny, g):
        """The model's height at each sample of the tile's grid, NaN where it has none."""
        x0, y0, x1, y1 = box
        grid = np.full((ny, nx), np.nan)
        for name in self.names(box):
            got = self.sheet(name)
            if got is None:
                continue
            t, bb = got
            sel = (bb[:, 2] >= x0 - 1) & (bb[:, 0] <= x1 + 1) & (bb[:, 3] >= y0 - 1) & (bb[:, 1] <= y1 + 1)
            if sel.any():
                ipr_terrain.rasterise(t[sel], x0, y0, nx, ny, g, grid)
        return grid


def kerb_lines(area: str, local: str):
    """The survey's kerbs round the area, in local metres: a list of (n, 2) arrays."""
    packages = sorted(dtm_heights.LINES.glob("*.zip"))
    cache = HERE / ".cache" / "tin" / f"kerbs-{area}.pkl"
    key = [1, [build_cache.identity(p) for p in packages], list(AREAS[area]), KERB, build_cache.function_key(kerb_lines)]
    got = build_cache.load_pickle(cache, key)
    if got:
        return got["lines"]
    to_krovak = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)
    w, s, e, n = AREAS[area]
    cx, cy = to_krovak.transform([w, w, e, e], [s, n, s, n])
    box = (min(cx) - 60, min(cy) - 60, max(cx) + 60, max(cy) + 60)
    to_local = krovak_to_local(local)
    lines = []
    for p in packages:
        for _, level, blob in dtm_heights._tables(p, {KERB: "kerb"}):
            g = dtm_heights._inside(blob, box) if level == 0 else None
            if g is None:
                continue
            for part in shapely.get_parts(g):
                c = shapely.get_coordinates(part)
                if len(c) >= 2:
                    lx, ly = to_local.transform(c[:, 0], c[:, 1])
                    lines.append(np.c_[lx, ly])
    import pickle
    cache.parent.mkdir(parents=True, exist_ok=True)
    build_cache.atomic(cache, pickle.dumps({"key": key, "lines": lines}, protocol=5))
    return lines


class Kerbs:
    """The area's kerbs with each line's box, to pick a tile's without looking at them all."""

    def __init__(self, lines):
        self.lines = lines
        self.box = np.array([[c[:, 0].min(), c[:, 1].min(), c[:, 0].max(), c[:, 1].max()] for c in lines]).reshape(-1, 4)

    def near(self, box):
        """The lines whose box reaches the tile's, in their order."""
        x0, y0, x1, y1 = box
        b = self.box
        return [self.lines[n] for n in np.nonzero((b[:, 2] >= x0) & (b[:, 0] <= x1) & (b[:, 3] >= y0) & (b[:, 1] <= y1))[0]]


def read_target(tdir: Path, k: str):
    f = tdir / f"{k}.json"
    if not f.exists():
        return None
    meta = json.loads(f.read_text(encoding="utf-8"))
    nx, ny = meta["nx"], meta["ny"]
    raw = (tdir / f"{k}.grid.bin").read_bytes()
    h = np.frombuffer(raw, np.float32, nx * ny).reshape(ny, nx).astype(float)
    side = np.frombuffer(raw, np.uint8, nx * ny, offset=4 * nx * ny).reshape(ny, nx)
    paved = np.frombuffer(raw, np.uint8, nx * ny, offset=5 * nx * ny).reshape(ny, nx).astype(bool)
    lines = np.frombuffer((tdir / f"{k}.lines.bin").read_bytes(), np.float32).reshape(-1, 6).astype(float)
    return dict(meta=meta, raw=raw, h=h, side=side, paved=paved, lines=lines)


def padded(targets, meta, field, pad):
    """A field of the tile's target (`paved`, `h`) with `pad` samples round it from its
    neighbours, placed by their boxes (an area's last row and column of tiles are
    narrower); False or NaN where there is no neighbour."""
    nx, ny, g = meta["nx"], meta["ny"], meta["grid"]
    x0, y0 = meta["box"][:2]
    flag = targets(meta["i"], meta["j"])[field].dtype == bool
    out = np.zeros((ny + 2 * pad, nx + 2 * pad), bool) if flag else np.full((ny + 2 * pad, nx + 2 * pad), np.nan)
    # (The tile itself last: its own values on the rows it shares with a neighbour.)
    for di, dj in sorted(((a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)), key=lambda d: d == (0, 0)):
        n = targets(meta["i"] + di, meta["j"] + dj)
        if n is None:
            continue
        c0 = int(round((n["meta"]["box"][0] - x0) / g)) + pad
        r0 = int(round((n["meta"]["box"][1] - y0) / g)) + pad
        a = n[field]
        rs, cs = max(0, -r0), max(0, -c0)
        re, ce = min(a.shape[0], out.shape[0] - r0), min(a.shape[1], out.shape[1] - c0)
        if re > rs and ce > cs:
            if flag:
                out[r0 + rs:r0 + re, c0 + cs:c0 + ce] |= a[rs:re, cs:ce]
            else:
                out[r0 + rs:r0 + re, c0 + cs:c0 + ce] = a[rs:re, cs:ce]
    return out


def level_parts(line, spans, deck):
    """An edge's line cut into its stretches at each level: `spans` its `levels` (the
    distance along it where each starts, and the level), as [(line, level)]. A deck with no
    `levels` is all at its level."""
    if len(spans) < 2:
        return [(line, spans[0][1] if spans else int(deck))]
    from shapely.ops import substring
    out = []
    for (start, level), (end, _) in zip(spans, list(spans[1:]) + [[line.length, None]]):
        start, end = max(0.0, float(start)), min(line.length, float(end))
        if end - start > 0.01:
            out.append((substring(line, start, end), level))
    return out


def held_ground(tile_of, i, j):
    """Where the city pass is held (`surface`), round tile (i, j), as prepared shapely
    geometries (each None where there is none). `tile_of(key)` gives a tile's JSON or None.
    - "middles": where a face in the LiDAR holds it: the middles of the car streets on
      the ground, those of every street and path within BRIDGE_NEAR m of one of the
      map's bridges, and those of every way, a tunnel's too, within MOUTH m of a tunnel's
      mouth (the face over the portal: dtm_heights.FACE_RISE), each MIDDLE m either side
      of its line;
    - "cars": the car streets' middles alone (the carriageways' rule);
    - "aloft": those further than TUNNEL_NEAR m from a tunnel (ALOFT);
    - "landings": the ways' middles within LANDING m of where a bridge's way comes down
      onto a way on the ground, across all lanes at a transition inside an edge (not
      one over an underpass's cutting);
    - "carriage": the car streets' carriageways on the ground, kerb to kerb (the survey's
      kerbs where the map measured them, else half the width either side);
    - "footprint": what the ways on the ground are, FOOT_EDGE m past a car street's kerbs
      and a path's MIDDLE (a path's width in the map is often its pavement's, walls and
      banks beside it included); not tunnels: the ground over one isn't the way;
    - "decks": what lies over a street under one: the map's bridges' outlines, and the
      ways on decks (streets, paths and tracks with `bridge` or a level) out to DECK_EDGE
      past their width, for a flyover with no outline (the Barrandov bridge's slip roads);
    - "road_carriage": the same, without the stretches of an edge on a deck (its `levels`),
      for the road model;
    - "joins" (not a geometry): where a car street comes off a deck onto the ground, as
      (x, y), for the road model to keep its decks' ends meeting the ground;
    - "car_lines" (not a geometry): the car streets' stretches on the ground, as (points, kerb left,
      kerb right, width), for the road model to measure its changes along."""
    bridges, tunnels, cars, ways, sides, span_landings, bores, feet = [], [], [], [], [], [], [], []
    abutments = []  # the first metres of a deck on IPR's bridge, under it (see held_patches)
    cut_decks, cut_rails, paths = [], [], []  # a track's own deck over a footway's cutting (structures.cuttings)
    overs, car_lines, road_sides, joins = [], [], [], []
    car_deck, car_ground = set(), set()
    on_deck, on_ground, at = set(), set(), {}
    in_tunnel = set()
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            tj = tile_of(f"{i + a}_{j + b}")
            if not tj:
                continue
            for r in (tj.get("deckRails") or []) + (tj.get("bridgeTracks") or []):
                if len(r.get("pts") or []) >= 2:
                    overs.append(shapely.LineString(r["pts"]).buffer(RAIL_DECK / 2 + DECK_EDGE, cap_style="flat"))
                    if r.get("cut"):
                        cut_decks.append(shapely.LineString(r["pts"]).buffer(RAIL_DECK / 2 + DECK_EDGE))
                        cut_rails.append(shapely.LineString(r["pts"]))
            for s in tj.get("structures") or []:
                if s.get("kind") in ("bridge", "tunnel"):
                    polys = [shapely.Polygon(p[0], p[1:]) for p in s["polys"] if len(p[0]) >= 3]
                    (bridges if s["kind"] == "bridge" else tunnels).extend(polys)
            for kind in ("drive", "walk"):
                for e in tj.get(kind) or []:
                    if len(e["pts"]) >= 2 and (e.get("tunnel") or (e.get("level") or 0) < 0):
                        bores.append(shapely.LineString(e["pts"]))
                        for node, p in ((e.get("u"), e["pts"][0]), (e.get("v"), e["pts"][-1])):
                            if node is not None:
                                in_tunnel.add(node)
                                at[node] = p
                    if len(e["pts"]) < 2 or (e.get("level") or 0) < 0:
                        continue
                    line = shapely.LineString(e["pts"])
                    ways.append(line)
                    if kind == "walk" and not e.get("bridge") and not e.get("level"):
                        paths.append((line, e.get("width") or 3.0))
                    deck = bool(e.get("bridge") or e.get("level"))
                    spans = e.get("levels") or [[0, e.get("level") or int(bool(e.get("bridge")))]]
                    # Each stretch on its own: an edge that rises onto a deck partway
                    # (5. května over Kongresová, `levels` [[0, 0], [279, 1]]) is a deck
                    # from there on, not a street on the ground all along.
                    parts = level_parts(line, spans, deck)
                    for part, level in parts:
                        if level > 0:
                            overs.append(part.buffer((e.get("width") or 6.0) / 2 + DECK_EDGE, cap_style="flat"))
                    for node, p, level in ((e.get("u"), e["pts"][0], spans[0][1]), (e.get("v"), e["pts"][-1], spans[-1][1])):
                        if node is not None and not e.get("tunnel"):
                            if level >= 0:
                                (on_deck if level > 0 else on_ground).add(node)
                                if kind == "drive":
                                    (car_deck if level > 0 else car_ground).add(node)
                            at[node] = p
                    support = line.buffer(MIDDLE, cap_style="flat")
                    w = e.get("width") or 6.0
                    kr, kl = [float(x) if x else w / 2 for x in (e.get("kerb") or [w / 2, w / 2])]  # (the map writes them [right, left])
                    if not e.get("tunnel"):
                        feet += [p.buffer((max(kl, kr) if kind == "drive" else MIDDLE) + FOOT_EDGE) for p, level in parts if level == 0]
                    if kind == "drive" and not deck:
                        cars.append(line)
                        carriage = [shapely.buffer(line, kl, single_sided=True), shapely.buffer(line, -kr, single_sided=True)]
                        sides += carriage
                        support = shapely.union_all(carriage)
                    if kind == "drive":
                        # The road model takes only the stretches on the ground.
                        for p, level in parts:
                            if level == 0:
                                road_sides += [shapely.buffer(p, kl, single_sided=True), shapely.buffer(p, -kr, single_sided=True)]
                                car_lines.append((np.asarray(p.coords, float), kl, kr, w))
                    # Assembly can move a bridge's landing partway along an edge.
                    # Hold the approach across every lane there, rather than keep
                    # blending in LiDAR offsets from the old OSM endpoint. Not a street
                    # over an underpass's cutting (`overCutting`): its deck ends at the
                    # street's height in the terrain model, and the city pass beside the
                    # cutting's rim lay 0.35 m under both it and the LiDAR (5. května
                    # northbound over Kongresová: held, a step a car jumped).
                    for (_, before), (distance, after) in ([] if e.get("overCutting") else zip(spans, spans[1:])):
                        if (before > 0 and after == 0) or (before == 0 and after > 0):
                            span_landings.append(support.intersection(line.interpolate(distance).buffer(LANDING)))
                            # (A street on the ground whose stretch on a deck isn't over a
                            # cutting is on IPR's: structures.ipr_bridges, layers.)
                            into = (distance, distance + ABUTMENT) if after > 0 else (distance - ABUTMENT, distance)
                            abutments.append(shapely.ops.substring(line, max(0.0, into[0]), min(line.length, into[1]))
                                             .buffer(max(kl, kr) + DECK_EDGE, cap_style="flat"))
                            if kind == "drive":
                                q = line.interpolate(distance)
                                joins.append((q.x, q.y))
    union = lambda parts: shapely.union_all(shapely.make_valid(np.array(parts, dtype=object))) if parts else None
    if bridges and cut_decks:
        # Not a track's deck over a footway's cutting: it was drawn from where the ground
        # is back at the track's height, so nothing of the ground round it is short of an
        # abutment, and the faces near it are real (by Mezi Vodami, the walled ramp down
        # beside the embankment: held, the lattice filled it 2 m up).
        cut = union(cut_decks)
        bridges = [g for g in shapely.get_parts(shapely.difference(union(bridges), cut)) if g.area > 1.0]
    car_mid = shapely.buffer(union(cars), MIDDLE, cap_style="flat") if cars else None
    way_mid = shapely.buffer(union(ways), MIDDLE, cap_style="flat") if ways else None
    middles = [car_mid] if car_mid is not None else []
    if bridges and way_mid is not None:
        middles.append(shapely.intersection(way_mid, shapely.buffer(union(bridges), BRIDGE_NEAR)))
    if mouths := [at[n] for n in in_tunnel & on_ground]:
        bore_mid = shapely.buffer(union(ways + bores), MIDDLE, cap_style="flat")
        middles.append(shapely.intersection(bore_mid, shapely.buffer(shapely.multipoints(mouths), MOUTH)))
    landings = None
    if way_mid is not None and (down := [at[n] for n in on_deck & on_ground]):
        landings = shapely.intersection(way_mid, shapely.buffer(shapely.multipoints(down), LANDING))
    if span_landings:
        landings = union(span_landings + ([landings] if landings is not None else []))
    aloft = car_mid
    if car_mid is not None and tunnels:
        aloft = shapely.difference(car_mid, shapely.buffer(union(tunnels), TUNNEL_NEAR))
    seen, under = set(), []
    for line, w in paths if cut_rails else ():
        key = tuple(np.round(np.asarray(line.coords), 1).ravel())
        if key not in seen and any(line.distance(r) < 0.5 for r in cut_rails):
            seen.add(key)
            under.append((np.asarray(line.coords, float), w))
    out = dict(middles=union(middles), cars=car_mid, aloft=aloft, landings=landings, carriage=union(sides),
               abutments=union(abutments),
               road_carriage=union(road_sides), footprint=union(feet),
               structures=shapely.buffer(union(bridges + tunnels), BRIDGE_NEAR) if bridges or tunnels else None,
               tunnels=union(tunnels) if tunnels else None,
               decks=union(bridges + overs) if bridges or overs else None)
    for g in out.values():
        if g is not None:
            shapely.prepare(g)
    out["cut_paths"] = under
    out["car_lines"] = car_lines
    out["joins"] = joins + [tuple(at[n]) for n in car_deck & car_ground]
    return out


def kerbs_in(kerbs, box, lines, side, g):
    """The kerbs inside a tile as runs of points KERB_EVERY m apart, clear of the steps'
    outlines and the water, each with the side it is on."""
    x0, y0, x1, y1 = box
    clip = shapely.box(x0, y0, x1, y1)
    out = []
    step_tree = cKDTree(lines[:, :2]) if len(lines) else None
    ny, nx = side.shape
    for c in kerbs:
        if c[:, 0].max() < x0 or c[:, 0].min() > x1 or c[:, 1].max() < y0 or c[:, 1].min() > y1:
            continue
        for part in shapely.get_parts(shapely.intersection(shapely.linestrings(c), clip)):
            if part.geom_type != "LineString" or part.length < KERB_LEAST:
                continue
            n = max(2, int(np.ceil(part.length / KERB_EVERY)) + 1)
            p = shapely.get_coordinates(shapely.line_interpolate_point(part, np.linspace(0, part.length, n)))
            gi = np.clip(np.round((p[:, 0] - x0) / g).astype(int), 0, nx - 1)
            gj = np.clip(np.round((p[:, 1] - y0) / g).astype(int), 0, ny - 1)
            s = side[gj, gi].astype(int)
            ok = s != WATER
            if step_tree is not None:
                ok &= step_tree.query(p)[0] >= KERB_CLEAR
            # Runs of points that are clear and on one side.
            start = None
            for m in range(len(p) + 1):
                if m < len(p) and ok[m] and (start is None or s[m] == s[start]):
                    if start is None:
                        start = m
                    continue
                if start is not None and m - start >= 2 and (m - start - 1) * KERB_EVERY >= KERB_LEAST - 1e-9:
                    out.append((p[start:m], int(s[start])))
                start = m if m < len(p) and ok[m] else None
    return out


def scanned_road_dips(base, scan, road, grid):
    """Weight a short trough where the road scan continues between matching shoulders."""
    difference = scan - base
    rows, cols = np.nonzero(road & (difference > AGREE))
    if not len(rows):
        return 0.
    anchors = road & (np.abs(difference) < .25)
    seeds = np.zeros_like(road)
    # Check about 12 m on either side of a low sample. The ends must meet
    # the scan, and every 3 m along it must agree with the same gentle grade.
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        step = max(1, round(3 / (grid * np.hypot(dx, dy))))
        sy, sx = dy * step, dx * step
        valid = ((rows >= 4 * abs(sy)) & (rows < road.shape[0] - 4 * abs(sy))
                 & (cols >= 4 * abs(sx)) & (cols < road.shape[1] - 4 * abs(sx)))
        y, x = rows[valid], cols[valid]
        ends = (y - 4 * sy, x - 4 * sx), (y + 4 * sy, x + 4 * sx)
        low, high = scan[ends[0]], scan[ends[1]]
        clear = anchors[ends[0]] & anchors[ends[1]]
        clear &= np.abs(high - low) <= .15 * 8 * grid * np.hypot(sx, sy)
        for n in range(-3, 4):
            at = y + n * sy, x + n * sx
            chord = low + (high - low) * ((n + 4) / 8)
            clear &= road[at] & (np.abs(scan[at] - chord) < .18)
        seeds[y[clear], x[clear]] = True
    if not seeds.any():
        return 0.
    # Fill the shoulders of each confirmed trough and fade within the road.
    distance = distance_transform_edt(~seeds) * grid
    return road * np.clip((9 - distance) / 4, 0, 1)


def wall_sides(lines, lengths, ground_p, side_p, origin, g, pads, lidar_p=None):
    """Each point of a tile's outlines ((n, 6): x, y, left height, right height, left and
    right label, a run of `lengths` points at a time, the left side the left of its run)
    with the heights the ground `ground_p` has PUSH m out on either side, square to it
    (and each point's left normal)
    (the higher side's highest, the lower side's lowest: a read nearer the face can be on
    it, where the LiDAR gives way to IPR's dense model), and whether they bear a wall
    out: the ground level further out on both sides (LEVEL; a bank's slope round the end
    of a terrace came out as its top, flattened over its foot), read on its own side's label, neither side water or a flat terrace, and a step
    of at least STEP_REAL the way the lattice has it.
    `ground_p`, `side_p`: padded grids from `origin` (their (0, 0) sample's x, y).
    `lidar_p` (the same grid): the LiDAR, read the same way, which a side's read has to
    agree with to within STRAY[0] m where it has one; where it hasn't, the lattice's step
    has to stand (STRAY)."""
    n = len(lines)
    out = lines[:, 2:4].copy()
    ok = np.zeros(n, bool)
    if not n:
        return out, ok, np.zeros((0, 2))
    tx, ty = np.zeros(n), np.zeros(n)
    at = 0
    for m in (lengths or [n]):
        m = int(m)
        if m > 1:
            tx[at:at + m] = np.gradient(lines[at:at + m, 0])
            ty[at:at + m] = np.gradient(lines[at:at + m, 1])
        at += m
    norm = np.hypot(tx, ty)
    good = norm > 1e-6
    nx_, ny_ = np.where(good, -ty / np.maximum(norm, 1e-9), 0), np.where(good, tx / np.maximum(norm, 1e-9), 0)
    l, r = lines[:, 4], lines[:, 5]
    was = lines[:, 2] - lines[:, 3]
    reads = []
    for sgn, label, other, mine, theirs, high in ((1, l, r, lines[:, 2], lines[:, 3], was > 0), (-1, r, l, lines[:, 3], lines[:, 2], was < 0)):
        got, scan = [], []
        for d in PUSH:
            px, py = lines[:, 0] + sgn * nx_ * d, lines[:, 1] + sgn * ny_ * d
            rc = [(py - origin[1]) / g, (px - origin[0]) / g]
            hgt = map_coordinates(ground_p, rc, order=1, mode="nearest")
            lab = map_coordinates(side_p.astype(float), rc, order=0, mode="nearest")
            # (Its own label, or another one at its own level: the foot of a wall can be a
            # strip of a terrace narrower than PUSH, the street under a ramp's end.)
            own = (lab == label) | ((lab != other) & (np.abs(hgt - mine) < np.abs(hgt - theirs)))
            if d == PUSH[1]:
                first = map_coordinates(lidar_p, rc, order=1, mode="nearest") if lidar_p is not None else np.full(n, np.nan)
            got.append(np.where(own, hgt, np.nan))
            scan.append(np.where(own, map_coordinates(lidar_p, rc, order=1, mode="nearest"), np.nan) if lidar_p is not None
                        else np.full(n, np.nan))
        got, scan = np.array(got), np.array(scan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            pick = lambda a: np.where(high, np.nanmax(a, 0), np.nanmin(a, 0))  # noqa: E731
            # (The two outermost reads on this side: on a narrow terrace the outer ones are
            # over its other edge.)
            fin = np.isfinite(got)
            last = len(PUSH) - 1 - np.argmax(fin[::-1], 0)
            prev = np.where(fin[:-1], np.arange(len(PUSH) - 1)[:, None], -1)
            prev = np.max(np.where(prev < last, prev, -1), 0)
            cols = np.arange(n)
            level = (fin.sum(0) >= 2) & (np.abs(got[last, cols] - got[np.maximum(prev, 0), cols]) <= LEVEL) & (prev >= 0)
            reads.append((pick(got), np.isfinite(got).sum(0) * level, pick(scan), first))
    (hl, nl, sl_, fl), (hr, nr, sr_, fr) = reads
    # The LiDAR PUSH[1] m out on each side already on that side's level: the face is at
    # the outline (one 3–5 m inside the wall made a wall in the wrong place, the top's
    # edge cut off).
    with np.errstate(invalid="ignore"):
        near = (np.abs(fl - hl) < np.abs(fl - hr)) & (np.abs(fr - hr) < np.abs(fr - hl))
    near |= ~(np.isfinite(fl) & np.isfinite(fr))
    step = hl - hr
    ok = (good & near & (nl >= 2) & (nr >= 2) & np.isfinite(hl) & np.isfinite(hr)
          & (l != WATER) & (r != WATER) & ~np.isin(l, list(pads)) & ~np.isin(r, list(pads))
          & (np.abs(step) >= STEP_REAL) & (np.abs(was) >= STEP_REAL) & (np.sign(step) == np.sign(was))
          # (Nor where a side's read is off the LiDAR's, or, without the LiDAR, where they
          # lose half the lattice's step or a side strays from it by more than STRAY: a pit
          # 6 m deep in a hillside that IPR's dense model hasn't, whose floor the LiDAR and
          # the lattice had, came out 4 m up. The lattice alone is no judge: at the tram's
          # ramp by Mezi Vodami it had a 5 m wall as a 1 m step.)
          & np.where(np.isfinite(sl_) & np.isfinite(sr_),
                     (np.abs(hl - sl_) <= STRAY[0]) & (np.abs(hr - sr_) <= STRAY[0]),
                     (np.abs(step) >= np.abs(was) / 2)
                     & (np.abs(hl - lines[:, 2]) <= np.maximum(STRAY[0], STRAY[1] * np.abs(was)))
                     & (np.abs(hr - lines[:, 3]) <= np.maximum(STRAY[0], STRAY[1] * np.abs(was)))))
    # Along each run, the reads' median over FILL_RUN m, and gaps of up to FILL_RUN m
    # between reads that bear the wall out filled from them: a wall's top alternating
    # between them and the lattice's was a sawtooth.
    k = max(1, int(round(FILL_RUN / OUTLINE_EVERY)))
    at = 0
    for m in (lengths or [n]):
        m = int(m)
        sl = slice(at, at + m)
        at += m
        idx = np.flatnonzero(ok[sl])
        if not len(idx):
            continue
        for c, v in ((0, hl), (1, hr)):
            vals = median_filter(v[sl][idx], size=min(2 * k + 1, len(idx) | 1), mode="nearest")
            full = np.interp(np.arange(m), idx, vals)
            out[sl, c] = np.where(ok[sl], full, out[sl, c])
            reach = distance_transform_edt(~ok[sl]) <= k
            out[sl, c] = np.where(reach & ~ok[sl], full, out[sl, c])
        ok[sl] |= distance_transform_edt(~ok[sl]) <= k
    return out, ok & good, np.c_[nx_, ny_]


def lone_jumps(lines, lengths):
    """The outline's side heights ((n, 6) as wall_sides has them), with a point that stands
    over STREET_SMEAR m off the median of its run's points within FILL_RUN m, all of the same
    label on that side, given that median: one point's read that failed (or that the street
    side kept) between neighbours that took theirs. At the corner of the tram's ramp by Mezi
    Vodami a point on the paving kept the lattice's top 1.3 m under its neighbours', a dent
    in the ramp's edge with the sky through the wall below it; 8 December 2026."""
    out = lines[:, 2:4].copy()
    k = max(1, int(round(FILL_RUN / OUTLINE_EVERY)))
    at = 0
    for m in (lengths or [len(lines)]):
        m = int(m)
        sl = slice(at, at + m)
        at += m
        if m < 3:
            continue
        for c in (0, 1):
            v, lab = out[sl, c], lines[sl, 4 + c]
            size = min(2 * k + 1, m | 1)
            med = median_filter(v, size=size, mode="nearest")
            same = minimum_filter1d(lab, size, mode="nearest") == maximum_filter1d(lab, size, mode="nearest")
            jump = same & (np.abs(v - med) > STREET_SMEAR)
            out[sl, c] = np.where(jump, med, v)
    return out


def grown(seed, within, reach, g):
    """`seed` grown through `within` (where the LiDAR and the city pass part) no further
    than `reach` m from it, along `within` and as the crow flies: what it holds depends only
    on the ground that near, so two tiles that both read that much round their seam hold the
    same there. (Before, a whole connected patch was held: it could run out of one tile's
    read and back, and neighbours held the ground by their seam apart.)"""
    out = np.zeros(seed.shape, bool)
    if not seed.any():
        return out
    n = int(np.ceil(reach / g))
    rows, cols = np.nonzero(seed)
    r0, r1 = max(rows.min() - n - 1, 0), min(rows.max() + n + 2, seed.shape[0])
    c0, c1 = max(cols.min() - n - 1, 0), min(cols.max() + n + 2, seed.shape[1])
    s = seed[r0:r1, c0:c1]
    allowed = within[r0:r1, c0:c1] & (distance_transform_edt(~s) * g <= reach)
    cur = s & allowed
    # (Steps of a square and a cross by turns: an octagon, near enough a circle.)
    steps = (generate_binary_structure(2, 1), np.ones((3, 3), bool))
    for k in range(n):
        nxt = binary_dilation(cur, steps[k % 2], mask=allowed)
        if np.array_equal(nxt, cur):
            break
        cur = nxt
    out[r0:r1, c0:c1] = cur
    return out


def held_patches(r, geo, g):
    """Where the city pass holds (`surface`'s held patches) on `read`'s ground `r` (before
    the carriageway's rule), as a mask over its read.

    Every patch where the LiDAR parts from the city pass that reaches a face in the LiDAR
    (a rise of STEEP within a metre) across the middle of a car street, or of any street or
    path near a bridge (`held_ground`), out to HELD_REACH from it, even where the dense
    model bears the LiDAR out: a street drawn across a wall both models have, the ground
    under a deck where OSM ends a bridge short of its abutment (both models are bare
    earth). A patch with no such face is the city pass's own mistake and takes the LiDAR:
    at Národní, inside Most Legií's outline, a pit 2 m deep on a flat street. Two more
    seeds hold a patch the same way, faces or not:
    - on a car street's middle, the city pass more than ALOFT over the LiDAR, out to
      ALOFT_REACH: a deck the map calls ground (a motorway at the city's north-east edge,
      50.1336, 14.6361, and Pražský okruh at 50.0476, 14.2727: both models have flat
      ground 5–8 m under them). Not within TUNNEL_NEAR of a tunnel: the link road down to
      Bubenečský tunel at 50.1136, 14.4327 is in a cutting 6 m deep that both models have,
      and the city pass has it level at the top;
    - within LANDING of where a bridge's way comes down onto a way on the ground: the
      decks are the city pass's, and the ground has to meet them.

    Not off the ways where the LiDAR and IPR's dense model agree (under a deck too: the
    ground there is theirs): there the city pass is only the lattice's coarse 4 m, and a
    patch had spread from a path's face over everything that disagreed with it (the tram's
    walled ramp by Mezi Vodami, a flat top with vertical sides in both models, held as the
    lattice's mound, December 2026). A way's own ground is its paved part within its
    footprint, and every car street's carriageway, kerb to kerb (Legerova, a wide street
    by the faces of its underpass: freed beside its middle, it broke into a cliff, council
    #16); a face only beside a way, not across its middle, is the models' (a street's
    width in the map reaches up the ramp's wall beside it). The motorways the map has as
    ground keep their verges."""
    inside = lambda key: (shapely.contains_xy(geo[key], r.PX, r.PY) if geo.get(key) is not None  # noqa: E731
                          else np.zeros(r.PX.shape, bool))
    near, high, land = inside("middles"), inside("aloft"), inside("landings")
    with np.errstate(invalid="ignore"):
        off = np.nan_to_num(np.abs(r.street - r.h_p))
        above = np.nan_to_num(r.h_p - r.street) > ALOFT
    apart = off > AGREE
    seed_aloft = apart & high & above
    seed = apart & ((near & (r.d_face <= g)) | land)
    mine = grown(seed, apart, HELD_REACH, g) | grown(seed_aloft, apart, ALOFT_REACH, g)
    if not mine.any():
        return mine
    # (At a face, the dense model within the LiDAR's range round it: the two place a wall
    # a sample or two apart.)
    lo = minimum_filter(np.where(r.ok, r.sp, np.inf), size=5)
    hi = maximum_filter(np.where(r.ok, r.sp, -np.inf), size=5)
    with np.errstate(invalid="ignore"):
        agree = r.have_p & r.ok & (r.far_p >= lo - AGREE) & (r.far_p <= hi + AGREE)
    # And under a deck's first metres on IPR's bridge (`abutments`): the deck rests on its
    # abutment there and the lattice keeps the street's height (dtm_heights.cut_shape),
    # where the LiDAR's ground falls away right at the deck's edge. Taken from the two
    # models, it stood through the deck's end, a ridge with pits across Strakonická.
    way = (inside("footprint") & r.paved_p & ~((r.d_face <= STEEP_NEAR) & ~near)) | inside("road_carriage") | inside("abutments")
    free = agree & ~way
    if seed_aloft.any():
        free &= distance_transform_edt(~seed_aloft) * g > ALOFT_REACH
    return mine & ~free


def aloft_wide(geo, targets, meta, scan_at):
    """How many samples more than PAD `surface` reads round the tile for its held patches:
    enough for ALOFT_REACH where a deck the map calls ground may lie that near the tile's
    read (on a car street's middle, "aloft", the city pass more than ALOFT less half a metre
    over the LiDAR, looked for on a metre's grid), else none."""
    g = meta["grid"]
    wide = int(np.ceil((ALOFT_REACH + 2 * HELD_GROW) / g))
    if scan_at is None or geo.get("aloft") is None or geo["aloft"].is_empty:
        return 0
    x0, y0, x1, y1 = meta["box"]
    m = (PAD + wide) * g
    X, Y = np.meshgrid(np.arange(x0 - m, x1 + m, 1.0), np.arange(y0 - m, y1 + m, 1.0))
    on = shapely.contains_xy(geo["aloft"], X, Y)
    if not on.any():
        return 0
    xs, ys = X[on], Y[on]
    hw = padded(targets, meta, "h", PAD + wide)
    c = np.clip(np.round((xs - (x0 - m)) / g).astype(int), 0, hw.shape[1] - 1)
    rr = np.clip(np.round((ys - (y0 - m)) / g).astype(int), 0, hw.shape[0] - 1)
    with np.errstate(invalid="ignore"):
        over = hw[rr, c] - np.asarray(scan_at(xs, ys), float)
    return wide if np.nan_to_num(over).max(initial=0) > ALOFT - 0.5 else 0


def dsm_cells(X, Y, carriage, roof=None, under=None):
    """The cells where the road ribbons read the surface model: the carriageway and the
    ground over a tunnel (`roof`), not what is under a deck (`under`: (xs, ys) -> bool).
    (A mask, never `~False`: that is -1, and the cells as numbers indexed the grid's rows,
    125 million points for one tile with no deck near it.)"""
    at = carriage | roof if roof is not None else carriage.copy()
    if under is not None:
        at &= ~np.asarray(under(X, Y), bool)
    return at


def margin_ground(new, ground_p, h_p, walls, PX, PY, side_p, pads):
    """The ground before the road ribbons over the tile and its margin (`ground_p`'s grid,
    the tile in the middle): the tile's own `new` on the tile, and past it what the
    neighbour builds there, the blend of `ground_p` with the lattice near walls (as `new`
    is made, without the walls' sides, which fade out towards a seam)."""
    pad_r = (ground_p.shape[0] - new.shape[0]) // 2
    pad_c = (ground_p.shape[1] - new.shape[1]) // 2
    if len(walls):
        d_wall = cKDTree(walls[:, :2]).query(np.c_[PX.ravel(), PY.ravel()], distance_upper_bound=NEAR + BLEND + 1)[0].reshape(PX.shape)
    else:
        d_wall = np.full(PX.shape, np.inf)
    side = np.where(np.isnan(side_p), -1, side_p) if side_p.dtype.kind == "f" else side_p
    ws = np.clip((d_wall - NEAR) / BLEND, 0, 1) * (side != WATER) * ~np.isin(side, list(pads))
    h = np.where(np.isfinite(h_p), h_p, ground_p)
    out = h * (1 - ws) + ground_p * ws
    out[pad_r:pad_r + new.shape[0], pad_c:pad_c + new.shape[1]] = new
    bad = ~np.isfinite(out)
    if bad.any() and not bad.all():
        # (Past the map's edge: the nearest known height, so no change carried in is NaN.)
        _, (r, c) = distance_transform_edt(bad, return_indices=True)
        out = out[r, c]
    return out


def own_ground(new, side, rows, x0, y0, g):
    """The surface `new` at the points of outlines that are no wall (`rows`: x, y, each
    side's height, each side), from the samples on the outline's own two sides only:
    where such an outline ends at a wall, the ground at the wall's foot is among the
    samples round its last points, and the corner of the hill over Libeň's railway mouth
    came down 3 m into the cutting, a wedge of ground across the mouth. With no sample of
    its own round a point, the heights it had."""
    v, u = (rows[:, 1] - y0) / g, (rows[:, 0] - x0) / g
    b, a = np.clip(np.floor(v).astype(int), 0, new.shape[0] - 2), np.clip(np.floor(u).astype(int), 0, new.shape[1] - 2)
    fv, fu = np.clip(v - b, 0, 1), np.clip(u - a, 0, 1)
    total, acc = np.zeros(len(u)), np.zeros(len(u))
    for db, da, w in ((0, 0, (1 - fv) * (1 - fu)), (0, 1, (1 - fv) * fu), (1, 0, fv * (1 - fu)), (1, 1, fv * fu)):
        own = (side[b + db, a + da] == rows[:, 4]) | (side[b + db, a + da] == rows[:, 5])
        total += np.where(own, w, 0.0)
        acc += np.where(own, w * new[b + db, a + da], 0.0)
    return np.where(total > 1e-3, acc / np.maximum(total, 1e-9), (rows[:, 2] + rows[:, 3]) / 2)


def wall_sides(lines, lengths, ground_p, side_p, origin, g, pads, lidar_p=None):
    """Each point of a tile's outlines ((n, 6): x, y, left height, right height, left and
    right label, a run of `lengths` points at a time, the left side the left of its run)
    with the heights the ground `ground_p` has PUSH m out on either side, square to it
    (and each point's left normal)
    (the higher side's highest, the lower side's lowest: a read nearer the face can be on
    it, where the LiDAR gives way to IPR's dense model), and whether they bear a wall
    out: the ground level further out on both sides (LEVEL; a bank's slope round the end
    of a terrace came out as its top, flattened over its foot), read on its own side's label, neither side water or a flat terrace, and a step
    of at least STEP_REAL the way the lattice has it.
    `ground_p`, `side_p`: padded grids from `origin` (their (0, 0) sample's x, y).
    `lidar_p` (the same grid): the LiDAR, read the same way, which a side's read has to
    agree with to within STRAY[0] m where it has one; where it hasn't, the lattice's step
    has to stand (STRAY)."""
    n = len(lines)
    out = lines[:, 2:4].copy()
    ok = np.zeros(n, bool)
    if not n:
        return out, ok, np.zeros((0, 2))
    tx, ty = np.zeros(n), np.zeros(n)
    at = 0
    for m in (lengths or [n]):
        m = int(m)
        if m > 1:
            tx[at:at + m] = np.gradient(lines[at:at + m, 0])
            ty[at:at + m] = np.gradient(lines[at:at + m, 1])
        at += m
    norm = np.hypot(tx, ty)
    good = norm > 1e-6
    nx_, ny_ = np.where(good, -ty / np.maximum(norm, 1e-9), 0), np.where(good, tx / np.maximum(norm, 1e-9), 0)
    l, r = lines[:, 4], lines[:, 5]
    was = lines[:, 2] - lines[:, 3]
    reads = []
    for sgn, label, other, mine, theirs, high in ((1, l, r, lines[:, 2], lines[:, 3], was > 0), (-1, r, l, lines[:, 3], lines[:, 2], was < 0)):
        got, scan = [], []
        for d in PUSH:
            px, py = lines[:, 0] + sgn * nx_ * d, lines[:, 1] + sgn * ny_ * d
            rc = [(py - origin[1]) / g, (px - origin[0]) / g]
            hgt = map_coordinates(ground_p, rc, order=1, mode="nearest")
            lab = map_coordinates(side_p.astype(float), rc, order=0, mode="nearest")
            # (Its own label, or another one at its own level: the foot of a wall can be a
            # strip of a terrace narrower than PUSH, the street under a ramp's end.)
            own = (lab == label) | ((lab != other) & (np.abs(hgt - mine) < np.abs(hgt - theirs)))
            if d == PUSH[1]:
                first = map_coordinates(lidar_p, rc, order=1, mode="nearest") if lidar_p is not None else np.full(n, np.nan)
            got.append(np.where(own, hgt, np.nan))
            scan.append(np.where(own, map_coordinates(lidar_p, rc, order=1, mode="nearest"), np.nan) if lidar_p is not None
                        else np.full(n, np.nan))
        got, scan = np.array(got), np.array(scan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            pick = lambda a: np.where(high, np.nanmax(a, 0), np.nanmin(a, 0))  # noqa: E731
            # (The two outermost reads on this side: on a narrow terrace the outer ones are
            # over its other edge.)
            fin = np.isfinite(got)
            last = len(PUSH) - 1 - np.argmax(fin[::-1], 0)
            prev = np.where(fin[:-1], np.arange(len(PUSH) - 1)[:, None], -1)
            prev = np.max(np.where(prev < last, prev, -1), 0)
            cols = np.arange(n)
            level = (fin.sum(0) >= 2) & (np.abs(got[last, cols] - got[np.maximum(prev, 0), cols]) <= LEVEL) & (prev >= 0)
            reads.append((pick(got), np.isfinite(got).sum(0) * level, pick(scan), first))
    (hl, nl, sl_, fl), (hr, nr, sr_, fr) = reads
    # The LiDAR PUSH[1] m out on each side already on that side's level: the face is at
    # the outline (one 3–5 m inside the wall made a wall in the wrong place, the top's
    # edge cut off).
    with np.errstate(invalid="ignore"):
        near = (np.abs(fl - hl) < np.abs(fl - hr)) & (np.abs(fr - hr) < np.abs(fr - hl))
    near |= ~(np.isfinite(fl) & np.isfinite(fr))
    step = hl - hr
    ok = (good & near & (nl >= 2) & (nr >= 2) & np.isfinite(hl) & np.isfinite(hr)
          & (l != WATER) & (r != WATER) & ~np.isin(l, list(pads)) & ~np.isin(r, list(pads))
          & (np.abs(step) >= STEP_REAL) & (np.abs(was) >= STEP_REAL) & (np.sign(step) == np.sign(was))
          # (Nor where a side's read is off the LiDAR's, or, without the LiDAR, where they
          # lose half the lattice's step or a side strays from it by more than STRAY: a pit
          # 6 m deep in a hillside that IPR's dense model hasn't, whose floor the LiDAR and
          # the lattice had, came out 4 m up. The lattice alone is no judge: at the tram's
          # ramp by Mezi Vodami it had a 5 m wall as a 1 m step.)
          & np.where(np.isfinite(sl_) & np.isfinite(sr_),
                     (np.abs(hl - sl_) <= STRAY[0]) & (np.abs(hr - sr_) <= STRAY[0]),
                     (np.abs(step) >= np.abs(was) / 2)
                     & (np.abs(hl - lines[:, 2]) <= np.maximum(STRAY[0], STRAY[1] * np.abs(was)))
                     & (np.abs(hr - lines[:, 3]) <= np.maximum(STRAY[0], STRAY[1] * np.abs(was)))))
    # Along each run, the reads' median over FILL_RUN m, and gaps of up to FILL_RUN m
    # between reads that bear the wall out filled from them: a wall's top alternating
    # between them and the lattice's was a sawtooth.
    k = max(1, int(round(FILL_RUN / OUTLINE_EVERY)))
    at = 0
    for m in (lengths or [n]):
        m = int(m)
        sl = slice(at, at + m)
        at += m
        idx = np.flatnonzero(ok[sl])
        if not len(idx):
            continue
        for c, v in ((0, hl), (1, hr)):
            vals = median_filter(v[sl][idx], size=min(2 * k + 1, len(idx) | 1), mode="nearest")
            full = np.interp(np.arange(m), idx, vals)
            out[sl, c] = np.where(ok[sl], full, out[sl, c])
            reach = distance_transform_edt(~ok[sl]) <= k
            out[sl, c] = np.where(reach & ~ok[sl], full, out[sl, c])
        ok[sl] |= distance_transform_edt(~ok[sl]) <= k
    return out, ok & good, np.c_[nx_, ny_]


def lone_jumps(lines, lengths):
    """The outline's side heights ((n, 6) as wall_sides has them), with a point that stands
    over STREET_SMEAR m off the median of its run's points within FILL_RUN m, all of the same
    label on that side, given that median: one point's read that failed (or that the street
    side kept) between neighbours that took theirs. At the corner of the tram's ramp by Mezi
    Vodami a point on the paving kept the lattice's top 1.3 m under its neighbours', a dent
    in the ramp's edge with the sky through the wall below it; 8 December 2026."""
    out = lines[:, 2:4].copy()
    k = max(1, int(round(FILL_RUN / OUTLINE_EVERY)))
    at = 0
    for m in (lengths or [len(lines)]):
        m = int(m)
        sl = slice(at, at + m)
        at += m
        if m < 3:
            continue
        for c in (0, 1):
            v, lab = out[sl, c], lines[sl, 4 + c]
            size = min(2 * k + 1, m | 1)
            med = median_filter(v, size=size, mode="nearest")
            same = minimum_filter1d(lab, size, mode="nearest") == maximum_filter1d(lab, size, mode="nearest")
            jump = same & (np.abs(v - med) > STREET_SMEAR)
            out[sl, c] = np.where(jump, med, v)
    return out


def grown(seed, within, reach, g):
    """`seed` grown through `within` (where the LiDAR and the city pass part) no further
    than `reach` m from it, along `within` and as the crow flies: what it holds depends only
    on the ground that near, so two tiles that both read that much round their seam hold the
    same there. (Before, a whole connected patch was held: it could run out of one tile's
    read and back, and neighbours held the ground by their seam apart.)"""
    out = np.zeros(seed.shape, bool)
    if not seed.any():
        return out
    n = int(np.ceil(reach / g))
    rows, cols = np.nonzero(seed)
    r0, r1 = max(rows.min() - n - 1, 0), min(rows.max() + n + 2, seed.shape[0])
    c0, c1 = max(cols.min() - n - 1, 0), min(cols.max() + n + 2, seed.shape[1])
    s = seed[r0:r1, c0:c1]
    allowed = within[r0:r1, c0:c1] & (distance_transform_edt(~s) * g <= reach)
    cur = s & allowed
    # (Steps of a square and a cross by turns: an octagon, near enough a circle.)
    steps = (generate_binary_structure(2, 1), np.ones((3, 3), bool))
    for k in range(n):
        nxt = binary_dilation(cur, steps[k % 2], mask=allowed)
        if np.array_equal(nxt, cur):
            break
        cur = nxt
    out[r0:r1, c0:c1] = cur
    return out


def held_patches(r, geo, g):
    """Where the city pass holds (`surface`'s held patches) on `read`'s ground `r` (before
    the carriageway's rule), as a mask over its read.

    Every patch where the LiDAR parts from the city pass that reaches a face in the LiDAR
    (a rise of STEEP within a metre) across the middle of a car street, or of any street or
    path near a bridge (`held_ground`), out to HELD_REACH from it, even where the dense
    model bears the LiDAR out: a street drawn across a wall both models have, the ground
    under a deck where OSM ends a bridge short of its abutment (both models are bare
    earth). A patch with no such face is the city pass's own mistake and takes the LiDAR:
    at Národní, inside Most Legií's outline, a pit 2 m deep on a flat street. Two more
    seeds hold a patch the same way, faces or not:
    - on a car street's middle, the city pass more than ALOFT over the LiDAR, out to
      ALOFT_REACH: a deck the map calls ground (a motorway at the city's north-east edge,
      50.1336, 14.6361, and Pražský okruh at 50.0476, 14.2727: both models have flat
      ground 5–8 m under them). Not within TUNNEL_NEAR of a tunnel: the link road down to
      Bubenečský tunel at 50.1136, 14.4327 is in a cutting 6 m deep that both models have,
      and the city pass has it level at the top;
    - within LANDING of where a bridge's way comes down onto a way on the ground: the
      decks are the city pass's, and the ground has to meet them.

    Not off the ways where the LiDAR and IPR's dense model agree (under a deck too: the
    ground there is theirs): there the city pass is only the lattice's coarse 4 m, and a
    patch had spread from a path's face over everything that disagreed with it (the tram's
    walled ramp by Mezi Vodami, a flat top with vertical sides in both models, held as the
    lattice's mound, December 2026). A way's own ground is its paved part within its
    footprint, and every car street's carriageway, kerb to kerb (Legerova, a wide street
    by the faces of its underpass: freed beside its middle, it broke into a cliff, council
    #16); a face only beside a way, not across its middle, is the models' (a street's
    width in the map reaches up the ramp's wall beside it). The motorways the map has as
    ground keep their verges."""
    inside = lambda key: (shapely.contains_xy(geo[key], r.PX, r.PY) if geo.get(key) is not None  # noqa: E731
                          else np.zeros(r.PX.shape, bool))
    near, high, land = inside("middles"), inside("aloft"), inside("landings")
    with np.errstate(invalid="ignore"):
        off = np.nan_to_num(np.abs(r.street - r.h_p))
        above = np.nan_to_num(r.h_p - r.street) > ALOFT
    apart = off > AGREE
    seed_aloft = apart & high & above
    seed = apart & ((near & (r.d_face <= g)) | land)
    mine = grown(seed, apart, HELD_REACH, g) | grown(seed_aloft, apart, ALOFT_REACH, g)
    if not mine.any():
        return mine
    # (At a face, the dense model within the LiDAR's range round it: the two place a wall
    # a sample or two apart.)
    lo = minimum_filter(np.where(r.ok, r.sp, np.inf), size=5)
    hi = maximum_filter(np.where(r.ok, r.sp, -np.inf), size=5)
    with np.errstate(invalid="ignore"):
        agree = r.have_p & r.ok & (r.far_p >= lo - AGREE) & (r.far_p <= hi + AGREE)
    way = (inside("footprint") & r.paved_p & ~((r.d_face <= STEEP_NEAR) & ~near)) | inside("road_carriage")
    free = agree & ~way
    if seed_aloft.any():
        free &= distance_transform_edt(~seed_aloft) * g > ALOFT_REACH
    return mine & ~free


def aloft_wide(geo, targets, meta, scan_at):
    """How many samples more than PAD `surface` reads round the tile for its held patches:
    enough for ALOFT_REACH where a deck the map calls ground may lie that near the tile's
    read (on a car street's middle, "aloft", the city pass more than ALOFT less half a metre
    over the LiDAR, looked for on a metre's grid), else none."""
    g = meta["grid"]
    wide = int(np.ceil((ALOFT_REACH + 2 * HELD_GROW) / g))
    if scan_at is None or geo.get("aloft") is None or geo["aloft"].is_empty:
        return 0
    x0, y0, x1, y1 = meta["box"]
    m = (PAD + wide) * g
    X, Y = np.meshgrid(np.arange(x0 - m, x1 + m, 1.0), np.arange(y0 - m, y1 + m, 1.0))
    on = shapely.contains_xy(geo["aloft"], X, Y)
    if not on.any():
        return 0
    xs, ys = X[on], Y[on]
    hw = padded(targets, meta, "h", PAD + wide)
    c = np.clip(np.round((xs - (x0 - m)) / g).astype(int), 0, hw.shape[1] - 1)
    rr = np.clip(np.round((ys - (y0 - m)) / g).astype(int), 0, hw.shape[0] - 1)
    with np.errstate(invalid="ignore"):
        over = hw[rr, c] - np.asarray(scan_at(xs, ys), float)
    return wide if np.nan_to_num(over).max(initial=0) > ALOFT - 0.5 else 0


def dsm_cells(X, Y, carriage, roof=None, under=None):
    """The cells where the road ribbons read the surface model: the carriageway and the
    ground over a tunnel (`roof`), not what is under a deck (`under`: (xs, ys) -> bool).
    (A mask, never `~False`: that is -1, and the cells as numbers indexed the grid's rows,
    125 million points for one tile with no deck near it.)"""
    at = carriage | roof if roof is not None else carriage.copy()
    if under is not None:
        at &= ~np.asarray(under(X, Y), bool)
    return at


def margin_ground(new, ground_p, h_p, walls, PX, PY, side_p, pads):
    """The ground before the road ribbons over the tile and its margin (`ground_p`'s grid,
    the tile in the middle): the tile's own `new` on the tile, and past it what the
    neighbour builds there, the blend of `ground_p` with the lattice near walls (as `new`
    is made, without the walls' sides, which fade out towards a seam)."""
    pad_r = (ground_p.shape[0] - new.shape[0]) // 2
    pad_c = (ground_p.shape[1] - new.shape[1]) // 2
    if len(walls):
        d_wall = cKDTree(walls[:, :2]).query(np.c_[PX.ravel(), PY.ravel()], distance_upper_bound=NEAR + BLEND + 1)[0].reshape(PX.shape)
    else:
        d_wall = np.full(PX.shape, np.inf)
    side = np.where(np.isnan(side_p), -1, side_p) if side_p.dtype.kind == "f" else side_p
    ws = np.clip((d_wall - NEAR) / BLEND, 0, 1) * (side != WATER) * ~np.isin(side, list(pads))
    h = np.where(np.isfinite(h_p), h_p, ground_p)
    out = h * (1 - ws) + ground_p * ws
    out[pad_r:pad_r + new.shape[0], pad_c:pad_c + new.shape[1]] = new
    bad = ~np.isfinite(out)
    if bad.any() and not bad.all():
        # (Past the map's edge: the nearest known height, so no change carried in is NaN.)
        _, (r, c) = distance_transform_edt(bad, return_indices=True)
        out = out[r, c]
    return out


def surface(t, targets, dense, scan_at, pads, kerbs, held_at=None, dsm_at=None, forced=None, ribbons=None, roads=None, rails=None):
    """The tile's surface and breaklines (the module's docstring, step 2 and 3).
    `held_at`: `held_ground`'s streets' middles. `dsm_at`: IPR's surface model, for the
    road model (road_model.py, `--road-model`); without it the rules alone. `ribbons`: the
    tram tracks' beds on the ground (tram_ribbons.py, `--tram-ribbons`); `roads`: the car
    streets' (road_ribbons.py, `--road-ribbons`), the last word on their carriageways; `rails`: the
    railway's tracks' (rail_ribbons.py, `--rail-ribbons`). A target with
    `cover` (the samples over the railway's mouths, COVER_NEAR) has its neighbours' too."""
    meta, h, side, paved, lines = t["meta"], t["h"], t["side"], t["paved"], t["lines"]
    nx, ny, g = meta["nx"], meta["ny"], meta["grid"]
    x0, y0, x1, y1 = meta["box"]
    i, j = meta["i"], meta["j"]
    gx = np.where(np.arange(nx) == nx - 1, x1, x0 + np.arange(nx) * g)
    gy = np.where(np.arange(ny) == ny - 1, y1, y0 + np.arange(ny) * g)
    X, Y = np.meshgrid(gx, gy)
    # How far each sample is from paved ground and from a wall, the neighbours' too.
    reach = int(np.ceil((NEAR + BLEND) / g)) + 2
    d_paved_r = distance_transform_edt(~padded(targets, meta, "paved", reach)) * g  # (with `reach` samples round the tile)
    d_paved = d_paved_r[reach:-reach, reach:-reach]

    def street_side(pts, nrm):
        """Each side of a wall's outline (along +nrm, along -nrm): whether paved ground comes
        within PUSH[0] m or so of the wall on it. That side keeps its heights, outline and
        ground alike (the street's, the road model's); the other side takes its reads."""
        def dp(px, py):
            return map_coordinates(d_paved_r, [(py - y0) / g + reach, (px - x0) / g + reach], order=1, mode="nearest")
        on = dp(pts[:, 0], pts[:, 1]) < 0.5  # (on paved ground itself: both sides, a wall crossing a street)
        out = []
        for s_ in (1.0, -1.0):
            out.append(on | np.any([dp(pts[:, 0] + s_ * o * nrm[:, 0], pts[:, 1] + s_ * o * nrm[:, 1]) < 0.75
                                    for o in (0.5, 1.5, 2.5)], axis=0))
        return np.c_[out[0], out[1]]
    outlines = [(n["lines"], n["meta"].get("lengths")) for a in (-1, 0, 1) for b in (-1, 0, 1) if (n := targets(i + a, j + b)) is not None]
    walls = [w[np.abs(w[:, 2] - w[:, 3]) >= STEP_REAL] for w, _ in outlines]
    walls = [w for w in walls if len(w)]
    walls = np.concatenate(walls) if walls else np.zeros((0, 6))
    d_wall = cKDTree(walls[:, :2]).query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=NEAR + BLEND + 1)[0].reshape(ny, nx) if len(walls) else np.full((ny, nx), np.inf)
    def read(pad):
        """The ground before the held patches and the carriageway's rule, `pad` samples
        round the tile: IPR's dense model, and with the scan the LiDAR, the city pass and
        their blend near the LiDAR's faces."""
        r = SimpleNamespace(pad=pad)
        r.far_p = dense.heights((x0 - pad * g, y0 - pad * g, x1 + pad * g, y1 + pad * g), nx + 2 * pad, ny + 2 * pad, g)
        if scan_at is None:
            return r
        px = x0 + (np.arange(nx + 2 * pad) - pad) * g
        py = y0 + (np.arange(ny + 2 * pad) - pad) * g
        r.PX, r.PY = np.meshgrid(px, py)
        r.sp = sp = np.asarray(scan_at(r.PX.ravel(), r.PY.ravel()), float).reshape(r.PY.shape)
        r.ok = ok = np.isfinite(sp)
        num = gaussian_filter(np.where(ok, sp, 0.0), SMOOTH / g, mode="nearest")
        den = gaussian_filter(ok.astype(float), SMOOTH / g, mode="nearest")
        with np.errstate(invalid="ignore", divide="ignore"):
            soft = np.where(den > 0.2, num / den, np.nan)
        h_p = padded(targets, meta, "h", pad)
        r.h_p = np.where(np.isfinite(h_p), h_p, sp)
        r.paved_p = padded(targets, meta, "paved", pad)
        street = np.where(r.paved_p, sp, soft)
        r.lidar = street = np.where(np.isfinite(street), street, r.h_p)
        # (A face in the LiDAR: its rise within a metre, 3 × 3 samples.)
        rise = maximum_filter(np.where(ok, sp, -np.inf), size=3) - minimum_filter(np.where(ok, sp, np.inf), size=3)
        r.d_face = distance_transform_edt(~(np.isfinite(rise) & (rise > STEEP))) * g
        r.have_p = np.isfinite(r.far_p)
        wf = np.clip(STEEP_NEAR + 1 - r.d_face, 0, 1) * r.have_p
        r.street = street * (1 - wf) + np.where(r.have_p, r.far_p, 0.0) * wf
        return r

    rd = read(PAD)
    far_p = rd.far_p
    far = far_p[PAD:-PAD, PAD:-PAD]
    have = np.isfinite(far)
    far = np.where(have, far, h)
    held = np.zeros((ny, nx))
    road_stats = {}
    if scan_at is not None:
        # (All of it with PAD samples round the tile, so neighbours come out alike at their seam.)
        PX, PY, sp, ok, h_p, paved_p = rd.PX, rd.PY, rd.sp, rd.ok, rd.h_p, rd.paved_p
        street, lidar, d_face, have_p = rd.street, rd.lidar, rd.d_face, rd.have_p
        # Where the LiDAR parts from the city pass, the city pass, unless IPR's dense model
        # bears the LiDAR out: a hole in the scan. And the held patches (`held_patches`),
        # the city pass whatever the models say.
        #
        # And a car street's carriageway, kerb to kerb, has its own rule (below): the
        # city pass's streets are the LiDAR's own, level kerb to kerb
        # (`dtm_heights._scan_streets`), so the road keeps them and takes of the LiDAR
        # only its small offsets, smoothed along the road. Before, each sample took the
        # LiDAR, the city pass or IPR's dense model by itself, and the short blends
        # between them were most of the steps the mesh had and the lattice hadn't.
        geo = held_at or {}
        inside = lambda key: shapely.contains_xy(geo[key], PX, PY) if geo.get(key) is not None else np.zeros(PX.shape, bool)
        cars, land = inside("cars"), inside("landings")
        with np.errstate(invalid="ignore"):
            off = np.nan_to_num(np.abs(street - h_p))
            alt = np.where(have_p, np.abs(street - far_p), np.inf)
            part = np.nan_to_num(np.clip((np.minimum(off, alt) - AGREE) / AGREE, 0, 1))
        # The held patches, decided on the ground before the carriageway's rule (below).
        wide = aloft_wide(geo, targets, meta, scan_at)
        if wide:
            # A deck the map calls ground within its patch's reach of the tile: that much
            # read round it, so the neighbours hold the same at their seam.
            holds = held_patches(read(PAD + wide), geo, g)[wide:-wide, wide:-wide]
        else:
            holds = held_patches(rd, geo, g)
        dip = 0.
        if cars.any():
            # The carriageway: the city pass, and of the LiDAR only how far it is off the
            # city pass, where that is small, smoothed along the road. (The LiDAR itself,
            # not IPR's dense model by a face: a kerb's or a parked car's edge is a face,
            # and on Nad Lávkou the dense model lies 1.4 m over the road both others have.)
            # Where the LiDAR is further off and IPR's dense model bears it out, the city
            # pass is what's wrong (Pod Stárkou, a metre under both), and the road is the
            # LiDAR's; where the dense model doesn't, it is something beside the road inside
            # OSM's width (a bank along Na dražkách, a ramp beside Revoluční by Kotva) and
            # the road round it says. Every weight is smoothed along the road, or the
            # surface flickers between the two from one sample to the next.
            road = inside("carriage")
            exposed = road & paved_p & (d_face > STEEP_NEAR) & ~land
            if geo.get("structures") is not None:
                exposed &= ~inside("structures")
            dip = scanned_road_dips(h_p, sp, exposed, g)
            sigma = ROAD_SMOOTH / g
            along = lambda v: gaussian_filter(v * road, sigma, mode="nearest")
            cover = np.maximum(along(np.ones(PX.shape)), 1e-6)
            r = np.nan_to_num(lidar - h_p)
            a = np.abs(r)
            w = road * np.clip((AGREE - a) / (AGREE / 2), 0, 1) * np.isfinite(h_p)
            num, den = gaussian_filter(w * r, sigma, mode="nearest"), gaussian_filter(w, sigma, mode="nearest")
            with np.errstate(invalid="ignore", divide="ignore"):
                res = np.where(den > 1e-3, num / den, 0.0)
            backed = np.clip((2 * AGREE - np.where(have_p, np.abs(lidar - far_p), np.inf)) / AGREE, 0, 1)
            wrong = along(np.clip((a - AGREE) / AGREE, 0, 1) * backed) / cover
            # Not where the two are more than ROAD_FAR apart along the road: a deck or a
            # cutting, the rules below.
            trust = road * np.clip((ROAD_FAR - along(a) / cover) / AGREE, 0, 1)
            # Toward a bridge's end the road comes back to the city pass, over ROAD_RAMP m
            # past the landing: the decks are the city pass's, and the LiDAR's offsets kept
            # up to a street's last metres left the joins at Jižní spojka and 5. května
            # 0.6 m apart (0.2 m before).
            if land.any():
                ramp = np.clip(distance_transform_edt(~land) * g / ROAD_RAMP, 0, 1)
                res, wrong = res * ramp, wrong * ramp
            fill = np.nan_to_num(h_p) + res
            mine = fill * (1 - wrong) + lidar * wrong
            street = np.where(np.isfinite(h_p), street * (1 - trust) + mine * trust, street)
            off = np.where(road, np.nan_to_num(np.abs(street - h_p)), off)
            part = part * (1 - trust)
        grow = int(round(HELD_GROW / g))
        soften = lambda w: gaussian_filter(maximum_filter(w, size=2 * grow + 1), grow / 2)
        hold = np.clip((off - AGREE) / AGREE, 0, 1) * holds
        part = np.maximum(part, hold)
        part = soften(part)
        street = np.where(np.isfinite(h_p), street * (1 - part) + np.nan_to_num(h_p) * part, street)
        # At the shoulders a few high samples otherwise leave a lip around the fill.
        # Allow the same 18 cm variation as the scan-to-grade check above.
        street += dip * np.maximum(np.nan_to_num(sp - street), -.18)
        road_stats = {}
        if dsm_at is not None and geo.get("road_carriage") is not None:
            # The road model: the carriageways (and the pavements beside them) solved as one
            # surface over what the scans say the road is (road_model.py).
            side_p = padded(targets, meta, "side", PAD)
            water = side_p == WATER
            if len(walls):
                d_w = cKDTree(walls[:, :2]).query(np.c_[PX.ravel(), PY.ravel()], distance_upper_bound=road_model.WALL_GAP + 0.01)[0]
                walls_mask = np.isfinite(d_w).reshape(PX.shape)
            else:
                walls_mask = np.zeros(PX.shape, bool)
            street0 = street
            street, road_stats = road_model.apply(street, h_p, sp, dsm_at, PX, PY, inside("road_carriage"), paved_p, water,
                                                  walls_mask, land, g, under=inside("decks"), core=(x0, y0, x1, y1))
            if road_stats.get("road_cells"):
                # Each patch it changed, kept only where no car street rides worse for it,
                # judged on the ground as built below (the blends back to the city pass near
                # walls and outlines included), over the tile and its margin: a patch at a
                # tile's corner has its cliff in the neighbours.
                rp = int(np.ceil((NEAR + BLEND) / g)) + 2
                d_paved_p = distance_transform_edt(~padded(targets, meta, "paved", PAD + rp))[rp:-rp, rp:-rp] * g
                d_wall_p = (cKDTree(walls[:, :2]).query(np.c_[PX.ravel(), PY.ravel()], distance_upper_bound=NEAR + BLEND + 1)[0].reshape(PX.shape)
                            if len(walls) else np.full(PX.shape, np.inf))
                wp_p = np.clip((d_paved_p - NEAR) / BLEND, 0, 1)
                ws_p = np.clip((d_wall_p - NEAR) / BLEND, 0, 1) * (side_p != WATER) * ~np.isin(side_p, list(pads))
                hold_p = soften(hold)
                far_pp = np.where(np.isfinite(far_p), far_p, h_p)
                far_pp = far_pp * (1 - hold_p) + h_p * hold_p
                ground_p = lambda s: h_p * (1 - ws_p) + (np.where(np.isfinite(s), s, h_p) * (1 - wp_p) + far_pp * wp_p) * ws_p
                info = {}
                _, refused, back = road_model.accept(ground_p(street0), ground_p(street), (held_at or {}).get("car_lines"),
                                                     (x0 - PAD * g, y0 - PAD * g, g, g), forced=forced[0] if forced else None,
                                                     forced_small=forced[1] if forced else None,
                                                     joins=(held_at or {}).get("joins"), info=info)
                street = street * (1 - back) + street0 * back
                road_stats.update(refused=len(refused), refused_cells=sum(r[0] for r in refused),
                                  refused_seam=sum(r[4] == "seam" for r in refused),
                                  refused_worst=sorted(refused, key=lambda r: -r[0])[:5],
                                  rest_back=info.get("rest_back", 0), _kept=info.get("kept"),
                                  # (What was put back, whole: not `back`, whose fade round
                                  # the small change put back, read as put back by the next
                                  # round, grew a cell and a half a round; council #11.)
                                  _whole=info.get("whole"), _gone=info.get("gone"))
        # The ground as below (step 2's blends, the held patches' too), over the margin as
        # well, for the walls' sides (`wall_sides`): a neighbour's wall reads it the same.
        hold_p = soften(hold)
        rp = int(np.ceil((NEAR + BLEND) / g)) + 2
        wp_p = np.clip((distance_transform_edt(~padded(targets, meta, "paved", PAD + rp))[rp:-rp, rp:-rp] * g - NEAR) / BLEND, 0, 1)
        far_pp = np.where(have_p, far_p, h_p)
        far_pp = far_pp * (1 - hold_p) + h_p * hold_p
        ground_p = np.where(np.isfinite(street), street, h_p) * (1 - wp_p) + far_pp * wp_p
        lidar_p, face_p = sp, d_face
        street, held = street[PAD:-PAD, PAD:-PAD], (part * off)[PAD:-PAD, PAD:-PAD]  # (held: how far it moved)
        street = np.where(np.isfinite(street), street, h)
        # (A held patch is the city pass off paved ground too, where the dense model would
        # come in: that motorway's verges fell 8 m beside its held carriageways.)
        hold = hold_p[PAD:-PAD, PAD:-PAD]
        far = far * (1 - hold) + h * hold
    else:
        street, ground_p, lidar_p, face_p = h, None, None, None
    wp = np.clip((d_paved - NEAR) / BLEND, 0, 1)
    ws = np.clip((d_wall - NEAR) / BLEND, 0, 1) * (side != WATER) * ~np.isin(side, list(pads))
    if "cover" in t:
        rc = int(np.ceil((COVER_NEAR + BLEND) / g)) + 2
        d_cover = distance_transform_edt(~padded(targets, meta, "cover", rc))[rc:-rc, rc:-rc] * g
        ws = ws * np.where(paved, 1.0, np.clip((d_cover - COVER_NEAR) / BLEND, 0, 1))
    ground = street * (1 - wp) + far * wp
    new = h * (1 - ws) + ground * ws
    lines = lines.copy()
    was_flat = np.abs(lines[:, 2] - lines[:, 3]) < STEP_REAL
    sided = 0
    if ground_p is not None and len(walls):
        # Near a wall each side's ground PUSH m out, where that bears the wall out (the
        # module's docstring, step 2), and the outline's heights the same.
        origin = (x0 - PAD * g, y0 - PAD * g)
        side_p = padded(targets, meta, "side", PAD)
        side_p = np.where(np.isnan(side_p), -1, side_p) if side_p.dtype.kind == "f" else side_p
        tops, oks, norms = [], [], []
        for w, lengths in outlines:
            hs, ok, nrm = wall_sides(w, lengths, ground_p, side_p, origin, g, pads, lidar_p)
            keep = np.abs(w[:, 2] - w[:, 3]) >= STEP_REAL
            tops.append(hs[keep]), oks.append(ok[keep]), norms.append(nrm[keep])
        tops, oks, norms = np.concatenate(tops), np.concatenate(oks), np.concatenate(norms)
        # (Not on a wall's street side, where the outline keeps its heights below: the ground
        # moved and the outline not left a step between them along the street, 2.5 m on
        # nábřeží Kapitána Jaroše, 11 of the road gate's places; 8 December 2026.)
        street_w = street_side(walls[:, :2], norms)
        d, idx = cKDTree(walls[:, :2]).query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=NEAR + BLEND + 1)
        d, idx = d.reshape(ny, nx), idx.reshape(ny, nx)
        q = np.where(np.isfinite(d), idx, 0)
        # (Its side of the outline by where it lies as well as by its label: round the end
        # of a terrace the plain ground is on both, the high side and the low.)
        across = (X - walls[q, 0]) * norms[q, 0] + (Y - walls[q, 1]) * norms[q, 1]
        along = np.abs((X - walls[q, 0]) * norms[q, 1] - (Y - walls[q, 1]) * norms[q, 0])
        left = across >= 0
        # (And square to it, not on past the end of an outline, where the high ground
        # goes on round the end of a terrace.)
        square = along <= np.maximum(0.75, np.abs(across))
        own = np.where(left & (side == walls[q, 4]) & ~street_w[q, 0], tops[q, 0],
                       np.where(~left & (side == walls[q, 5]) & ~street_w[q, 1], tops[q, 1], np.nan))
        # (Not on paved ground, the road model's and the LiDAR's: a dense line along a
        # street's bank gave the carriageway the bank's top, Radlická.)
        borne = np.isfinite(d) & oks[q] & np.isfinite(own) & square & (side != WATER) & ~np.isin(side, list(pads)) & ~paved
        # The ground, where it is the side's own (a street sloping along the wall stays
        # sloping); where it strays off it, the wall's smear, the side's height.
        w = np.clip((np.abs(ground - np.where(borne, own, ground)) - SMEAR[0]) / (SMEAR[1] - SMEAR[0]), 0, 1)
        # (Further out only where the LiDAR there is nearer the side's height than the
        # ground is: a smear. Level ground beside a ditch that the side's reads ran down
        # kept its own.)
        scan, face_c = lidar_p[PAD:-PAD, PAD:-PAD], face_p[PAD:-PAD, PAD:-PAD]
        with np.errstate(invalid="ignore"):
            w *= ~np.isfinite(scan) | (np.abs(scan - np.nan_to_num(own)) + SMEAR[0] < np.abs(ground - np.nan_to_num(own)))
        # (Within PUSH[0] m of the outline, where the LiDAR has a face, the face itself,
        # which it smears too: the side's height.)
        w = np.where(borne & (d < PUSH[0]) & (face_c <= PUSH[0] + 0.5), 1.0, w)
        # (Fading out towards the tile's edge: the sides' labels are each tile's own, so
        # the two tiles at a seam can judge the same wall apart, and broke the ground
        # there by metres. Near the seam both keep the ground as it was.)
        edge = np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y))
        fade = np.clip((edge - EDGE[0]) / (EDGE[1] - EDGE[0]), 0, 1)
        new = np.where(borne, (ground * (1 - w) + np.nan_to_num(own) * w) * fade + new * (1 - fade), new)
        use = borne & (w * fade > 0)
        sided = float(use.mean())
        hs, ok, nrl = wall_sides(lines, meta.get("lengths"), ground_p, side_p, origin, g, pads, lidar_p)
        # (The outline the same, and not on its street side, whose height is the street's: a
        # wall's top beside a street at its foot still takes its read, and the ground behind it.)
        f = np.clip((np.minimum(np.minimum(lines[:, 0] - x0, x1 - lines[:, 0]), np.minimum(lines[:, 1] - y0, y1 - lines[:, 1])) - EDGE[0]) / (EDGE[1] - EDGE[0]), 0, 1)
        street_l = street_side(lines[:, :2], nrl)
        f = np.where(ok, f, 0.0)[:, None] * ~street_l
        lines[:, 2:4] = np.where(f > 0, lines[:, 2:4] * (1 - f) + np.nan_to_num(hs) * f, lines[:, 2:4])
        # A street side's height is the street's, not one the lattice smeared up the wall: where
        # the ground just out on that side, on its own label (the street, which no wall moves),
        # is more than STREET_SMEAR m off it, the ground's. At the north end of the tram's ramp
        # by Mezi Vodami the outline's foot stood 5.6 m up the face over a street at 195 m, a
        # spike of ground up the wall.
        for c, sgn, lab in ((0, 1.0, lines[:, 4]), (1, -1.0, lines[:, 5])):
            rc = [(lines[:, 1] + sgn * nrl[:, 1] * STREET_OUT - y0) / g, (lines[:, 0] + sgn * nrl[:, 0] * STREET_OUT - x0) / g]
            hg = map_coordinates(new, rc, order=1, mode="nearest")
            lg = map_coordinates(side.astype(float), rc, order=0, mode="nearest")
            # A street overhead is no guide to either bank of a river. Keep
            # the waterline from the target, as wall_sides does.
            fix = street_l[:, c] & (lg == lab) & (np.abs(hg - lines[:, 2 + c]) > STREET_SMEAR)
            fix &= (lines[:, 4] != WATER) & (lines[:, 5] != WATER)
            lines[fix, 2 + c] = hg[fix]
        lines[:, 2:4] = lone_jumps(lines, meta.get("lengths"))
    # An outline that is no wall takes the new ground's height on both sides: with the
    # lattice's it pinned a crease along the lattice's zigzag. (No wall in the target is none
    # here either: where a terrace's corner meets two others, a flat outline took the ramp's
    # top on one side, a wall 4 m high, Mezi Vodami.)
    rib_cells = road_cells = 0
    if roads and roads[0]:
        # Over the tile and its margin, then cut back to the tile: the ground beside a
        # carriageway takes the street's change out to CORRIDOR m, and a carriageway just
        # past the tile's edge is the neighbour's. On the tile alone the change stopped at
        # the edge on one side and not the other, steps of 0.1-0.3 m along the seams
        # (car streets' seams over 0.1 m: 86 → 600 in the first city build, 10 December).
        geo = held_at or {}
        ribs, under, outline = roads
        if ground_p is not None:
            QX, QY = PX, PY
            before_q = margin_ground(new, ground_p, rd.h_p, walls, PX, PY, padded(targets, meta, "side", PAD), pads)
            lid = rd.sp
            water_q = padded(targets, meta, "side", PAD) == WATER
        else:
            QX, QY, before_q, lid, water_q = X, Y, new, (rd.sp[PAD:-PAD, PAD:-PAD] if scan_at is not None else None), side == WATER
        carriage = shapely.contains_xy(geo["road_carriage"], QX, QY) if geo.get("road_carriage") is not None else None
        if outline is not None and carriage is not None:
            # (And the carriageways as the tiles draw them, the survey's kerb to kerb, where
            # a station's width reaches: `surface_at` keeps each ribbon inside its own.)
            carriage = carriage | shapely.contains_xy(outline, QX, QY)
        dsm = None
        roof = shapely.contains_xy(geo["tunnels"], QX, QY) if geo.get("tunnels") is not None else None
        if dsm_at is not None and carriage is not None and carriage.any():
            dsm = np.full(QX.shape, np.nan)
            at = dsm_cells(QX, QY, carriage, roof, under)
            dsm[at] = dsm_at(QX[at], QY[at])
        out, lines, _ = road_ribbons.apply(before_q, lines, QX, QY, ribs, carriage, water_q, walls, lid, dsm, roof)
        if QX is not X:
            out = out[PAD:-PAD, PAD:-PAD]
        road_cells = int((np.abs(out - new) > 0.05).sum())
        new = out
    if ribbons:
        geo = held_at or {}
        carriage = shapely.contains_xy(geo["road_carriage"], X, Y) if geo.get("road_carriage") is not None else None
        lid = rd.sp[PAD:-PAD, PAD:-PAD] if scan_at is not None else None
        new, lines, rib_cells = tram_ribbons.apply(new, lines, X, Y, ribbons, carriage, side == WATER, walls, lid)
    rail_cells = 0
    if rails:
        # (Over the tile and its margin, as the car streets' above.)
        geo = held_at or {}
        if ground_p is not None:
            QX, QY, side_q = PX, PY, padded(targets, meta, "side", PAD)
            before_q = margin_ground(new, ground_p, rd.h_p, walls, PX, PY, side_q, pads)
            lid = rd.sp
        else:
            QX, QY, side_q, before_q, lid = X, Y, side, new, (rd.sp[PAD:-PAD, PAD:-PAD] if scan_at is not None else None)
        carriage = shapely.contains_xy(geo["road_carriage"], QX, QY) if geo.get("road_carriage") is not None else None
        # (Held as water is: a flat pad, and the ground over a railway tunnel's mouth, which
        # a bed's end at the face would dent.)
        kept = (side_q == WATER) | np.isin(side_q, list(pads))
        was_sides = lines[:, 2:4].copy()
        out, lines, _ = rail_ribbons.apply(before_q, lines, QX, QY, rails, carriage, kept, walls, lid)
        # (And their outlines keep their heights: the LiDAR has no face at a tunnel's mouth,
        # so the face beside the next track's bed counted as the lattice's bulge and was
        # levelled, a hole in the wall over Libeň's west mouth.)
        own = np.isin(lines[:, 4], list(pads)) | np.isin(lines[:, 5], list(pads))
        lines[own, 2:4] = was_sides[own]
        if QX is not X:
            out = out[PAD:-PAD, PAD:-PAD]
        rail_cells = int((np.abs(out - new) > 0.05).sum())
        new = out
    cut_rows = []
    if held_at and held_at.get("cut_paths"):
        new, cut_rows = path_cuttings(new, gx, gy, held_at["cut_paths"], rd.sp[PAD:-PAD, PAD:-PAD] if scan_at is not None else None, side, lines)
    flat = was_flat | (np.abs(lines[:, 2] - lines[:, 3]) < STEP_REAL)
    if flat.any():
        at = own_ground(new, side, lines[flat], x0, y0, g)
        if (~flat).any():
            # (At a corner it shares with a wall, the wall's height on the side they share: the
            # ground's there is read off the wall's face, between its top and its foot.)
            wall = lines[~flat]
            d, q = cKDTree(wall[:, :2]).query(lines[flat, :2], distance_upper_bound=0.02)
            w = wall[np.where(np.isfinite(d), q, 0)]
            for c in (4, 5):
                lab = lines[flat, c]
                at = np.where(np.isfinite(d) & (w[:, 4] == lab), w[:, 2], np.where(np.isfinite(d) & (w[:, 5] == lab), w[:, 3], at))
        lines[flat, 2] = at
        lines[flat, 3] = at
    runs = kerbs_in(kerbs, meta["box"], lines, side, g)
    kerb_rows = []
    for p, s in runs:
        hk = map_coordinates(new, [(p[:, 1] - y0) / g, (p[:, 0] - x0) / g], order=1, mode="nearest")
        kerb_rows.append(np.c_[p, hk, hk, np.full(len(p), s), np.full(len(p), s)])
    kerb_rows += cut_rows
    if scan_at is None:
        road_stats = {}
    whole, gone, kept = road_stats.pop("_whole", None), road_stats.pop("_gone", None), road_stats.pop("_kept", None)
    stats = dict(**{f"road_{k}" if not k.startswith("road") else k: v for k, v in road_stats.items()}, _whole=whole, _gone=gone, _kept=kept, ipr=float((ws * wp * have).mean()), lidar=float((ws * (1 - wp) * (scan_at is not None)).mean()),
                 held=float((held[paved] > AGREE).mean()) if paved.any() else 0.0,  # (paved ground moved back to the city pass)
                 kerbs=len(runs), wall_sided=sided, ribbon_cells=rib_cells, road_ribbon_cells=road_cells, rail_ribbon_cells=rail_cells, kerb_m=round(sum((len(p) - 1) * KERB_EVERY for p, _ in runs)),
                 moved=float(np.median(np.abs(new - h)[ws > 0])) if (ws > 0).any() else 0.0)
    return new.astype(np.float32), lines, kerb_rows, stats


CUT_FACE = 1.5  # m: a footway's cutting under a track's deck has a face where its sides stand this much over it
CUT_SEARCH = (0.0, 3.5)  # m past a footway's half width where its cutting's face is looked for
CUT_EDGE = 0.25  # m either side of the face: the lines along its top and its foot
CUT_CLEAR = 0.75  # m from an outline that a footway's cutting's face takes no lines of its own
CUT_PAST = 1.0  # m on past the underpass's ends that its cutting is looked for (beyond, the paths along the embankment's foot)


def path_cuttings(new, gx, gy, paths, scan, side, lines=None):
    """A footway's cutting under a track's own deck (structures.cuttings, `cut_paths` in
    `held_ground`: [(points, width)]): its floor the LiDAR's (the scan's model of the ground
    runs on through the underpass; the surface had a hump 1.6 m high on it between the two
    tracks by Mezi Vodami), and each face a line along its top and one along its foot,
    CUT_EDGE m either side, as kerbs (one height each: the side labels are the same plain
    ground either side, so an outline with two heights would be no step). Without them the
    mesh made a sawtooth of each 3.9 m face. Not where the face is already an outline's
    (`lines`, within CUT_CLEAR m) or its two sides have two labels (a terrace's edge, which
    has one): beside one, the mesh made slivers of two heights, 42 cracks. The face is where the surface steps most,
    CUT_SEARCH off the footway's edge, at each point along it (the terrain model's cutting is
    narrower under the tracks than at its ends), and runs as far as it is CUT_FACE high, no
    further: it ends where the embankment does. The new surface and the lines, as
    kerbs_in's rows."""
    g = gx[1] - gx[0]
    at = lambda grid, q: map_coordinates(grid, [(q[:, 1] - gy[0]) / g, (q[:, 0] - gx[0]) / g], order=1, mode="nearest")  # noqa: E731
    box = shapely.box(gx[0], gy[0], gx[-1], gy[-1])
    new, rows = new.copy(), []
    outline = cKDTree(lines[:, :2]) if lines is not None and len(lines) else None
    label = lambda q: map_coordinates(side.astype(float), [(q[:, 1] - gy[0]) / g, (q[:, 0] - gx[0]) / g], order=0, mode="nearest")  # noqa: E731
    for pts, width in paths:
        a, b = pts[0] - pts[1], pts[-1] - pts[-2]
        a, b = a / (np.hypot(*a) or 1), b / (np.hypot(*b) or 1)
        line = shapely.LineString(np.vstack([pts[0] + a * CUT_PAST, pts, pts[-1] + b * CUT_PAST]))
        us = np.arange(0.0, line.length + 1e-6, KERB_EVERY)
        c = shapely.get_coordinates(shapely.line_interpolate_point(line, us))
        d = shapely.get_coordinates(shapely.line_interpolate_point(line, np.minimum(us + 0.5, line.length))) \
            - shapely.get_coordinates(shapely.line_interpolate_point(line, np.maximum(us - 0.5, 0)))
        n = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
        offs = np.arange(width / 2 + CUT_SEARCH[0], width / 2 + CUT_SEARCH[1] + 1e-6, 0.25)
        faces = []
        for sgn in (1.0, -1.0):
            # (Where it steps most over half a metre, how high over a metre.)
            jumps = np.array([at(new, c + n * sgn * (o + 0.25)) - at(new, c + n * sgn * (o - 0.25)) for o in offs])
            o = median_filter(offs[np.argmax(jumps, axis=0)], size=5, mode="nearest")
            jump = at(new, c + n * sgn * (o[:, None] + 0.5)) - at(new, c + n * sgn * (o[:, None] - 0.5))
            face = jump >= CUT_FACE
            mine = face & (label(c + n * sgn * (o[:, None] + 0.5)) == label(c + n * sgn * (o[:, None] - 0.5)))
            if outline is not None:
                mine &= outline.query(c + n * sgn * o[:, None])[0] > CUT_CLEAR
            faces.append((sgn, o, face, mine))
        on = faces[0][2] | faces[1][2]  # (the floor: where either face stands, outlined or not)
        if not on.any():
            continue
        # The floor between the faces, where either stands: the scan's, where it is lower.
        if scan is not None:
            lo = np.minimum(faces[0][1], faces[1][1]) - CUT_EDGE
            cells = shapely.points(np.c_[np.tile(gx, len(gy)), np.repeat(gy, len(gx))])
            u, near = shapely.line_locate_point(line, cells), shapely.distance(line, cells)
            k = np.clip(np.round(u / KERB_EVERY).astype(int), 0, len(us) - 1)
            floor = ((near <= lo[k]) & on[k] & (u > 0) & (u < line.length)).reshape(new.shape) & np.isfinite(scan)
            new = np.where(floor & (scan < new), scan, new)
        for sgn, o, _, face in faces:
            r = 0
            while r < len(face):
                if not face[r]:
                    r += 1
                    continue
                q = r
                while q + 1 < len(face) and face[q + 1]:
                    q += 1
                if q - r >= 2:
                    seg = slice(r, q + 1)
                    out = n[seg] * sgn
                    oo = o[seg][:, None]
                    for p, hp in ((c[seg] + out * (oo + CUT_EDGE), at(new, c[seg] + out * (oo + CUT_EDGE + 0.5))),
                                  (c[seg] + out * (oo - CUT_EDGE), at(new, c[seg] + out * (oo - CUT_EDGE - 0.5)))):
                        inside = shapely.contains_xy(box, p[:, 0], p[:, 1])
                        if inside.sum() >= 2:
                            p, hp = p[inside], hp[inside]
                            s = label(p)
                            rows.append(np.c_[p, hp, hp, s, s])
                r = q + 1
    return new, rows


def write_same(path: Path, data: bytes):
    """Write `data` to `path` unless the file already holds exactly that. A tile that
    comes out as before keeps its file, and with it the disk blocks it shares with
    copies of the map (APFS clones of a build: a full re-mesh rewrote every tile's 1.4 MB
    surface, 21 GB, even where nothing had changed)."""
    try:
        if path.stat().st_size == len(data) and path.read_bytes() == data:
            return
    except FileNotFoundError:
        pass
    path.write_bytes(data)


def write_surface(out: Path, t, new, lines, kerb_rows):
    nx, ny = t["meta"]["nx"], t["meta"]["ny"]
    k = t["meta"]["k"]
    write_same(out / f"{k}.grid.bin", new.tobytes() + t["raw"][4 * nx * ny:])
    write_same(out / f"{k}.lines.bin", lines.astype(np.float32).tobytes())
    kr = np.concatenate(kerb_rows) if kerb_rows else np.zeros((0, 6))
    write_same(out / f"{k}.kerbs.bin", kr.astype(np.float32).tobytes())
    meta = dict(t["meta"], kerbs=[len(r) for r in kerb_rows])
    write_same(out / f"{k}.json", json.dumps(meta).encode("utf-8"))


BLOCK = (4, 16)  # tiles a process takes at a time, columns by rows: its neighbours and IPR's sheets read once for it
TARGET_RUN = 16  # tiles of the target one process makes (a fresh process for each run)


def blocks(keys, jobs):
    """The tiles in BLOCK-sized blocks, each row by row; smaller blocks where that would
    leave fewer than twice `jobs` (a small area)."""
    ij = sorted(tuple(map(int, k.split("_"))) for k in keys)
    size = BLOCK
    while True:
        out: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for i, j in ij:
            out.setdefault((i // size[0], j // size[1]), []).append((i, j))
        if len(out) >= 2 * jobs or size == (1, 1):
            break
        size = (max(1, size[0] // 2), max(1, size[1] // 2))
    return [[f"{i}_{j}" for i, j in sorted(b, key=lambda t: (t[1], t[0]))] for _, b in sorted(out.items())]


def _on_grid(folder, i, j, meta, key, tiles):
    """`key` ("whole": the patches put back, "gone": the small change put back, "kept": the
    patches kept) of tiles `tiles` (offsets round (i, j)) from `folder`, on tile (i, j)'s
    grid and margin. (A file from before 6 December has "back", the patches and the small
    change put back with the fade round it, in place of "whole" and "gone": it is read as
    "whole".)"""
    g, (x0, y0) = meta["grid"], meta["box"][:2]
    shape = (meta["ny"] + 2 * PAD, meta["nx"] + 2 * PAD)
    out = np.zeros(shape, bool)
    for a, b in tiles:
        f = folder / f"{i + a}_{j + b}.npz"
        if not f.exists():
            continue
        d = np.load(f)
        if key in d:
            m = d[key]
        elif key == "whole" and "back" in d:
            m = d["back"]
        else:
            continue
        dr = int(round((float(d["y0"]) - (y0 - PAD * g)) / g))
        dc = int(round((float(d["x0"]) - (x0 - PAD * g)) / g))
        r0, c0 = max(dr, 0), max(dc, 0)
        r1, c1 = min(dr + m.shape[0], shape[0]), min(dc + m.shape[1], shape[1])
        if r1 > r0 and c1 > c0:
            out[r0:r1, c0:c1] |= m[r0 - dr:r1 - dr, c0 - dc:c1 - dc]
    return out


ROUND = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
ROUNDS = 8  # of --road-refused at most; tiles still at odds after them fail the build


def refused_round(folder, i, j, meta):
    """The road model's refusals by tile (i, j) and its neighbours, as `--road-refused`
    left them (`folder`/<tile>.npz: the patches put back, over each tile and its margin), on
    tile (i, j)'s grid and margin; None if there are none."""
    whole, gone = _on_grid(folder, i, j, meta, "whole", ROUND), _on_grid(folder, i, j, meta, "gone", ROUND)
    return (whole, gone) if whole.any() or gone.any() else None


def at_odds(folder, k):
    """Does tile k keep a patch that one of its neighbours put back (`--road-refused`)?"""
    i, j = map(int, k.split("_"))
    f = folder / f"{k}.npz"
    if not f.exists():
        return False
    d = np.load(f)
    kept = d["kept"]
    if not kept.any():
        return False
    g = float(d["g"])
    meta = dict(grid=g, box=[float(d["x0"]) + PAD * g, float(d["y0"]) + PAD * g], ny=kept.shape[0] - 2 * PAD, nx=kept.shape[1] - 2 * PAD)
    theirs = _on_grid(folder, i, j, meta, "whole", [o for o in ROUND if o != (0, 0)])
    return bool((theirs & kept).any())


class Pass:
    """One process's share of the tile pass: what it reads, and the targets and tiles it
    keeps while it needs them (a city's don't fit in memory)."""

    def __init__(self, folder, target, surf, area, local, no_lidar, tol, loose, road=False, refused=None, refused_from=None,
                 deck_joins=False, ribbons=False, road_ribbons=False, rail_ribbons=False):
        self.target, self.surf, self.tiles_dir = Path(target), Path(surf), Path(folder) / "tiles"
        self.laid = self.surf.parent / "rail-heights"  # (kept from run to run, unlike the surfaces)
        # (The road model's refusals, shared at seams: written to `refused`, the neighbours'
        # read from `refused_from`, the last round's, which nothing writes while this one runs.)
        self.refused = Path(refused) if refused else None
        self.refused_from = Path(refused_from) if refused_from else None
        self.deck_joins = deck_joins
        self.ribbons = ribbons
        self.road_ribbons = road_ribbons
        self.rail_ribbons = rail_ribbons
        index = json.loads((Path(folder) / "index.json").read_text(encoding="utf-8"))
        self.lattice = (index["terrain"]["n"], index["terrain"]["step"], index["tile"], index["origin"])
        self.levels: dict[str, np.ndarray | None] = {}
        self.tol, self.loose = tol, loose
        self.dsm_at = None
        if road and not no_lidar:
            from road_height_sources import dsm_sampler
            self.dsm_at = dsm_sampler(LocalToKrovak(local).transform)
        self.dense = DenseSheets(local)
        self.scan_at = None if no_lidar else ipr_lidar.sampler(ipr_lidar.CACHE, local)[0]
        self.kerbs = Kerbs(kerb_lines(area, local))
        self.cache: dict[tuple[int, int], dict | None] = {}
        self.tile_json: dict[str, dict | None] = {}

    def targets(self, i, j):
        if (i, j) not in self.cache:
            self.cache[(i, j)] = read_target(self.target, f"{i}_{j}")
        return self.cache[(i, j)]

    def tile_of(self, key):
        if key not in self.tile_json:
            p = self.tiles_dir / f"{key}.json"
            self.tile_json[key] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        return self.tile_json[key]

    def decks_at(self, x, y):
        """The heights (m a.s.l.) of the map's levels (bridges and tunnels, from the tile's
        .levels.bin) at local (x, y): one per level there, read off the lattice points
        round it that are on the level."""
        n, step, T, (ox, oy) = self.lattice
        k = f"{int((x + ox) // T)}_{int((y + oy) // T)}"
        if k not in self.levels:
            f, tj = self.tiles_dir / f"{k}.levels.bin.gz", self.tile_of(k)
            count = len((tj or {}).get("structures") or [])
            self.levels[k] = (np.frombuffer(gzip.decompress(f.read_bytes()), "<u2").reshape(count, n, n)
                              if count and f.exists() else None)
        lv, tj = self.levels[k], self.tile_of(k)
        if lv is None:
            return []
        bx, by = tj["box"][:2]
        u, v = (x - bx) / step, (y - by) / step
        i, j = int(np.floor(u)), int(np.floor(v))
        out = []
        for grid in lv:
            ws, hs = [], []
            for jj in range(j - 1, j + 3):
                for ii in range(i - 1, i + 3):
                    if 0 <= ii < n and 0 <= jj < n and grid[jj, ii]:
                        d = np.hypot(ii - u, jj - v)
                        if d <= 1.5:
                            ws.append(1 / (d + 0.05))
                            hs.append(grid[jj, ii] / 100 + 100)
            if ws:
                out.append(float(np.average(hs, weights=ws)))
        return out

    def keep(self, i0, j0, i1, j1):
        """Forget the targets and tiles outside columns i0–i1 and rows j0–j1."""
        def out(i, j):
            return not (i0 <= i <= i1 and j0 <= j <= j1)
        for c in [c for c in self.cache if out(*c)]:
            del self.cache[c]
        for c in [c for c in self.tile_json if out(*map(int, c.split("_")))]:
            del self.tile_json[c]

    def tile(self, k):
        """Make tile k's surface and mesh; its report row, or None if it has no target."""
        t1 = time.time()
        i, j = map(int, k.split("_"))
        t = self.targets(i, j)
        if t is None:
            return None
        tj = self.tile_of(k)
        # (And the ground over a railway tunnel's mouth: dtm_heights' `covers`.)
        pads = {int(x["label"]) for x in tj.get("terraces") or [] if "h" in x or x.get("cover")}
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                n = self.targets(i + a, j + b)
                if n is not None and "cover" not in n:
                    covers = [int(x["label"]) for x in (self.tile_of(f"{i + a}_{j + b}") or {}).get("terraces") or [] if x.get("cover")]
                    n["cover"] = np.isin(n["side"], covers)
        held_at = held_ground(self.tile_of, i, j) if self.scan_at is not None else None
        if held_at and held_at.get("joins") and self.deck_joins:
            held_at["joins"] = [(x, y, self.decks_at(x, y)) for x, y in held_at["joins"]]
        forced = refused_round(self.refused_from, i, j, t["meta"]) if self.refused_from else None
        ribbons = tram_ribbons.ribbons(self.tile_of, i, j, self.scan_at) if self.ribbons and self.scan_at is not None else None
        rails = rail_ribbons.ribbons(self.tile_of, i, j, self.scan_at, self.decks_at) if self.rail_ribbons and self.scan_at is not None else None
        roads = None
        if self.road_ribbons and self.scan_at is not None:
            decks = (held_at or {}).get("decks")
            under = (lambda xs, ys: shapely.contains_xy(decks, xs, ys)) if decks is not None else None
            roads = road_ribbons.ribbons(self.tile_of, i, j, self.scan_at, self.dsm_at, under, self.decks_at, with_under=True)
        new, lines, kerb_rows, stats = surface(t, self.targets, self.dense, self.scan_at, pads,
                                               self.kerbs.near(t["meta"]["box"]), held_at, self.dsm_at, forced, ribbons, roads, rails)
        if self.refused:
            masks = {key: stats.pop(f"_{key}", None) for key in ("whole", "gone", "kept")}
            f = self.refused / f"{k}.npz"
            if any(v is not None and v.any() for v in masks.values()):
                m = t["meta"]
                shape = (m["ny"] + 2 * PAD, m["nx"] + 2 * PAD)
                tmp = f.with_suffix(f".{os.getpid()}.tmp")
                with open(tmp, "wb") as fh:
                    np.savez_compressed(fh, **{key: v if v is not None else np.zeros(shape, bool) for key, v in masks.items()},
                                        x0=m["box"][0] - PAD * m["grid"], y0=m["box"][1] - PAD * m["grid"], g=m["grid"])
                tmp.replace(f)  # (whole, for a neighbour reading it now)
            elif f.exists():
                f.unlink()
        for key in ("whole", "gone", "kept"):
            stats.pop(f"_{key}", None)
        write_surface(self.surf, t, new, lines, kerb_rows)
        # (What this ground has along the tile's tracks, for the railway beyond its neighbours' edges: rail_reach.py.)
        m = t["meta"]
        rail_reach.write_laid(self.laid, k, rail_reach.laid_heights(tj.get("rails"), m["box"], new, m["box"][0], m["box"][1], m["grid"]))
        t2 = time.time()
        res = tin.build(self.surf, k, self.tol, self.loose)
        body = gzip.compress(tin.write(res), 9, mtime=0)  # (no time in it: the same mesh, the same file)
        write_same(self.tiles_dir / f"{k}.tin.bin.gz", body)
        check = tin.label_check(res)
        return dict(k=k, points=len(res["P"].xy), extra=sum(len(x) - 1 for x in res["P"].h), breaklines=len(res["steps"]),
                    bytes=len(body), err=round(res["err"], 3), err_paved=round(res["err_paved"], 3),
                    near_worst=round(float(res["near_err"].max()), 3) if len(res["near_err"]) else 0.0,
                    labels_off=check[0], labels_off_m2=round(check[1], 2), **{s: round(v, 3) if isinstance(v, float) else v for s, v in stats.items()},
                    surface_s=round(t2 - t1, 1), fit_s=round(time.time() - t2, 1))


_PASS: dict[tuple, Pass] = {}


def run_block(job):
    """A block of tiles in one process (`build_cache.parallel_map`): their report rows."""
    setup, keys = job
    if setup not in _PASS:
        _PASS.clear()
        _PASS[setup] = Pass(*setup)
    p = _PASS[setup]
    ij = [tuple(map(int, k.split("_"))) for k in keys]
    i0, i1 = min(i for i, _ in ij), max(i for i, _ in ij)
    j1 = max(j for _, j in ij)
    rows = []
    for k, (i, j) in zip(keys, ij):
        p.keep(i0 - 1, j - 1, i1 + 1, j1 + 1)
        row = p.tile(k)
        if row:
            rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("map", help="the map's folder name without _now (ujezd, praha, or a copy such as ujezd-lidar)")
    ap.add_argument("--data", type=Path, default=OUT)
    ap.add_argument("--no-lidar", action="store_true", help="paved ground from the city pass, not the 2023 LiDAR")
    ap.add_argument("--tiles", help="i_j,… (default all)")
    ap.add_argument("--stale", action="store_true",
                    help="only the tiles whose mesh no longer fits their ground or that have none (layers.py says how many)")
    ap.add_argument("--tol", type=float, default=TOL)
    ap.add_argument("--loose", type=float, default=LOOSE)
    ap.add_argument("--keep-target", action="store_true", help="reuse the last tin-target.mjs output")
    ap.add_argument("--road-model", action="store_true",
                    help="car streets' carriageways solved as one surface over the scans (road_model.py)")
    ap.add_argument("--deck-joins", action="store_true",
                    help="trial (with --road-model): a change at a deck's end is judged against the deck's height in "
                         ".levels.bin, not against the ground as it was (for terrain built with ipr_terrain.py --scan-deck-ends)")
    ap.add_argument("--road-refused", action="store_true",
                    help="with --road-model: tiles put back what their neighbours' road model put back at their "
                         "seam, in rounds until none changes (the refusals go in the work folder's road-refused/)")
    ap.add_argument("--tram-ribbons", action="store_true",
                    help="the tram tracks on the ground get their beds from a profile fitted along them (tram_ribbons.py; a trial)")
    ap.add_argument("--rail-ribbons", action="store_true",
                    help="the railway's tracks on the ground get their beds from profiles fitted along them, the tracks "
                         "round a tile solved together and brought to their decks and tunnels (rail_ribbons.py; a trial)")
    ap.add_argument("--road-ribbons", action="store_true",
                    help="the car streets on the ground get their carriageways from profiles fitted along them, "
                         "junctions solved together (road_ribbons.py; a trial, with --road-model for the scans)")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1), help="processes side by side")
    ap.add_argument("--work", type=Path, help="where the target, the surface and the report go (default "
                    ".cache/tin/<map>, or <data>/tin-<map> for a map outside public/data, so window builds "
                    "running side by side keep apart)")
    a = ap.parse_args()
    folder = a.data.resolve() / f"{a.map}_now"
    index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    area = index["area"]
    local = local_crs(area)
    work = a.work or (HERE / ".cache" / "tin" / a.map if a.data.resolve() == OUT.resolve() else a.data.resolve() / f"tin-{a.map}")
    work.mkdir(parents=True, exist_ok=True)
    target = work / "target"
    jobs = max(1, a.jobs)
    settings = dict(format=tin.FORMAT, tol=a.tol, loose=a.loose, lidar=not a.no_lidar, **({"road": True} if a.road_model else {}))
    if a.stale:
        record = tin_record.read(work)
        if record["settings"] != settings:
            record = {"settings": settings, "tiles": {}}
        _, stale = tin_record.fresh(folder / "tiles", index["terrain"], record)
        meshed = {p.name[: -len(".tin.bin.gz")] for p in (folder / "tiles").glob("*.tin.bin.gz")}
        bare = {p.name[: -len(".height.bin.gz")] for p in (folder / "tiles").glob("*.height.bin.gz")} - meshed
        todo = sorted({*stale, *bare}, key=lambda kk: tuple(map(int, kk.split("_"))))
        print(f"{len(stale)} meshes no longer fit and {len(bare)} tiles have none", flush=True)
        if not todo:
            return
        a.tiles = ",".join(todo)
    t0 = time.time()
    if not (a.keep_target and target.exists()):
        for old in (target, work / a.map):
            if old.exists():
                shutil.rmtree(old)
        have = {p.name[:-5] for p in (folder / "tiles").glob("*_*.json")}
        if a.tiles:
            # (The neighbours too: the distances to paved ground and walls reach across.)
            want = set()
            for kk in a.tiles.split(","):
                i, j = map(int, kk.split("_"))
                want |= {f"{i + di}_{j + dj}" for di in (-1, 0, 1) for dj in (-1, 0, 1)}
            have &= want
        order = sorted(have, key=lambda kk: tuple(map(int, kk.split("_"))))
        cmd = ["node", str(ROOT / "scripts" / "tin-target.mjs"), a.map, "--data", str(a.data.resolve()), "--out", str(work)]
        # (Runs of TARGET_RUN tiles, each in a process of its own, `jobs` at a time: a
        # process gets slower the more tiles it has made, 1.6 times over 150 tiles, and a
        # queue keeps every process busy while the dense centre's runs take longer.)
        runs = [order[n:n + TARGET_RUN] for n in range(0, len(order), TARGET_RUN)]
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            codes = list(pool.map(lambda r: subprocess.run(cmd + ["--tiles", ",".join(r)], stdout=subprocess.DEVNULL).returncode, runs))
        if any(codes):
            raise SystemExit("tin-target.mjs failed")
        (work / a.map).rename(target)
    print(f"target: {time.time() - t0:.1f} s", flush=True)

    keys = a.tiles.split(",") if a.tiles else [p.stem for p in target.glob("*.json")]
    kerb_lines(area, local)  # (made once here if it isn't cached, not in every process)
    surf = work / ("surface-nolidar" if a.no_lidar else "surface")
    if surf.exists():
        shutil.rmtree(surf)
    surf.mkdir(parents=True)
    tiles_dir = folder / "tiles"
    refdir = None
    if a.road_model and a.road_refused:
        refdir = work / "road-refused"
        # (On a run over some tiles, the others' refusals from the last run stay: what those
        # tiles kept and put back is in their meshes still, and the tiles built now must
        # agree with it at their seams. They start as round 0; the tiles built now lose
        # theirs, which this run makes again.)
        last = max(refdir.glob("r*"), key=lambda d: int(d.name[1:]), default=None) if refdir.exists() and a.tiles else None
        keep = {f.name: f.read_bytes() for f in last.glob("*.npz") if f.stem not in set(a.tiles.split(","))} if last else {}
        if refdir.exists():
            shutil.rmtree(refdir)
        refdir.mkdir(parents=True)
        if keep:
            (refdir / "r0").mkdir()
            for name, raw in keep.items():
                (refdir / "r0" / name).write_bytes(raw)
            print(f"road model: {len(keep)} untouched tiles' refusals kept from the last run", flush=True)
    by_key, total = {}, dict(points=0, extra=0, breaklines=0, bytes=0, seconds=0.0)
    t1 = time.time()
    todo = keys
    for rnd in range(1, ROUNDS + 1 if refdir else 2):
        # (Round 1 builds every tile; then, with --road-refused, again each tile that keeps a
        # patch a neighbour put back, until none does. Each round reads the last round's
        # refusals and writes its own beside them, starting from a copy of the last's: what a
        # tile sees doesn't hang on which neighbour happened to finish first.)
        write = read = None
        if refdir:
            write, read = refdir / f"r{rnd}", refdir / f"r{rnd - 1}"
            read = read if read.exists() else None
            write.mkdir()
            for f in read.glob("*.npz") if read else []:
                shutil.copyfile(f, write / f.name)
        setup = (str(folder), str(target), str(surf), area, local, a.no_lidar, a.tol, a.loose, a.road_model,
                 str(write) if write else None, str(read) if read else None, a.deck_joins, a.tram_ribbons, a.road_ribbons, a.rail_ribbons)
        for got in build_cache.parallel_map(run_block, [(setup, b) for b in blocks(todo, jobs)], jobs):
            for row in got:
                row["round"] = rnd
                by_key[row["k"]] = row
                total["seconds"] += row["surface_s"] + row["fit_s"]
                print(json.dumps(row), flush=True)
        if not refdir:
            break
        # (A tile not built this run that keeps a patch a rebuilt one put back is built too,
        # if the target has it.)
        ring = {f"{int(kk.split('_')[0]) + a_}_{int(kk.split('_')[1]) + b_}" for kk in by_key for a_, b_ in ROUND}
        ring = {kk for kk in ring - set(by_key) if (target / f"{kk}.json").exists()}
        todo = [kk for kk in [*keys, *sorted(ring)] if (kk in by_key or kk in ring) and at_odds(write, kk)]
        print(f"road model, round {rnd}: {len(todo)} tiles to build again for their neighbours' refusals", flush=True)
        if not todo:
            break
    if refdir and todo:
        # (Fails at the end, once all that was built is written: their seams don't agree.)
        print(f"road model: after {ROUNDS} rounds {len(todo)} tiles still keep a patch a neighbour put back: {','.join(todo)}", flush=True)
    rows = sorted(by_key.values(), key=lambda r: tuple(map(int, r["k"].split("_"))))
    for row in rows:
        for f in ("points", "extra", "breaklines", "bytes"):
            total[f] += row[f]
    total["wall"] = time.time() - t1
    # What each new mesh was made from (tin_record.py), and the meshes that still fit listed.
    record = tin_record.read(work)
    if record["settings"] != settings:
        record = {"settings": settings, "tiles": {}}
    record["tiles"].update(tin_record.inputs(tiles_dir, index["terrain"], [r["k"] for r in rows]))
    tin_record.write(work, record)
    done, stale = tin_record.fresh(tiles_dir, index["terrain"], record)
    if stale:
        print(f"{len(stale)} tiles keep a mesh that no longer fits, left out: run tin_tiles.py {a.map} --stale")
    index["tin"] = dict(**settings, tiles=done)
    out_index = folder / "index.json"
    if out_index.is_symlink():
        out_index.unlink()  # (a window's map links the built map's: its own copy, not that one)
    out_index.write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
    (work / ("report-nolidar.json" if a.no_lidar else "report.json")).write_text(json.dumps(dict(rows=rows, total=total), indent=1), encoding="utf-8")
    print(json.dumps(dict(map=a.map, tiles=len(rows), **{f: round(v, 1) for f, v in total.items()})))
    if refdir and todo:
        raise SystemExit(3)


if __name__ == "__main__":
    main()
