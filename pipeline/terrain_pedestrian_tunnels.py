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


def fit_landings(m, tiles, region, ground, photo, out, *, walk=None, links=None):
    if links is None:
        if walk is None:
            walk = {w['id']: w for tile in tiles.values() for w in tile['walk']}
        links = open_links(walk)
    updates = defaultdict(list)
    for way, level, line, arms, half in links:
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


def short_passage(arms):
    # Inspect the complete covered ways. A partial correction at the
    # entrance would push the false descent farther into the passage.
    return all(arm.length <= 60 and arm.is_simple for arm in arms)


def canopy_profile(level, arms, h, ground, photo, out):
    """Distinguish a roof over level pavement from a buried crossing."""
    probes = []
    for arm in arms:
        pts = s.get_coordinates(arm.interpolate(np.linspace(0, arm.length, 1 + int(np.ceil(arm.length)))))
        bare = ground(*pts.T)
        cover = photo(*pts.T) - bare
        if not (np.max(abs(bare-h)) < .25 and np.mean((cover > 2) & (cover < 5)) >= .55):
            return
        probes.extend(pts.tolist())
    contact = np.array(deck_contacts(out, [[p, p, level] for p in probes]), dtype=float)
    # The walkable ground must already be continuous beneath the roof.
    # Require evidence of an actual erroneous descent on the tunnel layer.
    if not (np.max(abs(contact[:, 0]-h)) < .25 and np.isfinite(contact[:, 2]).all()
            and np.min(contact[:, 2]) < h-.35 and np.max(contact[:, 2]) < h+.25):
        return
    return round(h, 4)


def canopy_reach(mask, axes, arms, half):
    """Cover the flared junctions as well as the mapped walk. Do not
    extend into a neighbouring bore or follow a shared tunnel network."""
    if any(arm.intersection(mask).length < .6*arm.length for arm in arms):
        return
    parts = s.get_parts(mask)
    occupied = s.union_all([part for part in parts if part.intersects(axes)])
    if not axes.buffer(4).covers(occupied):
        return
    vertices = s.points(s.get_coordinates(occupied))
    reach = max(half, float(s.distance(vertices, axes).max())) + .72
    corridor = axes.buffer(reach)
    # Verify the full edge between vertices, with one half-metre cell diagonal.
    if not corridor.covers(occupied.buffer(np.hypot(.5, .5))):
        return
    if any(part.intersects(corridor) and not part.intersects(axes) for part in parts):
        return
    return reach


def fit_canopies(m, tiles, region, ground, photo, out, links):
    """Correct an isolated covered footway without cutting the ground,
    changing floor selection or moving a road or rail tunnel."""
    updates = defaultdict(list)
    for way, level, line, arms, half in links:
        if not short_passage(arms):
            continue
        key = m.tile_of(*line.centroid.coords[0])
        tile = tiles.get(key)
        corridor = s.union_all([line, *arms]).buffer(half + .8)
        if not tile or not s.box(*tile['box']).contains(corridor) or not region.contains(corridor):
            continue
        host = next((st for st in tile.get('structures', []) if st['level'] == level), None)
        if not host or host['kind'] != 'tunnel' or host.get('ramps'):
            continue
        roads = polygons(tile['roads'].get('road', []))
        landing = exposed_landing(line, half, roads, ground, photo)
        if not landing:
            continue
        # A street on top is an underpass, even if its centreline is flat.
        axes = s.union_all(arms)
        if (roads.distance(axes) < half or polygons(tile.get('solid', [])).distance(axes) < half
                or polygons(tile.get('areas', {}).get('water', [])).intersects(corridor)):
            continue
        reach = canopy_reach(polygons(host['polys']), axes, arms, half)
        if reach is None:
            continue
        corridor = axes.buffer(reach)
        if not region.contains(corridor) or not s.box(*tile['box']).contains(corridor):
            continue
        if any(len(e['pts']) > 1 and s.LineString(e['pts']).intersects(corridor)
               for name in ('drive', 'rails') for e in tile.get(name, ())):
            continue
        if any(e.get('level') == level and len(e['pts']) > 1 and
               (path := s.LineString(e['pts'])).intersects(corridor) and
               not any(path.equals(arm) for arm in arms) for e in tile['walk']):
            continue
        _, h = landing
        z = canopy_profile(level, arms, h, ground, photo, out)
        if z is None:
            continue
        # Include the diagonal of a collision cell past each end. Use
        # the same height on both arms, including their common corners.
        ramps = []
        for arm in arms:
            xy = s.get_coordinates(s.remove_repeated_points(arm))
            direction = np.array([xy[0]-xy[1], xy[-1]-xy[-2]])
            xy[[0, -1]] += reach*direction / np.linalg.norm(direction, axis=1)[:, None]
            ramps.append(dict(w=round(2*reach, 4), pts=[[*p, z] for p in xy.round(4).tolist()]))
        host['ramps'] = ramps
        updates[key].append(way['id'])
    return updates
