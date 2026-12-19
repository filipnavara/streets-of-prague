"""Measured stairs between distinct ground and bridge footways.

These need their own floor. Raising the terrain in their footprint erases
the route under the bridge, and extending the bridge down to ground level
leaves a hole in the deck at the top landing.
"""

import gzip
import json
import subprocess
from collections import defaultdict

import numpy as np
import shapely as s
from road_height_sources import DATA, read
from scipy.optimize import lsq_linear
from terrain_edges import polygons, rings
from terrain_stair_landings import SAMPLER


def connections(tiles):
    """Orient an unassigned stair from an unambiguous low node to a deck."""
    walk = {w['id']: w for t in tiles.values() for w in t.get('walk', [])}
    levels = defaultdict(set)
    for way in walk.values():
        if way['hw'] == 'steps':
            continue
        for key in ('u', 'v'):
            level = way.get('level', 0)
            if way.get('levels') or way.get('tunnel') or (way.get('bridge') and not level):
                level = -1
            levels[way[key]].add(level)
    for way in walk.values():
        if (way['hw'] != 'steps' or way.get('level') or way.get('levels') or
                way.get('tunnel') or way.get('bridge') or len(way['pts']) < 2):
            continue
        for low, high, sign in [('u', 'v', 1), ('v', 'u', -1)]:
            if levels[way[low]] != {0} or len(levels[way[high]]) != 1:
                continue
            deck = next(iter(levels[way[high]]))
            if deck <= 0:
                continue
            axis = s.LineString(way['pts'][::sign]).simplify(.12)
            if 3 < axis.length < 50 and axis.is_simple:
                yield way, axis, deck


def stair_width(axis, width):
    """Half-width limited by both the inside mitres and the return arm."""
    points = s.get_coordinates(axis)
    delta = np.diff(points, axis=0)
    length = np.linalg.norm(delta, axis=1)
    if np.min(length) < .05:
        return 0.
    tangent = delta / length[:, None]
    half = min(width / 2, 1.35)
    for j in range(len(tangent) - 1):
        dot = np.clip(tangent[j] @ tangent[j + 1], -1, 1)
        if dot < -.45:
            return 0.
        setback = np.sqrt((1 - dot) / (1 + dot))
        half = min(half, .45 * min(length[j], length[j + 1]) / max(.3, setback))
    segments = s.linestrings(np.stack([points[:-1], points[1:]], axis=1))
    for j in range(2, len(segments)):
        half = min(half, .45 * s.distance(segments[j], segments[:j - 1]).min())
    return float(half)


def flight_profile(axis, half, low, high, landing, photo):
    """Fit bounded uphill runs to median photo heights with common flat turns."""
    distance = np.linspace(0, axis.length, int(np.ceil(axis.length * 4)) + 1)
    xy = s.get_coordinates(s.line_interpolate_point(axis, distance))
    tangent = np.gradient(xy, axis=0)
    normal = tangent[:, ::-1] * [1, -1] / np.linalg.norm(tangent, axis=1)[:, None]
    probes = xy[:, None] + normal[:, None] * half * np.array([-.45, 0., .45])[None, :, None]
    z = np.median(photo(*probes.reshape(-1, 2).T).reshape(-1, 3), axis=1)
    good = np.isfinite(z)
    if good.mean() < .85:
        return None

    delta = np.diff(s.get_coordinates(axis), axis=0)
    length = np.linalg.norm(delta, axis=1)
    tangent = delta / length[:, None]
    dot = (tangent[:-1] * tangent[1:]).sum(axis=1)
    corners = .35 * np.sqrt(np.maximum(0, (1 - dot) / (1 + dot)))
    starts = np.r_[0., length.cumsum()[:-1]] + np.r_[0., corners]
    stops = length.cumsum() - np.r_[corners, max(.35, landing)]
    spans = [(a, b) for a, b in zip(starts, stops) if b - a > .95]
    rise = high - low
    if rise < 1.6 or rise < .14 * axis.length or rise > .8 * sum(b - a for a, b in spans):
        return None

    def basis(d):
        return np.stack([np.clip(d - a, 0, b - a) for a, b in spans], axis=1)

    # Each column is the distance climbed on one arm. The strong last
    # observation ties the stair to the measured deck, including the
    # *entire* overlap of the two, whichever way the player approaches.
    m = basis(distance)
    weight = good.astype(float)
    for _ in range(5):
        design = np.vstack([weight[:, None] * m, 50 * m[-1], 2 * np.eye(len(spans))])
        target = np.r_[weight * np.nan_to_num(z - low), 50 * rise, np.full(len(spans), .9)]
        grade = lsq_linear(design, target, bounds=(0, .8)).x
        residual = abs(m @ grade + low - z)
        weight = np.where(good, np.minimum(1, .27 / np.maximum(.01, residual)), 0)
    if m[-1] @ grade < .95 * rise:
        return None
    grade *= rise / (m[-1] @ grade)
    error = abs(m @ grade + low - z)
    if (np.max(grade) > .82 or np.nanmedian(error) > .46 or
            (error < .85).mean() < .75 or np.nanquantile(error, .92) > 1.65):
        return None
    distances = np.unique(np.r_[0., length.cumsum(), np.ravel(spans)])
    path = s.get_coordinates(s.line_interpolate_point(axis, distances))
    return np.round(np.column_stack([path, low + basis(distances) @ grade]), 5).tolist()


def offers(m, tiles, region):
    for way, axis, deck in connections(tiles):
        half = stair_width(axis, way['width'])
        if half < .62:
            continue
        key = m.tile_of(*axis.coords[0])
        tile = tiles.get(key)
        area = axis.buffer(half, join_style='mitre', cap_style='flat')
        # A separate level must have a single owner and cannot borrow
        # storage from another bridge or cross a tile seam.
        if not tile or not s.box(*tile['box']).contains_properly(area) or not region.contains(area):
            continue
        host = next((st for st in tile.get('structures', []) if st['level'] == deck), None)
        if not host or host['kind'] != 'bridge':
            continue
        span = polygons(host['polys'])
        overlap = span.intersection(axis)
        if (not span.covers(s.Point(axis.coords[-1])) or overlap.geom_type != 'LineString' or
                overlap.length > min(3., axis.length * .4)):
            continue
        blocked = polygons([*tile.get('solid', []),
                            *(p for st in tile['structures'] if st is not host for p in st['polys'])])
        if blocked.intersects(area):
            continue
        if any(s.MultiPoint([p for t in fl['t'] for p in zip(t[1::2], t[2::2])]).convex_hull.intersects(area)
               for fl in tile.get('flights', [])):
            continue
        yield key, way, axis, deck, area, half, overlap.length


def deck_contacts(out, query):
    result = subprocess.run(['node', str(SAMPLER), str(out), str(DATA)], input=json.dumps({'decks': query}),
                            text=True, stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout)


def bridge_stairs(m, tiles, region, ground, photo, out):
    candidates = list(offers(m, tiles, region))
    if not candidates:
        return []
    folder = out / DATA.name / 'tiles'
    fitted = []
    probes = [[axis.coords[0], axis.coords[-1], deck] for _, _, axis, deck, *_ in candidates]
    for offer, (low, under, high) in zip(candidates, deck_contacts(out, probes), strict=True):
        (i, j), way, axis, deck, area, half, overlap = offer
        if high is None or high - under < 1.5:
            continue
        z = ground(*np.array(axis.coords[0])[:, None])[0]
        if not np.isfinite(z) or abs(z - low) > .65:
            continue
        pts = flight_profile(axis, half, low, high, overlap, photo)
        if not pts:
            continue
        tile = tiles[i, j]
        structures = tile['structures']
        level = max(st['level'] for st in structures) + 1
        if level > 6 or any(polygons(st['polys']).intersects(area)
                            for st in structures if st['level'] != deck):
            continue
        # Append an empty lattice. Only the exact stair profile is
        # walkable on this level. Retain all original grids byte for byte.
        name = f'{i}_{j}.levels.bin'
        file = folder / (name + '.gz')
        before = gzip.decompress(file.read_bytes()) if file.exists() else read(DATA / 'tiles' / name)
        stride = 2 * m.n * m.n
        if len(before) != stride * len(structures):
            raise ValueError(f'Unexpected bridge lattice size at {i}_{j}')
        file.write_bytes(gzip.compress(before + bytes(stride), mtime=0))
        ramp = dict(stairTo=deck, w=2 * half, pts=pts)
        structures.append(dict(level=level, kind='bridge', polys=rings(area), ramps=[ramp]))
        for edge in tile['walk']:
            if edge['id'] == way['id']:
                edge.update(level=level, bridge=True, width=2 * half)
        fitted.append(dict(tile=f'{i}_{j}', way=way['id'], level=level, deck=deck,
                           length=axis.length, rise=high - low))
    return fitted
