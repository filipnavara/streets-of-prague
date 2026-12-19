"""Preserve a surveyed pedestrian floor under an elevated street.

Unlike a level quay, an approach can climb, turn or cross a tile seam.
Only use this fit where the bare-earth scan follows the lower floor
throughout and the photo mesh confirms both open ends.
"""

from collections import defaultdict
from functools import lru_cache

import numpy as np
import shapely as s
from scipy.ndimage import gaussian_filter1d
from terrain_bridge_stairs import deck_contacts
from terrain_covered_roads import chain_line, ground_chains, spans
from terrain_edges import polygons
from terrain_pedestrian_tunnels import touched
from terrain_quays import ground_obstacles, surface_heights


def ground_walk(way):
    return (way['hw'] in ('footway', 'path', 'pedestrian', 'cycleway') and len(way['pts']) > 1
            and not any(way.get(k) for k in ('bridge', 'tunnel', 'level', 'levels')))


def crossings(tiles, walk):
    """Use complete connected paths and reunite a deck clipped by tile boundaries."""
    levels = defaultdict(list)
    near = set()
    for tile in tiles.values():
        for st in tile.get('structures', []):
            if st['kind'] != 'bridge':
                continue
            deck = polygons(st['polys'])
            levels[st['level']].append(deck)
            s.prepare(deck)
            for w in tile['walk']:
                if ground_walk(w) and deck.intersects(s.LineString(w['pts'])):
                    near.add(w['id'])
    trees = {k: s.STRtree(parts) for k, parts in levels.items()}
    for chain in ground_chains(walk, ground_walk):
        if not any(w['id'] in near for w, _ in chain):
            continue
        line = chain_line(chain)
        if line is None or line.length < 11 or not line.is_simple:
            continue
        for level, tree in trees.items():
            hits = tree.query(line, predicate='intersects')
            if not len(hits):
                continue
            decks = s.union_all(tree.geometries[hits])
            for a, b in spans(line, decks, approach=3):
                yield chain[0][0]['id'], level, line, a, b


def observations(line, a, b, ground, photo):
    """Confirm a flat lower floor, allowing a rising approach on either side."""
    lo, hi = max(0, a-16), min(line.length, b+16)
    d = np.linspace(lo, hi, int((hi-lo)*2)+2)
    xy = s.get_coordinates(s.line_interpolate_point(line, d))
    normal = np.gradient(xy, axis=0)[:, ::-1] * [1, -1]
    normal /= np.maximum(1e-6, np.linalg.norm(normal, axis=1)[:, None])
    tracks = xy[:, None] + normal[:, None] * np.array([-.65, 0, .65])[None, :, None]
    z = ground(*tracks.reshape(-1, 2).T).reshape(-1, 3)
    y = np.median(z, axis=1)
    core = (d >= a) & (d <= b)
    floor = float(np.median(y[core]))
    if not (np.ptp(y[core]) < .52 and np.max(abs(z[core] - floor)) < .5):
        return
    for side in [(d >= a-6) & (d < a), (d > b) & (d <= b+6)]:
        visible = abs(photo(*xy[side].T) - y[side]) < .34
        if np.sum(visible & (np.ptp(z[side], axis=1) < .34)) < 4:
            return
    grade = gaussian_filter1d(y, .65)
    grade[core] = floor
    return xy, d, grade, np.ptp(z, axis=1), core, floor


def knots(xy, d, grade, radius):
    """Keep changes of heading and grade. Leave room for both end tapers."""
    selected = {0, len(d)-1}
    pending = [(0, len(d)-1)]
    while pending:
        a, b = pending.pop()
        if b-a < 3:
            continue
        chord = s.LineString([xy[a], xy[b]])
        lateral = s.distance(s.points(xy[a:b+1]), chord)
        vertical = abs(np.linspace(grade[a], grade[b], b+1-a) - grade[a:b+1])
        error = np.maximum(lateral / .11, vertical / .07)
        j = a + int(error.argmax())
        if error[j-a] > 1 and a < j < b:
            selected.add(j)
            pending.extend([(a, j), (j, b)])
    return sorted(i for i in selected if i in (0, len(d)-1) or min(d[i]-d[0], d[-1]-d[i]) >= radius+.1)


def correction(obs, old, obstacles):
    xy, d, grade, spread, core, _ = obs
    error = old - grade
    lost = np.flatnonzero(core & (error > 1.8))
    if len(lost) < 6:
        return
    # Return to the unmodified ground on both ends of the obstruction.
    agree = np.flatnonzero(abs(error) < .43)
    before, after = agree[agree < lost[0]], agree[agree > lost[-1]]
    if not len(before) or not len(after):
        return
    take = slice(max(0, before[-1]-3), after[0]+4)
    xy, d, grade = xy[take], d[take], grade[take]
    if (len(d) < 15 or not np.isfinite(grade).all() or np.max(spread[take]) > .42
            or np.max(abs(np.diff(grade) / np.diff(d))) > .59):
        return
    gap = s.LineString(xy).distance(obstacles) if not obstacles.is_empty else np.inf
    radius = min(gap-.20, 2.15)
    if radius < 1.6:
        return
    ids = knots(xy, d, grade, radius)
    path = s.LineString(xy[ids])
    if (not path.is_simple or path.distance(obstacles) < radius+.1
            or s.hausdorff_distance(path, s.LineString(xy)) > .65):
        return
    return dict(w=round(radius*2, 2), feather=round(radius-.82, 2),
                pts=np.column_stack([xy[ids], grade[ids]]).round(4).tolist())


def write_floor(tile, ramp, path):
    tile.setdefault('quayWalks', []).append(ramp)
    # The original survey profiles are applied *after* ground fitting.
    # Limit only overhanging ground ends that can reach the lower walk.
    for p in tile.get('magistrala', []):
        if p[0] or len(p) != 10:
            continue
        for i in (2, 6):
            if s.Point(*p[i:i+2]).distance(path) < p[1] + 3 + ramp['w']/2:
                p.extend([None, None, 2.4])
                break


def fit_walks(m, tiles, region, ground, photo, out, *, walk=None):
    if walk is None:
        walk = {w['id']: w for t in tiles.values() for w in t['walk']}
    pending, probes = [], []
    for key, level, line, a, b in crossings(tiles, walk):
        obs = observations(line, a, b, ground, photo)
        if obs is None or not region.contains(s.LineString(obs[0]).buffer(3)):
            continue
        points = s.get_coordinates(s.line_interpolate_point(line, np.linspace(a, b, 5)[1:-1]))
        probes.extend([[p, p, level] for p in points.tolist()])
        pending.append((key, obs))
    if not pending:
        return {}
    decks = np.array(deck_contacts(out, probes), dtype=float)[:, 2].reshape(-1, 3)
    surfaces = surface_heights(out, [obs[0] for _, obs in pending])

    @lru_cache(maxsize=16)
    def protected(key):
        return ground_obstacles(tiles[key])

    changes = defaultdict(list)
    for (way, obs), deck, old in zip(pending, decks, surfaces, strict=True):
        if not np.all(deck - obs[-1] > 2.35):
            continue
        area = s.LineString(obs[0]).buffer(3)
        hosts = dict(touched(m, tiles, area))
        if not hosts or not all(hosts.values()):
            continue
        ramp = correction(obs, old, s.union_all([protected(key) for key in hosts]))
        if not ramp:
            continue
        path = s.LineString([p[:2] for p in ramp['pts']])
        patch = path.buffer(ramp['w']/2+.05)
        if any(s.LineString([p[:2] for p in r['pts']]).distance(patch) < r['w']/2
               for t in hosts.values() for r in t.get('quayWalks', [])):
            continue
        for key, t in hosts.items():
            if s.box(*t['box']).intersects(patch):
                write_floor(t, ramp, path)
                changes[key].append(dict(way=way, height=obs[-1], deck=float(deck[1]), length=path.length))
    return changes
