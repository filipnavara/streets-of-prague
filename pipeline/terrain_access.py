"""Fit ground railway formations across tile boundaries."""

import gzip
from collections import Counter
from functools import lru_cache
from heapq import heapify, heappop, heappush

import numpy as np
import shapely as s
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, median_filter, percentile_filter
from scipy.spatial import cKDTree
from terrain_edges import polygons
from terrain_terrace_joins import load as load_mesh


def rail_profile(line, lidar, photo=None, joins=()):
    """Fit ballast from three ground returns across the sleepers every two metres."""
    if line.length < 24:
        return
    d = np.linspace(0, line.length, int(np.ceil(line.length / 2)) + 1)
    xy = s.get_coordinates(s.line_interpolate_point(line, d))
    direction = np.gradient(xy, axis=0)
    speed = np.linalg.norm(direction, axis=1)
    if np.min(speed) < .1:
        return
    normal = direction[:, ::-1] * [-1, 1] / speed[:, None]
    across = xy[:, None] + normal[:, None] * np.array([-.85, 0, .85])[None, :, None]
    z = np.median(lidar(*across.reshape(-1, 2).T).reshape(-1, 3), axis=1)
    if not np.isfinite(z).all():
        return
    if photo is not None:
        # Near a bridge the bare-earth returns may descend to the street
        # below. Accept the photographed deck continuation only where it
        # agrees with a sustained neighbouring ground grade. Roofs and
        # vehicles above the ballast fail this check.
        upper = percentile_filter(z, 75, size=17, mode='reflect')
        suspect = z < upper - .25
        if suspect.any():
            observed = photo(*across[suspect].reshape(-1, 2).T).reshape(-1, 3)
            supported = (abs(observed - upper[suspect, None]) < .25).sum(axis=1) >= 2
            z[np.flatnonzero(suspect)[supported]] = upper[suspect][supported]
    smooth = gaussian_filter1d(median_filter(z, 9, mode='reflect'), 3)
    # Fade out before a level change, bad return or end of available survey.
    bad = (abs(smooth - z) > .45) | (abs(np.gradient(smooth, d)) > .035)
    for i in [0, -1]:
        if tuple(xy[i]) not in joins:
            bad[i] = True
    weight = np.minimum(1, distance_transform_edt(~bad) * d[1] / 12) if bad.any() else np.ones_like(d)
    stations = np.column_stack((xy.round(3), np.round(smooth * 100), np.zeros_like(d)))
    for i, (a, b) in enumerate(zip(stations, stations[1:])):
        if max(weight[i:i+2]) and np.linalg.norm(a[:2] - b[:2]) > .1:
            yield [0, 1.15, *a, *b, *np.round(weight[i:i+2] * 100), 5]


def fit_rails(tiles, region, lidar, photo=None):
    """Join clipped ground tracks before fitting. Protect roads and carried rail."""
    tracks, obstacles = [], []
    for tile in tiles.values():
        tracks.extend(s.LineString(e['pts']) for e in tile.get('rails', []) if e['kind'] == 'rail')
        obstacles.extend(s.LineString(e['pts']).buffer(2) for e in tile.get('bridgeTracks', []))
        obstacles.extend(s.LineString(e['pts']).buffer(e['width'] / 2) for e in tile.get('drive', [])
                         if not (e.get('level') or e.get('bridge') or e.get('tunnel')))
    if not tracks:
        return
    lines = s.line_merge(s.MultiLineString(tracks))
    # Most of the city's carriageways are nowhere near a railway. Keep
    # the complete obstacles within reach of any track before buffering.
    index = s.STRtree(obstacles)
    _, hits = index.query(tracks, predicate='dwithin', distance=4)
    near = index.geometries.take(np.unique(hits))
    mask = region.buffer(-4).difference(s.union_all(near).buffer(4))
    # Clipping splits at switches. A shared node is not a buffer stop.
    # Otherwise a neighbouring through track pulls up just one rail of
    # the turnout while the other fades back into raw ground.
    paths = [line for line in s.get_parts(lines.intersection(mask))
             if line.geom_type == 'LineString' and line.length >= 24]
    counts = Counter(tuple(line.coords[i]) for line in paths for i in (0, -1))
    joins = {point for point, n in counts.items() if n > 1}
    grades = [p for line in paths for p in rail_profile(line, lidar, photo, joins)]
    share_ballast(grades)
    yield from grades


def share_ballast(grades):
    """Treat overlapping track beds on the same grade as one formation."""
    if not grades:
        return
    stations = np.array([[*p[k:k+3], p[w]] for p in grades for k, w in [(2, 10), (6, 11)]], dtype=float)
    tree = cKDTree(stations[:, :2])
    # In a yard one bed may overlap two more. Carry the taper through
    # connected sleepers, spending its 12 m reach along the shortest path.
    queue = [(-w, i) for i, w in enumerate(stations[:, 3]) if w > 0]
    heapify(queue)
    while queue:
        cost, i = heappop(queue)
        x, y, z, weight = stations[i]
        if -cost < weight:
            continue
        for j in tree.query_ball_point([x, y], 3.4):
            u, v, h, strength = stations[j]
            if strength >= weight or abs(h-z) > 10:
                continue
            candidate = weight - np.hypot(u-x, v-y)*100/12
            if candidate > strength:
                stations[j, 3] = candidate
                heappush(queue, (-candidate, j))
    for i, w in enumerate(stations[:, 3]):
        grades[i//2][10+i%2] = round(w)


def clear_ballast(mesh, grades, cover, lidar):
    """Remove deck returns in the ground mesh beneath a road or footbridge.

    At the clipped edge of a bridge the source lattice can rise to the deck
    on just one side of a tile boundary. The runtime rail fit deliberately
    ignores such large differences. Only lower plain ground where the local
    scan agrees with a sustained, fully supported rail grade. Keep terrace
    edges, water and the elevated structure itself on their own surfaces.
    """
    stations = np.array([g[k:k+3] for g in grades if min(g[10:12]) == 100 for k in (2, 6)])
    if not len(stations):
        return 0
    xy, ids, side, base, first, _ = mesh
    # A vertex on an outline may carry a second label at the same XY.
    plain = np.flatnonzero(~np.isin(np.arange(len(xy)), ids[side != 0]))
    distance, j = cKDTree(stations[:, :2]).query(xy[plain])
    rail = stations[j, 2] * .01
    old = base + first[plain] * .01
    # by_tile supplies stations out to 1.15 + 3 m on both sides of a seam.
    near = np.flatnonzero((distance < 4) & (old > rail + .25))
    if not len(near):
        return 0
    near = near[s.contains_xy(cover, *xy[plain[near]].T)]
    if not len(near):
        return 0
    z = lidar(*xy[plain[near]].T)
    weight = np.clip((4 - distance[near]) / 1.2, 0, 1)
    weight *= np.clip((.65 - abs(z - rail[near])) / .35, 0, 1)
    change = weight * (z - old[near])
    target = np.round((old[near] + change - base) * 100)
    lower = (change < -.01) & (target >= 0)
    first[plain[near[lower]]] = target[lower]
    return int(lower.sum())


def fit_rail_beds(tiles, local_grades, lidar, folder):
    """Use the same deck neighbourhood for rails on both sides of a seam."""
    @lru_cache(maxsize=128)
    def decks(key):
        return [polygons(st['polys']) for st in tiles.get(key, {}).get('structures', [])
                if st['level'] > 0]

    changed = {}
    for (i, j), grades in local_grades.items():
        tile = tiles[i, j]
        box = s.box(*tile['box'])
        # A lattice cell plus the interpolation either side of the deck edge.
        close = [p for u in range(i-1, i+2) for v in range(j-1, j+2)
                 for p in decks((u, v)) if p.distance(box) < 5.5]
        if not close:
            continue
        data = load_mesh((i, j), tile, folder)
        if data is None:
            continue
        name, raw, mesh = data
        cover = s.union_all(close).buffer(5.5)
        s.prepare(cover)
        count = clear_ballast(mesh, grades, cover, lidar)
        if count:
            (folder / (name+'.gz')).write_bytes(gzip.compress(raw, mtime=0))
            changed[name] = count
    return changed
