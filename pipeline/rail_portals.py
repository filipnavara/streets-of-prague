"""Where a railway goes into a tunnel, the track's last metres under the ground over it.

The map lays no track in a railway tunnel (osm_area.py leaves its ways out), and the terrain
doesn't know of one: the ground over a tunnel's mouth is the terrain model's, which runs
over its 10 m between points from the cutting's floor up the embankment or the hill. The
track's last metres before the portal lay on that slope, and the game carried the track
over the cutting in front at the slope's height (src/ground.ts, carriedRails). North of
Vysočany two tracks come out of tunnels under the main lines' embankments, 210-212 m, into
a cutting at 205.5 m and run onto a bridge at 206 m 30 m on: they were carried at 209-211 m
and met the bridge 3.5 and 4.4 m up (scripts/check-rails.mjs).

So here, at each end of a railway that goes on into a tunnel, the track is cut back to
where the ground comes down for good within FLOOR of the lowest it is within LOOK of the portal, if
the ground at the portal stands DEEP or more over that: the track goes into the slope at
the cutting's end, as into the tunnel's mouth. The tiles' rails lose those metres
(layers.py) before the railway beyond each tile's edge is worked out (rail_reach.py), so
two tiles cut one track alike.
"""
import re
import subprocess

import numpy as np
import shapely
from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import LineString
from shapely.ops import unary_union

LOOK = 40.0  # m from the portal: how far out the cutting's floor is looked for
DEEP = 2.0  # m: the ground at the portal over the floor, for the track's end to be buried
FLOOR = 1.0  # m: the track comes out where the ground is within this of the floor
AT = 1.0  # m: a railway's end this close to a tunnel's is at its portal
ON_DECK = 1.0  # m: a point this close to a stretch of track on a bridge is on it
OVERLAP = 1.0  # m: a tile's piece of track loses only what runs along a buried stretch


def portals(crs):
    """The ends of OSM's railway tunnels, in the local metres of `crs`, with their nodes
    where di_tracks moves them (as osm_area.py lays the tracks)."""
    import di_tracks
    if not di_tracks.SOURCE.exists():
        return []
    opl = subprocess.run(["osmium", "cat", "-f", "opl,add_metadata=false", str(di_tracks.SOURCE)],
                         check=True, capture_output=True, text=True, encoding="utf-8").stdout
    nodes, ends = {}, []
    for line in opl.splitlines():
        head, *fields = line.split(" ")
        f = {x[0]: x[1:] for x in fields if x}
        if head[0] == "n":
            nodes[int(head[1:])] = (float(f["x"]), float(f["y"]))
        elif head[0] == "w":
            tags = f.get("T", "")
            if not re.search(r"(?:^|,)railway=rail(?:,|$)", tags) or not re.search(r"(?:^|,)tunnel=(?!no(?:,|$))", tags):
                continue
            ids = [int(n[1:]) for n in f.get("N", "").split(",") if n]
            if len(ids) > 1:
                ends += [ids[0], ids[-1]]
    moves = di_tracks.moved()
    lonlat = [moves.get(di_tracks.key(*nodes[n]), nodes[n]) for n in ends if n in nodes]
    if not lonlat:
        return []
    x, y = Transformer.from_crs(4326, crs, always_xy=True).transform(*np.array(lonlat).T)
    return list(zip(x.tolist(), y.tolist()))


def buried(rails, ends, ground, decks=()):
    """The stretches of railway (LineStrings, each from a portal outwards) under the ground
    over a tunnel's mouth. `rails`: the tiles' rails ({kind, pts}), `ends`: the portals
    (portals), `ground(x, y)`: the ground's height as the tiles have it, `decks`: the
    stretches of track on railway bridges (the terrain's `tracks`, {pts}), where the ground
    under them says nothing: a portal at the end of Vysočany's deck at 206 m had the street
    under it, and 8 m of the track on the deck went."""
    lines = [LineString(r["pts"]) for r in rails if r.get("kind") == "rail" and len(r["pts"]) > 1]
    if not lines or not ends:
        return []
    merged = shapely.line_merge(unary_union(lines))
    merged = list(getattr(merged, "geoms", [merged]))
    at = shapely.points(np.array(ends, dtype=float))
    tree = STRtree(at)
    on = [LineString(d["pts"]).buffer(ON_DECK) for d in decks if len(d["pts"]) > 1]
    on_tree = STRtree(on) if on else None
    out = []
    for line in merged:
        for start in (True, False):
            end = shapely.Point(line.coords[0] if start else line.coords[-1])
            if not len(tree.query(end, predicate="dwithin", distance=AT)):
                continue
            s = np.arange(0.0, min(LOOK, line.length) + 0.5, 1.0)
            pts = shapely.get_coordinates(shapely.line_interpolate_point(line, s if start else line.length - s))
            if on_tree is not None:
                # (Only the stretch on the ground: up to where it runs onto a bridge.)
                hit = np.zeros(len(pts), dtype=bool)
                for k, o in zip(*on_tree.query(shapely.points(pts), predicate="within")):
                    hit[k] = True
                if hit.any():
                    pts, s = pts[:int(np.argmax(hit))], s[:int(np.argmax(hit))]
            z = np.array([ground(x, y) for x, y in pts], dtype=float)
            if len(z) < 3 or not np.isfinite(z[0]) or not np.isfinite(z).any():
                continue
            floor = np.nanmin(z)
            if z[0] - floor < DEEP:
                continue
            # (Past the last point on the way to the lowest still over the floor: the lattice
            # at a cutting's end is uneven, and a dip before a hump left the track's end on it.)
            low = int(np.nanargmin(z))
            over = np.flatnonzero(z[:low + 1] > floor + FLOOR)
            cut = float(s[over[-1] + 1]) if len(over) else 0.0
            if cut <= 0:
                continue
            piece = shapely.ops.substring(line, 0.0, cut) if start else shapely.ops.substring(line, line.length - cut, line.length)
            out.append(piece)
    return out


def trim(items, stretches):
    """The tile's rails without the buried stretches: a piece of track running along one
    loses that part of it (not one only crossing it, a track on the embankment over the
    tunnel)."""
    if not stretches:
        return items
    zones = [s.buffer(0.05, cap_style="flat") for s in stretches]
    tree = STRtree(zones)
    out = []
    for r in items:
        if r.get("kind") != "rail" or len(r["pts"]) < 2:
            out.append(r)
            continue
        line = LineString(r["pts"])
        hits = [zones[k] for k in tree.query(line) if line.intersection(zones[k]).length > OVERLAP]
        if not hits:
            out.append(r)
            continue
        rest = line.difference(unary_union(hits))
        for g in getattr(rest, "geoms", [rest]):
            if g.geom_type == "LineString" and g.length > 0.5:
                out.append({**r, "pts": [[round(x, 2), round(y, 2)] for x, y in g.coords]})
    return out
