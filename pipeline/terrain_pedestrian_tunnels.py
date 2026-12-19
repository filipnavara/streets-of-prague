"""Fit open footways connecting two pedestrian tunnels.

The road survey can continue the upper street over the open landing.
Use the exposed floor between the mouths and reconnect the two existing
tunnel floors. Leave the street and any elevated road above it intact.
"""

from collections import defaultdict

import numpy as np
import shapely as s
from terrain_bridge_stairs import deck_contacts
from terrain_edges import polygons, rings


def open_links(walk):
    mouths = defaultdict(list)
    for way in walk.values():
        if way['hw'] not in ('path', 'footway', 'pedestrian') or way.get('level', 0) >= 0:
            continue
        for end, points in [('u', way['pts']), ('v', way['pts'][::-1])]:
            mouths[way[end]].append((way, points))

    for way in walk.values():
        if (way['hw'] not in ('path', 'footway', 'pedestrian') or way.get('level')
                or way.get('levels') or way.get('bridge') or way.get('tunnel')):
            continue
        ends = [mouths.get(way[k], []) for k in ('u', 'v')]
        if any(len(side) != 1 for side in ends):
            continue
        (a, left), (b, right) = [side[0] for side in ends]
        if a['id'] == b['id'] or a['level'] != b['level']:
            continue
        axis = s.LineString(way['pts'])
        arms = [s.LineString(left), s.LineString(right)]
        if not 6 <= axis.length <= 38 or min(q.length for q in arms) < 5:
            continue
        # The open landing must be a single corridor with no hidden turn.
        chord = s.LineString([axis.coords[0], axis.coords[-1]])
        half = min(1.5, *(q['width'] / 2 - .2 for q in (a, way, b)))
        if half >= .9 and s.hausdorff_distance(axis, chord) < .25:
            yield way, a['level'], chord, arms, half


def exposed_landing(line, half, roads, ground, photo):
    """A continuous low floor confirmed independently across its width."""
    a, b = np.array(line.coords)
    xy = np.linspace(a, b, int(np.ceil(line.length * 4)) + 1)
    normal = (b-a)[::-1] * [1, -1] / line.length
    probes = xy[:, None] + normal * np.array([-.65, 0, .65])[None, :, None]
    bare = ground(*probes.reshape(-1, 2).T).reshape(-1, 3)
    level = np.median(bare, axis=1)
    open_sky = abs(photo(*xy.T) - level) < .28
    clear = s.distance(s.points(xy), roads) > half + .15 if not roads.is_empty else True
    good = open_sky & clear & (np.ptp(bare, axis=1) < .25)
    runs = np.flatnonzero(np.diff(np.r_[False, good, False])).reshape(-1, 2)
    if not len(runs):
        return None
    i, j = max(runs, key=lambda span: span[1] - span[0])
    if j-i < max(13, .3 * len(xy)) or np.ptp(level[i:j]) > .28:
        return None
    # Stay close enough to both ends to connect to the mapped bores.
    if max(i, len(xy)-j) > 16:
        return None
    return xy[i:j], float(np.median(level[i:j]))


def touched(m, tiles, footprint):
    i0, j0 = m.tile_of(*footprint.bounds[:2])
    i1, j1 = m.tile_of(*footprint.bounds[2:])
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            tile = tiles.get((i, j))
            if tile is None or s.box(*tile['box']).intersects(footprint):
                yield (i, j), tile


def fit_landings(m, tiles, region, ground, photo, out, *, walk=None):
    if walk is None:
        walk = {w['id']: w for tile in tiles.values() for w in tile['walk']}
    updates = defaultdict(list)
    for way, level, line, arms, half in open_links(walk):
        key = m.tile_of(*line.centroid.coords[0])
        tile = tiles.get(key)
        if not tile or not s.box(*tile['box']).contains(line.buffer(.5)):
            continue
        roads = polygons(tile['roads'].get('road', []))
        landing = exposed_landing(line, half, roads, ground, photo)
        if not landing:
            continue
        middle, h = landing
        surface = s.LineString(middle).buffer(half + .05)
        if (not s.box(*tile['box']).contains(surface) or roads.intersects(surface)
                or polygons([*tile.get('solid', []), *tile.get('areas', {}).get('water', [])]).intersects(surface)):
            continue
        # Include enough of the bore to return smoothly to its existing grade.
        tips = [s.get_coordinates(s.line_interpolate_point(arm, np.linspace(0, min(7, arm.length-.8), 29)))
                for arm in arms]
        corridor = s.LineString(np.vstack([tips[0][::-1], middle, tips[1]])).buffer(half + .25)
        if not region.contains(corridor):
            continue
        hosts = []
        for where, t in touched(m, tiles, corridor):
            if t is None:
                break
            host = next((st for st in t.get('structures', []) if st['level'] == level), None)
            if not host or host.get('ramps'):
                break
            if any(w.get('level') == level and s.LineString(w['pts']).distance(corridor) < 3
                   for w in [*t.get('drive', []), *t.get('rails', [])]):
                break
            hosts.append((where, t, host))
        else:
            samples = [[p, p, level] for p in np.vstack([middle, *tips]).tolist()]
            contact = np.array(deck_contacts(out, samples), dtype=float)
            outside = contact[:len(middle), 0]
            below = contact[len(middle):, 2].reshape(2, -1)
            # A canopy or a footway under a flyover can already be at
            # ground height. Never sink it to a spurious tunnel level.
            if (not np.max(outside - h) > 2.7 or not np.max(abs(outside - h)) < 8
                    or not np.max(abs(below[:, 0] - h)) < 1 or not np.max(abs(below - h)) < 1.5):
                continue
            ramps, mouths = [], []
            for side, z, end in zip(tips, below, [middle[6], middle[-7]], strict=True):
                pts = [end, side[0], side[8], side[18], side[-1]]
                heights = [h, h, h, (z[18] + h) * .5, z[-1]]
                mouths.append(s.LineString(pts[:3]).buffer(half, cap_style='flat'))
                # The game's half-metre collision cells straddle the mouth.
                # Keep the bore at landing height through the last occupied
                # cell (one diagonal, including polygon rounding). Extending
                # only the profile leaves the exposed passage open.
                axis = end - side[0]
                pts[0] = end + .72 * axis / np.linalg.norm(axis)
                ramps.append(dict(w=2*half + .32, pts=np.column_stack([pts, heights]).round(4).tolist()))
            for where, t, host in hosts:
                extension = s.union_all(mouths).intersection(s.box(*t['box']))
                if not extension.is_empty:
                    host['polys'] = rings(polygons(host['polys']).union(extension))
                host.setdefault('ramps', []).extend(ramps)
                updates[where].append(way['id'])
            tile.setdefault('tunnelLandings', []).append(dict(
                w=2*half, feather=.5, pts=[[*middle[0], h], [*middle[-1], h]]))
    return updates
