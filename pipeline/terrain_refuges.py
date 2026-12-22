"""Protect surveyed pedestrian islands and measure the crossing at each kerb."""

from collections import defaultdict
from functools import lru_cache

import numpy as np
import shapely as s
from terrain_edges import polygons


def surveyed_refuges(tiles, lookup=None):
    """Keep the original kerbs around a paved island crossed on foot.

    A road's routing line can follow a median for its entire length. Where
    asphalt encloses a narrow gap, a crossing on surveyed paving identifies
    an island. Keep its whole outline, including grass and stone noses.
    """
    # A wider space can be a whole city block between streets. Require
    # every part of the median to be within one lane of a kerb.
    reach = 4.0

    @lru_cache(maxsize=128)
    def gaps(key):
        tile = tiles.get(key)
        if tile is None and lookup is not None:
            tile = lookup(*key)  # Continue through the edge of a local build.
        if not tile:
            return None
        bounds = s.box(*tile['box'])
        return bounds, s.get_parts(bounds.difference(polygons(tile['roads'].get('road', []))))

    def island(seed):
        pending, seen = {seed}, {}
        while pending:
            key, j = pending.pop()
            bounds, parts = gaps(key)
            part = parts[j]
            if not part.buffer(-reach).is_empty:
                return
            seen[key, j] = part
            if part.disjoint(bounds.boundary):
                continue
            # A tile cut is not a kerb. Follow every shared interval to
            # the next tile and reject gaps open at the edge of the map.
            i, k = key
            x, y, u, v = bounds.bounds
            corners = [(x, y), (u, y), (u, v), (x, v), (x, y)]
            neighbours = [(i, k - 1), (i + 1, k), (i, k + 1), (i - 1, k)]
            for other, a, b in zip(neighbours, corners, corners[1:]):
                cut = part.intersection(s.LineString([a, b]))
                if not cut.length:
                    continue
                adjacent = gaps(other)
                if adjacent is None:
                    return
                for index, neighbour in enumerate(adjacent[1]):
                    if (other, index) not in seen and cut.intersection(neighbour).length:
                        pending.add((other, index))
        # A broad plaza split by a tile edge can look like two thin strips.
        if len(seen) > 1 and not s.union_all(list(seen.values())).buffer(-reach).is_empty:
            return
        return seen

    saved = {}
    for key, tile in tiles.items():
        crossings = [path for path in tile.get('crossings', []) if len(path) >= 2]
        if not crossings:
            continue
        paving = polygons(tile['roads'].get('pavement', []) + tile['roads'].get('pavement_asphalt', []))
        inside = s.MultiLineString(crossings).intersection(paving)
        if inside.length < .5:
            continue
        for j, part in enumerate(gaps(key)[1]):
            # Ignore a corner grazed by the line.
            if (key, j) not in saved and part.intersection(inside).length >= .5:
                saved.update(island((key, j)) or {})

    pieces = defaultdict(list)
    for (key, _), part in saved.items():
        if key in tiles:
            pieces[key].append(part)
    return {key: s.union_all(parts) for key, parts in pieces.items()}


def crossing_legs(tiles, refuges):
    """Measure kerb-to-kerb arms on complete footways, before clipping the paint.

    At a refuge the routing line often runs down the island. Its width says
    nothing about the two lengths of asphalt the pedestrian crosses. A
    staggered crossing can also change direction on the island.
    """
    if not refuges:
        return
    paths, sources = [], []
    for key in sorted(tiles):
        for j, pts in enumerate(tiles[key].get('crossings', [])):
            if len(pts) >= 2:
                paths.append(s.LineString(pts))
                sources.append((key, j))
    if not paths:
        return
    cells = list(tiles)
    boxes = s.STRtree([s.box(*tiles[k]['box']) for k in cells])
    index = s.STRtree(paths)
    islands = s.STRtree(list(refuges.values()))

    @lru_cache(maxsize=64)
    def asphalt(key):
        roads = tiles[key]['roads']
        return polygons(roads.get('road', []) + roads.get('sett', []))

    def measure(arm, edges):
        x, y = arm.coords[0], arm.coords[-1]
        delta = np.subtract(y, x)
        length = np.linalg.norm(delta)
        if length < arm.length * .95:
            return
        along = delta / length
        # The stripes run parallel to traffic, even at an oblique crossing.
        centre = arm.interpolate(.5, normalized=True)
        choices = []
        for edge in edges:
            for a, b in zip(edge['pts'], edge['pts'][1:]):
                tangent = np.subtract(b, a, dtype=float)
                size = np.linalg.norm(tangent)
                if size < .01:
                    continue
                tangent /= size
                if abs(tangent @ along) > .866:
                    continue
                distance = s.LineString([a, b]).distance(centre)
                if distance <= edge['width'] + 2:
                    choices.append((distance, edge['id'], tangent.tolist(), edge['hw']))
        if choices:
            _, _, road, kind = min(choices)
            # The renderer needs room for at least one half-metre stripe
            # and 30 cm clear of each kerb.
            width = abs(delta[0] * road[1] - delta[1] * road[0])
            if 1.1 <= width <= 40.6:
                return [np.round(v, 4).tolist() for v in (x, y, road)] + [kind]

    def record(key):
        return tiles[key].setdefault('refugeCrossings', {'skip': [], 'legs': []})

    for path in s.get_parts(s.line_merge(s.MultiLineString(paths))):
        ids = islands.query(path, predicate='intersects')
        if not len(ids):
            continue
        crossing = s.union_all(islands.geometries.take(ids)).intersection(path)
        if crossing.length < .5:
            continue
        pieces = [sources[i] for i in sorted(index.query(path, predicate='covers'))]
        keys = sorted({key for key, _ in pieces})
        ground = s.union_all([asphalt(key) for key in keys])
        parts = [g for g in s.get_parts(path.intersection(ground))
                 if g.geom_type == 'LineString' and g.length >= 1.1]
        if not parts:
            continue
        edges = [e for key in keys for e in tiles[key].get('drive', [])
                 if not (e.get('bridge') or e.get('tunnel') or e.get('level') or e.get('levels'))]
        legs = [leg for arm in parts if (leg := measure(arm, edges))]
        if not legs:
            continue
        for key, j in pieces:
            record(key)['skip'].append(j)
        # A three-metre stripe can reach a tile that the footway misses.
        # Send the complete arm there too, so both sides use the same phase.
        for leg in legs:
            for i in boxes.query(s.LineString(leg[:2]), predicate='dwithin', distance=1.5):
                record(cells[i])['legs'].append(leg)
