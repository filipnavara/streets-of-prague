"""The railway beyond each tile's edge, for the track the game carries over dips (src/ground.ts,
carriedRails).

The game works a track's height out a tile at a time: where the ground under it falls well
below the grade a railway climbs at, the track is carried on a deck of its own, at the highest
height the ground and the bridges' ends round it allow. Each tile saw only its own stretch of
track, so two tiles laid one track differently at their common edge: one carried it, the next
had it on the ground, a step of up to 16 m (scripts/check-rails.mjs: 117 of them in praha in
December 2026, `seam carried/ground`).

Here each tile gets, for every railway leaving it on the ground, the track beyond its edge:
a point every STEP metres out to REACH, with the height of the ground there (the terrain's
lattice, as the tiles have it), and, where it runs onto a bridge, its last point at the deck's
height there (`deck`), as the tile beyond has the track's end against the deck. The game
reads the ground inside the tile from its own mesh and beyond it from these, so two tiles
work the track out nearly alike where they meet.

Where a tile's ground is a mesh (tin_tiles.py), the track beyond the edge has the mesh's
heights, not the lattice's: tin_tiles.py keeps what each mesh has along its tile's tracks
(`laid_heights`, `write_laid`), and the assembly after it reads them here (`laid`). The
mesh moves the ground under a track by metres where the lattice has a spike or a pit (and
the rail ribbons, rail_ribbons.py, lay the whole bed): by Výstaviště the lattice has a
point 6 m up beside the track, the tile it is in had the bed's level ground and laid its
track on it, and the next tile read the spike and carried its track 5.7 m up to the seam
(28 such seams in praha with the ribbons, 8 with the meshes' heights).
"""
import math
import os
from pathlib import Path

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely import STRtree
from shapely.geometry import LineString, MultiLineString, box
from shapely.ops import linemerge, substring

from tile_heights import TileHeights

STEP = 4.0  # m between the points beyond the edge
REACH = 400.0  # m: as far as a bridge's end can lift a track (src/ground.ts, RAIL_ANCHOR)
ON_DECK = 0.5  # m: a point this close to a stretch of track on a bridge is on it
ALONG = 0.9  # (and running along it, as src/ground.ts matches them)
STAYS = 3.0  # m along the track either way where it must still be on the stretch
STAYS_BY = 0.25  # (within this of it: its own track is the same line; one crossing under at 13 degrees, by Libeň, is 0.7 m off)
JOIN = 0.01  # m: another track's end this close to a line meets it there (joined)
LAID_STEP = 1.0  # m between the heights kept along a mesh's tracks
LAID_NEAR = 1.5  # m: a point of the track this close to one of them has its height


def laid_heights(rails, box, grid, x0, y0, g):
    """The heights a tile's surface (`grid`, rows by columns from x0, y0, `g` m apart) has
    along its railway (`rails`: the tile's, [{kind, pts}]), every LAID_STEP: (n, 3) x, y, z."""
    own, out = shapely.box(*box), []
    for r in rails or []:
        if r.get("kind") != "rail" or len(r["pts"]) < 2:
            continue
        part = LineString(r["pts"]).intersection(own)
        for line in getattr(part, "geoms", [part]):
            if line.geom_type != "LineString" or line.length < 1e-6:
                continue
            at = np.linspace(0.0, line.length, max(2, int(math.ceil(line.length / LAID_STEP)) + 1))
            out.append(shapely.get_coordinates(shapely.line_interpolate_point(line, at)))
    if not out:
        return np.zeros((0, 3))
    xy = np.concatenate(out)
    u, v = (xy[:, 0] - x0) / g, (xy[:, 1] - y0) / g
    a, b = np.clip(np.floor(u).astype(int), 0, grid.shape[1] - 2), np.clip(np.floor(v).astype(int), 0, grid.shape[0] - 2)
    fu, fv = np.clip(u - a, 0, 1), np.clip(v - b, 0, 1)
    z = (grid[b, a] * (1 - fu) + grid[b, a + 1] * fu) * (1 - fv) + (grid[b + 1, a] * (1 - fu) + grid[b + 1, a + 1] * fu) * fv
    return np.column_stack([xy, z])[np.isfinite(z)]


def write_laid(folder, k, rows):
    """Keep a mesh's heights along its tile's tracks (or nothing, for a tile with none)."""
    f = folder / f"{k}.bin"
    if len(rows):
        folder.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_bytes(np.asarray(rows, "<f8").tobytes())
        tmp.replace(f)
    elif f.exists():
        f.unlink()


def joined(lines):
    """The railway's lines joined end to end, and cut where another one's end meets them (a
    switch), but not where two cross in plan: a union of them all cut both at every
    crossing, one track passing under another's bridge too, and the two then met at a
    junction that isn't there. Under Branický most's approach a track with a small bridge of
    its own at the crossing was settled onto the viaduct's level from that junction, 17 m up."""
    if not lines:
        return []
    tree = STRtree(lines)
    ends = [shapely.Point(c) for line in lines for c in (line.coords[0], line.coords[-1])]
    hits = tree.query(ends, predicate="dwithin", distance=JOIN)
    cuts = {}
    for e, k in zip(*hits):
        if k == e // 2:
            continue
        s = lines[k].project(ends[e])
        if JOIN < s < lines[k].length - JOIN:
            cuts.setdefault(int(k), set()).add(round(float(s), 3))
    parts = []
    for k, line in enumerate(lines):
        at = [0.0, *sorted(cuts.get(k, ())), line.length]
        parts += [substring(line, a, b) for a, b in zip(at, at[1:]) if b - a > 1e-6]
    merged = linemerge(MultiLineString(parts))
    return list(getattr(merged, "geoms", [merged]))


def _by(line, x, y):
    """Whether x, y is within STAYS_BY of a stretch of deck track, or past its end."""
    p = shapely.Point(x, y)
    if line.distance(p) <= STAYS_BY:
        return True
    s = line.project(p)
    return s <= 1e-6 or s >= line.length - 1e-6


class RailReach(TileHeights):
    def __init__(self, rails, meta, terrain, tiles_dir, on_levels, laid=None, meshed=None, bridged=None):
        """`laid`: the folder of the meshes' heights along their tracks (write_laid), and
        `meshed`: the tiles whose ground the game draws from a mesh (None: all that have one).
        `bridged`: the tracks OSM tags as on a bridge, as lists of points (None: not known)."""
        super().__init__(meta, terrain, tiles_dir)
        self.laid_dir, self.meshed, self._laid = (Path(laid) if laid else None), meshed, {}
        self.lines = joined([LineString(r["pts"]) for r in rails if r.get("kind") == "rail" and len(r["pts"]) > 1])
        self.tree = STRtree(self.lines) if self.lines else None
        self.on_levels, self._decks = on_levels, {}
        self.bridged = STRtree([LineString(p) for p in bridged]) if bridged else None

    def platform_roofs(self, k, buildings, tracks):
        """Open long platform canopies beside elevated tracks. The renderer
        extrudes from the lowest corner of the footprint, which can be down
        in the street under the viaduct. Measure the canopy from rail level."""
        if self.tree is None or not tracks:
            return
        decks = [(t["level"], LineString(t["pts"])) for t in tracks if t["level"] > 0 and len(t["pts"]) > 1]
        for b in buildings:
            if (b["kind"] != "roof" or not b.get("noIpr") or b.get("minh")
                    or b.get("shelter") or not 3.5 <= b["h"] <= 8):
                continue
            roof = shapely.Polygon(b["rings"][0]).buffer(0)
            length = roof.length / 2
            if length < 25 or roof.area > 10 * length:
                continue
            # A track parallel to most of its length, not one crossing it.
            near = roof.buffer(5)
            if not any(self.lines[i].intersection(near).length >= .75 * length for i in self.tree.query(near)):
                continue
            deck = min(decks, key=lambda pair: pair[1].distance(roof), default=None)
            if not deck or deck[1].distance(roof) > 4:
                continue
            point = shapely.shortest_line(deck[1], roof).coords[0]
            rail = self.level_height(k, deck[0], *point)
            base = min(self.ground(x, y) for x, y in b["rings"][0])
            if rail is not None and 1 < rail - base < 15:
                b["h"] = round(b["h"] + rail - base, 2)
                b["minh"] = round(b["h"] - .3, 2)

    def deck(self, x, y, d=None):
        """The height of the bridge a track at x, y heading `d` (a unit vector) is on (m a.s.l.),
        or None. Only one it runs along, as the game has it (src/ground.ts, builtGround): the
        Semmering's upper viaduct crosses over the line in the valley, and was taken for its deck."""
        k = self.key(x, y)
        if k not in self._decks:
            clip = box(*self.box(k))
            pieces = [{"kind": "rail", "pts": list(g.coords)} for o in (self.tree.query(clip) if self.tree else [])
                      for g in getattr(self.lines[o].intersection(clip), "geoms", [self.lines[o].intersection(clip)])
                      if g.geom_type == "LineString" and len(g.coords) > 1]
            stretches = self.on_levels.rails(k, pieces, kind="rail", heights=self) if self.on_levels and pieces else []
            self._decks[k] = [(s["level"], LineString(s["pts"])) for s in stretches if len(s["pts"]) > 1]
            # (And a railway tunnel's track, which takes the open track's metres along it out
            # of a portal: those lie on its floor, not on the hill over its mouth. At Hlavní
            # nádraží the reach read the hill and the station's tracks were carried 12 m up.)
            for t in getattr(self.on_levels, "tunnel_tracks", []):
                if t["level"] < 0 and len(t["pts"]) > 1:
                    part = LineString(t["pts"]).intersection(clip)
                    self._decks[k] += [(t["level"], g) for g in getattr(part, "geoms", [part])
                                       if g.geom_type == "LineString" and len(g.coords) > 1]
        p = shapely.Point(x, y)
        for level, line in self._decks[k]:
            if line.distance(p) > ON_DECK:
                continue
            if d is not None:
                s = line.project(p)
                a, b = line.interpolate(max(0.0, s - 1)), line.interpolate(min(line.length, s + 1))
                length = math.hypot(b.x - a.x, b.y - a.y)
                if length > 1e-6 and abs((b.x - a.x) * d[0] + (b.y - a.y) * d[1]) < ALONG * length:
                    continue
                # (And it stays on it STAYS further on and back, or the stretch ends there: a yard's track passing under a
                # flyover at 22 degrees is along it by the angle, and Vršovice's were carried
                # 8 m up to the flyover's deck from the next tile.)
                # A switch can diverge right at the shared end (ground.ts staysOn).
                joint = min(s, line.length - s) < .05 and line.distance(p) < .05
                if not joint and not all(_by(line, x + o * d[0], y + o * d[1]) for o in (STAYS, -STAYS)):
                    continue
            return self.level_height(k, level, x, y)
        return None

    def laid(self, x, y):
        """The ground under the track at x, y as the game has it (m a.s.l.): the tile's mesh
        where it has one and its heights along the track were kept, else the lattice."""
        k = self.key(x, y)
        if k not in self._laid:
            f = self.laid_dir / f"{k}.bin" if self.laid_dir and (self.meshed is None or k in self.meshed) else None
            rows = np.frombuffer(f.read_bytes(), "<f8").reshape(-1, 3) if f is not None and f.exists() else None
            self._laid[k] = (cKDTree(rows[:, :2]), rows[:, 2]) if rows is not None and len(rows) else None
        got = self._laid[k]
        if got is not None:
            d, n = got[0].query([x, y], k=2 if len(got[1]) > 1 else 1)
            d, n = np.atleast_1d(d), np.atleast_1d(n)
            if d[0] <= LAID_NEAR:
                if len(d) > 1 and d[1] <= LAID_NEAR and d[0] + d[1] > 1e-9:
                    return float((got[1][n[0]] * d[1] + got[1][n[1]] * d[0]) / (d[0] + d[1]))
                return float(got[1][n[0]])
        return self.ground(x, y)

    def tile(self, k):
        """[{pts: [[x, y, z], …], deck?: True}] for tile k: the railway beyond its edge, each
        from the point where a track leaves it, on the ground."""
        if self.tree is None:
            return []
        own = box(*self.box(k))
        edge = own.exterior
        out = []
        for o in self.tree.query(own.buffer(1)):
            line = self.lines[o]
            inside = line.intersection(own)
            for g in getattr(inside, "geoms", [inside]):
                if g.geom_type != "LineString" or len(g.coords) < 2:
                    continue
                for end, inner in ((g.coords[0], g.coords[1]), (g.coords[-1], g.coords[-2])):
                    if edge.distance(shapely.Point(end)) > 0.01:
                        continue
                    s0 = line.project(shapely.Point(end))
                    # Outward: away from the track's stretch in the tile.
                    sign = -1 if line.project(shapely.Point(inner)) > s0 else 1
                    out_dir = (end[0] - inner[0], end[1] - inner[1])
                    norm = math.hypot(*out_dir) or 1.0
                    heading = (out_dir[0] / norm, out_dir[1] / norm)
                    if self.deck(*end, heading) is not None:
                        continue  # (it leaves on a bridge: the deck is its height)
                    pts, d = [[round(end[0], 2), round(end[1], 2), None]], 0.0
                    deck = False
                    while d < REACH:
                        d = min(d + STEP, REACH)
                        s = s0 + sign * d
                        if s < 0 or s > line.length:
                            break
                        p = line.interpolate(s)
                        if own.contains(p):
                            break  # (back into the tile)
                        q0 = line.interpolate(s - sign * 1.0)
                        norm = math.hypot(p.x - q0.x, p.y - q0.y) or 1.0
                        heading = ((p.x - q0.x) / norm, (p.y - q0.y) / norm)
                        on = self.deck(p.x, p.y, heading)
                        if on is not None:
                            # (Where it runs onto the deck, to a few centimetres: there the
                            # tile beyond cuts its track and lifts it to the deck.)
                            lo, hi = d - STEP, d
                            for _ in range(7):
                                mid = (lo + hi) / 2
                                q = line.interpolate(s0 + sign * mid)
                                if self.deck(q.x, q.y, heading) is None:
                                    lo = mid
                                else:
                                    hi, p, on = mid, q, self.deck(q.x, q.y, heading)
                            pts.append([round(p.x, 2), round(p.y, 2), round(on, 2)])
                            deck = True
                            break
                        z = self.laid(p.x, p.y)
                        if math.isnan(z):
                            break
                        pts.append([round(p.x, 2), round(p.y, 2), round(z, 2)])
                    if len(pts) > 1:
                        pts[0][2] = pts[1][2]  # (the game reads the first point's ground itself)
                        out.append({"pts": pts, **({"deck": True} if deck else {})})
        return out
