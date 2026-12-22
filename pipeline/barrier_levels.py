"""Which level a crash barrier stands on, once the tiles are put together (layers.py).

A mapped barrier the map doesn't mark as on a bridge (no bridge or layer tag) may still
run along one's deck: Liberecká's central reservation barrier is one way of 1.7 km, and
where Liberecká crosses Davídkova on its bridge it stood on the ground, across the street
underneath, and stopped every car. Where a barrier runs beside a bridge's or a tunnel's
carriageway, in its direction, it is on that carriageway's level, and the game stands it
on the deck; one along a road crossing under the deck stays on the ground.

(Not in barriers.py: that is the ground layer's, and this runs only at assembly, when
the streets have their levels.)
"""

import math

from shapely import STRtree
from shapely.geometry import LineString, Point

BESIDE_DECK = 3.0  # m past a carriageway's edge a barrier along it stands on its level
ALONG_DECK = math.radians(30)  # at most this far off the carriageway's direction
PIECE = 1.0  # m: a barrier is judged a piece this long at a time
WIDEST = 40.0  # m: no carriageway is wider (where to look for them)


def _direction(line, d):
    """The direction (radians) of `line` `d` m along it."""
    a = line.interpolate(max(0.0, d - 0.5))
    b = line.interpolate(min(line.length, d + 0.5))
    return math.atan2(b.y - a.y, b.x - a.x)


def _level_at(e, line, p):
    """The level of edge `e` (its line `line`) at the point of it nearest `p`."""
    if e.get("levels"):
        s, lv = line.project(p), e["levels"][0][1]
        for d, level in e["levels"]:
            if d <= s:
                lv = level
        return lv
    return e.get("level")


def on_levels(fences, edges):
    """`fences` with each crash barrier cut where it changes level, and each stretch along
    a bridge's or a tunnel's carriageway (`edges`, the tile's car network with its levels)
    given that carriageway's `level`. The rest as they were."""
    # Every carriageway, those on the ground too: the nearest one decides (past a deck's
    # end the street on the ground runs on beside the barrier).
    # Assembly records the surveyed level even when the map has no bridge
    # tag. A whole edge has one level. A partial crossing has several.
    if not any(e.get("level") or any(lv for _, lv in e.get("levels") or []) for e in edges):
        return fences
    decks = [(LineString(e["pts"]), e) for e in edges if len(e["pts"]) > 1]
    tree = STRtree([d[0] for d in decks])
    out = []
    for f in fences:
        if f.get("kind") != "guard_rail" or len(f["pts"]) < 2:
            out.append(f)
            continue
        rail = LineString(f["pts"])
        near = [decks[i] for i in tree.query(rail, predicate="dwithin", distance=WIDEST)]
        if not near:
            out.append(f)
            continue
        n = max(1, math.ceil(rail.length / PIECE))
        levels = []
        for i in range(n):
            s = rail.length * (i + 0.5) / n
            mid, heading = rail.interpolate(s), _direction(rail, s)
            best = None
            for line, e in near:
                d = line.distance(mid)
                if d > (e.get("width") or 0) / 2 + BESIDE_DECK or (best and d >= best[0]):
                    continue
                turn = abs(heading - _direction(line, line.project(mid))) % math.pi
                if min(turn, math.pi - turn) <= ALONG_DECK:
                    best = (d, _level_at(e, line, mid) or None)
            levels.append(best[1] if best else None)
        if not any(levels):
            out.append(f)
            continue
        start = 0
        for i in range(1, n + 1):
            if i < n and levels[i] == levels[start]:
                continue
            a, b = rail.length * start / n, rail.length * i / n
            pts = [rail.interpolate(a), *(Point(c) for c in rail.coords if a < rail.project(Point(c)) < b), rail.interpolate(b)]
            piece = {k: v for k, v in f.items() if k not in ("pts", "level")}
            piece["pts"] = [[round(p.x, 2), round(p.y, 2)] for p in pts]
            if levels[start]:
                piece["level"] = levels[start]
            out.append(piece)
            start = i
    return out
