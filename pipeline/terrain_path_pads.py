"""Reconcile a raised abutment with a pedestrian deck and its actual bank paths."""

import numpy as np
import shapely as s
from shapely.ops import substring

from terrain_bridge_paths import exposed_surface
from terrain_edges import polygons


def sites(tile):
    pads = [t for t in tile.get('terraces', ()) if 'h' in t and 'pathGrade' not in t]
    if not pads:
        return
    owner = s.box(*tile['box']).buffer(-3)
    for path in tile.get('pathBridges', ()):
        if (path['level'] <= 0 or path['hw'] not in {'footway', 'pedestrian', 'cycleway', 'path'}
                or len(path['pts']) != 2):
            continue
        for i in path['ends']:
            node, far = path['pts'][i], path['pts'][1-i]
            point = s.Point(node)
            if not owner.contains(point):
                continue
            axis = s.LineString([node, far])
            if not 3 <= axis.length <= 130:
                continue
            pad = next((p for p in pads if polygons(p['polys']).distance(point) < .1), None)
            if pad is None or len(pad['polys']) != 1:
                continue
            footprint = polygons(pad['polys'])
            if not owner.covers(footprint) or not point.buffer(16).covers(footprint):
                continue
            approaches = []
            for e in tile.get('walk', ()):
                if e.get('level') or e.get('levels') or e.get('bridge') or e.get('tunnel'):
                    continue
                pts = e['pts']
                if node not in (pts[0], pts[-1]):
                    continue
                if e['hw'] not in {'footway', 'path', 'cycleway', 'pedestrian', 'steps', 'track'}:
                    break
                line = s.LineString(pts if pts[0] == node else pts[::-1])
                line = substring(line, 0, min(14, line.length))
                if line.length < 4 or not owner.covers(line):
                    break
                approaches.append((line, e['hw'] == 'steps'))
            else:
                if approaches:
                    yield path['level'], axis, pad, approaches


def stations(line):
    return s.get_coordinates(line.interpolate(np.linspace(0, line.length, 1 + int(np.ceil(line.length)))))


def request_pads(tile, request):
    for _, axis, _, approaches in sites(tile):
        request.rectangle(substring(axis, 0, 14).bounds, 1)
        for line, _ in approaches:
            request(*stations(line).T)


def bank_profile(line, stairs, z, ground, photo):
    """Confirm the actual approach independently of the flat pad. Never
    extrapolate a water height up the steps of a gangway."""
    xy = stations(line)
    d = np.linspace(0, line.length, len(xy))
    bare = ground(*xy.T)
    seen = photo(*xy.T)
    valid = np.isfinite(bare) & (d >= 2)
    if np.count_nonzero(valid) < 3:
        return
    if stairs:
        # Trust a short stair only where the visible flight meets the
        # exposed deck and returns to measured dry land at the upper end.
        end = bare[-1]
        grade = z + (end-z)*np.maximum(0, d-1.6)/(line.length-1.6)
        if not (0 < end-z < .65*line.length and abs(end-seen[-1]) < .5 and
                np.mean(abs(seen-grade) < .55) >= .7):
            return
    else:
        if np.count_nonzero(valid & (abs(bare-seen) < .45)) < 3:
            return
        slope, intercept = np.polyfit(d[valid], bare[valid], 1)
        if abs(slope) > .15 or abs(intercept-z) > 1.6 or np.max(abs(bare[valid]-intercept-slope*d[valid])) > .5:
            return
        # The scan often falls toward the water within a few metres
        # of the slab. Ease from the deck to the dry part of the bank.
        grade = intercept + slope*d + (z-intercept)*np.maximum(0, 1-d/min(7, line.length))
    return xy, grade


def proposals(tile, region, ground, photo):
    for level, axis, pad, approaches in sites(tile):
        height = pad['h']
        slab = next((p for p in tile['structures'] if p['level'] == level and p['kind'] == 'bridge'), None)
        if not slab:
            continue
        # Stop on the original grade before the tile boundary on long
        # spans. A short span can share its far end with a second deck.
        reach = min(30, axis.length, s.Point(axis.coords[0]).distance(s.box(*tile['box']).boundary)-3)
        if reach < 3:
            continue
        span = substring(axis, 0, reach)
        if not region.covers(span) or not all(region.covers(line) for line, _ in approaches):
            continue
        survey = exposed_surface(substring(span, 0, min(14, reach)), photo)
        if survey is None:
            continue
        z = float(survey[1][0])
        if not 1.6 < height-z < 7:
            continue
        banks = [bank_profile(line, stairs, z, ground, photo) for line, stairs in approaches]
        if any(bank is None for bank in banks):
            continue
        if not polygons(slab['polys']).buffer(.1).covers(span):
            continue
        # Preserve any road or rail surface and any independently graded
        # crossing on the same level.
        corridor = s.union_all([polygons(pad['polys']), *(line for line, _ in approaches)])
        if any(len(e['pts']) > 1 and s.LineString(e['pts']).distance(
                span if e.get('level') else corridor) < (e.get('width') or 3)/2 + 2.5
               for name in ('drive', 'rails', 'bridgeTracks', 'deckRails') for e in tile.get(name, ())
               if e.get('level', 0) in (0, level)):
            continue
        if any(e.get('level') == level and len(e['pts']) > 1 and
               s.LineString(e['pts']).distance(span) < 2.5 and not axis.buffer(.1).covers(s.LineString(e['pts']))
               for e in tile.get('walk', ())):
            continue
        if any(r.get('detached') or r.get('stairTo') for r in slab.get('ramps', ())):
            continue
        yield slab, span, z, banks, pad


def split_link(tile, slab, b, z):
    """Continue through a single short pedestrian ramp on another level."""
    links = []
    for st in tile['structures']:
        if st is slab or st['level'] <= 0 or st['kind'] != 'bridge' or st.get('roads'):
            continue
        for ramp in st.get('ramps', ()):
            pts = ramp['pts']
            if len(pts) != 2 or ramp['w'] > 3 or ramp.get('stairTo') or ramp.get('detached'):
                continue
            for i in (0, 1):
                if np.linalg.norm(pts[i][:2]-b) < .05:
                    links.append((st['level'], ramp, i))
    if len(links) != 1:
        return
    level, ramp, i = links[0]
    far = ramp['pts'][1-i]
    if abs(far[2]-z) > .35*np.linalg.norm(far[:2]-b):
        return
    axis = s.LineString([p[:2] for p in ramp['pts']])
    if any(link['level'] == level and len(link['pts']) == 2 and
           s.LineString(link['pts']).hausdorff_distance(axis) < .1 for link in tile['pathBridges']):
        return ramp, i


def trim_stair_fades(tile, banks):
    """Stop the blend from an adjacent flight before it crosses the walk.
    Preserve the flight itself and its measured landing."""
    for f in tile.get('stairFits', []):
        if not f.get('fades') or f.get('turn'):
            continue
        for index in (0, 1):
            u = np.array([f['dx'], f['dy']])
            p = np.array([f['x'], f['y']]) + index*f['length']*u
            ray = s.LineString([p, p+(2*index-1)*f['fades'][index][1]*u])
            for xy, _ in banks:
                hit = ray.intersection(s.LineString(xy).buffer(1.3))
                if hit.is_empty:
                    continue
                stop = s.Point(p).distance(hit)
                if stop > f['fades'][index][0] + .5:
                    f['fades'] = [list(pair) for pair in f['fades']]
                    f['fades'][index][1] = round(stop, 4)



def fit_pads(tiles, region, ground, photo, sample):
    fits = [(key, *row) for key, t in tiles.items() for row in proposals(t, region, ground, photo)]
    if not fits:
        return []
    query = [(slab['level'], list(span.coords) + [p.tolist() for xy, _ in banks for p in xy])
             for _, slab, span, _, banks, _ in fits]
    records = []
    for (key, slab, span, z, banks, pad), rows in zip(fits, sample(query), strict=True):
        height = pad['h']
        deck, end = rows[0][1], rows[1][1]
        if 'pathGrade' in pad or any(r.get('detached') for r in slab.get('ramps', ())):
            continue
        if deck is None or end is None or abs(deck-height) > 1 or deck-z < 1.5:
            continue
        tile = tiles[key]
        a, b = np.array(span.coords)
        direction = (b-a)/span.length
        # An erroneous ramp can continue across a split in the level
        # numbering. Only replace the shared vertex of a matching link.
        other = None
        if abs(end-z) > .16*span.length:
            link = split_link(tile, slab, b, z)
            if link is None:
                continue
            other, i = link
            end = z
        current = np.asarray([row[2] for row in rows[2:]], float)
        if not np.isfinite(current).all():
            continue
        starts = np.cumsum([0]+[len(xy) for xy, _ in banks])
        if not any(np.max(abs(np.diff(current[a0:b0]))) > 1 for a0, b0 in zip(starts, starts[1:])):
            continue
        if any(abs(current[k-1]-grade[-1]) > .6 for k, (_, grade) in zip(starts[1:], banks)):
            continue
        offsets = s.get_coordinates(polygons(pad['polys'])) - a
        pad['pathGrade'] = [*a, *direction, z, max(1., -np.min(offsets @ direction))]
        trim_stair_fades(tile, banks)
        if other:
            other['pts'] = [[*p[:2], round(z, 3)] if k == i else p for k, p in enumerate(other['pts'])]
        points = [[*(a-direction), z], [*a, z], [*b, end]]
        slab.setdefault('ramps', []).append(dict(detached=True, w=4.8, pts=np.round(points, 4).tolist()))
        for xy, grade in banks:
            delta = xy[0]-xy[1]
            extra = xy[0]+delta*1.6/np.linalg.norm(delta)
            pts = np.vstack(([*extra, z], np.column_stack((xy, grade))))
            tile.setdefault('quayWalks', []).append(dict(w=4.4, feather=1.1, pts=pts.round(4).tolist()))
        records.append(dict(tile='%d_%d' % key, level=slab['level'], pad=a.tolist(), before=deck, after=z))
    return records
