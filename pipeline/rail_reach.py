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
"""
import math
from pathlib import Path

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import LineString, box
from shapely.ops import linemerge, unary_union

import tin_record

STEP = 4.0  # m between the points beyond the edge
REACH = 400.0  # m: as far as a bridge's end can lift a track (src/ground.ts, RAIL_ANCHOR)
ON_DECK = 0.5  # m: a point this close to a stretch of track on a bridge is on it
ALONG = 0.9  # (and running along it, as src/ground.ts matches them)


class RailReach:
    def __init__(self, rails, meta, terrain, tiles_dir, on_levels):
        lines = [LineString(r["pts"]) for r in rails if r.get("kind") == "rail" and len(r["pts"]) > 1]
        merged = linemerge(unary_union(lines)) if lines else None
        self.lines = [] if merged is None else list(getattr(merged, "geoms", [merged]))
        self.tree = STRtree(self.lines) if self.lines else None
        self.meta, self.on_levels, self.tiles_dir = meta, on_levels, Path(tiles_dir)
        index = terrain.get("index", {})
        self.n, self.step, self.unit = index.get("n", 63), index.get("step", 4.0), terrain.get("unit", 0.1)
        self.structures = terrain.get("tiles", {})
        self._ground, self._levels, self._decks = {}, {}, {}

    def key(self, x, y):
        T, (x0, y0, _, _) = self.meta["tile"], self.meta["box"]
        return f"{math.floor((x - x0) / T)}_{math.floor((y - y0) / T)}"

    def box(self, k):
        i, j = map(int, k.split("_"))
        T, (x0, y0, x1, y1) = self.meta["tile"], self.meta["box"]
        return (x0 + i * T, y0 + j * T, min(x1, x0 + (i + 1) * T), min(y1, y0 + (j + 1) * T))

    def _bilinear(self, hm, k, x, y, labels=None):
        """Bilinear on the lattice. With `labels` (the ground's: plain ground, water, a
        terrace), from the corners with the nearest corner's label alone, as the game reads a
        step in the ground (src/terrain.ts, heightSampler): across a cutting's wall the
        average put the track's ground metres up the wall, and the track was carried there."""
        bx, by = self.box(k)[:2]
        u = min(self.n - 1.001, max(0.0, (x - bx) / self.step))
        v = min(self.n - 1.001, max(0.0, (y - by) / self.step))
        i, j = int(u), int(v)
        fu, fv = u - i, v - j
        c = hm[j:j + 2, i:i + 2]
        w = np.array([[(1 - fu) * (1 - fv), fu * (1 - fv)], [(1 - fu) * fv, fu * fv]])
        if labels is not None:
            lab = labels[j:j + 2, i:i + 2]
            if (lab != lab[0, 0]).any():
                near = lab[int(round(fv)), int(round(fu))]
                w = np.where(lab == near, w, 0.0)
        w = np.where(np.isnan(c), 0.0, w)
        total = w.sum()
        if total <= 0:
            return float(np.nanmean(c)) if not np.isnan(c).all() else math.nan
        return float((np.nan_to_num(c) * w).sum() / total)

    def ground(self, x, y):
        """The ground's height (m a.s.l.) from the tile's lattice."""
        k = self.key(x, y)
        if k not in self._ground:
            raw = tin_record.heights(self.tiles_dir, k)
            nn = self.n * self.n
            if raw is None:
                self._ground[k] = None
            else:
                hm = np.frombuffer(raw[:nn * 2], dtype="<u2").astype(float).reshape(self.n, self.n) * self.unit + 100
                labels = np.frombuffer(raw[nn * 2:nn * 3], dtype="u1").reshape(self.n, self.n) if len(raw) >= nn * 3 else None
                self._ground[k] = (hm, labels)
        got = self._ground[k]
        return math.nan if got is None else self._bilinear(got[0], k, x, y, got[1])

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
            stretches = self.on_levels.rails(k, pieces, kind="rail") if self.on_levels and pieces else []
            self._decks[k] = [(s["level"], LineString(s["pts"])) for s in stretches if len(s["pts"]) > 1]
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
            return self.level_height(k, level, x, y)
        return None

    def level_height(self, k, level, x, y):
        if k not in self._levels:
            raw = tin_record.level_heights(self.tiles_dir, k)
            count, nn = len(self.structures.get(k, [])), self.n * self.n
            hs = [] if raw is None else np.frombuffer(raw[:count * nn * 2], dtype="<u2").astype(float).reshape(-1, self.n, self.n)
            self._levels[k] = [np.where(h > 0, h / 100 + 100, np.nan) for h in hs]
        for n, s in enumerate(self.structures.get(k, [])):
            if s["kind"] == "bridge" and s["level"] == level and n < len(self._levels[k]):
                h = self._bilinear(self._levels[k][n], k, x, y)
                if not math.isnan(h):
                    return h
        return None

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
                        z = self.ground(p.x, p.y)
                        if math.isnan(z):
                            break
                        pts.append([round(p.x, 2), round(p.y, 2), round(z, 2)])
                    if len(pts) > 1:
                        pts[0][2] = pts[1][2]  # (the game reads the first point's ground itself)
                        out.append({"pts": pts, **({"deck": True} if deck else {})})
        return out
