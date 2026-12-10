"""Walls the survey hasn't, from IPR's dense terrain model (its Shapefile sheets, see
ipr_terrain.DENSE_TIN): the top edges of its steep triangles, joined into lines.

The technical map's survey draws the city's retaining walls, quays and bridge heads as
lines, and dtm_heights makes a step of the ground at each (`_retaining`). Where it has
none, the ground had no wall: the tram's ramp by Mezi Vodami, a flat top 6.5 m over the
street between vertical walls in the LiDAR and in the dense model alike, came out as a
mound on the 4 m lattice, and as a wavy slope in the mesh. The dense model has such a
wall as a strip of steep triangles, and the edges along its top are straight. These
lines join the survey's (dtm_heights.apply), and the same test decides which stretches
are a step: a bank on a hillside, or a slope, isn't one. Lines on a car street's
carriageway are left out (`off_streets`).

Kept per sheet (the sheet's top edges, S-JTSK), so a window or a rebuild reads them in
moments."""
from __future__ import annotations

import pickle

import numpy as np
import shapely

import build_cache
import ipr_terrain
from ipr_buildings import sheet, sheet_name

STEEP = 0.5  # |normal's z| under this: a triangle steeper than 60°
SPAN = 0.6  # m: and at least this tall from its lowest corner to its highest
TOP = 0.35  # its two highest corners within this share of its height: their edge is on the top
MIN_LENGTH = 8.0  # m: a shorter line is a kerb's or a step's, not a wall
SURVEYED = 1.5  # m: a line this near one of the survey's walls is that wall
VERSION = 1


def top_edges(tris):
    """The top edges of a sheet's steep triangles ((n, 3, 3), x, y, height): (m, 2, 2)."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    normal = np.cross(b - a, c - a)
    nz = np.abs(normal[:, 2]) / np.maximum(np.linalg.norm(normal, axis=1), 1e-9)
    z = tris[:, :, 2]
    steep = (nz < STEEP) & (z.max(1) - z.min(1) >= SPAN)
    t = tris[steep]
    order = np.argsort(-t[:, :, 2], axis=1)
    corner = lambda k: np.take_along_axis(t, order[:, k, None, None].repeat(3, 2), 1)[:, 0]  # noqa: E731
    hi1, hi2, lo = corner(0), corner(1), corner(2)
    # Two corners up and one down: in a wall's strip of triangles, their edges run along the top.
    top = (hi1[:, 2] - hi2[:, 2]) < TOP * (hi1[:, 2] - lo[:, 2])
    return np.stack([hi1[top, :2], hi2[top, :2]], axis=1)


def sheet_edges(name):
    """A dense sheet's top edges (S-JTSK), kept; None without the sheet."""
    path = ipr_terrain.CACHE / f"TER_{name}_shp.zip"
    if not path.exists():
        return None
    cache = ipr_terrain.CACHE / "dense_walls" / f"{name}.pkl"
    key = [VERSION, build_cache.identity(path), build_cache.function_key(top_edges), STEEP, SPAN, TOP]
    got = build_cache.load_pickle(cache, key)
    if got:
        return got["edges"]
    edges = top_edges(ipr_terrain.shp_triangles(path))
    cache.parent.mkdir(parents=True, exist_ok=True)
    build_cache.atomic(cache, pickle.dumps({"key": key, "edges": edges}, protocol=5))
    return edges


def sheets(box):
    """The names of the dense sheets over a box in S-JTSK."""
    x0, y0, x1, y1 = box
    xs, ys = np.arange(x0, x1 + 250, 250), np.arange(y0, y1 + 250, 250)
    return sorted({n for x in np.minimum(xs, x1) for y in np.minimum(ys, y1) if (n := sheet_name(*sheet(x, y)))})


def walls(box, surveyed=()):
    """The dense model's wall lines inside a box in S-JTSK, as (n, 2) arrays, but not those
    along one of the `surveyed` walls ((n, 2) arrays)."""
    edges = [e for name in sheets(box) if (e := sheet_edges(name)) is not None and len(e)]
    if not edges:
        return []
    edges = np.concatenate(edges)
    x0, y0, x1, y1 = box
    inside = ((edges[:, :, 0] >= x0) & (edges[:, :, 0] <= x1) & (edges[:, :, 1] >= y0) & (edges[:, :, 1] <= y1)).any(1)
    edges = edges[inside]
    if not len(edges):
        return []
    lines = shapely.get_parts(shapely.line_merge(shapely.multilinestrings(list(shapely.linestrings(edges)))))
    lines = lines[shapely.length(lines) >= MIN_LENGTH]
    known = [w for w in surveyed if len(w) > 1]
    if known and len(lines):
        near = shapely.buffer(shapely.union_all([shapely.linestrings(w) for w in known]), SURVEYED)
        lines = shapely.get_parts(shapely.difference(lines, near))
        lines = lines[(shapely.get_type_id(lines) == 1) & (shapely.length(lines) >= MIN_LENGTH)]
    return [shapely.get_coordinates(g) for g in lines]


ON_STREET = 0.25  # of a dense line's length on carriageways: the whole line goes
STREET = 0.5  # m past a car street's kerb (OSM's width): a dense line this near its middle is on the carriageway, not a wall beside it


def off_streets(lines, streets):
    """The parts of wall lines ((n, 2) arrays, local metres) not on a car street's
    carriageway (`streets`: (line, half width between the kerbs), local metres). A dense
    line along a carriageway is the edge of a cutting or a bank under the street as OSM
    draws it: made a step, the street's own points took a terrace's top or foot (Radlická,
    a line 1.3 m high along the street's middle, December 2026). A line mostly on a
    carriageway goes whole: its leftover pieces passed the step test on their own, where
    the whole line hadn't, and lowered Legerova over its underpass by a metre. Walls beside
    a street stay: the tram's walled ramp by Mezi Vodami stands between two carriageways."""
    lanes = [line.buffer(half + STREET) for line, half in streets if half > 0 and not line.is_empty]
    if not lines or not lanes:
        return list(lines)
    tree = shapely.STRtree(lanes)
    out = []
    for w in lines:
        line = shapely.linestrings(w)
        hit = tree.query(line, predicate="intersects")
        rest = shapely.difference(line, shapely.union_all([lanes[i] for i in hit])) if len(hit) else line
        if shapely.length(rest) < (1 - ON_STREET) * shapely.length(line):
            continue
        parts = shapely.get_parts(rest)
        out += [shapely.get_coordinates(g) for g in parts if shapely.get_type_id(g) == 1 and shapely.length(g) >= MIN_LENGTH]
    return out
