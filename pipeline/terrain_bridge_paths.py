"""Fit short footways on raised road decks, keeping the ground underneath.

A pavement can turn away from the carriageway long before it reaches
a landing. The two sides of the road fit then blend across the path
into an older, often lower slab. Use the exposed surface only where
it agrees with the road, a measured stair, or a flat surveyed bank.
"""

import json
import subprocess

import numpy as np
import shapely as s
from road_height_sources import DATA
from terrain_edges import polygons
from terrain_footbridges import fit_spans
from terrain_stair_landings import SAMPLER

PATHS = {'footway', 'cycleway', 'path', 'pedestrian', 'service'}


def path_axis(way):
    if (way['hw'] not in PATHS or way.get('level', 0) <= 0 or way.get('levels') or
            way.get('tunnel') or len(way['pts']) < 2):
        return None
    axis = s.LineString(way['pts'])
    if not 4 <= axis.length <= 60 or not axis.is_simple:
        return None
    lengths = np.linalg.norm(np.diff(way['pts'], axis=0), axis=1)
    return axis if np.min(lengths) > .05 else None


def request_paths(tile, request):
    for slab in tile.get('structures', ()):
        if slab.get('kind') == 'bridge' and slab['level'] > 0:
            for corner, _ in corners(slab):
                request.rectangle((*corner, *corner), 6)
    for path in tile.get('pathBridges', ()):
        if path['hw'] in PATHS:
            for i in path['ends']:
                point = path['pts'][i]
                request.rectangle((*point, *point), 5)
    for way in tile.get('walk', ()):
        axis = path_axis(way)
        if axis is not None:
            request(*s.get_coordinates(s.segmentize(axis, 1)).T)


def flat_bank(point, direction, ground, photo):
    """Check both surveys outside and the visible deck just inside the join."""
    xy = point + np.arange(-4, 2.01, .5)[:, None] * direction
    bare = ground(*xy[:8].T)
    if not np.all(np.isfinite(bare)) or np.ptp(bare) > .35:
        return None
    z = np.median(bare)
    visible = np.abs(photo(*xy.T) - z) < .35
    if np.count_nonzero(visible[:8]) < 5 or np.count_nonzero(visible[8:]) < 4:
        return None
    return round(float(z), 3)


def landings(tile, region, ground, photo):
    banks = {}
    for path in tile.get('pathBridges', ()):
        if path['hw'] not in PATHS:
            continue
        for i in path['ends']:
            p = np.asarray(path['pts'][i])
            vec = path['pts'][i-1 if i else 1] - p
            length = np.linalg.norm(vec)
            if (length < .2 or not s.contains_xy(region, *p) or
                    not s.box(*tile['box']).buffer(-5).contains(s.Point(p))):
                continue
            z = flat_bank(p, vec / length, ground, photo)
            if z is not None:
                banks[tuple(p), path['level']] = z
                path.setdefault('surveyedEnds', []).append([i, z])
    return banks


def exposed_surface(axis, photo):
    """Fit a grade to the top returns, rejecting canopy and occluded spans."""
    d = np.linspace(0, axis.length, 1 + int(np.ceil(axis.length / .75)))
    xy = s.get_coordinates(s.line_interpolate_point(axis, d))
    h = photo(*xy.T)
    indices = np.flatnonzero(np.isfinite(h))
    if len(indices) < .7 * len(h):
        return
    # Fit the typical slope of pairs several metres apart so a vehicle
    # on the span cannot tilt the assumed deck or its endpoints.
    i, j = np.triu_indices(len(indices), max(1, len(indices)//4))
    a, b = indices[i], indices[j]
    slope = np.median((h[b] - h[a]) / (d[b] - d[a]))
    expected = np.median(h[indices] - slope * d[indices]) + slope * d
    if abs(slope) > .10 or np.count_nonzero(abs(h - expected) < .22) < .7 * len(h):
        return
    return xy, expected


def corners(slab):
    """Convex, acute points of a bridge where a pavement can fan out."""
    for poly in s.get_parts(polygons(slab['polys'])):
        if poly.geom_type != 'Polygon':
            continue
        xy = s.get_coordinates(poly.exterior)[:-1]
        a, b = [np.roll(xy, j, axis=0) - xy for j in (1, -1)]
        a, b = [q / np.maximum(np.linalg.norm(q, axis=1)[:, None], .01) for q in (a, b)]
        dot = np.sum(a*b, axis=1)
        for i in np.flatnonzero((dot > .1) & (dot < .985)):
            u = a[i] + b[i]
            u /= np.linalg.norm(u)
            if poly.contains(s.Point(xy[i] + u)):
                yield xy[i], u


def paved_corners(tiles, region, ground, photo):
    """Pavement beyond the road grade can sit on a flat extension of the slab.

    The bridge can end diagonally across a plaza, with no mapped path at
    the corner. Require a clear, uninterrupted top and a matching ground
    approach beside it. Leave all lower ground and vehicle surfaces alone.
    """
    for key, tile in tiles.items():
        for slab in tile.get('structures', ()):
            surface = slab.get('deckSurface') or {}
            if not (slab.get('kind') == 'bridge' and slab['level'] > 0 and
                    surface.get('road') and surface.get('pavement')):
                continue
            road = polygons(surface['road'])
            pad = polygons(surface['pavement'])
            path = polygons([p for kind in ('pavement', 'pavement_asphalt', 'path')
                             for p in tile['roads'].get(kind, ())])
            if path.is_empty:
                continue
            bounds = s.box(*tile['box'])
            for point, u in corners(slab):
                axis = s.LineString([point, point + u*5])
                if (not bounds.buffer(-2.6).covers(axis) or not region.covers(axis) or
                        not pad.buffer(.01).covers(axis) or road.distance(axis) < 3 or
                        not path.covers(s.Point(point-u*.5))):
                    continue
                if any(axis.distance(s.LineString([p[:2] for p in r['pts']])) < 3 + r['w']/2
                       for r in slab.get('ramps', [])):
                    continue
                survey = exposed_surface(axis, photo)
                if survey is None:
                    continue
                xy, expected = survey
                # The bare scan can plunge below the deck on the river
                # side. Find the dry return on the other side of the tip.
                v = np.array([-u[1], u[0]])
                q = point + np.arange(-3, 3.01, .5)[:, None]*v
                tie = (s.intersects_xy(path, *q.T) & ~s.intersects_xy(pad, *q.T) &
                       (abs(ground(*q.T)-expected[0]) < .2) & (abs(photo(*q.T)-expected[0]) < .2))
                if np.any(tie[:-2] & tie[1:-1] & tie[2:]):
                    yield key, slab, xy, expected


def corner_ramp(xy, expected, samples):
    raw, current, ground = np.asarray(samples, dtype=float).T
    if not np.isfinite([raw, current, ground]).all():
        return
    gap = abs(current[0]-expected[0])
    if (not .18 < gap < .75 or abs(ground[0]-expected[0]) > .14 or
            abs(current[0]-ground[0]) < .18 or np.max(abs(raw-current)) > .05 or
            np.max(abs(current-expected)) > .8 or abs(current[-1]-expected[-1]) > .32):
        return
    # Keep the transition on the upper surface, fading out before
    # the carriageway and beyond the point of the triangle.
    u = (xy[-1]-xy[0])/np.linalg.norm(xy[-1]-xy[0])
    pts = np.vstack([xy[0]-1.5*u, xy[0], xy[-1]])
    z = [expected[0], expected[0], expected[-1]]
    return dict(w=5, feather=1.5, pts=np.column_stack([pts, z]).round(4).tolist())


def offers(tiles, region, ground, photo):
    for key, tile in tiles.items():
        if not tile.get('structures'):
            continue
        banks = landings(tile, region, ground, photo)
        steps = {w[end] for w in tile.get('walk', ()) if w['hw'] == 'steps'
                 and not w.get('level') and not w.get('levels') for end in ('u', 'v')}
        slabs = {st['level']: st for st in tile['structures'] if st['level'] > 0}
        grades = {p[0] for p in tile.get('magistrala', ()) if len(p) >= 12}
        seen = set()
        for way in tile.get('walk', ()):
            axis = path_axis(way)
            if axis is None or way['level'] not in slabs:
                continue
            level = way['level']
            adjacent = [way[k] in steps for k in ('u', 'v')]
            if level not in grades and not any(adjacent):
                continue
            if not s.box(*tile['box']).buffer(-5).covers(axis) or not region.covers(axis):
                continue
            span = (level, axis.normalize().wkb)
            if span in seen:
                continue
            seen.add(span)
            slab = slabs[level]
            if not polygons(slab['polys']).buffer(.15).covers(axis):
                continue
            width = min(6, max(2, way.get('width') or 3))
            if any(axis.distance(s.LineString([p[:2] for p in r['pts']])) < (width + r['w']) / 2 + 1
                   for r in slab.get('ramps', [])):
                continue
            survey = exposed_surface(axis, photo)
            if survey is None:
                continue
            xy, expected = survey
            joins = [banks.get((tuple(xy[k]), level)) for k in (0, -1)]
            yield key, way, slab, xy, expected, adjacent, joins, width


def correction(xy, expected, adjacent, banks, samples):
    raw, current, ground = np.asarray(samples, dtype=float).T
    if not np.isfinite([raw, current, ground]).all() or np.max(abs(raw - expected)) > 3:
        return
    # Keep both ends pinned to their neighbours. A fitted stair has
    # a real terminal height of its own. Never fit a free-standing
    # extension to what may simply be the roof of a passing vehicle.
    ends = []
    tied = False
    for i, stair, bank in zip((0, -1), adjacent, banks):
        z = current[i]
        if stair and abs(ground[i] - expected[i]) < .3:
            z = ground[i]
            tied |= abs(z - current[i]) > .3
        elif bank is not None and abs(bank - expected[i]) < .3 and abs(z - bank) < 2.7:
            z = bank
        if abs(z - expected[i]) < .4 and abs(current[i] - raw[i]) > .35:
            tied = True
        ends.append(z)
    if not tied or max(abs(ends - expected[[0, -1]])) > 1:
        return
    gap = abs(current - expected)
    if np.max(gap) < .45 or (np.max(abs(np.diff(current))) < .22 and not any(adjacent)):
        return
    length = np.linalg.norm(np.diff(xy, axis=0), axis=1).sum()
    if abs(ends[1] - ends[0]) > length * .13:
        return
    return ends


def walkway_ramp(way, ends, width):
    pts = np.asarray(way['pts'])
    lines = np.diff(pts, axis=0)
    d = np.r_[0, np.cumsum(np.linalg.norm(lines, axis=1))]
    z = np.interp(d, [0, d[-1]], ends)
    # Feather laterally outside the walkway. Start that fade beyond
    # each end too, so no abrupt edge falls on a shared node.
    first, last = lines[0], lines[-1]
    out = np.vstack([pts[0] - first * (1.5 / np.linalg.norm(first)), pts,
                     pts[-1] + last * (1.5 / np.linalg.norm(last))])
    return dict(w=width + 3, feather=1.5, pts=np.column_stack([out, np.r_[z[0], z, z[-1]]]).round(4).tolist())


def shared_landing(tile, way, end, z, region, ground, photo):
    """A short footway can change level where two overlapping deck polygons meet."""
    if way['hw'] == 'service' or end not in way:
        return
    slabs = {st['level']: st for st in tile['structures'] if st['kind'] == 'bridge'}
    level = way['level']
    if level not in slabs:
        return
    node = way[end]
    branches = [w for w in tile['walk'] if w.get('level') in slabs and w['level'] != level
                and node in (w['u'], w['v'])]
    if len(branches) != 1:
        return
    link = branches[0]
    axis = path_axis(link)
    if axis is None or link['hw'] == 'service' or axis.length > 12:
        return
    other = link['level']
    if not s.box(*tile['box']).buffer(-5).covers(axis) or not region.covers(axis):
        return
    for k in (level, other):
        if not polygons(slabs[k]['polys']).buffer(.15).covers(axis):
            return
        if any(axis.distance(s.LineString([p[2:4], p[6:8]])) < p[1]+4
               for p in tile.get('magistrala', ()) if p[0] == k):
            return
    if any(w.get('level') in (level, other) and
           axis.distance(s.LineString(w['pts'])) < 4+(w.get('width') or 6)/2
           for w in tile.get('drive', ())):
        return
    # Verify a level walkway along the entire link. Two coincident
    # nodes on separate storeys must never be enough to join them.
    xy = s.get_coordinates(s.segmentize(axis, .5))
    top, bare = photo(*xy.T), ground(*xy.T)
    if not (np.all(abs(top-z) < .25) and np.mean(abs(bare-z) < .25) >= .75):
        return
    return link, slabs[other], xy


def extend_landing(way, ramp, end, link, other, samples):
    """Give both surface labels the same grade throughout their overlap."""
    start = end == 'u'
    z = ramp['pts'][1 if start else -2][2]
    first, second = np.asarray(samples, dtype=float)
    decks = np.array([first[:, 1], second[:, 1]])
    if not (np.all(abs(decks-z) < 1.8) and np.all(abs(decks[0]-decks[1]) < 1.5)
            and np.all(z-first[:, 2] > 2) and np.max(abs(second[:, 1]-z)) > .45):
        return False
    width = min(ramp['w']-3, max(2, link.get('width') or 3))
    axis = s.LineString(link['pts'])
    if any(axis.distance(s.LineString([p[:2] for p in r['pts']])) < (width+r['w'])/2+1.5
           for r in other.get('ramps', [])):
        return False
    extension = walkway_ramp(link, [z, z], width)
    points = extension['pts'] if link['u'] == way[end] else extension['pts'][::-1]
    previous = ramp['pts'][::-1] if start else ramp['pts']
    if np.linalg.norm(np.subtract(previous[-2][:2], points[1][:2])) > .05:
        return False
    # Replace the end fade. Two overlapping ramps would still leave the
    # end cap of the first one cutting across the second at the joint.
    joined = previous[:-1] + points[2:]
    if not s.LineString([p[:2] for p in joined]).is_simple:
        return False
    ramp['pts'] = joined[::-1] if start else joined
    other.setdefault('ramps', []).append(extension)
    return True


def sample_spans(out, query):
    result = subprocess.run(['node', str(SAMPLER), str(out), str(DATA)], input=json.dumps({'spans': query}),
                            text=True, stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout)


def bridge_paths(tiles, region, ground, photo, out):
    proposed = list(offers(tiles, region, ground, photo))
    tips = list(paved_corners(tiles, region, ground, photo))
    if not proposed and not tips:
        return fit_spans(tiles, region, ground, photo, lambda queries: sample_spans(out, queries))
    query = [(way['level'], xy.tolist()) for _, way, _, xy, *_ in proposed]
    query.extend((slab['level'], xy.tolist()) for _, slab, xy, _ in tips)
    records, links = [], []
    measured = sample_spans(out, query)
    for offer, samples in zip(proposed, measured[:len(proposed)], strict=True):
        key, way, slab, xy, expected, adjacent, joins, width = offer
        ends = correction(xy, expected, adjacent, joins, samples)
        if ends is None:
            continue
        ramp = walkway_ramp(way, ends, width)
        slab.setdefault('ramps', []).append(ramp)
        records.append(dict(tile='%d_%d' % key, way=way['id'], z=ends))
        for end, z in zip(('u', 'v'), ends):
            candidate = shared_landing(tiles[key], way, end, z, region, ground, photo)
            if candidate:
                links.append((key, way, ramp, end, *candidate))
    if links:
        query = [(level, xy.tolist()) for _, way, _, _, link, _, xy in links
                 for level in (way['level'], link['level'])]
        surfaces = sample_spans(out, query)
        for i, (key, way, ramp, end, link, other, _) in enumerate(links):
            if extend_landing(way, ramp, end, link, other, surfaces[2*i:2*i+2]):
                z = other['ramps'][-1]['pts'][0][2]
                records.append(dict(tile='%d_%d' % key, way=link['id'], continuation=way['id'], z=[z, z]))
    for (key, slab, xy, expected), samples in zip(tips, measured[len(proposed):], strict=True):
        ramp = corner_ramp(xy, expected, samples)
        axis = s.LineString(xy)
        if not ramp or any(axis.distance(s.LineString([p[:2] for p in r['pts']])) < 3 + r['w']/2
                           for r in slab.get('ramps', [])):
            continue
        slab.setdefault('ramps', []).append(ramp)
        records.append(dict(tile='%d_%d' % key, level=slab['level'], corner=xy[0].tolist(),
                            z=expected[[0, -1]].tolist()))
    records.extend(fit_spans(tiles, region, ground, photo, lambda queries: sample_spans(out, queries)))
    return records
