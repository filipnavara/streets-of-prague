"""Small independent footbridges between two surveyed banks.

A single level raster can represent a road bridge and an entirely
separate footbridge over the same stream. A street shoulder is not
evidence of the latter's grade. Check both approaches and the span.
"""

import numpy as np
import shapely as s
from terrain_edges import polygons, rings
from terrain_quays import ground_obstacles
from terrain_stair_grades import free_radius

WALKS = {'path', 'cycleway', 'footway', 'pedestrian'}


def approaches(tile, ends):
    """Sample actual connecting ways, including a bend at either end."""
    joins = [[], []]
    for w in tile.get('walk', ()):
        if w.get('level') or w.get('levels') or w.get('tunnel') or w.get('bridge') or len(w['pts']) < 2:
            continue
        for pts in (w['pts'], w['pts'][::-1]):
            for j in np.flatnonzero(np.linalg.norm(ends-pts[0], axis=1) < .04):
                if w['hw'] not in WALKS:
                    return
                axis = s.LineString(pts)
                if axis.length < .1:
                    continue
                ds = np.minimum(np.arange(.1, 2.1, .25), axis.length)
                joins[j].append(s.get_coordinates(s.line_interpolate_point(axis, ds)))
    if all(joins):
        return np.vstack(joins[0]+joins[1]), len(joins[0])


def separate_span(tile, slab, axis):
    """Require a single free-standing piece with no other users."""
    pieces = list(s.get_parts(polygons(slab['polys'])))
    on = [p for p in pieces if p.intersection(axis).length > .1]
    if len(on) != 1:
        return
    piece = on[0]
    if (piece.area / axis.length > 6 or not piece.buffer(.025).covers(axis)
            or not axis.buffer(3.2).covers(piece)):
        return
    # Keep a small margin around tessellated boundary vertices. Reject
    # a shared edge, a merging ramp and a slab carrying rails or traffic.
    mask = piece.buffer(.025, join_style='mitre')
    if any(p is not piece and mask.intersects(p) for p in pieces):
        return
    for ramp in slab.get('ramps', ()):
        if s.LineString([p[:2] for p in ramp['pts']]).distance(piece) < ramp['w']/2:
            return
    for name in ('drive', 'bridgeTracks', 'deckRails', 'walk'):
        for way in tile.get(name, ()):
            if way.get('level') != slab['level'] and not way.get('levels'):
                continue
            if len(way.get('pts', ())) < 2:
                continue
            line = s.LineString(way['pts'])
            if line.intersects(mask) and (name != 'walk' or not axis.buffer(.05).covers(line)):
                return
    surface = slab.get('deckSurface', {})
    if any(polygons(surface[k]).intersects(mask) for k in ('road', 'ballast') if surface.get(k)):
        return
    # The half-metre movement grid can transfer a walker before the
    # geometric cut. Carry the height (never the mesh) through those
    # contact cells, clipped clear of every neighbouring slab.
    ends = s.MultiPoint([axis.coords[0], axis.coords[-1]])
    contact = piece.buffer(1).intersection(ends.buffer(3.2))
    for other in pieces:
        if other is not piece:
            contact = contact.difference(other.buffer(.025))
    return mask.union(contact)


def candidates(tiles, region):
    for key, tile in tiles.items():
        for path in tile.get('pathBridges', ()):
            if (path['level'] <= 0 or path['hw'] not in WALKS or len(path['ends']) != 2 or
                    len(path['pts']) < 2):
                continue
            axis = s.LineString(path['pts'])
            if not 2 < axis.length <= 36 or not axis.is_simple:
                continue
            ends = np.array([path['pts'][0], path['pts'][-1]])
            if np.linalg.norm(ends[1]-ends[0]) < .95*axis.length or not region.covers(axis):
                continue
            owner = s.box(*tile['box']).buffer(-.2)
            if not owner.contains(axis):
                continue
            slab = next((p for p in tile.get('structures', ()) if p['level'] == path['level']), None)
            if not slab:
                continue
            incoming = approaches(tile, ends)
            if not incoming:
                continue
            roads, split = incoming
            if not s.contains_xy(owner, *roads.T).all():
                continue
            mask = separate_span(tile, slab, axis)
            if mask is None or not owner.contains(mask):
                continue
            ds = np.linspace(0, axis.length, 1 + int(np.ceil(2*axis.length)))
            xy = s.get_coordinates(s.line_interpolate_point(axis, ds))
            yield key, path, slab, mask, ds, np.vstack((xy, roads)), split


def bank_grade(ds, xy, split, samples, ground, photo):
    """Keep good joins. Both measured banks must agree with their built
    approach, with corroboration on the span and a plausible grade."""
    n = len(ds)
    raw = np.asarray(samples, float)
    deck, walk = raw[:n, 1], raw[n:, 2].reshape(-1, 8)
    if not np.isfinite(deck).all() or not np.isfinite(walk).all() or np.max(np.ptp(walk, axis=1)) > .6:
        return
    # The first lattice cells can already be falling towards the stream.
    contact = np.median(walk[:, 2:], axis=1)
    banks = [contact[:split], contact[split:]]
    if max(map(np.ptp, banks)) > .3:
        return
    z = np.array(list(map(np.median, banks)))
    if (np.max(abs(deck[[0,-1]]-z)) < .5 or np.max(abs(contact-walk[:,0])) > .5 or
            abs(z[1]-z[0]) > ds[-1]*.125):
        return
    expected = np.interp(ds, [0, ds[-1]], z)
    if np.max(abs(deck-expected)) > 2.2:
        return
    bank_scan = ground(*xy[n:].T).reshape(-1, 8)
    if not np.isfinite(bank_scan).all() or np.max(abs(np.median(bank_scan[:,2:], axis=1)-contact)) > .3:
        return
    side = np.gradient(xy[:n], axis=0)[:, ::-1] * [1,-1]
    side /= np.maximum(np.linalg.norm(side, axis=1)[:,None], .01)
    cross = np.vstack([xy[:n]+offset*side for offset in (-.65, 0, .65)])
    laser = ground(*cross.T).reshape(3, n)
    visible = photo(*cross.T).reshape(3, n)
    hit = abs(visible-expected) < .35
    if np.mean(hit.any(axis=0)) < .4 and np.mean((abs(laser-expected) < .35).any(axis=0)) < .55:
        return
    if np.count_nonzero(abs(visible-deck) < .3) > np.count_nonzero(hit)*1.5:
        return
    return z


def protect_floor(tile, xy, deck, samples, ground):
    """Keep the original valley if a fitted shoulder has risen through
    the footbridge. Check the original surface against the bare scan
    and stop the correction short of any other street or water edge."""
    raised, old = np.asarray(samples, float)[:len(xy), 2:4].T
    intrusion = (raised > deck+.15) & (raised > old+.5)
    if not np.any(intrusion[1:] & intrusion[:-1]):
        return raised
    survey = ground(*xy.T)
    if not np.isfinite(old).all() or not np.all(abs(old-survey) < .4) or np.any(old > deck+.2):
        return raised
    obstacles = [s.box(*tile['box']).boundary, ground_obstacles(tile)]
    radius = free_radius(xy, 2.25, obstacles)
    if np.any(radius[intrusion] < 1):
        return raised
    run = np.column_stack((xy, radius, np.ones(len(xy))))
    tile.setdefault('pathMargins', []).append(run[radius > .3].round(4).tolist())
    return np.where(radius > .3, old, raised)


def clear_hedges(tile, axis, ds, deck, floor):
    """Open the strip of a low span through a crossing hedge. Retain
    hedges entirely under the bridge and fences running beside it."""
    if not tile.get('fences'):
        return
    kept = []
    for hedge in tile['fences']:
        if hedge['kind'] != 'hedge' or hedge.get('level') or len(hedge['pts']) < 2:
            kept.append(hedge)
            continue
        line = s.LineString(hedge['pts'])
        cuts = []
        if line.crosses(axis):
            for hit in s.get_parts(line.intersection(axis)):
                if hit.geom_type != 'Point':
                    continue
                at = axis.project(hit)
                gap = np.interp(at, ds, deck-floor)
                if .25 < at < ds[-1]-.25 and -.2 < gap < hedge.get('h', 1.5)+.1:
                    cuts.append(hit.buffer(1.7))
        if not cuts:
            kept.append(hedge)
            continue
        for piece in s.get_parts(line.difference(s.union_all(cuts))):
            if piece.length > .05:
                kept.append(dict(hedge, pts=s.get_coordinates(piece).round(4).tolist()))
    tile['fences'] = kept


def fit_spans(tiles, region, ground, photo, sample):
    proposed = list(candidates(tiles, region))
    if not proposed:
        return []
    query = [(slab['level'], xy.tolist(), True) for _, _, slab, _, _, xy, _ in proposed]
    records = []
    for offer, heights in zip(proposed, sample(query), strict=True):
        key, path, slab, mask, ds, xy, split = offer
        z = bank_grade(ds, xy, split, heights, ground, photo)
        if z is None:
            continue
        deck = np.interp(ds, [0, ds[-1]], z)
        floor = protect_floor(tiles[key], xy[:len(ds)], deck, heights, ground)
        if np.any(floor > deck+.35):
            continue
        clear_hedges(tiles[key], s.LineString(path['pts']), ds, deck, floor)
        pts = np.column_stack((xy[:len(ds)], deck))
        # Cover the full width of a skewed end, within the verified
        # footprint only. Do not extrapolate the gradient past the sill.
        for i, j in ((0, 1), (-1, -2)):
            v = pts[i,:2]-pts[j,:2]
            extra = np.r_[pts[i,:2]+3.3*v/np.linalg.norm(v), z[i]]
            pts = np.vstack((extra, pts) if i == 0 else (pts, extra))
        slab.setdefault('ramps', []).append(dict(detached=True, footprint=rings(mask),
                                               w=6.6, pts=pts.round(4).tolist()))
        records.append(dict(tile='%d_%d' % key, footbridge=path['id'], z=z.tolist()))
    return records
