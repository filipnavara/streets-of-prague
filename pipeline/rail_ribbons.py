"""Rail ribbons (a trial, `tin_tiles.py --rail-ribbons`): a railway track on the ground
gets its bed from a profile fitted along the track itself, all the tracks round a tile
solved together, as the car streets' ribbons are (road_ribbons.py) and with the tram
ribbons' way of laying a bed on the surface (tram_ribbons.apply).

The network (`network`): the map's railway tracks round the tile, merged across tiles
and cut where tracks meet (a switch, a crossing), less their stretches on decks and in
tunnels (the tile's `bridgeTracks`). Each stretch on the ground is a piece with a
station every STATION m.

The fit (`fit_network`), one sparse least-squares solve for all the pieces:
- Measurements: the 2023 LiDAR's ground at each station, robustly (a reading counts for
  less the further off the profile it is, by the square from OFF on: a drain, a
  platform's edge, a scan hole; a pit 1.5 m deep and 5 m long moves the line 1 cm). Not within APPROACH of a piece's end at a deck or a tunnel: the map
  draws bridges short, and the LiDAR there is the street under the deck or the hill over
  the mouth.
- Smooth: BEND weighs the profile's curvature. A railway is graded, so it is stiffer
  than a tram's. (And its slope, a hundredth as much as a reading: a stretch no scan saw
  hanging off a switch is level from there, not wherever the solve left it, 295 m down
  in the first trial.)
- Joined: pieces that meet at a node meet at one height there (JOIN): the two legs of a
  switch, the tracks of a crossing.
- Pinned: a piece's end at a deck or a tunnel takes that level's height (`decks_at`,
  the level nearest to what the fit says where its readings stop, within PIN_NEAR), PIN: the
  track runs onto its bridge and into its tunnel without a step.

On the tile's surface the bed, HALF either side of the line, takes the profile, and the
ground beside it follows as the tram ribbons' does (CORRIDOR, short of walls, car
streets and water)."""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import LineString, box
from shapely.ops import substring, unary_union

import tram_ribbons

STATION = 1.0     # m between a profile's stations
BEND = 400.0      # weight of the profile's curvature (second differences at STATION m)
OFF = 0.15        # m: a reading this far off the profile counts for half, one further for less by the square
ROUNDS = 8        # of reweighting
JOIN = 100.0      # weight of two pieces' ends at one node being at one height
PIN = 100.0       # weight of a piece's end at a deck or a tunnel on that level's height
PIN_NEAR = 2.0    # m: only a level this near the fit there (one further is another level: a bridge overhead)
APPROACH = 12.0   # m from a piece's end at a deck or a tunnel where the LiDAR isn't read
ON_LEVEL = 0.5    # m from a stretch on a deck or in a tunnel: a track this near, running along it, is on that level
ALONG = 0.97      # |cos| (14°) between a track and such a stretch for it to run along it
LEVEL_OFF = 0.01  # weight of a profile's slope (first differences): a stretch nothing says the slope of is level
NODE = 0.05       # m: ends this close are one node
REACH = 120.0     # m round the tile that the tracks are fitted over (neighbours fit alike at their seam)
LEAST = 4.0       # m: a shorter piece that meets no other is left as it is
FEW = 3           # readings: a piece with fewer, and no node or level to hold it, is left as it is
HALF = 1.6        # m either side of a track's line that is its bed (the game's ballast is 3.2 m wide)
FADE = 1.0        # m further out over which the bed fades back to the surface
CORRIDOR = 4.0    # m round a bed where the ground the LiDAR has at the bed's height is taken


def _dense(line, every):
    """A line's points `every` m apart at most, with its way along at each."""
    d = np.linspace(0, line.length, max(2, int(np.ceil(line.length / every)) + 1))
    xy = shapely.get_coordinates(shapely.line_interpolate_point(line, d))
    t = np.gradient(xy, axis=0)
    return d, xy, t / np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]


def network(tile_of, i, j, reach=REACH):
    """The railway on the ground round tile (i, j): (pieces, ends). `pieces`: LineStrings
    between nodes; `ends`: {(piece, 0 or -1)} for the ends at a deck or a tunnel.
    A track is on a deck or in a tunnel where it runs along one of the tile's
    `bridgeTracks` (within ON_LEVEL of it, and ALONG): not where it only crosses one. The
    main line north of Vysočany's tunnels runs over both bores at 23°, and cut where they
    pass under it, its ends were brought down 7 m to the tunnels' floor."""
    tile = tile_of(f"{i}_{j}")
    if not tile:
        return [], set()
    rails, covered = [], []
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            t = tile_of(f"{i + a}_{j + b}")
            if not t:
                continue
            rails += [LineString(r["pts"]) for r in t.get("rails") or [] if r.get("kind") == "rail" and len(r["pts"]) > 1]
            covered += [LineString(r["pts"]) for r in t.get("bridgeTracks") or [] if len(r["pts"]) > 1]
    if not rails:
        return [], set()
    near = box(*tile["box"]).buffer(reach)
    merged = shapely.line_merge(unary_union(rails).intersection(near))
    lines = [g for g in shapely.get_parts(merged) if g.geom_type == "LineString" and g.length > 2 * NODE]
    if covered:
        dense = [_dense(c, ON_LEVEL / 2) for c in covered]
        tree, ways = cKDTree(np.concatenate([xy for _, xy, _ in dense])), np.concatenate([t for _, _, t in dense])
    pieces, ends = [], set()
    for line in lines:
        d, xy, t = _dense(line, ON_LEVEL / 2)
        on = np.zeros(len(d), bool)
        if covered:
            for q, hits in enumerate(tree.query_ball_point(xy, ON_LEVEL)):
                on[q] = bool(hits) and bool((np.abs(ways[hits] @ t[q]) >= ALONG).any())
        # (Its runs off every level; an end beside a run on one is an end at a level.)
        edges = np.flatnonzero(np.diff(np.r_[True, on, True].astype(int)))
        for a, b in zip(edges[::2], edges[1::2]):
            if d[b - 1] - d[a] <= 2 * NODE:
                continue
            piece = line if a == 0 and b == len(d) else substring(line, d[a], d[b - 1])
            if a > 0:
                ends.add((len(pieces), 0))
            if b < len(d):
                ends.add((len(pieces), -1))
            pieces.append(piece)
    return pieces, ends


def stations(piece):
    """A piece's stations: (n, 2), evenly spaced, STATION m apart or a little less."""
    s = np.linspace(0, piece.length, max(2, int(np.ceil(piece.length / STATION)) + 1))
    return shapely.get_coordinates(shapely.line_interpolate_point(piece, s))


def nodes(xys):
    """The pieces' ends that meet: [[(piece, 0 or -1), ...]] for each node of two or more."""
    at = defaultdict(list)
    for k, xy in enumerate(xys):
        for e in (0, -1):
            at[(round(xy[e, 0] / NODE / 2), round(xy[e, 1] / NODE / 2))].append((k, e))
    return [v for v in at.values() if len(v) > 1]


def fit_network(pieces, ends, lidar_at, decks_at=None):
    """[(stations (n, 2), heights (n,)) or None] for `pieces`, solved together (the module's
    docstring). `lidar_at(xs, ys)`: the LiDAR's ground, NaN where it has none;
    `decks_at(x, y)`: the heights of the map's levels there."""
    if not pieces:
        return []
    xys = [stations(p) for p in pieces]
    start = np.r_[0, np.cumsum([len(xy) for xy in xys])]
    n = int(start[-1])
    allxy = np.concatenate(xys)
    z = np.asarray(lidar_at(allxy[:, 0], allxy[:, 1]), float)
    have = np.isfinite(z)
    # (No reading near an end at a deck or a tunnel.)
    def approach(k):
        """How many of piece k's stations from an end at a level aren't read: APPROACH m,
        a third of a short piece at most (the 21 m between Libeň's west mouth and the
        bridge it runs onto keeps its middle 7 m)."""
        step = pieces[k].length / (len(xys[k]) - 1)
        return max(1, int(np.ceil(min(APPROACH, pieces[k].length / 3) / step)))

    for k, e in ends:
        m = approach(k)
        sl = slice(start[k], start[k] + m) if e == 0 else slice(start[k + 1] - m, start[k + 1])
        have[sl] = False
    index = lambda k, e: int(start[k] if e == 0 else start[k + 1] - 1)  # noqa: E731
    rows, cols, vals = [], [], []
    r = 0
    for k, xy in enumerate(xys):  # (bend)
        m = len(xy)
        if m >= 3:
            step = pieces[k].length / (m - 1)
            a = np.arange(m - 2) + start[k]
            rr = np.arange(m - 2) + r
            w = np.sqrt(BEND) / step ** 2
            rows += [rr, rr, rr]
            cols += [a, a + 1, a + 2]
            vals += [np.full(m - 2, w), np.full(m - 2, -2 * w), np.full(m - 2, w)]
            r += m - 2
    for k, xy in enumerate(xys):  # (slope, weakly: what nothing else decides is level)
        m = len(xy)
        step = pieces[k].length / (m - 1)
        a = np.arange(m - 1) + start[k]
        rr = np.arange(m - 1) + r
        w = np.sqrt(LEVEL_OFF) / step
        rows += [rr, rr]
        cols += [a, a + 1]
        vals += [np.full(m - 1, -w), np.full(m - 1, w)]
        r += m - 1
    met = nodes(xys)
    for node in met:  # (joined)
        first = index(*node[0])
        for k, e in node[1:]:
            rows += [np.array([r, r])]
            cols += [np.array([first, index(k, e)])]
            vals += [np.array([np.sqrt(JOIN), -np.sqrt(JOIN)])]
            r += 1
    S = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(r, n)) if r else sp.csr_matrix((0, n))
    P = (S.T @ S).tocsc() + sp.eye(n, format="csc") * 1e-9
    zz = np.where(have, z, 0.0)

    def solve(pins):
        w = have.astype(float)
        extra, rhs = np.zeros(n), np.zeros(n)
        for at, level in pins.items():
            extra[at] += PIN
            rhs[at] += PIN * level
        h = None
        for _ in range(ROUNDS):
            h = spla.spsolve(P + sp.diags(w + extra, format="csc"), w * zz + rhs)
            off = np.abs(h - zz)
            w = np.where(have, 1.0 / (1.0 + (off / OFF) ** 2), 0.0)
        return h

    h = solve({})
    pins = {}
    if decks_at is not None:
        for k, e in ends:
            at = index(k, e)
            levels = [v for v in decks_at(*allxy[at]) if np.isfinite(v)]
            # (Against the fit where its readings stop, APPROACH back: on from there it
            # only runs on at the slope it had, down an abutment's.)
            back = min(len(xys[k]) - 1, approach(k))
            ref = h[at + back if e == 0 else at - back]
            if levels:
                level = min(levels, key=lambda v: abs(v - ref))
                if abs(level - ref) <= PIN_NEAR:
                    pins[at] = float(level)
        if pins:
            h = solve(pins)
    # What holds each piece: its own readings, or a node or a level at an end that leads
    # (through pieces so held) to readings.
    held = [int(have[start[k]:start[k + 1]].sum()) >= FEW or index(k, 0) in pins or index(k, -1) in pins for k in range(len(pieces))]
    grew = True
    while grew:
        grew = False
        for node in met:
            if any(held[k] for k, _ in node):
                for k, _ in node:
                    if not held[k]:
                        held[k] = grew = True
    joined = {k for node in met for k, _ in node}
    return [(xys[k], h[start[k]:start[k + 1]]) if held[k] and (pieces[k].length >= LEAST or k in joined) else None
            for k in range(len(pieces))]


def ribbons(tile_of, i, j, lidar_at, decks_at=None):
    """[(stations (n, 2), heights (n,))] for the railway on the ground round tile (i, j)."""
    pieces, ends = network(tile_of, i, j)
    return [r for r in fit_network(pieces, ends, lidar_at, decks_at) if r is not None]


def apply(new, lines, X, Y, ribbons_, carriage=None, water=None, walls=None, lidar=None):
    """The beds on the surface `new`, as tram_ribbons.apply, a railway's width."""
    return tram_ribbons.apply(new, lines, X, Y, ribbons_, carriage, water, walls, lidar, half=HALF, fade=FADE, corridor=CORRIDOR)
