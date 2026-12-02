"""Crash barriers along motorways and expressways.

OSM maps them (barrier=guard_rail) on some stretches only, so where it has none near a
motorway or trunk carriageway they are put along both its edges: the outer one, and the
one on the central reservation. They are left open wherever another road's surface
meets the carriageway (slip roads, the other carriageway where there is no reservation
between them), and bridges and tunnels have none: a bridge has its parapet.

A mapped barrier the map doesn't mark as on a bridge (no bridge or layer tag) may still
run along one's deck. The game stands every barrier on the ground, so such a stretch
would stand across the street passing under the bridge (Liberecká's deck over
Davídkova). Where a mapped barrier runs beside a bridge's or a tunnel's carriageway, in
its direction, that stretch is left out; one along a road crossing under it stays.
"""

import math

from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

ROADS = ("motorway", "trunk")
OFFSET = 0.5  # m outside the carriageway's edge
MAPPED_NEAR = 8.0  # m: a mapped barrier this close to the edge already stands for it
OPENING = 0.3  # m kept clear of any road surface
SHORTEST = 8.0  # m: a shorter piece is left out
TOLERANCE = 0.25  # m: how far a barrier's line may be straightened
BESIDE_DECK = 3.0  # m past a bridge's carriageway edge a barrier along it stands on its deck
ALONG_DECK = math.radians(30)  # at most this far off the bridge's direction
PIECE = 1.0  # m: a mapped barrier is judged a piece this long at a time


def _lines(g):
    if isinstance(g, LineString):
        return [g] if not g.is_empty else []
    return [ln for ln in getattr(g, "geoms", []) if isinstance(ln, LineString)]


def guard_rails(lines, hws, sides, skip, surfaces, mapped):
    """The barriers' lines: the mapped ones (`mapped`), and for each motorway or trunk
    line (centre lines `lines`, classes `hws`, (left, right) half widths `sides`) not
    marked in `skip` (bridges, tunnels), its two edges where no mapped barrier runs
    near and no road surface (`surfaces`, every car way's polygons) lies."""
    out = [ln for g in mapped for ln in _lines(g) for ln in _off_structures(ln, lines, sides, skip) if ln.length >= 1]
    pick = [k for k, hw in enumerate(hws) if hw in ROADS and not skip[k]]
    if not pick:
        return out
    roads = unary_union(surfaces).buffer(OPENING)
    tree = STRtree(out) if out else None
    for k in pick:
        left, right = sides[k]
        for d in (left + OFFSET, -(right + OFFSET)):
            edge = lines[k].offset_curve(d)
            if tree is not None:
                near = [out[i] for i in tree.query(edge, predicate="dwithin", distance=MAPPED_NEAR)]
                if near:
                    edge = edge.difference(unary_union(near).buffer(MAPPED_NEAR))
            for ln in _lines(edge.difference(roads)):
                if ln.length >= SHORTEST:
                    out.append(ln.simplify(TOLERANCE))
    return out


def _direction(line, d):
    """The direction (radians) of `line` `d` m along it."""
    a = line.interpolate(max(0.0, d - 0.5))
    b = line.interpolate(min(line.length, d + 0.5))
    return math.atan2(b.y - a.y, b.x - a.x)


def _off_structures(rail, lines, sides, skip):
    """`rail` without its stretches along the carriageways marked in `skip` (centre
    lines `lines`, half widths `sides`): those are on a bridge's deck or in a tunnel."""
    decks = [k for k, s in enumerate(skip) if s and lines[k].distance(rail) <= max(sides[k]) + BESIDE_DECK]
    if not decks:
        return [rail]
    n = max(1, math.ceil(rail.length / PIECE))
    keep = []
    for i in range(n):
        a, b = rail.length * i / n, rail.length * (i + 1) / n
        mid = rail.interpolate((a + b) / 2)
        heading = _direction(rail, (a + b) / 2)
        on = False
        for k in decks:
            if lines[k].distance(mid) > max(sides[k]) + BESIDE_DECK:
                continue
            turn = abs(heading - _direction(lines[k], lines[k].project(mid))) % math.pi
            if min(turn, math.pi - turn) <= ALONG_DECK:
                on = True
                break
        keep.append(not on)
    pieces, start = [], None
    for i, k in enumerate([*keep, False]):
        if k and start is None:
            start = i
        elif not k and start is not None:
            a, b = rail.length * start / n, rail.length * i / n
            pts = [rail.interpolate(a), *(p for p in map(Point, rail.coords) if a < rail.project(p) < b), rail.interpolate(b)]
            pieces.append(LineString(pts))
            start = None
    return pieces
